# OpenZiti 真机联调检查清单

这份清单用于现场验证 Windows 后台和 Android 客服端在 OpenZiti 模式下的完整配对链路，重点覆盖：

- 后台生成二维码
- 手机扫码绑定
- 首次注册与首次连通
- 断线重连
- `https://` intercept 的 TLS 通路

## 0. 执行前准备

- 后台使用当前改造后的代码启动，管理面板可正常打开。
- Android 安装包使用当前构建产物：
  `mobile-app/app/build/outputs/apk/debug/app-debug.apk`
- `.env` 至少配置以下项目：

```env
XIANYU_OPENZITI_ENABLED=true
XIANYU_OPENZITI_SERVICE_NAME=xianyu-bridge-service
XIANYU_OPENZITI_IDENTITY_PATH=./config/openziti/server.identity.json
XIANYU_OPENZITI_BIND_HOST=127.0.0.1
XIANYU_OPENZITI_BIND_PORT=13090
XIANYU_OPENZITI_INTERCEPT_SCHEME=https
XIANYU_OPENZITI_INTERCEPT_HOST=xianyu-bridge.ziti
XIANYU_OPENZITI_INTERCEPT_PORT=13000
XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH=./config/openziti/mobile-jwts
```

- 如果要连续测多台手机，`XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH` 推荐指向 JWT 目录，而不是单个文件。
- 真机联调建议准备两种网络：
  一台手机走蜂窝网络，一台电脑走办公网或家庭宽带。这样能真实覆盖“不同网络”场景。

## 1. 联调入口

后台入口：

- 打开管理面板“账号管理”页。
- 找到“移动端关联”卡片。
- 重点按钮和区域：
  - `刷新地址`
  - `生成二维码`
  - `手机访问地址（支持公网 / 局域网）`
  - `移动端关联` 下方状态框
  - `已关联设备`

手机入口：

- 打开 APP 的“账号”页。
- 点击“扫描后台二维码”。
- 首次安装时允许相机权限。

## 2. 场景一：后台生成二维码

操作步骤：

1. 点击后台“刷新地址”。
2. 观察“移动端关联”里的提示文案和候选地址。
3. 确认输入框默认值优先落到 OpenZiti 地址，例如 `https://xianyu-bridge.ziti:13000` 或 `https://xianyu-bridge.ziti`。
4. 点击“生成二维码”。

通过标准：

- 状态提示出现“当前二维码使用的是 OpenZiti 地址，APP 会按内置零信任通道连接”。
- 二维码成功渲染，不出现“二维码不可用”。
- `/api/mobile/pairing/meta` 返回：
  - `openziti_ready = true`
  - `openziti_bootstrap_ready = true`
  - `recommended_network_mode = "openziti"`
- `/api/mobile/pairing-sessions` 返回：
  - `transport_mode = "openziti"`
  - `bridge_url` 为 OpenZiti intercept 地址

失败时先看：

- 后台提示“服务端 OpenZiti 已启用，但还没给移动端准备 bootstrap 文件”
  说明缺少 `XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH` 或 `XIANYU_OPENZITI_MOBILE_IDENTITY_PATH`
- 返回 `OpenZiti listener is not active`
  说明服务端配置了 OpenZiti，但监听器没有真正启动
- 返回 `OpenZiti mobile bootstrap is unavailable`
  说明 JWT 已经用完，或者单个 JWT 已被消费

## 3. 场景二：手机扫码绑定

操作步骤：

1. 在 APP 账号页点击“扫描后台二维码”。
2. 扫描后台刚生成的二维码。
3. 等待后台“移动端关联”状态自动刷新。

通过标准：

- APP 不出现“二维码中的后台地址不是手机可访问的局域网地址”。
- APP 成功进入已绑定状态。
- 后台轮询接口 `/api/mobile/pairing-sessions/{session_id}` 最终变成 `claimed`。
- “已关联设备”表格中出现新设备记录。

失败时先看：

- 如果 APP 立刻报地址不可访问：
  二维码里仍然是 `127.0.0.1`、`localhost`、`0.0.0.0` 或错误的内网地址
- 如果后台显示 `Invalid pairing token`：
  二维码过期或被重复使用
- 如果后台 session 一直停在 `pending`：
  优先检查手机网络、OpenZiti 控制器连通性、以及 APP 端日志

## 4. 场景三：首次注册与首次连通

这个场景验证的是“扫码成功后，APP 真的把 OpenZiti 身份注册下来，并开始用它访问后台”，不是只测到扫码入库。

操作步骤：

