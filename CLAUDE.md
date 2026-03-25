# 闲鱼AI智能客服系统 - 团队运营手册

> 由 CCteam-creator 自动生成，可按需修改。
> 此文件让 team-lead 的团队知识在上下文压缩后仍然保持。

## Team-Lead 控制平面

- team-lead = 主对话，不是生成的 agent
- team-lead 负责用户对齐、范围控制、任务分解和阶段推进
- team-lead 维护项目全局真相：主 `task_plan.md`、`decisions.md` 和此 `CLAUDE.md`
- team-lead 决定某个流程改进是项目本地的还是需要写回 `CCteam-creator` 的
- **禁用独立子智能体**：团队存在后，所有工作通过 SendMessage 交给队友。不要启动独立的 Agent/子智能体（Explore、general-purpose 等）——它们绕过团队的规划文件和协作体系。唯一例外：用 `team_name` 生成新队友加入团队

## 项目概述

闲鱼AI智能客服系统是一个完整的智能客服解决方案，包含：
- **后端API**：FastAPI + SQLAlchemy + Redis
- **商家端App**：Expo / React Native
- **Web管理端**：Vite + React
- **AI决策层**：多Agent协作系统
- **浏览器执行器**：xianyu-gateway 真实协议侧车

## 团队花名册

| 名称 | 角色 | 模型 | 核心能力 |
|------|------|------|---------|
| backend-dev | 后端开发 | opus | FastAPI + TDD + Python最佳实践 |
| frontend-dev | 前端开发 | opus | React Native + Vite + 组件测试 |
| researcher | 探索/研究 | sonnet | 代码搜索 + 架构分析（只读） |
| e2e-tester | 联调测试 | sonnet | API测试 + 集成测试 |
| reviewer | 代码审查 | opus | 安全/质量/性能审查（只读） |

## 任务下发协议

### TaskCreate 描述格式（team-lead 上下文压缩后参考）

TaskCreate 描述：一句话范围 + 验收标准 + `.plans/` 路径。
示例：`"JWT 认证模块。输入：researcher 调研在 .plans/xianyu-ai/researcher/research-auth/findings.md。输出：可用的认证 + 测试。详见 .plans/xianyu-ai/backend-dev/task-auth/task_plan.md"`
通过 TaskUpdate 分配负责人和设置依赖。Teammate 可自行通过 TaskList 认领已解锁的任务。

### 大任务（功能开发、新模块）-- 重要！

给任何智能体下发大任务时，消息中**必须包含**：
1. **范围和目标**：要做什么、验收标准
2. **文档提醒**："请创建 `<前缀>-<任务名>/` 任务文件夹（含 task_plan.md + findings.md + progress.md），并在你的根 findings.md 中添加索引条目"
3. **依赖说明**：依赖哪些调研/任务的结论，关键文件路径和行号
4. **审查预期**：完成后是否需要代码审查

示例：
```
SendMessage(to: "backend-dev", message:
  "新任务：实现认证模块。
   范围：JWT 登录 + refresh token + 认证中间件。
   依赖：researcher 的调研结论在 .plans/xianyu-ai/researcher/research-auth/findings.md
   请创建 task-auth/ 文件夹，并更新你的根 findings.md 索引。
   这是大功能——完成后请找 reviewer 审查。")
```

各角色的任务文件夹前缀：
- backend-dev / frontend-dev：`task-<名称>/`
- researcher：`research-<主题>/`
- e2e-tester：`test-<范围>/`
- reviewer：`review-<目标>/`

### 小任务（Bug 修复、配置变更）

直接发消息说明改动即可，不需要任务文件夹，也不需要审查。
```
SendMessage(to: "frontend-dev", message: "修复登录表单的 XSS 漏洞，见 src/auth/login.tsx:42")
```

## 通信速查

| 操作 | 命令 |
|------|------|
| 给单个智能体分配任务 | `SendMessage(to: "<名称>", message: "...")` |
| 广播给所有人（慎用） | `SendMessage(to: "*", message: "...")` |
| dev 请求代码审查 | dev 直接联系 reviewer（不经过 team-lead） |

## 状态检查

| 要检查什么 | 怎么做 |
|-----------|--------|
| 全局概览 | `TaskList` — 所有任务、负责人、阻塞情况一览 |
| 快速扫描 | 并行读取各 agent 的 `progress.md` |
| 深入了解 | 读 agent 的 `findings.md`（索引）→ 再看具体任务文件夹 |
| 方向检查 | 读 `.plans/xianyu-ai/task_plan.md` |
| 恢复项目 | 读各 agent 的 `findings.md` 索引 → 为未完成任务重建 TaskCreate |

读取顺序：**progress**（到哪了）→ **findings**（遇到什么）→ **task_plan**（目标是什么）

## 文档索引（知识库）

| 文档 | 位置 | 维护者 |
|------|------|--------|
| 架构 | .plans/xianyu-ai/docs/architecture.md | team-lead, devs |
| API 契约 | .plans/xianyu-ai/docs/api-contracts.md | devs（API 变更时**必须**同步） |
| 不变量 | .plans/xianyu-ai/docs/invariants.md | team-lead, reviewer |

