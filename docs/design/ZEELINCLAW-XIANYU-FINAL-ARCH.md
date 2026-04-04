# 闲鱼 AI 客服 · ZeeLinClaw 集成最终方案

> 日期：2026-03-27  
> 目标：用 ZeeLinClaw + OpenClaw Skill 体系重构闲鱼 AI 客服系统  
> 保留：五层 Agent 架构 + 多账号管理 + 闲鱼协议层  
> 新增：ZeeLinClaw 作为 AI 大脑 / Skill 技能化 / App 实时推送

---

## 一、总体架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                        闲鱼平台 (Goofish)                           │
│              wss://wss-goofish.dingtalk.com                         │
│              h5api.m.goofish.com (mtop API)                         │
└──────────────────────────┬──────────────────────────────────────────┘
                           │ WebSocket 长连接 + mtop HTTP
                           ▼
┌─────────────────────────────────────────────────────────────────────┐
│  xianyu-gateway-skill (OpenClaw Skill)                              │
│  ┌───────────────────┐  ┌──────────────────┐  ┌─────────────────┐  │
│  │ WS Bridge 服务     │  │ mtop API 封装     │  │ Cookie 管理     │  │
│  │ (protocol.py)     │  │ (service.py)      │  │ (多账号)        │  │
│  │ - 心跳保活         │  │ - 发送消息         │  │ - 登录态校验    │  │
│  │ - 收消息回调       │  │ - 拉取会话/历史    │  │ - Token 刷新    │  │
│  │ - 发送消息         │  │ - 商品/客户查询    │  │ - 过期检测      │  │
│  └────────┬──────────┘  └──────────────────┘  └─────────────────┘  │
│           │ 收到新消息 (HTTP callback → OpenClaw)                    │
│           │ AI 回复 (OpenClaw → 调用 skill send 接口)               │
└───────────┼─────────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  ZeeLinClaw / OpenClaw (AI 大脑)                    │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │ main session (主会话)                                        │   │
│  │  ├─ 收到闲鱼消息 → 调用五层 Agent pipeline 处理              │   │
│  │  ├─ 感知层 → 记忆层 → 大脑层 → 行动层                       │   │
│  │  └─ 生成回复 → 回调 skill 发送                               │   │
│  └──────────────────────────────────────────────────────────────┘   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────────────┐  │
│  │ cron 定时任务 │  │ subagent     │  │ 推送通知                  │  │
│  │ - Cookie检测  │  │ (复杂分析)   │  │ → 商家手机 App           │  │
│  │ - 消息轮询    │  │ - 竞品分析   │  │ → OpenClaw Node          │  │
│  │ - 数据统计    │  │ - 营销策略   │  │ → Telegram / 微信        │  │
│  └──────────────┘  └──────────────┘  └──────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
            │
            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    商家手机 App (Expo RN)                            │
│  ├─ 实时消息推送 (OpenClaw WebSocket / webhook)                     │
│  ├─ 消息列表 + AI 建议回复 + 手动接管                               │
│  ├─ 商品管理 / 客户管理 / 数据统计                                   │
│  └─ 账号配置 / Cookie 绑定                                          │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 二、模块职责划分

### 保留不变（从现有项目迁移）

| 模块 | 原路径 | 新路径 | 说明 |
|------|--------|--------|------|
| 五层 Agent | `agents/` | `skill/xianyu-gateway/agents/` | 感知→记忆→大脑→行动层全部保留 |
| 消息总线 | `message_bus.py` | `skill/xianyu-gateway/core/message_bus.py` | Redis Stream 消息总线 |
| BaseAgent | `base_agent.py` | `skill/xianyu-gateway/core/base_agent.py` | Agent 基类 |
| 闲鱼 mtop API | `backend/xianyu/service.py` | `skill/xianyu-gateway/xianyu/mtop_client.py` | HTTP API 封装 |
| 闲鱼 WS 协议 | `services/xianyu_gateway/protocol.py` | `skill/xianyu-gateway/xianyu/ws_protocol.py` | WebSocket 协议 |
| 多账号管理 | `services/xianyu_gateway/manager.py` | `skill/xianyu-gateway/xianyu/account_manager.py` | 多账号状态管理 |
| 数据模型 | `database.py` | `skill/xianyu-gateway/core/database.py` | SQLite + SQLAlchemy |
| 向量库 | `vector_db.py` | `skill/xianyu-gateway/core/vector_db.py` | 客户画像向量检索 |

### 重新设计

