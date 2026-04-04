# xianyu-bridge-v2 - 不变量

> 不可违反的系统边界

## 安全

- INV-1: Cookie 不能写入日志或（console/loguru） — 簡单记录 `{account_id}:cookie_status`，不记录原始 Cookie 值
- INV-2: API 认证必须校验 — 除 `/health` 外，所有端点必须验证 Bearer token
- INV-3: 议价底线 = cost_price * 1.1 — 反报价不得低于成本价 × 1.1
- INV-4: 消息发送前必须检查 manual_conversations — 如果会话被手动接管，不能自动发送

## 数据

- INV-5: DB 操作必须 async — 不使用同步 SQLAlchemy，- INV-6: pending_events 夯积不丢弃 — 处理后标记 done，不能物理删除（供审计）
