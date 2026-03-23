# 闲鱼 AI 客服系统 - API 文档

## 快速启动

```bash
cd /Users/eugene/ownerspace/xianyu-ai-swarm
./start_api.sh
```

## API 端点

### 基础地址
- 开发: http://localhost:8000
- 文档: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 认证 API `/api/v1/auth`
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /login | 用户登录 |
| POST | /register | 用户注册 |
| POST | /logout | 用户登出 |
| GET | /profile | 获取用户信息 |

### 消息 API `/api/v1/messages`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /conversations | 获取会话列表 |
| GET | /conversations/{id} | 获取会话详情 |
| GET | /conversations/{id}/messages | 获取会话消息 |
| POST | /send | 发送消息 |
| GET | /{id} | 获取消息详情 |
| POST | /{id}/read | 标记已读 |
| GET | /{id}/ai-assistant | 获取 AI 建议 |

### 商品 API `/api/v1/products`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | / | 获取商品列表 |
| POST | / | 创建商品 |
| GET | /{id} | 获取商品详情 |
| PUT | /{id} | 更新商品 |
| DELETE | /{id} | 删除商品 |
| GET | /{id}/knowledge | 获取商品知识库 |
| POST | /{id}/knowledge | 添加商品知识 |

### 客户 API `/api/v1/customers`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | / | 获取客户列表 |
| GET | /{id} | 获取客户详情 |
| GET | /{id}/profile | 获取客户画像 |
| POST | /{id}/tags | 添加客户标签 |
| DELETE | /{id}/tags/{tag} | 删除客户标签 |

### 统计 API `/api/v1/stats`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /overview | 获取总览数据 |
| GET | /sales | 获取销售趋势 |
| GET | /messages | 获取消息统计 |
| GET | /customers | 获取客户分析 |

### 配置 API `/api/v1/config`
| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /ai | 获取 AI 配置 |
| PUT | /ai | 更新 AI 配置 |
| GET | /notification | 获取通知配置 |
| PUT | /notification | 更新通知配置 |

## 下一步

1. **连接数据库** - 将临时数据替换为 SQLite 数据库
2. **集成 Agent** - 调用真实的 AI Agent 生成回复
3. **开发前端** - React Native App
