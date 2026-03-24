# 闲鱼网关接入协议

## 1. 目标

这份协议定义了当前项目的第一阶段真实闲鱼接入方式：

- Android 端永远只调用我们自己的 FastAPI API
- 闲鱼协议细节全部下沉到独立 sidecar：`xianyu-gateway`
- 浏览器工作流和运营打法不直接跑在手机端，而是沉淀成后端 skillpack

## 2. 架构边界

```text
Android APK
  -> FastAPI API
  -> Redis
  -> xianyu-gateway
  -> Goofish mtop / WebSocket
```

补充约束：

- `xianyu-gateway` 只负责登录态、实时通道、同步和发送
- 主 API 负责账号、配置、模板、AI 编排、消息落库
- “赚钱的虾” skillpack 负责成交打法、经营 Copilot 和浏览器 SOP

## 3. 登录态协议

### 推荐输入

商家在电脑浏览器登录闲鱼后，把完整 Cookie 粘贴到手机端账号页，再由主 API 保存到商家自己的服务器。

### 存储规则

- Cookie 只存商家自有服务器
- 服务端使用 `Fernet` 对 Cookie 做加密存储
- 主 API 和 `xianyu-gateway` 共享同一份商家数据目录

### 运行规则

- 主 API 优先读取数据库中的绑定信息
- 如果 `xianyu-gateway` 内存态丢失，主 API 会自动用已保存 Cookie 重连
- 手机端只展示连接状态，不直接处理协议细节

## 4. 网关内部接口

`xianyu-gateway` 只暴露内部接口，默认运行在容器内 `13003`：

- `POST /internal/connect`
- `GET /internal/status/{account_id}`
- `POST /internal/sync/{account_id}`
- `POST /internal/send/{account_id}`
- `POST /internal/live/{account_id}/start`
- `POST /internal/live/{account_id}/stop`

调用要求：

- 必须携带 `X-Gateway-Token`
- 只允许主 API 在内网调用

## 5. 主 API 对手机端暴露的能力

当前已经接入这些接口：

- `PUT /api/v1/accounts/binding`
- `POST /api/v1/accounts/binding/connect`
- `GET /api/v1/accounts/binding/status`
- `POST /api/v1/accounts/binding/live/start`
- `POST /api/v1/accounts/binding/live/stop`
- `POST /api/v1/accounts/binding/sync`
- `POST /api/v1/messages/send`
- `POST /api/v1/messages/send-real`
- `GET /api/v1/messages/live/status`

## 6. skillpack 协议

为保留产品卖点，这一版把外部浏览器运营 skill 的内容沉淀成后端 skillpack：

- 路径：`backend/skillpacks/profit_shrimp/`
- 回复打法：`reply-playbook.md`
- 经营打法：`copilot-playbook.md`
- 浏览器 SOP：`browser-sop.md`

当前接入方式：

- AI 回复生成会读取 `reply-playbook.md`
- 商家 Copilot 会读取 `copilot-playbook.md`
- 浏览器 SOP 先作为文档资产保留，后续给 browser worker 使用

## 7. 当前已完成边界

- 真实 Cookie 校验
- 最近会话同步
- WebSocket 实时通道建连
- 真实发送入口
- 服务重启后的自动重连
- 手机端实时状态展示
- “赚钱的虾” skillpack 对 LLM 提示生效

## 8. 当前未完成边界

- 闲鱼官方授权登录
- 账号密码登录 / 扫码登录
- 浏览器 worker 的真实自动化执行
- 更完整的消息流解析和平台风控处理

## 9. 商业化约束

这套协议当前仍属于“商家自托管试点版”：

- 适合验证功能和交付流程
- 不等于已经拿到平台官方授权
- 对外售卖前仍需进一步处理平台合规和数据合规问题
