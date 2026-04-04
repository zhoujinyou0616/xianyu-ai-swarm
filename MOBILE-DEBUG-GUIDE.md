# 移动端调试指南 - Token 问题

## 问题：缺少 Authorization 头

## 原因

AsyncStorage 中的 token 没有被正确保存或读取。

---

## 解决步骤

### 第1步：完全重置应用

1. **在手机设置中找到 Expo Go**
2. **存储 → 清除数据**
3. **重新打开 Expo Go**

### 第2步：重新连接和登录

1. **输入连接地址**：`exp://192.168.1.23:19007`
2. **等待加载完成**
3. **在登录界面输入**：
   - 服务器地址：`http://192.168.1.23:13000/api/v1`
   - 用户名：`admin`
   - 密码：`admin123`
4. **点击登录**
5. **登录成功后，等待5-10秒**
   - 让 token 保存到 AsyncStorage
6. **自动进入消息列表**

---

## 验证 Token 是否保存

### 在 Expo Go 中调试

1. **摇动手机**
2. **选择 "Debug" 或 "调试"**
3. **在控制台中输入**：

```javascript
// 检查 token
import AsyncStorage from '@react-native-async-storage/async-storage';
AsyncStorage.getItem('xianyu:selfhost:authToken').then(console.log);
```

**应该显示一个很长的字符串（JWT token）**

如果显示 `null`，说明 token 没有保存成功。

---

## 手动设置 Token（临时调试）

如果 token 没有自动保存，可以手动设置：

### 第1步：获取 token

在电脑浏览器中访问：
```
http://192.168.1.23:13000/api/v1/auth/login
```

使用以下数据 POST：
```json
{
  "username": "admin",
  "password": "admin123"
}
```

复制返回的 `access_token`

### 第2步：在手机上手动设置

在 Expo Go 调试控制台中：
```javascript
import AsyncStorage from '@react-native-async-storage/async-storage';
AsyncStorage.setItem('xianyu:selfhost:authToken', '你的token');
```

然后刷新应用。

---

## 长期解决方案

### 检查登录成功后的回调

确保 `App.tsx` 中的 `handleAuthenticated` 正确调用了 `persistStoredSession`：

```typescript
const handleAuthenticated = async (payload: {
  apiBaseUrl: string;
  token: string;
  username: string;
}) => {
  await Promise.all([
    persistStoredSession(payload),  // 保存 session
  ]);
  setApiBaseUrl(payload.apiBaseUrl);
  setToken(payload.token);
  setUsername(payload.username);
};
```

---

## 快速修复

**最简单的方法**：

1. 完全关闭 Expo Go
2. 清除数据
3. 重新打开并登录
4. 登录成功后等待10秒
5. 不要立即查看消息，先等待 token 保存

---

## 如果还是不行

提供以下信息：

1. **Expo Go 调试控制台的输出**（运行上面的检查代码）
2. **登录后是否自动跳转到消息列表？**
3. **是否看到任何错误提示？**
