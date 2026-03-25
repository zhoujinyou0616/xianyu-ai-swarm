# 修复关键Bug和配置测试环境 - 任务计划

> 所属智能体: backend-dev
> 状态: in_progress
> 创建: 2026-03-25

## 目标

修复 HIGH 优先级的技术债务，配置测试环境，让现有测试可以运行。

## 详细步骤

- [x] 1. 创建任务文件夹结构
- [x] 2. 修复 LLM 调用超时配置（backend/llm_provider.py）
- [x] 3. 修复向量数据库异常处理（vector_db.py）
- [x] 4. 优化 WebSocket 重连机制
- [x] 5. 配置 pytest 测试框架
- [x] 6. Mock Redis 连接
- [x] 7. 修复测试路径配置（backend/test_api.py）
- [x] 8. 运行测试验证
- [x] 9. 更新 findings.md 记录改动
- [ ] 10. 请求 reviewer 审查（小修改，不需要）

## 涉及文件

- `backend/llm_provider.py` — LLM 调用逻辑
- `vector_db.py` — 向量数据库
- `backend/websocket/handler.py` — WebSocket 处理器
- `requirements.txt` — Python 依赖
- `pytest.ini` — pytest 配置（新建）
- `tests/conftest.py` — 测试配置（新建）
- `backend/test_api.py` — 测试路径修复

## 完成标准

- [x] 所有 6 个子任务完成
- [x] pytest 可以运行
- [x] 至少一个测试通过（8个通过）
- [x] findings.md 记录所有改动
