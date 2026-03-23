# 闲鱼 AI 商业系统开发文档
## 基于 OpenClaw 的 Multi-Agent Swarm 架构

**文档版本**: v1.0  
**创建日期**: 2026-03-23 03:03  
**最后更新**: 2026-03-23 03:03  
**项目状态**: 规划阶段  
**合作方**: 沈阳教授

---

## 📋 文档目录

1. [项目概述](#1-项目概述)
2. [技术架构](#2-技术架构)
3. [功能模块设计](#3-功能模块设计)
4. [数据库设计](#4-数据库设计)
5. [API 设计](#5-api-设计)
6. [开发计划](#6-开发计划)
7. [测试计划](#7-测试计划)
8. [部署方案](#8-部署方案)
9. [监控方案](#9-监控方案)
10. [风险评估](#10-风险评估)

---

## 1. 项目概述

### 1.1 项目背景

**目标**: 从"客服工具"进化到"AI 生意合伙人"

**愿景**: 构建 Multi-Agent Swarm 系统，实现闲鱼平台智能化运营

**合作方**: 沈阳教授 (Multi-Agent Swarm 理论指导)

### 1.2 核心价值

```
✅ 自动化运营: AI 自动回复、智能议价、自动发货
✅ 智能决策: 基于客户画像的个性化服务
✅ 规模化运营: 多账号管理、批量操作
✅ 自我进化: 持续学习、自动优化
```

### 1.3 目标用户

```
主要用户: 闲鱼个人卖家
次要用户: 小型电商团队、自有品牌商家

用户画像:
- 年龄: 25-40岁
- 技能: 基础电脑操作，熟悉移动端
- 需求: 降低运营成本、提高转化率、节省时间
- 痛点: 人工回复慢、议价技巧差、管理效率低
```

### 1.4 成功指标

#### 技术指标
```
- 框架稳定运行 > 7天
- WebSocket 连接稳定率 > 99%
- 数据库并发性能 > 100 TPS
- Agent 通信延迟 < 100ms
- PWA 推送到达率 > 95%
```

#### 业务指标
```
- 单账号月收入 > ¥5k
- 客户转化率 > 40%
- 自动化率 > 90%
- 账号安全率 > 95%
```

#### 用户体验
```
- Web UI 流畅度评分 > 4.5/5
- 移动端易用性评分 > 4.0/5
- 新手上手时间 < 30分钟
```

---

## 2. 技术架构

### 2.1 整体架构

```
┌─────────────────────────────────────────────────────┐
│          用户界面安全层 (UI Security Layer)           │
│                                                      │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────┐ │
│  │ Web Dashboard │  │ Android App  │  │ API 网关  │ │
│  │  (管理后台)    │  │  (移动端P0)  │  │ (安全层)  │ │
│  └──────────────┘  └──────────────┘  └──────────┘ │
└─────────────────────────────────────────────────────┘
                        ↓ HTTP/WebSocket
┌─────────────────────────────────────────────────────┐
│            行动层 (Action Layer)                     │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────┐│
│  │回复 Agent│  │发货 Agent│  │客服 Agent│  │营销 ││
│  └──────────┘  └──────────┘  └──────────┘  │Agent ││
│                                              └─────┘│
└─────────────────────────────────────────────────────┘
                        ↓ OpenClaw Tasks
┌─────────────────────────────────────────────────────┐
│            大脑层 (Brain Layer)                      │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────┐│
│  │决策引擎  │  │议价策略  │  │风险控制  │  │营销 ││
│  └──────────┘  └──────────┘  └──────────┘  │决策 ││
│                                              └─────┘│
└─────────────────────────────────────────────────────┘
                        ↓ OpenClaw Skills
┌─────────────────────────────────────────────────────┐
│            记忆层 (Memory Layer)                     │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────┐│
│  │客户画像  │  │商品知识  │  │交易历史  │  │营销 ││
│  └──────────┘  └──────────┘  └──────────┘  │知识 ││
│                                              └─────┘│
└─────────────────────────────────────────────────────┘
                        ↓ Vector Database
┌─────────────────────────────────────────────────────┐
│            感知层 (Perception Layer)                 │
│                                                      │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────┐│
│  │市场监控  │  │消息监控  │  │竞品分析  │  │营销 ││
│  └──────────┘  └──────────┘  └──────────┘  │感知 ││
│                                              └─────┘│
└─────────────────────────────────────────────────────┘
```

### 2.2 技术栈选型

#### 核心框架
```yaml
Agent 框架:
  首选: OpenClaw
  备选: LangGraph (如OpenClaw不稳定)
  
AI 模型:
  主力: 火山引擎方舟 (doubao-pro-32k)
  辅助: 阿里云通义千问 (Qwen3)
  创意: 马斯克 Grok-4 (可选)
```

#### 后端技术
```yaml
语言: Python 3.11+
Web框架: FastAPI
数据库:
  结构化: SQLite (Phase 1)
  向量: Chroma (Phase 1)
  缓存: Redis
消息队列: Redis Stream
异步任务: asyncio
```

#### 前端技术
```yaml
Web UI:
  框架: React 18 + TypeScript
  样式: Tailwind CSS
  图表: ECharts
  实时: Socket.io
  PWA: 支持

移动端:
  Phase 1: PWA (快速验证)
  Phase 2: Flutter (原生体验)
```

#### 部署技术
```yaml
容器化: Docker + Docker Compose
反向代理: Nginx
监控:
  日志: ELK (可选)
  性能: Prometheus + Grafana (可选)
  错误: Sentry (可选)
```

### 2.3 核心技术决策

#### 决策1: OpenClaw vs LangGraph
```yaml
决策: 混合方案

Phase 1: 先用 OpenClaw 快速验证 (本周)
  ✅ 安装测试
  ✅ 核心功能验证
  ✅ 如果稳定 → 继续

Phase 2: 如果不稳定，立即切换 LangGraph
  ✅ 保持代码模块化
  ✅ Agent接口标准化
  ✅ 一键切换框架

验证标准:
- 稳定运行 > 24小时
- WebSocket 无断连
- 性能满足要求
```

#### 决策2: 数据库方案
```yaml
决策: SQLite + Chroma (轻量级)

理由:
✅ 适合中小规模 (单账号 < 10万条数据)
✅ 运维成本低
✅ 部署简单
✅ 性能够用

何时升级:
- 多账号 > 10个 → PostgreSQL + pgvector
- 数据量 > 100万条 → 分布式方案
```

#### 决策3: 移动端方案
```yaml
决策: 混合方案 (根据智囊团建议)

Phase 1: PWA 快速验证 (1周)
  目的: 验证需求，快速上线
  功能: 基础监控、简单操作
  技术: React + TypeScript + PWA

Phase 2: 原生App完整功能 (3周)
  目的: 完整体验，移动专属功能
  功能: 完整管理、相机、语音、离线
  技术: Flutter (跨平台)

关键改变:
移动端优先级从P1提升至P0！
原因: 闲鱼商家80%使用移动端
```

---

## 3. 功能模块设计

### 3.1 感知层 (Perception Layer)

#### 3.1.1 消息监控 Agent
```python
class MessageMonitorAgent:
    """消息监控 Agent - 感知层核心"""
    
    name = "message_monitor"
    
    功能:
    - 实时监控闲鱼消息
    - 解析消息类型 (咨询/议价/投诉)
    - 识别紧急程度
    - 提取关键信息
    
    输入:
    - WebSocket 连接
    - Cookie 认证
    
    输出:
    - 消息事件 (发布到消息队列)
    
    技术实现:
    - Playwright 浏览器自动化
    - WebSocket 长连接
    - Redis Stream 消息发布
```

#### 3.1.2 市场监控 Agent
```python
class MarketMonitorAgent:
    """市场监控 Agent - 感知层"""
    
    name = "market_monitor"
    
    功能:
    - 监控热门商品
    - 分析价格趋势
    - 追踪流量变化
    - 预测市场机会
    
    执行频率: 每小时
    
    输出:
    - 市场日报
    - 价格趋势图
    - 热门商品列表
```

#### 3.1.3 营销感知 Agent (新增)
```python
class MarketingPerceptionAgent:
    """营销感知 Agent - 感知层 (新增)"""
    
    name = "marketing_perception"
    
    功能:
    - 监控朋友圈动态
    - 分析竞品营销策略
    - 识别营销机会
    - 追踪活动效果
    
    执行频率: 实时 + 定时
    
    输出:
    - 营销机会提醒
    - 竞品分析报告
    - 活动效果数据
```

---

### 3.2 记忆层 (Memory Layer)

#### 3.2.1 客户画像 Agent
```python
class CustomerProfileAgent:
    """客户画像 Agent - 记忆层核心"""
    
    name = "customer_profile"
    
    功能:
    - 构建客户基本信息
    - 分析购买历史
    - 评估行为特征
    - 计算客户终身价值 (CLV)
    - 风险评级
    
    数据结构:
    {
        "id": "customer_123",
        "basic_info": {
            "name": "张三",
            "region": "上海",
            "age_range": "25-35",
            "spending_power": "中高"
        },
        "purchase_history": [...],
        "behavior": {
            "response_time": "2.5分钟",
            "bargain_tendency": "喜欢议价",
            "decision_speed": "快速型"
        },
        "preferences": {
            "categories": ["电子产品", "家居用品"],
            "price_sensitivity": "中等"
        },
        "clv_score": 850,
        "risk_level": "LOW"
    }
    
    存储: SQLite (结构化) + Chroma (向量)
```

#### 3.2.2 商品知识 Agent
```python
class ProductKnowledgeAgent:
    """商品知识 Agent - 记忆层"""
    
    name = "product_knowledge"
    
    功能:
    - 管理商品信息库
    - 智能问答系统 (RAG)
    - 自动更新知识
    - 竞品对比库
    
    数据结构:
    {
        "product_id": "iPhone_13_Pro",
        "basic_info": {...},
        "selling_points": [...],
        "faq": {...},
        "competitor_comparison": {...},
        "talking_points": {...}
    }
    
    技术:
    - Chroma 向量数据库
    - RAG 检索增强生成
    - 自动更新机制
```

#### 3.2.3 营销知识 Agent (新增)
```python
class MarketingKnowledgeAgent:
    """营销知识 Agent - 记忆层 (新增)"""
    
    name = "marketing_knowledge"
    
    功能:
    - 营销文案库
    - 促销策略库
    - 朋友圈模板库
    - 效果数据记录
    
    数据结构:
    {
        "template_id": "promo_001",
        "type": "限时折扣",
        "content": "...",
        "effectiveness": 0.85,
        "usage_count": 127
    }
```

---

### 3.3 大脑层 (Brain Layer)

#### 3.3.1 决策引擎 Agent
```python
class DecisionEngineAgent:
    """决策引擎 Agent - 大脑层核心"""
    
    name = "decision_engine"
    
    功能:
    - 综合信息分析
    - 智能决策生成
    - 策略优化
    - 结果预测
    
    决策流程:
    1. 收集信息 (市场/客户/商品/历史)
    2. AI 分析决策
    3. 生成行动方案
    4. 预测结果
    5. 记录决策日志
    
    输出示例:
    {
        "action": "reply_message",
        "strategy": "negotiation",
        "pricing_suggestion": {
            "initial_offer": 4800,
            "min_price": 4500,
            "target_price": 4600
        },
        "message": "老板好！这个价格...",
        "expected_outcome": "60% 成交概率"
    }
```

#### 3.3.2 议价策略 Agent
```python
class NegotiationAgent:
    """议价策略 Agent - 大脑层"""
    
    name = "negotiation"
    
    策略类型:
    - 温和型: 逐步退让，最大15%折扣
    - 激进型: 快速成交，最大25%折扣
    - 专家型: 坚持价值，最大10%折扣
    
    功能:
    - 客户分类识别
    - 动态定价计算
    - 话术生成
    - 议价轮次管理
```

#### 3.3.3 营销决策 Agent (新增)
```python
class MarketingDecisionAgent:
    """营销决策 Agent - 大脑层 (新增)"""
    
    name = "marketing_decision"
    
    功能:
    - 营销策略制定
    - 朋友圈发布计划
    - 促销活动设计
    - 效果优化建议
    
    决策示例:
    {
        "action": "post_moments",
        "content": {
            "text": "新品上市，限时优惠...",
            "images": ["product_001.jpg"],
            "post_time": "20:00"
        },
        "target_audience": ["高价值客户"],
        "expected_reach": 500
    }
```

#### 3.3.4 风险控制 Agent
```python
class RiskControlAgent:
    """风险控制 Agent - 大脑层"""
    
    name = "risk_control"
    
    功能:
    - 频率限制 (自适应)
    - 异常检测 (机器学习)
    - 账号健康监控
    - 降级策略
    
    风控规则:
    - 消息频率: 3/分钟, 100/小时, 500/天
    - 动态调整: 根据账号健康度
    - 异常检测: Isolation Forest / LSTM
    - 降级策略: NORMAL → DEGRADED → EMERGENCY
```

---

### 3.4 行动层 (Action Layer)

#### 3.4.1 自动回复 Agent
```python
class ReplyAgent:
    """自动回复 Agent - 行动层核心"""
    
    name = "auto_reply"
    
    功能:
    - 理解客户意图
    - 生成个性化回复
    - 质量检查
    - 发送消息
    
    回复流程:
    1. 接收消息事件
    2. 意图识别
    3. 获取客户画像
    4. 获取商品知识
    5. AI 生成回复
    6. 质量检查
    7. 风控检查
    8. 发送回复
```

#### 3.4.2 自动发货 Agent
```python
class ShippingAgent:
    """自动发货 Agent - 行动层"""
    
    name = "auto_shipping"
    
    功能:
    - 订单确认
    - 快递选择
    - 快递单生成
    - 发货通知
    
    快递选择策略:
    - 根据地址选择
    - 根据商品类型选择
    - 根据客户偏好选择
```

#### 3.4.3 智能客服 Agent
```python
class CustomerServiceAgent:
    """智能客服 Agent - 行动层"""
    
    name = "customer_service"
    
    功能:
    - 投诉处理
    - 自动退款
    - 售后跟踪
    - 满意度调查
```

#### 3.4.4 营销执行 Agent (新增)
```python
class MarketingActionAgent:
    """营销执行 Agent - 行动层 (新增)"""
    
    name = "marketing_action"
    
    功能:
    - 发布朋友圈
    - 执行促销活动
    - 发送营销消息
    - 效果追踪
    
    执行流程:
    1. 接收营销决策
    2. 准备营销内容
    3. 执行营销动作
    4. 记录执行结果
    5. 收集效果数据
```

---

### 3.5 UI 层 (User Interface Layer)

#### 3.5.1 Web Dashboard
```yaml
核心功能:
  
  1. 实时监控
    - 消息流监控
    - 转化漏斗
    - 收益统计
    - Agent 状态监控
  
  2. 账号管理
    - 添加账号
    - Cookie 管理
    - 账号状态
    - 多账号切换
  
  3. AI 配置
    - 模型配置
    - 提示词模板
    - 策略配置
    - A/B 测试
  
  4. 数据分析
    - 日报/周报
    - 客户洞察
    - 商品分析
    - 营销效果 (新增)
  
  5. 系统设置
    - 风控配置
    - 通知设置
    - 日志管理
    - 权限管理 (新增)
  
  6. 批量操作 (新增)
    - 批量改价
    - 批量上架
    - 批量回复
    - 批量发货
```

#### 3.5.2 Android App (P0 优先级)
```yaml
Phase 1: PWA (1周)
  
  功能:
    - 实时消息推送
    - 快速回复
    - 简易监控面板
    - 账号状态查看
  
  技术:
    - React + TypeScript
    - Service Worker
    - Web Push API
  
Phase 2: 原生App (3周)
  
  核心功能:
    1. 完整管理
      - 改价、退款、发货
      - 策略配置
      - Cookie 管理
      - 多账号管理
    
    2. 移动专属功能
      - 相机拍照上传商品
      - 语音回复 (语音转文字)
      - 离线模式 (本地缓存)
      - 实时推送 (FCM/厂商推送)
    
    3. 快捷操作
      - 快速回复消息
      - 快速审批订单
      - 快速调整价格
      - 语音命令
    
    4. 监控中心
      - 账号状态
      - 今日收益
      - 待处理任务
      - 风险告警
  
  技术:
    - Flutter (跨平台)
    - SQLite (本地数据库)
    - FCM + 厂商推送
```

---

### 3.6 商业化功能 (新增)

#### 3.6.1 多账号管理
```python
class AccountPoolManager:
    """多账号管理器"""
    
    功能:
    - 账号池管理
    - 负载均衡
    - 风险隔离
    - 统一监控
    
    实现:
    - 账号轮询策略
    - 健康度检查
    - 自动切换
    - 数据隔离
```

#### 3.6.2 权限管理系统
```python
class PermissionManager:
    """权限管理器"""
    
    角色定义:
    - 超级管理员: 所有权限
    - 管理员: 账号管理 + 数据查看
    - 运营: 日常操作
    - 客服: 仅回复
    
    权限控制:
    - 功能权限
    - 数据权限
    - 操作审计
    - 日志记录
```

#### 3.6.3 财务模块
```python
class FinanceManager:
    """财务管理器"""
    
    功能:
    - 成本核算
    - 利润分析
    - 收支报表
    - 税务计算
    
    报表:
    - 日报表
    - 周报表
    - 月报表
    - 年度报表
```

---

## 4. 数据库设计

### 4.1 数据库架构

```yaml
方案: SQLite + Chroma (轻量级)

SQLite:
  - 结构化数据
  - 事务支持
  - ACID 保证
  - 便于备份迁移

Chroma:
  - 向量存储
  - 语义搜索
  - RAG 支持
  - 嵌入式部署

Redis:
  - 缓存层
  - 消息队列
  - Session 管理
```

### 4.2 表结构设计

#### 4.2.1 客户表 (customers)
```sql
CREATE TABLE customers (
    id TEXT PRIMARY KEY,
    xianyu_id TEXT UNIQUE NOT NULL,
    name TEXT,
    region TEXT,
    age_range TEXT,
    spending_power TEXT,
    purchase_history JSON,
    behavior JSON,
    preferences JSON,
    clv_score REAL,
    risk_level TEXT DEFAULT 'LOW',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_customer_xianyu ON customers(xianyu_id);
CREATE INDEX idx_customer_clv ON customers(clv_score);
CREATE INDEX idx_customer_risk ON customers(risk_level);
```

#### 4.2.2 商品表 (products)
```sql
CREATE TABLE products (
    id TEXT PRIMARY KEY,
    xianyu_id TEXT UNIQUE NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    category TEXT,
    price REAL,
    cost REAL,
    stock INTEGER DEFAULT 1,
    status TEXT DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_product_xianyu ON products(xianyu_id);
CREATE INDEX idx_product_status ON products(status);
```

#### 4.2.3 商品知识表 (product_knowledge)
```sql
CREATE TABLE product_knowledge (
    id TEXT PRIMARY KEY,
    product_id TEXT NOT NULL,
    knowledge_type TEXT NOT NULL,  -- spec/guide/faq/selling_point
    content TEXT NOT NULL,
    embedding_id TEXT,  -- Chroma 向量ID
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE INDEX idx_knowledge_product ON product_knowledge(product_id);
CREATE INDEX idx_knowledge_type ON product_knowledge(knowledge_type);
```

#### 4.2.4 交易表 (transactions)
```sql
CREATE TABLE transactions (
    id TEXT PRIMARY KEY,
    customer_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    transaction_type TEXT NOT NULL,  -- inquiry/negotiate/purchase/refund
    amount REAL,
    status TEXT DEFAULT 'pending',
    ai_decision JSON,
    outcome JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id),
    FOREIGN KEY (product_id) REFERENCES products(id)
);

CREATE INDEX idx_transaction_customer ON transactions(customer_id);
CREATE INDEX idx_transaction_product ON transactions(product_id);
CREATE INDEX idx_transaction_time ON transactions(created_at);
```

#### 4.2.5 消息表 (messages)
```sql
CREATE TABLE messages (
    id TEXT PRIMARY KEY,
    chat_id TEXT NOT NULL,
    customer_id TEXT,
    direction TEXT NOT NULL,  -- inbound/outbound
    content TEXT NOT NULL,
    intent TEXT,
    sentiment TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (customer_id) REFERENCES customers(id)
);

CREATE INDEX idx_message_chat ON messages(chat_id);
CREATE INDEX idx_message_customer ON messages(customer_id);
CREATE INDEX idx_message_time ON messages(created_at);
```

#### 4.2.6 决策日志表 (decision_logs)
```sql
CREATE TABLE decision_logs (
    id TEXT PRIMARY KEY,
    agent_name TEXT NOT NULL,
    context JSON,
    decision JSON,
    reasoning TEXT,
    outcome TEXT,
    confidence REAL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_decision_agent ON decision_logs(agent_name);
CREATE INDEX idx_decision_time ON decision_logs(created_at);
```

#### 4.2.7 账号表 (accounts) - 新增
```sql
CREATE TABLE accounts (
    id TEXT PRIMARY KEY,
    xianyu_id TEXT UNIQUE NOT NULL,
    nickname TEXT,
    cookie TEXT NOT NULL,
    health_score REAL DEFAULT 1.0,
    status TEXT DEFAULT 'active',  -- active/degraded/banned
    last_active TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_account_xianyu ON accounts(xianyu_id);
CREATE INDEX idx_account_status ON accounts(status);
```

#### 4.2.8 用户表 (users) - 新增
```sql
CREATE TABLE users (
    id TEXT PRIMARY KEY,
    username TEXT UNIQUE NOT NULL,
    password_hash TEXT NOT NULL,
    role TEXT DEFAULT 'operator',  -- super_admin/admin/operator/service
    permissions JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    last_login TIMESTAMP
);

CREATE INDEX idx_user_username ON users(username);
```

#### 4.2.9 营销活动表 (marketing_campaigns) - 新增
```sql
CREATE TABLE marketing_campaigns (
    id TEXT PRIMARY KEY,
    type TEXT NOT NULL,  -- moments/promotion/discount
    title TEXT NOT NULL,
    content TEXT,
    target_audience JSON,
    schedule_time TIMESTAMP,
    status TEXT DEFAULT 'draft',  -- draft/scheduled/running/completed
    effectiveness REAL,
    reach_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_campaign_status ON marketing_campaigns(status);
CREATE INDEX idx_campaign_time ON marketing_campaigns(schedule_time);
```

### 4.3 向量数据库设计 (Chroma)

```python
# 初始化 Chroma
import chromadb
from chromadb.config import Settings

client = chromadb.Client(Settings(
    chroma_db_impl="duckdb+parquet",
    persist_directory="./data/chroma"
))

# 商品知识集合
product_knowledge_collection = client.create_collection(
    name="product_knowledge",
    metadata={"hnsw:space": "cosine"}
)

# 客户画像集合
customer_profile_collection = client.create_collection(
    name="customer_profiles",
    metadata={"hnsw:space": "cosine"}
)

# 营销模板集合 (新增)
marketing_template_collection = client.create_collection(
    name="marketing_templates",
    metadata={"hnsw:space": "cosine"}
)
```

---

## 5. API 设计

### 5.1 RESTful API

#### 5.1.1 账号管理 API
```yaml
POST /api/v1/accounts
  描述: 添加账号
  请求:
    {
      "xianyu_id": "string",
      "cookie": "string",
      "nickname": "string"
    }
  响应:
    {
      "id": "string",
      "status": "active"
    }

GET /api/v1/accounts
  描述: 获取账号列表
  响应:
    {
      "accounts": [...],
      "total": 10
    }

PUT /api/v1/accounts/{id}/cookie
  描述: 更新Cookie
  请求:
    {
      "cookie": "string"
    }

DELETE /api/v1/accounts/{id}
  描述: 删除账号
```

#### 5.1.2 AI 配置 API
```yaml
PUT /api/v1/ai-settings/{account_id}
  描述: 更新AI配置
  请求:
    {
      "model": "doubao-pro-32k",
      "api_key": "string",
      "api_url": "string",
      "max_discount": 20,
      "max_amount": 50,
      "bargain_rounds": 3
    }

GET /api/v1/ai-settings/{account_id}
  描述: 获取AI配置
```

#### 5.1.3 消息 API
```yaml
GET /api/v1/messages
  描述: 获取消息列表
  参数:
    - account_id: 账号ID
    - chat_id: 聊天ID (可选)
    - limit: 数量限制
    - offset: 偏移量
  响应:
    {
      "messages": [...],
      "total": 100
    }

POST /api/v1/messages/send
  描述: 发送消息
  请求:
    {
      "chat_id": "string",
      "content": "string"
    }
```

#### 5.1.4 数据分析 API
```yaml
GET /api/v1/analytics/daily
  描述: 获取日报数据
  参数:
    - account_id: 账号ID
    - date: 日期 (YYYY-MM-DD)
  响应:
    {
      "date": "2026-03-23",
      "messages": 150,
      "conversions": 12,
      "revenue": 5200.00,
      "top_products": [...]
    }

GET /api/v1/analytics/weekly
  描述: 获取周报数据

GET /api/v1/analytics/customer-insights
  描述: 获取客户洞察
```

#### 5.1.5 营销 API (新增)
```yaml
POST /api/v1/marketing/campaigns
  描述: 创建营销活动
  请求:
    {
      "type": "moments",
      "title": "限时折扣",
      "content": "...",
      "target_audience": {...},
      "schedule_time": "2026-03-23T20:00:00"
    }

GET /api/v1/marketing/campaigns
  描述: 获取营销活动列表

PUT /api/v1/marketing/campaigns/{id}/status
  描述: 更新活动状态
  请求:
    {
      "status": "running"
    }
```

#### 5.1.6 批量操作 API (新增)
```yaml
POST /api/v1/batch/price-update
  描述: 批量改价
  请求:
    {
      "product_ids": ["id1", "id2"],
      "price_adjustment": {
        "type": "percentage",  // percentage/fixed
        "value": -10  // -10%
      }
    }

POST /api/v1/batch/reply
  描述: 批量回复
  请求:
    {
      "chat_ids": ["id1", "id2"],
      "message": "统一回复内容"
    }
```

### 5.2 WebSocket API

```javascript
// 连接
ws://localhost:9000/ws

// 消息格式
{
  "type": "message_event",
  "data": {
    "chat_id": "string",
    "customer_id": "string",
    "content": "string",
    "timestamp": "2026-03-23T03:00:00Z"
  }
}

// 订阅类型
- message_event: 新消息事件
- agent_status: Agent状态更新
- system_alert: 系统告警
```

---

## 6. 开发计划

### 6.1 总体时间表 (4周)

```yaml
Week 1: 技术验证 + 架构搭建
  Day 1-2: OpenClaw 验证 + 框架选择
  Day 3-4: 数据库搭建 + 消息队列
  Day 5-7: Agent 通信 + 基础框架

Week 2: 核心功能开发
  Day 8-10: 感知层 + 记忆层
  Day 11-12: 大脑层
  Day 13-14: 行动层

Week 3: UI + 移动端 + 营销
  Day 15-18: Web UI 核心功能
  Day 19-22: PWA 移动端 + 营销Agent

Week 4: 商业化 + 部署
  Day 23-25: 多账号 + 权限 + 财务
  Day 26-28: Docker部署 + 监控 + 测试
```

### 6.2 详细任务分解

#### Week 1: 技术验证 + 架构搭建

##### Day 1-2: OpenClaw 验证
```yaml
任务清单:
  [ ] 安装 OpenClaw 框架
  [ ] 测试基本功能
  [ ] 验证 WebSocket 连接
  [ ] 验证数据库读写
  [ ] 准备 LangGraph 备选方案
  
决策点:
  如果 OpenClaw 不稳定 → 立即切换 LangGraph

交付物:
  - 框架选择决策文档
  - 基础框架代码
  - 性能测试报告
```

##### Day 3-4: 数据库搭建
```yaml
任务清单:
  [ ] 设计 SQLite 表结构
  [ ] 初始化 Chroma 向量库
  [ ] 配置 Redis
  [ ] 测试并发性能
  [ ] 编写数据迁移脚本
  
交付物:
  - 数据库 Schema 文件
  - 向量库初始化脚本
  - 性能测试报告
```

##### Day 5-7: Agent 通信 + 基础框架
```yaml
任务清单:
  [ ] 实现 Redis Stream 消息队列
  [ ] 定义消息格式
  [ ] 实现 Agent 基类
  [ ] 测试 Agent 通信
  [ ] 编写基础工具类
  
交付物:
  - Agent 通信框架
  - 消息总线实现
  - 基础工具库
```

---

#### Week 2: 核心功能开发

##### Day 8-10: 感知层 + 记忆层
```yaml
感知层任务:
  [ ] 消息监控 Agent
  [ ] 市场监控 Agent
  [ ] 营销感知 Agent (新增)
  
记忆层任务:
  [ ] 客户画像 Agent
  [ ] 商品知识 Agent
  [ ] 营销知识 Agent (新增)
  [ ] 向量化存储
  
交付物:
  - 感知层完整实现
  - 记忆层完整实现
  - 单元测试
```

##### Day 11-12: 大脑层
```yaml
任务清单:
  [ ] 决策引擎 Agent
  [ ] 议价策略 Agent
  [ ] 营销决策 Agent (新增)
  [ ] 风险控制 Agent
  
交付物:
  - 大脑层完整实现
  - 决策日志系统
  - 风控规则配置
```

##### Day 13-14: 行动层
```yaml
任务清单:
  [ ] 自动回复 Agent
  [ ] 自动发货 Agent
  [ ] 智能客服 Agent
  [ ] 营销执行 Agent (新增)
  
交付物:
  - 行动层完整实现
  - 端到端测试通过
```

---

#### Week 3: UI + 移动端 + 营销

##### Day 15-18: Web UI 核心功能
```yaml
任务清单:
  [ ] React 项目搭建
  [ ] 实时监控面板
  [ ] 账号管理页面
  [ ] AI 配置页面
  [ ] 数据分析页面
  [ ] 批量操作功能 (新增)
  
交付物:
  - Web UI 核心功能
  - 响应式设计
  - 用户测试反馈
```

##### Day 19-22: PWA 移动端 + 营销Agent
```yaml
PWA 任务:
  [ ] PWA 项目搭建
  [ ] 实时推送功能
  [ ] 快速回复功能
  [ ] 简易监控面板
  [ ] 离线支持
  
营销Agent任务:
  [ ] 营销感知 Agent
  [ ] 营销决策 Agent
  [ ] 营销执行 Agent
  [ ] 效果追踪
  
交付物:
  - PWA 应用
  - 营销自动化系统
  - 功能测试报告
```

---

#### Week 4: 商业化 + 部署

##### Day 23-25: 多账号 + 权限 + 财务
```yaml
任务清单:
  [ ] 多账号管理
  [ ] 账号池管理器
  [ ] 权限管理系统
  [ ] 角色定义
  [ ] 财务模块
  [ ] 报表生成
  
交付物:
  - 商业化功能
  - 权限系统
  - 财务报表
```

##### Day 26-28: Docker部署 + 监控 + 测试
```yaml
任务清单:
  [ ] Docker 镜像构建
  [ ] Docker Compose 配置
  [ ] Nginx 配置
  [ ] 监控系统搭建
  [ ] 告警配置
  [ ] 全面测试
  [ ] 性能优化
  
交付物:
  - Docker 部署包
  - 监控面板
  - 测试报告
  - 上线文档
```

---

## 7. 测试计划

### 7.1 单元测试

```yaml
覆盖率目标: > 80%

测试范围:
  - 所有 Agent 类
  - 数据库操作
  - API 接口
  - 工具函数
  
工具:
  - pytest
  - pytest-asyncio
  - pytest-cov
```

### 7.2 集成测试

```yaml
测试场景:
  - 消息接收 → 回复流程
  - 客户画像 → 议价策略
  - 营销决策 → 执行流程
  - 多账号协同
  
工具:
  - pytest
  - mock
  - test containers
```

### 7.3 端到端测试

```yaml
测试流程:
  1. 用户发送消息
  2. 系统自动回复
  3. 用户议价
  4. 系统议价谈判
  5. 成交 → 自动发货
  
验证点:
  - 响应时间 < 3秒
  - 回复质量
  - 议价合理性
  - 发货准确性
```

### 7.4 性能测试

```yaml
测试指标:
  - 并发用户数: 100
  - 消息处理能力: > 100 TPS
  - 数据库读写: > 100 TPS
  - Agent 响应时间: < 100ms
  
工具:
  - Locust
  - Apache JMeter
```

### 7.5 安全测试

```yaml
测试项目:
  - SQL 注入
  - XSS 攻击
  - CSRF 攻击
  - 权限绕过
  - Cookie 泄露
  
工具:
  - OWASP ZAP
  - Burp Suite
```

---

## 8. 部署方案

### 8.1 Docker 部署

#### 8.1.1 Dockerfile
```dockerfile
# 后端服务
FROM python:3.11-slim

WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# 安装 Python 依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 启动服务
CMD ["python", "main.py"]
```

#### 8.1.2 Docker Compose
```yaml
version: '3.8'

services:
  # 后端 API
  api:
    build: ./backend
    ports:
      - "9001:9001"
    volumes:
      - ./data:/app/data
    environment:
      - OPENCLAW_DB_PATH=/app/data/xianyu.db
    depends_on:
      - redis
  
  # Web UI
  web:
    build: ./web-ui
    ports:
      - "9000:80"
    depends_on:
      - api
  
  # Redis
  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
  
  # Nginx
  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
      - "443:443"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf
    depends_on:
      - api
      - web

volumes:
  data:
```

### 8.2 数据备份

```yaml
备份策略:
  频率: 每天凌晨2点
  保留: 30天
  
备份内容:
  - SQLite 数据库
  - Chroma 向量库
  - Redis 数据
  - 日志文件
  
备份脚本:
  #!/bin/bash
  BACKUP_DIR="/backup/$(date +%Y%m%d)"
  mkdir -p $BACKUP_DIR
  
  # 备份 SQLite
  cp /app/data/xianyu.db $BACKUP_DIR/
  
  # 备份 Chroma
  cp -r /app/data/chroma $BACKUP_DIR/
  
  # 备份 Redis
  redis-cli BGSAVE
  cp /var/lib/redis/dump.rdb $BACKUP_DIR/
  
  # 上传到云存储
  # aws s3 sync $BACKUP_DIR s3://backup-bucket/
```

---

## 9. 监控方案

### 9.1 应用监控

```yaml
监控指标:
  - 请求量 (QPS)
  - 响应时间 (P50/P95/P99)
  - 错误率
  - Agent 状态
  - 消息队列长度
  
工具:
  - Prometheus (指标收集)
  - Grafana (可视化)
```

### 9.2 日志管理

```yaml
日志类型:
  - 应用日志
  - 访问日志
  - 错误日志
  - Agent 决策日志
  
日志级别:
  - DEBUG: 开发调试
  - INFO: 关键操作
  - WARNING: 警告信息
  - ERROR: 错误信息
  
日志收集:
  - 文件日志 (本地)
  - ELK (可选,大规模)
```

### 9.3 告警配置

```yaml
告警规则:
  - 服务宕机 → 立即通知
  - 错误率 > 5% → 5分钟内通知
  - 响应时间 > 5s → 10分钟内通知
  - 账号被封 → 立即通知
  - 磁盘使用 > 80% → 1小时内通知
  
通知方式:
  - 飞书机器人
  - 钉钉机器人
  - 邮件
```

---

## 10. 风险评估

### 10.1 技术风险

#### 风险1: OpenClaw 框架不稳定 🔴 高风险
```yaml
影响: 项目延期
概率: 30%
应对:
  - 准备 LangGraph 备选方案
  - 核心逻辑自己实现
  - 保持代码模块化
  
监控:
  - 框架稳定性监控
  - 社区活跃度关注
```

#### 风险2: 数据库并发瓶颈 🟡 中风险
```yaml
影响: 性能下降
概率: 20%
应对:
  - 使用 SQLite WAL 模式
  - 引入 Redis 缓存
  - 准备 PostgreSQL 升级方案
  
监控:
  - 数据库连接数
  - 查询响应时间
  - 锁等待时间
```

#### 风险3: Agent 通信延迟 🟡 中风险
```yaml
影响: 响应慢
概率: 25%
应对:
  - 使用 Redis Stream
  - 异步消息处理
  - 消息压缩
  
监控:
  - 消息队列长度
  - 消息延迟
  - Agent 处理时间
```

### 10.2 业务风险

#### 风险1: 账号被封 🔴 高风险
```yaml
影响: 业务中断
概率: 40%
应对:
  - 自适应频率控制
  - 多账号隔离
  - 异常检测
  - 人工介入通道
  
监控:
  - 账号健康度
  - 操作频率
  - 异常行为
```

#### 风险2: 闲鱼平台政策变化 🟡 中风险
```yaml
影响: 功能受限
概率: 20%
应对:
  - 关注平台动态
  - 准备降级方案
  - 多平台布局
  
监控:
  - 平台公告
  - API 变更
```

#### 风险3: 竞争加剧 🟢 低风险
```yaml
影响: 市场份额下降
概率: 30%
应对:
  - 持续优化功能
  - 建立品牌壁垒
  - 提升服务质量
  
监控:
  - 竞品动态
  - 用户反馈
```

### 10.3 风险矩阵

```
| 风险 | 影响 | 概率 | 优先级 | 应对策略 |
|------|------|------|--------|----------|
| OpenClaw不稳定 | 高 | 30% | P0 | 备选方案 |
| 账号被封 | 高 | 40% | P0 | 多账号+风控 |
| 数据库瓶颈 | 中 | 20% | P1 | 缓存+升级方案 |
| Agent通信延迟 | 中 | 25% | P1 | 异步+优化 |
| 平台政策变化 | 中 | 20% | P2 | 关注+降级 |
| 竞争加剧 | 低 | 30% | P3 | 优化+品牌 |
```

---

## 11. 附录

### 11.1 技术文档索引

```yaml
架构设计: XIANYU-MULTI-AGENT-ARCHITECTURE.md
改造方案: XIANYU-OPENCLAW-REFACTOR.md
智囊团评估: XIANYU-EXPERT-REVIEW.md
产品分析: XIANYU-PRODUCT-ANALYSIS.md
开发路线: XIANYU-DEVELOPMENT-ROADMAP.md
配置指南: XIANYU-COOKIE-GUIDE.md
```

### 11.2 关键配置

```yaml
方舟 API:
  API_KEY: 74378c22-4bf8-4280-9f1a-40c31aee8a30
  API_URL: https://ark.cn-beijing.volces.com/api/v3
  MODEL: doubao-pro-32k

项目路径:
  主项目: /Users/eugene/ownerspace/xianyu-ai-swarm
  工作区: /Users/eugene/workspace/promo-code
  数据库: /Users/eugene/ownerspace/xianyu-ai-swarm/data

端口配置:
  Web UI: 9000
  API: 9001
  Redis: 6379
```

### 11.3 联系方式

```yaml
合作方: 沈阳教授
项目负责人: 八戒编程-mall-sale
技术支持: AutoClaw 🦞

沟通渠道:
  - 飞书群聊
  - 邮件
  - 周报
```

---

**文档结束**

**创建时间**: 2026-03-23 03:03  
**版本**: v1.0  
**状态**: 待评审
