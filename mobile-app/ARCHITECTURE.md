# ZeeLin 闲鱼主权 AI 系统 — 最终架构设计文档

> 版本: v3.0 | 日期: 2026-03-28
> 状态: 待确认

---

## 一、项目概述

### 目标

构建一个 AI 驱动的闲鱼店铺全自动化运营系统，实现：
- 闲鱼消息自动回复（客服）
- 智能议价（阶梯降价策略）
- 商品上架/下架管理
- 客户画像与运营统计
- 市场竞品分析与定价建议
- 卖家只需"一句话指挥"，AI 全权运营

### 核心原则

1. **必须基于 ZeeLinClaw/OpenClaw 生态** — 使用 Skill + Cron + Agent 能力
2. **Android App 作为操作终端** — 手机是闲鱼的主战场
3. **AccessibilityService 替代私有协议** — 不逆向闲鱼，不抓 Cookie，不依赖 WS/mtop
4. **复用已有能力** — zeelin-xianyu-auto-ops Skill、OpenClaw Cron、message 推送
5. **最少自建代码** — 只在必须的地方写新代码

---

## 二、系统架构总览

```
┌─────────────────────────────────────────────────────────────────────┐
│                        用户触点层                                    │
│                                                                     │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────────────┐   │
│  │ 聊天界面       │  │ Android App   │  │ 闲鱼 App（已登录）     │   │
│  │ (webchat/TG)  │  │ (Companion)   │  │ 原生操作              │   │
│  │ 自然语言指挥   │  │ Dashboard     │  │ 收/发消息、上架商品    │   │
│  │ 日常查询       │  │ 消息/商品/客户 │  │ 浏览市场              │   │
│  └───────┬───────┘  └───────┬───────┘  └───────────┬───────────┘   │
│          │                  │                      │               │
└──────────┼──────────────────┼──────────────────────┼───────────────┘
           │                  │                      │
           ↓                  ↓                      ↓ AccessibilityService
┌─────────────────────────────────────────────────────────────────────┐
│                     ZeeLinClaw / OpenClaw 层                         │
│                                                                     │
│  ┌─────────────────────────────────────────────────────────────┐   │
│  │ zeelin-xianyu-auto-ops Skill（ClawHub 已有）                 │   │
│  │                                                             │   │
│  │ · 意图分类（classify_message.py）                            │   │
│  │ · 5 种回复类型（default/price/tech/delivery/after-sales）    │   │
│  │ · 议价话术生成（reply-playbook.md 阶梯策略）                  │   │
│  │ · 商品文案生成（listing-playbook.md 标题/描述/标签）          │   │
│  │ · 浏览器自动化 SOP（browser-sop.md）                         │   │
│  │                                                             │   │
│  │ 触发方式：                                                   │   │
│  │ · 聊天中自然语言触发（"闲鱼回复"/"帮我上架"）                 │   │
│  │ · App 通过 WebSocket 请求触发                                │   │
│  │ · Cron 定时任务触发                                          │   │
│  └─────────────────────────────────────────────────────────────┘   │
│                                                                     │
│  ┌───────────────────────────┐  ┌───────────────────────────────┐  │
│  │ Cron 定时任务              │  │ 推送通知                      │  │
│  │                           │  │                               │  │
│  │ · 闲鱼消息轮询（每5min）   │  │ · message → webchat/TG/微信   │  │
│  │ · 每日运营日报（22:00）    │  │ · App 推送（FCM）             │  │
│  │ · 健康检查（每10min）      │  │                               │  │
│  │ · 定价建议（每周一10:00）  │  │                               │  │
│  └───────────────────────────┘  └───────────────────────────────┘  │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
           │                                          │
           ↓ WebSocket                                ↓ HTTP API
┌─────────────────────────────────────────────────────────────────────┐
│                     xianyu-bridge（Python 数据引擎）                  │
│                                                                     │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────────┐   │
│  │ FastAPI     │ │ SQLite     │ │ 统计引擎   │ │ 议价策略引擎   │   │
│  │ REST API    │ │ 6 张表     │ │ 日报生成   │ │ 阶梯降价       │   │
│  │ 端口 13000  │ │ 数据持久化 │ │ 趋势分析   │ │ 策略配置       │   │
│  └────────────┘ └────────────┘ └────────────┘ └────────────────┘   │
│                                                                     │
│  不包含：WS连接、mtop API、Cookie管理、Pipeline、LLM                  │
│  这些职责已由 AccessibilityService + OpenClaw Skill 承担             │
│                                                                     │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 三、各模块详细设计

### 3.1 Android Companion App

**定位**：用户的手机端操作中心 + 自动化执行引擎

#### 3.1.1 核心能力：AccessibilityService

```
闲鱼 App 界面变化 → AccessibilityService 监听
    ↓
