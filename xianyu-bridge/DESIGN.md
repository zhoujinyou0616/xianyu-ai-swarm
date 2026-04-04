# ZeeLin 闲鱼主权 AI 系统 — 架构设计文档 v4.0

> 日期: 2026-03-28 | 状态: 待确认后交付开发
> 方案: 服务器核心 + OpenClaw AI 大脑 + App 管理

---

## 一、系统目标

构建一个 AI 驱动的闲鱼店铺全自动化运营系统：

1. **自动回复**：收到买家消息 → 意图分类 → AI 生成回复 → 自动发送
2. **智能议价**：阶梯降价策略 + LLM 话术，守住利润底线
3. **商品管理**：记录商品信息，支持上下架状态跟踪
4. **客户画像**：自动标签、购买记录、风险等级
5. **运营统计**：每日消息量、回复率、议价成功率、AI 置信度
6. **定时报告**：每天 22:00 运营日报推送到聊天
7. **人工介入**：复杂消息推送确认，一句话切换自动/手动

---

## 二、架构总览

```
┌─────────────────────────────────────────────────────────────────────┐
│                         用户触点                                     │
│                                                                     │
│   webchat / Telegram / 微信                                        │
│   · "闲鱼今天怎么样" → Skill 查询                                  │
│   · "闲鱼切手动" → Skill 调用                                     │
│   · "帮我回复张三：可以小刀" → Skill 调用                          │
│   · 每日 22:00 自动收到运营日报                                    │
│                                                                     │
│   Android App（Phase 2，纯管理面板）                                │
│   · 查看 Dashboard / 消息 / 商品 / 客户                           │
│   · 不负责自动化，只是 Bridge API 的前端                           │
│                                                                     │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ Skill 脚本 (exec) + Cron 定时任务
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│                   OpenClaw / ZeeLinClaw 层                           │
│                                                                     │
│   xianyu-gateway Skill（自建，7 个 Python 脚本）                    │
│   · status.py    → 查看网关状态                                    │
│   · send.py      → 手动发消息                                      │
│   · sync.py      → 同步消息                                        │
│   · toggle.py    → 切换自动/手动                                   │
│   · query_customer.py → 查客户画像                                 │
│   · set_price_strategy.py → 设置议价策略                           │
│   · daily_report.py → 运营报告                                     │
│   所有脚本通过 HTTP 调用 Bridge API                                │
│                                                                     │
│   Cron 定时任务                                                     │
│   · 每 30min → 消息同步 + Cookie 健康检查                          │
│   · 每天 22:00 → 拉取统计 + AI 生成日报 + 推送                     │
│   · 每周一 10:00 → 定价建议                                        │
│   · 每 5min → Bridge 进程存活检查                                  │
│                                                                     │
│   复杂消息处理                                                      │
│   · Bridge 检测到 L3/L4 消息 → 写入 pending_events 表              │
│   · Cron 拉取 pending_events → Agent 生成建议回复                  │
│   · 推送到聊天让用户确认 → 用户确认后 Skill 回写 Bridge            │
│                                                                     │
└─────────────────────────────┬───────────────────────────────────────┘
                              │ HTTP API (localhost:13000)
                              ↓
┌─────────────────────────────────────────────────────────────────────┐
│              xianyu-bridge（Python，服务器上 24/7 运行）             │
│                                                                     │
│   ┌───────────────────────────────────────────────────────────┐    │
│   │ 核心进程 main.py                                          │    │
│   │                                                           │    │
│   │  启动顺序：                                               │    │
│   │  1. Settings.from_env()                                   │    │
│   │  2. init_db() → SQLite                                    │    │
│   │  3. AccountManager → 从 DB 加载账号                       │    │
│   │  4. 每个 AccountSlot:                                     │    │
│   │     a. Cookie 校验 (cookie_guard)                         │    │
│   │     b. mtop_client 初始化 → fetch_profile                 │    │
│   │     c. ws_connection 连接 → start_listen                  │    │
│   │  5. MessagePipeline 初始化                                │    │
│   │  6. uvicorn.run(http_api, port=13000)                     │    │
│   └───────────────────────────────────────────────────────────┘    │
│                                                                     │
│   ┌─────────────┐  ┌──────────────┐  ┌────────────────────────┐   │
│   │ ws_connection│  │ mtop_client  │  │ cookie_guard           │   │
│   │ 收消息(推送)  │  │ 发消息(HTTP)  │  │ Cookie 校验/过期检测   │   │
│   │ 心跳保活     │  │ 拉历史消息    │  │ 3天预警通知            │   │
│   │ 断线重连     │  │ 拉商品列表    │  │                        │   │
│   │ 多账号独立   │  │ 账号信息      │  │                        │   │
│   └──────┬──────┘  └──────┬───────┘  └────────────────────────┘   │
│          │                │                                         │
│          ↓ 新消息         ↓ 发消息                                   │
│   ┌──────────────────────────────────────────────────────────────┐ │
│   │ pipeline/                                                     │ │
│   │                                                              │ │
│   │  MessagePipeline.process(account_id, message)                │ │
│   │    ↓                                                         │ │
│   │  router.py — 意图路由（正则，<2ms）                           │ │
│   │    ├── greeting/availability/price_inquiry/shipping/quality  │ │
│   │    │   → Fast Track                                          │ │
│   │    ├── negotiation                                           │ │
│   │    │   → Negotiation Track                                   │ │
│   │    └── complaint                                             │ │
│   │        → Deep Track (写 pending_events，等待人工)             │ │
│   │    ↓                                                         │ │
│   │  memory.py — 查客户画像 + 商品知识（SQLite）                  │ │
│   │    ↓                                                         │ │
│   │  fast_reply.py / negotiation.py — LLM 生成回复               │ │
│   │    ↓                                                         │ │
│   │  sender.py — 发送回复 + 记录 DB + 检查 pending_events        │ │
│   └──────────────────────────────────────────────────────────────┘ │
│                                                                     │
│   ┌──────────────┐  ┌──────────────┐  ┌────────────────────────┐   │
│   │ llm/         │  │ account_mgr  │  │ http_api (FastAPI)      │   │
│   │ provider.py  │  │ 多账号管理    │  │ REST API 25+ 端点      │   │
│   │ qwen-flash   │  │ 状态机       │  │ Skill 和 App 调用入口   │   │
│   │ qwen-plus    │  │ 手动接管集合  │  │                         │   │
│   └──────────────┘  └──────────────┘  └────────────────────────┘   │
│                                                                     │
│   ┌──────────────┐                                                  │
│   │ db.py        │  SQLite 6 张表                                   │
│   │ accounts     │  products  customers                             │
│   │ messages     │  negotiations  pending_events                    │
│   └──────────────┘                                                  │
│                                                                     │
│   运行环境：PM2 管理，单进程，~50MB 内存                            │
│   部署目标：$5 VPS 或本地 PC                                        │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 三、xianyu-bridge 详细设计

### 3.1 目录结构

```
xianyu-bridge/
├── xianyu_bridge/
│   ├── __init__.py
│   ├── main.py                    # 进程入口
│   ├── config.py                  # Pydantic Settings
│   ├── db.py                      # SQLAlchemy 模型 + 初始化
│   │
│   ├── ws_connection.py           # 闲鱼 WebSocket 协议
│   ├── mtop_client.py             # 闲鱼 mtop HTTP API
│   ├── cookie_guard.py            # Cookie 生命周期管理
│   ├── account_manager.py         # 多账号状态管理
│   │
│   ├── pipeline/
│   │   ├── __init__.py            # MessagePipeline 类
│   │   ├── router.py             # 意图路由
│   │   ├── fast_reply.py         # Fast Track
│   │   ├── negotiation.py        # Negotiation Track
│   │   ├── memory.py             # 客户画像 + 商品知识
│   │   └── sender.py             # 回复发送 + 事件记录
│   │
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── provider.py           # AsyncOpenAI 封装
│   │   └── prompts/
│   │       ├── fast_reply.txt    # 快速回复提示词
│   │       ├── negotiate.txt     # 议价提示词
│   │       └── classify.txt      # 意图分类提示词（备用）
│   │
│   └── http_api.py               # FastAPI REST API
│
├── data/                         # SQLite 数据文件（.gitignore）
├── tests/                        # 单元测试
├── requirements.txt
├── ecosystem.config.js           # PM2 进程管理
├── DESIGN.md                     # 本文件
└── README.md
```

### 3.2 数据库设计（SQLite，6 张表）

```sql
-- 账号
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    xianyu_id TEXT UNIQUE NOT NULL,
    nickname TEXT,
    raw_cookie TEXT NOT NULL,
    seller_user_id TEXT,
    status TEXT DEFAULT 'active',          -- active/inactive/expired/error
    auto_mode TEXT DEFAULT 'auto',          -- auto/manual
    negotiation_strategy TEXT DEFAULT 'gentle',  -- gentle/aggressive/expert
    cookie_expires_at DATETIME,
    last_connected_at DATETIME,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 商品
