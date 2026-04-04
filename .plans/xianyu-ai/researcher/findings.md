# 闲鱼AI智能客服系统 - 研究发现索引

> 索引文件：记录所有探索任务和发现
> 最后更新: 2026-03-26

## 任务索引

### research-codebase/ - 代码库探索与架构分析
**状态**: ✅ 核心分析已完成
**发现**: `.plans/xianyu-ai/researcher/research-codebase/findings.md`
**进度**: `.plans/xianyu-ai/researcher/research-codebase/progress.md`
**计划**: `.plans/xianyu-ai/researcher/research-codebase/task_plan.md`

**关键发现**:
- [ARCHITECTURE] 5 层架构：用户层、API 网关层、业务逻辑层、数据层、外部集成层
- [ARCHITECTURE] 多 Agent 协作系统：perception、memory、brain、action 4 层
- [ARCHITECTURE] 闲鱼网关双客户端：GoofishMTopClient (HTTP) + GoofishLiveClient (WebSocket)
- [ARCHITECTURE] 11 个核心数据表，支持客户画像、商品知识、会话自动化
- [RESEARCH] 技术栈：FastAPI + React Native + Redis + ChromaDB
- [RESEARCH] 支持自托管部署，商家可本地部署 API + Redis + Gateway

---

### research-messaging-architecture/ - 消息系统架构研究
**状态**: ✅ 已完成
**发现**: `.plans/xianyu-ai/researcher/research-messaging-architecture/findings.md`

**关键发现**:
- [PROTOCOL] 浏览器执行器配对协议：6 位配对码 + SHA256 Token 认证
- [PROTOCOL] 双循环同步模型：心跳(8s) + 同步(18s) + 任务轮询(3s)
- [SYNC] 消息同步数据结构：sessions + messages_by_session + item_details_by_id
- [SYNC] 数据导入流程：用户档案 → 会话遍历 → 消息去重 → 商品导入
- [SEND] 消息发送双路径：xianyu-gateway (真实) / demo_store (模拟)
- [AI] 自动回复触发条件：had_previous_sync + new_cycle + ai_reenabled + auto_reply=on
- [WEBSOCKET] 实时广播：new_message 事件 + conversation_alert 通知
- [STATE] 会话控制状态机：idle → waiting_human → manual_control → ai_reenabled

---

## 零散笔记

> 保持最少。任何比简短观察更长的内容 → 创建任务文件夹。
