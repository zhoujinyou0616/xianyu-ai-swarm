# 咸鱼 AI 客服启动与部署手册

## 1. 适用范围

这份文档用于客户交付、现场部署、内部运维和二次接手，覆盖：

- 后端服务启动
- 管理后台访问
- 闲鱼账号接入
- AI 模型配置
- Android 运营 APP 安装与绑定
- 交付验收与常见故障排查

当前交付工作区的主目录为：

```text
xianyu-ai-customer-service/
├── backend/           # 后端服务 + 管理后台
├── mobile-app/        # Android 运营 APP 源码
├── artifacts/         # 已构建 APK
├── docs/              # 交付文档
└── scripts/           # 启动脚本
```

## 2. 交付物说明

### 2.1 后端

- 目录：`backend/`
- 入口：`backend/xianyu_bridge/main.py`
- 启动脚本：`scripts/start-backend.ps1`
- 默认地址：
  - 管理后台：`http://127.0.0.1:13000/`
  - API 文档：`http://127.0.0.1:13000/docs`
  - 健康检查：`http://127.0.0.1:13000/health`

### 2.2 Android APP

- 源码目录：`mobile-app/`
- 当前测试包：`artifacts/xianyu-companion-debug.apk`

### 2.3 Windows 服务安装包

- 单文件安装器：`artifacts/windows-service/XianyuAICustomerService-Installer.exe`
- 服务包目录：`artifacts/windows-service/XianyuAICustomerService/`
- 便于分发的压缩包：`artifacts/windows-service/XianyuAICustomerService-Package.zip`

## 3. 环境要求

### 3.1 后端运行环境

- Windows 10/11 或可运行 Python 3.11+ 的服务器
- Python 3.11+
- SQLite
- 可访问外网的网络环境
- 可用的闲鱼登录态
- 可用的大模型 API Key

### 3.2 APP 构建环境

- Android Studio
- JDK 17
- Android SDK 34

说明：

- 如果只是交付安装，不需要重新构建 APP，直接使用 `artifacts/` 下的 APK。
- 如果只是部署后端，不需要 Android Studio。

## 4. 部署前准备

正式交付前，先确认以下内容：

- 客户机器是否允许本地监听 `13000` 端口
- 客户机器是否能访问所选模型厂商接口
- 客户是否已有可登录的闲鱼账号
- 客户是否接受“局域网扫码绑定 APP”的使用方式
- 是否需要长期驻留运行，如果需要，建议用 PM2 或系统服务托管

## 5. 后端首次部署

进入后端目录：

```powershell
cd D:\gitwork\xianyu-ai-customer-service\backend
```

创建虚拟环境并安装依赖：

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

复制环境变量模板：

```powershell
Copy-Item .env.example .env
```

至少检查这几个配置项：

```env
XIANYU_DB_PATH=./data/xianyu.db
XIANYU_BRIDGE_PORT=13000
XIANYU_BRIDGE_SECRET=请替换为32位以上随机字符串
XIANYU_ENCRYPTION_KEY=
```

说明：

- LLM 相关配置可以先留空，后续也可以在管理后台中配置并保存。
- `XIANYU_BRIDGE_SECRET` 必须替换，不能用默认值交付客户。
- `XIANYU_ENCRYPTION_KEY` 首次运行后如已生成，不建议随意变更。

## 6. 后端启动方式

### 6.1 推荐方式

在工作区根目录执行：

```powershell
cd D:\gitwork\xianyu-ai-customer-service
.\scripts\start-backend.ps1
```

### 6.2 直接启动

```powershell
cd D:\gitwork\xianyu-ai-customer-service\backend
venv\Scripts\python.exe -m xianyu_bridge.main
```

### 6.3 启动成功判定

满足以下条件即可视为启动成功：

- `http://127.0.0.1:13000/health` 返回 `status=ok`
- `http://127.0.0.1:13000/` 可打开管理后台
- `http://127.0.0.1:13000/docs` 可打开 Swagger 文档

## 7. 首次上线配置流程

建议按下面顺序完成初始化：

### 7.1 登录闲鱼账号

进入管理后台后，在账号模块中：

1. 点击扫码登录
2. 在弹出的浏览器中完成闲鱼扫码
3. 确认账号状态变为 `connected=true`

### 7.2 配置 AI 模型

进入 `AI 设置`：

1. 选择模型厂商
2. 选择模型名称
3. 系统自动填入对应接口地址
4. 输入 API Key
5. 点击校验
6. 校验通过后保存

当前系统支持：

- 通义千问
- 智谱
- MiniMax
- 豆包
- DeepSeek
- Moonshot
- 自定义模型

### 7.3 配置砍价策略

