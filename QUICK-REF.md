# 🚀 闲鱼AI客服 - 快速测试卡

## 🌍 公网地址

```
https://xianyu-ai-test.loca.lt
```

---

## 🔐 测试账号

```
用户名: admin
密码: admin123
```

---

## 📱 手机访问步骤

### 1. 浏览器访问（推荐）

打开手机浏览器访问：
👉 **https://xianyu-ai-test.loca.lt/docs**

点击 "Try it out" → 选择接口 → "Execute" → 查看结果

### 2. 快速测试登录

```
POST https://xianyu-ai-test.loca.lt/api/v1/auth/login
Content-Type: application/json

{
  "username": "admin",
  "password": "admin123"
}
```

### 3. 复制Token测试其他接口

点击右上角 "Authorize" → 输入 `Bearer 你的token` → Authorize

---

## ✅ 核心接口速查

| 接口 | 方法 | 说明 |
|------|------|------|
| /health | GET | 🟢 健康检查 |
| /docs | GET | 📖 API文档 |
| /api/v1/auth/login | POST | 🔑 登录 |
| /api/v1/products | GET | 📦 产品列表 |
| /api/v1/customers | GET | 👥 客户列表 |
| /ws | WS | 💬 实时通信 |

---

## 🧪 一键测试命令

```bash
# 测试健康检查
curl https://xianyu-ai-test.loca.lt/health

# 测试登录
curl -X POST https://xianyu-ai-test.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
```

---

**状态**: 🟢 运行中
**文档**: PUBLIC-ACCESS-GUIDE.md
