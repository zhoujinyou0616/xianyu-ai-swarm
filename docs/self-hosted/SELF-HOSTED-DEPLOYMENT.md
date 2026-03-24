# 闲鱼 AI 客服系统自托管方案

## 1. 目标

面向商家交付一套可独立部署的版本：

- 商家自行将系统安装到自己的 Linux 服务器
- 业务数据、AI 配置、消息模板、商家账号全部保存在商家自己的服务器
- 商家主要通过 Android 手机端连接自己的服务实例
- 平台方只交付软件包，不托管商家业务数据

## 2. 方案选择

本期采用 `Docker Compose 单机自托管`，不采用 Kubernetes，也不要求商家自行配置 systemd + Nginx。

当前推荐模式已经切成：

- `手机端优先`
- `Android APK 为主交付`
- `商家服务器只部署 API + Redis + xianyu-gateway`
- `Web 端保留为可选能力，不作为主路径`

### 选型理由

- 对中小商家来说，安装门槛最低
- 交付和售后成本可控
- 适合单店/单租户部署
- 数据天然隔离，每个商家一台服务器一套数据目录

## 3. 运行架构

### 服务组成

#### 推荐最小版

1. `api`
   - FastAPI
   - 提供业务 API、认证、配置、模板、消息接口
2. `redis`
   - 作为 Agent 和消息处理的基础依赖
3. `xianyu-gateway`
   - 闲鱼协议侧车服务
   - 负责 Cookie 登录态、实时通道、最近会话同步和真实发送

#### 完整版（可选）

1. `api`
2. `redis`
3. `merchant-web`
   - 商家前台 Web
   - 对外端口 `13001`
4. `admin-web`
   - 管理端 Web
   - 对外端口 `13002`

手机端主路径只需要最小版。

### 端口规划

- `13000` API
- `13001` 商家 Web / App Web
- `13002` 管理 Web
- `13003` xianyu-gateway 内部端口，仅容器内使用

如果按手机端推荐模式部署，只需要对公网开放 `13000`，`13003` 不对外开放。

### 数据落盘

所有核心数据通过环境变量映射到商家服务器本地目录：

- `./volumes/data/xianyu.db`
- `./volumes/data/app_config.json`
- `./volumes/data/message_templates.json`
- `./volumes/redis/`

这意味着：

- 商家卸载容器后数据仍可保留
- 商家可自行做备份、迁移和恢复
- 平台方不接触商家业务数据

## 4. 认证方案

### 当前实现

- 后端已切换为数据库持久化用户体系
- 首个用户注册为管理员
- 也支持通过环境变量预置管理员账号
- JWT 密钥、是否强制鉴权均由环境变量控制
- 移动端首次打开需输入服务器地址、商家账号、密码

### 推荐交付模式

商家安装时在 `.env.selfhost` 设置：

- `XIANYU_SECRET_KEY`
- `XIANYU_BOOTSTRAP_ADMIN_USERNAME`
- `XIANYU_BOOTSTRAP_ADMIN_PASSWORD`

安装完成后，商家用该管理员账号登录移动端。Web 不是必需项。

## 5. 移动端接入策略

### 本期实现

移动端已经改成“自托管入口模式”：

1. 首次打开先填写服务器地址
2. 再登录商家自有账号
3. token 和 API 地址会持久化保存
4. 后续请求自动携带 token
5. 登录后可在账号页直接切换服务器

### 这能解决什么

- 不需要为每个商家单独重新打包 App
- 同一个 App 可以连接不同商家的自有服务器
- 商家换服务器时，只需要在登录页重新配置地址

## 6. AI 模型策略

本期预设两种国内低时延模型：

1. `qwen-flash`
   - 推荐默认
   - 适合客服快速回复
2. `Doubao-1.5-lite-32k`
   - 适合低成本、多轮短对话

### 说明

当前前端和配置中心已经支持这两个模型预设，并已接入 OpenAI 兼容调用链路：

- `qwen-flash` 默认走阿里云百炼兼容地址
- `Doubao-1.5-lite-32k` 默认走火山方舟兼容地址

商家在移动端高级设置里可继续填写：

- `API Key`
- `模型标识 / Endpoint ID`
- `模型服务地址（可选）`

