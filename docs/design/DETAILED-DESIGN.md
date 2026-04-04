# Xianyu Sovereign Swarm · 详细设计文档

> 版本： v1.0  
> 日期: 2026-03-27  
> 状态: 准备开发  
> 枽架文档: [SOVEREIGN-SWARM-FINAL.md](./SOVEREIGN-SWARM-FINAL.md)

---

## 一、 系统组件清单

### 1.1 xianyu_bridge（核心服务进程）

独立 Python 进程，PM2 管理，7×24 运行。

| 文件 | 职责 | 依赖 |
|------|------|------|
| `main.py` | 进程入口，启动 AccountManager + Pipeline | asyncio |
| `account_manager.py` | 多账号管理，每个账号独立状态机 | ws_connection, cookie_guard |
| `ws_connection.py` | 闲鱼 WS 协议（心跳、注册、监听、发送）| aiohttp |
| `mtop_client.py` | 闲鱼 mtop HTTP API（获取会话、历史消息、发送消息）| aiohttp |
| `cookie_guard.py` | Cookie 校验、过期监控、预警| aiohttp, datetime |
| `pipeline/router.py` | 意图路由（Fast/Negotiation/Deep 三轨）| 无 |
| `pipeline/fast_reply.py` | Fast Track：标准消息快速回复| llm/provider.py |
| `pipeline/negotiation.py` | Negotiation Track：议价引擎| llm/provider.py, pipeline/memory.py |
| `pipeline/memory.py` | 客户画像 + 商品知识查询| db.py |
| `pipeline/sender.py` | 回复发送 + 触发通知| ws_connection, openclaw_adapter |
| `llm/provider.py` | LLM 统一接口（直连模型服务）| openai (AsyncOpenAI) |
| `openclaw_adapter.py` | 与 OpenClaw 通信（通知 + 接收命令）| aiohttp |
| `http_api.py` | 轻量 HTTP API（供 Skill 和 App 调用）| fastapi |
| `db.py` | SQLite 数据层（客户、消息、商品、议价记录）| sqlalchemy |

### 1.2 xianyu-skill（OpenClaw Skill）

| 文件 | 职责 |
|------|------|
| `SKILL.md` | 技能描述 + 触发规则 |
| `scripts/status.py` | 查询网关状态 |
| `scripts/send.py` | 手动发送消息 |
| `scripts/sync.py` | 手动同步历史消息 |
| `scripts/toggle.py` | 切换自动/手动模式 |
| `scripts/query_customer.py` | 查询客户画像 |
| `scripts/set_price_strategy.py` | 设置议价策略 |
| `scripts/daily_report.py` | 生成每日运营报告 |

### 1.3 xianyu-app（Expo 手机 App）

| 文件 | 职责 |
|------|------|
| `src/services/openclaw-ws.ts` | OpenClaw WebSocket 推送连接 |
| `src/services/bridge-api.ts` | Bridge HTTP API 客户端 |
| `src/screens/DashboardScreen.tsx` | 首页：今日概览 |
| `src/screens/MessagesScreen.tsx` | 消息列表 |
| `src/screens/ChatScreen.tsx` | 会话详情（AI 回复 + 手动接管）|
| `src/screens/CustomerScreen.tsx` | 客户画像 |
| `src/screens/AccountsScreen.tsx` | 账号管理 + Cookie 绑定 |
| `src/screens/SettingsScreen.tsx` | 设置 |

---

## 二、 数据模型

### 2.1 SQLite 表结构

