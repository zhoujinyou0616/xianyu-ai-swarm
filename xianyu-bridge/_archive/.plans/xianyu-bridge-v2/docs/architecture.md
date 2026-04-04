# xianyu-bridge-v2 - 架构

> 维护者：team-lead, devs

## 系统概览

单进程 Python 应用，通过闲鱼 WS 协议接收消息，通过 mtop HTTP API 发送消息和拉取数据。消息经过 Pipeline（路由 → 记忆 → LLM 生成 → 发送），全程异步。HTTP API 提供管理接口。

## 组件图

```
main.py（入口）
├── AccountManager
│   └── AccountSlot × N
│       ├── GoofishWSConnection（收消息）
│       ├── GoofishMtopClient（发消息/拉数据）
│       └── CookieGuard（Cookie 校验）
├── MessagePipeline
│   ├── Router（意图路由，正则）
│   ├── MemoryHandler（客户画像，SQLite）
│   ├── FastReplyHandler（Fast Track，LLM）
│   ├── NegotiationHandler（Negotiation Track，LLM）
│   └── SenderHandler（发送 + 记录）
├── LLMProvider（AsyncOpenAI）
└── FastAPI HTTP API（端口 13000）
```

## 数据流

```
闲鱼 WS 推送 → AccountManager → Pipeline.process()
    → Router（意图分类）
    → Memory（查客户/商品）
    → FastReply/Negotiation（LLM 生成回复）
    → Sender（发消息 + 写 DB）
```

## 技术栈

- Python 3.11+, asyncio
- FastAPI + uvicorn（HTTP API）
- SQLAlchemy（SQLite ORM）
- AsyncOpenAI（LLM 调用）
- aiohttp（闲鱼 API HTTP 请求）
- loguru（日志）
- PM2（进程管理）

## 目录结构

```
xianyu-bridge-v2/
├── xianyu_bridge/
│   ├── __init__.py
│   ├── main.py
│   ├── config.py
│   ├── db.py
│   ├── ws_connection.py
│   ├── mtop_client.py
│   ├── cookie_guard.py
│   ├── account_manager.py
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── router.py
│   │   ├── fast_reply.py
│   │   ├── negotiation.py
│   │   ├── memory.py
│   │   └── sender.py
│   ├── llm/
│   │   ├── __init__.py
│   │   ├── provider.py
│   │   └── prompts/
│   │       ├── fast_reply.txt
│   │       ├── negotiate.txt
│   │       └── classify.txt
│   └── http_api.py
├── data/
├── tests/
├── requirements.txt
├── ecosystem.config.js
├── DESIGN.md
└── README.md
```
