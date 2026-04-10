# 交付结构说明

## 后端

`backend/` 是当前唯一的服务端主项目，包含：

- 闲鱼账号连接与会话同步
- AI 自动回复和议价控制
- 管理后台
- 移动端配对接口
- 回归测试

后端仓库内部只保留运行、测试和维护所需文件，不再混放归档设计稿、一次性调试脚本和历史计划文件。

## 移动端

`mobile-app/` 是当前唯一保留的 Android 运营 APP 项目，包含：

- 消息列表与聊天详情
- AI 回复配置
- 账号与连接状态
- 后台二维码绑定

APP 仓库以现有可用功能为主，不再在根目录保留内部设计稿和本地构建垃圾文件。

## 产物

`artifacts/` 用于集中存放可交付产物，当前主要产物为：

- `xianyu-companion-debug.apk`

后续如需增加 release 包、部署压缩包或客户手册，也统一放在这里或 `docs/` 中。

## 启动入口

- 后端启动脚本：`scripts/start-backend.ps1`
- 后端源码入口：`backend/xianyu_bridge/main.py`
- APP 源码入口：`mobile-app/app/src/main/java/com/zeelin/xianyu/MainActivity.kt`