```sql
-- 账号表
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,              -- account_id
    xianyu_id TEXT,                   -- 闲鱼用户ID
    nickname TEXT,                    -- 昵称
    raw_cookie TEXT NOT NULL,         -- Cookie（加密存储）
    seller_user_id TEXT,              -- 卖家用户ID
    status TEXT DEFAULT 'inactive',   -- active/inactive/expired/error
    cookie_expires_at TEXT,           -- 预估过期时间
    last_connected_at TEXT,           -- 最后连接时间
    auto_mode TEXT DEFAULT 'auto',    -- auto/manual
    created_at TEXT DEFAULT (datetime('now')),
    updated_at TEXT DEFAULT (datetime('now'))
);

-- 商品表
CREATE TABLE products (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    item_id TEXT,                       -- 闲鱼商品ID
    title TEXT NOT NULL,
    price REAL,
    original_price REAL,
    cost_price REAL,                    -- 成本价（用于议价底线）
    description TEXT,
    category TEXT,
    status TEXT DEFAULT 'active',       -- active/sold/removed
    knowledge TEXT,                     -- 商品知识（AI 回复参考）
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

-- 客户表
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    xianyu_user_id TEXT NOT NULL,       -- 闲鱼用户ID
    nickname TEXT,
    avatar_url TEXT,
    tags TEXT,                           -- JSON array: ["议价型","温和型"]
    message_count INTEGER DEFAULT 0,
    purchase_count INTEGER DEFAULT 0,
    total_spent REAL DEFAULT 0,
    last_message_at TEXT,
    first_message_at TEXT,
    notes TEXT,                          -- 商家备注
    risk_level TEXT DEFAULT 'LOW',       -- LOW/MEDIUM/HIGH
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

-- 消息表
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL,       -- 会话ID
    peer_user_id TEXT NOT NULL,          -- 对方用户ID
    direction TEXT NOT NULL,             -- inbound/outbound
    content TEXT,
    content_type INTEGER DEFAULT 1,      -- 1:text, 2:image, etc
    sender_type TEXT,                    -- customer/ai/manual
    intent TEXT,                         -- 识别出的意图
    ai_confidence REAL,                  -- AI 置信度
    processing_track TEXT,               -- fast/negotiation/deep
    processing_time_ms INTEGER,          -- 处理耗时
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (account_id) REFERENCES accounts(id)
);

-- 议价记录表
CREATE TABLE negotiations (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    conversation_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    product_id TEXT,
    base_price REAL,
    offered_price REAL,                 -- 客户出价
    counter_price REAL,                 -- AI 反报价
    round_number INTEGER DEFAULT 1,
    strategy TEXT,                       -- 温和型/激进型/专家型
    result TEXT,                         -- accepted/rejected/ongoing
    created_at TEXT DEFAULT (datetime('now')),
    FOREIGN KEY (account_id) REFERENCES accounts(id),
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

-- 运营统计表（每日一行）
CREATE TABLE daily_stats (
    id TEXT PRIMARY KEY,
    account_id TEXT NOT NULL,
    date TEXT NOT NULL,                  -- YYYY-MM-DD
    total_messages INTEGER DEFAULT 0,
    ai_replies INTEGER DEFAULT 0,
    manual_replies INTEGER DEFAULT 0,
    deep_track_count INTEGER DEFAULT 0,
    negotiations INTEGER DEFAULT 0,
    negotiation_success INTEGER DEFAULT 0,
    avg_response_time_ms INTEGER DEFAULT 0,
    avg_confidence REAL DEFAULT 0,
    created_at TEXT DEFAULT (datetime('now')),
    UNIQUE(account_id, date)
);

-- 系统配置表
CREATE TABLE config (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    updated_at TEXT DEFAULT (datetime('now'))
);
```

### 2.2 关键索引

```sql
CREATE INDEX idx_messages_account_conv ON messages(account_id, conversation_id);
CREATE INDEX idx_messages_account_created ON messages(account_id, created_at);
CREATE INDEX idx_customers_account ON customers(account_id);
CREATE INDEX idx_customers_xianyu ON customers(account_id, xianyu_user_id);
CREATE INDEX idx_products_account ON products(account_id);
CREATE INDEX idx_negotiations_conv ON negotiations(conversation_id);
```

---

## 三、 接口规范

### 3.1 Bridge HTTP API（端口 13000）

#### 认证
所有接口需要 `Authorization: Bearer <token>` header。

#### GET /health
健康检查。

