# 闲鱼AI智能客服系统 - 研究发现索引

> 索引文件：记录所有探索任务和发现
> 最后更新: 2026-03-25

## 任务索引

### research-codebase/ - 代码库探索与架构分析
**状态**: ✅ 核心分析已完成
**发现**: `.plans/xianyu-ai/researcher/research-codebase/findings.md`
**进度**: `.plans/xianyu-ai/researcher/research-codebase/progress.md`
**计划**: `.plans/xianyu-ai/researcher/research-codebase/task_plan.md`

**关键发现**:
- [ARCHITECTURE] 5 层架构：用户层、API 网关层、业务逻辑层、数据层、外部集成层
- [ARCHITECTURE] 多 Agent 协作系统：perception、memory、brain、action 4 层
- [ARCHITECTURE] 闲鱼网关双客户端：GoofishMtopClient (HTTP) + GoofishLiveClient (WebSocket)
- [ARCHITECTURE] 11 个核心数据表，支持客户画像、商品知识、会话自动化
- [RESEARCH] 技术栈：FastAPI + React Native + Redis + ChromaDB
- [RESEARCH] 支持自托管部署，商家可本地部署 API + Redis + Gateway

---

## 零散笔记

> 保持最少。任何比简短观察更长的内容 → 创建任务文件夹。
