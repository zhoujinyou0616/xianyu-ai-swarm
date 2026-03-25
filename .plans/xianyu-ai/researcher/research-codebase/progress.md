# 代码库探索 - 工作日志

## 2026-03-25

### 任务启动
- 收到 team-lead 下发的任务 #2: 代码库探索与架构分析
- 创建任务文件夹: `.plans/xianyu-ai/researcher/research-codebase/`
- 制定任务计划 (task_plan.md)

### 阶段 1: 项目概览与文档分析
**已完成的操作**:
1. 扫描项目结构 - 识别 60+ Python 文件和 40+ 文档文件
2. 读取 `README.md` - 了解项目整体架构和技术栈
3. 读取 `CLAUDE.md` - 理解团队运营规则和任务协议
4. 读取 `docs/API-DOC.md` - 熟悉 API 接口设计

**关键发现**:
- [ARCHITECTURE] 项目采用前后端分离架构，包含独立的 AI 决策层和浏览器执行器
- [RESEARCH] 支持多种 AI 模型（Claude、qwen-flash、Doubao）
- [RESEARCH] 完整的自托管方案，商家可本地部署 API + Redis + Gateway
- [RESEARCH] Agent 系统分为 4 层：action, brain, memory, perception

**下一步行动**:
- 阅读现有架构文档 `.plans/xianyu-ai/docs/architecture.md`
- 分析核心代码实现（decision_engine, message_monitor, xianyu_gateway）
- 深入理解前后端交互机制

---

## 操作记录

### 操作 1: 创建任务文件夹
```bash
mkdir -p ".plans/xianyu-ai/researcher/research-codebase"
```
✅ 成功

### 操作 2: 扫描 Python 文件
```glob
*.py
```
✅ 发现 60+ Python 文件，分布于 agents/, backend/, services/, tests/

### 操作 3: 扫描文档文件
```glob
**/*.md
```
✅ 发现 40+ Markdown 文档，包含设计稿、API 文档、归档记录

### 操作 4: 读取 README.md
- 文件路径: `D:\GITWORK\xianyu-ai-swarm\README.md`
- 行数: 132
- 关键信息: 项目结构、技术栈、当前状态、部署方案

### 操作 5: 读取 CLAUDE.md
- 文件路径: `D:\GITWORK\xianyu-ai-swarm\CLAUDE.md`
- 行数: 191
- 关键信息: 团队运营手册、任务协议、核心流程

### 操作 6: 读取 docs/API-DOC.md
- 文件路径: `D:\GITWORK\xianyu-ai-swarm\docs\API-DOC.md`
- 行数: 77
- 关键信息: API 端点设计、接口分类

### 操作 7: 创建文档 (2-Action Rule)
- 创建 `task_plan.md` - 任务计划
- 创建 `findings.md` - 研究发现索引
- 创建 `progress.md` - 工作日志

---

## 操作记录 (续)

### 操作 8: 读取后端核心文件 (4 次读取)
**已读取**:
- `backend/api/main.py` (149 行) - FastAPI 应用结构
- `agents/brain/decision_engine.py` (240 行) - 决策引擎 Agent
- `database.py` (253 行) - 数据库模型
- `base_agent.py` (112 行) - Agent 基类

**关键发现**:
- [ARCHITECTURE] 后端采用 14 个路由模块，覆盖完整业务场景
- [ARCHITECTURE] 数据库设计包含 11 个核心表，支持客户画像、商品知识、会话自动化
- [ARCHITECTURE] Agent 系统基于 BaseAgent 抽象类，通过消息总线协作
- [ARCHITECTURE] 决策引擎支持智能决策、快速回复、批量决策三种模式

### 操作 9: 读取通信机制文件 (4 次读取)
**已读取**:
- `services/xianyu_gateway/protocol.py` (428 行) - 闲鱼网关协议
- `backend/websocket/handler.py` (403 行) - WebSocket 处理器
- `message_bus.py` (193 行) - 消息总线
- `.plans/xianyu-ai/docs/architecture.md` (244 行) - 系统架构文档

**关键发现**:
- [ARCHITECTURE] 闲鱼网关采用双客户端设计: GoofishMtopClient (HTTP) + GoofishLiveClient (WebSocket)
- [ARCHITECTURE] WebSocket 连接管理器支持会话订阅、用户广播、通知推送
- [ARCHITECTURE] 消息总线基于 Redis Stream，支持消费者组和并行处理
- [ARCHITECTURE] 系统采用 5 层架构：用户层、API 网关层、业务逻辑层、数据层、外部集成层

### 操作 10: 扫描前端文件结构 (2 次 Glob)
**商家端 App** (36 个文件):
- 导航: AppNavigator.tsx
- 屏幕: 17 个屏幕组件
- API: client.ts, message.ts
- 组件: LiveMessageBridge.tsx
- 上下文: SessionContext.tsx
- 存储: selfHostStorage.ts, liveEvents.ts
- 状态: Redux store + messageSlice
- 主题: xianyuTheme.ts

**Web 管理端** (3 个文件):
- 入口: App.jsx, main.jsx
- 配置: vite.config.js

### 操作 11: 读取前端核心文件 (4 次读取)
**已读取**:
- `xianyu-ai-app/App.tsx` (125 行) - 应用入口
- `xianyu-ai-app/src/navigation/AppNavigator.tsx` (116 行) - 导航结构
- `xianyu-ai-app/src/api/client.ts` (35 行) - API 客户端
- `xianyu-ai-app/src/components/LiveMessageBridge.tsx` (207 行) - 实时消息桥接

**关键发现**:
- [ARCHITECTURE] 商家端采用 React Native + Expo，支持自托管登录
- [ARCHITECTURE] 导航结构: 3 个 Tab，消息和商品使用 Stack 导航
- [ARCHITECTURE] API 客户端自动注入 Token 和 Base URL
- [ARCHITECTURE] WebSocket 支持自动重连、心跳检测、通知推送

### 操作 12: 读取 Web 端文件 (1 次读取)
**已读取**:
- `xianyu-web/src/App.jsx` (195 行) - Web 应用入口

**关键发现**:
- [ARCHITECTURE] Web 端为简化版原型，使用 React 内联样式
- [ARCHITECTURE] 6 个 Tab: 消息、商品、客户、营销、采购、发货
- [ARCHITECTURE] 主要功能集中在移动端，Web 端作为辅助管理界面

### 操作 13: 更新 findings.md (2-Action Rule)
- 添加后端架构分析章节
- 添加数据库模型分析章节
- 添加 Agent 系统架构分析章节
- 添加消息总线机制分析章节
- 添加 WebSocket 实时通信分析章节
- 添加闲鱼网关协议分析章节
- 添加前端架构分析章节
- 添加技术栈总结章节
- 添加核心交互流程章节

### 操作 14: 更新 progress.md
- 记录所有读取操作和发现
- 更新探索进度
- 添加架构总结章节

---

**状态**: 核心代码分析已完成，进入架构总结阶段
