# 构建开发版APK指南

由于Expo Go版本兼容问题，我们需要构建一个自定义开发版本。

## 方法1：使用Expo Go（推荐尝试）

1. 确保手机和电脑同一WiFi
2. 电脑上运行：
   ```bash
   cd xianyu-ai-app
   npx expo start --lan
   ```
3. 手机Expo Go扫描二维码

## 方法2：构建开发APK

### 步骤1：安装EAS CLI
```bash
npm install -g eas-cli
```

### 步骤2：登录Expo
```bash
eas login
```

### 步骤3：构建APK
```bash
cd xianyu-ai-app
eas build --profile development --platform android
```

### 步骤4：安装APK
构建完成后，下载APK并安装到手机

## 方法3：使用网页版（临时方案）

如果只是测试后端，可以：
1. 在电脑浏览器打开：http://192.168.1.23:13000/docs
2. 使用API文档测试所有功能

## 后端测试地址

- API文档：http://192.168.1.23:13000/docs
- 登录接口：http://192.168.1.23:13000/api/v1/auth/login
- 健康检查：http://192.168.1.23:13000/health
