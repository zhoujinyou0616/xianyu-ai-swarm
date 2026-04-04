# backend-dev - 任务计划

> 角色: 后端开发
> 狀态: pending
> 等待 researcher 迁移指南完成后开始

## 任务概览

### Phase 1: 核心引擎（按 DESIGN.md 顺序实现）

1. config.py + db.py
2. llm/provider.py + prompts/*.txt
3. ws_connection.py（迁移旧代码）
4. mtop_client.py（迁移旧代码）
5. cookie_guard.py
6. pipeline/（router + fast_reply + negotiation + memory + sender）
7. account_manager.py
8. http_api.py
9. main.py
10. ecosystem.config.js + README.md

详细设计: 见项目根目录 DESIGN.md
旧代码迁移指南: .plans/xianyu-bridge-v2/researcher/research-old-code/findings.md（等 researcher 完成）

## 备注

- Python 3.11+, asyncio
- SQLite only,- 不使用 Redis / ChromaDB
- 所有异步 (async/await)
