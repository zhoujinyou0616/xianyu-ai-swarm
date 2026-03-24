from datetime import datetime

import pytest
import httpx

from backend.api.main import app
from backend.api.routes.auth import create_token
from database import BrowserAgentDevice, BrowserAgentTask, Customer, Message, Product, SessionLocal


def auth_headers():
    token = create_token("test-admin", "admin", "admin")
    return {"Authorization": f"Bearer {token}"}


def clear_browser_agent_tables():
    db = SessionLocal()
    try:
        db.query(Message).delete()
        db.query(Product).delete()
        db.query(Customer).delete()
        db.query(BrowserAgentTask).delete()
        db.query(BrowserAgentDevice).delete()
        db.commit()
    finally:
        db.close()


@pytest.mark.asyncio
async def test_agent_sync_without_message_id_is_deduplicated_by_fallback_signature():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    payload = {
        "login_profile": {"user_id": "merchant_1", "main_user_id": "merchant_1"},
        "web_profile": {"display_name": "店主", "display_nick": "店主"},
        "sessions": [
            {
                "session": {
                    "sessionId": "session_dedupe",
                    "version": 1,
                    "sessionType": 1,
                    "ownerInfo": {"userId": "merchant_1", "nick": "店主", "fishNick": "店主"},
                    "userInfo": {"userId": "buyer_dedupe", "nick": "王五", "fishNick": "王五"},
                },
                "message": {"summary": {"unread": 1, "summary": "在吗"}},
            }
        ],
        "messages_by_session": {
            "session_dedupe": [
                {
                    "message": {
                        "sender": {"uid": "buyer_dedupe"},
                        "content": {"text": "在吗", "contentType": 1},
                        "createAt": 1710000002000,
                    }
                }
            ]
        },
        "current_url": "https://www.goofish.com/im",
        "page_title": "聊天_闲鱼",
        "login_state": "logged_in",
    }

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "去重设备"},
        )
        pair_code = create_response.json()["device"]["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={"pair_code": pair_code, "platform": "macos", "app_version": "0.1.0"},
        )
        agent_token = claim_response.json()["agent_token"]
        headers = {"X-Agent-Token": agent_token}

        first_sync = await client.post(
            "/api/v1/browser-agents/agent/sync/messages",
            headers=headers,
            json=payload,
        )
        second_sync = await client.post(
            "/api/v1/browser-agents/agent/sync/messages",
            headers=headers,
            json=payload,
        )

        assert first_sync.status_code == 200
        assert second_sync.status_code == 200

    db = SessionLocal()
    try:
        messages = db.query(Message).filter(Message.chat_id == "session_dedupe").all()
        assert len(messages) == 1
        assert messages[0].content == "在吗"
    finally:
        db.close()


@pytest.mark.asyncio
async def test_pair_claim_and_complete_task_flow():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "测试电脑"},
        )
        assert create_response.status_code == 200
        pair_device = create_response.json()["device"]
        assert pair_device["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={
                "pair_code": pair_device["pair_code"],
                "label": "测试电脑",
                "platform": "macos",
                "app_version": "0.1.0",
            },
        )
        assert claim_response.status_code == 200
        claim_payload = claim_response.json()
        agent_token = claim_payload["agent_token"]
        device_id = claim_payload["device"]["id"]

        task_response = await client.post(
            f"/api/v1/browser-agents/devices/{device_id}/tasks",
            headers=auth_headers(),
            json={"task_type": "check_login_state", "payload": {}},
        )
        assert task_response.status_code == 200

        next_task_response = await client.get(
            "/api/v1/browser-agents/agent/tasks/next",
            headers={"X-Agent-Token": agent_token},
        )
        assert next_task_response.status_code == 200
        task = next_task_response.json()["task"]
        assert task["status"] == "in_progress"
        assert task["task_type"] == "check_login_state"

        complete_response = await client.post(
            f"/api/v1/browser-agents/agent/tasks/{task['id']}/result",
            headers={"X-Agent-Token": agent_token},
            json={
                "status": "completed",
                "result": {"login_state": "logged_in"},
                "current_url": "https://www.goofish.com/im",
                "page_title": "闲鱼",
                "login_state": "logged_in",
            },
        )
        assert complete_response.status_code == 200
        assert complete_response.json()["task"]["status"] == "completed"

        devices_response = await client.get("/api/v1/browser-agents/devices", headers=auth_headers())
        assert devices_response.status_code == 200
        devices = devices_response.json()["devices"]
        assert len(devices) == 1
        assert devices[0]["login_state"] == "logged_in"


