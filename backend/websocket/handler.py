"""
WebSocket 处理器
实现消息实时推送
"""

from fastapi import WebSocket, WebSocketDisconnect
from typing import Dict, List, Optional, Set
from loguru import logger
import asyncio
import json
from datetime import datetime


class ConnectionManager:
    """WebSocket 连接管理器"""
    
    def __init__(self):
        # 存储活跃连接: {client_id: WebSocket}
        self.active_connections: Dict[str, WebSocket] = {}
        # 存储会话订阅: {chat_id: Set[client_id]}
        self.chat_subscriptions: Dict[str, Set[str]] = {}
        # 存储用户连接: {user_id: Set[client_id]}
        self.user_connections: Dict[str, Set[str]] = {}
        
        logger.info("✅ WebSocket 连接管理器初始化完成")
    
    async def connect(self, websocket: WebSocket, client_id: str, user_id: str = None):
        """
        接受新连接
        
        Args:
            websocket: WebSocket 连接
            client_id: 客户端唯一标识
            user_id: 用户 ID（可选）
        """
        await websocket.accept()
        self.active_connections[client_id] = websocket
        
        # 记录用户连接
        if user_id:
            if user_id not in self.user_connections:
                self.user_connections[user_id] = set()
            self.user_connections[user_id].add(client_id)
        
        logger.info(f"✅ WebSocket 连接建立: client_id={client_id}, user_id={user_id}")
        
        # 发送连接成功消息
        await self.send_personal_message(
            client_id,
            {
                "type": "connection_established",
                "client_id": client_id,
                "timestamp": datetime.now().isoformat()
            }
        )
    
    def disconnect(self, client_id: str, user_id: str = None):
        """
        断开连接
        
        Args:
            client_id: 客户端标识
            user_id: 用户 ID（可选）
        """
        # 移除连接
        if client_id in self.active_connections:
            del self.active_connections[client_id]
        
        # 移除用户连接记录
        if user_id and user_id in self.user_connections:
            self.user_connections[user_id].discard(client_id)
            if not self.user_connections[user_id]:
                del self.user_connections[user_id]
        
        # 移除会话订阅
        for chat_id in list(self.chat_subscriptions.keys()):
            self.chat_subscriptions[chat_id].discard(client_id)
            if not self.chat_subscriptions[chat_id]:
                del self.chat_subscriptions[chat_id]
        
        logger.info(f"👋 WebSocket 连接断开: client_id={client_id}")
    
    async def send_personal_message(self, client_id: str, message: dict):
        """
        发送个人消息
        
        Args:
            client_id: 客户端标识
            message: 消息内容
        """
        if client_id in self.active_connections:
            try:
                await self.active_connections[client_id].send_json(message)
            except Exception as e:
                logger.error(f"❌ 发送消息失败: {e}")
    
    async def broadcast(self, message: dict):
        """
        广播消息给所有连接
        
        Args:
            message: 消息内容
        """
        for client_id in self.active_connections:
            await self.send_personal_message(client_id, message)
    
    async def broadcast_to_chat(self, chat_id: str, message: dict):
        """
        广播消息到指定会话的所有订阅者
        
        Args:
            chat_id: 会话 ID
            message: 消息内容
        """
        if chat_id in self.chat_subscriptions:
            for client_id in self.chat_subscriptions[chat_id]:
                await self.send_personal_message(client_id, message)
    
    async def broadcast_to_user(self, user_id: str, message: dict):
        """
        广播消息到指定用户的所有连接
        
        Args:
            user_id: 用户 ID
            message: 消息内容
        """
        if user_id in self.user_connections:
            for client_id in self.user_connections[user_id]:
                await self.send_personal_message(client_id, message)
    
    def subscribe_chat(self, client_id: str, chat_id: str):
        """
        订阅会话
        
        Args:
            client_id: 客户端标识
            chat_id: 会话 ID
        """
        if chat_id not in self.chat_subscriptions:
            self.chat_subscriptions[chat_id] = set()
        self.chat_subscriptions[chat_id].add(client_id)
        logger.info(f"📥 订阅会话: client_id={client_id}, chat_id={chat_id}")
    
    def unsubscribe_chat(self, client_id: str, chat_id: str):
        """
        取消订阅会话
        
        Args:
            client_id: 客户端标识
            chat_id: 会话 ID
        """
        if chat_id in self.chat_subscriptions:
            self.chat_subscriptions[chat_id].discard(client_id)
            if not self.chat_subscriptions[chat_id]:
                del self.chat_subscriptions[chat_id]
    
    async def notify_new_message(
        self,
        chat_id: str,
        message_id: str,
        content: str,
        sender_type: str
    ):
        """
        通知新消息
        
        Args:
            chat_id: 会话 ID
            message_id: 消息 ID
            content: 消息内容
            sender_type: 发送者类型 (customer/ai)
        """
        notification = {
            "type": "new_message",
            "chat_id": chat_id,
            "message": {
                "id": message_id,
                "content": content,
                "sender_type": sender_type,
                "timestamp": datetime.now().isoformat()
            }
        }
        
        await self.broadcast_to_chat(chat_id, notification)
        logger.info(f"📤 新消息通知: chat_id={chat_id}")
    
    async def notify_ai_reply(
        self,
        chat_id: str,
        message_id: str,
        content: str,
        confidence: float
    ):
        """
        通知 AI 回复
        
        Args:
            chat_id: 会话 ID
            message_id: 消息 ID
            content: 消息内容
            confidence: 置信度
        """
        notification = {
            "type": "ai_reply",
            "chat_id": chat_id,
            "message": {
                "id": message_id,
                "content": content,
                "confidence": confidence,
                "timestamp": datetime.now().isoformat()
            }
        }
        
        await self.broadcast_to_chat(chat_id, notification)
        logger.info(f"🤖 AI 回复通知: chat_id={chat_id}")

    async def notify_conversation_alert(
        self,
        *,
        chat_id: str,
        customer_name: str,
        customer_level: str,
        unread_count: int,
        message_id: str,
        content: str,
        automation: Optional[dict] = None,
    ):
        notification = {
            "type": "conversation_notification",
            "chat_id": chat_id,
            "conversation": {
                "id": chat_id,
                "customer_name": customer_name,
                "customer_level": customer_level,
                "unread_count": unread_count,
            },
            "message": {
                "id": message_id,
                "content": content,
                "sender_type": "customer",
                "timestamp": datetime.now().isoformat(),
            },
            "automation": automation or {},
        }

        await self.broadcast(notification)
        await self.broadcast_to_chat(chat_id, notification)
        logger.info(f"🔔 会话提醒已广播: chat_id={chat_id}")
    
    def get_connection_count(self) -> int:
        """获取连接数"""
        return len(self.active_connections)
    
    def get_chat_subscriber_count(self, chat_id: str) -> int:
        """获取会话订阅者数量"""
        return len(self.chat_subscriptions.get(chat_id, set()))


