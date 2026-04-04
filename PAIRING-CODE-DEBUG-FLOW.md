# 配对码生成失败 - 系统性调试指南

## 📋 完整的调用链

```
用户点击"生成配对码"
  ↓
handleCreatePairing() 被调用
  ↓
client.post('/browser-agents/pairings', {...})
  ↓
axios拦截器触发
  - 获取保存的API地址
  - 获取Token
  - 设置Authorization头
  ↓
发送HTTP请求到后端
  ↓
后端处理并返回
  ↓
前端接收响应
```

## 🔍 分步调试流程

### 在Expo Go调试控制台中执行以下步骤

#### 第1步：检查基础配置

```javascript
import AsyncStorage from '@react-native-async-storage/async-storage';

console.log('=== 第1步：基础配置检查 ===');

Promise.all([
  AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl'),
  AsyncStorage.getItem('xianyu:selfhost:authToken'),
  AsyncStorage.getItem('xianyu:selfhost:username')
]).then(values => {
  const [apiUrl, token, username] = values;

  console.log('API地址:', apiUrl[1] || '未设置');
  console.log('用户名:', username[1] || '未登录');
  console.log('Token:', token[1] ? '✓存在 (长度:' + token[1].length + ')' : '✗不存在');

  if (!token[1]) {
    console.error('❌ 问题：Token不存在！');
    console.log('📝 解决：退出登录后重新登录，等待5-10秒');
    return;
  }

  console.log('✓ 基础配置正常，继续下一步...');
});
```

#### 第2步：测试完整请求

```javascript
console.log('=== 第2步：测试配对码生成请求 ===');

AsyncStorage.multiGet([
  'xianyu:selfhost:apiBaseUrl',
  'xianyu:selfhost:authToken'
]).then(values => {
  const [apiUrl, token] = values;

  if (!token[1]) {
    console.error('❌ Token不存在，无法测试');
    return;
  }

  const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';
  const url = baseUrl + '/browser-agents/pairings';

  console.log('请求URL:', url);
  console.log('Token:', token[1].substring(0, 30) + '...');

  const payload = {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + token[1]
    },
    body: JSON.stringify({
      label: '调试测试'
    })
  };

  console.log('请求体:', payload.body);

  return fetch(url, payload);
})
.then(response => {
  console.log('响应状态码:', response.status);
  console.log('响应头:', response.headers);

  return response.text().then(text => {
    console.log('响应体:', text);
    try {
      return JSON.parse(text);
    } catch {
      return { raw: text };
    }
  });
})
.then(data => {
  console.log('解析后的数据:', data);

  if (data.device && data.device.pair_code) {
    console.log('✅✅✅ 成功！配对码:', data.device.pair_code);
    console.log('📱 配对码有效期:', data.device.pair_code_expires_at);
  } else if (data.detail) {
    console.error('❌ 失败原因:', data.detail);
  } else {
    console.error('❌ 未知响应格式:', data);
  }
})
.catch(error => {
  console.error('❌❌❌ 网络错误:', error.message);
  console.error('完整错误:', error);
});
```

#### 第3步：检查axios配置

```javascript
console.log('=== 第3步：检查axios配置 ===');

// 检查默认baseURL
console.log('默认API_BASE_URL: http://192.168.3.106:13000/api/v1');

AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl').then(savedUrl => {
  console.log('保存的URL:', savedUrl || 'null');
  console.log('实际使用:', savedUrl || 'http://192.168.3.106:13000/api/v1');

  if (savedUrl && savedUrl !== 'http://192.168.3.106:13000/api/v1') {
    console.warn('⚠️ 使用了自定义URL，确认是否正确');
  }
});
```

## 🔧 根据调试结果修复

### 情况A：显示"Token不存在"

**问题**：登录后Token没有保存

**解决步骤**：
1. 在应用中退出登录
2. 重新登录（admin / admin123）
3. **重要：登录成功后等待5-10秒**
4. 不要立即操作
5. 重新执行第1步检查

### 情况B：显示"网络错误"

**问题**：无法连接到API服务器

**解决步骤**：
1. 确认手机和电脑在同一WiFi
2. 在手机浏览器测试：`http://你的电脑IP:13000/health`
3. 如果浏览器也无法访问，检查防火墙设置
4. 确认使用的IP地址正确

### 情况C：显示"401 Unauthorized"

**问题**：Token无效或过期

**解决步骤**：
1. Token可能已过期
2. 退出登录
3. 重新登录获取新Token
4. 等待5-10秒

### 情况D：显示其他API错误

**问题**：后端返回的错误

**根据错误信息处理**：
- "缺少 Authorization 头" → Token问题
- "数据库错误" → 后端问题
- "参数错误" → 请求格式问题

## 🎯 一键完整诊断脚本