提取消息内容（读取界面节点）
    ↓
发送给 OpenClaw（WebSocket）→ AI 生成回复
    ↓
AccessibilityService 自动填写 + 点击发送
```

具体实现：
- 监听 `com.taobao.idlefish`（闲鱼包名）的界面变化和通知
- 解析聊天页面的消息列表、输入框、发送按钮
- 多级节点定位策略（resource-id → text → class → 层级推断）
- 人类模拟延迟（1-3 秒随机等待）
- 自动模式/手动模式切换

#### 3.1.2 自动回复流程

```
1. 闲鱼收到新消息 → 系统通知
2. AccessibilityService 检测到通知
3. 两种处理路径：

   路径 A：自动回复（简单消息）
   ├── 提取消息内容
   ├── 发给 OpenClaw Skill → 意图分类 + 话术生成
   ├── 收到回复文本
   ├── 点击通知打开闲鱼 → 定位输入框 → 填入文本 → 点击发送
   └── 记录到 Bridge DB

   路径 B：推送确认（复杂消息）
   ├── 提取消息内容
   ├── 发给 OpenClaw Skill → 分类为"需确认"
   ├── 推送通知到 Companion App
   ├── 用户在 App 查看/编辑回复
   └── 确认后 AccessibilityService 发送
```

**消息分级规则**：

| 级别 | 消息类型 | 处理方式 |
|------|---------|---------|
| L1 自动 | 问候（"在吗/你好"）、有货吗、包邮吗、发货时间 | 自动回复，无需确认 |
| L2 自动+通知 | 议价第1-2轮、商品咨询、成色询问 | 自动回复，同时推送 App 通知 |
| L3 需确认 | 议价第3轮+、投诉、退货、大额砍价 | 推送 App，等待用户确认 |
| L4 人工接管 | 纠纷、真假争议、脱离平台交易诱导 | 推送 App，建议人工处理 |

#### 3.1.3 商品上架流程

```
1. 用户在 Companion App 描述商品（文字/语音）
2. 发给 OpenClaw → AI 生成标题/描述/标签/定价建议
3. 用户在 App 内确认/编辑
4. AccessibilityService 操作闲鱼 App：
   a. 打开"发布"页面
   b. 填写标题、描述、价格、分类
   c. 用户手动选择图片（安全性考虑）
   d. 点击发布
