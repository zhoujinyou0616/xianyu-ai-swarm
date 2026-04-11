from __future__ import annotations

import asyncio
import os
from pathlib import Path

from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.config import get_settings
from xianyu_bridge.db import Customer, Message, init_db
from xianyu_bridge.http_api import create_app
from xianyu_bridge.pipeline.memory import MemoryHandler


class DummyAccountManager:
    def __init__(self) -> None:
        self.slots = {}
        self._last_errors = {}


class DummyPipeline:
    pass


def run_async(async_fn, **kwargs):
    return asyncio.run(async_fn(**kwargs))


def auth_headers() -> dict[str, str]:
    settings = get_settings()
    return {"Authorization": f"Bearer {settings.bridge_secret}"}


def build_client(tmp_path: Path) -> tuple[TestClient, object]:
    engine = init_db(str(tmp_path / "customer_feedback.db"))
    app = create_app(
        db_engine=engine,
        account_manager=DummyAccountManager(),
        pipeline=DummyPipeline(),
    )
    return TestClient(app), engine


def test_record_customer_transaction_updates_purchase_metrics(tmp_path) -> None:
    engine = init_db(str(tmp_path / "customer_tx.db"))
    memory = MemoryHandler(engine)

    profile = run_async(
        memory.get_or_create_customer,
        account_id="acct-1",
        xianyu_user_id="buyer-1",
        nickname="张三",
    )

    first = run_async(
        memory.record_customer_transaction,
        customer_id=profile.id,
        amount=688,
        conversation_id="conv-1",
        item_id="item-1",
        note="首单成交",
    )
    second = run_async(
        memory.record_customer_transaction,
        customer_id=profile.id,
        amount=400,
        conversation_id="conv-2",
        note="复购成交",
    )

    assert first["purchase_count"] == 1
    assert second["purchase_count"] == 2
    assert second["total_spent"] == 1088.0

    with Session(engine) as db:
        customer = db.query(Customer).filter_by(id=profile.id).first()

    assert customer.purchase_count == 2
    assert customer.total_spent == 1088.0


def test_customer_api_exposes_segment_labels_and_transaction_feedback(tmp_path) -> None:
    client, engine = build_client(tmp_path)
    memory = MemoryHandler(engine)
    profile = run_async(
        memory.get_or_create_customer,
        account_id="acct-1",
        xianyu_user_id="buyer-1",
        nickname="李雷",
    )

    with Session(engine) as db:
        customer = db.query(Customer).filter_by(id=profile.id).first()
        customer.tags = '["高意向"]'
        customer.message_count = 4
        db.commit()

    listed = client.get("/api/customers?account_id=acct-1", headers=auth_headers())
    assert listed.status_code == 200
    payload = listed.json()["customers"][0]
    assert payload["segment"]["level"] == "regular"
    assert "普通客户" in payload["segment"]["system_tags"]
    assert payload["segment"]["manual_tags"] == ["高意向"]

    created = client.post(
        f"/api/customers/{profile.id}/transactions",
        headers=auth_headers(),
        json={
            "amount": 1200,
            "conversation_id": "conv-100",
            "item_id": "item-900",
            "note": "高客单成交",
        },
    )
    assert created.status_code == 200
    created_payload = created.json()
    assert created_payload["transaction"]["purchase_count"] == 1
    assert created_payload["transaction"]["total_spent"] == 1200.0
    assert created_payload["segment"]["level"] == "vip"
    assert "VIP" in created_payload["segment"]["system_tags"]
    assert "已成交" in created_payload["segment"]["system_tags"]
    assert "高价值" in created_payload["segment"]["system_tags"]

    detail = client.get(f"/api/customers/{profile.id}", headers=auth_headers())
    assert detail.status_code == 200
    detail_payload = detail.json()
    assert detail_payload["purchase_count"] == 1
    assert detail_payload["total_spent"] == 1200.0
    assert detail_payload["segment"]["level"] == "vip"
    assert len(detail_payload["recent_transactions"]) == 1
    assert detail_payload["recent_transactions"][0]["conversation_id"] == "conv-100"


def test_messages_and_conversations_include_customer_segment_snapshot(tmp_path) -> None:
    client, engine = build_client(tmp_path)

    with Session(engine) as db:
        customer = Customer(
            account_id="acct-1",
            xianyu_user_id="buyer-2",
            nickname="王五",
            tags='["价格敏感"]',
            message_count=6,
            purchase_count=2,
            total_spent=1600.0,
            risk_level="LOW",
        )
        db.add(customer)
        db.add(
            Message(
                account_id="acct-1",
                conversation_id="conv-seg",
                peer_user_id="buyer-2",
                direction="inbound",
                content="这个还能便宜吗",
                sender_type="customer",
            )
        )
        db.commit()

    messages_resp = client.get("/api/messages?account_id=acct-1&limit=5", headers=auth_headers())
    assert messages_resp.status_code == 200
    message_payload = messages_resp.json()["messages"][0]
    assert message_payload["customer_segment"]["level"] == "vip"
    assert "VIP" in message_payload["customer_tags"]
    assert "价格敏感" in message_payload["customer_tags"]
    assert message_payload["purchase_count"] == 2
    assert message_payload["total_spent"] == 1600.0

    conv_resp = client.get("/api/conversations?account_id=acct-1", headers=auth_headers())
    assert conv_resp.status_code == 200
    conversation = conv_resp.json()["conversations"][0]
    assert conversation["customer_segment"]["level"] == "vip"
    assert "VIP" in conversation["customer_tags"]
    assert conversation["purchase_count"] == 2
    assert conversation["total_spent"] == 1600.0
