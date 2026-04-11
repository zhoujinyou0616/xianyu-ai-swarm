import asyncio
import os
from datetime import datetime, timezone

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.db import Message, NegotiationRound, PendingEvent, Product, init_db
from xianyu_bridge.pipeline import MessagePipeline
from xianyu_bridge.ws_connection import XianyuMessage


class DummyLLM:
    def __init__(self):
        self.fast_calls = 0

    async def generate_fast(self, messages, **kwargs):
        self.fast_calls += 1
        return "fast reply"

    async def generate_deep(self, messages, **kwargs):
        return "deep reply"


class FakeSlot:
    def __init__(self, session_bindings=None):
        self.ws = object()
        self.auto_mode = "auto"
        self.manual_conversations = set()
        self.sent_messages = []
        self.session_bindings = session_bindings or {}

    async def send_message(self, conversation_id: str, peer_user_id: str, content: str):
        self.sent_messages.append(
            {
                "conversation_id": conversation_id,
                "peer_user_id": peer_user_id,
                "content": content,
            }
        )

    async def get_session_product_binding(self, conversation_id: str, *, force_refresh: bool = False):
        return self.session_bindings.get(conversation_id)


class RefreshingSlot(FakeSlot):
    def __init__(self, refreshed_binding=None):
        super().__init__(session_bindings={})
        self.refreshed_binding = refreshed_binding or {}
        self.force_refresh_calls = []

    async def get_session_product_binding(self, conversation_id: str, *, force_refresh: bool = False):
        self.force_refresh_calls.append(force_refresh)
        if force_refresh:
            return self.refreshed_binding.get(conversation_id)
        return self.session_bindings.get(conversation_id)


def test_unresolved_product_never_accepts_offer(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_unresolved.db"))
    account_id = "acct-1"

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="MacBook Pro 14",
                price=3000,
                status="active",
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, DummyLLM(), get_account_slot=lambda _: None)
    message = XianyuMessage(
        conversation_id="conv-1",
        peer_user_id="buyer-1",
        content="\u0032\u0035\u0030\u0030\u5356\u4e0d\u5356",
    )

    result = asyncio.run(pipeline.analyze_message(account_id, message))

    assert result["product_resolution"]["locked"] is False
    assert result["product_resolution"]["source"] == "heuristic_candidates"
    assert "product_unresolved" in result["risk_flags"]
    assert result["negotiation_decision"]["action"] == "normal_reply"
    assert result["negotiation_decision"]["advance_round"] is False
    assert result["negotiation_decision"]["suggested_price"] is None
    assert result["negotiation_decision"]["floor_price"] is None
    assert result["negotiation_decision"]["reason"] == "product_unresolved"