```json
Response: { "status": "ok", "uptime_seconds": 3600 }
```

#### GET /api/accounts
获取所有账号状态。

```json
Response: [
    {
        "account_id": "acc_001",
        "xianyu_id": "user_xxx",
        "nickname": "我的闲鱼号",
        "status": "active",
        "ws_connected": true,
        "cookie_expires_at": "2026-04-20T00:00:00",
        "cookie_days_left": 24,
        "auto_mode": "auto",
        "manual_conversations": ["conv_123"]
    }
]
```

#### POST /api/accounts
添加/更新账号。

```json
Request: {
    "account_id": "acc_001",
    "raw_cookie": "...",
    "xianyu_id": "user_xxx",    // optional
    "nickname": "我的闲鱼号",    // optional
    "auto_start": true           // optional
}
Response: {
    "ok": true,
    "message": "账号已连接",
    "status": { ... }
}
```

#### DELETE /api/accounts/{account_id}
停止并删除账号连接。

#### POST /api/accounts/{account_id}/start
启动账号的 WS 连接。

#### POST /api/accounts/{account_id}/stop
停止账号的 WS 连接。

#### GET /api/messages
获取消息列表。

```json
Query params: account_id, conversation_id, limit=50, offset=0
Response: {
    "total": 120,
    "messages": [
        {
            "id": "msg_xxx",
            "conversation_id": "conv_123",
            "peer_user_id": "user_yyy",
            "direction": "inbound",
            "content": "多少钱",
            "sender_type": "customer",
            "intent": "price_inquiry",
            "processing_track": "fast",
            "created_at": "2026-03-27T10:00:00"
        }
    ]
}
```

#### POST /api/messages/send
手动发送消息。

```json
Request: {
    "account_id": "acc_001",
    "conversation_id": "conv_123",
    "peer_user_id": "user_yyy",
    "content": "好的，成交！"
}
Response: { "ok": true, "message_id": "msg_xxx" }
```

#### GET /api/conversations
获取会话列表。

```json
Query params: account_id, limit=50
Response: {
    "total": 15,
    "conversations": [
        {
            "conversation_id": "conv_123",
            "peer_user_id": "user_yyy",
            "peer_nickname": "买家A",
            "last_message": "多少钱",
            "last_message_at": "2026-03-27T10:00:00",
            "unread_count": 3,
            "auto_mode": true  // 该会话是否AI自动回复
        }
    ]
}
```

#### POST /api/mode/toggle
切换自动/手动模式。

```json
Request: {
    "account_id": "acc_001",
    "mode": "manual",              // auto/manual
    "conversation_id": "conv_123"   // optional，不传则切换整个账号
}
```

#### GET /api/customers/{customer_id}
获取客户画像。

```json
Response: {
    "customer_id": "cust_xxx",
    "xianyu_user_id": "user_yyy",
    "nickname": "买家A",
    "tags": ["议价型", "回头客"],
    "message_count": 12,
    "purchase_count": 2,
    "total_spent": 899,
    "last_message_at": "2026-03-27T10:00:00",
    "notes": "",
    "recent_messages": [ ... ]  // 最近10条消息
}
```

#### GET /api/stats/daily
获取每日统计。

```json
Query params: account_id, date=2026-03-27
Response: {
    "date": "2026-03-27",
    "total_messages": 45,
    "ai_replies": 38,
    "manual_replies": 7,
    "negotiations": 12,
    "negotiation_success_rate": 0.67,
    "avg_response_time_ms": 850,
    "top_intents": [
        {"intent": "price_inquiry", "count": 15},
        {"intent": "negotiation", "count": 12}
    ]
}
```

#### POST /api/sync/{account_id}
手动同步消息。

```json
Request: {
    "fetch_sessions": 10,
    "messages_per_session": 30
}
```

### 3.2 OpenClaw Adapter 接口

bridge → OpenClaw 的通知格式：

