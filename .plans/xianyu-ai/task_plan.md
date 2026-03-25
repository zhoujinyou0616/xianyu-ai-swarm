# 闲鱼AI智能客服系统 - 主计划

> 状态: PLANNING
> 创建: 2026-03-25
> 更新: 2026-03-25
> 团队: xianyu-ai (backend-dev, frontend-dev, researcher, e2e-tester, reviewer)
> 决策记录: .plans/xianyu-ai/decisions.md

---

## 1. 项目概述

闲鱼AI智能客服系统 - 一个完整的智能客服解决方案，包含后端API、商家端App、Web管理端和AI决策层。

**核心功能**：
- 智能消息回复与议价
- 客户管理与行为分析
- 商品管理与采购建议
- 营销活动自动化
- 真实协议侧车集成

---

## 2. 文档索引

| 文档 | 位置 | 内容 |
|------|------|------|
| 架构 | docs/architecture.md | 系统组件、数据流、关键设计决策 |
| API 契约 | docs/api-contracts.md | 前后端接口定义 |
| 不变量 | docs/invariants.md | 不可违反的系统边界 |

---

## 3. 阶段概览

任务调度通过原生 TaskCreate/TaskList 管理（依赖自动解锁）。

### 切片原则

将任务分解为**垂直切片**（追踪子弹），而不是按技术层横向切片。
每个切片提供一条贯穿所有层的窄而完整的路径（schema → API → UI → 测试）。

### 阶段

- **阶段 0: 需求对齐** — researcher 探索代码库，team-lead 与用户对齐需求
- **阶段 1: 调研** — 深入技术问题和架构选型
- **阶段 2: 核心开发** — 垂直切片实现 + TDD
- **阶段 3: 联调测试** — E2E 测试关键用户流程
- **阶段 4: 审查与清理** — 代码审查裁决 + 死代码清理

---

## 4. 任务汇总

| # | 任务 | 负责人 | 状态 | 计划文件 |
|---|------|--------|------|----------|
| T0a | 代码库探索与架构分析 | researcher | pending | .plans/xianyu-ai/researcher/research-codebase/ |
| T0b | 需求对齐与优先级确认 | team-lead | pending | - |
| T1 | 测试覆盖度评估 | e2e-tester | pending | .plans/xianyu-ai/e2e-tester/test-coverage/ |
| T2 | 数据库性能优化 | backend-dev | pending | .plans/xianyu-ai/backend-dev/task-db-perf/ |
| T3 | 移动端UI改进 | frontend-dev | pending | .plans/xianyu-ai/frontend-dev/task-mobile-ui/ |

---

## 5. 当前阶段

**阶段 0: 需求对齐**

当前正在等待用户确认具体需求和优先级。在开始开发前，需要：
1. Researcher 探索现有代码库结构
2. Team-lead 与用户对齐具体要测试/改进的功能
3. 确定任务优先级和依赖关系

---

## 6. 下一步行动

1. **立即行动**: 启动 researcher 探索代码库
2. **等待用户**: 确认要测试/开发的具体功能
3. **计划**: 根据用户需求调整任务优先级