CREATE TABLE products (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    item_id TEXT,
    title TEXT NOT NULL,
    price REAL,
    original_price REAL,
    cost_price REAL,                        -- 底线价（用于议价底线计算）
    description TEXT,
    category TEXT,
    status TEXT DEFAULT 'active',           -- active/sold/removed
    knowledge TEXT,                          -- 商品知识 FAQ
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 客户
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    xianyu_user_id TEXT NOT NULL,
    nickname TEXT,
    avatar_url TEXT,
    tags TEXT DEFAULT '[]',                  -- JSON array
    message_count INTEGER DEFAULT 0,
    purchase_count INTEGER DEFAULT 0,
    total_spent REAL DEFAULT 0,
    risk_level TEXT DEFAULT 'LOW',           -- LOW/MEDIUM/HIGH
    notes TEXT,
    last_message_at DATETIME,
    first_message_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(account_id, xianyu_user_id)
);

-- 消息
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    conversation_id TEXT NOT NULL,
    peer_user_id TEXT NOT NULL,
    direction TEXT NOT NULL,                 -- inbound/outbound
    content TEXT,
    content_type INTEGER DEFAULT 1,          -- 1=text
    sender_type TEXT NOT NULL,               -- customer/ai/manual
    intent TEXT,                             -- greeting/negotiation/complaint/...
    processing_track TEXT,                   -- fast/negotiation/deep
    ai_confidence REAL,
    processing_time_ms INTEGER,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX idx_messages_conv ON messages(conversation_id, created_at);