如果商家使用默认模型名，可直接填 API Key；如果商家使用火山方舟自建 Endpoint，建议把 Endpoint ID 填到“模型标识 / Endpoint ID”。

## 6.1 闲鱼账号绑定策略

本期实现了“商家后台账号”和“闲鱼店铺绑定信息”分离：

- 商家后台账号：用于登录本系统
- 闲鱼店铺绑定：用于保存 `闲鱼 ID / 昵称 / Cookie`

当前移动端已经支持：

- 查看商家后台账号
- 填写闲鱼 ID、昵称、Cookie
- 校验 Cookie 关键字段
- 将绑定信息加密后保存到商家自己的服务器

### 当前边界

已经完成：

- 绑定信息持久化
- Cookie 真实闲鱼校验
- 账号状态与健康分展示
- 最近会话同步到本地库
- 实时通道状态查看和开关
- 真实发送链路接入主 API

尚未完成：

- 官方授权接入

## 7. 风险评估

### 适合当前阶段的点

- 可以快速交付给单个商家试点
- 可以满足“数据留在商家自己服务器”的要求
- 安装、升级、排障路径都比较清晰

### 需要明确的限制

1. 当前数据库为 SQLite
   - 适合单商家、轻量并发
   - 不适合大量客服席位和高并发写入

2. 当前闲鱼账号绑定还不是“官方授权 + 真同步”
   - 目前已具备商家后台登录能力与闲鱼账号绑定能力
   - 但“闲鱼真实消息同步/发消息”仍需继续开发

3. 当前 AI 模型已接入真实调用
   - 但商家仍需自己提供 API Key
   - 不同云厂商的限流、账单和 Endpoint 管理由商家自行负责

### 升级建议

当试点商家数量上来后，建议升级为：

- PostgreSQL 替代 SQLite
- 对象存储 + 日志归档
- 官方授权或稳定的账号绑定方案
- HTTPS、域名、备份与监控

## 8. 交付建议

### 给商家的交付物

1. 自托管安装包
2. 安装文档
3. 端口说明
4. 默认管理员初始化说明
5. 备份与升级说明
6. Android APK 安装包

### 你的交付流程

1. 运行打包脚本生成发布包
2. 把压缩包发给商家
3. 商家上传到自己的服务器并解压
4. 复制 `deploy/selfhost/.env.example` 为 `.env.selfhost`
5. 修改管理员账号、密码、密钥
6. 执行 `scripts/selfhost/install-mobile.sh`
7. 把 Android APK 发给商家
8. 商家首次打开 App，填写 `http://服务器IP:13000`

## 8.1 Android APK 预设

当前 Expo 工程已经补了 Android 打包预设：

- [eas.json](/Users/eugene/ownerspace/xianyu-ai-swarm/xianyu-ai-app/eas.json)
- [app.json](/Users/eugene/ownerspace/xianyu-ai-swarm/xianyu-ai-app/app.json)

关键考虑包括：

- `usesCleartextTraffic=true`
  方便商家先用 IP + HTTP 接入自有服务器
- `versionCode`
  便于 APK 升级
- `preview-apk`
  适合先内部发给商家安装测试
- `merchant-release`
  适合后续正式渠道打包

推荐命令：

```bash
cd xianyu-ai-app
yarn build:android:apk
```

## 9. 当前已实现内容

- 自托管 Docker Compose 编排
- 手机端最小部署编排（API + Redis）
- API / 商家 Web / 管理 Web 容器化
- 数据路径环境变量化
- JWT 密钥环境变量化
- 商家账号数据库持久化
- 移动端服务器地址配置与商家登录入口
- 移动端切换服务器能力
- 国内模型真实调用链路
- 闲鱼账号绑定 API 与 Cookie 加密存储
- 自托管安装脚本
- 自托管打包脚本
- `xianyu-gateway` sidecar
- “赚钱的虾” skillpack 提示注入

## 10. 相关协议文档

- `docs/self-hosted/XIANYU_GATEWAY_PROTOCOL.md`
- Android APK 打包预设

## 10. 下一步建议

按优先级建议继续做：

1. 闲鱼真实消息同步与发送
2. Android 原生能力增强
3. HTTPS + 域名 + 自动备份
4. SQLite 到 PostgreSQL 的升级路径
5. 多商家多账号隔离模型