| 模块 | 说明 | 技术选型 |
|------|------|----------|
| AI 调用层 | 原来自建 OpenAI SDK 调用 → 改为 OpenClaw 转发 | ZeeLinClaw LLM |
| 消息入口 | 原来 FastAPI 独立运行 → 改为 Skill 脚本 + OpenClaw 回调 | OpenClaw Skill |
| App 推送 | 原来自建 WebSocket → 改为 OpenClaw 通道 | OpenClaw WebSocket / Node |
| 配置管理 | 原来 `.env` 文件 → 改为 OpenClaw config | OpenClaw config |
| 定时任务 | 原来 shell 脚本 → 改为 OpenClaw cron | OpenClaw cron |

### 删除 / 不再需要

| 模块 | 原因 |
|------|------|
| `backend/api/` FastAPI 主入口 | 由 OpenClaw 替代 API 层 |
| `backend/llm_provider.py` | 由 OpenClaw LLM 替代 |
| `backend/ai_coordinator.py` | 由 OpenClaw session 调度替代 |
| `backend/gateway/client.py` | 合并到 skill 内部 |
| `xianyu-web/` Web 管理端 | App 替代，或后续按需重建 |
| 各种 `start*.sh` 脚本 | 由 skill + cron 管理 |

---

## 三、Skill 目录结构

```
~/AppData/Roaming/ZeeLinClaw/SKILLs/xianyu-gateway/
├── SKILL.md                          # 技能入口描述
├── config.example.json               # 配置模板
│
├── core/                             # 核心框架（保留原项目）
│   ├── __init__.py
│   ├── base_agent.py                 # Agent 基类
│   ├── message_bus.py                # Redis Stream 消息总线
│   ├── database.py                   # SQLite 数据模型
│   └── vector_db.py                  # 向量数据库
│
├── agents/                           # 五层 Agent（保留原项目）
│   ├── perception/
│   │   ├── message_monitor.py        # 感知层 - 消息监控
│   │   └── message_monitor_agent.py
│   ├── memory/
│   │   ├── customer_profile.py       # 记忆层 - 客户画像
│   │   └── product_knowledge.py      # 记忆层 - 商品知识
│   ├── brain/
│   │   ├── decision_engine.py        # 大脑层 - 决策引擎
│   │   └── negotiation.py            # 大脑层 - 议价策略
│   └── action/
│       ├── auto_reply_agent.py       # 行动层 - 自动回复
│       └── reply.py                  # 行动层 - 回复模板
│
├── xianyu/                           # 闲鱼协议层（保留原项目）
│   ├── __init__.py
│   ├── mtop_client.py                # mtop HTTP API（提取自 service.py）
│   ├── ws_protocol.py                # WebSocket 协议（提取自 protocol.py）
│   ├── account_manager.py            # 多账号管理（提取自 manager.py）
│   └── cookie_manager.py             # Cookie 生命周期管理
│
├── bridge/                           # 桥接层（新设计）
│   ├── __init__.py
│   ├── openclaw_adapter.py           # OpenClaw 消息适配器
│   ├── webhook_server.py             # 本地 webhook 接收 OpenClaw 回调
│   └── pipeline.py                   # 消息处理 pipeline 编排
│
├── scripts/                          # 可执行脚本
│   ├── start-gateway.py              # 启动闲鱼 WS 网关桥接
│   ├── sync-messages.py              # 手动同步消息
│   ├── check-cookies.py              # 检查所有账号 Cookie 状态
│   └── send-reply.py                 # 发送回复（被 OpenClaw 回调）
│
├── references/                       # 参考文档
│   ├── agent-pipeline.md             # Agent pipeline 说明
│   ├── protocol.md                   # 闲鱼协议笔记
│   └── deployment.md                 # 部署指南
│
└── prompts/                          # 提示词（从 XianyuAutoAgent 借鉴）
    ├── classify_prompt.txt
    ├── price_prompt.txt
    ├── tech_prompt.txt
    └── default_prompt.txt
```

---

## 四、核心数据流

### 4.1 买家消息 → AI 回复 → 闲鱼

