# 当前项目 OpenZiti 现状与后续工作

本文档说明当前项目在“手机和电脑跨网络连接”这个场景下，已经做到什么程度、还缺什么、以及后续需要继续推进的事项。

## 1. 当前结论

### 1.1 现在是否已经支持手机和电脑跨网络连接

结论：

- 支持，但这是“条件成立后的支持”，不是“拿当前安装包直接零部署可用”。
- 当前代码已经把 OpenZiti 接入到了 Windows 后端和 Android APP 两端。
- 当 OpenZiti 网络本身已经准备好，且后台拿到了服务端 identity、移动端 enrollment JWT 或移动端 identity 时，手机和电脑可以不在同一个局域网，通过 OpenZiti 建立连接。

换句话说，当前项目已经完成的是：

- 业务项目内部已经支持 OpenZiti 接入逻辑
- 后台能生成带 OpenZiti bootstrap 的二维码
- APP 能扫码后注册/加载 OpenZiti identity
- APP 后续重连可以继续走 OpenZiti

但当前项目还没有完成的是：

- 自动帮你搭建一整套 OpenZiti 公网控制面
- 自动签发服务端 identity 和移动端 enrollment JWT
- 安装包内一键初始化 OpenZiti 网络

所以现在的真实状态应该表述为：

- “项目代码层已经支持跨网络连接”
- “交付层还依赖一套外部 OpenZiti 基础设施”

### 1.2 当前是否已经支持 HTTPS 的 OpenZiti intercept

结论：

- 支持。
- Android 客户端已经在 `https://` intercept 场景下接入了 Ziti 的 SSL socket factory 和 trust manager。
- 当前项目代码已覆盖 `http://` 和 `https://` 两种 OpenZiti intercept 地址。

### 1.3 现在是否已经做到‘只装本项目后台和 APP，就能跨网’

结论：

- 还没有做到。
- 当前版本“不需要在 Windows 后台机器和 Android 手机上再额外安装独立的 OpenZiti 客户端软件”，因为 SDK 已经内嵌进项目。
- 但是仍然需要一套 OpenZiti 网络基础设施，通常部署在公网可访问的服务器上，供当前项目接入。

## 2. 当前代码里已经完成的能力

### 2.1 后端侧

已完成：

- 后端支持读取 OpenZiti 相关配置：
  - `XIANYU_OPENZITI_ENABLED`
  - `XIANYU_OPENZITI_SERVICE_NAME`
  - `XIANYU_OPENZITI_IDENTITY_PATH`
  - `XIANYU_OPENZITI_INTERCEPT_SCHEME`
  - `XIANYU_OPENZITI_INTERCEPT_HOST`
  - `XIANYU_OPENZITI_INTERCEPT_PORT`
  - `XIANYU_OPENZITI_MOBILE_ENROLLMENT_JWT_PATH`
  - `XIANYU_OPENZITI_MOBILE_IDENTITY_PATH`
- 后端启动时会尝试加载 OpenZiti Python SDK 并挂起 hosted listener。
- 管理后台会根据运行状态推荐 OpenZiti 地址生成二维码。
- 二维码配对接口会把 OpenZiti bootstrap 信息打进 payload。
- 移动端 enrollment JWT 已改成“按会话预留、一次性消费”，避免重复复用同一个 JWT。
- 当 OpenZiti listener 没有真实启动成功时，后台不会再错误地对外宣称“可以走 OpenZiti”。

### 2.2 Android APP 侧

已完成：

- APP 已内置 OpenZiti Android/JVM SDK。
- APP 扫码后可以识别 `transport_mode=openziti` 的配对 payload。
- APP 支持两种 bootstrap：
  - enrollment JWT
  - pre-enrolled identity
- APP 能把注册后的 identity 持久化保存，用于后续重连。
- APP 重新启动、网络切换后的请求可以继续复用已保存 identity。
- `https://` intercept 已接上 Ziti TLS 通路。

### 2.3 打包与交付侧

已完成：

- Windows 后端打包配置已经把 Python `openziti` 模块一并纳入。
- Android 构建已经可以成功产出安装包。

当前意味着：

- 用户侧的 Windows 后台和 Android APP 本身，不需要再单独安装 OpenZiti 客户端程序。
- 但 OpenZiti 控制面仍然不是这个项目自动搭建的。

## 3. 你在远程公网服务器上还需要部署什么

如果你要真正使用当前项目的 OpenZiti 跨网络模式，远程公网服务器上仍然需要一套 OpenZiti 基础设施。

最低建议：

- OpenZiti Controller
- 至少一台对公网可达的 OpenZiti Router / Edge Router

建议一起准备：

- OpenZiti 管理入口
  - 可选 Web Console / ZAC
  - 或者使用 `ziti` CLI 做配置和发证

你最终至少要能完成这些动作：

- 创建 OpenZiti 网络
- 创建当前项目用的 service
- 给 Windows 后端签发一个 service hosting identity
- 给手机端准备 enrollment JWT 池，或者预注册好的 mobile identity
- 配置服务策略，让手机 identity 可以访问这条服务

### 3.1 什么是“当前项目不需要额外安装的”

不需要额外安装的，是这些终端：

- Windows 后端运行机器
- Android 手机

因为：

- 后端已经内嵌 Python OpenZiti SDK
- APP 已经内嵌 Android OpenZiti SDK

### 3.2 什么是“当前项目之外仍然必须存在的”

仍然必须存在的，是 OpenZiti 网络本身：

- Controller
- Router / Edge Router
- identities / enrollment JWT 的签发与管理

这部分目前不在本项目安装包里自动提供。

## 4. 如果你现在就要上线，真实可行的方案是什么

