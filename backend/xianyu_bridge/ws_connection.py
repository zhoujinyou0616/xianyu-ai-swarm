"""
WebSocket 连接 - 闲鱼实时消息通道 (XianyuAutoAgent版本)

使用 websockets 库替代 aiohttp，采用 MD5 签名和 msgpack 解码。
"""

import asyncio
import base64
import json
import random
import time
from dataclasses import dataclass
from typing import Any, Awaitable, Callable

import websockets
from loguru import logger

from .mtop_client import GOOFISH_IM_REFERER, GOOFISH_ORIGIN, GOOFISH_WS_URL, LIVE_APP_KEY, DEFAULT_USER_AGENT, LiveToken
from .utils import trans_cookies, generate_mid, generate_device_id_xianyu, decrypt


# ========== 常量 ==========

GOOFISH_WS_URL = "wss://wss-goofish.dingtalk.com/"
WS_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/133.0.0.0 Safari/537.36 DingTalk(2.1.5) "
    "OS(Windows/10) Browser(Chrome/133.0.0.0) DingWeb/2.1.5 IMPaaS DingWeb/2.1.5"
)

# 心跳配置
HEARTBEAT_INTERVAL = 30  # 发送心跳间隔（秒）
HEARTBEAT_TIMEOUT = 20    # 心跳响应超时（秒）

# Token刷新配置
TOKEN_REFRESH_INTERVAL = 3600  # Token刷新间隔（秒，1小时）
TOKEN_RETRY_INTERVAL = 300     # Token重试间隔（秒，5分钟）

# 重连配置
RECONNECT_DELAY = 5  # 重连延迟（秒）


# ========== 数据类 ==========

@dataclass
class XianyuMessage:
    """闲鱼消息数据类"""
    conversation_id: str
    peer_user_id: str
    content: str
    peer_nickname: str | None = None
    content_type: int = 1  # 1=text
    message_id: str | None = None
    sender_user_id: str | None = None
    created_at: float | None = None
    raw_payload: dict[str, Any] | None = None
    item_id: str | None = None  # 关联的商品 ID
    item_id_source: str | None = None

    def is_inbound(self, seller_user_id: str) -> bool:
        """判断是否为接收的消息"""
        return self.sender_user_id != seller_user_id


# ========== WebSocket 连接 ==========

