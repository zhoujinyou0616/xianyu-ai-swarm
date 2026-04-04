# 配对码生成问题排查指南

## 问题症状
- 点击生成配对码时提示call stack错误
- 网络连接失败
- 刷新实时状态失败

## 根本原因
1. **API认证问题**：配对码生成接口需要登录认证
2. **网络配置问题**：API地址配置不正确
3. **前端缓存问题**：Expo缓存可能导致连接问题

## 解决步骤

### 第1步：验证后端服务正常

```bash
# 测试健康检查
curl http://localhost:13000/health

# 应该返回: {"status":"healthy"}
```

### 第2步：验证登录功能

```bash
# 获取测试token
curl -X POST http://localhost:13000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'

# 会返回access_token
```

### 第3步：检查手机端网络配置

在手机上打开Expo Go，确保：

1. **已成功登录**
   - 用户名：`admin`
   - 密码：`admin123`
   - API地址：使用电脑的局域网IP，如 `http://192.168.x.x:13000/api/v1`

2. **检查Token是否保存**
   - 在Expo Go中摇动手机
   - 选择"Debug"
   - 在控制台输入：
   ```javascript
   import AsyncStorage from '@react-native-async-storage/async-storage';
   AsyncStorage.getItem('xianyu:selfhost:authToken').then(console.log);
   ```
   - 应该显示一个很长的JWT token字符串

### 第4步：重置应用缓存（如果Token丢失）

1. **在手机设置中**：
   - 找到Expo Go
   - 存储 → 清除数据
   - 重新打开Expo Go

2. **重新连接和登录**
   - 扫描二维码或手动输入地址
   - 使用测试账号登录
   - 等待5-10秒让token保存

### 第5步：测试配对码生成

登录成功后：
1. 进入"浏览器执行器"页面
2. 点击"生成配对码"按钮
3. 应该显示6位配对码

## 获取正确的API地址

在电脑上运行：
```bash
# Windows
powershell -File check-connection.ps1

# 或手动查看IP
ipconfig
```

找到IPv4地址（如192.168.1.23），然后在手机上使用：
```
http://192.168.1.23:13000/api/v1
```

## 常见错误及解决

### 错误1："缺少 Authorization 头"
**原因**：未登录或token丢失
**解决**：重新登录

### 错误2："Network request failed"
**原因**：API地址错误或手机无法访问电脑
**解决**：
- 确保手机和电脑在同一WiFi
- 检查API地址是否正确
- 在手机浏览器中测试 http://电脑IP:13000/health

### 错误3："call stack size exceeded"
**原因**：可能存在无限递归
**解决**：
- 清除Expo缓存
- 重启开发服务器
- 清除应用数据

## 快速诊断命令

```bash
# 检查后端服务
bash check-api.sh

# 或在Windows上
powershell -File check-connection.ps1
```

## 需要帮助？

如果以上步骤都尝试过仍有问题：
1. 查看expo.log日志
2. 查看api.log日志
3. 在手机Expo Go中开启调试模式查看控制台
