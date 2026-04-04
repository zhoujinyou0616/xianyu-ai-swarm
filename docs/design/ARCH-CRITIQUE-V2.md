# 闲鱼 AI 客服架构 · 批判性审视与优化方案

> 日期：2026-03-27
> 方法论：第一性原理 + 严厉批判视角

---

## 一、上一版方案的 7 个致命问题

### 问题 1：Redis Stream 消息总线完全多余

**事实：** 五层 Agent 之间通过 Redis Stream 传递消息。感知层 publish → 记忆层 subscribe → 大脑层 subscribe → 行动层 subscribe。

**批判：** 处理一条闲鱼消息，要经过 4 次 Redis xadd + 4 次 xreadgroup + 4 次 xack，加上消费者组的开销。这在一个 **单进程就能搞定** 的场景里引入了：
- Redis 服务依赖（基础设施成本）
- 消息序列化/反序列化开销
- 消费者组创建、维护、错误处理
- 异步消息调试困难

**根本原因：** 五层架构是为"微服务分布式系统"设计的。但闲鱼客服是一个 **单机单进程** 场景——所有 Agent 在同一个 Python 进程里跑，为什么要用跨进程消息队列？

**结论：** 删掉 Redis Stream，改为同步 pipeline 调用。四层处理串行执行，延迟从 ~500ms 降到 ~100ms。

---

### 问题 2：五层架构的"层"划分是伪需求

逐层审视：

| 层 | 实际做的事 | 是否需要独立"层" |
|---|---|---|
| 感知层 `MessageMonitorAgent` | 关键词匹配意图、紧急度、情感 | ❌ 50 行代码的函数，不需要是 Agent |
| 记忆层 `CustomerProfileAgent` | 查数据库更新客户画像 | ⚠️ 有用但本质是数据库读写 |
| 大脑层 `DecisionEngineAgent` | 调 LLM 生成决策 | ✅ 核心层，保留 |
| 行动层 `AutoReplyAgent` | 选模板/发 Redis/格式化 | ❌ 就是拼字符串 + 发 HTTP |

**批判：** "五层架构"听起来专业，但实际上感知层和行动层的逻辑各只有几十行，强行抽象成独立 Agent + 消息订阅，增加了理解成本和调试复杂度。

**结论：** 合并为 **两层**——决策层（LLM + 议价逻辑）和数据层（客户画像 + 商品知识）。感知和行动作为决策层的前后置函数。

---

### 问题 3：消息链路太长，延迟不可接受

上一版的数据流：

```
闲鱼 WS → Python 脚本 → HTTP POST → OpenClaw 
→ sessions_spawn 子agent → LLM 推理 → 回调 
→ Python 脚本 → 闲鱼 WS 发送
```

**7 跳，每跳 20-200ms，总延迟 200ms-1.4s。**

再加上 LLM 推理时间（500ms-3s），用户感受到的总延迟 = **0.7s - 4.4s**。

闲鱼买家发了消息，等 4 秒才收到回复——体验极差。

**根本原因：** 把 OpenClaw 当"远端 AI 服务"来调用，而不是把 LLM 能力内置到消息处理进程中。

**结论：** 消息处理必须在一个进程内完成。OpenClaw 作为配置中心和通知中心，不作为每条消息的必经链路。

---

### 问题 4：Skill 不适合跑长连接服务

OpenClaw Skill 的设计意图是：
- 被触发 → 执行任务 → 返回结果
- 不是跑一个 7×24 的 WebSocket 长连接服务

上一版让 `scripts/start-gateway.py` 作为 Skill 脚本启动 WS 长连接——这在 Skill 生命周期管理上会很尴尬：
- OpenClaw 重启时 Skill 进程怎么办？
- 崩溃了谁负责重启？
- 日志怎么管理？

**结论：** WS 长连接服务应该是独立的 Python 进程（用 systemd / PM2 / Windows Service 管理），不是 Skill 脚本。Skill 只负责"被 OpenClaw 调用时执行操作"。

---

### 问题 5：App 推送设计依赖链脆弱

```
闲鱼消息 → Python 脚本 → OpenClaw → WebSocket → App
```

三个环节任一断开，商家就收不到通知：
- Python 脚本崩溃 → 通知中断
- OpenClaw 重启 → WebSocket 断开 → App 断开
- 网络波动 → App 掉线

**根本原因：** 把实时通知和 AI 处理耦合在同一条链路上。

**结论：** 通知和 AI 回复应该解耦。AI 回复是核心功能走内网；通知是辅助功能走推送服务。

