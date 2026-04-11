# Monorepo 迁移说明

## 本次整理目标

为了让客户交付、团队协作和 GitHub 维护更直观，这个工作区已经从“文档仓 + 嵌套仓库”模式调整为单一 monorepo。

## 迁移后的结果

- 根仓库 `xianyu-ai-customer-service` 成为唯一 Git 仓库
- `backend/` 不再是独立 Git 仓库，作为 monorepo 子目录继续维护
- `mobile-app/` 不再是独立 Git 仓库，作为 monorepo 子目录继续维护
- `artifacts/` 继续只作为本地构建输出目录，不纳入 Git 版本管理

## 导入基线

- `backend/` 导入基线：`07e7b5e`
- `mobile-app/` 导入基线：`59e36e4`

以上 commit 仅作为本地迁移记录，后续版本以 monorepo 根仓库提交历史为准。

## 后续维护建议

- GitHub 只保留一个主仓库
- 后端、APP、文档统一走一个 Issue 和一个发布流程
- 安装包、APK、ZIP 继续通过 Release 或制品仓分发，不直接提交到仓库
