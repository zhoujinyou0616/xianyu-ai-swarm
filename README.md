# 咸鱼 AI 客服交付工作区

这个主目录现在只保留客户交付所需的有效项目、产物和文档，结构已经按商业化交付标准收口。

## 目录

```text
xianyu-ai-customer-service/
├── backend/           # 闲鱼 AI 客服后端 + 管理后台
├── mobile-app/        # Android 运营 APP
├── artifacts/         # 已构建产物
├── docs/              # 交付文档
└── scripts/           # 统一启动脚本
```

## 交付范围

- `backend`
  闲鱼账号接入、消息同步、AI 自动回复、议价策略、管理后台和 REST API。
- `mobile-app`
  运营侧 Android APP，包含消息、AI 回复配置、账号绑定和后台二维码关联。
- `artifacts/xianyu-companion-debug.apk`
  当前可安装测试包。

历史参考仓、旧版桥接服务和集成实验仓已经从主目录移出，不再和交付项目混放。

## 快速使用

启动后端：

```powershell
.\scripts\start-backend.ps1
```

默认访问地址：

- 管理后台: `http://127.0.0.1:13000/`
- API 文档: `http://127.0.0.1:13000/docs`

APP 安装包：

- `artifacts/xianyu-companion-debug.apk`
- `artifacts/windows-service/XianyuAICustomerService-Installer.exe`
- `artifacts/windows-service/XianyuAICustomerService-Package.zip`

## 文档

- `docs/DELIVERY-STRUCTURE.md`
- `docs/HANDOVER-CHECKLIST.md`
- `docs/STARTUP-DEPLOYMENT-RUNBOOK.md`
- `docs/WINDOWS-ONE-CLICK-INSTALL.md`

## 维护原则

- 主业务开发只在 `backend` 和 `mobile-app` 中进行。
- 主目录不再保留历史归档、参考仓、一次性脚本和验证截图。
- 所有新增交付物都应优先放入 `docs` 或 `artifacts`，避免污染业务仓库根目录。