```json
// POST to OpenClaw webhook/session
{
    "type": "xianyu_event",
    "subtype": "new_message | cookie_warning | account_status | daily_report",
    "account_id": "acc_001",
    "data": { ... }
}
```

OpenClaw → bridge 的命令格式（通过 sessions_send 或 Skill script 调 HTTP API）：

```json
{
    "command": "send_message | toggle_mode | sync | set_strategy",
    "params": { ... }
}
```

---

## 四、 消息处理 Pipeline 详细设计

### 4.1 Router（路由器）

```python
# pipeline/router.py

INTENT_RULES = {
    "greeting": ["你好", "在吗", "嗨", "您好"],
    "availability": ["还在吗", "有货吗", "还能买吗", "出没出"],
    "price_inquiry": ["多少钱", "什么价", "价格", "报价"],
    "shipping": ["包邮", "快递", "发货", "物流", "运费"],
    "quality": ["成色", "质量", "瑕疵", "几成新", "真假"],
    "purchase": ["拍了", "下单了", "要了", "买了"],
    "complaint": ["退款", "退货", "投诉", "差评", "有问题"],
    "negotiation": ["便宜", "少点", "优惠", "砍价", "能减", "再低", "最低"],
}

COMPLEX_INTENTS = {"complaint", "negotiation"}  # 走 Deep Track
NEGOTIATION_INTENTS = {"negotiation"}             # 走 Negotiation Track
# 其他全部走 Fast Track


def route(message_content: str) -> dict:
    """
    路由决策，返回:
    {
        "track": "fast" | "negotiation" | "deep",
        "intent": str,
        "confidence": float,
        "urgency": "low" | "medium" | "high"
    }
    """
    intent = detect_intent(message_content)
    
    if intent in NEGOTIATION_INTENTS:
        return {"track": "negotiation", "intent": intent, ...}
    elif intent in COMPLEX_INTENTS:
        return {"track": "deep", "intent": intent, ...}
    else:
        return {"track": "fast", "intent": intent, ...}
```

### 4.2 Fast Track

```python
# pipeline/fast_reply.py

async def fast_reply(message, customer_profile, product_info, intent) -> str:
    """
    标准消息快速回复
    使用轻量模型（qwen-flash / doubao-lite）
    延迟目标: <1s
    """
    # 1. 检查是否有匹配的快捷回复模板
    template_reply = match_template(intent, customer_profile)
    if template_reply:
        return template_reply  # 模板命中，<10ms
    
    # 2. 轻量 LLM 生成回复
    prompt = build_fast_prompt(message, customer_profile, product_info, intent)
    reply = await llm.generate(prompt, model="qwen-flash", max_tokens=200)
    return reply
```

### 4.3 Negotiation Track

```python
# pipeline/negotiation.py

STRATEGIES = {
    "温和型": {"initial_discount": 0.05, "max_discount": 0.15, "steps": [0.05, 0.08, 0.12, 0.15]},
    "激进型": {"initial_discount": 0.10, "max_discount": 0.25, "steps": [0.10, 0.15, 0.20, 0.25]},
    "专家型": {"initial_discount": 0.03, "max_discount": 0.10, "steps": [0.03, 0.05, 0.08, 0.10]},
}

async def negotiate(message, customer_profile, product, conversation_history) -> str:
    """
    议价处理
    1. 从历史记录获取议价轮次
    2. 识别客户出价
    3. 选择策略
    4. 计算反报价
    5. LLM 生成话术
    """
    # 1. 获取议价状态
    bargain_round = get_bargain_round(conversation_id)
    offered_price = extract_price(message)
    
    # 2. 选择策略
    customer_type = classify_customer(customer_profile)
    strategy = STRATEGIES[customer_type]
    
    # 3. 计算反报价
    if bargain_round >= len(strategy["steps"]):
        # 达到最大轮次，给出最终价
        counter_price = product.price * (1 - strategy["max_discount"])
    else:
        discount = strategy["steps"][bargain_round]
        counter_price = product.price * (1 - discount)
    
    # 确保不低于成本价 * 1.1
    counter_price = max(counter_price, product.cost_price * 1.1)
    counter_price = round(counter_price)
    
    # 4. LLM 生成话术
    prompt = build_negotiation_prompt(
        message, customer_profile, product,
        offered_price, counter_price, bargain_round
    )
    reply = await llm.generate(prompt, model="qwen-plus", max_tokens=300)
    
    # 5. 记录议价
    save_negotiation(conversation_id, customer_id, product.id,
                     product.price, offered_price, counter_price, 
                     bargain_round + 1, customer_type)
    
    return reply
```

