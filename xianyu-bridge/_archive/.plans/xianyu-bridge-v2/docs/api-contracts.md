# xianyu-bridge-v2 - API 契约

> 维护者：devs（API 变更时必须更新）
> 认证：Authorization: Bearer <bridge_secret>

## 健康检查

### GET /health
Response: `{ "status": "ok", "accounts": N, "uptime_seconds": N }`

## 账号

### GET /api/accounts
Response: `[ Account ]`

### POST /api/accounts
Request: `{ "raw_cookie": str, "nickname?": str }`
Response: `Account`

### PUT /api/accounts/{id}
Request: `{ "raw_cookie?": str, "auto_mode?": "auto"|"manual", "negotiation_strategy?": "gentle"|"aggressive"|"expert" }`
Response: `Account`

### DELETE /api/accounts/{id}
Response: `{ "ok": true }`

### POST /api/accounts/{id}/start
Response: `{ "ok": true }`

### POST /api/accounts/{id}/stop
Response: `{ "ok": true }`

## 消息

### GET /api/messages?account_id=&conversation_id=&limit=50&offset=0
Response: `{ "items": [Message], "total": N }`

### POST /api/messages
Request: `{ "account_id", "conversation_id", "peer_user_id", "content", "direction", "sender_type" }`
Response: `Message`

### GET /api/conversations?account_id=
Response: `[ { "conversation_id", "peer_user_id", "peer_name", "last_message", "last_message_at", "unread_count" } ]`

### POST /api/messages/send
Request: `{ "account_id", "conversation_id", "peer_user_id", "content" }`
Response: `Message`

## 商品

### GET /api/products?account_id=&status=active
Response: `[ Product ]`

### POST /api/products
Request: `{ "account_id", "item_id?", "title", "price", "cost_price?", "description?", "knowledge?" }`
Response: `Product`

### PUT /api/products/{id}
Request: `{ "title?", "price?", "status?", ... }`
Response: `Product`

## 客户

### GET /api/customers?account_id=
Response: `[ Customer ]`

### GET /api/customers/{id}
Response: `Customer`

### PUT /api/customers/{id}
Request: `{ "tags?", "notes?", "risk_level?" }`
Response: `Customer`

## 统计

### GET /api/stats/daily?account_id=&date=
Response: `DailyStats`

### GET /api/stats/summary?account_id=
Response: `SummaryStats`

## 策略

### GET /api/settings/strategy?account_id=
Response: `{ "strategy": "gentle"|"aggressive"|"expert" }`

### POST /api/settings/strategy
Request: `{ "account_id", "strategy": "gentle"|"aggressive"|"expert" }`
Response: `{ "ok": true }`

## 模式

### POST /api/mode/toggle
Request: `{ "account_id", "conversation_id", "mode": "auto"|"manual" }`
Response: `{ "ok": true }`

## 事件

### GET /api/events/pending?type=&limit=20
Response: `[ PendingEvent ]`

### POST /api/events/{id}/done
Response: `{ "ok": true }`

### POST /api/events/{id}/reply
Request: `{ "reply_text": str }`
Response: `{ "ok": true }`

## 通用模型

```python
Account: { id, xianyu_id, nickname, status, auto_mode, negotiation_strategy, ... }
Product: { id, account_id, item_id, title, price, cost_price, status, ... }
Customer: { id, account_id, xianyu_user_id, nickname, tags, message_count, risk_level, ... }
Message: { id, account_id, conversation_id, peer_user_id, direction, content, sender_type, intent, processing_track, ... }
PendingEvent: { id, account_id, event_type, payload, status, created_at }
```
