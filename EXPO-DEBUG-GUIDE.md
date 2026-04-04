# 配对码生成失败 - 立即调试指南

## 问题原因分析

后端API工作正常，问题在移动端配置。

### 最可能的原因

**API地址不匹配**：前端默认配置使用 `192.168.3.106`，但你的实际IP可能不同。

## 立即调试步骤（在手机上操作）

### 第1步：打开调试控制台

1. 在Expo Go应用中
2. **摇动手机**
3. 选择 "Debug" 或 "调试"
4. 会打开一个调试控制台

### 第2步：检查保存的配置

在调试控制台中**逐行复制粘贴**以下代码并执行：

```javascript
// 检查保存的API地址
import AsyncStorage from '@react-native-async-storage/async-storage';
AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl').then(console.log);
```

**记下显示的地址**

### 第3步：检查Token

```javascript
// 检查Token是否存在
AsyncStorage.getItem('xianyu:selfhost:authToken').then(t => {
  if (t) {
    console.log('✓ Token存在，长度:', t.length);
  } else {
    console.log('✗ Token不存在或为null');
  }
});
```

### 第4步：获取正确的IP地址

在电脑上运行：
```bash
ipconfig
```

找到"IPv4 地址"，例如：`192.168.1.100`

### 第5步：测试API连接

在调试控制台中（**替换成你的实际IP**）：

```javascript
// 测试健康检查
fetch('http://你的IP:13000/health')
  .then(r => r.json())
  .then(console.log)
  .catch(err => console.error('连接失败:', err));
```

**预期结果**：`{status: "healthy"}`

### 第6步：完整测试配对码生成

```javascript
// 完整测试
AsyncStorage.multiGet(['xianyu:selfhost:apiBaseUrl', 'xianyu:selfhost:authToken'])
  .then(values => {
    const [apiUrl, token] = values;
    console.log('=== 配置检查 ===');
    console.log('API地址:', apiUrl[1]);
    console.log('Token:', token[1] ? '存在' : '不存在');

    if (!token[1]) {
      console.error('✗ Token不存在，需要重新登录');
      return;
    }

    const url = (apiUrl[1] || 'http://192.168.3.106:13000/api/v1') + '/browser-agents/pairings';
    console.log('请求URL:', url);

    return fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token[1]
      },
      body: JSON.stringify({ label: '调试测试' })
    });
  })
  .then(r => {
    console.log('响应状态:', r.status);
    return r.json();
  })
  .then(data => {
    if (data.device && data.device.pair_code) {
      console.log('✓ 配对码生成成功:', data.device.pair_code);
    } else if (data.detail) {
      console.error('✗ 生成失败:', data.detail);
    } else {
      console.error('✗ 未知响应:', data);
    }
  })
  .catch(err => {
    console.error('✗ 请求失败:', err.message);
  });
```

## 根据测试结果修复

### 情况1：显示"Token不存在"
**解决**：
1. 在应用中退出登录
2. 重新登录
3. **等待5-10秒**让Token保存
4. 重新执行第3步检查

### 情况2：显示"连接失败"
**解决**：
1. 确认IP地址正确（第4步）
2. 在手机浏览器测试能否访问 `http://你的IP:13000/health`
3. 如果无法访问，检查：
   - 手机和电脑是否在同一WiFi
   - 电脑防火墙是否允许13000端口

### 情况3：API地址不匹配
**解决**：
1. 退出登录
2. 重新登录时，**手动输入正确的API地址**：
   ```
   http://你的实际IP:13000/api/v1
   ```
3. 例如：`http://192.168.1.100:13000/api/v1`
4. 登录并等待5-10秒

### 情况4：显示"401 Unauthorized"
**解决**：
1. Token可能过期或无效
2. 重新登录获取新Token
3. 等待5-10秒让Token保存

## 快速修复总结

1. **获取电脑IP**：运行 `ipconfig`
2. **退出登录**
3. **重新登录**：
   - API地址：`http://你的IP:13000/api/v1`
   - 用户名：admin
   - 密码：admin123
4. **等待5-10秒**
5. **重新测试配对码生成**

## 仍然无法解决？

请提供以下信息：

1. **调试控制台第2步显示的API地址**
2. **调试控制台第3步的Token检查结果**
3. **调试控制台第5步的测试结果**
4. **你的实际IP地址**（从ipconfig获取）
5. **手机浏览器能否访问** `http://你的IP:13000/health`

---

**提示**：最重要的一步是确认API地址正确。很多用户因为使用默认的`192.168.3.106`而实际IP不同导致失败。
