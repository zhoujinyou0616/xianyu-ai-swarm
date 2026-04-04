# xianyu-bridge-v2 - 架构决策记录

---

## D1: WS/mtop 协议而非浏览器自动化

- 日期: 2026-03-28
- 决策: 使用闲鱼私有 WS 协议 + mtop HTTP API
- 理由:
  - AccessibilityService 在国产 ROM 上不可靠（会被杀、 WS 协议不稳定)
  - WS/mtop 协议已在旧项目中验证可用
  - 不依赖浏览器，不依赖屏幕亮着，  - 可 7x24 运行
- 考虑过: 浏览器自动化（zeelin-xianyu-auto-ops Skill 的方式）
- 替代方案: 无

## D2: SQLite 而不是 Redis/ChromaDB

- 日期: 2026-03-28
- 决策: 使用 SQLite 作为唯一数据存储
- 理由:
  - 鸸部署简单，单文件，无需额外服务
  - 数据量小，单账号场景足够
- 考虑过: Redis（需要服务）、 ChromaDB（向量搜索需要）
- 替代方案: 无

## D3: 单进程而非微服务

- 日期: 2026-03-28
- 决策: 单进程 Python，不拆微服务
- 理由:
  - 闲鱼消息量不大，单进程足够
  - 减少运维复杂度
  - 方便 PM2 管理
- 考虑过: 微服务架构（需 Docker/K8s）
- 替代方案: 无

## D4: qwen-flash + qwen-plus 双LLM

- 日期: 2026-03-28
- 决策: Fast Track 用 qwen-flash，Negotiation Track 用 qwen-plus
- 理由:
  - Fast Track 黱求速度（<1s），qwen-flash 延迟低
  - Negotiation Track 需要更高质量推理，- 考虑过: 全用 qwen-plus（成本高、速度慢）
- 替代方案: 无
