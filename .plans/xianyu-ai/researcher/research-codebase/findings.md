# 代码库探索 - 研究发现

> 索引文件：记录所有探索发现和关键信息
> 最后更新: 2026-03-25

## 项目概览

### [ARCHITECTURE] 系统组成
根据 `README.md`，项目包含以下主要组件：

- **后端 API** (`backend/`): FastAPI 服务
- **商家端 App** (`xianyu-ai-app/`): Expo / React Native
- **Web 管理端** (`xianyu-web/`): Vite + React
- **AI 决策层** (`agents/`): 多 Agent 协作系统
- **浏览器执行器** (`services/xianyu_gateway/`): 真实协议侧车

### 技术栈
- **后端**: FastAPI + SQLAlchemy + Redis
- **数据库**: SQLite (本地) / PostgreSQL (生产)
- **AI 模型**: Claude API / qwen-flash / Doubao-1.5-lite-32k
- **前端**: React Native + Vite + React
- **网关**: xianyu-gateway (浏览器执行器)

### 当前可测能力
根据 `README.md:13-25`：
- 商家端 4 个主入口：消息/商品/客户/我的
- AI 建议回复、模板快捷回复
- AI 配置、通知设置、议价策略
- 营销、采购、发货功能
- FastAPI + SQLite 演示数据
- 商家自托管登录
- 闲鱼账号绑定与 Cookie 校验
- xianyu-gateway 实时同步
- "赚钱的虾" skillpack 提示注入
- 国内模型预设
- 安卓 APK 打包

## 文档结构

### API 文档 (`docs/API-DOC.md`)
- **认证 API** (`/api/v1/auth`): 登录、注册、登出、用户信息
- **消息 API** (`/api/v1/messages`): 会话列表、消息详情、AI 建议
- **商品 API** (`/api/v1/products`): 商品 CRUD、知识库管理
- **客户 API** (`/api/v1/customers`): 客户列表、画像、标签
- **统计 API** (`/api/v1/stats`): 总览、销售趋势、消息统计
- **配置 API** (`/api/v1/config`): AI 配置、通知配置

### 团队运营手册 (`CLAUDE.md`)
- **团队角色**: team-lead, backend-dev, frontend-dev, researcher, e2e-tester, reviewer
- **任务协议**: TaskCreate 格式、大任务下发、小任务处理
- **文档索引**: 架构、API 契约、不变量
- **核心协议**: 需求对齐、计划压力测试、3-Strike 上报、代码审查

## 代码文件统计

### Python 文件 (共 60+ 个)
**Agent 层** (`agents/`):
- `agents/action/`: auto_reply_agent.py, marketing_agent.py, procurement_agent.py, reply.py, shipping_agent.py
- `agents/brain/`: decision_engine.py, decision_engine_agent.py, marketing_decision_agent.py, negotiation.py, negotiation_agent.py, risk_control_agent.py
- `agents/memory/`: competitor_memory_agent.py, customer_profile.py, customer_profile_agent.py, market_intelligence_agent.py, product_knowledge.py, product_knowledge_agent.py
- `agents/perception/`: market_monitor.py, message_monitor.py, message_monitor_agent.py, platform_rule_agent.py, social_interaction_agent.py, user_behavior_agent.py

**后端层** (`backend/`):
- `backend/api/`: main.py (入口), database.py, auth_utils.py
- `backend/api/routes/`: account.py, auth.py, browser_agent.py, config.py, copilot.py, customer.py, marketing.py, message.py, procurement.py, product.py, shipping.py, stats.py, template.py, workflow.py
- `backend/orchestrator/`: service.py, models.py, store.py
- `backend/websocket/`: handler.py
- `backend/xianyu/`: service.py
- `backend/`: ai_coordinator.py, conversation_control.py, llm_provider.py, message_runtime.py, security.py, settings.py

**服务层** (`services/`):
- `services/browser_agent/`: runner.py
- `services/xianyu_gateway/`: app.py, manager.py, protocol.py

**测试** (`tests/`, `scripts/qa/`):
- 多个测试文件覆盖 API、集成、消息路由、模板等

### 文档文件 (共 40+ 个)
- `docs/`: 设计文档、API 文档、自托管方案
- `docs/archive/`: 历史过程文档
- `docs/design/`: 设计规范
- `docs/self-hosted/`: 部署方案
- `.plans/xianyu-ai/docs/`: 项目知识库

