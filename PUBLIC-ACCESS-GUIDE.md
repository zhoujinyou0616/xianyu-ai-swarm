# 🌐 闲鱼AI客服系统 - 公网测试指南

**生成时间**: 2026-03-26
**状态**: 🟢 运行中

---

## 📱 公网访问地址

### 🌍 主要访问地址（外网可访问）

```
https://xianyu-ai-test.loca.lt
```

### 📋 API端点

| 功能 | 地址 | 说明 |
|------|------|------|
| **健康检查** | https://xianyu-ai-test.loca.lt/health | 测试服务状态 |
| **API文档** | https://xianyu-ai-test.loca.lt/docs | Swagger交互式文档 |
| **登录** | https://xianyu-ai-test.loca.lt/api/v1/auth/login | 用户登录 |
| **注册** | https://xianyu-ai-test.loca.lt/api/v1/auth/register | 注册新用户 |
| **产品列表** | https://xianyu-ai-test.loca.lt/api/v1/products | 查看商品 |
| **客户列表** | https://xianyu-ai-test.loca.lt/api/v1/customers | 查看客户 |
| **WebSocket** | wss://xianyu-ai-test.loca.lt/ws | 实时通信 |

---

## 🔐 测试账号

### 已创建管理员账号

```
用户名: admin
密码: admin123
```

### 获取Token

使用以下命令获取访问令牌：

```bash
curl -X POST https://xianyu-ai-test.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

返回示例：
```json
{
  "access_token": "eyJhbGci...",
  "token_type": "bearer"
}
```

---

## 🧪 快速测试

### 1. 测试健康检查

```bash
curl https://xianyu-ai-test.loca.lt/health
```

预期返回：
```json
{"status":"healthy"}
```

### 2. 测试登录

```bash
curl -X POST https://xianyu-ai-test.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

### 3. 测试产品列表（需要Token）

```bash
TOKEN="你的token"
curl -H "Authorization: Bearer $TOKEN" \
  https://xianyu-ai-test.loca.lt/api/v1/products
```

---

## 📱 手机绑定测试流程

### 方法1：使用浏览器直接访问

1. **打开手机浏览器**
2. **访问**: https://xianyu-ai-test.loca.lt/docs
3. **点击 "Try it out"**
4. **测试登录接口**:
   - 点击 `/api/v1/auth/login`
   - 点击 "Try it out"
   - 输入:
     ```json
     {"username":"admin","password":"admin123"}
     ```
   - 点击 "Execute"
5. **复制返回的 token**
6. **测试其他接口**:
   - 点击右上角 "Authorize"
   - 输入: `Bearer 你的token`
   - 点击 "Authorize"

### 方法2：使用Postman/Apifox

1. **新建请求**: POST https://xianyu-ai-test.loca.lt/api/v1/auth/login
2. **Headers**: Content-Type: application/json
3. **Body**:
   ```json
   {
     "username": "admin",
     "password": "admin123"
   }
   ```

### 方法3：使用手机App（如果已开发）

如果已有移动端App：
1. 修改API地址为: `https://xianyu-ai-test.loca.lt`
2. 使用上述账号登录
3. 测试完整流程

---

## 🔧 服务状态监控

### 本地服务状态

- **后端API**: ✅ 运行中 (端口 13000)
- **数据库**: ✅ SQLite (data/xianyu.db)
- **测试**: ✅ 52个测试全部通过

### 内网穿透状态

- **服务**: localtunnel
- **公网地址**: https://xianyu-ai-test.loca.lt
- **本地端口**: 13000
- **状态**: 🟢 活跃

---

## 📊 API 测试清单

### ✅ 无需认证的端点

- [ ] GET /health - 健康检查
- [ ] GET /docs - API文档
- [ ] POST /api/v1/auth/login - 登录
- [ ] POST /api/v1/auth/register - 注册

### 🔒 需要认证的端点

使用 `admin/admin123` 登录获取token后测试：

- [ ] GET /api/v1/auth/profile - 获取用户信息
- [ ] GET /api/v1/products - 产品列表
- [ ] POST /api/v1/products - 创建产品
- [ ] GET /api/v1/customers - 客户列表
- [ ] POST /api/v1/customers - 创建客户
- [ ] GET /api/v1/messages/conversations - 会话列表
- [ ] POST /api/v1/messages/send - 发送消息
- [ ] GET /api/v1/browser-agents/devices - 浏览器设备列表

---

## 🚨 注意事项

### 网络要求

- ✅ 支持HTTP/HTTPS
- ✅ 支持WebSocket
- ✅ CORS已配置（允许所有来源）
- ⚠️ 首次访问localtunnel可能需要验证邮箱

### 性能限制

- localtunnel免费版有流量限制
- 建议用于测试，生产环境请使用：
  - Cloudflare Tunnel (推荐)
  - ngrok
  - 自己的服务器

### 安全提醒

⚠️ **测试环境注意事项**：
1. 这是公开的测试地址
2. 不要存储敏感数据
3. 定期更换测试密码
4. 生产环境需要：
   - HTTPS证书
   - 防火墙配置
   - 访问控制
   - 数据加密

---

## 🛑 停止服务

如需停止内网穿透：

```bash
# 查找lt进程
ps aux | grep lt

# 停止进程（使用找到的PID）
kill <PID>
```

或直接关闭终端窗口。

---

## 📞 问题排查

### 无法访问公网地址？

1. 检查本地服务：
   ```bash
   curl http://localhost:13000/health
   ```

2. 检查隧道状态：
   ```bash
   ps aux | grep lt
   ```

3. 重启隧道：
   ```bash
   lt --port 13000 --subdomain xianyu-ai-test
   ```

### Token过期？

重新登录获取新token：
```bash
curl -X POST https://xianyu-ai-test.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

---

## 📝 测试反馈

测试中发现问题请记录：
1. 时间
2. 操作步骤
3. 错误信息
4. 设备/浏览器信息

---

**生成者**: Claude Sonnet 4.6
**系统版本**: v1.0.0
**最后更新**: 2026-03-26
