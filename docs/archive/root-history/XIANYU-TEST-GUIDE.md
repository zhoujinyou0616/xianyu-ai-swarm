# 闲鱼自动回复功能测试指南

## 🧪 测试方法

### 方法一：用另一个闲鱼账号测试（推荐）⭐

**步骤：**

1. **准备测试账号**
   - 用你的手机闲鱼 APP 或另一个淘宝账号
   - 搜索你的闲鱼账号（ID: 734100362）
   - 找到你发布的商品

2. **发送测试消息**
   ```
   在吗？这个还在吗？
   ```
   
3. **观察自动回复**
   - 系统会自动使用 AI 回复
   - 查看手机收到的回复消息

4. **测试议价功能**
   ```
   能便宜点吗？50元可以吗？
   ```
   
5. **检查日志**
   ```bash
   docker logs xianyu-auto-reply -f
   ```

---

### 方法二：在 Web UI 中查看

1. **打开管理后台**
   - 访问：http://localhost:9000
   - 登录：admin / admin123

2. **查看消息记录**
   - 左侧菜单：消息管理
   - 查看实时消息
   - 查看自动回复记录

3. **查看 AI 对话**
   - 左侧菜单：AI 设置
   - 查看对话历史

---

### 方法三：API 测试（高级）

#### 1. 测试 AI 回复接口
```bash
# 获取 Token
TOKEN=$(curl -s -X POST http://localhost:9000/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' \
  | python3 -c "import sys, json; print(json.load(sys.stdin)['token'])")

# 测试 AI 回复
curl -X POST http://localhost:9000/ai-reply-test/xianyu_account_1 \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "你好，这个还在吗？能便宜点吗？",
    "item_title": "二手iPhone 13 Pro",
    "item_price": "5000"
  }' | python3 -m json.tool
```

#### 2. 查看账号状态
```bash
curl -X GET http://localhost:9000/health \
  | python3 -m json.tool
```

#### 3. 查看 Cookie 状态
```bash
curl -X GET http://localhost:9000/cookies \
  -H "Authorization: Bearer $TOKEN" \
  | python3 -m json.tool
```

---

## 📱 测试场景建议

### 场景 1：基础咨询
```
测试消息：在吗？这个还在吗？
预期回复：确认商品在，欢迎购买
```

### 场景 2：价格咨询
```
测试消息：能便宜点吗？50元可以吗？
预期回复：AI 会根据设置进行议价（最大折扣 20%，最大优惠 50 元）
```

### 场景 3：商品咨询
```
测试消息：这个是什么型号的？有什么配件？
预期回复：AI 会智能回答商品相关问题
```

### 场景 4：议价测试
```
第一轮：能便宜点吗？
第二轮：再便宜点吧
第三轮：最后价格多少
预期：AI 会逐步给出优惠
```

---

## 🔍 如何判断测试成功

### ✅ 成功标志
1. **手机收到回复** - 闲鱼 APP 显示新消息
2. **Web UI 有记录** - 消息管理中显示对话
3. **日志正常** - 没有错误信息
4. **AI 回复合理** - 回复内容符合商品情况

### ❌ 失败标志
1. **无回复** - 超过 30 秒没有回复
2. **错误日志** - 日志显示 ERROR
3. **WebSocket 断开** - 心跳停止
4. **Cookie 失效** - 需要重新登录

---

## 📊 实时监控命令

### 查看实时日志
```bash
docker logs xianyu-auto-reply -f
```

### 查看最近消息
```bash
docker logs xianyu-auto-reply 2>&1 | grep "收到消息" | tail -20
```

### 查看 AI 回复
```bash
docker logs xianyu-auto-reply 2>&1 | grep "AI回复" | tail -20
```

### 查看错误
```bash
docker logs xianyu-auto-reply 2>&1 | grep "ERROR\|WARNING" | tail -20
```

---

## 🛠️ 常见问题排查

### 问题 1：没有收到回复
**原因：**
- Cookie 可能失效
- AI 配置错误
- 网络连接问题

**解决：**
```bash
# 1. 检查 Cookie
curl http://localhost:9000/health | jq

# 2. 检查 AI 配置
curl -X GET http://localhost:9000/ai-reply-settings/xianyu_account_1 \
  -H "Authorization: Bearer $TOKEN" | jq

# 3. 查看日志
docker logs xianyu-auto-reply --tail 50
```

### 问题 2：AI 回复不合理
**原因：**
- 提示词配置不当
- 模型参数需要调整

**解决：**
- 在 Web UI 中调整 AI 设置
- 修改自定义提示词
- 调整议价参数

### 问题 3：WebSocket 断开
**原因：**
- Cookie 过期
- 网络问题
- 闲鱼服务器限制

**解决：**
```bash
# 重启容器
docker restart xianyu-auto-reply

# 更新 Cookie
# 参考 XIANYU-COOKIE-GUIDE.md
```

---

## 🎯 下一步优化

### 1. 添加关键词自动回复
- 设置常见问题关键词
- 配置固定回复内容

### 2. 优化 AI 提示词
- 根据商品类型定制提示词
- 添加商品详情到 AI 上下文

### 3. 设置自动发货
- 配置虚拟商品自动发货
- 设置自动确认收货

### 4. 多账号管理
- 添加更多闲鱼账号
- 统一管理 AI 配置

---

## 📝 测试清单

- [ ] 用另一个账号发送测试消息
- [ ] 在 Web UI 查看消息记录
- [ ] 检查 AI 回复是否合理
- [ ] 测试议价功能
- [ ] 查看实时日志
- [ ] 确认 WebSocket 连接稳定
- [ ] 测试 Cookie 有效性

---

**祝测试顺利！** 🦞
