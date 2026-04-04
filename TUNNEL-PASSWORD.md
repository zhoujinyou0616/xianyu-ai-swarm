# 🔐 localtunnel访问指南

## 问题

localtunnel需要密码保护，每7天首次访问时需要输入密码。

---

## 方案1：输入密码访问

### Tunnel密码

```
120.245.128.162
```

### 访问步骤

1. 复制上面的密码
2. 访问：https://itchy-cow-91.loca.lt
3. 在密码输入框粘贴密码
4. 点击访问

### 有效期

- 密码有效期：7天
- 7天后需要重新获取密码

---

## 方案2：使用本地地址（推荐）✨

如果手机和电脑在**同一WiFi网络**，可以直接使用本地地址：

### 本地地址

```
http://localhost:13000
或
http://[你的电脑IP]:13000
```

### 查看电脑IP

```bash
# Windows
ipconfig

# 查找 "无线局域网适配器 WLAN" 或 "以太网" 下的 IPv4 地址
# 通常是: 192.168.x.x 或 10.x.x.x
```

### 手机访问

1. 确保手机连接到与电脑相同的WiFi
2. 在手机浏览器输入：`http://192.168.x.x:13000`
3. 使用电脑IP替换上面的 `192.168.x.x`

---

## 方案3：使用其他内网穿透工具

### A. Cloudflare Tunnel (推荐)

**优点**：
- ✅ 完全免费
- ✅ 无需密码
- ✅ 速度更快
- ✅ 固定域名

**安装**：
```bash
# 下载
winget install cloudflare.cloudflared

# 登录
cloudflared tunnel login

# 创建隧道
cloudflared tunnel create xianyu-ai

# 运行
cloudflared tunnel --url http://localhost:13000
```

### B. ngrok

**免费版限制**：
- 需要注册
- 每次重启地址会变
- 有流量限制

---

## 🚀 快速解决

### 当前可用的公网地址

```
地址: https://itchy-cow-91.loca.lt
密码: 120.245.128.162
```

### 快速测试

1. 电脑浏览器访问：https://itchy-cow-91.loca.lt
2. 输入密码：`120.245.128.162`
3. 勾选"7天内记住"
4. 开始测试

---

## 💡 最佳实践

### 开发测试
使用本地地址（方案2）- 最快最稳定

### 外网演示
1. 使用Cloudflare Tunnel（方案3A）- 长期稳定
2. 或使用localtunnel + 密码（方案1）- 快速临时

---

**密码更新时间**: 2026-03-26
**密码有效期**: 7天
**推荐方案**: 本地地址 > Cloudflare > localtunnel