class GoofishWSConnection:
    """
    闲鱼 WebSocket 实时连接 (XianyuAutoAgent版本)

    使用 websockets 库，MD5 签名，msgpack 解码。
    """

    def __init__(
        self,
        *,
        raw_cookie: str,
        live_token: LiveToken,
        seller_user_id: str,
        on_message: Callable[[XianyuMessage], Awaitable[None]],
        on_self_message: Callable[[XianyuMessage], Awaitable[None]] | None = None,
    ):
        """
        初始化 WebSocket 连接

        Args:
            raw_cookie: 闲鱼 Cookie
            live_token: WebSocket 令牌
            seller_user_id: 卖家用户 ID
            on_message: 消息回调函数
        """
        self.raw_cookie = raw_cookie
        self.live_token = live_token
        self.seller_user_id = seller_user_id
        self.on_message = on_message
        self.on_self_message = on_self_message

        self.cookies = trans_cookies(raw_cookie)
        self.myid = self.cookies.get('unb', '')
        self.device_id = live_token.device_id

        self.ws: websockets.WebSocketClientProtocol | None = None

        # 心跳状态
        self.last_heartbeat_time = 0.0
        self.last_heartbeat_response = 0.0
        self.heartbeat_task: asyncio.Task[None] | None = None

        # Token刷新状态
        self.last_token_refresh_time = 0.0
        self.current_token = live_token.access_token
        self.token_refresh_task: asyncio.Task[None] | None = None
        self.connection_restart_flag = False

        # 停止标志
        self._should_stop = asyncio.Event()

        # 消息处理任务
        self._listen_task: asyncio.Task[None] | None = None

        # 消息去重 & 限频
        self._processed_messages: set[str] = set()
        self._last_reply_time: dict[str, float] = {}

        # 重连回调
        self._on_reconnect: Callable[[], Awaitable[None]] | None = None
        self._watchdog_task: asyncio.Task[None] | None = None

    async def __aenter__(self) -> "GoofishWSConnection":
        """异步上下文管理器入口"""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        """异步上下文管理器出口"""
        await self.stop()

    async def connect(self) -> None:
        """
        建立 WebSocket 连接并注册
        """
        headers = {
            "Cookie": self.raw_cookie,
            "Host": "wss-goofish.dingtalk.com",
            "Connection": "Upgrade",
            "Pragma": "no-cache",
            "Cache-Control": "no-cache",
            "User-Agent": DEFAULT_USER_AGENT,
            "Origin": GOOFISH_ORIGIN,
            "Accept-Encoding": "gzip, deflate, br, zstd",
            "Accept-Language": "zh-CN,zh;q=0.9",
        }

        logger.info(f"Connecting to WebSocket: {GOOFISH_WS_URL}")

        try:
            self.ws = await websockets.connect(GOOFISH_WS_URL, extra_headers=headers)
            logger.info("WebSocket connected")

            # 注册
            await self._register()

            # 初始化时间
            self.last_heartbeat_time = time.time()
            self.last_heartbeat_response = time.time()
            self.last_token_refresh_time = time.time()

            # 启动心跳任务
            self.heartbeat_task = asyncio.create_task(self._heartbeat_loop())

            # 启动token刷新任务
            self.token_refresh_task = asyncio.create_task(self._token_refresh_loop())

            # 启动监听任务
            self._listen_task = asyncio.create_task(self._listen_loop())

            # 启动看门狗（自动重连）
            self._watchdog_task = asyncio.create_task(self._watchdog_loop())

        except Exception as e:
            logger.error(f"WebSocket connection failed: {e}")
            raise

    async def stop(self) -> None:
        """停止 WebSocket 连接"""
        logger.info("Stopping WebSocket connection...")
        self._should_stop.set()

        # 取消所有任务
        for task in [self.heartbeat_task, self.token_refresh_task, self._listen_task, self._watchdog_task]:
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass

        # 关闭 WebSocket
        if self.ws:
            await self.ws.close()

        logger.info("WebSocket stopped")

    async def _register(self) -> None:
        """
        向闲鱼服务器注册 WebSocket 连接
        """
        if not self.ws:
            raise RuntimeError("WebSocket not connected")

        # 1. 注册消息
        msg = {
            "lwp": "/reg",
            "headers": {
                "cache-header": "app-key token ua wv",
                "app-key": LIVE_APP_KEY,
                "token": self.current_token,
                "ua": WS_USER_AGENT,
                "dt": "j",
                "wv": "im:3,au:3,sy:6",
                "sync": "0,0;0;0;",
                "did": self.device_id,
                "mid": generate_mid(),
            }
        }
        await self.ws.send(json.dumps(msg))
        logger.debug("WebSocket registration sent")

        # 等待注册确认
        await asyncio.sleep(1)

        # 2. 同步确认消息
        msg = {
            "lwp": "/r/SyncStatus/ackDiff",
            "headers": {"mid": generate_mid()},
            "body": [
                {
                    "pipeline": "sync",
                    "tooLong2Tag": "PNM,1",
                    "channel": "sync",
                    "topic": "sync",
                    "highPts": 0,
                    "pts": int(time.time() * 1000) * 1000,
                    "seq": 0,
                    "timestamp": int(time.time() * 1000),
                }
            ]
        }
        await self.ws.send(json.dumps(msg))
        logger.debug("WebSocket sync ack sent")

    async def _heartbeat_loop(self) -> None:
        """心跳循环"""
        while not self._should_stop.is_set():
            try:
                await asyncio.sleep(1)

                now = time.time()

                # 检查心跳响应超时
                if (now - self.last_heartbeat_response) > (HEARTBEAT_INTERVAL + HEARTBEAT_TIMEOUT):
                    logger.warning("心跳响应超时，可能连接已断开")
                    break

                # 发送心跳
                if now - self.last_heartbeat_time >= HEARTBEAT_INTERVAL:
                    await self._send_heartbeat()

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"心跳循环出错: {e}")
                break

    async def _send_heartbeat(self) -> None:
        """发送心跳"""
        if not self.ws:
            return

        heartbeat_msg = {
            "lwp": "/h",
            "headers": {
                "mid": generate_mid()
            }
        }
        await self.ws.send(json.dumps(heartbeat_msg))
        self.last_heartbeat_time = time.time()
        logger.debug("心跳包已发送")

    async def _token_refresh_loop(self) -> None:
        """Token刷新循环"""
        while not self._should_stop.is_set():
            try:
                await asyncio.sleep(60)  # 每分钟检查一次

                current_time = time.time()

                # 检查是否需要刷新token
                if current_time - self.last_token_refresh_time >= TOKEN_REFRESH_INTERVAL:
                    logger.info("Token即将过期，准备刷新...")

                    # 标记需要重启连接
                    self.connection_restart_flag = True
                    break

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Token刷新循环出错: {e}")

    async def _listen_loop(self) -> None:
        """监听消息循环"""
        if not self.ws:
            return

        try:
            async for message in self.ws:
                if self._should_stop.is_set():
                    break

                # 检查是否需要重启连接
                if self.connection_restart_flag:
                    logger.info("检测到连接重启标志，准备重新建立连接...")
                    break

                try:
                    message_data = json.loads(message)
                except json.JSONDecodeError:
                    logger.warning(f"消息解析失败: {message[:200]}")
                    continue

                # 处理心跳响应
                if await self._handle_heartbeat_response(message_data):
                    continue

                # 发送ACK
                await self._ack_message(message_data)

                # 处理同步信号
                if self._is_sync_signal(message_data):
                    await self._handle_sync_signal(message_data)

        except websockets.exceptions.ConnectionClosed:
            logger.warning("WebSocket连接已关闭")
        except asyncio.CancelledError:
            pass
        except Exception as e:
            logger.error(f"监听循环出错: {e}")
        finally:
            logger.warning("_listen_loop 退出，WS 连接可能已断开")

    async def _handle_heartbeat_response(self, message_data: dict[str, Any]) -> bool:
        """处理心跳响应"""
        try:
            if (
                isinstance(message_data, dict)
                and "headers" in message_data
                and "mid" in message_data["headers"]
                and "code" in message_data
                and message_data["code"] == 200
            ):
                self.last_heartbeat_response = time.time()
                logger.debug("收到心跳响应")
                return True
        except Exception as e:
            logger.error(f"处理心跳响应出错: {e}")
        return False

    async def _ack_message(self, message_data: dict[str, Any]) -> None:
        """回复消息 ACK"""
        if not self.ws:
            return

        headers = message_data.get("headers") or {}
        mid = headers.get("mid")
        if not mid:
            return

        ack = {
            "code": 200,
            "headers": {
                "mid": mid,
                "sid": headers.get("sid", ""),
            }
        }

        # 复制必要的header
        for key in ("app-key", "ua", "dt"):
            if key in headers:
                ack["headers"][key] = headers[key]

        await self.ws.send(json.dumps(ack))

    @staticmethod
    def _is_sync_signal(message_data: dict[str, Any]) -> bool:
        """判断是否为同步信号"""
        body = message_data.get("body") or {}
        sync_push = body.get("syncPushPackage") or {}
        data = sync_push.get("data")
        return isinstance(data, list) and bool(data)

    async def _handle_sync_signal(self, message_data: dict[str, Any]) -> None:
        """处理同步信号"""
        body = message_data.get("body") or {}
        sync_push = body.get("syncPushPackage") or {}
        data_list = sync_push.get("data") or []

        now = time.time()

        for data in data_list:
            try:
                message = self._parse_sync_message(data)
                if not message:
                    continue

                # 过滤1: 系统消息（内容被方括号包裹如 "[不让操作恢复]"）
                content = message.content.strip()
                if content.startswith("[") and content.endswith("]"):
                    logger.debug(f"跳过系统消息: {content[:50]}")
                    continue

                # 过滤2: 消息去重（相同 message_id 不重复处理）
                msg_key = f"{message.conversation_id}:{message.message_id or content[:50]}"
                if msg_key in self._processed_messages:
                    logger.debug(f"跳过重复消息: {msg_key[:60]}")
                    continue
                self._processed_messages.add(msg_key)
                # 防止内存泄漏：只保留最近 500 条
                if len(self._processed_messages) > 500:
                    self._processed_messages = set(list(self._processed_messages)[-250:])

                # 过滤3: 自己发送的消息（sender_user_id == seller_user_id）
                if not message.is_inbound(self.seller_user_id):
                    logger.debug(f"收到自己发送的消息: {content[:50]}")
                    if self.on_self_message:
                        try:
                            await self.on_self_message(message)
                        except Exception as exc:
                            logger.error(f"处理自己发送的消息失败: {exc}")
                    continue

                # 过滤4: 同一会话 3 秒内不重复回复（防循环，但不阻断正常连续消息）
                last_reply = self._last_reply_time.get(message.conversation_id, 0)
                if now - last_reply < 3:
                    logger.warning(
                        f"会话 {message.conversation_id} 3秒内已回复过，跳过 "
                        f"(间隔 {now - last_reply:.1f}s)"
                    )
                    continue

                self._last_reply_time[message.conversation_id] = now

                # 防止 _last_reply_time 内存泄漏
                if len(self._last_reply_time) > 100:
                    cutoff = now - 300
                    self._last_reply_time = {
                        k: v for k, v in self._last_reply_time.items() if v > cutoff
                    }

                logger.info(f"收到消息: {message.conversation_id} - {content[:50]}")
                await self.on_message(message)
            except Exception as e:
                logger.error(f"处理同步消息失败: {e}")

    @staticmethod
    def _extract_item_id_from_text(source: str, text: Any) -> str | None:
        """Extract item ids from URLs or serialized payload text."""
        import re

        if text is None:
            return None

        raw_text = str(text).strip()
        if not raw_text:
            return None

        patterns = [
            r"(?:itemId|auctionId|item_id|bizId|targetId)=([0-9]{6,})",
            r"(?:itemId|auctionId|item_id|bizId|targetId)[\"':\s/\\]+([0-9]{6,})",
            r"goofish\.com/item-([0-9]{6,})",
            r"fleamarket\.taobao\.com/item\.htm\?id=([0-9]{6,})",
            r"(?:^|[?&])id=([0-9]{6,})",
        ]
        for pattern in patterns:
            match = re.search(pattern, raw_text, re.IGNORECASE)
            if match:
                item_id = match.group(1)
                logger.debug(f"Extracted item_id from {source}: {item_id}")
                return item_id

        return None

    def _extract_item_id(self, message: dict) -> str | None:
        """从 WS 消息原始 payload 提取商品 ID"""
        try:
            import re

            # 1. 从 message["1"] 下直接找 auctionId/itemId 字段
            msg1 = message.get("1", {})
            for key in ["auctionId", "itemId", "item_id", "bizId"]:
                val = msg1.get(key)
                if val and str(val).strip():
                    logger.debug(f"Extracted item_id from 1.{key}: {val}")
                    return str(val).strip()

            # 2. 从 message["1"]["10"] 下找
            msg_10 = msg1.get("10", {})
            for key in ["auctionId", "itemId", "item_id", "bizId", "targetId"]:
                val = msg_10.get(key)
                if val and str(val).strip():
                    logger.debug(f"Extracted item_id from 1.10.{key}: {val}")
                    return str(val).strip()

            # 3. 从 reminderContent 中提取商品链接
            content = msg_10.get("reminderContent", "")
            # 匹配 goofish.com/item-XXXX 或 itemId=XXXX
            for pattern in [
                r"goofish\.com/item-(\d+)",
                r"itemId[=:]\s*(\d+)",
                r"id=(\d+)",
            ]:
                m = re.search(pattern, content)
                if m:
                    logger.debug(f"Extracted item_id from content: {m.group(1)}")
                    return m.group(1)

            # 4. 打印所有键帮助调试（仅首次）
            all_1_keys = list(msg1.keys())
            all_10_keys = list(msg_10.keys())
            logger.debug(f"No item_id found. 1.keys={all_1_keys}, 10.keys={all_10_keys}")

            # 5. 从 chat_id (conversationId) 格式推断 — 闲鱼的 chatId 格式可能是 xxx_itemId_yyy
            chat_id = msg1.get("2", "")
            parts = chat_id.split("_")
            if len(parts) >= 3:
                # 可能的格式: userId_itemId_timestamp
                candidate = parts[1] if len(parts[1]) > 8 else None
                if candidate:
                    logger.debug(f"Possible item_id from chatId parts: {candidate}")

        except Exception as e:
            logger.debug(f"item_id extraction failed: {e}")

        return None

    def _extract_item_id_with_fallbacks(self, message: dict) -> str | None:
        """Use broader URL and nested-payload scanning for product-bound chats."""
        item_id = self._extract_item_id(message)
        if item_id:
            return item_id

        try:
            msg1 = message.get("1", {})
            msg_10 = msg1.get("10", {})

            for field_name in [
                "reminderUrl",
                "url",
                "jumpUrl",
                "targetUrl",
                "link",
                "itemUrl",
                "reminderContent",
            ]:
                item_id = self._extract_item_id_from_text(
                    f"1.10.{field_name}",
                    msg_10.get(field_name),
                )
                if item_id:
                    return item_id

            for field_name in ["url", "jumpUrl", "targetUrl", "link"]:
                item_id = self._extract_item_id_from_text(
                    f"1.{field_name}",
                    msg1.get(field_name),
                )
                if item_id:
                    return item_id

            for source, payload in [("1.10.json", msg_10), ("1.json", msg1)]:
                if not isinstance(payload, dict):
                    continue
                item_id = self._extract_item_id_from_text(
                    source,
                    json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
                )
                if item_id:
                    return item_id
        except Exception as exc:
            logger.debug(f"fallback item_id extraction failed: {exc}")

        return None

    def _parse_sync_message(self, data: dict[str, Any]) -> XianyuMessage | None:
        """
        解析同步消息 (XianyuAutoAgent版本 - 支持msgpack)

        Args:
            data: 同步数据

        Returns:
            XianyuMessage | None: 解析后的消息
        """
        try:
            # 检查是否有data字段
            if "data" not in data:
                logger.debug("同步包中无data字段")
                return None

            # 解密数据 (Base64 → msgpack → JSON)
            encrypted_data = data["data"]
            try:
                # 先尝试Base64解码
                decoded_data = base64.b64decode(encrypted_data).decode("utf-8")
                message = json.loads(decoded_data)
                # 如果成功，说明是纯Base64编码（旧格式）
                logger.debug("收到旧格式消息（Base64 only）")
                return None  # 旧格式消息暂不处理
            except:
                # Base64解码失败，尝试msgpack解密
                decrypted_json = decrypt(encrypted_data)
                message = json.loads(decrypted_json)

            # 判断消息类型
            if not self._is_chat_message(message):
                logger.debug("非聊天消息")
                return None

            # 提取消息内容
            create_time = int(message["1"]["5"])
            send_user_name = message["1"]["10"]["reminderTitle"]
            send_user_id = message["1"]["10"]["senderUserId"]
            send_message = message["1"]["10"]["reminderContent"]

            # 获取会话ID
            chat_id = message["1"]["2"].split('@')[0]

            # 提取 item_id（从 raw_payload 的多个位置尝试）
            item_id = self._extract_item_id_with_fallbacks(message)

            # 时效性验证（过滤5分钟前消息）
            if (time.time() * 1000 - create_time) > 300000:  # 5分钟
                logger.debug("过期消息丢弃")
                return None

            return XianyuMessage(
                conversation_id=chat_id,
                peer_user_id=send_user_id,
                peer_nickname=send_user_name,
                content=send_message,
                content_type=1,
                message_id=message.get("uuid"),
                sender_user_id=send_user_id,
                created_at=create_time / 1000,
                raw_payload=message,
                item_id=item_id,
                item_id_source="payload" if item_id else None,
            )

        except Exception as e:
            logger.error(f"解析同步消息失败: {e}")
            return None

    @staticmethod
    def _is_chat_message(message: dict[str, Any]) -> bool:
        """判断是否为聊天消息"""
        try:
            return (
                isinstance(message, dict)
                and "1" in message
                and isinstance(message["1"], dict)
                and "10" in message["1"]
                and isinstance(message["1"]["10"], dict)
                and "reminderContent" in message["1"]["10"]
            )
        except Exception:
            return False

    async def send_message(self, conversation_id: str, peer_user_id: str, content: str) -> None:
        """
        通过 WebSocket 发送消息

        Args:
            conversation_id: 会话 ID
            peer_user_id: 对方用户 ID
            content: 消息内容
        """
        if not self.ws:
            raise RuntimeError("WebSocket not connected")

        # 构造文本消息payload
        text_payload = {
            "contentType": 1,
            "text": {
                "text": content,
            }
        }
        encoded_text = base64.b64encode(
            json.dumps(text_payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).decode("utf-8")

        msg = {
            "lwp": "/r/MessageSend/sendByReceiverScope",
            "headers": {"mid": generate_mid()},
            "body": [
                {
                    "uuid": f"-{int(time.time() * 1000)}{random.randint(1000, 9999)}",
                    "cid": f"{conversation_id}@goofish",
                    "conversationType": 1,
                    "content": {
                        "contentType": 101,
                        "custom": {
                            "type": 1,
                            "data": encoded_text,
                        }
                    },
                    "redPointPolicy": 0,
                    "extension": {"extJson": "{}"},
                    "ctx": {"appVersion": "1.0", "platform": "web"},
                    "mtags": {},
                    "msgReadStatusSetting": 1,
                },
                {
                    "actualReceivers": [
                        f"{peer_user_id}@goofish",
                        f"{self.seller_user_id}@goofish",
                    ]
                }
            ]
        }

        await self.ws.send(json.dumps(msg))
        logger.debug(f"消息已发送: {conversation_id} - {content[:50]}")

    async def _watchdog_loop(self) -> None:
        """看门狗：监控心跳和监听任务，断线自动重连"""
        while not self._should_stop.is_set():
            await asyncio.sleep(15)  # 每 15 秒检查一次
            if self._should_stop.is_set():
                break

            # 检查监听任务是否还活着
            if self._listen_task and self._listen_task.done():
                logger.warning("[Watchdog] 监听任务已退出，尝试重连...")
                await self._reconnect()
                break

            # 检查心跳任务是否还活着
            if self.heartbeat_task and self.heartbeat_task.done():
                logger.warning("[Watchdog] 心跳任务已退出，尝试重连...")
                await self._reconnect()
                break

    async def _reconnect(self) -> None:
        """重连 WebSocket"""
        if self._should_stop.is_set():
            return

        logger.info("开始重连 WebSocket...")
        try:
            # 关闭旧连接
            if self.ws:
                try:
                    await self.ws.close()
                except Exception:
                    pass

            # 重置状态
            self.connection_restart_flag = False

            # 重新连接
            await self.connect()
            logger.info("WebSocket 重连成功")
        except Exception as e:
            logger.error(f"WebSocket 重连失败: {e}")
            # 5 秒后重试
            if not self._should_stop.is_set():
                await asyncio.sleep(RECONNECT_DELAY)
                asyncio.create_task(self._reconnect())

    async def listen_forever(self) -> None:
        """永久监听（阻塞模式）"""
        if self._listen_task:
            await self._listen_task
