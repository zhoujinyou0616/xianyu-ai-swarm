# 闲鱼AI智能客服系统 - 架构文档

> 系统架构和关键设计决策
> 维护者：team-lead, devs（架构变更后更新）

## 系统概览

闲鱼AI智能客服系统采用分层架构，包含以下核心组件：

1. **后端API层** (FastAPI)
   - RESTful API 接口
   - WebSocket 实时通信
   - 业务逻辑处理

2. **数据层**
   - SQLite/PostgreSQL 数据库
   - Redis 缓存和消息队列
   - 向量数据库 (Chroma)

3. **AI决策层**
   - 多Agent协作系统
   - 消息监控与决策
   - 自动回复生成

4. **前端层**
   - 商家端App (React Native)
   - Web管理端 (React)
   - 移动端优先设计

5. **网关层**
   - xianyu-gateway 浏览器执行器
   - 真实协议侧车
   - 设备管理与任务调度

## 组件图

```
┌─────────────────────────────────────────────────────────┐
│                      用户层                              │
│  ┌──────────────┐           ┌──────────────┐            │
│  │  商家端App   │           │  Web管理端   │            │
│  │ (React Native│           │    (React)   │            │
│  │   Expo)      │           │   (Vite)     │            │
│  └──────────────┘           └──────────────┘            │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      API网关层                           │
│  ┌──────────────┐           ┌──────────────┐            │
│  │   FastAPI    │           │   WebSocket  │            │
│  │    REST      │           │   实时通信    │            │
│  └──────────────┘           └──────────────┘            │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      业务逻辑层                          │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ 消息处理     │  │ 客户管理     │  │ 商品管理     │  │
│  │ Agent        │  │ Agent        │  │ Agent        │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ 议价决策     │  │ 营销自动化   │  │ 采购建议     │  │
│  │ Agent        │  │ Agent        │  │ Agent        │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                      数据层                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  │
│  │ PostgreSQL/  │  │    Redis     │  │  ChromaDB    │  │
│  │   SQLite     │  │   缓存/队列   │  │  向量数据库   │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  │
└─────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────┐
│                  外部集成层                              │
│  ┌──────────────┐           ┌──────────────┐            │
│  │ xianyu-      │           │  Claude API  │            │
│  │  gateway     │           │  国内模型     │            │
│  │ 浏览器执行器  │           │  (qwen/豆包) │            │
│  └──────────────┘           └──────────────┘            │
└─────────────────────────────────────────────────────────┘
```

## 数据流

### 消息处理流程

```
闲鱼平台 → xianyu-gateway → Redis队列 → 消息监控Agent
                                    ↓
                             决策引擎Agent
                                    ↓
                    ┌───────────────┴───────────────┐
                    ↓                               ↓
              自动回复Agent                    人工干预
                    ↓                               ↓
            xianyu-gateway                     商家端App
                    ↓
              闲鱼平台
```

### 客户数据流

```
客户行为 → 数据采集 → 行为分析Agent → 客户画像Agent
                                           ↓
                                    向量数据库存储
                                           ↓
                                    个性化决策
```

## 技术栈

### 后端
- **框架**: FastAPI 0.104+
- **ORM**: SQLAlchemy 2.0+
- **数据库**: SQLite 3 (开发) / PostgreSQL 14+ (生产)
- **缓存**: Redis 7+
- **AI模型**: Claude 3 Opus/Sonnet, qwen-flash, Doubao-1.5-lite-32k

### 前端
- **商家端**: Expo 50+, React Native, TypeScript
- **Web管理端**: Vite 5+, React 18+, TypeScript
- **状态管理**: React Context / Zustand
- **UI组件**: React Native Elements / shadcn/ui

### 网关
- **浏览器自动化**: Playwright / Selenium
- **设备管理**: 配对码机制
- **任务队列**: Redis List

### 向量数据库
- **ChromaDB**: 向量存储与相似度搜索
- **用途**: 产品知识库、客户画像、语义搜索

## 目录结构

```
xianyu-ai-swarm/
├── agents/                      # AI决策和动作层
│   ├── perception/              # 感知Agent
│   │   ├── message_monitor_agent.py
│   │   ├── user_behavior_agent.py
│   │   └── platform_rule_agent.py
│   ├── memory/                  # 记忆Agent
│   │   ├── customer_profile_agent.py
│   │   └── product_knowledge_agent.py
│   ├── brain/                   # 决策Agent
│   │   ├── decision_engine_agent.py
│   │   └── negotiation_agent.py
│   └── action/                  # 动作Agent
│       ├── auto_reply_agent.py
│       ├── procurement_agent.py
│       ├── marketing_agent.py
│       └── shipping_agent.py
├── backend/                     # FastAPI后端
│   ├── api/                     # API路由
│   │   ├── routes/              # 路由模块
│   │   │   ├── auth.py          # 认证
│   │   │   ├── message.py       # 消息
│   │   │   ├── account.py       # 账号
│   │   │   ├── browser_agent.py # 浏览器执行器
│   │   │   ├── marketing.py     # 营销
│   │   │   ├── procurement.py   # 采购
│   │   │   └── shipping.py      # 发货
│   │   └── main.py              # FastAPI应用
│   ├── gateway/                 # xianyu-gateway客户端
│   ├── orchestrator/            # 任务编排
│   └── websocket/               # WebSocket处理
├── xianyu-ai-app/               # 商家端App
│   └── src/
│       ├── screens/             # 页面
│       ├── components/          # 组件
│       ├── navigation/          # 导航
│       └── theme/               # 主题
├── xianyu-web/                  # Web管理端
│   └── src/
│       ├── pages/               # 页面
│       ├── components/          # 组件
│       └── lib/                 # 工具库
├── services/                    # 微服务
│   └── xianyu_gateway/          # 网关服务
├── database.py                  # 数据库模型
├── message_bus.py               # 消息总线
├── redis_config.py              # Redis配置
├── vector_db.py                 # 向量数据库
└── requirements.txt             # Python依赖
```

## 关键设计决策

### D1: 采用多Agent架构

- **理由**: 闲鱼客服场景复杂，单一Agent难以处理所有任务
- **优势**: 职责分离、易于扩展、容错性强
- **权衡**: 系统复杂度增加，需要良好的协调机制

### D2: 使用真实协议侧车

- **理由**: 闲鱼没有官方API，需要通过浏览器模拟
- **方案**: xianyu-gateway 浏览器执行器
- **风险**: 平台风控、Cookie失效、页面变动

### D3: 向量数据库存储知识

- **理由**: 需要语义搜索和相似度匹配
- **方案**: ChromaDB 向量数据库
- **用途**: 产品知识、客户画像、消息模板

### D4: 移动端优先

- **理由**: 商家主要使用手机
- **方案**: React Native + Expo
- **优势**: 跨平台、快速迭代
- **Web端**: 作为辅助管理界面

### D5: 国内模型支持

- **理由**: 降低成本、提高响应速度
- **方案**: 支持 qwen-flash、Doubao-1.5-lite-32k
- **权衡**: 模型能力略弱于 Claude

## 扩展性考虑

### 水平扩展
- API服务可多实例部署
- Redis集群支持
- 浏览器执行器可多设备运行

### 垂直扩展
- 数据库读写分离
- 缓存层优化
- 向量数据库分片

### 功能扩展
- Agent插件化设计
- 路由模块化
- 消息模板可配置