## 核心架构分析

### [ARCHITECTURE] 后端 API 架构 (`backend/api/main.py:1-149`)
**FastAPI 应用结构**:
- 路由组织: 14 个路由模块，包括认证、消息、商品、客户、统计、配置等
- 认证中间件 (第 58-93 行): JWT 认证，支持公开路径白名单
- CORS 配置: 支持跨域访问
- WebSocket 端点: `/ws` 和 `/ws/{user_id}`，实时通信
- 启动事件: 自动创建管理员账号

**路由列表** (第 96-111 行):
- `/api/v1/auth` - 认证
- `/api/v1/accounts` - 账号管理
- `/api/v1/browser-agents` - 浏览器执行器
- `/api/v1/messages` - 消息
- `/api/v1/products` - 商品
- `/api/v1/customers` - 客户
- `/api/v1/stats` - 统计
- `/api/v1/config` - 配置
- `/api/v1/templates` - 模板
- `/api/v1/copilot` - 商家 Copilot
- `/api/v1/workflows` - 工作流
- `/api/v1/shipping` - 发货
- `/api/v1/marketing` - 营销
- `/api/v1/procurement` - 采购

### [ARCHITECTURE] 数据库模型 (`database.py:1-253`)
**核心数据表** (共 11 个表):

1. **Customer** (客户表，第 17-33 行):
   - 字段: xianyu_id, name, region, age_range, spending_power, purchase_history, behavior, preferences
   - 关键指标: clv_score (客户生命周期价值), risk_level (风险等级)

2. **Product** (商品表，第 36-50 行):
   - 字段: xianyu_id, title, description, category, price, cost, stock, status

3. **ProductKnowledge** (商品知识表，第 53-62 行):
   - 字段: product_id, knowledge_type (spec/guide/faq/selling_point), content, embedding_id
   - 集成 ChromaDB 向量数据库

4. **Transaction** (交易表，第 65-77 行):
   - 字段: customer_id, product_id, transaction_type (inquiry/negotiate/purchase/refund), amount, ai_decision, outcome

5. **Message** (消息表，第 80-91 行):
   - 字段: chat_id, customer_id, direction (inbound/outbound), content, intent, sentiment

6. **ConversationAutomationState** (会话自动化状态表，第 94-110 行):
   - 字段: conversation_id, latest_customer_message_id, ai_paused_until, human_takeover_message_id, status
   - 状态: idle/waiting_human/manual_control/ai_reenabled/ai_replied

7. **DecisionLog** (决策日志表，第 113-124 行):
   - 字段: agent_name, context, decision, reasoning, outcome, confidence

8. **Account** (闲鱼账号表，第 127-139 行):
   - 字段: xianyu_id, nickname, cookie, health_score, status (active/degraded/banned)

9. **User** (用户表，第 142-152 行):
   - 字段: username, password_hash, role (super_admin/admin/operator/service), permissions

10. **BrowserAgentDevice** (浏览器执行器设备表，第 155-177 行):
    - 字段: label, pair_code, agent_token_hash, status (pairing/online/offline/error), platform, capabilities, account_id

11. **BrowserAgentTask** (浏览器执行器任务表，第 180-194 行):
    - 字段: device_id, task_type, payload, status (pending/in_progress/completed/failed), result, error

**数据库优化** (第 242-249 行):
- WAL 模式 (Write-Ahead Logging)
- 64MB 缓存
- 内存临时存储

### [ARCHITECTURE] Agent 系统架构 (`agents/brain/decision_engine.py:1-240`)
**决策引擎 Agent** (核心 AI 决策层):

**初始化** (第 16-33 行):
- 基于 AsyncOpenAI 客户端
- 支持自定义 API 地址和模型 (默认 doubao-pro-32k)
- 集成消息总线

**核心功能** (第 56-105 行):
- `make_decision()`: 智能决策，基于客户画像和消息内容生成回复
  - 构建决策提示词 (第 136-167 行)
  - 调用 AI 模型 (第 74-82 行)
  - 解析 AI 响应 (第 169-193 行)
  - 计算决策置信度 (第 195-212 行)
  - 发布决策到行动层 (第 95 行)

