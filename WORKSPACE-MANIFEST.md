# 工作区仓库清单

## 当前主目录

- 根目录：`D:\gitwork\xianyu-ai-customer-service`

## 子仓库状态

| 分类 | 路径 | 角色 | 分支 | 提交 | 状态 |
|---|---|---|---|---|---|
| active | `active/xianyu-bridge-v2` | 当前主后端与管理后台 | `master` | `448ec8c` | clean |
| active | `active/xianyu-companion` | 当前 Android APP | `master` | `e5cccce` | clean |
| integration | `integration/xianyu-ai-swarm` | 集成/演示仓 | `main` | `3965035` | clean |
| legacy | `legacy/xianyu-bridge` | 旧版 bridge | `master` | `ffc700e` | clean |
| references | `references/XianyuAutoAgent` | 上游参考仓 | `main` | `03b6963` | clean |
| references | `references/_xianyu-ref` | 本地参考镜像 | `main` | `03b6963` | clean |

## 说明

### `integration/xianyu-ai-swarm` 当前定位

这个仓库已经补做了本地快照提交，当前工作区是干净的。

需要注意的是，它依然属于集成/演示仓，而不是当前生产主入口：

- 里面保留了联调脚本
- 保留了历史工作笔记
- 保留了多套 App / Web / Backend 组合结构

所以它适合作为参考和联调，不适合作为后续生产主开发入口

## 推荐的直接使用入口

- 后端与管理后台：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-bridge-v2`
- Android APP：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-companion`
- APK：
  `D:\gitwork\xianyu-ai-customer-service\artifacts\xianyu-companion-debug.apk`
