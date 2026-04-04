# Xianyu Sovereign Swarm · Implementation Plan

> This document guides the coding agent step by step.
> Target: Phase 1 MVP — Connect to Xianyu, receive messages, AI auto-reply, send back
> Estimated time: 4-6 hours of coding agent work

---

## Prerequisites

The coding agent needs:
1. Python 3.12+ (already in venv)
2. Node.js for PM2
3. LLM API key (for qwen-flash or similar)
4. Xianyu Cookie (for testing)
5. Redis is NOT required

---

## Task 1: Create project structure

Create the following directory structure under `D:\gitwork\xianyu-ai-swarm\`:

```
xianyu_bridge/
├── __init__.py
├── main.py
├── account_manager.py
├── ws_connection.py
├── mtop_client.py
├── cookie_guard.py
├── openclaw_adapter.py
├── http_api.py
├── db.py
├── config.py
├── pipeline/
│   ├── __init__.py
│   ├── router.py
│   ├── fast_reply.py
│   ├── negotiation.py
│   ├── memory.py
│   └── Sender.py
├── llm/
│   ├── __init__.py
│   ├── provider.py
│   └── prompts/
│       ├── fast_reply.txt
│       ├── negotiate.txt
│       └── classify.txt
```

Also create:
```
ecosystem.config.js
```

---

## Task 2: Database Layer (db.py)

Migrate from existing `database.py`. Keep the SQLAlchemy models but simplify:

```python
# xianyu_bridge/db.py
# Keep: Customer, Message, Product models from existing database.py
# Add: accounts table (from existing but simplified)
# Add: negotiations table
# Use: SQLite with WAL mode
# Provide: get/Update helper functions used by pipeline

Key functions:
- init_db(path) -> create tables if not exist
- get_or_create_customer(account_id, peer_user_id) -> Customer
- save_message(account_id, conversation_id; peer_user_id; direction; content; ...) -> Message
- update_customer_tags(customer_id; tags)
- save_negotiation(account_id; ...) -> Negotiation
- get_customer_profile(customer_id) -> Dict
- get_recent_messages(conversation_id; limit=20) -> List[Message]
- get_account(account_id) -> Optional[Account]
- save_account(account) -> Account
```

---

## Task 3: Cookie Guard (cookie_guard.py)

```python
# xianyu_bridge/cookie_guard.py
# Responsible for Cookie lifecycle management

Key Functions:
- validate_cookie(raw_cookie: str) -> CookieStatus
  - Creates a temporary mtop client
  - Calls fetch_profile
  - Returns {ok: bool, user_id: str, expires_estimate: datetime}

- estimate_expiry(raw_cookie: str) -> datetime
  - Based on cookie timestamp fields if available
  - Default: 7 days from now

- is_expiring_soon(account, threshold_days=3) -> bool
```

---

## Task 4: mtop Client (mtop_client.py)

Migrate from `backend/xianyu/service.py` and `services/xianyu_Gateway/protocol.py`.

```python
# Xianyu_bridge/mtop_client.py
# Migrate the following from existing code:
# - GoofishMtopClient class (from protocol.py)
# - XianyuAPI session methods (from service.py)
# - All mtop API call logic

Key Class: GoofishMtopClient
  - __init__(raw_cookie: str)
  - async call(api, version, data) -> Dict
  - async fetch_profile() -> Dict
  - async fetch_live_token(device_id) -> LiveToken
  - async fetch_sessions(limit) -> List
  - async fetch_messages(conversation_id, limit) -> List
  - async send_message_http(conversation_id, peer_user_id; content) -> Dict

Migrate Strategy:
- Copy GoofishMtopClient from protocol.py (lines 81-170)
- Copy helper functions from service.py:
  - parse_cookie_map
  - make_h5_sign
  - extract conversation/Message parsing logic
