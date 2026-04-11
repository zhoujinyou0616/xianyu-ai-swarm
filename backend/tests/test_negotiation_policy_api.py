from __future__ import annotations

import asyncio
import os
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.config import get_settings
from xianyu_bridge.db import init_db
from xianyu_bridge.http_api import create_app
from xianyu_bridge.negotiation import BargainIntentResult, NegotiationDecision
from xianyu_bridge.pipeline.memory import CustomerProfile, MemoryHandler, ProductKnowledge
from xianyu_bridge.pipeline.negotiation import MessageContext, NegotiationHandler


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    def __init__(self, engine) -> None:
        self.memory = MemoryHandler(engine)


class FakeLLM:
    def __init__(self, reply_text: str) -> None:
        self.reply_text = reply_text

    async def generate_deep(self, *args, **kwargs) -> str:
        return self.reply_text


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def build_client(tmp_path: Path) -> TestClient:
    engine = init_db(str(tmp_path / "negotiation_policy.db"))
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(engine),
    )
    return TestClient(app)


def test_negotiation_rules_api_persists_saved_values(tmp_path: Path) -> None:
    client = build_client(tmp_path)
    payload = {
        "enabled": True,
        "default_max_rounds": 4,
        "min_accept_round": 3,
        "duplicate_window_seconds": 90,
        "round_reset_hours": 48,
        "rules": [
            {"round": 1, "action": "hold", "allowed_discount_pct": 0, "reply_guidance": "先稳价"},
            {"round": 2, "action": "small_concession", "allowed_discount_pct": 2.5, "reply_guidance": "小让步"},
            {"round": 3, "action": "small_concession", "allowed_discount_pct": 5, "reply_guidance": "继续试探"},
            {"round": 4, "action": "floor_price", "allowed_discount_pct": 7.5, "reply_guidance": "到底线"},
        ],
        "customer_type_overrides": {
            "new": {
                "max_rounds": 2,
                "rules": [
                    {"round": 1, "action": "hold", "allowed_discount_pct": 0, "reply_guidance": ""},
                    {"round": 2, "action": "floor_price", "allowed_discount_pct": 1.5, "reply_guidance": ""},
                ],
            },
            "vip": {
                "max_rounds": 4,
                "rules": [
                    {"round": 1, "action": "small_concession", "allowed_discount_pct": 3, "reply_guidance": ""},
                    {"round": 2, "action": "small_concession", "allowed_discount_pct": 5, "reply_guidance": ""},
                    {"round": 3, "action": "floor_price", "allowed_discount_pct": 8, "reply_guidance": ""},
                    {"round": 4, "action": "floor_price", "allowed_discount_pct": 10, "reply_guidance": ""},
                ],
            },
        },
    }

    saved = client.put("/api/negotiation/rules", headers=auth_headers(), json=payload)
    assert saved.status_code == 200, saved.text

    loaded = client.get("/api/negotiation/rules", headers=auth_headers())
    assert loaded.status_code == 200
    data = loaded.json()
    assert data["default_max_rounds"] == 4
    assert data["min_accept_round"] == 3
    assert data["duplicate_window_seconds"] == 90
    assert data["round_reset_hours"] == 48
    assert data["rules"][-1]["allowed_discount_pct"] == 7.5
    assert data["rules"][-1]["action"] == "floor_price"


def test_negotiation_rules_api_rejects_non_floor_last_round(tmp_path: Path) -> None:
    client = build_client(tmp_path)
    payload = {
        "enabled": True,
        "default_max_rounds": 3,
        "min_accept_round": 3,
        "duplicate_window_seconds": 60,
        "round_reset_hours": 24,
        "rules": [
            {"round": 1, "action": "hold", "allowed_discount_pct": 0},
            {"round": 2, "action": "small_concession", "allowed_discount_pct": 3},
            {"round": 3, "action": "small_concession", "allowed_discount_pct": 5},
        ],
        "customer_type_overrides": {
            "new": {
                "max_rounds": 2,
                "rules": [
                    {"round": 1, "action": "hold", "allowed_discount_pct": 0},
                    {"round": 2, "action": "small_concession", "allowed_discount_pct": 1},
                ],
            },
            "vip": {
                "max_rounds": 3,
                "rules": [
                    {"round": 1, "action": "small_concession", "allowed_discount_pct": 3},
                    {"round": 2, "action": "small_concession", "allowed_discount_pct": 5},
                    {"round": 3, "action": "small_concession", "allowed_discount_pct": 8},
                ],
            },
        },
    }

    response = client.put("/api/negotiation/rules", headers=auth_headers(), json=payload)
    assert response.status_code == 400
    assert "最后一轮必须是" in response.text


