# 配对码生成失败 - 调试和修复

## 问题分析

### 症状
- 移动端能够连接Expo
- 应用能够启动
- 生成配对码时失败

### 已验证正常
- ✓ 后端API完全正常
- ✓ 配对码生成API工作正常
- ✓ 认证系统正常
- ✓ 测试Token可以成功生成配对码

### 可能原因

#### 1. API地址配置问题
前端默认配置：`http://192.168.3.106:13000/api/v1`

**问题**：如果实际IP不是192.168.3.106，会导致连接失败。

#### 2. Token未正确传递
axios拦截器配置：
- 从AsyncStorage获取token
- 添加到Authorization头
- 但可能token为null或获取失败

#### 3. 网络请求失败
- 手机无法访问电脑的13000端口
- 防火墙阻止连接
- 不在同一WiFi

## 调试步骤

### 第1步：在Expo Go中查看错误

1. 摇动手机
2. 选择"Debug"
3. 查看Console中的错误信息
4. 特别注意：
   - Network Error
   - 401 Unauthorized
   - Connection refused

### 第2步：验证API地址

在Expo Go调试控制台输入：
```javascript
import AsyncStorage from '@react-native-async-storage/async-storage';

// 检查保存的API地址
AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl').then(console.log);

// 检查Token
AsyncStorage.getItem('xianyu:selfhost:authToken').then(t => {
  console.log('Token length:', t ? t.length : 0);
  console.log('Token start:', t ? t.substring(0, 50) : 'null');
});
```

### 第3步：手动测试API调用

在Expo Go调试控制台输入：
```javascript
// 测试健康检查
fetch('http://192.168.3.106:13000/health')
  .then(r => r.json())
  .then(console.log)
  .catch(console.error);

// 测试登录
fetch('http://192.168.3.106:13000/api/v1/auth/login', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({
    username: 'admin',
    password: 'admin123'
  })
})
  .then(r => r.json())
  .then(console.log)
  .catch(console.error);
```

### 第4步：获取正确的本机IP

在电脑上运行：
```bash
ipconfig
```

找到"IPv4 地址"，记下实际的IP地址。

## 修复方案

### 方案1：使用正确的IP地址重新登录

1. 退出登录
2. 在登录界面输入**实际的**API地址
3. 格式：`http://实际IP地址:13000/api/v1`
4. 例如：`http://192.168.1.100:13000/api/v1`
5. 登录并等待5-10秒

### 方案2：修改默认API配置

如果IP地址不同，编辑 `xianyu-ai-app/src/constants/api.ts`：

```typescript
export const API_BASE_URL =
  process.env.EXPO_PUBLIC_API_BASE_URL ?? 'http://实际的IP:13000/api/v1';
```

重启Expo服务。

### 方案3：使用localhost测试（仅限模拟器）

如果使用模拟器而非真机：
```
API地址: http://localhost:13000/api/v1
```

## 常见错误信息及解决方法

### 错误1: "Network request failed"
**原因**：无法连接到API服务器
**解决**：
1. 确认IP地址正确
2. 检查手机和电脑在同一WiFi
3. 测试浏览器能否访问API地址
4. 检查防火墙设置

### 错误2: "401 Unauthorized"
**原因**：Token无效或未传递
**解决**：
1. 重新登录
2. 等待5-10秒让Token保存
3. 检查Token是否正确保存

### 错误3: "生成失败请稍后重试"
**原因**：API调用失败
**解决**：
1. 查看Expo调试控制台的详细错误
2. 验证API地址可访问
3. 检查Token是否有效

## 验证修复

修复后，在Expo Go调试控制台测试：

```javascript
// 完整的配对码生成测试
AsyncStorage.multiGet(['xianyu:selfhost:apiBaseUrl', 'xianyu:selfhost:authToken'])
  .then(values => {
    const [apiUrl, token] = values;
    console.log('API URL:', apiUrl[1]);
    console.log('Token:', token[1] ? 'exists' : 'null');

    if (token[1]) {
      const url = apiUrl[1] + '/browser-agents/pairings';
      return fetch(url, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': 'Bearer ' + token[1]
        },
        body: JSON.stringify({ label: '调试测试' })
      });
    }
  })
  .then(r => r.json())
  .then(data => {
    console.log('配对码生成成功:', data.device.pair_code);
  })
  .catch(err => {
    console.error('配对码生成失败:', err);
  });
```

## 预期成功结果

成功后应该看到：
```json
{
  "message": "配对码已生成，请在电脑执行器输入该配对码",
  "device": {
    "pair_code": "ABC123",
    ...
  }
}
```

## 需要更多信息？

如果以上步骤无法解决问题，请提供：
1. Expo Go调试控制台的完整错误信息
2. API地址和IP地址
3. 是否能通过手机浏览器访问API
4. Token检查结果

---

**最后更新**: 2026-03-26
**状态**: 等待用户提供具体的错误信息