5. 记录到 Bridge DB
```

#### 3.1.4 App 界面

| 页面 | 功能 | 数据来源 |
|------|------|---------|
| Dashboard | 今日概览（消息数/AI回复数/议价成功率）+ 自动模式开关 | Bridge API |
| Messages | 消息列表（每个会话：头像+昵称+最新消息+状态） | Bridge API |
| ChatDetail | 单个会话详情（消息气泡 + 快速回复 + 模式切换） | Bridge API |
| Products | 商品列表（上架中/已下架/一键擦亮/改价） | Bridge API |
| ProductPublish | 上架新商品（AI 生成文案 + 确认发布） | OpenClaw Skill |
| Customers | 客户画像（标签/购买记录/风险等级） | Bridge API |
| Strategy | 议价策略配置（温和/激进/专家）+ 话术模板 | Bridge API |
| Settings | OpenClaw 连接 + Bridge 地址 + 通知设置 + 服务状态 | 本地配置 |

#### 3.1.5 技术栈

- Kotlin + Jetpack Compose（UI）
- AccessibilityService（自动化引擎）
- OkHttp WebSocket（连接 OpenClaw）
- Retrofit（连接 Bridge API）
- Room（本地数据缓存）
- Hilt（依赖注入）
- FCM（推送通知）
- Min SDK 24（Android 7.0），Target SDK 34

#### 3.1.6 权限需求

```xml
<!-- 核心 -->
<uses-permission android:name="android.permission.BIND_ACCESSIBILITY_SERVICE" />
<uses-permission android:name="android.permission.BIND_NOTIFICATION_LISTENER_SERVICE" />

<!-- 网络 -->
<uses-permission android:name="android.permission.INTERNET" />

<!-- 前台服务（保持 AccessibilityService 存活） -->
<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission android:name="android.permission.FOREGROUND_SERVICE_SPECIAL_USE" />

<!-- 开机自启 -->
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

<!-- 推送 -->
<uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
```

---

### 3.2 OpenClaw / ZeeLinClaw 层

**定位**：AI 大脑 + 调度中枢

#### 3.2.1 zeelin-xianyu-auto-ops Skill（已有，ClawHub 安装）

**能力**（已有，不需要改）：
- 意图分类：`scripts/classify_message.py`（正则匹配 5 种类型）
- 回复话术：`references/reply-playbook.md`（每种类型的回复策略 + 示例）
- 商品文案：`references/listing-playbook.md`（标题公式/正文结构/定价建议）
- 浏览器 SOP：`references/browser-sop.md`（回复/上架/批量处理流程）

**使用方式**：
1. 聊天中直接触发："帮我回复闲鱼买家"、"闲鱼上架商品"
2. App 通过 WebSocket 发消息给 OpenClaw → 触发 Skill
3. Cron 定时任务触发

#### 3.2.2 Cron 定时任务

| 任务名 | 频率 | 说明 |
|--------|------|------|
| xianyu-auto-poll | 每 5 分钟 | 检查 App 上报的未处理消息，生成回复指令 |
| xianyu-daily-report | 每天 22:00 | 从 Bridge 拉取统计数据，生成运营日报推送到聊天 |
| xianyu-health-check | 每 10 分钟 | 检查 App WebSocket 连接状态、Bridge 进程存活 |
| xianyu-price-suggest | 每周一 10:00 | 搜索市场竞品价格，生成定价建议 |
| xianyu-customer-sync | 每 30 分钟 | 同步客户画像数据 |

#### 3.2.3 推送通知

| 场景 | 推送方式 | 内容 |
|------|---------|------|
| 日报 | message → webchat/TG | "今日消息 XX 条，AI 回复 XX 条..." |
| 复杂消息需确认 | App 推送（FCM） | "客户 XXX 正在议价第 3 轮，建议回复：..." |
| 服务异常 | message → webchat/TG | "闲鱼 App 连接断开，请检查" |
| 定价建议 | message → webchat/TG | "建议 XXX 商品调价至 XX 元" |

---

### 3.3 xianyu-bridge（Python 数据引擎，精简版）

**定位**：纯数据层，不参与消息收发和 AI 处理

#### 3.3.1 目录结构

```
xianyu-bridge/
├── xianyu_bridge/
│   ├── __init__.py
│   ├── main.py          # uvicorn 启动入口
│   ├── config.py         # Pydantic Settings
│   ├── db.py             # SQLAlchemy 模型
│   ├── http_api.py       # FastAPI REST API
│   └── stats.py          # 统计计算引擎
├── data/                 # SQLite 数据文件
├── requirements.txt
└── ecosystem.config.js   # PM2 进程管理
```

**不包含**（这些由其他层承担）：
- ~~ws_connection.py~~ → 由 AccessibilityService 替代
- ~~mtop_client.py~~ → 由 AccessibilityService 替代
- ~~cookie_guard.py~~ → 不需要 Cookie
- ~~pipeline/~~ → 由 OpenClaw Skill 替代
- ~~llm/~~ → 由 OpenClaw Agent 替代
- ~~account_manager.py~~ → 简化为 App 内配置

#### 3.3.2 数据库设计（SQLite，6 张表）

```sql
-- 账号
accounts (
  id, xianyu_id, nickname, seller_user_id,
  status(active/inactive),
  auto_mode(auto/manual),
  negotiation_strategy(gentle/aggressive/expert),
  created_at, updated_at
)

