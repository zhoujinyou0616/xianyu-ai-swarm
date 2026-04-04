# xianyu-bridge-v2 - 主计划

> 状态: Phase 1 - 核心引擎
> 创建: 2026-03-28
> 团队: xianyu-bridge-v2 (backend-dev, researcher, reviewer)
> 决策记录: .plans/xianyu-bridge-v2/decisions.md

---

## 1. 项目概述

闲鱼 AI 客服系统的后端数据引擎。通过闲鱼 WS/mtop 协议连接闲鱼平台，实现消息自动回复、智能议价、客户画像、运营统计。单进程 Python，SQLite 存储，FastAPI HTTP API。

完整设计文档：[DESIGN.md](../../DESIGN.md)

---

## 2. 文档索引

| 文档 | 位置 | 内容 |
|------|------|------|
| 完整设计 | DESIGN.md（项目根目录） | 架构、数据库、API、Pipeline 全部细节 |
| 架构 | docs/architecture.md | 系统组件、数据流 |
| API 契约 | docs/api-contracts.md | Bridge HTTP API 端点定义 |
| 不变量 | docs/invariants.md | 不可违反的系统边界 |
| 旧项目参考 | D:\gitwork\xianyu-ai-swarm\ | WS/mtop/pipeline 参考代码 |

---

## 3. 阶段概览

### 阶段 0: 调研（researcher）
- 分析旧项目代码结构，定位可迁移的核心逻辑
- 产出：各模块迁移指南（ws_connection, mtop_client, account_manager, negotiation, memory, db）

### 阶段 1: 核心开发（backend-dev）
按顺序实现：
1. config.py + db.py（基础设施）
2. llm/provider.py + prompts/*.txt（LLM 层）
3. mtop_client.py（迁移旧代码）
4. ws_connection.py（迁移旧代码）
5. cookie_guard.py
6. account_manager.py
7. pipeline/router.py + fast_reply.py
8. pipeline/negotiation.py
9. pipeline/memory.py + sender.py
10. pipeline/__init__.py（MessagePipeline 串联）
11. http_api.py（FastAPI REST API）
12. main.py（进程入口）
13. ecosystem.config.js + README.md
14. 集成测试

### 阶段 2: 审查（reviewer）
- 安全审查（Cookie 处理、API 认证、SQL 注入）
- 质量审查（代码规范、错误处理、性能）

---

## 4. 任务汇总

| # | 任务 | 负责人 | 状态 | 计划文件 |
|---|------|--------|------|----------|
| T1 | 分析旧项目 WS/mtop/pipeline 代码 | researcher | pending | researcher/research-old-code/ |
| T2 | 实现 config.py + db.py | backend-dev | pending | backend-dev/task-infra/ |
| T3 | 实现 llm/provider.py + prompts | backend-dev | pending | backend-dev/task-llm/ |
| T4 | 实现 mtop_client.py | backend-dev | pending | backend-dev/task-mtop/ |
| T5 | 实现 ws_connection.py | backend-dev | pending | backend-dev/task-ws/ |
| T6 | 实现 cookie_guard.py | backend-dev | pending | backend-dev/task-cookie/ |
| T7 | 实现 account_manager.py | backend-dev | pending | backend-dev/task-account/ |
| T8 | 实现 pipeline 全部模块 | backend-dev | pending | backend-dev/task-pipeline/ |
| T9 | 实现 http_api.py | backend-dev | pending | backend-dev/task-api/ |
| T10 | 实现 main.py + 集成 | backend-dev | pending | backend-dev/task-main/ |
| T11 | 代码审查 | reviewer | pending | reviewer/review-phase1/ |

---

## 5. 当前阶段

阶段 0：researcher 先分析旧代码，产出迁移指南。完成后 backend-dev 开始阶段 1。
