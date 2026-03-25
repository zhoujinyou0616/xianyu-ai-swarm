# 迁移测试到新版httpx API - 任务计划

> 所属智能体: backend-dev
> 状态: in_progress
> 创建: 2026-03-25

## 目标

更新所有测试文件，迁移到新版 httpx.AsyncClient API，修复 21 个失败的测试。

## 详细步骤

- [ ] 1. 创建任务文件夹结构
- [ ] 2. 分析现有测试，查找所有使用旧 API 的文件
- [ ] 3. 优先修复 tests/test_auth.py（e2e-tester 正在用）
- [ ] 4. 迁移其他测试文件
- [ ] 5. 运行测试验证
- [ ] 6. 更新 findings.md 记录迁移过程

## 涉及文件

- `tests/test_auth.py` — 认证测试（优先）
- `tests/test_message_routes.py` — 消息路由测试
- `tests/test_template_api.py` — 模板 API 测试
- `tests/test_browser_agent_api.py` — 浏览器执行器测试
- `tests/test_gateway_runtime.py` — 网关运行时测试
- `backend/test_api.py` — 后端 API 测试

## 迁移方案

### 方案 A：FastAPI TestClient（推荐）
```python
from fastapi.testclient import TestClient
client = TestClient(app)
```

### 方案 B：httpx ASGITransport
```python
from httpx import AsyncClient, ASGITransport
client = AsyncClient(
    transport=ASGITransport(app=app),
    base_url="http://test"
)
```

## 完成标准

- [ ] 所有测试使用新 API
- [ ] 21 个失败的测试通过
- [ ] 总通过率 >90%
