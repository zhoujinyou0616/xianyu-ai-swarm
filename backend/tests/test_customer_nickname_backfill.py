import asyncio
import os

from cryptography.fernet import Fernet
from sqlalchemy.orm import Session

os.environ.setdefault("XIANYU_BRIDGE_SECRET", "x" * 48)
os.environ.setdefault("XIANYU_ENCRYPTION_KEY", Fernet.generate_key().decode())

from xianyu_bridge.account_manager import AccountManager, AccountSlot
from xianyu_bridge.db import Account, Customer, Message, init_db


class FakeBackfillSlot:
    _extract_session_peer_identity = staticmethod(AccountSlot._extract_session_peer_identity)

    def __init__(self):
        self.seller_user_id = "seller-1"
        self.xianyu_id = "seller-1"
        self.calls = []

    async def fetch_sessions_with_fallback(self, *, fetch_num: int = 100, session_id: str | None = None):
        self.calls.append((fetch_num, session_id))
        if session_id == "conv-2":
            return [
                {
                    "session": {
                        "sessionId": "conv-2",
                        "ownerInfo": {"userId": "seller-1", "fishNick": "运营号"},
                        "userInfo": {
                            "userId": "buyer-2",
                            "fishNick": "真实买家二号",
                            "logo": "https://example.com/buyer-2.png",
                        },
                    }
                }
            ]
        if session_id:
            return []
        return [
            {
                "session": {
                    "sessionId": "conv-1",
                    "ownerInfo": {"userId": "seller-1", "fishNick": "运营号"},
                    "userInfo": {
                        "userId": "buyer-1",
                        "fishNick": "真实买家一号",
                        "logo": "https://example.com/buyer-1.png",
                    },
                }
            }
        ]


def test_backfill_customer_nicknames_updates_historical_customers(tmp_path):
    engine = init_db(str(tmp_path / "nickname_backfill.db"))
    manager = AccountManager()
    account_id = "acct-1"
    slot = FakeBackfillSlot()
    manager.slots[account_id] = slot

    with Session(engine) as db:
        account = Account(
            id=account_id,
            xianyu_id="seller-1",
            nickname="运营号",
            status="active",
            auto_mode="auto",
            negotiation_strategy="gentle",
            raw_cookie="",
        )
        account.set_raw_cookie("cookie2=demo; unb=seller-1")
        db.add(account)
        peer_account = Account(
            id="acct-2",
            xianyu_id="buyer-4",
            nickname="本地已知买家",
            status="inactive",
            auto_mode="manual",
            negotiation_strategy="gentle",
            raw_cookie="",
        )
        peer_account.set_raw_cookie("cookie2=demo; unb=buyer-4")
        db.add(peer_account)
        db.add_all(
            [
                Customer(account_id=account_id, xianyu_user_id="buyer-1", nickname=None),
                Customer(account_id=account_id, xianyu_user_id="buyer-2", nickname=None),
                Customer(account_id=account_id, xianyu_user_id="buyer-3", nickname=None),
                Customer(account_id=account_id, xianyu_user_id="buyer-4", nickname=None),
            ]
        )
        db.add_all(
            [
                Message(
                    account_id=account_id,
                    conversation_id="conv-1",
                    peer_user_id="buyer-1",
                    direction="inbound",
                    content="你好",
                    content_type=1,
                    sender_type="customer",
                ),
                Message(
                    account_id=account_id,
                    conversation_id="conv-2",
                    peer_user_id="buyer-2",
                    direction="inbound",
                    content="在吗",
                    content_type=1,
                    sender_type="customer",
                ),
                Message(
                    account_id=account_id,
                    conversation_id="conv-3",
                    peer_user_id="buyer-3",
                    direction="inbound",
                    content="问一下",
                    content_type=1,
                    sender_type="customer",
                ),
            ]
        )
        db.commit()

        result = asyncio.run(manager.backfill_customer_nicknames(account_id, db, fetch_num=50))

        customer_map = {
            customer.xianyu_user_id: customer
            for customer in db.query(Customer).filter_by(account_id=account_id).all()
        }

    assert result["updated_customers"] == 3
    assert result["unresolved_customers"] == 1
    assert result["local_identity_matches"] == 1
    assert customer_map["buyer-1"].nickname == "真实买家一号"
    assert customer_map["buyer-2"].nickname == "真实买家二号"
    assert customer_map["buyer-2"].avatar_url == "https://example.com/buyer-2.png"
    assert customer_map["buyer-4"].nickname == "本地已知买家"
    assert customer_map["buyer-3"].nickname is None
    assert (50, None) in slot.calls
    assert (1, "conv-2") in slot.calls