1. 保持手机绑定成功。
2. 在 APP 里执行一次主动刷新。
3. 打开账号列表，确认能拉到后台账号和连接状态。
4. 查看后台“已关联设备”是否保持在线。

通过标准：

- APP 可以成功请求健康检查、账号列表、会话数据。
- Android logcat 出现以下关键日志之一：
  - `OpenZiti transport ready for ...`
  - `OpenZiti HTTPS intercept enabled for ...`
  - `OpenZiti identity enrolled as ...`
- 如果使用 Enrollment JWT：
  首次扫码成功后，该 JWT 不应再被重复用于下一次新设备配对。

失败时先看：

- 扫码成功但账号页刷新失败：
  优先怀疑 OpenZiti 通道已建但接口访问失败
- 如果只在 `https://` intercept 下失败、`http://` intercept 下成功：
  重点看 APP 端 TLS 日志和 OpenZiti SSL socket factory 是否实际启用

## 5. 场景四：断线重连

这个场景验证“手机已经拿到并保存身份”之后，后续重连不再依赖二维码，也不再消耗新的 bootstrap 材料。

建议按下面顺序测：

1. 手机已成功绑定并看到账号列表。
2. 切断手机网络 30 秒，再恢复。
3. 或者重启后台服务，再恢复管理后台。
4. 回到 APP 账号页，点击刷新。

通过标准：

- APP 不需要重新扫码。
- APP 恢复后仍能读取后台健康状态和账号列表。
- 后台“已关联设备”里仍是同一个设备记录，不会新增重复设备。
- 这次重连不会再消耗新的 Enrollment JWT。

补充检查：

- 如果后台重启后 APP 一直离线：
  先检查服务端 OpenZiti listener 是否重新启动成功
- 如果同一台手机每次重连都要求重新扫码：
  说明移动端没有正确持久化身份，优先检查本地存储和配对回写流程

## 6. 场景五：HTTPS Intercept 专项验证

这个场景专门覆盖 `https://` intercept，避免出现“扫码能成功，但 TLS 通路实际上不可用”的假阳性。

前置条件：

- `XIANYU_OPENZITI_INTERCEPT_SCHEME=https`
- 后台生成的二维码里 `base_url` 为 `https://...`

操作步骤：

1. 重新生成一张新的 OpenZiti 二维码。
2. 用尚未绑定的新手机扫码，完成首次注册。
3. 绑定后立刻在 APP 中刷新账号页和消息页。
4. 再切换一次手机网络后重试刷新。

通过标准：

- 扫码成功。
- 绑定后的接口请求也成功，不只是 claim 成功。
- APP 日志里能看到 `OpenZiti HTTPS intercept enabled for ...`。
- 后台设备保持在线，消息和账号数据可正常拉取。

失败判定：

- 如果 claim 成功，但 claim 之后所有 API 调用都失败：
  基本可以直接怀疑 HTTPS intercept 的 TLS 接入有问题
- 如果后台仍生成 `http://` 地址：
  先检查 `.env` 中的 `XIANYU_OPENZITI_INTERCEPT_SCHEME`

## 7. 现场排障顺序

建议按这个顺序查，最快：

1. 后台“刷新地址”后，是否明确提示 OpenZiti 已就绪。
2. `/api/mobile/pairing/meta` 的 `openziti_ready` 和 `openziti_bootstrap_ready` 是否都为 `true`。
3. 新生成的 pairing session 是否为 `transport_mode = "openziti"`。
4. APP 扫码后，pairing session 是否从 `pending` 进入 `claimed`。
5. APP 是否输出 `OpenZiti transport ready` 或 `OpenZiti HTTPS intercept enabled`。
6. 绑定后普通 API 是否能正常刷新。

## 8. 建议记录表

| 场景 | 结果 | 备注 |
| --- | --- | --- |
| 后台生成 OpenZiti 二维码 | 待填写 | |
| 手机扫码绑定 | 待填写 | |
| 首次注册成功 | 待填写 | |
| 首次接口访问成功 | 待填写 | |
| 断线后自动恢复 | 待填写 | |
| 后台重启后重连成功 | 待填写 | |
| HTTPS intercept 成功 | 待填写 | |

## 9. 当前代码基线

这份清单对应的代码基线已经完成以下验证：

- 后端移动端配对测试通过
- Android `:app:compileDebugKotlin` 通过
- Android `:app:assembleDebug` 通过

因此真机联调时，优先关注的是：

- OpenZiti 控制面和服务端 identity 是否真实可用
- 二维码里的 OpenZiti bootstrap 是否充足
- 现场网络条件是否真的跨网