- Keep all constants: GOOFISH_ORIGIN, MTOP_APP_KEY, etc.
- Remove SQLAlchemy dependencies (this module is pure HTTP)
```

---

## Task 5: WS Connection (ws_connection.py)

Migrate from `Services/xianyu_Gateway/protocol.py` GoofishLiveClient.

```python
# Xianyu_bridge/ws_connection.py
# Migrate GoofishLiveClient (from protocol.py lines ~200-428)

Key Class: GoofishLiveClient
  - __init__(raw_cookie, live_token; seller_user_id; on_message_callback)
  - async __aenter__() / __aexit__()
  - async register()
  - async send_message(conversation_id; peer_user_id; content)
  - async listen_forever()
  - async _heartbeat_loop()
  - async _ack_message(payload)

Migrate Strategy:
- Copy GoofishLiveClient from protocol.py
- CHANGE: Instead of on_sync_signal callback, use on_message callback
  that receives parsed message objects
- Add message parsing:
  - Parse incoming WS messages into structured objects
  - Extract conversation_id, peer_user_id, content from raw payload
  - Return XianyuMessage dataclass

Data Class:
@dataclass
class XianyuMessage:
    account_id: str
    conversation_id: str
    peer_user_id: str
    content: str
    content_type: int  # 1=text
    timestamp: datetime
    raw_payload: dict  # for debugging
```

---

## Task 6: Account Manager (account_manager.py)

Migrate from `Services/xianyu_Gateway/manager.py` but significantly simplified.

```python
# Xianyu_bridge/account_manager.py

Key Class: AccountManager
  - manages multiple AccountSlots
  - each slot is independent with own WS connection

Key Class: AccountSlot
  - account_id, raw_cookie, seller_user_id
  - ws: Optional[GoofishLiveClient]
  - mtop: Optional[GoofishMtopClient]
  - connected: bool
  - live_active: bool
  - manual_conversations: Set[str]  #人工接管的会话
  - last_message_at: Optional[datetime]
  
  Key Methods:
  - async start()
    1. Validate cookie via cookie_guard
    2. Create mtop client
    3. Fetch profile -> get seller_user_id
    4. Fetch live token
    5. Create and connect GoofishLiveClient
    6. Start listen loop in background task
    7. Register on_message callback -> pipeline.process()
    
  - async stop()
  - async send_message(conversation_id; peer_user_id; Content)
  - set_manual_mode(conversation_id; Manual: bool)
  - get_status() -> Dict

Key Methods (AccountManager):
  - async start_account(account_id; raw_cookie)
  - async stop_account(account_id)
  - get_slot(account_id) -> AccountSlot
  - async start_all() / stop_all()
  - get_all_status() -> Dict[str, Dict]

Migrate Strategy:
- Take state management from manager.py
- Remove Redis dependency
- Remove sync_to_db logic (pipeline handles it)
- Keep WS lifecycle management
- Keep reconnection logic with exponential backoff
```

---

## Task 7: LLM Provider (llm/Provider.py)

New code. Simple OpenAI-compatible async client.

```python
# Xianyu_bridge/llm/Provider.py

Key Class: LLMProvider
  - __init__(base_url; api_key; model_fast; model_deep)
  - Uses AsyncOpenAI
  
  - async generate_fast(messages, temperature=0.3) -> str
    # Uses model_fast (e.g., Qwen-flash)
    # Max tokens: 300
    # Timeout: 5s
    
  - async generate_deep(messages, temperature=0.7) -> str
    # Uses model_deep (e.g., Qwen-plus)
    # Max tokens: 500
    # Timeout: 10s
    
  - async classify(messages) -> str
    # Uses model_fast
    # Expects JSON output
    # Max tokens: 50
    # Timeout: 3s

Constants:
  DEFAULT_FAST_MODEL = "qwen-flash"
  DEFAULT_DEEP_MODEL = "qwen-plus"
  DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
