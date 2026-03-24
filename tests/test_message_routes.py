from datetime import datetime, timedelta

import httpx
import pytest

from backend.api.main import app
from backend.api.routes.auth import create_token
from database import Customer, Message, SessionLocal


def auth_headers():
    token = create_token("test-admin", "admin", "admin")
    return {"Authorization": f"Bearer {token}"}


def clear_message_tables():
    db = SessionLocal()
    try:
        db.query(Message).delete()
        db.query(Customer).delete()
        db.commit()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_conversations_are_split_by_customer_and_read_state_updates():
    clear_message_tables()
    db = SessionLocal()
    try:
        customer_a = Customer(
            id="customer_a",
            xianyu_id="buyer_a",
            name="张三",
            behavior={},
            preferences={},
            purchase_history=[],
        )
        customer_b = Customer(
            id="customer_b",
            xianyu_id="buyer_b",
            name="李四",
            behavior={},
            preferences={},
            purchase_history=[],
        )
        db.add_all([customer_a, customer_b])
        now = datetime.utcnow()
        db.add_all(
            [
                Message(
                    id="a_1",
                    chat_id="chat_a",
                    customer_id=customer_a.id,
                    direction="inbound",
                    content="这台还在吗",
                    sentiment=None,
                    created_at=now - timedelta(minutes=3),
                ),
                Message(
                    id="a_2",
                    chat_id="chat_a",
                    customer_id=customer_a.id,
                    direction="outbound",
                    content="在的，可以验货。",
                    sentiment="read",
                    created_at=now - timedelta(minutes=2),
                ),
                Message(
                    id="b_1",
                    chat_id="chat_b",
                    customer_id=customer_b.id,
                    direction="inbound",
                    content="包邮吗",
                    sentiment="read",
                    created_at=now - timedelta(minutes=1),
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        conversations_response = await client.get(
            "/api/v1/messages/conversations",
            headers=auth_headers(),
        )
        assert conversations_response.status_code == 200
        conversations = conversations_response.json()["conversations"]
        assert len(conversations) == 2
        assert {item["customer_name"] for item in conversations} == {"张三", "李四"}
        chat_a = next(item for item in conversations if item["id"] == "chat_a")
        chat_b = next(item for item in conversations if item["id"] == "chat_b")
        assert chat_a["unread_count"] == 1
        assert chat_b["unread_count"] == 0

        messages_response = await client.get(
            "/api/v1/messages/conversations/chat_a/messages",
            headers=auth_headers(),
        )
        assert messages_response.status_code == 200
        payload = messages_response.json()
        assert payload["total"] == 2

        updated_conversations_response = await client.get(
            "/api/v1/messages/conversations",
            headers=auth_headers(),
        )
        assert updated_conversations_response.status_code == 200
        updated_chat_a = next(
            item
            for item in updated_conversations_response.json()["conversations"]
            if item["id"] == "chat_a"
        )
        assert updated_chat_a["unread_count"] == 0