```
[闲鱼买家发消息]
    │
    ▼
GoofishLiveClient.listen_forever()        ← ws_protocol.py
    │  收到 sync signal
    ▼
account_manager._sync_signal()            ← account_manager.py
    │  拉取新消息，解析出：
    │  {conversation_id, peer_user_id, content, account_id}
    ▼
openclaw_adapter.forward_to_openclaw()    ← openclaw_adapter.py
    │  HTTP POST → OpenClaw webhook
    │  或 sessions_send() 到 main session
    ▼
[ZeeLinClaw main session 收到闲鱼消息]
    │
    ├─ 1. 感知层 (MessageMonitorAgent)
    │     → 意图识别、紧急度、情感分析
    │
    ├─ 2. 记忆层 (CustomerProfileAgent)
    │     → 查/更新客户画像、购买历史
    │
    ├─ 3. 大脑层 (DecisionEngineAgent)
    │     → LLM 生成决策：回复/议价/转人工
    │     →议价时调用 NegotiationAgent
    │
    ├─ 4. 行动层 (AutoReplyAgent)
    │     → 生成最终回复文本
    │
    ▼
openclaw_adapter.send_reply()             ← openclaw_adapter.py
    │  调用 skill send-reply 脚本
    ▼
scripts/send-reply.py
    │  → GoofishLiveClient.send_message()
    ▼
[闲鱼买家收到 AI 回复]
```

### 4.2 OpenClaw 消息适配器设计

```python
# bridge/openclaw_adapter.py 核心接口

class OpenClawAdapter:
    """OpenClaw ↔ 闲鱼网关的消息桥接"""

    async def forward_to_openclaw(self, message: XianyuMessage):
        """闲鱼新消息 → OpenClaw"""
        # 方案A: 通过 sessions_send 发到 main session
        # 方案B: 通过 HTTP POST 发到 OpenClaw webhook

    async def send_reply(self, account_id, conversation_id, peer_user_id, content):
        """OpenClaw AI 回复 → 闲鱼"""
        # 调用 account_manager 获取 live client
        # 通过 WS 发送消息

    async def notify_app(self, event_type, data):
        """通知商家 App"""
        # 通过 OpenClaw message 工具推送
        # 或通过 nodes.notify 推送
```

### 4.3 商家 App 推送流程

```
[闲鱼新消息到达]
    │
    ▼
openclaw_adapter.forward_to_openclaw()
    │
    ▼
[ZeeLinClaw 处理消息]
    │
    ├─ 1. 调用 message tool 推送到商家 App
    │     message(action="send", channel="openclaw-weixin", ...)
    │
    ├─ 2. 或通过 nodes.notify() 推送通知
    │     nodes(action="notify", title="闲鱼新消息", body="...")
    │
    └─ 3. 或通过 App WebSocket 推送
          App 连接 OpenClaw WebSocket 端点
```

---

## 五、OpenClaw 配置

### 5.1 Skill 触发规则 (SKILL.md 描述)

```yaml
触发条件:
  - 用户说 "闲鱼消息" / "闲鱼客服" / "查看闲鱼"
  - 收到 webhook 回调 type=xianyu_message
  - 定时任务触发
```

### 5.2 Cron 定时任务

| 任务 | 间隔 | 说明 |
|------|------|------|
| cookie-health-check | 每 4 小时 | 检查所有账号 Cookie 是否过期，过期则通知商家 |
| message-sync | 每 30 分钟 | 轮询同步闲鱼消息（兜底，WS 是主通道） |
| daily-stats | 每天 22:00 | 生成当日客服统计摘要推送给商家 |
| account-monitor | 每 10 分钟 | 检查 WS 连接状态，断线自动重连 |

### 5.3 环境变量 (OpenClaw config)

```json
{
  "xianyu": {
    "redis_url": "redis://localhost:6379",
    "db_path": "./data/xianyu.db",
    "accounts": [
      {
        "account_id": "account_001",
        "xianyu_id": "user_xxx",
        "cookie_env_key": "XIANYU_COOKIE_001",
        "auto_start_live": true
      }
    ],
    "reply_mode": "auto",       // auto | semi_auto | manual
    "reply_delay_ms": 1500,     // 模拟人工回复延迟
    "max_bargain_rounds": 3,    // 最大议价轮次
    "notify_channel": "webchat"  // 推送渠道
  }
}
```

---

## 六、App 接收闲鱼消息方案

### 推荐方案：OpenClaw Node 配对 + App 内建

```
┌──────────────────────────────────────────────────┐
│  商家手机                                         │
│  ┌──────────────────────────────────────────┐    │
│  │  闲鱼管家 App (Expo RN)                  │    │
│  │                                          │    │
│  │  1. WebSocket 长连接 → OpenClaw /ws      │    │
│  │     - 实时接收闲鱼新消息                  │    │
│  │     - AI 建议回复展示                     │    │
│  │     - 手动接管 / 修改回复                 │    │
│  │                                          │    │
│  │  2. 本地推送通知                          │    │
│  │     - OpenClaw Node 配对后                │    │
│  │     - nodes.notify() → 手机系统通知       │    │
│  │                                          │    │
│  │  3. 功能页面                              │    │
│  │     - 消息列表 / 会话详情                  │    │
│  │     - 商品管理 / 客户画像                  │    │
│  │     - 账号配置 / Cookie 绑定              │    │
│  │     - AI 设置 / 议价策略                   │    │
│  └──────────────────────────────────────────┘    │
└──────────────────────────────────────────────────┘
```