### 4.4 Deep Track（转发 OpenClaw）

```python
# pipeline/sender.py (Deep Track 部分)

async def deep_track(message, customer_profile, conversation_history):
    """
    复杂消息转发给 OpenClaw
    OpenClaw 可以：
    - 用更强模型推理
    - 调用搜索工具查信息
    - 分析上下文做复杂决策
    """
    context = {
        "message": message,
        "customer_profile": customer_profile,
        "conversation_history": conversation_history[-20:],  # 最近20条
        "available_products": get_relevant_products(),
    }
    
    # 通过 OpenClaw adapter 转发
    result = await openclaw_adapter.ask_deep(context)
    
    if result and result.get("reply"):
        return result["reply"]
    else:
        # 兜底：用本地 LLM 生成一个保守回复
        return await fallback_reply(message)
```

---

## 五、 OpenClaw Adapter 详细设计

### 5.1 Bridge → OpenClaw

```python
# openclaw_adapter.py

class OpenClawAdapter:
    def __init__(self, gateway_url, gateway_token):
        self.gateway_url = gateway_url
        self.gateway_token = gateway_token
    
    async def notify_new_message(self, event):
        """通知新消息（fire-and-forget，不阻塞回复）"""
        asyncio.create_task(self._post({
            "type": "xianyu_event",
            "subtype": "new_message",
            **event
        }))
    
    async def notify_cookie_warning(self, account_id, days_left):
        """Cookie 过期预警"""
        await self._post({
            "type": "xianyu_event",
            "subtype": "cookie_warning",
            "account_id": account_id,
            "days_left": days_left
        })
    
    async def ask_deep(self, context):
        """复杂消息深度推理（同步等待结果）"""
        return await self._post_and_wait({
            "type": "xianyu_event",
            "subtype": "deep_inference",
            **context
        }, timeout=15)
    
    async def _post(self, data):
        """异步通知"""
        async with aiohttp.ClientSession() as session:
            await session.post(
                f"{self.gateway_url}/api/xianyu/event",
                json=data,
                headers={"Authorization": f"Bearer {self.gateway_token}"}
            )
    
    async def _post_and_wait(self, data, timeout):
        """同步请求（等待结果）"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.gateway_url}/api/xianyu/deep",
                json=data,
                headers={"Authorization": f"Bearer {self.gateway_token}"},
                timeout=aiohttp.ClientTimeout(total=timeout)
            ) as resp:
                return await resp.json()
```

### 5.2 OpenClaw 接收端

在 OpenClaw 中，通过 Skill 脚本或 webhook 接收事件：

```
OpenClaw 收到 xianyu_event:
├── new_message → 推送到 App WebSocket / Node 通知
├── cookie_warning → 推送紧急通知给商家
├── account_status → 记录日志
└── deep_inference → ZeeLinClaw 深度推理 → 返回结果
```

---

## 六、 Cron 任务设计

| 任务名 | Cron 表达式 | 脚本 | 说明 |
|--------|-------------|------|------|
| `xianyu-health` | `*/5 * * * *` | `curl bridge:13000/health` | 5分钟检查一次 |
| `xianyu-cookie` | `0 */6 * * *` | `check_cookies.py` | 每6小时检查Cookie |
| `xianyu-sync` | `*/30 * * * *` | `sync.py` | 30分钟同步一次 |
| `xianyu-daily` | `0 22 * * *` | `daily_report.py` | 每天22:00生成报告 |
| `xianyu-price` | `0 10 * * 1` | `price_suggest.py` | 每周一10:00定价建议 |