---

### 问题 6：Cookie 管理被严重低估

闲鱼 Cookie 的生命周期：
- 获取：手动从浏览器 F12 复制
- 有效期：通常 7-30 天
- 过期：无预警，系统直接停止工作
- 刷新：**无法自动刷新**，必须重新手动操作

上一版用 cron 每 4 小时检查——检查完了怎么办？发现过期了也只能通知商家去手动操作。这不是技术问题能解决的。

**结论：** Cookie 过期是系统的 **最大运营风险**，必须在架构层面前置：
- 启动时校验
- 使用中监控
- 过期前预警（提前 3 天）
- 过期后优雅降级（通知商家，不丢失消息）

---

### 问题 7：多账号管理保留方向正确，但耦合过重

多账号管理是刚需（一个商家可能多个闲鱼号）。但上一版把多账号管理和 WS 连接、消息处理、Cookie 校验全塞在 `XianyuGatewayManager` 一个类里（400+ 行），违背单一职责。

**结论：** 拆分为独立的小模块，每个账号的状态机独立管理。

---

## 二、从第一性原理重新推导

### 核心问题是什么？

**一句话：让 AI 代替商家回复闲鱼买家消息，同时让商家随时能看到和接管。**

### 最少需要什么？

1. 一个和闲鱼保持连接的东西（收消息、发消息）
2. 一个能理解消息并生成回复的东西（AI）
3. 一个让商家知道发生了什么的东西（通知/展示）
4. 多个闲鱼号能同时工作

### 最简架构

```
[Xianyu WS] ←→ [一个 Python 进程] ←→ [LLM]
                      │
                      ├── 收消息 → AI 生成回复 → 发回去
                      └── 通知商家（OpenClaw message）
```

### 加上约束条件后的最简架构

约束条件：
- 必须用 ZeeLinClaw/OpenClaw → LLM 通过 OpenClaw 内置模型
- 必须有 Skill → 封装操作接口
- 必须有 App → 通知和展示层
- 必须多账号 → 账号管理器
- 保留决策和议价逻辑 → pipeline 而非消息总线

---

## 三、优化后的架构

### 3.1 核心原则

1. **单进程处理消息**——收消息、AI推理、发回复在一个 Python 进程内完成
2. **OpenClaw 是大脑和调度中心**——不是消息中转站
3. **Skill 是操作接口**——不是长连接服务
4. **通知和 AI 处理解耦**——通知失败不影响自动回复
5. **无 Redis 依赖**——用进程内 pipeline 替代消息队列

### 3.2 架构图

```
┌──────────────────────────────────────────────────────────────┐
│                      闲鱼平台 (Goofish)                       │
└───────────────────────────┬──────────────────────────────────┘
                            │ WS + HTTP
                            ▼
┌──────────────────────────────────────────────────────────────┐
│              xianyu-bridge (独立 Python 进程)                  │
│              用 PM2 / systemd 管理，7×24 运行                  │
│                                                              │
│  ┌────────────┐   ┌────────────┐   ┌─────────────────────┐  │
│  │ AccountMgr │   │ WS Manager │   │  Message Pipeline    │  │
│  │            │   │            │   │                     │  │
│  │ 账号状态机  │   │ 每账号独立  │   │  ① 感知(意图+情感)  │  │
│  │ Cookie校验  │   │ WS连接     │   │  ② 记忆(查画像)    │  │
│  │ 过期预警    │   │ 心跳保活    │   │  ③ 决策(LLM推理)   │  │
│  │ 多账号路由  │   │ 断线重连    │   │  ④ 议价(如需要)    │  │
│  └────────────┘   └────────────┘   │  ⑤ 发送回复         │  │
│       │                            └─────────────────────┘  │
│       │ ③ LLM 调用                                          │
│       ▼                                                     │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ LLM Provider (内置)                                    │  │
│  │  直接调 OpenAI-compatible API                          │  │
│  │  模型：qwen-flash / doubao / OpenClaw 内置             │  │
│  │  不经过 OpenClaw 转发，直连模型服务                      │  │
│  └────────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ OpenClaw Adapter                                       │  │
│  │  - 新消息到达时 → notify_openclaw()                     │  │
│  │  - 商家接管指令 ← receive_command()                     │  │
│  │  - 数据查询接口 → query_stats()                         │  │
│  └────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────┘
            │ 通知 & 命令
            ▼
┌──────────────────────────────────────────────────────────────┐
│              ZeeLinClaw / OpenClaw                            │
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ xianyu Skill │  │ Cron 定时     │  │ 推送通道          │  │
│  │              │  │              │  │                  │  │
│  │ - 查看消息    │  │ - Cookie预警  │  │ → App WebSocket  │  │
│  │ - 发送回复    │  │ - 每日统计    │  │ → Node 通知      │  │
│  │ - 切换模式    │  │ - 健康检查    │  │ → 微信/Telegram  │  │
│  │ - 查看统计    │  │              │  │                  │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
│                                                              │
│  ZeeLinClaw 是:                                              │
│  ✅ AI 大脑（复杂决策、非标准消息的推理）                      │
│  ✅ 调度中心（定时任务、异常告警）                             │
│  ✅ 通知中心（推送消息给商家）                                 │
│  ✅ 操作入口（Skill 接口）                                    │
│                                                              │
│  ZeeLinClaw 不是:                                            │
│  ❌ 每条消息的中转站（太慢）                                   │
│  ❌ WS 长连接的管理者（不是它的职责）                          │
└──────────────────────────────────────────────────────────────┘
            │
            ▼
┌──────────────────────────────────────────────────────────────┐
│              商家手机 App (Expo RN)                            │
│                                                              │
│  - WebSocket 连 OpenClaw，实时接收闲鱼消息通知                 │
│  - 查看消息历史、客户画像                                     │
│  - 手动接管 / 修改 AI 回复                                   │
│  - 管理账号和 Cookie                                         │
└──────────────────────────────────────────────────────────────┘
```

