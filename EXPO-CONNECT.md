# 📱 闲鱼AI客服 - 手机快速连接指南

## ✅ Expo 开发服务器已启动！

服务器状态：
- ✅ 端口 13001 正在监听
- ✅ 隧道已连接
- ✅ 配置已加载

---

## 📲 连接方式（3种选择）

### 方式1：通过 Expo 官网（最简单）

1. **电脑端**：访问 https://expo.dev/client
2. **手机端**：
   - 打开 Expo Go app
   - 扫描电脑屏幕上的二维码
   - 应用会自动加载

### 方式2：手动输入地址

1. 打开 Expo Go app
2. 点击 "Enter URL manually"
3. 输入：`exp://xxx.xxx.xxx.xxx:19000`
   - 地址会显示在终端中
   - 或者使用隧道地址

### 方式3：同一 WiFi 自动发现

1. 确保手机和电脑在同一 WiFi
2. 打开 Expo Go app
3. 会自动发现设备，点击连接

---

## 🔐 测试账号

```
用户名: admin
密码: admin123
```

---

## 🌍 后端 API 地址

```
https://xianyu-ai-1774492571.loca.lt
```

---

## 📊 测试功能清单

- [ ] 登录/登出
- [ ] 查看消息列表
- [ ] 发送消息
- [ ] AI 自动回复
- [ ] 客户管理
- [ ] 实时通知

---

## ❓ 遇到问题？

### 问题1：Expo Go 无法连接
**解决**：
- 确保手机和电脑在同一 WiFi
- 或者使用隧道模式（已自动启动）

### 问题2：应用显示错误
**解决**：
- 检查后端 API 是否运行：
  ```bash
  curl https://xianyu-ai-1774492571.loca.lt/health
  ```

### 问题3：需要修改 API 地址
**解决**：
- 编辑 `xianyu-ai-app/.env.local`
- 重动 Expo 服务器

---

## 🛠️ 管理命令

```bash
# 查看服务器状态
tail -f expo.log

# 停止服务器
pkill -f expo

# 重启服务器
npx expo start --tunnel --port 13001
```

---

**需要独立APK？** 查看下一节 👇
