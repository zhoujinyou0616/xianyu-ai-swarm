# xianyu-bridge-v2

闲鱼主权 AI 自动化运营系统 v2.0

## 系统简介

xianyu-bridge-v2 是一个基于 AI 的闲鱼店铺自动化运营系统，支持：

- **自动回复**：收到买家消息 → 意图分类 → AI 生成回复 → 自动发送
- **智能议价**：阶梯降价策略 + LLM 话术，守住利润底线
- **商品管理**：记录商品信息，支持上下架状态跟踪
- **客户画像**：自动标签、购买记录、风险等级
- **运营统计**：每日消息量、回复率、议价成功率、AI 置信度
- **人工介入**：复杂消息推送确认，一句话切换自动/手动

## 技术架构

- **Python 3.11+**
- **SQLite** - 轻量级数据库
- **FastAPI** - HTTP API
- **SQLAlchemy 2.0+** - ORM
- **OpenAI SDK** - LLM 调用（兼容阿里云 DashScope）
- **aiohttp** - 异步 HTTP/WebSocket

## 快速开始

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

创建 `.env` 文件：

```bash
# 数据库
XIANYU_DB_PATH=./data/xianyu.db

# LLM 配置
XIANYU_LLM_API_KEY=your_dashscope_api_key
XIANYU_LLM_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
XIANYU_LLM_MODEL_FAST=qwen-flash
XIANYU_LLM_MODEL_DEEP=qwen-plus

# API 配置
XIANYU_BRIDGE_PORT=13000
XIANYU_BRIDGE_SECRET=your-secret-here

# Cookie 管理
XIANYU_COOKIE_CHECK_INTERVAL_HOURS=6
XIANYU_COOKIE_WARNING_DAYS=3

# 日志
XIANYU_LOG_LEVEL=INFO
```

### 3. 启动服务

```bash
# 直接启动
python -m xianyu_bridge.main

# 或使用 PM2（推荐）
pm2 start ecosystem.config.js
pm2 logs xianyu-bridge
```

### 4. 添加账号

通过 API 添加闲鱼账号：

```bash
curl -X POST http://localhost:13000/api/accounts \
  -H "Authorization: Bearer your-secret-here" \
  -H "Content-Type: application/json" \
  -d '{
    "raw_cookie": "你的闲鱼Cookie",
    "nickname": "我的账号"
  }'
```

## 目录结构

```
xianyu-bridge/
├── xianyu_bridge/
│   ├── main.py                    # 进程入口
│   ├── config.py                  # 配置管理
│   ├── db.py                      # 数据库模型
│   ├── ws_connection.py           # WebSocket 连接
│   ├── mtop_client.py             # mtop HTTP API
│   ├── cookie_guard.py            # Cookie 生命周期管理
│   ├── account_manager.py         # 多账号管理
│   ├── pipeline/                  # 消息处理流水线
│   │   ├── router.py             # 意图路由
│   │   ├── fast_reply.py         # 快速回复
│   │   ├── negotiation.py        # 议价处理
│   │   ├── memory.py             # 客户画像
│   │   └── sender.py             # 消息发送
│   ├── llm/                       # LLM 集成
│   │   ├── provider.py           # OpenAI 封装
│   │   └── prompts/              # 提示词模板
│   └── http_api.py               # REST API
├── data/                          # SQLite 数据文件
├── logs/                          # 日志文件
├── requirements.txt
├── ecosystem.config.js           # PM2 配置
└── README.md
```

## API 文档

服务启动后访问 `http://localhost:13000/docs` 查看完整 API 文档。

### 主要端点

- `GET /health` - 健康检查
- `GET /api/accounts` - 获取账号列表
- `POST /api/accounts` - 添加账号
- `POST /api/accounts/{id}/start` - 启动账号
- `GET /api/messages` - 获取消息列表
- `GET /api/stats/summary` - 获取统计数据

## 消息处理流程

```
收到消息
    ↓
意图路由（正则，<2ms）
    ↓
├─ Fast Track → qwen-flash 快速回复（<1s）
├─ Negotiation Track → qwen-plus 议价（<3s）
└─ Deep Track → 转人工（写入 pending_events）
    ↓
模拟人类延迟（1-3s）
    ↓
发送回复
    ↓
记录到数据库
```

## 部署建议

### 开发环境

```bash
python -m xianyu_bridge.main
```

### 生产环境（使用 PM2）

```bash
# 安装 PM2
npm install -g pm2

# 启动服务
pm2 start ecosystem.config.js

# 查看日志
pm2 logs xianyu-bridge

# 重启服务
pm2 restart xianyu-bridge

# 停止服务
pm2 stop xianyu-bridge
```

### Docker 部署（可选）

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-m", "xianyu_bridge.main"]
```

## 注意事项

1. **Cookie 安全**：请妥善保管闲鱼 Cookie，避免泄露
2. **LLM API**：需要阿里云 DashScope API Key
3. **网络环境**：建议在稳定的网络环境下运行
4. **数据备份**：定期备份 `data/xianyu.db` 数据库文件

## 故障排查

### Cookie 过期

- 检查 logs 中的 cookie_warning 日志
- 通过 API 更新账号 Cookie
- 系统会在过期前 3 天发送预警

### LLM 调用失败

- 检查 API Key 配置
- 检查网络连接
- 查看 logs 中的错误信息

### WebSocket 连接失败

- 检查网络环境
- 确认 Cookie 是否有效
- 系统会自动重连（指数退避）

## 许可证

MIT License
