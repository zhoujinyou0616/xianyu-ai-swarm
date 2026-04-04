# MEMORY.md - ZeeLin 长期记忆

## 用户偏好
- 用户重视批判性思维，要求"no PUA"式评审
- 用户喜欢快速推进，确认后立即动手
- 用户对 App 体验有要求（不只是命令行/Skill）
- 用户项目偏好：Python + OpenClaw/ZeeLinClaw 生态
- **Bridge**：Python 单进程，WS/mtop 协议连接闲鱼，Pipeline 三轨消息处理（Fast/Negotiation/Deep）
- **AI 大脑**：OpenClaw + Skill（zeelin-xianyu-auto-ops 话术模板 + xianyu-gateway 管理脚本）
- **管理面板**：http://localhost:13000/ 深色主题 SPA（仪表盘/消息/客户/商品/账号/事件 6 页面）
- **数据**：SQLite 6 张表（accounts/products/customers/messages/negotiations/pending_events）
- Bridge venv: `D:\gitwork\xianyu-bridge-v2\venv`
- 启动: `venv\Scripts\python.exe -m xianyu_bridge.main`（workdir: xianyu-bridge-v2）
- 端口: 13000
- .env: `D:\gitwork\xianyu-bridge-v2\.env`
- 管理面板: `http://localhost:13000/`
- Token: bridge_secret from .env
- Provider: dashscope（Volcengine Ark 代理）
- Key: `74378c22-4bf8-4280-9f1a-40c31aee8a30`
- Base URL: `https://ark.cn-beijing.volces.com/api/v3`
- Endpoint: `ep-20260328150119-jm75g`
- 用户: 金富wealthy, user_id: 734100362
- Cookie 通过浏览器登录获取（OpenClaw browser profile: openclaw）
- `document.cookie` 无法获取 httpOnly Cookie（cookie2, sgcookie, x5sec）
- 必须通过 Playwright CDP `context.cookies()` 提取完整 Cookie
- `cookie_extractor.py` 在启动时自动检查并提取
- `has_login` 返回的 cookie2 与浏览器原始不同（不同 session），不能替代
- Bridge 进程: running (session: tender-tidepool)
- WS 连接: ❌ token 获取被风控拦截（RGV587_ERROR::SM）
- HTTP API: ✅ 翽口 13000
- 管理面板: ✅ 深色主题 SPA + 风控恢复引导卡片 + 自动重试(3分钟)
- 风控恢复 SOP: 用户点"恢复连接"→打开浏览器→过验证码→系统自动检测→重试启动; 或等待自动恢复(3分钟轮询)
- `login.token` API 被严格风控，所有路径都被拦截：
- Python aiohttp → RGV587
- Python requests（+完整Chrome headers）→ RGV587
- Playwright page.request → RGV587
- 浏览器 fetch（route.fetch 绕过 baxia）→ RGV587
- 闲鱼 SDK lib.mtop.request → TIMEOUT
- **XianyuAutoAgent 也没有绕过方案**，遇到风控时让用户手动过验证码+更新Cookie
- 非敏感 API（loginuser.get, page.nav）通过浏览器环境可正常调用
- 风控可能是临时的（3月28日 16:49 成功过），等几小时可能恢复
- 已实现浏览器代理路径（browser_mtop.py）用于绕过 Python 级别风控
- 每次有修改代码后，都要进行测试并验证，保证改动功能正常使用，并且不影响其他功能后，才认为任务正确完成

## 项目：闲鱼 AI 客服系统（xianyu-bridge-v2）

### 架构

### 关键路径

### LLM 配置

### 闲鱼账号

### Cookie 提取机制

### 目录结构（2026-03-28 整理后）
```
xianyu-bridge-v2/
  .env / .env.example
  README.md / CLAUDE.md / DESIGN.md
  requirements.txt
  ecosystem.config.js
  data/           — SQLite DB
  logs/           — 运行日志
  static/         — 管理面板 HTML
  tests/          — 集成测试
  xianyu_bridge/  — 核心代码
    main.py       — 入口
    config.py     — 配置
    db.py         — 数据模型
    http_api.py   — REST API + 静态文件
    mtop_client.py — MTOP 协议客户端
    ws_connection.py — WS 连接管理
    account_manager.py — 账号生命周期
    cookie_extractor.py — CDP Cookie 提取
    cookie_guard.py — Cookie 健康检查
    utils.py
    pipeline/     — 消息处理管线
      router.py   — 意图路由（纯正则）
      fast_reply.py — Fast Track（模板+LLM）
      negotiation.py — 议价 Track（阶梯降价+LLM）
      sender.py   — 回复发送（WS + DB 记录）
      memory.py   — 客户画像/商品知识
    llm/          — LLM Provider
      provider.py — 多模型管理
      prompts/    — Prompt 模板
  _archive/       — 旧测试文件和文档
```