```

---

## Task 8: Prompts (llm/prompts/*.txt)

Create 3 prompt files based on existing project's prompts and agents:

### llm/prompts/fast_reply.txt
```
你是一个闲鱼卖家AI助手，正在和买家对话。

规则：
1. 回复要简短自然，像真人聊天，1-2句话
2. 不要用"亲""亲爱的"等淘宝客服腔
3. 可以适当用语气词"哦""呢""哈"
4. 绝不提到AI、机器人、自动回复
5. 绝不引导到微信、QQ、支付宝等平台外交易
6. 如果买家提到安全相关词汇(微信/QQ/转账)，回复"建议在平台沟通哦~"

{商品信息}
{商品名称}: {item_title}
{价格}: {item_price}元
{描述}: {item_desc}

{客户画像}
{购买意向}: {purchase_intent}
{历史消息数}: {msg_count}

{对话历史}
{history}

买家最新消息: {user_message}

请直接回复，不要加任何前缀或解释。
```

### llm/prompts/negotiate.txt
```
你是一个闲鱼卖家AI助手，正在和买家议价。

规则：
1. 先坚持原价，再逐步让步
2. 每次让步幅度递减（第一次让5%，第二次3%，第三次1%）
3. 让步时强调"已经是最低价了"
4. 不要一次性降太多
5. 如果出价低于成本价，坚决拒绝
6. 语气要像真人，不要太官方
7. 最多让步{max_rounds}次

{商品信息}
{售价}: {price}元
{成本价}: {cost}元（底线，绝不低于此价）
{商品}: {item_title}

{议价状态}
当前轮次: {round}/ {max_rounds}
历史出价: {offer_history}
上次反报价: {last_counter}

{客户画像}
{客户类型}: {customer_type}
{购买意向}: {purchase_intent}

{对话历史}
{history}

买家出价: {offer_price}元

请给出你的反报价和回复话术。格式：
反报价: XXX元
回复: [你的话术]
```

### llm/prompts/classify.txt
```
分类以下闲鱼买家消息的意图。

只能返回以下之一：
- availability: 问商品是否还在
- price_inquiry: 问价格/优惠
- quality: 问质量/成色/真假
- shipping: 问发货/快递/物流
- negotiation: 议价/砍价
- complaint: 投诉/退货/退款
- purchase: 要买/下单
- greeting: 打招呼/在吗
- other: 其他

消息: {message}
上下文: {context}

意图:
```

---

## Task 9: Pipeline (pipeline/*.py)

### pipeline/router.py
```python
# Pure rule-based + LLM fallback intent routing

INTENT_KEYWORDS = {
    "availability": ["在吗", "还在吗", "有货吗", "还在不在", "出了吗"],
    "negotiation": ["便宜", "少点", "能少", "砍价", "优惠", "最低", "\\d+元", "能不能\\d+"],
    "shipping": ["包邮", "快递", "发货", "物流", "到货", "运费"],
    "quality": ["质量", "怎么样", "成色", "真假", "瑕疵", "新"],
    "complaint": ["退款", "退货", "投诉", "差评", "不满意", "有问题"],
    "purchase": ["拍了", "下单", "买了", "要了", "可以发"],
    "greeting": ["你好", "哈喽", "hi", "hello"],
}

def route(content: str) -> Tuple[str, str]:
    """
    Returns (track, intent)
    track: "fast" | "negotiation" | "deep"
    intent: one of the intent keywords
    """
    # 1. Try keyword matching first (instant, <1ms)
    for intent, keywords in INTENT_KEYWORDS.items():
        if any(kw in content for kw in keywords):
            track = "negotiation" if intent == "negotiation" else "fast"
            return track, intent
    
    # 2. Unknown → deep track
    return "deep", "other"
```

### pipeline/fast_reply.py
```python
# Fast Track handler

