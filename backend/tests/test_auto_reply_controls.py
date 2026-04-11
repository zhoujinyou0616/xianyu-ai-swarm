import asyncio
import os

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.db import Message, Product, init_db
from xianyu_bridge.pipeline import MessagePipeline
from xianyu_bridge.pipeline.memory import MemoryHandler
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
    def __init__(self, *, seller_user_id: str, session_bindings=None):
        self.ws = object()
        self.auto_mode = "auto"
        self.manual_conversations = set()
        self.sent_messages = []
        self.session_bindings = session_bindings or {}
        self.seller_user_id = seller_user_id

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


def test_foreign_listing_never_auto_replies(tmp_path):
    engine = init_db(str(tmp_path / "foreign_listing.db"))
    account_id = "acct-foreign"
    llm = DummyLLM()
    slot = FakeSlot(
        seller_user_id="seller-self",
        session_bindings={
            "conv-foreign": {
                "conversation_id": "conv-foreign",
                "item_id": "foreign-item",
                "title": "别人的商品",
                "seller_user_id": "seller-other",
            }
        },
    )

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-foreign",
        peer_user_id="buyer-1",
        content="老板这个商品多少钱",
    )

    asyncio.run(pipeline.process(account_id, message))
    analysis = asyncio.run(pipeline.analyze_message(account_id, message))

    with Session(engine) as db:
        outbound_messages = (
            db.query(Message)
            .filter_by(account_id=account_id, conversation_id="conv-foreign", direction="outbound")
            .all()
        )

    assert len(slot.sent_messages) == 0
    assert outbound_messages == []
    assert llm.fast_calls == 0
    assert analysis["conversation_control"]["ownership_status"] == "foreign_listing"


def test_manual_reply_pause_only_blocks_current_conversation(tmp_path):
    engine = init_db(str(tmp_path / "manual_pause.db"))
    account_id = "acct-pause"
    llm = DummyLLM()
    slot = FakeSlot(
        seller_user_id="seller-self",
        session_bindings={
            "conv-paused": {
                "conversation_id": "conv-paused",
                "item_id": "item-1",
                "title": "Java辅导",
                "seller_user_id": "seller-self",
            },
            "conv-live": {
                "conversation_id": "conv-live",
                "item_id": "item-1",
                "title": "Java辅导",
                "seller_user_id": "seller-self",
            },
        },
    )

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="Java辅导",
                price=199,
                status="active",
            )
        )
        db.commit()

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)

    asyncio.run(
        pipeline.handle_manual_message(
            account_id,
            XianyuMessage(
                conversation_id="conv-paused",
                peer_user_id="buyer-1",
                content="人工回复",
            ),
        )
    )

    paused_message = XianyuMessage(
        conversation_id="conv-paused",
        peer_user_id="buyer-1",
        content="现在可以买吗",
    )
    live_message = XianyuMessage(
        conversation_id="conv-live",
        peer_user_id="buyer-2",
        content="现在可以买吗",
    )

    asyncio.run(pipeline.process(account_id, paused_message))
    asyncio.run(pipeline.process(account_id, live_message))

    assert len(slot.sent_messages) == 1
    assert slot.sent_messages[0]["conversation_id"] == "conv-live"


def test_expired_manual_pause_allows_auto_reply_resume(tmp_path):
    engine = init_db(str(tmp_path / "manual_pause_expired.db"))
    account_id = "acct-expired"
    llm = DummyLLM()
    slot = FakeSlot(
        seller_user_id="seller-self",
        session_bindings={
            "conv-expired": {
                "conversation_id": "conv-expired",
                "item_id": "item-1",
                "title": "Java辅导",
                "seller_user_id": "seller-self",
            }
        },
    )

    with Session(engine) as db:
        db.add(
            Product(
                account_id=account_id,
                item_id="item-1",
                title="Java辅导",
                price=199,
                status="active",
            )
        )
        db.commit()

    memory = MemoryHandler(engine)
    asyncio.run(
        memory.pause_conversation_ai(
            account_id=account_id,
            conversation_id="conv-expired",
            duration_minutes=-1,
            source="manual_reply",
        )
    )

    pipeline = MessagePipeline(engine, llm, get_account_slot=lambda _: slot)
    message = XianyuMessage(
        conversation_id="conv-expired",
        peer_user_id="buyer-1",
        content="现在可以买吗",
    )

    asyncio.run(pipeline.process(account_id, message))
    active_pause = asyncio.run(
        memory.get_conversation_ai_pause(
            account_id=account_id,
            conversation_id="conv-expired",
        )
    )

    assert len(slot.sent_messages) == 1
    assert slot.sent_messages[0]["conversation_id"] == "conv-expired"
    assert active_pause is None
