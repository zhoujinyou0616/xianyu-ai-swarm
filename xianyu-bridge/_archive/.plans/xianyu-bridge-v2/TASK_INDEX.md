# xianyu-bridge-v2 任务索引

> 更新时间: 2026-03-28
> 状态: Phase 1 - 核心引擎开发中

---

## 已完成任务 ✅

### T1: 旧项目代码分析
- **负责人**: researcher
- **状态**: ✅ 完成
- **产出**: .plans/xianyu-bridge-v2/researcher/research-old-code/findings.md
- **内容**: 6 个核心文件的完整迁移指南

### T2: 实现 config.py + db.py
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/config.py, xianyu_bridge/db.py
- **内容**: Pydantic Settings + SQLAlchemy 6 张表

### T3: 实现 llm/provider.py + prompts
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/llm/provider.py, prompts/*.txt
- **内容**: LLMProvider 类（qwen-flash/plus）

### T4: 实现 mtop_client.py
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/mtop_client.py
- **内容**: GoofishMtopClient（MTOP 协议、签名、API 调用）

### T5: 实现 ws_connection.py
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/ws_connection.py
- **内容**: GoofishWSConnection（WebSocket、心跳、重连）

### T6: 实现 cookie_guard.py
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/cookie_guard.py
- **内容**: CookieStatus, CookieHealth, validate/estimate_expiry

### T7: 实现 account_manager.py
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/account_manager.py
- **内容**: AccountSlot, AccountManager（多账号管理）

### T8: 实现 pipeline/ 全部模块
- **负责人**: backend-dev
- **状态**: ✅ 完成
- **产出**: xianyu_bridge/pipeline/*.py (6 个子模块)
- **内容**: router, fast_reply, negotiation, memory, sender, MessagePipeline 🎉

---

## 进行中任务 🟡

### T9: 实现 http_api.py
- **负责人**: backend-dev
- **状态**: 🟡 进行中
- **参考**: DESIGN.md 3.10

### T10: 实现 main.py 和部署配置
- **负责人**: backend-dev
- **状态**: 🟡 进行中
- **参考**: DESIGN.md 3.11, 8

---

## 待办任务 📋

### T8: 实现 pipeline/ 全部模块
- **负责人**: backend-dev
- **依赖**: T7 完成
- **子任务**:
  - router.py (意图路由)
  - fast_reply.py (Fast Track)
  - negotiation.py (Negotiation Track)
  - memory.py (客户画像)
  - sender.py (回复发送)
  - __init__.py (MessagePipeline 串联)
- **参考**: DESIGN.md 3.8, findings.md (negotiation.py, customer_profile.py)

### T9: 实现 http_api.py
- **负责人**: backend-dev
- **依赖**: T8 完成
- **参考**: DESIGN.md 3.10

### T10: 实现 main.py
- **负责人**: backend-dev
- **依赖**: T9 完成
- **参考**: DESIGN.md 3.11

### T11: 生态系统配置和文档
- **负责人**: backend-dev
- **依赖**: T10 完成
- **内容**: ecosystem.config.js, README.md

### T12: 集成测试
- **负责人**: backend-dev
- **依赖**: T11 完成
- **内容**: 端到端测试

### T13: 代码审查
- **负责人**: reviewer
- **依赖**: T12 完成
- **重点**: 安全、质量、架构

---

## 任务依赖图

```
T1 (researcher) ✅
    ↓
T2 (config+db) ✅
    ↓
T3 (llm) ✅ ──→ T4 (mtop) ✅ ──→ T5 (ws) ✅ ─┐
                           │                   │
                           └──→ T6 (cookie) 🟡┼──→ T7 (account) 🟡 ─→ T8 (pipeline) ─→ T9 (api) ─→ T10 (main) ─→ T11 (config)
                                                   ↓
                                              T12 (test) ─→ T13 (review)
```

---

## 进度统计

- **总任务数**: 13
- **已完成**: 8 (62%)
- **进行中**: 2 (15%)
- **待办**: 3 (23%)

---

## 里程碑

- ✅ **阶段 0**: 旧代码分析完成
- ✅ **阶段 1.1**: 基础设施完成（config + db）
- ✅ **阶段 1.2**: LLM 层完成
- ✅ **阶段 1.3**: 核心协议层完成（MTOP + WebSocket）
- 🟡 **阶段 1.4**: 账号管理层进行中（Cookie + Account）
- ⏸️ **阶段 1.5**: Pipeline 层待开发
- ⏸️ **阶段 1.6**: API 层待开发
- ⏸️ **阶段 1.7**: 集成和测试待开发

---

## 下一步行动

1. ⏳ 等待 backend-dev 完成 T6 (cookie_guard.py) 和 T7 (account_manager.py)
2. ⏸️ T6+T7 完成后立即启动 T8 (pipeline 全部模块)
3. ⏸️ Pipeline 完成后启动 T9 (http_api.py)

---

*最后更新: 2026-03-28 by team-lead*