进入 `AI 设置 -> 砍价策略`：

- 简单模式：适合业务人员快速调整默认客户、新客、VIP
- 高级模式：适合逐轮设置动作、折扣和回复指引

执行规则说明：

1. 先识别当前消息是不是砍价
2. 再根据客户分层和轮次命中规则
3. 再把规则结果交给 `negotiate` Prompt 生成自然回复
4. 最后做价格护栏校验，防止越过底价

## 8. Android APP 安装与绑定

### 8.1 安装

安装包位置：

- `artifacts/xianyu-companion-debug.apk`

### 8.2 绑定后台

1. 手机和后台机器保持同一局域网
2. 在后台账号页生成移动端二维码
3. 手机打开 APP
4. 进入账号页，点击扫码
5. 使用相机扫描后台二维码
6. 绑定成功后检查消息、AI 回复、账号模块是否可正常加载

## 9. Windows 服务版安装

如果客户不希望使用命令行，可以直接交付 Windows 服务安装器。

安装步骤：

1. 右键以管理员身份运行 `XianyuAICustomerService-Installer.exe`
2. 安装器会自动把后端复制到 `Program Files`
3. 首次安装会自动生成 `.env`、Bridge Secret 和加密密钥
4. 安装完成后会自动注册并启动 Windows 服务
5. 打开 `http://127.0.0.1:13000/` 进入管理后台

补充说明：

- 安装器默认安装到 `C:\Program Files\XianyuAICustomerService`
- 升级时会保留已有 `.env`
- 卸载时可使用安装目录内的 `uninstall-service.cmd`

## 10. 推荐交付验收流程

建议现场按下面顺序验收：

### 10.1 基础可用性

- 后端服务可启动
- 后台首页能打开
- Swagger 文档能打开
- APK 能安装

### 10.2 账号链路

- 闲鱼账号扫码登录成功
- 账号状态显示在线
- 会话与消息可同步

### 10.3 AI 链路

- 模型可校验通过
- 配置可保存且刷新后不丢失
- 商品已锁定时，首条问价可识别商品
- 商品未锁定时，不会乱报价

### 10.4 风控链路

- 买别人商品的窗口不自动回复
- 人工回复后，该窗口 5 分钟内暂停 AI
- 其他窗口不受影响
- 5 分钟后自动恢复

### 10.5 议价链路

- 默认客户按当前轮次策略执行
- 到达最少接受轮次前不会提前同意
- 回复内容不会低于当前底价

## 11. 长期运行建议

如果客户需要机器长期在线，建议使用进程托管。

项目已提供 `backend/ecosystem.config.js`，可作为 PM2 托管参考。

重点建议：

- 开机自启
- 异常自动重启
- 日志落盘
- 周期性检查闲鱼登录态是否过期

## 12. 常见故障排查

### 12.1 后台打不开

检查：

- 端口 `13000` 是否已监听
- 进程是否已退出
- 防火墙是否拦截

### 12.2 账号无法自动回复

检查：

- 账号是否 `connected=true`
- 闲鱼登录态是否过期
- 当前会话商品是否已锁定
- 当前会话是否处于人工回复后的 5 分钟暂停期

### 12.3 模型校验失败

常见原因：

- Key 无效
- 账户余额不足
- 厂商资源包不足
- 模型名和接口地址不匹配

### 12.4 APP 扫码失败

检查：

- 手机和后台是否同一局域网
- 后台二维码中的地址是否是可访问的内网地址
- APP 是否已授予相机权限
- 使用的是否为最新 APK

### 12.5 Windows 服务未启动

检查：

- 安装器是否以管理员身份运行
- Windows 服务列表中是否存在 `咸鱼 AI 客服服务`
- 安装目录下 `app/logs/` 是否有运行日志
- `.env` 中 `XIANYU_BRIDGE_SECRET` 是否已被自动生成
- `13000` 端口是否被其他程序占用

## 13. 数据与安全注意事项

- `.env` 不要直接交给非技术用户随意修改
- `XIANYU_BRIDGE_SECRET` 必须单独保管
- API Key 只在客户环境保存，不要写死进源码
- `backend/data/xianyu.db` 属于业务数据，交付前建议备份
- 生产环境不要把测试账号、测试会话和临时脚本混入正式目录

## 14. 建议文档重点

如果后续还要继续扩展文档，建议优先围绕这 8 个方面展开：

1. 环境准备
2. 后端启动
3. 闲鱼账号登录
4. AI 模型配置
5. APP 安装与扫码绑定
6. 验收测试流程
7. 常见故障排查
8. 安全与备份要求

这 8 个模块已经覆盖了“能部署、能启动、能登录、能配置、能测试、能交付、能运维”的完整链路。