- `quick_reply()`: 快速回复 (第 107-126 行)
  - 基于意图的规则回复
  - 支持 availability_check, quality_inquiry, shipping_inquiry

- `batch_decision()`: 批量决策 (第 128-134 行)

**决策提示词结构** (第 136-167 行):
- 客户画像: ID, 消息次数, 购买意向评分, 议价次数, CLV 评分, 风险等级
- 当前消息: 内容, 意图, 紧急程度, 情感倾向
- 决策要求: JSON 格式输出 (action, message, strategy, reasoning, priority)

**默认决策** (第 214-231 行):
- AI 失败时的降级方案
- 基于意图的预设回复

### [ARCHITECTURE] BaseAgent 设计 (`base_agent.py:1-112`)
**Agent 基类** (所有 Agent 的父类):

**核心方法** (第 28-38 行):
- `process()`: 抽象方法，子类必须实现

**消息总线集成** (第 40-74 行):
- `publish()`: 发布消息到其他 Agent
- `subscribe()`: 订阅主题
- `_wrap_process()`: 包装处理函数，添加日志和错误处理

**生命周期管理** (第 95-103 行):
- `start()`: 启动 Agent
- `stop()`: 停止 Agent
- `get_status()`: 获取状态

### [ARCHITECTURE] 消息总线架构 (`message_bus.py:1-193`)
**Redis Stream 实现**:

**初始化** (第 18-29 行):
- 基于 Redis 异步客户端
- 支持自定义 Redis URL

**核心功能** (第 52-84 行):
- `publish()`: 发布消息到 Redis Stream
  - 标准消息格式: id, timestamp, source, target, action, payload, priority, ttl
  - Stream 键格式: `agent_stream:{topic}`

- `subscribe()`: 订阅主题 (第 85-94 行)
- `start_consumer()`: 启动消费者 (第 96-153 行)
  - 创建消费者组 (第 110-120 行)
  - 读取消息 (第 126-132 行)
  - 调用处理器 (第 142-143 行)
  - 确认消息 (第 146 行)

**消费者组** (第 110-120 行):
- 组名: `agent_group`
- 消费者名: `consumer_{topic}`
- 支持多个 Agent 并行消费

### [ARCHITECTURE] WebSocket 实时通信 (`backend/websocket/handler.py:1-403`)
**连接管理器** (第 14-257 行):

**连接管理** (第 27-55 行):
- `connect()`: 接受新连接，记录用户和会话订阅
- `disconnect()`: 断开连接，清理订阅

**消息推送** (第 83-185 行):
- `send_personal_message()`: 发送个人消息
- `broadcast()`: 广播给所有连接
- `broadcast_to_chat()`: 广播到指定会话订阅者
- `broadcast_to_user()`: 广播到指定用户的所有连接

**会话订阅** (第 131-156 行):
- `subscribe_chat()`: 订阅会话
- `unsubscribe_chat()`: 取消订阅

**通知功能** (第 157-248 行):
- `notify_new_message()`: 新消息通知
- `notify_ai_reply()`: AI 回复通知
- `notify_conversation_alert()`: 会话提醒通知

**WebSocket 消息处理** (第 302-356 行):
- `subscribe_chat`: 订阅会话
- `unsubscribe_chat`: 取消订阅
- `ping`: 心跳检测

### [ARCHITECTURE] 闲鱼网关协议 (`services/xianyu_gateway/protocol.py:1-428`)
**GoofishMtopClient** (HTTP API 客户端，第 92-219 行):

**初始化** (第 93-114 行):
- 解析 Cookie
- 创建 aiohttp 会话
- 设置请求头 (Origin, Referer, User-Agent)

**核心功能** (第 150-195 行):
- `call()`: 调用 mtop API
  - H5 Token 签名机制 (第 73-75 行)
  - 自动刷新 Token (第 154-160 行)
  - 错误处理: 会话过期、Token 空白

- `fetch_profile()`: 获取用户资料 (第 197-208 行)
  - userId, mainUserId, displayName, displayNick, avatar

- `fetch_live_token()`: 获取实时通道 Token (第 210-219 行)
  - access_token, device_id

**GoofishLiveClient** (WebSocket 实时通道，第 222-427 行):

**初始化** (第 242-270 行):
- 创建 aiohttp 会话
- 建立 WebSocket 连接
- 注册设备 (第 282-321 行)
- 启动心跳循环 (第 269 行)