-- 商品
products (
  id, account_id, item_id, title, price,
  original_price, cost_price, description,
  category, status(active/sold/removed),
  knowledge,
  created_at
)

-- 客户
customers (
  id, account_id, xianyu_user_id, nickname, avatar_url,
  tags(JSON array), message_count, purchase_count,
  total_spent, last_message_at, first_message_at,
  notes, risk_level(LOW/MEDIUM/HIGH),
  created_at
)

-- 消息
messages (
  id, account_id, conversation_id, peer_user_id,
  direction(inbound/outbound), content, content_type,
  sender_type(customer/ai/manual),
  intent, ai_confidence,
  processing_track(fast/negotiation/deep),
  processing_time_ms,
  created_at
)

-- 议价记录
negotiations (
  id, account_id, conversation_id, customer_id, product_id,
  base_price, offered_price, counter_price,
  round_number, strategy,
  result(accepted/rejected/ongoing),
  created_at
)

-- 每日统计
daily_stats (
  id, account_id, date,
  total_messages, ai_replies, manual_replies,
  deep_track_count, negotiations, negotiation_success,
  avg_response_time_ms, avg_confidence,
  created_at
)
```

#### 3.3.3 HTTP API 端点

认证：`Authorization: Bearer <bridge_secret>`

```
# 健康检查
GET  /health

# 账号
GET  /api/accounts
POST /api/accounts
PUT  /api/accounts/{id}
DELETE /api/accounts/{id}

# 消息
GET  /api/messages?account_id=&conversation_id=&limit=50
POST /api/messages                              # 记录消息
GET  /api/conversations?account_id=             # 会话列表

# 商品
GET  /api/products?account_id=&status=active
POST /api/products                              # 记录商品
PUT  /api/products/{id}
GET  /api/products/{id}

# 客户
GET  /api/customers?account_id=
GET  /api/customers/{id}
PUT  /api/customers/{id}

# 统计
GET  /api/stats/daily?account_id=&date=
GET  /api/stats/summary                        # 总览

# 策略
GET  /api/settings/strategy?account_id=
POST /api/settings/strategy                    # 设置议价策略

# 事件（供 Cron 拉取）
GET  /api/events/pending                       # 待处理事件列表
POST /api/events/{id}/done                     # 标记已处理
```

#### 3.3.4 技术栈

```
aiohttp>=3.9.0
fastapi>=0.110.0
uvicorn[standard]>=0.27.0
sqlalchemy>=2.0.0
pydantic>=2.0.0
pydantic-settings>=2.0.0
loguru>=0.7.0
```

**不使用**：Redis、ChromaDB、LangChain、CrewAI、openai（LLM 由 OpenClaw 处理）

---

### 3.4 App 与 OpenClaw 通信协议

App 通过 WebSocket 连接 OpenClaw，消息格式：

```jsonc
// App → OpenClaw：请求生成回复
{
  "type": "ask_reply",
  "data": {
    "account_id": "acc_001",
    "conversation_id": "conv_123",
    "peer_user_id": "user_456",
    "peer_name": "张三",
    "message": "这个还能便宜吗",
    "product_title": "iPhone 13 128G",
    "product_price": 3500,
    "history": ["之前的消息1", "之前的消息2"]
  }
}

