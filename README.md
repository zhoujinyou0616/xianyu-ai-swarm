# 闲鱼 AI 智能客服

当前仓库是一个可运行的演示项目，包含：

- `backend/` FastAPI 后端 API
- `xianyu-ai-app/` Expo / React Native 商家端
- `xianyu-web/` Web 管理端
- `agents/` AI 决策和动作层逻辑
- `docs/` 设计稿、HTML 原型和历史文档

## 当前状态

这套代码已经对齐到目前的演示版本，核心可测能力包括：

- 商家端 4 个主入口：`消息 / 商品 / 客户 / 我的`
- 消息会话、AI 建议回复、模板快捷回复
- AI 配置、通知设置、消息模板、议价策略
- 营销、采购、发货入口收纳到“我的”
- FastAPI 接口和本地 SQLite 演示数据
- 商家自托管登录入口和自定义服务器地址
- 闲鱼账号绑定信息保存与 Cookie 校验
- `xianyu-gateway` 真实协议侧车与实时同步状态
- “赚钱的虾” skillpack 提示注入
- 国内模型预设：`qwen-flash`、`Doubao-1.5-lite-32k`
- 安卓 APK 打包预设与手机端优先架构

## 目录说明

```text
xianyu-ai-swarm/
├── agents/                 # AI 规则、决策与动作层
├── backend/                # FastAPI 服务与路由
├── docs/                   # 设计文档、HTML 原型、归档文档
├── data/                   # 本地运行数据（默认不提交）
├── xianyu-ai-app/          # Expo 商家端
├── xianyu-web/             # Vite Web 管理端
├── requirements.txt        # Python 依赖
├── start.sh                # 本地启动脚本
├── start_api.sh            # API 启动脚本
└── start_backend.sh        # 后端辅助启动脚本
```

## 本地开发

### 1. 后端

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 --reload
```

### 2. Expo App

```bash
cd xianyu-ai-app
yarn install
yarn start
```

### 3. Web 管理端

```bash
cd xianyu-web
yarn install
yarn dev
```

## 默认端口

- 后端 API: `13000`
- Expo: `13001`
- Web 管理端: `13002`

## 文档入口

- 设计规范: `docs/design/`
- HTML 原型: `docs/preview/`
- 自托管方案: `docs/self-hosted/SELF-HOSTED-DEPLOYMENT.md`
- 浏览器执行器: `docs/self-hosted/BROWSER_AGENT_EXECUTOR.md`
- 网关协议: `docs/self-hosted/XIANYU_GATEWAY_PROTOCOL.md`
- 历史过程文档: `docs/archive/`

## 商家自托管

当前仓库已经补了最小可用的商家自托管方案。当前推荐的交付模式是：

- 商家服务器只部署 `API + Redis + xianyu-gateway`
- 商家日常只使用 Android 手机端
- 手机端首次打开后填写 `http://服务器IP:13000`

手机端最小部署：

```bash
cp deploy/selfhost/.env.example .env.selfhost
# 修改管理员账号、密码、JWT 密钥
bash scripts/selfhost/install-mobile.sh
```

如果你仍然需要 Web 辅助页，也保留了完整部署：

```bash
cp deploy/selfhost/.env.example .env.selfhost
# 修改管理员账号、密码、JWT 密钥
bash scripts/selfhost/install.sh
```

手机端模式只需要：

- API: `13000`

完整模式默认端口：

- API: `13000`
- 商家 Web: `13001`
- 管理 Web: `13002`

商家自托管技术方案见：

- `docs/self-hosted/SELF-HOSTED-DEPLOYMENT.md`

## 仓库整理说明

为便于部署和交接，仓库默认不提交以下内容：

- 本地虚拟环境和 `node_modules`
- 本地 SQLite 数据库与 WAL 文件
- 运行日志、PID 文件
- 本机 `.env` 配置
- 历史备份项目和本地归档目录
