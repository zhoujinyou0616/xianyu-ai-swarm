# 项目结构说明

## 1. 核心项目

### `active/xianyu-bridge-v2`

定位：
当前 AI 闲鱼客服主服务。

负责内容：

- 闲鱼账号接入
- WebSocket / MTOP 消息链路
- AI 自动回复
- 议价与商品识别
- 管理后台
- 移动端配对 API

是否继续开发：
是，后续所有核心功能优先在这里继续开发。

### `active/xianyu-companion`

定位：
当前 Android 运营端 / 配套移动端。

负责内容：

- 消息查看
- AI 回复配置
- 账号绑定
- 后台二维码配对

是否继续开发：
是，后续移动端功能在这里继续开发。

## 2. 集成项目

### `integration/xianyu-ai-swarm`

定位：
集成型演示仓。

特点：

- 包含 App、Web、Backend 多套内容
- 有较多联调脚本、说明文件和历史实验内容
- 对当前项目有参考价值，但不是主运行入口

建议：

- 只作为联调、方案对照和脚本参考使用
- 不建议继续把生产主逻辑堆进这个仓库

## 3. 历史项目

### `legacy/xianyu-bridge`

定位：
旧版 bridge。

建议：

- 保留作历史对照
- 不再作为主运行项目

## 4. 参考项目

### `references/XianyuAutoAgent`

定位：
上游参考仓。

用途：

- 协议与实现思路参考
- 提示词和流程参考
- 历史设计来源参考

### `references/_xianyu-ref`

定位：
本地参考镜像。

用途：

- 和 `XianyuAutoAgent` 对照查看
- 快速比对旧实现

## 5. 后续维护建议

后续建议按下面的原则继续使用：

1. 主功能开发只在 `active/xianyu-bridge-v2` 和 `active/xianyu-companion` 进行。
2. `integration/xianyu-ai-swarm` 只保留为集成实验仓，不再承担生产主入口职责。
3. `legacy/` 和 `references/` 默认不改，只在需要对照历史实现时查看。
4. 每次发版时，只需要确认 `active/` 下两个项目是否同步更新。