-- 议价记录
CREATE TABLE negotiations (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL REFERENCES accounts(id),
    conversation_id TEXT NOT NULL,
    customer_id TEXT REFERENCES customers(id),
    product_id TEXT REFERENCES products(id),
    base_price REAL,
    offered_price REAL,                      -- 客户出价
    counter_price REAL,                      -- 我方反报价
    round_number INTEGER DEFAULT 1,
    strategy TEXT,
    result TEXT DEFAULT 'ongoing',            -- accepted/rejected/ongoing
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 待处理事件（用于 OpenClaw Agent 拉取）
CREATE TABLE pending_events (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    event_type TEXT NOT NULL,                 -- deep_message/cookie_warning/...
    payload TEXT NOT NULL,                    -- JSON
    status TEXT DEFAULT 'pending',            -- pending/processing/done/ignored
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    processed_at DATETIME
);
CREATE INDEX idx_events_status ON pending_events(status);
```

### 3.3 配置（config.py）

```python
class Settings(BaseSettings):
    # 数据库
    db_path: str = "./data/xianyu.db"

    # LLM
    llm_api_key: str = ""
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model_fast: str = "qwen-flash"       # Fast Track
    llm_model_deep: str = "qwen-plus"        # Negotiation Track

    # Bridge HTTP API
    bridge_port: int = 13000
    bridge_secret: str = "change-me"         # API 认证密钥

    # 闲鱼（多账号在 DB 里管理，这里不配）
    cookie_check_interval_hours: int = 6     # Cookie 检查间隔
    cookie_warning_days: int = 3             # 提前几天预警

    # Pipeline
    auto_reply_delay_min_ms: int = 1000      # 模拟人类延迟
    auto_reply_delay_max_ms: int = 3000
    max_negotiation_rounds: int = 5          # 超过转人工

    class Config:
        env_prefix = "XIANYU_"
```

### 3.4 WS 连接（ws_connection.py）

从旧项目 `services/xianyu_gateway/protocol.py` 迁移核心逻辑：

```
class GoofishWSConnection:
    功能：
    - 建立闲鱼 WS 连接（wss://im.goofish.com/...）
    - 心跳保活（每 30s）
    - 断线重连（指数退避，最大 5min）
    - 收到消息 → 解析为 XianyuMessage dataclass → 回调
    - 发送消息（通过 WS 帧）

    数据流：
    闲鱼推送 → on_message callback → AccountManager → Pipeline
```

### 3.5 mtop 客户端（mtop_client.py）

从旧项目 `backend/xianyu/service.py` + `services/xianyu_gateway/protocol.py` 迁移：

```
class GoofishMtopClient:
    功能：
    - mtop API 签名和调用（HMAC-SHA256）
    - fetch_profile()      → 获取账号信息
    - fetch_sessions()     → 拉取会话列表
    - fetch_messages()     → 拉取历史消息（兜底同步）
    - send_message()       → 通过 HTTP 发消息（WS 发不了的备用）
    - fetch_products()     → 拉取商品列表（未来）

    Cookie 解析：
    - 从 raw_cookie 提取 _m_h5_tk, _m_h5_tk_enc, cookie2 等
    - 自动签名：appKey + timestamp + nonce + data → HMAC
```

### 3.6 Cookie 管理（cookie_guard.py）

```python
class CookieGuard:
    validate_cookie(raw_cookie) → CookieStatus
        # 检查必要字段是否存在：_m_h5_tk, cookie2, sgcookie
        # 尝试调用 mtop fetch_profile 验证有效性

    estimate_expiry(raw_cookie) → datetime | None
        # 解析 cookie 中 _m_h5_tk 的时间戳
        # 返回估计过期时间

    is_expiring_soon(account, threshold_days=3) → bool
        # 检查是否即将过期
        # 如果是 → 写入 pending_events（event_type=cookie_warning）
```

### 3.7 账号管理（account_manager.py）

```python
class AccountSlot:
    """单个闲鱼账号的运行时状态"""
    account_id: str
    raw_cookie: str
    seller_user_id: str
    ws: GoofishWSConnection | None
    mtop: GoofishMtopClient | None
    connected: bool = False
    manual_conversations: set[str] = set()   # 手动接管的会话

    async start()   # validate → mtop init → ws connect → listen
    async stop()    # ws disconnect → cleanup
    async send_message(conv_id, peer_id, content)

class AccountManager:
    """管理所有账号"""
    slots: dict[str, AccountSlot]
    message_callback: Callable   # → pipeline.process()

    async start_account(account_id, raw_cookie)
    async stop_account(account_id)
    async reload_account(account_id)  # 重新加载 Cookie
    get_slot(account_id) → AccountSlot
    get_all_slots() → list[AccountSlot]

    async start_all()    # 从 DB 加载所有 active 账号
    async stop_all()
```

### 3.8 Pipeline

#### 3.8.1 router.py — 意图路由

纯正则，不走 LLM，<2ms：

```python
INTENT_PATTERNS = {
    "greeting":      [r"你好|在吗|嗨|您好|hello|hi"],
    "availability":  [r"还在吗|有货吗|出了吗|卖了吗"],
    "price_inquiry": [r"多少钱|什么价|报价|怎么卖"],
    "shipping":      [r"包邮|快递|发货|物流|运费"],
    "quality":       [r"成色|质量|瑕疵|真假|几成新"],
    "purchase":      [r"拍了|下单了|要了|买了"],
    "negotiation":   [r"便宜|少点|优惠|砍价|最低|能\d+"],
    "complaint":     [r"退款|退货|投诉|差评|假货"],
}

def route(text: str) -> IntentResult:
    # 按优先级匹配（complaint > negotiation > 其他）
    # 返回 IntentResult(intent, track, confidence)
    # track: fast / negotiation / deep
```

路由规则：
- negotiation → Negotiation Track
- complaint → Deep Track（写 pending_events）
- 其他全部 → Fast Track

#### 3.8.2 fast_reply.py

```python
class FastReplyHandler:
    async def handle(context: MessageContext) -> ReplyResult:
        # 1. 检查模板匹配（FAQ 直回，不走 LLM）
        template = check_template(context.intent, context.product_knowledge)
        if template:
            return ReplyResult(text=template, track="fast", confidence=1.0)

        # 2. LLM 生成
        prompt = build_prompt(context)  # 客户画像 + 商品知识 + 最近消息
        reply = await self.llm.generate_fast(prompt, max_tokens=200, timeout=5)
        return ReplyResult(text=reply, track="fast", confidence=0.8)

    # 延迟目标：<1s（不含网络）
```

#### 3.8.3 negotiation.py

三种策略：

```python
STRATEGIES = {
    "gentle":    [0.05, 0.08, 0.12, 0.15],   # 温和：最多降 15%
    "aggressive": [0.10, 0.15, 0.20, 0.25],   # 激进：最多降 25%
    "expert":    [0.03, 0.05, 0.08, 0.10],   # 专家：最多降 10%
}

class NegotiationHandler:
    async def handle(context: MessageContext) -> ReplyResult:
        # 1. 从消息提取客户出价（正则匹配数字+元）
        offered_price = extract_price(context.message_text)

        # 2. 查 DB 获取当前议价轮次
        negotiation = get_or_create_negotiation(context)

        # 3. 超过 max_rounds → 转 Deep Track
        if negotiation.round_number >= MAX_ROUNDS:
            return ReplyResult(track="deep", ...)

        # 4. 按策略计算反报价
        strategy = STRATEGIES[context.account.strategy]
        discount_rate = strategy[min(negotiation.round_number, len(strategy)-1)]
        counter_price = negotiation.base_price * (1 - discount_rate)
        counter_price = max(counter_price, negotiation.cost_price * 1.1)  # 底线

        # 5. LLM 生成话术
        prompt = build_negotiation_prompt(context, counter_price, offered_price)
        reply = await self.llm.generate_deep(prompt, max_tokens=300, timeout=10)

        # 6. 更新议价记录
        update_negotiation(negotiation, counter_price)

        return ReplyResult(text=reply, track="negotiation", ...)
```

#### 3.8.4 memory.py

```python
class MemoryHandler:
    async def get_or_create_customer(account_id, peer_user_id) → Customer
    async def get_customer_profile(customer_id) → CustomerProfile
        # 返回：标签、消息数、购买记录、议价历史、风险等级

    async def update_after_message(message) → None
        # 更新：消息计数、last_message_at、自动打标签

    async def get_relevant_products(account_id, query_text) → list[Product]
        # 关键词匹配商品知识库

    async def record_message(message) → None
        # 写入 messages 表
```

#### 3.8.5 sender.py

```python
class SenderHandler:
    async def send_and_record(account_slot, reply_result, original_message):
        # 1. 模拟人类延迟（1-3s）
        await asyncio.sleep(random.uniform(1, 3))

        # 2. 发送消息
        await account_slot.send_message(
            original_message.conversation_id,
            original_message.peer_user_id,
            reply_result.text
        )

        # 3. 记录到 DB
        record_message(direction="outbound", sender_type="ai", ...)

        # 4. 如果是 Deep Track → 写入 pending_events
        if reply_result.track == "deep":
            create_pending_event(event_type="deep_message", payload={...})
```

#### 3.8.6 pipeline/__init__.py — MessagePipeline

```python
class MessagePipeline:
    def __init__(self, db, llm, accounts):
        self.router = Router()
        self.memory = MemoryHandler(db)
        self.fast_reply = FastReplyHandler(llm)
        self.negotiation = NegotiationHandler(llm, db)
        self.sender = SenderHandler(db)

    async def process(self, account_id: str, message: XianyuMessage):
        start = time.time()

        # 1. 记录收到的消息
        await self.memory.record_message(message, direction="inbound")

        # 2. 检查是否手动接管
        slot = self.accounts.get_slot(account_id)
        if message.conversation_id in slot.manual_conversations:
            create_pending_event(event_type="manual_message", ...)
            return  # 不自动回复

        # 3. 路由
        route_result = self.router.route(message.content)

        # 4. 获取上下文
        customer = await self.memory.get_or_create_customer(...)
        products = await self.memory.get_relevant_products(...)
        context = MessageContext(message, customer, products, route_result)

        # 5. 处理
        if route_result.track == "fast":
            reply = await self.fast_reply.handle(context)
        elif route_result.track == "negotiation":
            reply = await self.negotiation.handle(context)
        elif route_result.track == "deep":
            reply = ReplyResult(track="deep")
            create_pending_event(...)

        # 6. 发送
        if reply.track != "deep":
            await self.sender.send_and_record(slot, reply, message)

        # 7. 更新客户画像
        await self.memory.update_after_message(message)

        processing_time = (time.time() - start) * 1000
        log.info(f"Processed: {route_result.intent} → {reply.track} in {processing_time:.0f}ms")
```

### 3.9 LLM（llm/provider.py）

```python
class LLMProvider:
    def __init__(self, api_key, base_url, model_fast, model_deep):
        self.client = AsyncOpenAI(api_key=api_key, base_url=base_url)
        self.model_fast = model_fast   # qwen-flash
        self.model_deep = model_deep   # qwen-plus

    async def generate_fast(self, messages, max_tokens=200, timeout=5) → str:
        """Fast Track：qwen-flash，快速响应"""
        response = await asyncio.wait_for(
            self.client.chat.completions.create(
                model=self.model_fast,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.3,
            ),
            timeout=timeout
        )
        return response.choices[0].message.content

    async def generate_deep(self, messages, max_tokens=500, timeout=15) → str:
        """Negotiation Track：qwen-plus，更高质量"""
        response = await asyncio.wait_for(
            self.client.chat.completions.create(
                model=self.model_deep,
                messages=messages,
                max_tokens=max_tokens,
                temperature=0.7,
            ),
            timeout=timeout
        )
        return response.choices[0].message.content
```

### 3.10 HTTP API（http_api.py）

认证：`Authorization: Bearer <bridge_secret>`

```
# 健康检查
GET  /health

# 账号管理
GET    /api/accounts
POST   /api/accounts                          { raw_cookie, nickname? }
PUT    /api/accounts/{id}                     { raw_cookie?, auto_mode?, strategy? }
DELETE /api/accounts/{id}
POST   /api/accounts/{id}/start
POST   /api/accounts/{id}/stop

# 消息
GET    /api/messages?account_id=&conversation_id=&limit=50&offset=0
POST   /api/messages                          # 记录手动发送的消息
GET    /api/conversations?account_id=         # 会话列表（最新消息+未处理数）

# 商品
GET    /api/products?account_id=&status=active
POST   /api/products
PUT    /api/products/{id}
DELETE /api/products/{id}

# 客户
GET    /api/customers?account_id=
GET    /api/customers/{id}
PUT    /api/customers/{id}                    # 修改标签/笔记

# 统计
GET    /api/stats/daily?account_id=&date=
GET    /api/stats/summary?account_id=

# 策略
GET    /api/settings/strategy?account_id=
POST   /api/settings/strategy                 # 设置议价策略

# 模式
POST   /api/mode/toggle                       # 切换自动/手动

# 事件（OpenClaw Cron 拉取）
GET    /api/events/pending?type=&limit=20
POST   /api/events/{id}/done                  # 标记已处理
POST   /api/events/{id}/reply                 # 回复 Deep Track 消息

# 手动发消息（通过 Skill 调用）
POST   /api/messages/send
    { account_id, conversation_id, peer_user_id, content }
```

### 3.11 main.py 启动流程

```python
async def main():
    # 1. 配置
    settings = Settings()

    # 2. 数据库
    engine = init_db(settings.db_path)

    # 3. LLM
    llm = LLMProvider(
        api_key=settings.llm_api_key,
        base_url=settings.llm_base_url,
        model_fast=settings.llm_model_fast,
        model_deep=settings.llm_model_deep,
    )

    # 4. 账号管理
    account_manager = AccountManager(db=engine)

    # 5. Pipeline
    pipeline = MessagePipeline(db=engine, llm=llm, accounts=account_manager)
    account_manager.set_message_callback(pipeline.process)

    # 6. Cookie 定时检查（后台 asyncio task）
    asyncio.create_task(
        cookie_check_loop(account_manager, settings.cookie_check_interval_hours)
    )

    # 7. 启动所有账号
    await account_manager.start_all()

    # 8. HTTP API
    app = create_app(engine, account_manager, pipeline, settings)
    config = uvicorn.Config(app, host="0.0.0.0", port=settings.bridge_port)
    server = uvicorn.Server(config)
    await server.serve()
```

---

## 四、OpenClaw 集成

### 4.1 xianyu-gateway Skill（已创建）

位置：`C:\Users\eugene\AppData\Roaming\ZeeLinClaw\SKILLs\xianyu-gateway\`

7 个 Python 脚本，每个脚本通过 HTTP 调用 Bridge API（localhost:13000）。

Skill 触发词：闲鱼消息、查看闲鱼、闲鱼客服、闲鱼统计、切换闲鱼模式 等。

### 4.2 Cron 定时任务

| 任务 | 频率 | agentTurn 指令 |
|------|------|---------------|
| xianyu-sync | 每 30min | "运行 python {SKILL_DIR}/scripts/sync.py，汇报同步结果" |
| xianyu-daily-report | 每天 22:00 | "运行 python {SKILL_DIR}/scripts/daily_report.py，用 AI 总结今日运营情况" |
| xianyu-health | 每 5min | "运行 python {SKILL_DIR}/scripts/status.py，如果 bridge 不可用则通知用户" |
| xianyu-pending | 每 10min | "调用 bridge GET /api/events/pending，如果有待处理事件则通知用户并建议回复" |
| xianyu-price | 每周一 10:00 | "分析市场定价趋势，调用 bridge API 获取商品列表，给出定价建议" |

### 4.3 zeelin-xianyu-auto-ops Skill（ClawHub 已安装）

用途：话术模板参考。Bridge 的 LLM prompt 参考 `reply-playbook.md` 和 `listing-playbook.md` 的策略，但不直接调用此 Skill。

---

## 五、提示词设计

### fast_reply.txt

```
你是闲鱼卖家的 AI 助手，帮卖家回复买家消息。

规则：
- 像真人卖家一样回复，口语化，不要太正式
- 不要用客服腔（"亲"、"亲亲"、"欢迎光临"）
- 不要提自己是 AI
- 回复简短（1-3句话），直接回答问题
- 可以适当推销但不要过度

当前商品：{product_title}，售价 {product_price} 元
商品描述：{product_description}
商品知识：{product_knowledge}

客户信息：
- 昵称：{customer_nickname}
- 标签：{customer_tags}
- 历史消息数：{customer_message_count}

最近对话：
{conversation_history}

买家最新消息：{buyer_message}

请直接给出回复内容（不要解释、不要加引号）：
```

### negotiate.txt

```
你是闲鱼卖家的议价助手。

当前议价情况：
- 商品：{product_title}
- 挂牌价：{listing_price} 元
- 成本价：{cost_price} 元
- 本次最低可接受价：{floor_price} 元
- 当前议价轮次：第 {round} 轮（最多 {max_rounds} 轮）
- 客户出价：{offered_price} 元
- 我方建议反报价：{counter_price} 元

议价策略：
- 不要一次性让到底
- 每次让步要给出理由（如"诚心要的话"、"今天拍可以"）
- 低于底线价坚决拒绝
- 如果客户态度好可以多让一点

客户信息：
- 昵称：{customer_nickname}
- 标签：{customer_tags}

最近对话：
{conversation_history}

请给出你的回复（自然口语，包含反报价或拒绝理由）：
```

---

## 六、依赖

```
# requirements.txt
aiohttp>=3.9.0
fastapi>=0.110.0
uvicorn[standard]>=0.27.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
pydantic-settings>=2.0.0
openai>=1.0.0
loguru>=0.7.0
```

不使用：Redis、ChromaDB、LangChain、CrewAI、DSPy。

---

## 七、参考代码（从旧项目迁移）

旧项目路径：`D:\gitwork\xianyu-ai-swarm\`

| 新文件 | 旧项目参考 | 说明 |
|--------|-----------|------|
| ws_connection.py | services/xianyu_gateway/protocol.py | GoofishLiveClient → 精简迁移 |
| mtop_client.py | backend/xianyu/service.py + protocol.py | mtop 签名和 API 调用 |
| account_manager.py | services/xianyu_gateway/manager.py | AccountSlot 状态管理 |
| pipeline/negotiation.py | agents/brain/negotiation.py | STRATEGIES 阶梯降价 |
| pipeline/memory.py | agents/memory/customer_profile.py | 客户画像数据库查询 |
| db.py | database.py | SQLAlchemy 模型 |
| pipeline/router.py | agents/brain/intent.py | 意图分类正则 |

**迁移原则**：只提取核心逻辑，删除 Redis 依赖，删除 ChromaDB，简化架构。

---

## 八、部署

### PM2 配置（ecosystem.config.js）

```javascript
module.exports = {
  apps: [{
    name: "xianyu-bridge",
    script: "xianyu_bridge/main.py",
    interpreter: "python",
    env: {
      PYTHONUNBUFFERED: "1",
      XIANYU_DB_PATH: "./data/xianyu.db",
      XIANYU_LLM_API_KEY: "",
      XIANYU_LLM_BASE_URL: "https://dashscope.aliyuncs.com/compatible-mode/v1",
      XIANYU_LLM_MODEL_FAST: "qwen-flash",
      XIANYU_LLM_MODEL_DEEP: "qwen-plus",
      XIANYU_BRIDGE_PORT: "13000",
      XIANYU_BRIDGE_SECRET: "change-me",
    },
    max_restarts: 10,
    restart_delay: 5000,
    watch: false,
  }]
};
```

### 启动

```bash
cd xianyu-bridge
pip install -r requirements.txt
pm2 start ecosystem.config.js
```

---

## 九、实施计划

### Phase 1：核心引擎（本周）

**目标：收到闲鱼消息 → AI 回复 → 自动发送**

1. config.py + db.py
2. llm/provider.py + prompts/*.txt
3. mtop_client.py（迁移旧代码）
4. ws_connection.py（迁移旧代码）
5. cookie_guard.py
6. account_manager.py
7. pipeline/router.py + fast_reply.py
8. pipeline/negotiation.py
9. pipeline/memory.py + sender.py
10. pipeline/__init__.py（MessagePipeline）
11. http_api.py
12. main.py
13. ecosystem.config.js + README.md
14. 集成测试：端到端跑通

### Phase 2：OpenClaw 集成（下周）

15. 配置 Cron 定时任务（5 个）
16. 验证 Skill 脚本与 Bridge API 互通
17. 复杂消息处理流程（pending_events → Cron → Agent → 回写）

### Phase 3：App 管理面板（按需）

18. Android App（Kotlin + Compose）
19. 连接 Bridge HTTP API
20. Dashboard / Messages / Products / Settings 页面

---

## 十、风险

| 风险 | 对策 |
|------|------|
| 闲鱼改 WS 协议 | 断线重连 + 指数退避 + 日志告警；参考 XianyuAutoAgent 社区更新 |
| Cookie 过期 | cookie_guard 6h 检查 + 3 天预警 + pending_events 通知 |
| mtop API 变化 | WS 作为主通道，mtop 作为备用；变化时切换 |
| LLM 回复质量 | Fast Track 用 qwen-flash 速度快但质量一般；Negotiation 用 qwen-plus |
| 多账号 Cookie 管理 | 每个 Cookie 独立，过期不影响其他账号 |
| 闲鱼检测自动回复 | 模拟人类延迟 1-3s + 随机化 + 回复内容自然化 |