---

## 七、 App 推送设计

### 7.1 App 连接方式

```
App 启动 → WebSocket 连接 OpenClaw /ws

OpenClaw 收到 xianyu_event (new_message) → 推送到所有连接的 App 客户端

App 收到推送：
{
    "type": "xianyu_message",
    "data": {
        "account_id": "acc_001",
        "conversation_id": "conv_123",
        "peer_nickname": "买家A",
        "content": "多少钱？",
        "ai_reply": "您好，这个128元，包邮的哦~",
        "ai_confidence": 0.92,
        "track": "fast",
        "timestamp": "2026-03-27T10:00:00"
    }
}
```

### 7.2 App 操作方式

```
App 操作 → HTTP POST bridge:13000/api/xxx

例如：
- 发送消息: POST /api/messages/send
- 切换模式: POST /api/mode/toggle
- 查看客户: GET /api/customers/:id
```

---

## 八、 错误处理和降级策略

### 8.1 Cookie 过期

```
Cookie 过期检测
├── 启动时校验 → 无效则不启动，通知商家
├── 运行中检测到 FAIL_SYS_SESSION_EXPIRED
│   → 标记账号为 expired
│   → 停止该账号的 WS 连接
│   → 通知 OpenClaw → 推送 App 紧急通知
│   → 每 30 分钟重试一次
└── 预警检测（每天检查）
    → 过期前 3 天：推送提醒
    → 过期前 1 天：推送紧急提醒
```

### 8.2 WS 断连

```
WS 连接断开
├── 自动重连（指数退避：1s, 2s, 4s, 8s, 16s）
├── 重连前刷新 Token
├── 10 次重连失败后停止，通知商家
└── 重连成功后同步最近消息（防止漏消息）
```

### 8.3 LLM 失败

```
LLM 调用失败
├── Fast Track 失败 → 降级到模板回复
├── Negotiation Track 失败 → 用规则策略 + 模板话术
├── Deep Track (OpenClaw) 超时 → 降级到本地 LLM 兜底
└── 所有 LLM 都不可用 → 发送默认回复"您好，稍后回复您~"
```

### 8.4 Bridge 进程崩溃

```
PM2 监控
├── 进程崩溃 → PM2 自动重启（最大 10 次）
├── 重启后 → 重新连接所有账号 WS
├── 连续崩溃 → 通知 OpenClaw → 推送 App
└── OpenClaw cron health check → 检测 bridge 存活
```

---

## 九、 安全设计

1. **Cookie 加密存储**：SQLite 中 raw_cookie 使用 AES-256 加密
2. **API 认证**：Bridge HTTP API 使用 JWT Bearer Token
3. **速率限制**：每个 IP 每分钟最多 60 次请求
4. **日志脱敏**：Cookie、消息内容不在日志中完整输出
5. **人工接管优先**：标记为 manual 的会话，AI 绝不自动回复

---

## 十、 PM2 配置

```javascript
// ecosystem.config.js
module.exports = {
  apps: [{
    name: "xianyu-bridge",
    script: "xianyu_bridge/main.py",
    interpreter: "python",
    args: "--port 13000",
    cwd: "./",
    env: {
      PYTHONUNBUFFERED: "1",
      LLM_API_KEY: "${LLM_API_KEY}",
      LLM_BASE_URL: "${LLM_BASE_URL}",
      LLM_MODEL_FAST: "qwen-flash",
      LLM_MODEL_DEEP: "qwen-plus",
      OPENCLAW_GATEWAY_URL: "${OPENCLAW_GATEWAY_URL}",
      OPENCLAW_GATEWAY_TOKEN: "${OPENCLAW_GATEWAY_TOKEN}",
    },
    max_restarts: 10,
    restart_delay: 5000,
    watch: false,
    log_date_format: "YYYY-MM-DD HH:mm:ss",
  }]
};
```