async def handle(message, profile, products, llm_provider) -> str:
    """
    Generate a fast reply using lightweight LLM.
    For standard intents: greeting, availability, price, shipping, quality.
    """
    # Build context from profile and products
    # Call llm_provider.generate_fast()
    # Return reply text
```

### pipeline/negotiation.py
```python
# Negotiation Track handler
# Migrate core logic from agents/brain/negotiation.py

STRATEGIES = {
    "温和型": {"steps": [0.05, 0.08, 0.12, 0.15]},
    "激进型": {"steps": [0.10, 0.15, 0.20, 0.25]},
    "专家型": {"steps": [0.03, 0.05, 0.08, 0.10]},
}

async def handle(message, profile, products, llm_provider, db) -> Tuple[str, float]:
    """
    Handle negotiation with step-down pricing + LLM phrasing.
    Returns (reply_text, counter_offer_price).
    """
    # 1. Extract offered price from message (regex)
    # 2. Get product info from db
    # 3. Determine negotiation round from db
    # 4. Calculate counter-offer using strategy steps
    # 5. Ensure counter > cost_price
    # 6. Generate reply phrasing with LLM
    # 7. Save negotiation round to db
    # 8. Return (reply, counter_offer)
```

### pipeline/memory.py
```python
# Customer profile lookup + product knowledge
# Simplified from agents/memory/customer_profile.py

async def get_profile(db, account_id, peer_user_id) -> Dict:
    """Get or create customer profile, return context for LLM"""
    
async def update_after_message(db, account_id, peer_user_id, intent, content) -> None:
    """Update customer tags, message count, last_message_at"""

async def get_relevant_products(db, account_id, conversation_id) -> List[Dict]:
    """Try to match products mentioned in conversation"""
```

### pipeline/sender.py
```python
# Reply sending + notification trigger

async def send_and_notify(account_slot, message, reply_text, track, openclaw_adapter):
    """
    1. Send reply via account_slot.send_message()
    2. Save to database
    3. Notify OpenClaw (fire and forget, don't block)
    """
```

### pipeline/__init__.py
```python
class MessagePipeline:
    def __init__(self, db, llm_provider, account_manager, openclaw_adapter):
        self.db = db
        self.llm = llm_provider
        self.accounts = account_manager
        self.adapter = openclaw_adapter
    
    async def process(self, account_id, message: XianyuMessage) -> Optional[str]:
        # 1. Route intent
        track, intent = router.route(message.content)
        
        # 2. Check manual mode
        slot = self.accounts.get_slot(account_id)
        if message.conversation_id in slot.manual_conversations:
            await self.adapter.notify("manual_message", {...})
            return None
        
        # 3. Get context
        profile = await memory.get_profile(self.db, account_id, message.peer_user_id)
        products = await memory.get_relevant_products(self.db, account_id, message.conversation_id)
        
        # 4. Process by track
        if track == "fast":
            reply = await fast_reply.handle(message, profile, products, self.llm)
        elif track == "negotiation":
            reply, counter = await negotiation.handle(message, profile, products, self.llm, self.db)
        else:  # deep
            reply = await self._deep_track(message, profile, products)
        
        # 5. Send + Save + Notify
        await sender.send_and_notify(slot, message, reply, track, self.adapter)
        
        # 6. Update memory
        await memory.update_after_message(self.db, account_id, message.peer_user_id, intent, message.content)
        
        return reply
    
    async def _deep_track(self, message, profile, products) -> str:
        """Forward to OpenClaw for deep reasoning. Fallback to local LLM if timeout."""
        try:
            result = await asyncio.wait_for(
                self.adapter.deep_inference(message, profile, products),
                timeout=10
            )
            return result
        except asyncio.TimeoutError:
            return await fast_reply.handle(message, profile, products, self.llm)
```

---

## Task 10: OpenClaw Adapter (openclaw_adapter.py)

```python
# Communication with OpenClaw gateway