### 3.3 关键变化：消息处理不再经过 OpenClaw

```
之前（7 跳，慢）:
  闲鱼 → Python → HTTP → OpenClaw → spawn agent → LLM → callback → Python → 闲鱼

现在（3 跳，快）:
  闲鱼 → Python 进程内 pipeline → LLM 直连 → 闲鱼

OpenClaw 的角色:
  ✅ 被通知 "有新消息"（异步，不阻塞回复）
  ✅ 被问 "这条复杂消息怎么回"（仅非标准场景）
  ✅ 推送通知给商家
  ✅ 定时任务管理
```

### 3.4 两种 AI 模式

| 模式 | 触发条件 | 处理方 | 延迟 |
|------|---------|--------|------|
| **快速模式** | 标准意图（在吗/包邮/成色） | Python 进程内置规则 + LLM 直调 | 0.5-1.5s |
| **深度模式** | 复杂场景（议价/投诉/刁钻问题） | 转发到 OpenClaw，由 ZeeLinClaw 深度推理 | 2-5s |

大部分消息走快速模式，直接在进程内处理完。只有复杂的才找 ZeeLinClaw。

---

## 四、目录结构（大幅简化）

```
xianyu-ai-swarm/
├── xianyu_bridge/                    # 核心桥接服务（独立进程）
│   ├── __init__.py
│   ├── main.py                       # 进程入口
│   ├── account_manager.py            # 多账号管理
│   ├── ws_connection.py              # 闲鱼 WS 协议
│   ├── mtop_client.py                # mtop HTTP API
│   ├── cookie_guard.py               # Cookie 生命周期管理
│   │
│   ├── pipeline/                     # 消息处理流水线（替代五层消息总线）
│   │   ├── __init__.py
│   │   ├── intent.py                 # ① 感知：意图识别 + 情感分析
│   │   ├── memory.py                 # ② 记忆：客户画像 + 商品知识
│   │   ├── decision.py               # ③ 决策：LLM 推理 + 议价策略
│   │   └── reply.py                  # ④ 行动：生成回复 + 发送
│   │
│   ├── llm/                          # LLM 调用层
│   │   ├── provider.py               # LLM 统一接口
│   │   └── prompts/                  # 提示词模板
│   │       ├── classify.txt
│   │       ├── price.txt
│   │       ├── tech.txt
│   │       └── default.txt
│   │
│   ├── openclaw_adapter.py           # OpenClaw 通知/命令接口
│   └── db.py                         # SQLite 数据层
│
├── xianyu-skill/                     # OpenClaw Skill（薄层）
│   ├── SKILL.md                      # 技能描述
│   ├── scripts/
│   │   ├── status.py                 # 查看网关状态
│   │   ├── send.py                   # 手动发送消息
│   │   ├── sync.py                   # 手动同步消息
│   │   └── toggle.py                 # 切换自动/手动模式
│   └── references/
│       └── deployment.md
│
├── xianyu-app/                       # Expo 手机 App（保留，简化推送层）
│   ├── App.tsx
│   ├── src/
│   │   ├── screens/
│   │   │   ├── MessagesScreen.tsx    # 消息列表
│   │   │   ├── ChatScreen.tsx        # 会话详情（含 AI 建议）
│   │   │   ├── AccountsScreen.tsx    # 账号管理
│   │   │   └── SettingsScreen.tsx    # 设置
│   │   ├── services/
│   │   │   ├── openclaw-ws.ts        # OpenClaw WebSocket 连接
│   │   │   └── api.ts               # REST API（连 xianyu_bridge）
│   │   └── ...
│   └── ...
│
├── data/                             # 数据目录
│   ├── xianyu.db                     # SQLite
│   └── accounts.json                 # 账号配置
│
├── ecosystem.config.js               # PM2 配置（管理 xianyu_bridge 进程）
└── README.md
```

