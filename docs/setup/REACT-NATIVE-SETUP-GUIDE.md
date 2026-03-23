# React Native Android 开发环境搭建指南

**创建时间**: 2026-03-23 11:02
**目标**: 搭建 React Native Android 开发环境

---

## 一、环境要求

### 必需工具
- ✅ Node.js (v18+) - 已安装 v23.11.0
- ✅ Java JDK 8+ - 已安装 1.8.0_341
- ❌ Android Studio + Android SDK - **需要安装**
- ❌ React Native CLI - **需要安装**

---

## 二、安装步骤

### Step 1: 安装 Android Studio

**下载地址**: https://developer.android.com/studio

**安装步骤**:
1. 下载 Android Studio (Mac 版)
2. 打开 DMG 文件，拖动到 Applications
3. 打开 Android Studio，完成初始设置
4. 进入欢迎页面，点击 "More Actions" → "SDK Manager"

**安装 SDK 组件**:
- Android SDK Platform 33 (或更高)
- Android SDK Build-Tools 33.0.0
- Android SDK Platform-Tools
- Android Emulator (可选)
- Intel x86 Emulator Accelerator (HAXM) (可选)

### Step 2: 设置环境变量

**方法 1: 使用配置脚本**
```bash
# 运行配置脚本
chmod +x ANDROID-ENV-SETUP.sh
./ANDROID-ENV-SETUP.sh

# 添加到 ~/.zshrc
echo 'export ANDROID_HOME=$HOME/Library/Android/sdk' >> ~/.zshrc
echo 'export PATH=$PATH:$ANDROID_HOME/emulator' >> ~/.zshrc
echo 'export PATH=$PATH:$ANDROID_HOME/platform-tools' >> ~/.zshrc
source ~/.zshrc
```

**方法 2: 手动添加**
```bash
# 编辑 ~/.zshrc
nano ~/.zshrc

# 添加以下内容：
export ANDROID_HOME=$HOME/Library/Android/sdk
export ANDROID_SDK_ROOT=$HOME/Library/Android/sdk
export PATH=$PATH:$ANDROID_HOME/emulator
export PATH=$PATH:$ANDROID_HOME/platform-tools
export PATH=$PATH:$ANDROID_HOME/cmdline-tools/latest/bin

# 保存并生效
source ~/.zshrc
```

### Step 3: 验证安装

```bash
# 验证 Android SDK
adb version
# 预期输出: Android Debug Bridge version x.x.x

# 验证环境变量
echo $ANDROID_HOME
# 预期输出: /Users/eugene/Library/Android/sdk
```

### Step 4: 安装 React Native CLI

```bash
# 方法 1: 使用 npm
npm install -g react-native-cli

# 方法 2: 使用 npx（推荐，无需全局安装）
npx react-native@latest init MyProject
```

---

## 三、创建项目

### Step 1: 创建 React Native 项目

```bash
# 进入工作目录
cd /Users/eugene/ownerspace

# 创建项目（使用 TypeScript 模板）
npx react-native@latest init XianyuAIApp --template typescript

# 进入项目目录
cd XianyuAIApp
```

### Step 2: 安装核心依赖

```bash
# 导航
npm install @react-navigation/native @react-navigation/bottom-tabs @react-navigation/native-stack
npm install react-native-screens react-native-safe-area-context

# 状态管理
npm install @reduxjs/toolkit react-redux

# 数据请求
npm install @tanstack/react-query axios

# UI 组件库
npm install react-native-paper react-native-vector-icons

# 工具库
npm install date-fns lodash
npm install @react-native-async-storage/async-storage

# WebSocket
npm install react-native-url-polyfill

# 推送通知（稍后安装）
# npm install @react-native-firebase/app @react-native-firebase/messaging
```

### Step 3: 配置 Android 原生

**修改包名**（可选）:
```bash
# 编辑 android/app/build.gradle
applicationId "com.xianyu.ai.app"
```

**添加权限**:
```xml
<!-- android/app/src/main/AndroidManifest.xml -->
<uses-permission android:name="android.permission.INTERNET" />
<uses-permission android:name="android.permission.VIBRATE" />
<uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />
```

### Step 4: 运行项目

```bash
# 启动 Metro Bundler
npm start

# 在另一个终端，运行 Android
npm run android

# 或者使用 react-native 命令
npx react-native run-android
```

---

## 四、Android 模拟器设置

### 创建模拟器

1. 打开 Android Studio
2. 点击 "More Actions" → "Virtual Device Manager"
3. 点击 "Create Device"
4. 选择设备型号（推荐: Pixel 4）
5. 选择系统镜像（推荐: Android 11+）
6. 完成创建

### 启动模拟器

```bash
# 方法 1: 在 Android Studio 中启动
# 点击虚拟设备列表中的播放按钮

# 方法 2: 命令行启动
emulator -avd <模拟器名称>

# 列出所有模拟器
emulator -list-avds
```

---

## 五、真机调试

### 开启开发者模式

1. 进入手机设置
2. 找到 "关于手机"
3. 连续点击 "版本号" 7 次
4. 返回设置，进入 "开发者选项"
5. 开启 "USB 调试"

### 连接手机

```bash
# 连接手机后，验证连接
adb devices

# 预期输出：
# List of devices attached
# <设备ID>    device
```

### 运行应用

```bash
# 在真机上运行
npm run android

# 或者指定设备
adb -s <设备ID> install app-debug.apk
```

---

## 六、常见问题

### 问题 1: ANDROID_HOME 未设置

**解决**:
```bash
# 检查环境变量
echo $ANDROID_HOME

# 如果为空，手动设置
export ANDROID_HOME=$HOME/Library/Android/sdk
source ~/.zshrc
```

### 问题 2: SDK 版本不匹配

**解决**:
```bash
# 打开 SDK Manager
# 安装项目需要的 SDK 版本
# 通常需要: Android 11 (API Level 30) 或更高
```

### 问题 3: Gradle 构建失败

**解决**:
```bash
# 清理 Gradle 缓存
cd android
./gradlew clean

# 重新构建
cd ..
npm run android
```

### 问题 4: Metro Bundler 端口占用

**解决**:
```bash
# 查找占用 8081 端口的进程
lsof -i :8081

# 杀死进程
kill -9 <PID>

# 重启 Metro
npm start -- --reset-cache
```

---

## 七、开发工具推荐

### VS Code 插件
- **ES7+ React/Redux/React-Native snippets**
- **React Native Tools**
- **Prettier - Code formatter**
- **ESLint**
- **TypeScript Hero**

### 调试工具
- **React Native Debugger** - 综合调试工具
- **Flipper** - Facebook 官方调试工具
- **Chrome DevTools** - 网络请求调试

---

## 八、下一步

### 完成环境搭建后：

1. ✅ 创建 React Native 项目
2. ✅ 安装核心依赖
3. ✅ 配置 Android 原生
4. ✅ 运行 Hello World
5. ✅ 开始开发闲鱼 AI 客服 App

---

**文档版本**: v1.0
**最后更新**: 2026-03-23 11:02
**创建者**: AutoClaw 🦞
