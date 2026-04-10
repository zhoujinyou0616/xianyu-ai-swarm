# AI 闲鱼客服工作区

这个主目录用于统一管理当前和 AI 闲鱼客服项目有关的代码仓库，方便后续直接定位、启动和维护。

## 当前结论

和当前 AI 闲鱼客服项目有关的目录如下：

- `active/xianyu-bridge-v2`
  当前主项目，负责闲鱼账号接入、消息处理、AI 自动回复、管理后台和 REST API。
- `active/xianyu-companion`
  当前 Android 运营 APP 项目，和管理后台配套使用。
- `integration/xianyu-ai-swarm`
  集成/演示仓，包含 App、Web、Backend 和若干联调脚本，和当前项目有关，但不是生产主入口。
- `legacy/xianyu-bridge`
  旧版 bridge，历史价值大于运行价值。
- `references/XianyuAutoAgent`
  上游参考项目，主要用于协议、提示词和实现思路参考。
- `references/_xianyu-ref`
  本地参考镜像，和 `XianyuAutoAgent` 基本同类，保留作对照参考。

不直接属于当前 AI 闲鱼客服项目的目录，比如 `tools/`、`tmp/`、`data/`、`JSReverser-MCP/`、`venv/`，继续留在 `D:\gitwork` 根目录，没有纳入这个主目录。

## 新目录结构

```text
xianyu-ai-customer-service/
├─ active/
│  ├─ xianyu-bridge-v2
│  └─ xianyu-companion
├─ integration/
│  └─ xianyu-ai-swarm
├─ legacy/
│  └─ xianyu-bridge
├─ references/
│  ├─ XianyuAutoAgent
│  └─ _xianyu-ref
└─ artifacts/
   └─ xianyu-companion-debug.apk
```

## 推荐使用方式

日常开发和测试只需要关注这两个目录：

- 后端与管理后台：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-bridge-v2`
- Android APP：
  `D:\gitwork\xianyu-ai-customer-service\active\xianyu-companion`

如果你要启动管理后台，进入 `active/xianyu-bridge-v2` 后运行：

```powershell
venv\Scripts\python.exe -m xianyu_bridge.main
```

启动后默认访问地址：

- 管理后台：`http://127.0.0.1:13000/`
- API 文档：`http://127.0.0.1:13000/docs`

如果你要安装 Android 测试包，优先看：

- `artifacts/xianyu-companion-debug.apk`
- 或 `active/xianyu-companion/dist/`

## Git 说明

这个主目录本身是一个“工作区说明仓库”，主要记录目录组织和仓库清单。

真正的业务代码仍然分别保存在各自子仓库里：

- `active/xianyu-bridge-v2`
- `active/xianyu-companion`
- `integration/xianyu-ai-swarm`
- `legacy/xianyu-bridge`
- `references/XianyuAutoAgent`
- `references/_xianyu-ref`

详细仓库状态和当前提交点见：

- [WORKSPACE-MANIFEST.md](./WORKSPACE-MANIFEST.md)
- [PROJECT-STRUCTURE.md](./PROJECT-STRUCTURE.md)