**和上一版相比：**
- 删掉了整个 `agents/` 五层独立 Agent 目录
- 删掉了 `message_bus.py`（Redis Stream）
- 删掉了 `base_agent.py`（不需要 Agent 基类）
- 合并为 `pipeline/` 四个简单文件
- Skill 变成真正的薄层（只调 xianyu_bridge 的 HTTP 接口）
- 新增 `llm/` 直连模型服务
- 新增 `cookie_guard.py` 专门管 Cookie 生命周期

---

## 五、核心代码设计

### 5.1 消息处理 Pipeline（替代五层消息总线）

```python
# xianyu_bridge/pipeline/__init__.py

class MessagePipeline:
    """单进程内串行 pipeline，替代 Redis Stream 五层消息总线"""

    def __init__(self, db, llm_provider, account_manager):
        self.intent = IntentClassifier(llm_provider)
        self.memory = CustomerMemory(db)
        self.decision = DecisionEngine(llm_provider)
        self.reply = ReplySender(account_manager)

    async def process(self, account_id, message) -> Optional[str]:
        """
        收到一条闲鱼消息 → 返回 AI 回复文本
        整个过程在一个 async 调用内完成，无 Redis，无跨进程通信
        """
        # ① 感知：意图 + 情感（纯规则，<5ms）
        intent_result = self.intent.classify(message.content)

        # 如果是人工接管模式，跳过 AI，只通知商家
        if message.conversation_id in self.manual_mode_set:
            await self.notify_merchant(message, intent_result)
            return None

        # ② 记忆：查客户画像（数据库查询，<20ms）
        profile = self.memory.get_or_update(
            message.peer_user_id, message.content, intent_result
        )

        # ③ 决策：LLM 生成回复（200ms-2s）
        if intent_result.intent in ("negotiation", "complaint"):
            # 复杂场景：带议价策略的深度推理
            reply_text = await self.decision.decide_with_negotiation(
                message, profile, intent_result
            )
        else:
            # 标准场景：快速回复
            reply_text = await self.decision.quick_reply(
                message, profile, intent_result
            )

        # ④ 发送
        await self.reply.send(account_id, message, reply_text)

        # ⑤ 异步通知商家（不阻塞回复发送）
        asyncio.create_task(
            self.notify_merchant(message, intent_result, reply_text)
        )

        return reply_text
```

### 5.2 OpenClaw 适配器（通知但不阻塞）

```python
# xianyu_bridge/openclaw_adapter.py

class OpenClawAdapter:
    """
    xianyu_bridge → OpenClaw 的单向通知 + 双向命令
    核心原则：通知是 fire-and-forget，不阻塞消息处理
    """

    async def notify_new_message(self, account_id, message, reply):
        """通知 OpenClaw 有新消息（商家可在 App 看到）"""
        # 通过 OpenClaw REST API 或 sessions_send
        try:
            await self._post("/api/notify", {
                "type": "xianyu_message",
                "account_id": account_id,
                "conversation_id": message.conversation_id,
                "content": message.content,
                "ai_reply": reply,
            })
        except Exception:
            pass  # 通知失败不影响自动回复

    async def notify_cookie_expiring(self, account_id, days_left):
        """Cookie 即将过期，推送紧急通知"""
        # 这才是真正需要 OpenClaw 确保送达的场景
        await self._post("/api/alert", {
            "type": "cookie_expiring",
            "account_id": account_id,
            "days_left": days_left,
        })

    async def get_manual_mode_conversations(self):
        """从 OpenClaw 获取人工接管的会话列表"""
        return await self._get("/api/state/manual_mode")

    async def execute_command(self, command):
        """OpenClaw Skill 发来的命令（手动发消息/切模式等）"""
        ...
```

