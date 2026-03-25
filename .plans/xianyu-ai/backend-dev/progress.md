# Backend-Dev - 工作日志

> 用于上下文恢复。压缩/重启后先读此文件。

---

## 2026-03-25 Session 1 — 团队初始化

### 已完成
- [x] 加入团队: xianyu-ai
- [x] 创建工作目录结构

### 待办
- [ ] 等待 team-lead 分配任务

### 下一步
保持待命状态，随时准备开始工作

---

## 2026-03-25 Session 2 — 修复关键Bug和配置测试环境

### 任务 #3: 修复关键Bug和配置测试环境

#### 已完成
- [x] 修复 LLM 调用超时配置
  - 超时从 3.5s 增加到 10s
  - 新增重试机制（最大2次，指数退避）
  - 修复 Unicode 编码问题
- [x] 修复向量数据库异常处理
  - 移除空 except，改为捕获特定异常
- [x] 优化 WebSocket 重连机制
  - 添加重连配置文档
- [x] 配置 pytest 测试框架
  - 增强 pytest.ini，添加更多测试标记
- [x] Mock Redis 连接
  - 创建多个测试 fixtures
- [x] 修复测试路径配置
  - backend/test_api.py 路径动态计算

#### 测试结果
- pytest 可以正常运行
- 29 个测试收集，8 个通过（Token 和 Password 测试）

#### 发现的其他问题
- httpx.AsyncClient API 变化：新版本不支持 `app` 参数
- 建议后续任务：更新所有测试以使用新版 httpx API

#### 涉及文件
- backend/llm_provider.py
- vector_db.py
- backend/websocket/handler.py
- pytest.ini
- tests/conftest.py
- backend/test_api.py

### 下一步
任务 #3 完成，等待 team-lead 分配新任务

---

## 2026-03-25 Session 3 — 调查 httpx API 迁移需求

### 任务 #5: 迁移测试到新版httpx API

#### 调查结果
- [x] 确认 httpx 版本 (0.28.1)
- [x] 检查所有测试文件的 API 使用方式
- [x] 验证测试状态

#### 结论
**不需要迁移**。所有测试文件已正确使用 httpx API：
- 同步测试: `TestClient`
- 异步测试: `httpx.AsyncClient(transport=ASGITransport(...))`

之前的测试失败报告是由于 `backend/llm_provider.py` 的 Unicode 编码问题（已在任务 #3 修复）。

#### 测试结果
- tests/test_auth.py: 30/30 通过 ✅
- 全部测试: 34/44 通过
- 失败原因: 数据库表不存在（非 httpx 问题）

### 下一步
任务 #5 完成，等待 team-lead 分配新任务

---

## 2026-03-25 Session 4 — 代码审查改进

### Reviewer 反馈处理

#### MEDIUM 级别改进
- [x] 移除生产代码中的测试函数 (`backend/websocket/handler.py:371-414`)
- [x] 测试 URL 从环境变量读取 (`backend/test_api.py`)
- [x] 修复 Redis Mock 模块路径 (`tests/conftest.py`)

#### 验证
- tests/test_auth.py: 30/30 通过 ✅

### 下一步
等待 team-lead 分配新任务
