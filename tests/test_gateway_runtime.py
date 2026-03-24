from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.api.routes import message as message_routes
from backend.gateway.runtime import ensure_gateway_connected, get_gateway_status_for_account
from backend.security import encrypt_secret
from database import Account, Customer, Message as DBMessage, SessionLocal


class FakeGatewayClient:
    def __init__(self, *, enabled: bool = True, status_error: HTTPException | None = None):
        self.enabled = enabled
        self.status_error = status_error
        self.connect_calls: list[dict] = []
        self.send_calls: list[dict] = []
        self.start_calls: list[str] = []

    async def get_status(self, account_id: str):
        if self.status_error:
            raise self.status_error
        return {
            "account_id": account_id,
            "connected": True,
            "live_active": False,
            "live_mode": "idle",
        }

    async def connect_account(self, **kwargs):
        self.connect_calls.append(kwargs)
        return {
            "status": {
                "account_id": kwargs["account_id"],
                "connected": True,
                "live_active": kwargs.get("auto_start_live", False),
                "live_mode": "websocket" if kwargs.get("auto_start_live", False) else "idle",
            }
        }

    async def start_live(self, account_id: str):
        self.start_calls.append(account_id)
        return {
            "status": {
                "account_id": account_id,
                "connected": True,
                "live_active": True,
                "live_mode": "websocket",
            }
        }

    async def send_message(self, **kwargs):
        self.send_calls.append(kwargs)
        return {
            "status": "sent",
            "delivery": "live_channel",
        }


@pytest.fixture
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.mark.asyncio
async def test_ensure_gateway_connected_recovers_missing_runtime(monkeypatch):
    fake_client = FakeGatewayClient(status_error=HTTPException(status_code=404, detail="missing"))
    monkeypatch.setattr("backend.gateway.runtime.get_gateway_client", lambda: fake_client)

    account = Account(
        id=f"acc_{uuid4().hex}",
        xianyu_id="seller_001",
        nickname="卖家",
        cookie=encrypt_secret("cookie2=bar; _m_h5_tk=foo_token"),
    )

    status = await ensure_gateway_connected(account, auto_start_live=True)

    assert status["connected"] is True
    assert status["live_active"] is True
    assert fake_client.connect_calls
    assert fake_client.connect_calls[0]["account_id"] == account.id


@pytest.mark.asyncio
async def test_get_gateway_status_for_account_returns_disconnected_hint(monkeypatch):
    fake_client = FakeGatewayClient(status_error=HTTPException(status_code=404, detail="missing"))
    monkeypatch.setattr("backend.gateway.runtime.get_gateway_client", lambda: fake_client)

    account = Account(
        id=f"acc_{uuid4().hex}",
        xianyu_id="seller_002",
        nickname="卖家",
        cookie=encrypt_secret("cookie2=bar"),
    )

    status = await get_gateway_status_for_account(account)

    assert status["enabled"] is True
    assert status["connected"] is False
    assert "重新连接" in (status["last_error"] or "")


@pytest.mark.asyncio
async def test_send_message_uses_gateway_delivery_and_persists_message(db_session, monkeypatch):
    fake_client = FakeGatewayClient()

    async def fake_ensure_gateway_connected(account, *, auto_start_live=False, raw_cookie=None):
        return {
            "connected": True,
            "live_active": auto_start_live,
            "live_mode": "idle",
        }

    monkeypatch.setattr(message_routes, "get_gateway_client", lambda: fake_client)
    monkeypatch.setattr(message_routes, "ensure_gateway_connected", fake_ensure_gateway_connected)

    suffix = uuid4().hex
    account = Account(
        id=f"acc_{suffix}",
        xianyu_id=f"seller_{suffix}",
        nickname="卖家",
        cookie=encrypt_secret("cookie2=bar"),
    )
    customer = Customer(
        id=f"cust_{suffix}",
        xianyu_id=f"buyer_{suffix}",
        name="买家",
        behavior={},
        preferences={},
    )
    inbound = DBMessage(
        id=f"msg_{suffix}",
        chat_id=f"chat_{suffix}",
        customer_id=customer.id,
        direction="inbound",
        content="这台还在吗",
    )
    db_session.add(account)
    db_session.add(customer)
    db_session.add(inbound)
    db_session.commit()

    try:
        result = await message_routes.send_message(
            message_routes.SendMessage(conversation_id=inbound.chat_id, content="在的，可以验货。"),
            db=db_session,
        )

        outbound = (
            db_session.query(DBMessage)
            .filter(DBMessage.chat_id == inbound.chat_id, DBMessage.direction == "outbound")
            .order_by(DBMessage.created_at.desc())
            .first()
        )

        assert result["status"] == "sent"
        assert result["delivery"] == "live_channel"
        assert outbound is not None
        assert outbound.content == "在的，可以验货。"
        assert fake_client.send_calls[0]["peer_user_id"] == customer.xianyu_id
    finally:
        db_session.query(DBMessage).filter(DBMessage.chat_id == inbound.chat_id).delete(synchronize_session=False)
        db_session.query(Customer).filter(Customer.id == customer.id).delete(synchronize_session=False)
        db_session.query(Account).filter(Account.id == account.id).delete(synchronize_session=False)
        db_session.commit()