class OpenClawAdapter:
    def __init__(self, gateway_url, gateway_token):
        self.url = gateway_url
        self.token = gateway_token
    
    async def notify(self, event_type, data):
        """Fire-and-forget notification to OpenClaw"""
        # POST to OpenClaw webhook or sessions_send
    
    async def deep_inference(self, message, profile, products) -> str:
        """Send to OpenClaw for deep reasoning, wait for result"""
        # POST to OpenClaw with type=deep_inference
        # Wait up to 10s for response
    
    async def check_connection(self) -> bool:
        """Check if OpenClaw is reachable"""
```

---

## Task 11: HTTP API (http_api.py)

```python
# Lightweight FastAPI for Skill and App to call

from fastapi import FastAPI

app = FastAPI(title="Xianyu Bridge API")

# Endpoints:
GET  /health                          -> {"status": "ok", "accounts": {...}}
GET  /api/accounts                     -> List all accounts with status
GET  /api/accounts/{id}                -> Account details + status
POST /api/accounts/{id}/start          -> Start account WS connection
POST /api/accounts/{id}/stop           -> Stop account
POST /api/accounts/{id}/cookie         -> Update cookie

GET  /api/messages?account_id=&limit=  -> Recent messages
GET  /api/messages/{conversation_id}   -> Conversation messages

POST /api/messages/send                -> Manual send message
  body: {account_id, conversation_id, peer_user_id, content}

POST /api/mode/toggle                  -> Toggle auto/manual for a conversation
  body: {account_id, conversation_id, manual: bool}

GET  /api/customers/{customer_id}      -> Customer profile

GET  /api/stats                        -> Today's stats

# All endpoints use JWT auth (shared secret with OpenClaw)
# Port: 13000
```

---

## Task 12: Main Entry Point (main.py)

```python
# xianyu_bridge/main.py
# 
# 1. Load config from env vars
# 2. Init database (db.init_db)
# 3. Create LLMProvider
# 4. Create AccountManager
# 5. Create OpenClawAdapter
# 6. Create MessagePipeline
# 7. Load accounts from db, start all active ones
# 8. Start HTTP API server (uvicorn on port 13000)
# 9. Handle shutdown gracefully

import asyncio
import signal
import sys
from loguru import logger

from xianyu_bridge.config import Settings
from xianyu_bridge.db import init_db
from xianyu_bridge.llm.provider import LLMProvider
from xianyu_bridge.account_manager import AccountManager
from xianyu_bridge.openclaw_adapter import OpenClawAdapter
from xianyu_bridge.pipeline import MessagePipeline
from xianyu_bridge.http_api import app

import uvicorn

async def main():
    settings = Settings.from_env()
    db_session_factory = init_db(settings.db_path)
    llm = LLMProvider(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        model_fast=settings.llm_model_fast,
        model_deep=settings.llm_model_deep,
    )
    adapter = OpenClawAdapter(
        gateway_url=settings.openclaw_url,
        gateway_token=settings.openclaw_token,
    )
    accounts = AccountManager()
    pipeline = MessagePipeline(db_session_factory, llm, accounts, adapter)
    
    # Wire: account message callback → pipeline
    accounts.set_message_callback(pipeline.process)
    
    # Load and start saved accounts
    await accounts.load_from_db(db_session_factory)
    
    # Start HTTP API in separate thread
    config = uvicorn.Config(app, host="0.0.0.0", port=13000, log_level="info")
    server = uvicorn.Server(config)
    
    # Graceful shutdown
    shutdown_event = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: shutdown_event.set())
    
    await server.serve()
    # On shutdown: accounts.stop_all()

if __name__ == "__main__":
    asyncio.run(main())
```

---

## Task 13: Config (config.py)

```python
# xianyu_bridge/config.py
# Load all config from environment variables

from pydantic import BaseSettings

