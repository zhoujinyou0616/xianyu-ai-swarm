# xianyu-bridge-v2 - 团队运营手册

> 由 CCteam 自动生成

## Team-Lead 控制平面

- team-lead = 主对话
- **禁用独立子智能体**:团队存在后，所有工作通过 SendMessage 交给队友

## 团队花名册

| 名称 | 角色 | 模型 | 核心能力 |
|------|------|------|---------|
| backend-dev | 后端开发 | opus | 主力开发，所有 Python 模块 |
| researcher | 探索/研究 | sonnet | 分析旧项目代码，产出迁移指南 |
| reviewer | 代码审查 | opus | 安全/质量/性能审查（只读） |

## 任务下发协议

### 大任务

给任何智能体下发大任务时，消息中必须包含：
1. 范围和目标、验收标准
2. 文档提醒:创建任务文件夹 + 更新索引
3. 依赖说明: 关键文件路径
4. 审查预期

### 小任务

直接发消息说明改动，不需要任务文件夹和审查。

## 通信速查

| 操作 | 命令 |
|------|------|
| 给单个智能体分配任务 | SendMessage(to: "<名称>", message: "...") |
| 状态检查 | 读各 agent 的 progress.md + findings.md |

## 文档索引

| 文档 | 位置 | 维护者 |
|------|------|--------|
| 完整设计 | DESIGN.md | team-lead |
| 架构 | .plans/xianyu-bridge-v2/docs/architecture.md | team-lead, devs |
| API 契约 | .plans/xianyu-bridge-v2/docs/api-contracts.md | devs |
| 不变量 | .plans/xianyu-bridge-v2/docs/invariants.md | team-lead, reviewer |

## Known Pitfalls

（初始为空）

## 核心协议

| 协议 | 触发时机 | 操作 |
|------|---------|------|
| 3-Strike 上报 | agent 报告 3 次失败 | 读 progress.md + 给新方向 |
| 代码审查 | 大功能完成 | dev 找 reviewer |