### 5.3 账号管理器（拆小）

```python
# xianyu_bridge/account_manager.py

class AccountManager:
    """每个账号一个 AccountSlot，独立状态机"""

    def __init__(self):
        self.slots: Dict[str, AccountSlot] = {}

    async def start_account(self, account_id, raw_cookie):
        slot = AccountSlot(account_id, raw_cookie)
        await slot.validate_cookie()      # 启动时校验
        await slot.start_ws_connection()  # 建立WS连接
        slot.start_heartbeat()            # 心跳保活
        slot.start_cookie_monitor()       # Cookie 过期监控
        self.slots[account_id] = slot

    async def stop_account(self, account_id):
        ...

    def get_slot(self, account_id) -> AccountSlot:
        ...


class AccountSlot:
    """单个账号的完整生命周期"""
    account_id: str
    raw_cookie: str
    ws: GoofishLiveClient
    cookie_expires_at: datetime  # 预估过期时间
    connected: bool
    last_message_at: datetime
    manual_conversations: set    # 人工接管的会话
```

---

## 六、OpenClaw 的实际角色

| 职责 | 说明 | 频率 |
|------|------|------|
| **Cookie 过期告警** | cron 检测 → 推送通知给商家 | 每 6 小时 |
| **每日客服统计** | cron 任务 → 生成摘要推送给商家 | 每天 22:00 |
| **网关健康监控** | cron 检查 xianyu_bridge 进程存活 | 每 5 分钟 |
| **Skill 操作入口** | 商家通过对话式操作："查看闲鱼消息""给 xxx 发消息" | 按需 |
| **复杂消息兜底** | pipeline 处理不了的极端场景，转给 ZeeLinClaw 深度推理 | 偶尔 |
| **App 推送中转** | 新消息通知 → App WebSocket | 每条消息 |

**OpenClaw 不做的事：**
- ❌ 不做每条消息的中转（太慢）
- ❌ 不管 WS 长连接（不是它的职责）
- ❌ 不替代 SQLite 数据库（App 数据直接从 xianyu_bridge 查）

---

## 七、和上一版对比

| 维度 | 上一版 | 本版 |
|------|--------|------|
| Redis 依赖 | ✅ 必须 | ❌ 不需要 |
| 消息处理延迟 | 0.7-4.4s (7 跳) | 0.3-2s (进程内) |
| Agent 层数 | 5 层 (4 个 Redis 消费者) | pipeline 4 步 (函数调用) |
| 代码量 | ~3000 行 Agent 框架 | ~800 行 pipeline |
| OpenClaw 角色 | 每条消息必经 | 通知 + 调度 + 兜底 |
| Cookie 风险 | cron 检查 | 启动校验 + 运行监控 + 过期前 3 天预警 |
| App 通知链路 | 闲鱼→OpenClaw→App | 闲鱼→bridge→OpenClaw→App（通知独立于回复） |
| 进程管理 | Skill 脚本（生命周期模糊） | PM2/systemd 独立进程 |
| 可维护性 | 5 个 Agent 类 + 消息总线 + Redis | 4 个 pipeline 函数 + 1 个账号管理器 |

---

## 八、实施路径（3 天）

### Day 1：Bridge 核心

1. `xianyu_bridge/main.py` 进程入口
2. `ws_connection.py` 闲鱼 WS 连接（迁移 protocol.py）
3. `mtop_client.py` mtop API（迁移 service.py 核心）
4. `account_manager.py` 多账号管理
5. `cookie_guard.py` Cookie 生命周期
6. 本地测试：连上闲鱼，收消息，手动回复

### Day 2：Pipeline + LLM

1. `pipeline/intent.py` 意图分类
2. `pipeline/memory.py` 客户画像（迁移 customer_profile.py 数据库部分）
3. `pipeline/decision.py` 决策 + 议价（迁移 decision_engine.py + negotiation.py 核心逻辑）
4. `pipeline/reply.py` 回复发送
5. `llm/provider.py` LLM 调用
6. 端到端测试：收消息 → AI 自动回复 → 发送到闲鱼

### Day 3：OpenClaw 集成 + App

1. `openclaw_adapter.py` 通知接口
2. Skill `SKILL.md` + 操作脚本
3. Cron 定时任务配置
4. App 推送层改造
5. Cookie 预警机制
6. 整体联调