### 方案 A：继续用当前项目 + 自建 OpenZiti 网络

适合：

- 你接受多部署一台公网 Linux 服务器
- 你接受单独维护 OpenZiti 控制面

优点：

- 终端用户不需要额外装隧道软件
- 技术方向和你当前代码完全一致
- 后续可继续做成产品能力

缺点：

- 首次部署复杂度比“单纯公网域名反代”高
- 还需要维护 OpenZiti 的 controller / router / identity 生命周期

### 方案 B：不用 OpenZiti，走普通公网入口

适合：

- 你只想尽快先打通“跨网访问”
- 你能接受后端暴露在公网入口之后再做常规安全加固

优点：

- 上线快
- 部署简单

缺点：

- 不是零信任网络
- 安全模型与 OpenZiti 不同

### 方案 C：OpenZiti 做第二阶段

适合：

- 当前先解决业务上线
- 后续再把 OpenZiti 产品化

建议做法：

1. 第一阶段先用公网入口让项目先跑起来
2. 第二阶段补齐 OpenZiti 控制面部署与安装包集成
3. 第三阶段做成真正“一键交付”

## 5. 当前项目距离‘产品化交付’还差什么

这里的“产品化交付”指的是：

- 客户拿到你的后台安装包和 APP 安装包后
- 不需要懂 OpenZiti
- 通过简单配置就能跨网络用起来

当前还差的核心工作如下。

### 5.1 P0：OpenZiti 控制面部署方案

必须补齐：

- 明确是“自建 OpenZiti”还是“托管 OpenZiti”
- 明确公网服务器的安装拓扑
- 明确 controller 和 router 的部署脚本

至少要产出：

- 一份公网服务器部署文档
- 一套可重复执行的安装脚本
- 一套初始化 service / identity / policy 的脚本

### 5.2 P0：identity 与 enrollment JWT 发放流程

必须补齐：

- 服务端 identity 如何生成、如何更新
- 手机 enrollment JWT 如何批量生成
- JWT 用完后如何补充
- identity 如何吊销

当前代码已经能消费这些材料，但还没有自动生成和补货能力。

### 5.3 P1：安装包配置体验

建议补齐：

- Windows 安装器里增加 OpenZiti 配置导入页
- 支持导入：
  - server identity
  - mobile JWT 目录
  - service 名称
  - intercept host / scheme / port
- 安装后自动做一次 OpenZiti 健康检查

### 5.4 P1：后台可视化运维状态

建议补齐：

- 后台 UI 显示：
  - OpenZiti listener 是否已启动
  - 当前 service 名称
  - 当前 intercept 地址
  - 剩余 JWT 数量
  - 最近一次 bootstrap 消耗时间
  - 最近一次 listener 启动失败原因

这能大幅降低现场排障成本。

### 5.5 P1：真正的一轮跨网验收

必须做：

- 电脑在宽带网络
- 手机在蜂窝网络
- 完整执行一次：
  - 后台生成二维码
  - 手机扫码
  - 首次注册
  - 拉取账号列表
  - 拉取消息
  - 断网重连
  - 后台重启后重连
  - `https://` intercept 验证

### 5.6 P2：部署自动化

建议补齐：

- Docker Compose 或 Ansible 脚本
- 一键部署 controller / router / console
- 一键初始化 service / identity / JWT 池

这一步做好之后，项目才真正接近“可复制交付”。

## 6. 当前建议的推进顺序

如果你想尽快落地，我建议按这个顺序推进。

### 第一阶段：先验证可用性

目标：

- 证明当前业务代码已经能通过 OpenZiti 真正跨网

你要做：

1. 准备一台公网 Linux 服务器
2. 部署 OpenZiti controller 和 public router
3. 为本项目生成：
   - 后端 service identity
   - 手机 enrollment JWT 池
4. 把这些文件接进当前项目 `.env`
5. 做一轮真机联调

### 第二阶段：再补交付能力

目标：

- 不让客户自己理解 OpenZiti 细节

你要做：

1. 补安装器中的 OpenZiti 配置向导
2. 补后台状态页
3. 补 JWT 池管理
4. 补部署脚本

### 第三阶段：做成一键产品能力

目标：

- 客户拿到安装包就能部署

你要做：

1. 把公网控制面部署流程标准化
2. 把 identity / JWT 发放自动化
3. 把 OpenZiti 状态诊断做进后台
4. 形成交付手册和运维手册

## 7. 当前项目最准确的一句话总结

当前项目已经完成了“业务系统对 OpenZiti 的接入改造”，但还没有完成“OpenZiti 基础设施的一键交付与自动化运维”。

因此：

- 从代码能力上说，跨网络连接已经支持
- 从产品交付上说，仍然需要你额外准备 OpenZiti 公网控制面

## 8. 当前建议你立刻做的三件事

1. 先决定 OpenZiti 网络是自建还是托管。
2. 准备一台公网 Linux 服务器，先把 controller 和 public router 跑起来。
3. 用当前项目做一次真实跨网验收，确认从二维码到重连全链路没问题。

## 9. 官方参考入口

如果你接下来要自建 OpenZiti 网络，建议直接从官方文档开始：

- OpenZiti hosted network quickstart:
  https://openziti.io/docs/learn/quickstarts/network/hosted/
- OpenZiti quickstart walkthrough:
  https://openziti.io/docs/learn/quickstarts/network/help/quickstart-walkthrough
- Ziti Admin Console:
  https://openziti.io/docs/learn/quickstarts/zac/

从这些文档可以直接确认：

- 自建 OpenZiti 网络至少会涉及 controller 与 router
- 可选加上 console 作为管理入口
- 还需要 identities、router enrollment、service/policy 配置