**心跳机制** (第 323-335 行):
- 每 15 秒发送心跳
- 20 秒超时检测

**消息发送** (第 342-383 行):
- `send_message()`: 发送消息
  - Base64 编码内容
  - 构建消息 payload
  - 发送到 WebSocket

**消息监听** (第 385-427 行):
- `listen_forever()`: 持续监听消息
- `_ack_message()`: 确认消息
- `_is_heartbeat_response()`: 识别心跳响应
- `_is_sync_signal()`: 识别同步信号

### [ARCHITECTURE] 系统架构文档 (`.plans/xianyu-ai/docs/architecture.md:1-244`)
**分层架构** (第 8-34 行):
1. 用户层: 商家端 App (React Native), Web 管理端 (React)
2. API 网关层: FastAPI REST, WebSocket 实时通信
3. 业务逻辑层: 消息处理 Agent, 客户管理 Agent, 商品管理 Agent, 议价决策 Agent, 营销自动化 Agent, 采购建议 Agent
4. 数据层: PostgreSQL/SQLite, Redis 缓存/队列, ChromaDB 向量数据库
5. 外部集成层: xianyu-gateway 浏览器执行器, Claude API, 国内模型 (qwen/豆包)

**数据流** (第 89-115 行):
- 消息处理流程: 闲鱼平台 → xianyu-gateway → Redis队列 → 消息监控Agent → 决策引擎Agent → 自动回复Agent/人工干预 → xianyu-gateway → 闲鱼平台
- 客户数据流: 客户行为 → 数据采集 → 行为分析Agent → 客户画像Agent → 向量数据库存储 → 个性化决策

**关键设计决策** (第 195-227 行):
- D1: 采用多Agent架构 - 职责分离、易于扩展、容错性强
- D2: 使用真实协议侧车 - 闲鱼没有官方API，通过浏览器模拟
- D3: 向量数据库存储知识 - 需要语义搜索和相似度匹配
- D4: 移动端优先 - 商家主要使用手机
- D5: 国内模型支持 - 降低成本、提高响应速度

## 前端架构分析

### [ARCHITECTURE] 商家端 App (`xianyu-ai-app/`)

**技术栈** (基于 `App.tsx:1-125`):
- React Native + Expo
- Redux (状态管理)
- React Navigation (导航)
- React Native Paper (UI 组件)
- TanStack Query (数据请求)
- WebSocket (实时通信)

**应用结构** (`App.tsx:26-114`):
1. **启动流程** (第 32-48 行):
   - 从 AsyncStorage 加载配置: API Base URL, Token, Username
   - 默认 API 地址: `http://localhost:13000`
   - 支持自托管服务器地址

2. **认证流程** (第 51-73 行):
   - 未登录: 显示 `SelfHostedLoginScreen`
   - 已登录: 显示 `AppNavigator` + `LiveMessageBridge`
   - 持久化会话到本地存储

3. **Provider 层级** (第 84-113 行):
   - Redux Provider (全局状态)
   - QueryClientProvider (数据缓存)
   - PaperProvider (主题系统)
   - SafeAreaProvider (安全区域)
   - SessionProvider (会话上下文)

**导航结构** (`AppNavigator.tsx:1-116`):
- **Tab 导航**: 消息、商品、我的
- **消息栈**: MessageList → MessageDetail
- **商品栈**: ProductList → ProductDetail
- **我的栈**: Settings → AIConfig/Copilot/NotificationConfig/MessageTemplates/NegotiationStrategy/Account/BrowserAgent/Help/About

**API 客户端** (`client.ts:1-35`):
- 基于 Axios
- 请求拦截器 (第 11-21 行):
  - 动态加载 API Base URL
  - 自动添加 Bearer Token
- 响应拦截器 (第 24-27 行):
  - 直接返回 data 字段

**实时通信** (`LiveMessageBridge.tsx:1-207`):
1. **WebSocket 连接** (第 135-175 行):
   - URL 格式: `{ws|wss}://{host}/ws/{username}`
   - 自动重连 (3 秒延迟)
   - 心跳检测 (20 秒间隔)

2. **消息处理** (第 152-163 行):
   - 解析 JSON payload
   - 处理 `conversation_notification` 事件
   - 触发 Redux action 更新会话列表

