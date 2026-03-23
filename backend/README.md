# 闲鱼 AI 客服系统后端

## 架构

```
backend/
├── api/
│   ├── main.py          # FastAPI 主入口
│   └── routes/
│       ├── message.py   # 消息路由（集成 AI Agent）
│       ├── customer.py  # 客户路由（集成数据库）
│       ├── product.py   # 商品路由（集成数据库）
│       ├── auth.py      # 认证路由
│       ├── config.py    # 配置路由
│       └── stats.py     # 统计路由
├── websocket/
│   └── handler.py       # WebSocket 实时推送
├── ai_coordinator.py    # AI Agent 协调器
└── test_api.py          # 测试脚本
```

## AI Agent 五层架构

1. **感知层** (Perception) - 消息监控和分类
   - `MessageMonitorAgent`: 监控消息，识别消息类型和意图

2. **记忆层** (Memory) - 客户画像
   - `CustomerProfileAgent`: 维护客户画像和历史记录

3. **大脑层** (Brain) - 决策引擎
   - `DecisionEngineAgent`: 分析上下文，做出决策

4. **行动层** (Action) - 自动回复
   - `AutoReplyAgent`: 生成和发送回复消息

## 快速开始

### 1. 安装依赖

```bash
pip install fastapi uvicorn sqlalchemy redis loguru pydantic
```

### 2. 启动服务

```bash
cd /Users/eugene/ownerspace/xianyu-ai-swarm
uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 8000
```

### 3. 测试 API

```bash
# 测试健康检查
curl http://localhost:8000/health

# 测试发送消息（调用 AI Agent）
curl -X POST http://localhost:8000/api/v1/messages/send \
  -H "Content-Type: application/json" \
  -d '{"conversation_id": "test_chat_001", "content": "你好，这个还在吗？多少钱？"}'

# 测试创建客户
curl -X POST http://localhost:8000/api/v1/customers \
  -H "Content-Type: application/json" \
  -d '{"name": "张三", "xianyu_id": "xianyu_001"}'

# 测试创建商品
curl -X POST http://localhost:8000/api/v1/products \
  -H "Content-Type: application/json" \
  -d '{"title": "iPhone 15", "price": 5999.0, "stock": 5}'
```

### 4. 测试 AI Agent

```bash
python backend/test_api.py
```

## WebSocket 实时推送

### 连接

```javascript
// JavaScript 示例
const ws = new WebSocket('ws://localhost:8000/ws');

ws.onopen = () => {
    console.log('WebSocket 连接成功');
    
    // 订阅会话
    ws.send(JSON.stringify({
        type: 'subscribe_chat',
        chat_id: 'chat_123'
    }));
};

ws.onmessage = (event) => {
    const message = JSON.parse(event.data);
    console.log('收到消息:', message);
};
```

### 消息类型

1. **连接成功**
```json
{
    "type": "connection_established",
    "client_id": "client_xxx",
    "timestamp": "2026-03-23T12:00:00"
}
```

2. **订阅会话**
```json
{
    "type": "subscribe_chat",
    "chat_id": "chat_123"
}
```

3. **新消息通知**
```json
{
    "type": "new_message",
    "chat_id": "chat_123",
    "message": {
        "id": "msg_xxx",
        "content": "消息内容",
        "sender_type": "customer",
        "timestamp": "2026-03-23T12:00:00"
    }
}
```

4. **AI 回复通知**
```json
{
    "type": "ai_reply",
    "chat_id": "chat_123",
    "message": {
        "id": "msg_xxx",
        "content": "AI 回复内容",
        "confidence": 0.95,
        "timestamp": "2026-03-23T12:00:00"
    }
}
```

## API 文档

启动服务后访问：
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 数据库

使用 SQLite，数据文件位于 `./data/xianyu.db`

数据表：
- `customers` - 客户表
- `products` - 商品表
- `product_knowledge` - 商品知识表
- `transactions` - 交易表
- `messages` - 消息表
- `decision_logs` - 决策日志表
- `accounts` - 账号表
- `users` - 用户表
- `marketing_campaigns` - 营销活动表

## 日志

日志输出到控制台，使用 loguru 库。

## 注意事项

1. **Redis 依赖**: AI Agent 需要 Redis 服务
   ```bash
   # macOS
   brew install redis
   brew services start redis
   ```

2. **异步处理**: 所有 AI Agent 调用都是异步的

3. **错误处理**: 所有接口都有完整的错误处理和日志记录

## 已完成功能

✅ 数据库集成 (SQLite + SQLAlchemy)
✅ AI Agent 五层架构集成
✅ WebSocket 实时推送
✅ RESTful API
✅ 错误处理
✅ 日志记录
✅ 测试脚本

## 下一步

- [ ] 添加认证和权限控制
- [ ] 优化 AI Agent 性能
- [ ] 添加更多测试用例
- [ ] 部署到生产环境
