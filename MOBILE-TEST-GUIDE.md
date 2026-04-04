# 📱 闲鱼AI客服 - 手机测试指南

## 🌍 当前服务地址

```
后端API: https://xianyu-ai-1774492571.loca.lt
```

---

## 方案1：快速测试（推荐）⚡

### 步骤：

#### 1️⃣ 安装 Expo Go

**Android:**
- Google Play 搜索 "Expo Go"
- 或国内应用商店下载

**iOS:**
- App Store 搜索 "Expo Go"

#### 2️⃣ 启动开发服务器

在项目根目录运行：
```bash
cd xianyu-ai-app
npm start
```

#### 3️⃣ 手机连接

**方式A：扫码（推荐）**
1. 手机打开 Expo Go
2. 扫描终端显示的二维码

**方式B：手动输入**
1. Expo Go 点击 "Enter URL manually"
2. 输入终端显示的 URL（如：exp://xxx.xxx.xxx.xxx:19000）

#### 4️⃣ 开始测试
- 应用会自动加载
- 可以实时看到代码修改（热重载）

---

## 方案2：构建独立APK 📦

### 如果需要独立APK文件：

#### 选项A：使用 EAS 云构建（推荐）

1. **注册 Expo 账号**
   - 访问：https://expo.dev
   - 使用邮箱或 GitHub 注册

2. **登录 Expo**
   ```bash
   cd xianyu-ai-app
   npx expo login
   ```

3. **构建 APK**
   ```bash
   npm run build:android:apk
   ```

4. **下载安装**
   - 构建完成后会收到邮件
   - 或访问：https://expo.dev
   - 下载 APK 文件传到手机安装

#### 选项B：本地构建（需要 Android SDK）

1. **安装依赖**
   - Android Studio
   - Java JDK 17+
   - Android SDK

2. **构建**
   ```bash
   cd xianyu-ai-app
   eas build --profile preview-apk --local
   ```

---

## 🔧 环境配置

已自动创建配置文件：`xianyu-ai-app/.env.local`

```env
EXPO_PUBLIC_API_URL=https://xianyu-ai-1774492571.loca.lt
```

如需修改API地址，编辑此文件。

---

## 🧪 测试账号

```
用户名: admin
密码: admin123
```

---

## 📊 功能测试清单

- [ ] 登录功能
- [ ] 消息列表
- [ ] 发送消息
- [ ] AI 自动回复
- [ ] 客户信息查看
- [ ] 实时通知

---

## ❓ 常见问题

### Q: Expo Go 无法连接？
**A:** 确保手机和电脑在同一 WiFi，或使用隧道模式：
```bash
npm start --tunnel
```

### Q: 应用闪退？
**A:** 检查 API 服务是否正常运行：
```bash
curl https://xianyu-ai-1774492571.loca.lt/health
```

### Q: 需要修改 API 地址？
**A:** 编辑 `xianyu-ai-app/.env.local`，重启开发服务器

---

## 📖 相关文档

- API 文档: https://xianyu-ai-1774492571.loca.lt/docs
- 项目 README: xianyu-ai-app/README.md
- Expo 官方文档: https://docs.expo.dev

---

**建议**：先用方案1快速测试，确认功能正常后再构建独立APK