3. **通知功能** (第 95-115 行):
   - 支持静音时段配置
   - 振动提醒 (移动端)
   - Snackbar 弹窗显示

**屏幕组件统计** (共 36 个文件):
- **消息** (3 个): MessageListScreen, MessageDetailScreen, MessageScreen
- **商品** (3 个): ProductListScreen, ProductDetailScreen, ProductScreen
- **客户** (3 个): CustomerListScreen, CustomerDetailScreen, CustomerScreen
- **设置** (9 个): SettingsScreen, AIConfigScreen, NotificationConfigScreen, MessageTemplateScreen, NegotiationStrategyScreen, AccountScreen, BrowserAgentScreen, HelpScreen, AboutScreen
- **其他** (4 个): CopilotScreen, MarketingScreen, ProcurementScreen, ShippingScreen, StatsScreen
- **认证** (1 个): SelfHostedLoginScreen

### [ARCHITECTURE] Web 管理端 (`xianyu-web/`)

**技术栈** (基于 `App.jsx:1-195`):
- React 18
- Vite (构建工具)
- 内联样式 (暂未使用 UI 框架)

**应用结构** (`App.jsx:1-195`):
1. **Tab 导航** (第 7-14 行):
   - 消息、商品、客户、营销、采购、发货

2. **页面组件** (第 55-128 行):
   - MessageScreen: 消息中心
   - ProductScreen: 商品管理
   - CustomerScreen: 客户管理
   - MarketingScreen: 营销中心
   - ProcurementScreen: 采购管理
   - ShippingScreen: 发货管理

3. **布局结构** (第 16-51 行):
   - 头部: 标题 + 副标题
   - 主体: 动态页面内容
   - 底部导航: Tab 切换

**状态**: Web 端为简化版原型，主要功能集中在移动端

## 技术栈总结

### 后端技术栈
- **框架**: FastAPI 0.104+
- **ORM**: SQLAlchemy 2.0+
- **数据库**: SQLite (开发) / PostgreSQL (生产)
- **缓存**: Redis 7+ (消息队列、会话存储)
- **向量数据库**: ChromaDB (知识库、客户画像)
- **AI 模型**: Claude 3, qwen-flash, Doubao-1.5-lite-32k
- **WebSocket**: 实时通信
- **认证**: JWT

### 前端技术栈
- **商家端**: React Native + Expo, Redux, React Navigation, React Native Paper
- **Web 端**: React + Vite
- **状态管理**: Redux (商家端)
- **数据请求**: TanStack Query (商家端), Axios (通用)
- **实时通信**: WebSocket

### 网关技术栈
- **HTTP 客户端**: aiohttp
- **WebSocket 客户端**: aiohttp
- **协议**: Goofish mtop API + Live WebSocket
- **浏览器自动化**: Playwright / Selenium (推测)

### 基础设施
- **容器化**: Docker (推测，未在代码中直接体现)
- **反向代理**: Nginx (推荐)
- **部署**: 自托管方案 (商家本地部署)

## 核心交互流程

### 消息处理完整流程
```
1. 闲鱼平台收到新消息
   ↓
2. xianyu-gateway (GoofishLiveClient) 监听到消息
   ↓
3. 触发 on_sync_signal 回调
   ↓
4. 后端 API 从 Redis 队列获取消息
   ↓
5. 消息监控 Agent (message_monitor_agent) 处理
   ↓
6. 客户画像 Agent (customer_profile_agent) 更新画像
   ↓
7. 决策引擎 Agent (decision_engine_agent) 生成回复
   ↓
8. 自动回复 Agent (auto_reply_agent) 执行发送
   ↓
9. xianyu-gateway (GoofishMtopClient) 发送到闲鱼
   ↓
10. WebSocket 推送到商家端 App
```

### 商家端启动流程
```
1. App 启动
   ↓
2. 从 AsyncStorage 加载配置
   ↓
3. 如果有 Token → 直接进入主界面
   ↓
4. 如果无 Token → 显示自托管登录页
   ↓
5. 用户输入服务器地址 + 账号密码
   ↓
6. 调用 /api/v1/auth/login
   ↓
7. 保存 Token 和 API Base URL
   ↓
8. 初始化导航和 WebSocket
   ↓
9. 显示主界面 (消息/商品/我的)
```

