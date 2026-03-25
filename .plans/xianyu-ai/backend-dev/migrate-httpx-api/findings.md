# 迁移测试到新版httpx API - 发现记录

> 此任务开发中的技术发现。

---

## 问题分析

**初始报告**: 21 个测试因 httpx API 变化而失败
**错误**: `TypeError: AsyncClient.__init__() got an unexpected keyword argument 'app'`

---

## 实际调查结果

### httpx 版本
- 当前版本: 0.28.1

### 测试文件状态（已正确使用新 API）
- `tests/test_auth.py`: 使用 `TestClient` (FastAPI 官方) ✅
- `tests/test_browser_agent_api.py`: 使用 `httpx.AsyncClient(transport=...)` ✅
- `tests/test_template_api.py`: 使用 `httpx.AsyncClient(transport=...)` ✅
- `tests/test_message_routes.py`: 使用 `httpx.AsyncClient(transport=...)` ✅
- `tests/test_gateway_runtime.py`: 使用 `httpx.AsyncClient(transport=...)` ✅

### 根本原因
之前的测试失败是由于 `backend/llm_provider.py` 的 **Unicode 编码问题**（已在任务 #3 修复），而非 httpx API 问题。

---

## 测试结果

### tests/test_auth.py
- **结果**: 30/30 通过 ✅
- **之前**: 8/29 通过
- **原因**: 编码问题修复后自动通过

### 全部测试（排除需要 Redis 的 test_integration.py）
- **结果**: 34/44 通过
- **失败原因**: 数据库表不存在（非 httpx 问题）
- **需要**: 数据库 schema 初始化任务

---

## 结论

**不需要 httpx API 迁移**。所有测试文件已使用正确 API。

---

## 建议

关闭此任务。之前报告的问题已在任务 #3 中解决。
