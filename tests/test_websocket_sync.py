"""WebSocket消息同步测试"""
import pytest
import asyncio
import httpx
from httpx import ASGITransport
from backend.api.main import app
from backend.api.routes.auth import create_token
from database import SessionLocal
from backend.websocket.handler import manager


def auth_headers():
    token = create_token("test-user", "test", "operator")
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_websocket_broadcast_on_new_message():
    """测试发送消息时通过WebSocket广播到所有订阅者"""
    transport = ASGITransport(app=app)

    # 模拟两个WebSocket客户端连接
    class MockWebSocket:
        def __init__(self, client_id):
            self.client_id = client_id
            self.messages = []
            self.accepted = False

        async def accept(self):
            self.accepted = True

        async def send_json(self, message):
            self.messages.append(message)

    # 创建模拟连接
    client1 = MockWebSocket("client1")
    client2 = MockWebSocket("client2")

    # 连接到WebSocket管理器
    conversation_id = "test_conversation_1"
    await manager.connect(client1, "client1", "user1")
    await manager.connect(client2, "client2", "user2")

    # 订阅同一会话
    manager.subscribe_chat("client1", conversation_id)
    manager.subscribe_chat("client2", conversation_id)

    # 发送消息
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            "/api/v1/messages/send",
            json={
                "conversation_id": conversation_id,
                "content": "测试消息同步"
            },
            headers=auth_headers()
        )

        assert response.status_code == 200
        result = response.json()
        assert result["status"] == "sent"

    # 验证两个客户端都收到了消息
    await asyncio.sleep(0.1)  # 等待广播完成

    assert len(client1.messages) > 0, "client1 应该收到消息"
    assert len(client2.messages) > 0, "client2 应该收到消息"

    # 验证消息内容
    msg1 = client1.messages[-1]
    msg2 = client2.messages[-1]

    assert msg1["type"] == "new_message"
    assert msg1["chat_id"] == conversation_id
    assert msg1["message"]["content"] == "测试消息同步"
    assert msg1["message"]["sender_type"] == "ai"

    assert msg2["type"] == "new_message"
    assert msg2["chat_id"] == conversation_id
    assert msg2["message"]["content"] == "测试消息同步"
    assert msg2["message"]["sender_type"] == "ai"

    # 清理
    manager.disconnect("client1", "user1")
    manager.disconnect("client2", "user2")


@pytest.mark.asyncio
async def test_websocket_broadcast_on_browser_sync():
    """测试浏览器同步消息时通过WebSocket广播"""
    transport = ASGITransport(app=app)

    # 模拟WebSocket客户端
    class MockWebSocket:
        def __init__(self, client_id):
            self.client_id = client_id
            self.messages = []
            self.accepted = False

        async def accept(self):
            self.accepted = True

        async def send_json(self, message):
            self.messages.append(message)

    mock_client = MockWebSocket("mobile_client")
    conversation_id = "session_test_123"

    # 连接并订阅
    await manager.connect(mock_client, "mobile_client", "mobile_user")
    manager.subscribe_chat("mobile_client", conversation_id)

    # 浏览器同步消息
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http_client:
        # 首先配对设备（需要提供label字段）
        pair_response = await http_client.post(
            "/api/v1/browser-agents/pairings",
            json={"label": "测试浏览器设备"},
            headers=auth_headers()
        )
        assert pair_response.status_code == 200
        pair_code = pair_response.json()["device"]["pair_code"]

        # 声称设备
        claim_response = await http_client.post(
            "/api/v1/browser-agents/agent/claim",
            json={
                "pair_code": pair_code,
                "label": "测试浏览器"
            }
        )
        assert claim_response.status_code == 200
        x_agent_token = claim_response.json()["agent_token"]

        # 同步消息
        sync_response = await http_client.post(
            "/api/v1/browser-agents/agent/sync/messages",
            json={
                "login_profile": {"user_id": "test_user", "main_user_id": "test_main"},
                "web_profile": {"display_name": "测试", "display_nick": "测试昵称"},
                "sessions": [
                    {
                        "session": {
                            "sessionId": conversation_id,
                            "version": 1,
                            "ownerInfo": {"userId": "seller_1", "nick": "卖家"},
                            "userInfo": {"userId": "buyer_1", "nick": "买家"}
                        }
                    }
                ],
                "messages_by_session": {
                    conversation_id: [
                        {
                            "message": {
                                "content": "来自买家的消息",
                                "createAt": "2026-03-26T00:00:00.000Z",
                                "sender": {"uid": "buyer_1"}
                            }
                        }
                    ]
                }
            },
            headers={"X-Agent-Token": x_agent_token}
        )

        assert sync_response.status_code == 200

    # 验证移动端收到了同步的消息
    await asyncio.sleep(0.1)  # 等待广播完成

    assert len(mock_client.messages) > 0, "移动端应该收到同步的消息"

    # 验证消息内容
    synced_msg = mock_client.messages[-1]
    assert synced_msg["type"] == "new_message"
    assert synced_msg["chat_id"] == conversation_id
    assert synced_msg["message"]["sender_type"] == "customer"
    assert "来自买家的消息" in synced_msg["message"]["content"]

    # 清理
    manager.disconnect("mobile_client", "mobile_user")


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