### 浏览器执行器配对流程
```
1. 商家端生成配对码
   ↓
2. 后端创建 BrowserAgentDevice 记录 (status=pairing)
   ↓
3. 浏览器执行器扫描配对码
   ↓
4. 执行器调用 /api/v1/browser-agents/agent/pair
   ↓
5. 后端验证配对码，更新 status=online
   ↓
6. 后端生成 agent_token_hash
   ↓
7. 执行器轮询 /api/v1/browser-agents/agent/tasks
   ↓
8. 后端推送任务到 Redis 队列
   ↓
9. 执行器领取任务并执行
   ↓
10. 上报结果，更新 task status
```

## 技术债务与潜在问题

### [BUG] 数据库并发限制
**位置**: `database.py:218-222`
**问题**: SQLite 在高并发写入场景下性能受限
```python
engine = create_engine(
    f"sqlite:///{DB_PATH}",
    echo=False,
    connect_args={'check_same_thread': False}
)
```
**影响**:
- 不适合大量客服席位和高并发写入
- 可能出现数据库锁等待

**建议**:
- 短期：使用 WAL 模式（已实现，第 242-249 行）
- 长期：提供 PostgreSQL 升级路径

### [BUG] LLM 调用超时配置
**位置**: `backend/llm_provider.py:26, 112`
**问题**: 3.5 秒超时可能过短，容易触发超时
```python
LLM_PROVIDER_TIMEOUT_SECONDS = 3.5
timeout=LLM_PROVIDER_TIMEOUT_SECONDS,
max_retries=0,
```
**影响**:
- 网络波动或模型响应慢时容易失败
- `max_retries=0` 没有重试机制

**建议**:
- 增加超时时间到 10-15 秒
- 添加重试机制（max_retries=2-3）
- 添加降级策略（超时后使用默认回复）

### [BUG] 向量数据库异常处理
**位置**: `vector_db.py:47-55`
**问题**: 空的 except 可能隐藏错误
```python
def _get_or_create_collection(self, name: str, metadata: Dict = None):
    try:
        return self.client.get_collection(name=name)
    except:  # ⚠️ 空的 except
        return self.client.create_collection(
            name=name,
            metadata=metadata or {}
        )
```
**影响**:
- 无法区分"集合不存在"和"真正的错误"
- 可能隐藏 ChromaDB 连接问题

**建议**: 捕获具体异常 `chromadb.exceptions.InvalidCollectionException`

### [BUG] WebSocket 连接断线重连
**位置**: `xianyu-ai-app/src/components/LiveMessageBridge.tsx:165-169`
**问题**: 3 秒固定延迟重连可能不够灵活
```typescript
socket.onclose = () => {
  clearTimers();
  if (!cancelled) {
    reconnectTimerRef.current = setTimeout(connect, 3000);  // 固定 3 秒
  }
};
```
**影响**:
- 服务器暂时不可用时，会持续重连消耗资源
- 缺少指数退避策略

**建议**: 实现指数退避重连（3s → 6s → 12s → 30s）

### [BUG] 闲鱼网关协议脆弱性
**位置**: `services/xianyu_gateway/protocol.py:187-194`
**问题**: 依赖闲鱼未公开的 mtop 协议，容易被风控
```python
if any("FAIL_SYS_SESSION_EXPIRED" in item for item in ret):
    raise GatewaySessionExpired("闲鱼登录态已过期")
```
**影响**:
- Cookie 失效频繁
- 平台风控可能导致账号被封
- 页面变动会导致协议失效

**建议**:
- 添加 Cookie 健康检查和自动刷新
- 实现多账号轮换
- 添加风控检测和告警

### [RESEARCH] 缺少监控和日志
**问题**:
- 没有统一的日志收集和分析
- 缺少性能监控（API 响应时间、Agent 决策时间）
- 缺少业务指标监控（消息处理成功率、AI 回复质量）

**建议**:
- 集成 Prometheus + Grafana
- 添加结构化日志（JSON 格式）
- 实现关键业务指标的 Dashboard

### [RESEARCH] 缺少自动化测试
**位置**: `tests/` 目录（测试文件较少）
**问题**:
- 测试覆盖度不足
- 缺少集成测试和端到端测试
- 缺少 Agent 系统的 Mock 测试