### 运行状态（2026-04-04 23:06)
- Bridge 进程: PID 从 Start-Process 启动（持久化，不受 OpenClaw session 管理）
- 账号金富wealthy (734100362) — WS ✅
- HTTP API: ✅ 端口 13000
- 管理面板: ✅
- negotiation_strategy: strict（坚守价格，最低降价 5%）
- LLM 配置修复: 火山引擎 key + 正确 base_url
- 商品数据: 20 个在售商品（fallback 按价格区间分组，避免返回不相关商品）
- Watchdog 自动重连（心跳超时/监听退出时自动重连 WS）
- LLM 失败不再回复 fallback，改为创建 pending event 通知卖家
- WS 消息过滤: 系统消息 + 去重 + 3s 限频
- 路由优先级修复: shipping/price_inquiry/purchase > greeting
- 新增 negotiation 正则: 小刀|刀一下|还能少|再少点
- strict 策略 fallback 模板已加固（不再说"好吧老板就给你吧"）


### 风控问题分析（2026-03-29）
- login.token API 被严格风控，所有路径都拦截（Python/Playwright/浏览器fetch/XHR/SDK）
- XianyuAutoAgent/XianyuAgentPro 也没有绕过方案
- 刷新Cookie ≠ 解除风控（风控基于IP/账号，Cookie更新不影响）
- 风控是临时的（3月28日 16:49 成功过），等几小时自然解除
- baxia 安全盾 hook 了 window.fetch + XHR，page.route()+route.fetch() 可绕过但不注入安全参数
- 非敏感 API（loginuser.get）通过浏览器环境可正常调用

### 经验教训
1. MTOP API 必须包含 httpOnly Cookie（cookie2, sgcookie, x5sec）
2. websockets 库版本敏感：13.1 用 `extra_headers`，16.0 用 `additional_headers`
3. Pipeline sender 必须注入 WS 发送回调，否则只记录 DB 不发消息
4. PowerShell 不支持 `&&`，用 `;` 分隔命令
5. 账号启动失败不应改 DB 状态为 error（保持 active 以便重试）
6. LLM 调用方法名必须统一（generate_fast/generate_deep vs chat）
7. Prompt 模板必须做空列表保护（products 可能为空）
8. 阿里系风控检测请求模式：Python requests 被拦截，只有真实浏览器环境能通过部分API
9. WS /reg 的 did 必须和获取 token 时用的 deviceId 一致
10. 代码生成后必须做集成调试（接口签名不匹配是常见问题）
11. `login.token` API 被单独严格风控——与 `loginuser.get` 等非敏感API不同
12. baxia 安全盾 hook 了 window.fetch，但 page.route()+route.fetch() 可以绕过
13. canvas offsetWidth 在 display:none 切换时为0，需 requestAnimationFrame 延迟
14. XianyuAutoAgent/XianyuAgentPro 面对风控都是让用户手动过验证码，没有自动绕过方案
15. goofish.com/messages 路径不存在(404)，用 goofish.com/ 首页
16. 风控是服务端级别判断，等自然解除是最可靠方案; 自动重试(3分钟)可减少人工干预
17. HTML div 嵌套错误（多余 card 标签）导致后续所有页面被嵌套在 page-accounts 里无法显示
18. JS 重复函数定义导致整个 script 解析失败，所有按钮不工作
19. start_all 不能阻塞 HTTP API 启动——先用 create_task 异步启动账号
20. 前端恢复流程要分步：先刷新Cookie → 显示"重试连接"按钮 → 用户点重试（不要一步到位）
21. 全局变量 _riskAccountId 解决按钮没传 accountId 的问题
22. 永远不要用 write 重写整个大文件——用精确 edit 逐个修改
23. 修改大文件前先确认 git 有追踪——`git checkout HEAD -- file` 可恢复
24. node -e "new Function(js)" 可快速验证 JS 语法（从 HTML 提取 script 内容）
25. 闲鱼 WS 消息含系统消息（方括号包裹），必须过滤防循环
26. 路由正则优先级：shipping/price_inquiry > greeting，否则"老板包邮吗"被误判
27. 商品 fallback 不能返回不相关商品——LLM 以第一个商品为主营
28. fallback 模板不能说"好吧就给你吧"——太软会被买家压价
29. Start-Process -WindowStyle Hidden 持久化后台进程，不受 exec session 管理
30. LLM 401 可能是 base_url 指向了错误 provider，不只检查 key
