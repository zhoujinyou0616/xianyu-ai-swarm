# 消息系统架构研究报告

## 研究概述

本报告分析闲鱼AI智能客服系统的消息系统架构，重点研究：
- 现有的浏览器执行器协议
- 消息同步和发送的技术实现
- 后端 API 架构
- 数据流和状态管理

## 1. 架构概览

### 1.1 系统分层架构

```
┌─────────────────────────────────────────────────────────────┐
│                    移动端 / Web 管理端                        │
│                   (Expo / Vite + React)                      │
└─────────────────────────────────────────────────────────────┘
                              ↓ HTTP/WebSocket
┌─────────────────────────────────────────────────────────────┐
│                      FastAPI 后端                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ 浏览器执行器  │  │  消息路由    │  │  AI 决策编排     │  │
│  │   API        │  │  /message    │  │  orchestrator    │  │
│  └──────────────┘  └──────────────┘  └──────────────────┘  │
└─────────────────────────────────────────────────────────────┘
          ↓                                  ↓
┌─────────────────────┐          ┌──────────────────────┐
│  浏览器执行器        │          │   xianyu-gateway      │
│  (商家电脑)          │          │   (独立 sidecar)      │
│  - Playwright       │          │   - mtop 协议        │
│  - Cookie 管理      │          │   - WebSocket        │
└─────────────────────┘          └──────────────────────┘
          ↓                                  ↓
┌─────────────────────────────────────────────────────────────┐
│                      闲鱼平台 (Goofish)                      │
│                   www.goofish.com                            │
└─────────────────────────────────────────────────────────────┘
```

### 1.2 数据库模型

核心数据表（`database.py`）：

| 表名 | 用途 | 关键字段 |
|------|------|---------|
| `Customer` | 客户信息 | xianyu_id, name, clv_score, preferences |
| `Message` | 消息记录 | chat_id, customer_id, direction, content, sentiment |
| `Product` | 商品信息 | xianyu_id, title, price, stock |
| `ConversationAutomationState` | 会话自动化状态 | conversation_id, status, ai_paused_until |
| `Account` | 账号绑定 | xianyu_id, cookie, health_score |
| `BrowserAgentDevice` | 浏览器执行器设备 | agent_token_hash, status, capabilities |

## 2. 浏览器执行器协议

### 2.1 配对流程

**入口**：`backend/api/routes/browser_agent.py`

1. **手机端生成配对码**
   - API: `POST /api/v1/browser-agents/pairings`
   - 生成 6 位配对码（10分钟有效期）
   - 创建 `BrowserAgentDevice` 记录，状态为 `pairing`

2. **电脑端执行器配对**
   - API: `POST /api/v1/browser-agents/agent/claim`
   - 验证配对码
   - 生成 `agent_token`（SHA256 哈希存储）
   - 设备状态变更为 `online`

### 2.2 心跳机制

- API: `POST /api/v1/browser-agents/agent/heartbeat`
- 上报内容：
  - `current_url`: 当前页面 URL
  - `page_title`: 页面标题
  - `login_state`: 登录状态 (login_required/logged_in/unknown)
  - `last_error`: 最近错误
- 心跳间隔默认 8 秒

### 2.3 任务执行模型

**任务类型**（`SUPPORTED_TASK_TYPES`）：
- `open_goofish_im`: 打开闲鱼 IM 页面
- `check_login_state`: 检查登录状态
- `capture_snapshot`: 截图
- `navigate`: 导航到指定 URL
- `sync_recent_messages`: 同步最近消息

**任务生命周期**：
```
pending → in_progress → completed/failed
```

**任务队列**：
- 下发: `POST /api/v1/browser-agents/devices/{device_id}/tasks`
- 获取: `GET /api/v1/browser-agents/agent/tasks/next`
- 回传: `POST /api/v1/browser-agents/agent/tasks/{task_id}/result`

### 2.4 浏览器执行器实现

**位置**：`services/browser_agent/runner.py`

**核心组件**：

1. **BrowserAgentApi**: 与后端通信
   - 认证: `X-Agent-Token` header
   - 配对: `claim()`
   - 心跳: `heartbeat()`
   - 任务: `next_task()`, `complete_task()`
   - 同步: `sync_messages()`

2. **BrowserOperator**: Playwright 操作
   - `start()`: 启动持久化浏览器上下文
   - `detect_login_state()`: 检测登录状态
   - `build_sync_payload()`: 构建同步数据

3. **同步循环**：
   ```python
   # 双循环模型
   - heartbeat_loop(): 8秒间隔上报状态
   - sync_loop(): 18秒间隔自动同步消息
   - task_poll(): 3秒间隔拉取任务
   ```