**建议**:
- 添加单元测试（pytest）
- 添加 API 集成测试（pytest + httpx）
- 添加 Agent 决策测试（Mock LLM 响应）

## 架构改进建议

### 1. 短期改进（1-2 周）

#### 1.1 增强 LLM 调用鲁棒性
**目标**: 减少 AI 调用失败率
**方案**:
- 增加超时时间到 10 秒
- 添加重试机制（3 次，指数退避）
- 实现降级策略（超时后使用规则回复）
- 添加 LLM 调用监控和告警

**优先级**: 🔴 高

#### 1.2 优化 WebSocket 重连机制
**目标**: 提升移动端连接稳定性
**方案**:
- 实现指数退避重连（3s → 6s → 12s → 30s）
- 添加连接状态指示器
- 离线消息缓存（上线后重发）

**优先级**: 🟡 中

#### 1.3 添加向量数据库异常处理
**目标**: 避免向量数据库故障影响主流程
**方案**:
- 捕获具体异常类型
- 向量查询失败时降级到关键词搜索
- 添加向量数据库健康检查

**优先级**: 🟡 中

### 2. 中期改进（1-2 个月）

#### 2.1 实现多数据库支持
**目标**: 支持从小规模到大规模的平滑升级
**方案**:
- 抽象数据库层（Repository Pattern）
- 支持 SQLite 和 PostgreSQL 切换
- 提供数据库迁移工具
- 文档化 PostgreSQL 升级路径

**优先级**: 🔴 高

#### 2.2 增强 Agent 系统
**目标**: 提升 Agent 决策质量和可维护性
**方案**:
- 实现 Agent 版本管理（A/B 测试）
- 添加 Agent 决策解释器
- 实现 Agent 性能监控
- 添加 Agent 决策人工审核

**优先级**: 🔴 高

#### 2.3 闲鱼网关稳定性
**目标**: 降低 Cookie 失效和风控风险
**方案**:
- 实现多账号轮换
- 添加 Cookie 健康检查和自动刷新
- 实现风控检测和告警
- 添加网关状态监控

**优先级**: 🔴 高

### 3. 长期改进（3-6 个月）

#### 3.1 微服务化
**目标**: 支持水平扩展和独立部署
**方案**:
- 拆分 Agent 系统为独立服务
- 拆分消息处理为独立服务
- 实现服务网格（Istio）
- 添加分布式链路追踪

**优先级**: 🟢 低

#### 3.2 多租户支持
**目标**: 支持多商家多账号隔离
**方案**:
- 实现租户隔离模型
- 添加租户配额管理
- 实现租户级监控和告警
- 添加租户数据备份和恢复

**优先级**: 🟢 低

#### 3.3 AI 模型优化
**目标**: 降低 AI 成本，提升响应速度
**方案**:
- 实现模型缓存（相似问题复用）
- 实现模型路由（简单问题用小模型）
- 训练专属模型（基于商家历史数据）
- 实现模型性能监控

**优先级**: 🟢 低

## 部署方案分析

### [ARCHITECTURE] 自托管部署架构 (`docs/self-hosted/SELF-HOSTED-DEPLOYMENT.md:1-285`)

**核心设计**:
- **手机端优先**: Android APK 为主交付
- **最小部署**: API + Redis + xianyu-gateway
- **数据本地化**: 所有数据保存在商家服务器
- **Docker Compose**: 单机部署，降低门槛

**服务组成** (第 32-56 行):
1. **推荐最小版**:
   - `api` (FastAPI) - 端口 13000
   - `redis` - 消息队列和缓存
   - `xianyu-gateway` - 闲鱼协议侧车

2. **完整版** (可选):
   - `merchant-web` - 商家 Web (端口 13001)
   - `admin-web` - 管理 Web (端口 13002)

**数据落盘** (第 67-80 行):
- `./volumes/data/xianyu.db` - SQLite 数据库
- `./volumes/data/app_config.json` - 应用配置
- `./volumes/data/message_templates.json` - 消息模板
- `./volumes/redis/` - Redis 持久化

**认证方案** (第 82-100 行):
- JWT 认证
- 环境变量预置管理员账号
- 支持多用户和角色管理