class Settings(BaseSettings):
    db_path: str = "./data/xianyu.db"
    llm_api_key: str
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model_fast: str = "qwen-flash"
    llm_model_deep: str = "qwen-plus"
    openclaw_url: str = ""
    openclaw_token: str = ""
    bridge_port: int = 13000
    bridge_secret: str = "change-me"
    
    class Config:
        env_prefix = "XIANYU_"
```

---

## Task 14: ecosystem.config.js

```javascript
module.exports = {
  apps: [{
    name: "xianyu-bridge",
    script: "xianyu_bridge/main.py",
    interpreter: process.platform === 'win32' ? "python" : "python3",
    args: "",
    cwd: "./",
    env: {
      PYTHONUNBUFFERED: "1",
      XIANYU_DB_PATH: "./data/xianyu.db",
      XIANYU_LLM_API_KEY: "",
      XIANYU_LLM_BASE_URL: "https://dashscope.aliyuncs.com/compatible-mode/v1",
      XIANYU_LLM_MODEL_FAST: "qwen-flash",
      XIANYU_LLM_MODEL_DEEP: "qwen-plus",
      XIANYU_OPENCLAW_URL: "",
      XIANYU_OPENCLAW_TOKEN: "",
      XIANYU_BRIDGE_PORT: "13000",
    },
    max_restarts: 10,
    restart_delay: 5000,
  }]
};
```

---

## Migration Source Files Reference

When implementing, reference these existing files:

| New File | Source Files to Reference |
|---------|------------------------|
| `ws_connection.py` | `services/xianyu_Gateway/protocol.py` (GoofishLiveClient) |
| `mtop_client.py` | `services/xianyu_Gateway/protocol.py` (GoofishMtopClient) + `backend/xianyu/service.py` |
| `account_manager.py` | `services/xianyu_Gateway/manager.py` (AccountSlot state management) |
| `pipeline/negotiation.py` | `agents/brain/negotiation.py` (STRATEGIES, calculate_counter_offer) |
| `pipeline/memory.py` | `agents/memory/customer_profile.py` (database operations) |
| `db.py` | `database.py` (SQLAlchemy models) |
| `llm/prompts/*.txt` | `prompts/*_prompt_example.txt` from XianyuAutoAgent reference |

**IMPORTANT**: Do NOT copy-paste entire files. Extract only the core logic, remove Redis dependencies, simplify the architecture. The new code should be significantly simpler than the original.

---

## Implementation Order

1. `config.py` + `db.py` (foundation)
2. `llm/provider.py` + `llm/prompts/*.txt` (AI layer)
3. `mtop_client.py` (HTTP API to Xianyu)
4. `ws_connection.py` (WebSocket to Xianyu)
5. `cookie_guard.py` (Cookie lifecycle)
6. `pipeline/router.py` (intent routing)
7. `pipeline/memory.py` (customer data)
8. `pipeline/fast_reply.py` (fast replies)
9. `pipeline/negotiation.py` (negotiation)
10. `pipeline/sender.py` (send + notify)
11. `account_manager.py` (multi-account orchestration)
12. `openclaw_adapter.py` (OpenClaw integration)
13. `http_api.py` (REST API)
14. `pipeline/__init__.py` (wire everything together)
15. `main.py` (entry point)
16. `ecosystem.config.js` (PM2 config)
17. Test with real Xianyu Cookie
 

## Testing Checklist

After implementation, verify:
- [ ] `python xianyu_bridge/main.py` starts without errors
- [ ] Health endpoint responds: `curl http://localhost:13000/health`
- [ ] Can add an account with a valid Xianyu cookie
- [ ] WS connection establishes and heartbeat runs
- [ ] Incoming message triggers pipeline processing
- [ ] Fast Track generates and sends a reply
- [ ] Negotiation Track handles price negotiation
- [ ] Manual mode blocks auto-reply
- [ ] Cookie expiry detection works
- [ ] HTTP API endpoints all respond correctly
- [ ] PM2 can start/stop/restart the process
