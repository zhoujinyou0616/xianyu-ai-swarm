# 闲鱼 AI 客服 Monorepo

这个仓库现在是统一后的单一代码仓，供客户交付、团队开发和后续运维共同使用。

## 目录结构

```text
xianyu-ai-customer-service/
|- backend/      # 闲鱼 AI 客服后端 + 管理后台 + Windows 打包脚本
|- mobile-app/   # Android 运营 APP
|- docs/         # 交付、部署、安装、测试文档
|- scripts/      # 统一启动脚本
|- artifacts/    # 本地构建产物（默认不提交 Git）
```

## 开发入口

- 后端开发：`backend/`
- Android 开发：`mobile-app/`
- 交付文档：`docs/`
- 本机启动脚本：`scripts/start-backend.ps1`

## 运行地址

- 管理后台：[http://127.0.0.1:13000/](http://127.0.0.1:13000/)
- API 文档：[http://127.0.0.1:13000/docs](http://127.0.0.1:13000/docs)
- 健康检查：[http://127.0.0.1:13000/health](http://127.0.0.1:13000/health)

## 交付文档

- [docs/STARTUP-DEPLOYMENT-RUNBOOK.md](D:/gitwork/xianyu-ai-customer-service/docs/STARTUP-DEPLOYMENT-RUNBOOK.md)
- [docs/WINDOWS-ONE-CLICK-INSTALL.md](D:/gitwork/xianyu-ai-customer-service/docs/WINDOWS-ONE-CLICK-INSTALL.md)
- [docs/HANDOVER-CHECKLIST.md](D:/gitwork/xianyu-ai-customer-service/docs/HANDOVER-CHECKLIST.md)
- [docs/DELIVERY-STRUCTURE.md](D:/gitwork/xianyu-ai-customer-service/docs/DELIVERY-STRUCTURE.md)
- [docs/MONOREPO-MIGRATION.md](D:/gitwork/xianyu-ai-customer-service/docs/MONOREPO-MIGRATION.md)

## 维护原则

- 所有生产代码统一在这个根仓维护，不再拆分独立 Git 仓库。
- `backend/` 和 `mobile-app/` 允许保留各自的 `.gitignore`，但不再保留各自 `.git` 目录。
- `artifacts/` 只放本机构建产物和交付包，默认不提交到 GitHub。
- 客户交付、版本说明、安装手册统一进入 `docs/`。