@pytest.mark.asyncio
async def test_agent_heartbeat_updates_device_status():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "心跳设备"},
        )
        pair_code = create_response.json()["device"]["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={"pair_code": pair_code, "platform": "windows", "app_version": "0.1.1"},
        )
        agent_token = claim_response.json()["agent_token"]

        heartbeat_response = await client.post(
            "/api/v1/browser-agents/agent/heartbeat",
            headers={"X-Agent-Token": agent_token},
            json={
                "current_url": "https://www.goofish.com/im",
                "page_title": "闲鱼消息",
                "login_state": "logged_in",
            },
        )
        assert heartbeat_response.status_code == 200
        assert heartbeat_response.json()["device"]["status"] == "online"
        assert heartbeat_response.json()["device"]["login_state"] == "logged_in"


@pytest.mark.asyncio
async def test_agent_sync_messages_ingests_records():
    clear_browser_agent_tables()
    transport = httpx.ASGITransport(app=app)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "同步设备"},
        )
        pair_code = create_response.json()["device"]["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={"pair_code": pair_code, "platform": "macos", "app_version": "0.1.0"},
        )
        agent_token = claim_response.json()["agent_token"]

        sync_response = await client.post(
            "/api/v1/browser-agents/agent/sync/messages",
            headers={"X-Agent-Token": agent_token},
            json={
                "login_profile": {"user_id": "merchant_1", "main_user_id": "merchant_1"},
                "web_profile": {"display_name": "店主", "display_nick": "店主"},
                "sessions": [
                    {
                        "session": {
                            "sessionId": "session_1",
                            "version": 12,
                            "sessionType": 1,
                            "ownerInfo": {"userId": "merchant_1", "nick": "店主", "fishNick": "店主"},
                            "userInfo": {"userId": "buyer_1", "nick": "张三", "fishNick": "张三"},
                        },
                        "message": {"summary": {"unread": 1, "summary": "这台还在吗"}},
                    }
                ],
                "messages_by_session": {
                    "session_1": [
                        {
                            "messageId": "msg_2",
                            "message": {
                                "sender": {"uid": "buyer_1"},
                                "content": {"text": "最低多少", "contentType": 1},
                                "createAt": 1710000001000,
                            },
                        },
                        {
                            "messageId": "msg_1",
                            "message": {
                                "sender": {"uid": "buyer_1"},
                                "content": {"text": "这台还在吗", "contentType": 1},
                                "createAt": 1710000000000,
                            },
                        }
                    ]
                },
                "item_details_by_id": {
                    "12345678901": {
                        "itemDO": {
                            "title": "iPhone 15 Pro",
                            "soldPrice": "5999",
                            "desc": "国行全新未拆封",
                            "categoryName": "手机",
                            "itemStatus": "active",
                        }
                    }
                },
                "current_url": "https://www.goofish.com/im",
                "page_title": "聊天_闲鱼",
                "login_state": "logged_in",
                "request_context": {"origin": "https://www.goofish.com"},
            },
        )
        assert sync_response.status_code == 200
        payload = sync_response.json()
        assert payload["summary"]["sessions_total"] == 1
        assert payload["summary"]["messages_total"] == 2
        assert payload["summary"]["products_total"] == 1

        db = SessionLocal()
        try:
            assert db.query(Customer).count() == 1
            assert db.query(Message).count() == 2
            assert db.query(Product).count() == 1
            customer = db.query(Customer).first()
            assert customer is not None
            assert customer.xianyu_id == "buyer_1"
            assert customer.name == "张三"

            messages = db.query(Message).order_by(Message.created_at.desc()).all()
            assert messages[0].content == "最低多少"
            assert messages[0].sentiment is None
            assert messages[1].content == "这台还在吗"
            assert messages[1].sentiment == "read"
        finally:
            db.close()