// OpenClaw → App：返回回复
{
  "type": "reply_result",
  "data": {
    "request_id": "req_789",
    "reply_text": "价格已经比较实在了，诚心要的话可以小刀一点。",
    "level": "L2",
    "intent": "price",
    "track": "negotiation",
    "auto_send": true,
    "confidence": 0.85
  }
}

// App → OpenClaw：请求生成上架文案
{
  "type": "ask_listing",
  "data": {
    "account_id": "acc_001",
    "product_name": "戴森吹风机 HD08",
    "condition": "9成新",
    "accessories": "原装配件齐全",
    " flaws": "无",
    "expected_price": 1800
  }
}

// OpenClaw → App：返回文案
{
  "type": "listing_result",
  "data": {
    "request_id": "req_101",
    "titles": ["戴森吹风机 HD08 原装配件齐全...", ...],
    "description": "这个是戴森吹风机 HD08...",
    "tags": ["戴森", "吹风机", "HD08"],
    "suggested_price": { "listing": 1999, "target": 1800, "floor": 1600 },
    "faq": [{"q": "还在吗？", "a": "..."}]
  }
}

// OpenClaw → App：推送通知
{
  "type": "notification",
  "data": {
    "level": "L3",
    "title": "需确认回复",
    "body": "客户张三正在议价第3轮",
    "conversation_id": "conv_123",
    "suggested_reply": "..."
  }
}
```

---

## 四、数据流总览

### 4.1 自动回复（最常见的流程）

```
闲鱼收到消息
    ↓
Android 系统通知
    ↓
Companion App (NotificationListenerService) 捕获通知
    ↓
AccessibilityService 读取闲鱼聊天页消息内容
    ↓
App 通过 WebSocket 发送给 OpenClaw
    ↓
OpenClaw 调用 zeelin-xianyu-auto-ops Skill
    ├── classify_message.py 意图分类
    └── reply-playbook.md 话术生成
    ↓
OpenClaw 返回回复文本 + 级别(L1/L2/L3/L4)
    ↓
App 判断级别：
    ├── L1/L2：AccessibilityService 自动填写+发送
    ├── L3：推送确认 → 用户在 App 确认 → 发送
    └── L4：推送通知 → 建议人工处理
    ↓
App 同时记录到 Bridge DB（消息、客户画像、统计）
```

### 4.2 商品上架

```
用户在 App 填写商品信息（或语音描述）
    ↓
App 通过 WebSocket 发送给 OpenClaw
    ↓
OpenClaw 调用 zeelin-xianyu-auto-ops Skill
    └── listing-playbook.md 生成文案
    ↓
返回标题选项 + 描述 + 标签 + 定价建议
    ↓
用户在 App 确认/编辑
    ↓
AccessibilityService 操作闲鱼 App：
    打开发布页 → 填写标题/描述/价格 → 用户选图 → 点击发布
    ↓
记录到 Bridge DB
```

### 4.3 每日运营报告

```
Cron 每天 22:00 触发
    ↓
OpenClaw Agent 调用 Bridge API 获取今日统计
    ↓
Agent 生成日报文本（AI 总结分析）
    ↓
通过 message 推送到 webchat/TG/微信
    ↓