## 3. 消息同步技术方案

### 3.1 同步数据结构

**API**：`POST /api/v1/browser-agents/agent/sync/messages`

**Payload**（`AgentSyncMessagesPayload`）：
```python
{
    "login_profile": {...},      # 登录用户信息
    "web_profile": {...},        # Web 画像信息
    "sessions": [...],           # 会话列表
    "messages_by_session": {     # 会话消息映射
        "session_id": [...]
    },
    "item_details_by_id": {      # 商品详情
        "item_id": {...}
    },
    "request_context": {...}     # 请求上下文
}
```

### 3.2 数据导入流程

**核心函数**：`backend/xianyu/service.py:ingest_sync_payload_to_local_db()`

**处理步骤**：

1. **用户档案解析**
   - 提取 `user_id`, `main_user_id`, `display_name`, `avatar`
   - 归一化用户 ID（去除 `@` 后缀）

2. **会话遍历**
   - 过滤系统会话
   - 提取 `session_id`（支持多种路径解析）
   - 提取 `version`（消息版本号）
   - 收集关联的 `item_id`

3. **消息导入**
   - 按 `session_id` 分组消息
   - 解析消息方向（inbound/outbound）
   - 提取时间戳、内容、发送者信息
   - 去重：基于 `(chat_id, content, created_at)` 元组

4. **商品导入**
   - 批量获取商品详情（最多 12 个）
   - 解析标题、价格、描述

5. **客户记录**
   - 创建/更新 `Customer` 记录
   - 关联 `xianyu_id` 和 `preferences`

### 3.3 同步触发机制

1. **自动同步**：浏览器执行器每 18 秒自动触发
2. **手动同步**：手机端调用 `sync_recent_messages` 任务
3. **实时通知**：同步完成后通过 WebSocket 广播新消息

### 3.4 WebSocket 广播

**位置**：`backend/websocket/handler.py`

**广播事件**：
- `new_message`: 新消息
- `conversation_alert`: 会话提醒（未读消息）

**广播目标**：
- 特定会话订阅者: `broadcast_to_chat(conversation_id, payload)`
- 全局通知: `notify_conversation_alert(...)`

## 4. 消息发送技术方案

### 4.1 发送链路

**API**：`POST /api/v1/messages/send`

**路径决策**：
```python
gateway_client.enabled AND bound_account AND peer_user_id
    ↓ YES
走 xianyu-gateway 真实发送
    ↓ NO
走 demo_store 模拟发送
```

### 4.2 网关发送协议

**客户端**：`backend/gateway/client.py:XianyuGatewayClient`

**发送方法**：
```python
async def send_message(
    account_id: str,
    conversation_id: str,
    peer_user_id: str,
    content: str
) -> Dict[str, Any]
```

**网关内部 API**：
- `POST /internal/send/{account_id}`
- 需要 `X-Gateway-Token` 认证
- 网关内部使用 mtop 协议发送到闲鱼

### 4.3 peer_user_id 解析

**函数**：`backend/api/routes/message.py:_resolve_peer_user_id()`

**解析优先级**：
1. `Customer.xianyu_id`（最准确）
2. `Message.customer_id`（回退）
3. `conversation_id`（最后回退）

**伪客户过滤**：
- 排除 `name == "未知会话"` 且 `xianyu_id.startswith("session:")`
- 排除没有真实 `preferences` 的记录

### 4.4 发送后处理

1. **数据库记录**
   - 创建 `Message` 记录（`direction="outbound"`）
   - `intent="human_manual_reply"`

2. **会话控制刷新**
   - 调用 `refresh_conversation_control()`
   - 更新 `ConversationAutomationState`

3. **WebSocket 广播**
   - 广播 `new_message` 事件
   - 所有订阅该会话的客户端实时收到

### 4.5 真实发送强制接口

**API**：`POST /api/v1/messages/send-real`

**特点**：
- 强制走 xianyu-gateway
- 网关未配置返回 503
- 未绑定账号返回 404
- 无法识别 peer_user_id 返回 400

## 5. AI 自动回复集成

### 5.1 工作流服务

**位置**：`backend/orchestrator/service.py:MessageWorkflowService`

**方法**：
```python
async def execute_auto_reply(
    db: Session,
    message: DBMessage,
    force: bool = False
) -> WorkflowResult
```

### 5.2 回复触发条件

**在同步消息时触发**（`browser_agent.py:sync_agent_messages`）：

```python
if (
    had_previous_sync
    and latest_customer
    and transition.get("changed")
    and state.status == "ai_reenabled"
    and get_current_ai_config().get("auto_reply")
):
    auto_reply_targets.append(latest_customer)
```