@pytest.mark.asyncio
async def test_agent_sync_messages_relinks_existing_session_and_normalizes_unread():
    clear_browser_agent_tables()
    db = SessionLocal()
    try:
        placeholder = Customer(
            id="placeholder_customer",
            xianyu_id="session:session_1",
            name="未知会话",
            preferences={"xianyu_session_id": "session_1", "raw_session": {}},
            behavior={},
            purchase_history=[],
        )
        db.add(placeholder)
        db.add_all(
            [
                Customer(
                    id="system_customer",
                    xianyu_id="session:system_1",
                    name="未知会话",
                    preferences={
                        "xianyu_session_id": "system_1",
                        "raw_session": {
                            "session": {
                                "sessionId": "system_1",
                                "userInfo": {"userId": "100", "nick": "系统消息", "type": 10},
                            }
                        },
                    },
                    behavior={},
                    purchase_history=[],
                ),
                Message(
                    id="legacy_1",
                    chat_id="session_1",
                    customer_id=placeholder.id,
                    direction="inbound",
                    content="旧消息 1",
                    sentiment=None,
                    created_at=datetime.fromtimestamp(1700000000),
                ),
                Message(
                    id="legacy_2",
                    chat_id="session_1",
                    customer_id=placeholder.id,
                    direction="inbound",
                    content="旧消息 2",
                    sentiment=None,
                    created_at=datetime.fromtimestamp(1700000001),
                ),
                Message(
                    id="system_msg_1",
                    chat_id="system_1",
                    customer_id="system_customer",
                    direction="inbound",
                    content="系统通知",
                    sentiment=None,
                    created_at=datetime.fromtimestamp(1700000002),
                ),
            ]
        )
        db.commit()
    finally:
        db.close()

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        create_response = await client.post(
            "/api/v1/browser-agents/pairings",
            headers=auth_headers(),
            json={"label": "归并设备"},
        )
        pair_code = create_response.json()["device"]["pair_code"]

        claim_response = await client.post(
            "/api/v1/browser-agents/agent/claim",
            json={"pair_code": pair_code, "platform": "macos", "app_version": "0.1.0"},
        )
        agent_token = claim_response.json()["agent_token"]

        sync_response = await client.post(
            "/api/v1/browser-agents/agent/sync/messages",
            headers={"X-Agent-Token": agent_token},
            json={
                "login_profile": {"user_id": "merchant_1", "main_user_id": "merchant_1"},
                "web_profile": {"display_name": "店主", "display_nick": "店主"},
                "sessions": [
                    {
                        "session": {
                            "sessionId": "session_1",
                            "version": 20,
                            "sessionType": 1,
                            "ownerInfo": {"userId": "merchant_1", "nick": "店主", "fishNick": "店主"},
                            "userInfo": {"userId": "buyer_1", "nick": "张三", "fishNick": "张三"},
                        },
                        "message": {"summary": {"unread": 1, "summary": "最低多少"}},
                    }
                ],
                "messages_by_session": {
                    "session_1": [
                        {
                            "messageId": "msg_newest",
                            "message": {
                                "sender": {"uid": "buyer_1"},
                                "content": {"text": "最低多少", "contentType": 1},
                                "createAt": 1710000003000,
                            },
                        },
                        {
                            "messageId": "msg_middle",
                            "message": {
                                "sender": {"uid": "buyer_1"},
                                "content": {"text": "这台还在吗", "contentType": 1},
                                "createAt": 1710000002000,
                            },
                        },
                    ]
                },
                "item_details_by_id": {},
                "current_url": "https://www.goofish.com/im",
                "page_title": "聊天_闲鱼",
                "login_state": "logged_in",
            },
        )
        assert sync_response.status_code == 200

    db = SessionLocal()
    try:
        customers = db.query(Customer).all()
        assert len(customers) == 1
        customer = customers[0]
        assert customer.xianyu_id == "buyer_1"
        assert customer.name == "张三"

        messages = db.query(Message).filter(Message.chat_id == "session_1").all()
        assert {message.customer_id for message in messages} == {customer.id}
        by_id = {message.id: message for message in messages}
        assert by_id["msg_newest"].sentiment is None
        assert by_id["msg_middle"].sentiment == "read"
        assert by_id["legacy_2"].sentiment == "read"
        assert by_id["legacy_1"].sentiment == "read"
        assert db.query(Message).filter(Message.chat_id == "system_1").count() == 0
    finally:
        db.close()
