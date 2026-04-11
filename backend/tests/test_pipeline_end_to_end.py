import asyncio
import os

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.db import Message, NegotiationRound, Product, init_db
from xianyu_bridge.pipeline import MessagePipeline
from xianyu_bridge.ws_connection import XianyuMessage


class DummyLLM:
    async def generate_fast(self, messages, **kwargs):
        return "在的，有什么问题直接说~"

    async def generate_deep(self, messages, **kwargs):
        return "这边价格已经很实在了，3000先给你留着。"


class FakeSlot:
    def __init__(self):
        self.ws = object()
        self.auto_mode = "auto"
        self.manual_conversations = set()
        self.sent_messages = []

    async def send_message(self, conversation_id: str, peer_user_id: str, content: str):
        self.sent_messages.append(
            {
                "conversation_id": conversation_id,
                "peer_user_id": peer_user_id,
                "content": content,
            }
        )


def test_pipeline_process_records_reply_and_negotiation_round(tmp_path):
    engine = init_db(str(tmp_path / "pipeline_e2e.db"))
    account_id = "acct-e2e"
    slot = FakeSlot()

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

    pipeline = MessagePipeline(engine, DummyLLM(), get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-e2e",
        peer_user_id="buyer-1",
        content="2500卖不卖",
        item_id="item-1",
    )

    asyncio.run(pipeline.process(account_id, message))

    assert len(slot.sent_messages) == 1
    assert "3000" in slot.sent_messages[0]["content"]

    with Session(engine) as db:
        messages = (
            db.query(Message)
            .filter_by(account_id=account_id, conversation_id="conv-e2e")
            .order_by(Message.created_at.asc())
            .all()
        )
        rounds = (
            db.query(NegotiationRound)
            .filter_by(account_id=account_id, conversation_id="conv-e2e")
            .all()
        )

    assert len(messages) == 2
    assert messages[0].direction == "inbound"
    assert messages[1].direction == "outbound"
    assert messages[1].processing_track == "negotiation"
    assert len(rounds) == 1
    assert rounds[0].product_id
    assert rounds[0].round_number == 1
    assert rounds[0].rule_action == "hold"
