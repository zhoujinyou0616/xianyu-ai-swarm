# 交付检查清单

## 后端交付

- 已保留 `backend/.env.example`
- 已保留 `backend/requirements.txt`
- 已保留 `backend/tests/`
- 已保留管理后台静态资源和 API 入口

## APP 交付

- 已保留 `mobile-app/` 完整源码
- 已集中输出 APK 到 `artifacts/`
- 已保留 `mobile-app/README.md` 和 `mobile-app/ARCHITECTURE.md`

## 目录规范

- 主目录只保留有效交付内容
- 历史参考项目不再混放在主目录
- 临时截图、测试日志和一次性脚本不应重新提交到主目录

## 交付前建议复核

- 后端 `.env` 是否替换为客户环境参数
- 闲鱼主账号是否重新登录并处于 `connected=true`
- 管理后台地址和二维码配对是否在客户网络环境可访问
- APP 安装包版本号是否与本次交付一致