同时通过 WebSocket 推送到 App
```

---

## 五、风险与对策

| 风险 | 严重性 | 对策 |
|------|--------|------|
| 闲鱼 App 更新改变了界面控件 ID | 高 | 多级节点定位 fallback；定期用 uiautomator 抓取更新映射表 |
| 闲鱼检测到自动化操作 | 高 | 模拟人类延迟（1-3s）；随机化操作顺序；限制每分钟操作次数 |
| AccessibilityService 被系统杀 | 中 | 前台 Service + 电池优化白名单引导 + 崩溃自动重启 |
| App 无法读取闲鱼通知内容（Android 限制） | 中 | NotificationListenerService 作为备用；必要时切换到界面轮询模式 |
| 多账号管理 | 低 | 每个 Android 用户Profile 独立运行；或分时切换 |
| 离线挂机（手机关机/没电） | 低 | Cron 健康检查检测到离线 → 推送通知提醒 |
| 闲鱼 App 不在 Android 上 | - | 本方案仅支持 Android |

---

## 六、项目结构总览

```
xianyu-companion/              # Android App（Kotlin）
├── app/src/main/
│   ├── AndroidManifest.xml
│   ├── java/com/zeelin/xianyu/
│   │   ├── service/
│   │   │   ├── XianyuAccessibilityService.kt    # 核心自动化
│   │   │   ├── NotificationMonitor.kt            # 通知监听
│   │   │   └── AutoReplyEngine.kt                # 回复编排
│   │   ├── client/
│   │   │   ├── OpenClawClient.kt                 # WebSocket
│   │   │   └── BridgeClient.kt                   # HTTP API
│   │   ├── ui/screens/                           # 7 个页面
│   │   └── data/                                 # Model + Room + Repository
│   └── res/
└── build.gradle.kts

xianyu-bridge/                  # Python 数据引擎
├── xianyu_bridge/
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── http_api.py
│   └── stats.py
├── data/
└── ecosystem.config.js

# OpenClaw 已有（不需要改动）
~/ZeeLinClaw/SKILLs/zeelin-xianyu-auto-ops/     # ClawHub Skill（已安装）
  ├── SKILL.md
  ├── scripts/classify_message.py
  └── references/（reply-playbook.md 等）
```

---

## 七、实施阶段

### Phase 1: 最小可用（2 周）

目标：能自动回复闲鱼消息

1. Android App 骨架 + AccessibilityService 基础
2. OpenClaw WebSocket 通信
3. zeelin-xianyu-auto-ops Skill 集成
4. xianyu-bridge SQLite + 基本 API
5. 端到端测试：收到闲鱼消息 → AI 回复 → 自动发送

### Phase 2: 完整功能（2-3 周）

6. 消息分级（L1-L4 自动/确认/人工）
7. 商品上架自动化
8. App UI 全部页面
9. 客户画像
10. 运营统计面板

### Phase 3: 高级功能（按需）

11. Cron 定时任务配置
12. 市场竞品分析与定价建议
13. 议价策略引擎（阶梯降价）
14. 多账号支持
15. 闲鱼界面控件 ID 自动更新

---

## 八、待确认问题

1. **Android 开发环境**：你的开发机目前没有 JDK 和 Android SDK。需要先安装 Android Studio。是否可以？

2. **测试设备**：开发 AccessibilityService 需要真机测试（模拟器上闲鱼可能行为不同）。你有 Android 测试机吗？

3. **OpenClaw WebSocket 接口**：App 连接 OpenClaw 的 WebSocket 协议需要确认。当前 OpenClaw 是否支持外部 WebSocket 客户端连接？如果不支持，需要用 HTTP 轮询替代。

4. **已建的 xianyu-bridge（旧版，含 ws/mtop/pipeline）**：`D:\gitwork\xianyu-bridge` 下的旧代码是否保留？建议按精简版重写。

5. **闲鱼包名和界面控件**：当前使用的 `com.taobao.idlefish` 是否正确？闲鱼 App 是否有单独的 Android 版本（包名不同）？需要在真机上用 `uiautomator` 抓取实际控件 ID。

6. **已安装的 zeelin-xianyu-auto-ops Skill**：这个 Skill 基于浏览器自动化设计，我们需要确认它能否直接用于 App 场景，还是需要适配。

---

**请审阅以上设计，确认或提出修改意见后，我再开始开发。**
