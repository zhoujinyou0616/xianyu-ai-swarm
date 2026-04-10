# 工作区仓库清单

## 当前主目录

- 根目录：`D:\gitwork\xianyu-ai-customer-service`

## 子仓库状态

| 分类 | 路径 | 角色 | 分支 | 提交 | 状态 |
|---|---|---|---|---|---|
| active | `active/xianyu-bridge-v2` | 当前主后端与管理后台 | `master` | `448ec8c` | clean |
| active | `active/xianyu-companion` | 当前 Android APP | `master` | `e5cccce` | clean |
| integration | `integration/xianyu-ai-swarm` | 集成/演示仓 | `main` | `35cea37` | dirty |
| legacy | `legacy/xianyu-bridge` | 旧版 bridge | `master` | `ffc700e` | clean |
| references | `references/XianyuAutoAgent` | 上游参考仓 | `main` | `03b6963` | clean |
| references | `references/_xianyu-ref` | 本地参考镜像 | `main` | `03b6963` | clean |

## 说明

### `integration/xianyu-ai-swarm` 当前为何标记为 `dirty`

这个仓库现在包含以下未整理内容：

- 本地联调脚本改动
- `tmp/` 目录下的临时检查脚本
- 未提交的工作笔记和辅助脚本

这部分内容不影响当前 AI 闲鱼客服主项目运行，但也不适合直接当作正式生产代码继续堆叠。

## 推荐的直接使用入口

- 后端与管理后台：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-bridge-v2`
- Android APP：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-companion`
- APK：
  `D:\gitwork\xianyu-ai-customer-service\artifacts\xianyu-companion-debug.apk`