**App 连接 OpenClaw 的两种模式：**

1. **直连模式**：App 直接 WebSocket 连接 OpenClaw Gateway
   - App `ws://服务器IP:3000/ws`
   - 实时性最好，延迟 <100ms
   - 适合 App 和 OpenClaw 在同一局域网

2. **Node 配对模式**：手机安装 OpenClaw Node 客户端
   - 通过 `nodes.notify()` 推送系统通知
   - 延迟稍高，但无需维护 WS 连接
   - 适合后台运行

---

## 七、实施步骤（按优先级）

### Phase 1：Skill 骨架 + WS 网关桥接（1-2 天）

1. 创建 Skill 目录结构
2. 迁移 `protocol.py` → `ws_protocol.py`
3. 迁移 `service.py` → `mtop_client.py`
4. 迁移 `manager.py` → `account_manager.py`
5. 编写 `start-gateway.py` 桥接脚本
6. 编写 `SKILL.md`

### Phase 2：OpenClaw 集成 + 消息 pipeline（1 天）

1. 实现 `openclaw_adapter.py`
2. 实现消息收发的完整链路
3. 测试：闲鱼消息 → OpenClaw → AI 回复 → 闲鱼

### Phase 3：五层 Agent 接入（1 天）

1. 迁移 `agents/` 五层架构
2. 迁移 `message_bus.py` + `base_agent.py`
3. 调整 Agent 层的 LLM 调用 → 使用 OpenClaw 内置 LLM
4. 迁移数据库模型和向量库

### Phase 4：App 推送 + 定时任务（1 天）

1. 配置 OpenClaw cron 定时任务
2. 实现 App WebSocket 推送
3. 实现 Cookie 过期检测和通知
4. 端到端测试

### Phase 5：优化和上线（1 天）

1. 提示词优化（借鉴 XianyuAutoAgent）
2. 错误恢复和重连机制完善
3. 多账号并发测试
4. 文档编写

---

## 八、关键设计决策

### Q1: 为什么不用 FastAPI 独立服务了？

OpenClaw 本身就是消息网关 + AI 引擎。再跑一个 FastAPI 是重复建设。
Skill 的 `scripts/` 承担了所有启动和操作入口，通过 OpenClaw 统一调度。

### Q2: Agent 五层架构的 LLM 调用怎么变？

原来每个 Agent 内部 `AsyncOpenAI().chat.completions.create()` 直接调模型。
改造后有两种方式：

- **方式 A（推荐）**: Agent 内部调用改为调 OpenClaw 的 `sessions_spawn` 子 agent 来生成回复
- **方式 B**: Agent 内部继续用 OpenAI SDK，但模型地址指向 OpenClaw 的 LLM 代理端口

方式 A 完全走 OpenClaw 体系；方式 B 改动最小但不够"原教旨"。

### Q3: 多账号怎么管理？

保留原有 `XianyuGatewayManager` 设计。每个闲鱼账号一个 `GatewayAccountState`：
- 独立的 WS 连接和心跳
- 独立的 Cookie 生命周期
- 消息按 `account_id` 路由到对应处理流程

### Q4: Cookie 怎么给？

两种方式：
1. **环境变量**: OpenClaw config 中配置每个账号的 Cookie
2. **App 绑定**: 通过 App 提交 Cookie，存入 SQLite，skill 启动时读取

### Q5: 人工接管怎么办？

保留 XianyuAutoAgent 的 `toggle_keywords` 设计：
- App 上切开关 → OpenClaw 收到指令 → 标记该会话为人工模式
- 人工模式下 AI 不自动回复，只推送消息给 App
- 商家在 App 手动回复 → 通过 skill 发送到闲鱼

---

## 九、技术栈总览

| 层 | 技术 | 来源 |
|----|------|------|
| 闲鱼协议 | aiohttp + websocket | 原项目保留 |
| AI 大脑 | ZeeLinClaw / OpenClaw | **新接入** |
| 消息总线 | Redis Stream | 原项目保留 |
| 五层 Agent | Python asyncio | 原项目保留 |
| 数据存储 | SQLite + ChromaDB | 原项目保留 |
| 手机 App | Expo React Native | 原项目保留，改造推送层 |
| 推送通知 | OpenClaw message / Node | **新接入** |
| 定时任务 | OpenClaw cron | **新接入** |
| 技能封装 | OpenClaw Skill | **新接入** |