### 5.3 回复状态

| 状态 | 含义 |
|------|------|
| `disabled` | AI 自动回复未开启 |
| `manual_review` | 命中转人工规则 |
| `waiting_human` | 人工处理窗口（5 分钟） |
| `manual_control` | 人工已介入 |
| `already_sent` | 已生成自动回复 |
| `sent` | 已发送 |

## 6. 会话控制系统

### 6.1 状态模型

**表**：`ConversationAutomationState`

**状态值**：
- `idle`: 空闲
- `waiting_human`: 等待人工处理
- `manual_control`: 人工接管
- `ai_reenabled`: AI 重新启用
- `ai_replied`: AI 已回复

### 6.2 状态刷新

**函数**：`backend/conversation_control.py:refresh_conversation_control()`

**核心逻辑**：
- 检测最新客户消息
- 检查人工接管窗口
- 更新 `ai_paused_until`
- 返回状态转换信息

## 7. 关键技术细节

### 7.1 Cookie 管理

**提取**：`services/browser_agent/runner.py:export_cookie_string()`
- 从 Playwright 上下文提取 Cookie
- 目标域名：
  - `https://www.goofish.com`
  - `https://h5api.m.goofish.com`

**验证**：`backend/xianyu/service.py:inspect_cookie()`
- 必需键：`cookie2`, `t`, `_tb_token_`
- 推荐键：`_m_h5_tk`, `_m_h5_tk_enc`
- 健康评分：0.0 ~ 1.0

### 7.2 会话 ID 提取

**函数**：`services/browser_agent/runner.py:_extract_session_id()`

**支持路径**：
- `session.sessionId`
- `session.id`
- `id`

### 7.3 消息去重

**策略**：基于 `(chat_id, content, created_at)` 元组

**实现**：在 `ingest_sync_payload_to_local_db()` 中使用集合去重

### 7.4 错误处理

**浏览器执行器**：
- 心跳携带 `last_error`
- 任务失败记录 `error` 字段
- 设备状态变更为 `error`

**网关通信**：
- HTTP 异常转为 `HTTPException`
- 超时设置：`aiohttp.ClientTimeout(total=20)`

## 8. 技术栈总结

| 层级 | 技术 |
|------|------|
| 前端 | Expo / React Native, Vite + React |
| 后端 | FastAPI, SQLAlchemy |
| 数据库 | SQLite (本地) / PostgreSQL (生产) |
| 浏览器自动化 | Playwright (Chromium) |
| 网关通信 | aiohttp |
| 实时通信 | WebSocket |
| AI | Claude API / 国内模型 |

## 9. 关键文件索引

### 后端核心
- `backend/api/routes/browser_agent.py` - 浏览器执行器 API
- `backend/api/routes/message.py` - 消息路由 API
- `backend/gateway/client.py` - 网关客户端
- `backend/xianyu/service.py` - 闲鱼服务（同步、导入）
- `backend/orchestrator/service.py` - AI 工作流
- `backend/conversation_control.py` - 会话控制
- `backend/websocket/handler.py` - WebSocket 处理器

### 浏览器执行器
- `services/browser_agent/runner.py` - 执行器主程序

### 数据模型
- `database.py` - 数据库模型定义

### 文档
- `docs/self-hosted/XIANYU_GATEWAY_PROTOCOL.md` - 网关协议
- `docs/self-hosted/BROWSER_AGENT_EXECUTOR.md` - 浏览器执行器方案

## 10. 架构优势

1. **关注点分离**：协议细节下沉到 xianyu-gateway
2. **真实浏览器**：Playwright 持久化上下文，反爬虫友好
3. **双向同步**：自动同步 + 手动触发
4. **实时通知**：WebSocket 广播新消息
5. **状态管理**：会话级自动化状态机
6. **可观测性**：心跳、截图、错误上报

## 11. 潜在改进点

1. **消息去重**：当前基于内容去重，可考虑基于消息 ID
2. **增量同步**：当前全量拉取，可改为增量拉取
3. **离线缓存**：浏览器执行器离线时缓存消息
4. **批量发送**：支持批量消息发送 API
5. **消息重试**：发送失败时的重试机制
6. **会话归档**：旧会话归档策略

## 12. 结论

现有架构已经实现了完整的消息同步和发送链路，核心优势是：

1. **双通道设计**：xianyu-gateway (真实协议) + 浏览器执行器 (备用/调试)
2. **状态同步**：WebSocket 实时推送，前端无轮询
3. **AI 集成**：自动回复与工作流编排无缝集成
4. **会话控制**：人工接管/AI 自动切换

下一步可根据实际业务需求优化增量同步、消息重试等细节。
