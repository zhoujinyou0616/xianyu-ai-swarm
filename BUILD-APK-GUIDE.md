# 📦 构建独立 APK 指南

## 🎯 目标
生成一个可以独立安装的 Android APK 文件，无需 Expo Go

---

## 方式1：EAS 云构建（推荐，最简单）

### 步骤：

1. **注册/登录 Expo 账号**
   ```bash
   npx expo login
   ```
   - 访问 https://expo.dev 注册（免费）
   - 使用邮箱或 GitHub 登录

2. **配置项目**
   ```bash
   # 已经配置好了，确认一下
   cat eas.json
   ```

3. **开始构建**
   ```bash
   cd xianyu-ai-app
   npm run build:android:apk
   ```

4. **等待完成**
   - 首次构建需要 10-20 分钟
   - 会在后台云端构建
   - 完成后会收到邮件通知

5. **下载 APK**
   - 方式A：从邮件链接下载
   - 方式B：访问 https://expo.dev
     - 进入 "Projects" → 选择项目
     - 点击 "Builds" → 下载 APK

6. **安装到手机**
   - 将 APK 文件传到手机
   - 在手机上点击安装
   - 允许安装未知来源应用

---

## 方式2：本地构建（需要 Android Studio）

### 前置要求：

1. **安装 Android Studio**
   - 下载：https://developer.android.com/studio
   - 安装 Android SDK
   - 安装 Java JDK 17+

2. **配置环境变量**
   ```bash
   ANDROID_HOME=/path/to/Android/Sdk
   JAVA_HOME=/path/to/java17
   ```

3. **构建**
   ```bash
   cd xianyu-ai-app
   eas build --profile preview-apk --local
   ```

---

## 📊 对比

| 方式 | 时间 | 难度 | 要求 |
|------|------|------|------|
| EAS 云构建 | 10-20分钟 | ⭐ 简单 | Expo账号 |
| 本地构建 | 5-10分钟 | ⭐⭐⭐ 复杂 | Android SDK + Java |
| Expo Go | 2分钟 | ⭐ 超简单 | Expo Go app |

---

## 🚀 快速开始（推荐）

**第一次测试**：使用 Expo Go（2分钟）

**正式使用**：使用 EAS 云构建（10分钟）

```bash
# 快速测试
npx expo start --tunnel

# 构建APK
npm run build:android:apk
```

---

## ❓ 常见问题

### Q: EAS 构建失败？
**A**: 检查以下几点：
- Expo 账号是否登录
- 网络连接是否正常
- 项目配置是否正确

### Q: 构建需要多长时间？
**A**:
- 首次构建：15-20分钟（下载依赖）
- 后续构建：5-10分钟

### Q: 免费额度够用吗？
**A**: Expo 免费账号每月有足够的构建次数

---

## 📱 安装后配置

APK 安装后，默认连接地址为：
```
https://xianyu-ai-1774492571.loca.lt
```

如需修改：
1. 在应用设置中找到 "API 地址"
2. 输入新的地址
3. 保存并重启应用

---

**建议**：先用 Expo Go 快速测试，确认功能正常后再构建APK