```javascript
// 在Expo Go调试控制台执行这个完整脚本

import AsyncStorage from '@react-native-async-storage/async-storage';

console.log('========================================');
console.log('   配对码生成 - 完整诊断');
console.log('========================================');

Promise.all([
  AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl'),
  AsyncStorage.getItem('xianyu:selfhost:authToken'),
  AsyncStorage.getItem('xianyu:selfhost:username')
]).then(values => {
  const [apiUrl, token, username] = values;

  console.log('');
  console.log('【1. 基础配置】');
  console.log('API地址:', apiUrl[1] || '默认:192.168.3.106:13000/api/v1');
  console.log('用户名:', username[1] || '未登录');
  console.log('Token:', token[1] ? '✓存在' : '✗不存在');

  if (!token[1]) {
    console.log('');
    console.log('========================================');
    console.log('诊断结果: Token不存在');
    console.log('========================================');
    console.log('');
    console.log('问题：登录后Token没有保存到AsyncStorage');
    console.log('');
    console.log('解决步骤：');
    console.log('1. 退出登录');
    console.log('2. 重新登录（admin / admin123）');
    console.log('3. 重要：登录成功后等待5-10秒');
    console.log('4. 不要立即操作，让Token保存');
    console.log('5. 重新执行此诊断脚本');
    console.log('');
    console.log('========================================');
    return;
  }

  const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';
  const url = baseUrl + '/browser-agents/pairings';

  console.log('');
  console.log('【2. 请求准备】');
  console.log('完整URL:', url);
  console.log('请求方法: POST');
  console.log('请求体: {"label":"调试测试"}');

  console.log('');
  console.log('【3. 发送请求】');

  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + token[1]
    },
    body: JSON.stringify({ label: '调试测试' })
  });
})
.then(response => {
  console.log('');
  console.log('【4. 响应接收】');
  console.log('HTTP状态:', response.status);
  console.log('状态说明:', response.ok ? '✓成功' : '✗失败');

  return response.text().then(text => {
    try {
      return JSON.parse(text);
    } catch {
      return { status: response.status, raw: text };
    }
  });
})
.then(data => {
  console.log('');
  console.log('【5. 结果分析】');

  if (data.device && data.device.pair_code) {
    console.log('✅✅✅ 配对码生成成功！');
    console.log('');
    console.log('配对码:', data.device.pair_code);
    console.log('有效期:', data.device.pair_code_expires_at);
    console.log('设备ID:', data.device.id);
    console.log('');
    console.log('========================================');
    console.log('诊断结果: 完全正常');
    console.log('========================================');
    console.log('');
    console.log('说明：后端功能正常，前端应该也能正常生成配对码');
    console.log('如果应用中仍然失败，可能是UI更新问题，尝试刷新页面');
  } else if (data.detail) {
    console.log('❌ 配对码生成失败');
    console.log('');
    console.log('错误信息:', data.detail);
    console.log('');
    console.log('========================================');
    console.log('诊断结果: API返回错误');
    console.log('========================================');
    console.log('');
    console.log('可能原因：');
    console.log('1. Token无效或过期');
    console.log('2. API地址不正确');
    console.log('3. 后端处理出错');
    console.log('');
    console.log('建议：');
    console.log('退出登录后重新登录，确认API地址正确');
  } else {
    console.log('❓ 未知响应');
    console.log('');
    console.log('完整响应:', JSON.stringify(data, null, 2));
  }
})
.catch(error => {
  console.log('');
  console.log('❌❌❌ 网络请求失败');
  console.log('');
  console.log('错误类型:', error.name);
  console.log('错误消息:', error.message);
  console.log('');
  console.log('========================================');
  console.log('诊断结果: 网络连接失败');
  console.log('========================================');
  console.log('');
  console.log('可能原因：');
  console.log('1. API地址不正确');
  console.log('2. 手机和电脑不在同一WiFi');
  console.log('3. 电脑防火墙阻止连接');
  console.log('4. 后端服务未运行');
  console.log('');
  console.log('建议：');
  console.log('1. 在手机浏览器测试: http://你的电脑IP:13000/health');
  console.log('2. 检查手机和电脑是否在同一WiFi');
  console.log('3. 确认后端服务正在运行');
});

console.log('');
console.log('========================================');
console.log('正在诊断...');
console.log('========================================');
```

## 📱 在应用中手动触发配对码生成

如果上面的脚本显示成功，但应用中仍然失败：

```javascript
// 在调试控制台手动模拟前端调用

console.log('=== 手动模拟前端调用 ===');

// 模拟axios的行为
AsyncStorage.multiGet([
  'xianyu:selfhost:apiBaseUrl',
  'xianyu:selfhost:authToken'
]).then(values => {
  const [apiUrl, token] = values;

  if (!token[1]) {
    console.error('❌ Token不存在');
    return;
  }

  // 构造请求（完全模拟client.ts的逻辑）
  const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';
  const url = baseUrl + '/browser-agents/pairings';

  console.log('模拟axios.post调用:');
  console.log('  URL:', url);
  console.log('  Method: POST');
  console.log('  Headers: {');
  console.log('    Content-Type: application/json');
  console.log('    Authorization: Bearer ' + token[1].substring(0, 20) + '...');
  console.log('  }');
  console.log('  Body: {"label":"商家电脑浏览器"}');

  return fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': 'Bearer ' + token[1]
    },
    body: JSON.stringify({
      label: '商家电脑浏览器'
    })
  });
})
.then(r => r.json())
.then(data => {
  if (data.device && data.device.pair_code) {
    console.log('✅ 模拟调用成功，配对码:', data.device.pair_code);
    console.log('');
    console.log('这说明：');
    console.log('- Token有效');
    console.log('- API地址正确');
    console.log('- 后端功能正常');
    console.log('');
    console.log('如果应用中仍然失败，问题可能在：');
    console.log('1. 前端组件的state更新');
    console.log('2. Alert显示逻辑');
    console.log('3. 页面跳转逻辑');
  } else {
    console.log('❌ 模拟调用失败:', data.detail || data);
  }
})
.catch(e => console.error('❌ 模拟调用错误:', e));
```

---

## 🎯 下一步

执行完上面的诊断脚本后，请告诉我：

1. **第1步的结果**：Token是否存在
2. **第2步的结果**：HTTP状态码和响应内容
3. **具体的错误信息**（如果有的话）

这样我就能精确定位问题了！