def test_negotiation_handler_price_guard_blocks_lower_than_policy_reply() -> None:
    handler = NegotiationHandler(FakeLLM("可以的，900 元你直接拍就行。"))
    context = MessageContext(
        message_text="900 行不行",
        conversation_id="conv-1",
        customer=CustomerProfile(
            id="cust-1",
            xianyu_user_id="buyer-1",
            nickname="买家A",
            tags=[],
            message_count=3,
            purchase_count=0,
            total_spent=0.0,
            risk_level="LOW",
            notes=None,
        ),
        products=[
            ProductKnowledge(
                id="prod-1",
                title="Java 面试辅导",
                price=1000,
                cost_price=300,
                description=None,
                knowledge=None,
            )
        ],
        conversation_history=[],
        bargain_result=BargainIntentResult(
            is_bargain=True,
            bargain_type="explicit_offer",
            confidence=0.96,
            buyer_offer_price=900,
        ),
        decision=NegotiationDecision(
            is_bargain=True,
            advance_round=True,
            current_round=2,
            max_rounds=3,
            action="small_concession",
            bargain_type="explicit_offer",
            buyer_offer_price=900,
            allowed_discount_pct=5,
            allowed_discount_amount=50,
            suggested_price=950,
            floor_price=950,
            reply_guidance="小让步",
            reason="rule_matched",
        ),
        product_locked=True,
    )

    reply = asyncio.run(handler.handle(context))
    assert reply.reply_source == "fallback"
    assert "950" in reply.text


def test_negotiation_rules_normalize_placeholder_reply_guidance(tmp_path: Path) -> None:
    engine = init_db(str(tmp_path / "negotiation_policy_memory.db"))
    memory = MemoryHandler(engine)

    saved = asyncio.run(
        memory.save_negotiation_rules(
            {
                "enabled": True,
                "default_max_rounds": 3,
                "min_accept_round": 3,
                "duplicate_window_seconds": 60,
                "round_reset_hours": 24,
                "rules": [
                    {"round": 1, "action": "hold", "allowed_discount_pct": 0, "reply_guidance": "????"},
                    {"round": 2, "action": "small_concession", "allowed_discount_pct": 3, "reply_guidance": "？？？？"},
                    {"round": 3, "action": "floor_price", "allowed_discount_pct": 8, "reply_guidance": ""},
                ],
                "customer_type_overrides": {
                    "new": {
                        "max_rounds": 2,
                        "rules": [
                            {"round": 1, "action": "hold", "allowed_discount_pct": 0, "reply_guidance": ""},
                            {"round": 2, "action": "floor_price", "allowed_discount_pct": 2, "reply_guidance": "???"},
                        ],
                    },
                    "vip": {
                        "max_rounds": 4,
                        "rules": [
                            {"round": 1, "action": "small_concession", "allowed_discount_pct": 3, "reply_guidance": ""},
                            {"round": 2, "action": "small_concession", "allowed_discount_pct": 5, "reply_guidance": ""},
                            {"round": 3, "action": "floor_price", "allowed_discount_pct": 10, "reply_guidance": ""},
                            {"round": 4, "action": "floor_price", "allowed_discount_pct": 12, "reply_guidance": ""},
                        ],
                    },
                },
            }
        )
    )

    loaded = asyncio.run(memory.get_negotiation_rules())
    assert saved["rules"][0]["reply_guidance"] == "稳价，表达价格已经很实在。"
    assert saved["rules"][1]["reply_guidance"] == "小让步，强调这是诚心买的优惠。"
    assert saved["rules"][2]["reply_guidance"] == "给到底线，明确不会再降。"
    assert loaded["rules"][0]["reply_guidance"] == "稳价，表达价格已经很实在。"
    assert loaded["customer_type_overrides"]["new"]["rules"][1]["reply_guidance"] == "给到底线，明确不会再降。"
