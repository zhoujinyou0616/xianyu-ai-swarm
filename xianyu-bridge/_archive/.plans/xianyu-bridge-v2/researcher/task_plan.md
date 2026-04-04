# researcher - 任务计划

> 角色: 探索/研究（只读)
> 狀态: pending

## 任务

### 綈息阶段 1: 分析旧项目代码，产出迁移指南

分析旧项目 `D:\gitwork\xianyu-ai-swarm\` 中的以下文件，产出每个文件的核心逻辑、接口签名、和迁移要点：

1. `services/xianyu_gateway/protocol.py` → WS 连接 + mtop 客户端
2. `backend/xianyu/service.py` → mtop API
3. `services/xianyu_gateway/manager.py` → 账号管理
4. `agents/brain/negotiation.py` → 议价策略
5. `agents/memory/customer_profile.py` → 宦户画像
6. `database.py` → SQLAlchemy 模型

每个文件输出：
- 核心类名 + 公开方法签名
- 关键依赖
- 初始化流程
- 数据流
- 需要迁移什么（核心逻辑) vs 不需要的框架代码)
- 特别注意的安全点（Cookie 处理、 签名逻辑、 token 刷新)

请创建 research-old-code/ 任务文件夹。