def test_locked_conversation_reuses_previous_negotiation_product(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_locked.db"))
    account_id = "acct-1"

    with Session(engine) as db:
        product = Product(
            account_id=account_id,
            item_id="item-1",
            title="MacBook Pro 14",
            price=3000,
            status="active",
        )
        db.add(product)
        db.commit()
        db.refresh(product)

        db.add(
            NegotiationRound(
                account_id=account_id,
                conversation_id="conv-locked",
                product_id=product.id,
                round_number=1,
                buyer_message="\u0032\u0035\u0030\u0030\u5356\u4e0d\u5356",
                bargain_type="explicit_offer",
                buyer_offer_price=2500,
                is_bargain=1,
                listing_price=3000,
                rule_action="hold",
                allowed_discount_pct=0,
                allowed_discount_amount=0,
                reply_content="\u0033\u0030\u0030\u0030\u5148\u7ed9\u4f60\u7559\u7740",
                reply_source="rule",
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, DummyLLM(), get_account_slot=lambda _: None)
    message = XianyuMessage(
        conversation_id="conv-locked",
        peer_user_id="buyer-1",
        content="\u8fd8\u662f\u8d35\u4e86\u70b9",
    )

    result = asyncio.run(pipeline.analyze_message(account_id, message))

    assert result["product_resolution"]["locked"] is True
    assert result["product_resolution"]["source"] == "negotiation_round"
    assert "product_unresolved" not in result["risk_flags"]
    assert result["negotiation_decision"]["action"] == "floor_price"
    assert result["negotiation_decision"]["current_round"] == 2
    assert result["negotiation_decision"]["advance_round"] is True


def test_unresolved_price_inquiry_blocks_auto_reply_and_creates_pending_event(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_price_guard.db"))
    account_id = "acct-1"
    llm = DummyLLM()
    slot = FakeSlot()

    with Session(engine) as db:
        product = Product(
            account_id=account_id,
            item_id="item-1",
            title="Java coaching",
            price=162,
            status="active",
        )
        db.add(product)
        db.commit()

        db.add_all(
            [
                Message(
                    account_id=account_id,
                    conversation_id="conv-price",
                    peer_user_id="buyer-1",
                    direction="inbound",
                    content="\u0039\u0030\u0030\u5757\u94b1\u53ef\u4ee5\u5417\uff1f",
                    content_type=1,
                    sender_type="customer",
                ),
                Message(
                    account_id=account_id,
                    conversation_id="conv-price",
                    peer_user_id="buyer-1",
                    direction="outbound",
                    content="\u6700\u4f4e\u0031\u0036\u0032\u5143\uff0c\u518d\u4f4e\u5c31\u4e8f\u672c\u4e86\u3002",
                    content_type=1,
                    sender_type="ai",
                    processing_track="negotiation",
                ),
            ]
        )
        db.commit()

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-price",
        peer_user_id="buyer-1",
        content="\u8001\u677f\uff0c\u8fd9\u4e2a\u591a\u5c11\u94b1\uff1f",
    )

    asyncio.run(pipeline.process(account_id, message))

    assert len(slot.sent_messages) == 0
    assert llm.fast_calls == 0
    with Session(engine) as db:
        event = (
            db.query(PendingEvent)
            .filter_by(
                account_id=account_id,
                event_type="product_resolution_required",
                status="pending",
            )
            .first()
        )
        assert event is not None
        assert "conv-price" in event.payload


def test_conversation_history_item_id_reuses_bound_product_context(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_history_item.db"))
    account_id = "acct-1"
    llm = DummyLLM()
    slot = FakeSlot()

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="Java coaching",
                price=162,
                status="active",
            )
        )
        db.commit()

        db.add(
            Message(
                account_id=account_id,
                conversation_id="conv-history",
                peer_user_id="buyer-1",
                direction="inbound",
                content="from product page",
                content_type=1,
                sender_type="customer",
                item_id="item-1",
                created_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-history",
        peer_user_id="buyer-1",
        content="\u8001\u677f\uff0c\u8fd9\u4e2a\u591a\u5c11\u94b1",
    )

    asyncio.run(pipeline.process(account_id, message))

    assert len(slot.sent_messages) == 1
    assert slot.sent_messages[0]["content"] == "fast reply"
    assert llm.fast_calls == 1


def test_live_session_binding_hydrates_missing_item_id_and_reuses_product_context(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_session_binding.db"))
    account_id = "acct-1"
    llm = DummyLLM()
    slot = FakeSlot(
        session_bindings={
            "conv-session": {
                "conversation_id": "conv-session",
                "item_id": "item-1",
                "title": "Java coaching",
            }
        }
    )

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="Java coaching",
                price=162,
                status="active",
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-session",
        peer_user_id="buyer-1",
        content="\u8001\u677f\uff0c\u8fd9\u4e2a\u5546\u54c1\u591a\u5c11\u94b1",
    )

    asyncio.run(pipeline.process(account_id, message))

    assert message.item_id == "item-1"
    assert message.item_id_source == "session_binding"
    assert len(slot.sent_messages) == 1
    assert slot.sent_messages[0]["content"] == "fast reply"
    assert llm.fast_calls == 1

    with Session(engine) as db:
        inbound = (
            db.query(Message)
            .filter_by(
                account_id=account_id,
                conversation_id="conv-session",
                direction="inbound",
            )
            .order_by(Message.created_at.desc())
            .first()
        )
        assert inbound is not None
        assert inbound.item_id == "item-1"


def test_first_touch_force_refreshes_session_binding_before_reply(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_force_refresh.db"))
    account_id = "acct-1"
    llm = DummyLLM()
    slot = RefreshingSlot(
        refreshed_binding={
            "conv-refresh": {
                "conversation_id": "conv-refresh",
                "item_id": "item-1",
                "title": "Java coaching",
            }
        }
    )

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="Java coaching",
                price=162,
                status="active",
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-refresh",
        peer_user_id="buyer-1",
        content="\u8001\u677f\uff0c\u8fd9\u4e2a\u591a\u5c11\u94b1",
    )

    asyncio.run(pipeline.process(account_id, message))

    assert True in slot.force_refresh_calls
    assert message.item_id == "item-1"
    assert len(slot.sent_messages) == 1
    assert slot.sent_messages[0]["content"] == "fast reply"
    assert llm.fast_calls == 1