**AI 模型策略** (第 120-143 行):
- `qwen-flash` (通义千问) - 默认推荐
- `Doubao-1.5-lite-32k` (豆包) - 低成本方案
- OpenAI 兼容接口

**风险评估** (第 174-203 行):
1. **SQLite 限制**: 适合单商家、轻量并发
2. **闲鱼账号绑定**: 尚未接入官方授权
3. **AI 模型成本**: 商家需自行提供 API Key

**升级建议** (第 196-203 行):
- PostgreSQL 替代 SQLite
- 对象存储 + 日志归档
- 官方授权或稳定账号绑定方案
- HTTPS、域名、备份与监控

## AI 模型集成细节

### [RESEARCH] LLM Provider 实现 (`backend/llm_provider.py:1-200`)

**模型预设** (第 11-24 行):
- `qwen-flash`: 阿里云通义千问，快速回复
- `Doubao-1.5-lite-32k`: 火山引擎豆包，低成本

**核心功能**:

1. **generate_customer_reply** (第 55-134 行):
   - 生成客户回复
   - 支持自定义风格（formal/friendly/casual）
   - 注入商家配置（议价空间、发货承诺、售后承诺）
   - 集成"赚钱的虾"成交打法
   - 超时 3.5 秒，无重试

2. **run_copilot_command** (第 137-199 行):
   - 商家经营 Copilot
   - 基于给定事实生成建议
   - 支持 20 条事实输入
   - 集成"赚钱的虾"经营打法

**提示词工程** (第 79-96 行):
- 11 个要求控制回复质量
- 40-120 字符限制
- 优先促成成交
- 自然带商家落款

## 向量数据库集成

### [RESEARCH] ChromaDB 实现 (`vector_db.py:1-280`)

**集合设计** (第 30-43 行):
- `product_knowledge` - 商品知识向量库
- `customer_profiles` - 客户画像向量库
- `marketing_templates` - 营销模板向量库

**核心功能**:

1. **商品知识管理** (第 59-134 行):
   - `add_product_knowledge()` - 添加知识
   - `query_product_knowledge()` - 语义搜索
   - `update_product_knowledge()` - 更新知识
   - `delete_product_knowledge()` - 删除知识

2. **客户画像管理** (第 138-190 行):
   - `add_customer_profile()` - 添加画像
   - `query_similar_customers()` - 查询相似客户
   - 使用 upsert 支持更新

3. **营销模板管理** (第 194-249 行):
   - `add_marketing_template()` - 添加模板
   - `query_marketing_template()` - 语义搜索

**技术细节**:
- 余弦相似度 (hnsw:space: cosine)
- 持久化到 `./data/chroma`
- 全局单例模式

## 探索进度

### 已完成
- [x] 项目概览文档分析
- [x] 代码文件结构扫描
- [x] 文档结构梳理
- [x] 后端 API 架构分析
- [x] 数据库模型分析
- [x] Agent 系统架构分析
- [x] 消息总线机制分析
- [x] WebSocket 实时通信分析
- [x] 闲鱼网关协议分析
- [x] 系统架构文档分析
- [x] 商家端 App 结构分析
- [x] Web 管理端结构分析
- [x] 前后端交互模式分析
- [x] 技术栈总结
- [x] 核心交互流程梳理
- [x] AI 模型集成分析
- [x] 向量数据库集成分析
- [x] 部署方案分析
- [x] 技术债务识别
- [x] 架构改进建议

### 架构总结与发现
- [x] 系统整体架构理解
- [x] 核心组件识别
- [x] 数据流和调用链梳理
- [x] 技术决策记录
- [x] 技术债务和风险点
- [x] 改进建议和升级路径

## 索引

### 重要文件路径
- 后端入口: `backend/api/main.py`
- 数据库模型: `database.py`
- Agent 基类: `base_agent.py`
- 消息总线: `message_bus.py`
- Redis 配置: `redis_config.py`
- 向量数据库: `vector_db.py`
- 主程序: `xianyu_ai_swarm.py`, `xianyu_ai_swarm_main.py`

### 待深入研究
- AI 决策引擎: `agents/brain/decision_engine.py`
- 消息监控: `agents/perception/message_monitor.py`
- 客户画像: `agents/memory/customer_profile.py`
- 网关协议: `services/xianyu_gateway/protocol.py`
- WebSocket 处理: `backend/websocket/handler.py`