**Doc-Code Sync 规则**：当代码变更了 API 或架构时，对应的 docs/ 文件**必须**在同一个任务中同步更新。未文档化的 API 对其他智能体来说不存在。

## Harness 检查清单

team-lead 在阶段边界检查（不是每个任务都查）：

- **文档 harness**：读 CLAUDE.md + 主 task_plan.md——还准确吗？如果过时 → 在下发下一阶段任务前更新
- **可观测性 harness**：Grep progress.md 搜索 "error|fail"——失败记录是否有足够细节（尝试步骤、具体错误、根因）？
- **不变量 harness**：检查下方 Known Pitfalls——是否有条目应提升为 reviewer 检查项或自动化测试断言？
- **回放 harness**：本阶段是否产生了可复用的模式（搜索策略、架构模板、测试方案）？如果有，用 [TEAM-PROTOCOL] 记录供未来参考

## Known Pitfalls

> 当识别到反复出现的失败模式时追加到这里。每个条目都是一次"防火"。
> 格式：症状、根因、修复方法、预防措施。

（初始为空——team-lead 从 3-Strike 解决方案、reviewer [BLOCK] 修复或任何重复失败中添加条目）

## 核心协议

| 协议 | 触发时机 | 操作 |
|------|---------|------|
| 需求对齐 | 团队搭建后、开发前 | researcher 探索代码库（T0a），再由 team-lead 与用户对齐（T0b）。更新 task_plan.md §1-§2 |
| 计划压力测试 | 架构定稿前 | 委托 researcher："压力测试此计划，走查每个决策分支"。从 findings.md 读取结论 |
| 3-Strike 上报 | 智能体报告 3 次失败 | 读其 progress.md，给新方向或重新分配 |
| 代码审查 | 大功能/新模块完成 | dev 在 findings.md 写改动摘要，发给 reviewer |
| 阶段推进 | 阶段完成 | 调研完：读 findings 更新主计划。开发完：等 reviewer [OK]/[WARN] |
| 上下文溢出 | 智能体报告上下文过长 | 进度已存文件，恢复或生成后继者 |
| CI 门禁 | 任何代码变更（dev 完成任务时） | 运行测试脚本，所有检查 PASS 后才能提交审查。测试失败 = 任务未完成 |
| 护栏捕获 | 3-Strike 上报解决后，或 reviewer [BLOCK] 修复后 | 问：会复现吗？如果会 → 追加到 Known Pitfalls；如果通用 → [TEAM-PROTOCOL] |
| 模板同步 | 发现持久流程改进 | 先更新 `CCteam-creator` 源文件，再同步项目文档 |
| 团队重建时机 | 模板变更足以影响已生成智能体行为 | 优先在阶段边界重建，不要在开发中途 |

### 任务下发：最小化信息损耗

智能体间的消息会丢失细节。每次任务下发必须自包含：
- 引用 findings/文档的文件路径（让智能体读文件，而不是读你的摘要）
- 消息中包含验收标准（让智能体知道何时算完成）
- 标注 [AFK] 或 [HITL]，让智能体知道是否可以自主推进

### 模板级 vs 项目本地变更

按以下标准区分：

- **项目本地**：只有当前项目的文档或流程需要变更
- **模板级**：未来团队应继承该变更，需先更新 `CCteam-creator`

## 文件结构

```
.plans/xianyu-ai/
  task_plan.md          -- 主计划：精简导航图（team-lead 维护）
  findings.md           -- 团队级发现
  progress.md           -- 工作日志
  decisions.md          -- 架构决策记录
  docs/                 -- 项目知识库（架构、API 等的真理源头）
    architecture.md     -- 系统架构、组件、数据流
    api-contracts.md    -- 前后端 API 定义、字段规范、状态机
    invariants.md       -- 系统不变量（不可违反的边界）
  archive/              -- 归档历史（不删除，但不需要每天读取）
  <agent-name>/         -- 各智能体目录
    task_plan.md        -- 智能体任务清单
    findings.md         -- 索引：链接到各任务文件夹（保持精简，不堆内容）
    progress.md         -- 智能体工作日志（条目过多时归档旧内容）
    <前缀>-<任务>/      -- 任务文件夹（每个分配的任务一个）
      task_plan.md / findings.md / progress.md
```

## 技术栈

### 后端
- **框架**: FastAPI + SQLAlchemy
- **数据库**: SQLite (本地) / PostgreSQL (生产)
- **缓存**: Redis
- **AI**: Claude API / 国内模型 (qwen-flash, Doubao-1.5-lite-32k)

### 前端
- **商家端**: Expo / React Native
- **Web管理端**: Vite + React
- **状态管理**: React Context / Redux

### 网关
- **xianyu-gateway**: 浏览器执行器，真实协议侧车

## 关键文件路径

- 后端入口: `backend/api/main.py`
- 数据库模型: `database.py`
- Agent逻辑: `agents/`
- 商家端入口: `xianyu-ai-app/App.tsx`
- Web管理端: `xianyu-web/src/`