# 全局连接管理器
manager = ConnectionManager()


async def websocket_handler(
    websocket: WebSocket,
    client_id: str,
    user_id: str = None
):
    """
    WebSocket 处理器
    
    Args:
        websocket: WebSocket 连接
        client_id: 客户端标识
        user_id: 用户 ID
    """
    await manager.connect(websocket, client_id, user_id)
    
    try:
        while True:
            # 接收消息
            data = await websocket.receive_text()
            
            try:
                message = json.loads(data)
                await process_websocket_message(client_id, message)
            except json.JSONDecodeError:
                await manager.send_personal_message(
                    client_id,
                    {
                        "type": "error",
                        "message": "无效的 JSON 格式"
                    }
                )
    
    except WebSocketDisconnect:
        manager.disconnect(client_id, user_id)
    except Exception as e:
        logger.error(f"❌ WebSocket 错误: {e}")
        manager.disconnect(client_id, user_id)


async def process_websocket_message(client_id: str, message: dict):
    """
    处理 WebSocket 消息
    
    Args:
        client_id: 客户端标识
        message: 消息内容
    """
    message_type = message.get("type")
    
    if message_type == "subscribe_chat":
        # 订阅会话
        chat_id = message.get("chat_id")
        if chat_id:
            manager.subscribe_chat(client_id, chat_id)
            await manager.send_personal_message(
                client_id,
                {
                    "type": "subscribed",
                    "chat_id": chat_id
                }
            )
    
    elif message_type == "unsubscribe_chat":
        # 取消订阅会话
        chat_id = message.get("chat_id")
        if chat_id:
            manager.unsubscribe_chat(client_id, chat_id)
            await manager.send_personal_message(
                client_id,
                {
                    "type": "unsubscribed",
                    "chat_id": chat_id
                }
            )
    
    elif message_type == "ping":
        # 心跳检测
        await manager.send_personal_message(
            client_id,
            {
                "type": "pong",
                "timestamp": datetime.now().isoformat()
            }
        )
    
    else:
        # 未知消息类型
        await manager.send_personal_message(
            client_id,
            {
                "type": "error",
                "message": f"未知的消息类型: {message_type}"
            }
        )


# 测试代码
async def test_connection_manager():
    """测试连接管理器"""
    print("\n🧪 测试 WebSocket 连接管理器...")
    
    # 创建模拟 WebSocket
    class MockWebSocket:
        def __init__(self):
            self.messages = []
        
        async def accept(self):
            pass
        
        async def send_json(self, message):
            self.messages.append(message)
            print(f"   发送消息: {message}")
        
        async def receive_text(self):
            await asyncio.sleep(0.1)
            return '{"type": "ping"}'
    
    test_manager = ConnectionManager()
    
    # 测试连接
    ws = MockWebSocket()
    await test_manager.connect(ws, "client_1", "user_1")
    
    # 测试订阅
    test_manager.subscribe_chat("client_1", "chat_1")
    
    # 测试广播
    await test_manager.broadcast_to_chat("chat_1", {
        "type": "test",
        "message": "测试消息"
    })
    
    # 测试断开
    test_manager.disconnect("client_1", "user_1")
    
    print("✅ 连接管理器测试通过")


if __name__ == "__main__":
    asyncio.run(test_connection_manager())
