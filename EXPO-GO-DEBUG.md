# Expo Go 配对码生成调试 - 分步指南

## 第1步：打开Expo Go调试

1. 在Expo Go应用中
2. **用力摇动手机**（或启用菜单手势）
3. 弹出的菜单中选择 **"Debug"** 或 **"调试"**
4. 会打开一个包含控制台的调试界面

## 第2步：检查保存的API地址

在调试控制台中，**复制粘贴**以下代码并按回车：

```javascript
import AsyncStorage from '@react-native-async-storage/async-storage';
AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl').then(console.log);
```

**记下显示的地址** - 这会告诉我们应用保存了什么API地址

## 第3步：检查Token是否存在

在调试控制台中执行：

```javascript
AsyncStorage.getItem('xianyu:selfhost:authToken').then(t => {
  if (t) {
    console.log('Token存在，长度:', t.length);
  } else {
    console.log('Token不存在！');
  }
});
```

## 第4步：测试API连接

在调试控制台中执行（**先看下面的说明**）：

```javascript
fetch('http://你的IP:13000/health')
  .then(r => r.json())
  .then(console.log)
  .catch(err => console.error('连接失败:', err));
```

**重要**：把 `你的IP` 替换成实际的服务器IP地址

## 第5步：完整测试配对码生成

在调试控制台执行：

```javascript
AsyncStorage.multiGet(['xianyu:selfhost:apiBaseUrl', 'xianyu:selfhost:authToken'])
  .then(values => {
    const [apiUrl, token] = values;
    console.log('API地址:', apiUrl[1]);
    console.log('Token:', token[1] ? '存在' : '不存在');

    if (!token[1]) {
      console.error('错误：Token不存在，需要重新登录');
      return;
    }

    const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';
    const url = baseUrl + '/browser-agents/pairings';

    console.log('请求URL:', url);

    return fetch(url, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token[1]
      },
      body: JSON.stringify({ label: 'Expo Go调试' })
    });
  })
  .then(r => {
    console.log('响应状态:', r.status);
    return r.json();
  })
  .then(data => {
    console.log('完整响应:', data);
    if (data.device && data.device.pair_code) {
      console.log('✓✓✓ 成功！配对码:', data.device.pair_code);
    } else if (data.detail) {
      console.error('✗✗✗ 失败原因:', data.detail);
    }
  })
  .catch(err => {
    console.error('✗✗✗ 错误:', err);
  });
```

## 常见问题和解决方法

### 问题1：显示"Token不存在"

**解决方法**：
1. 关闭调试界面
2. 在应用中退出登录
3. 重新登录
4. **重要：等待5-10秒**让Token保存
5. 重新打开调试，执行第3步检查

### 问题2：显示的API地址是null或错误的

**解决方法**：
1. 退出登录
2. 重新登录时，**手动输入正确的API地址**：
   ```
   http://你的电脑IP:13000/api/v1
   ```
3. 例如：`http://192.168.1.100:13000/api/v1`
4. 不要使用默认的地址

### 问题3：fetch连接失败

**解决方法**：
1. 确认手机和电脑在同一WiFi
2. 在手机浏览器中测试访问：`http://你的电脑IP:13000/health`
3. 如果浏览器也无法访问，检查电脑防火墙设置

### 问题4：显示"401 Unauthorized"

**解决方法**：
1. Token可能过期
2. 退出登录
3. 重新登录获取新Token
4. 等待5-10秒

## 快速诊断检查表

在调试控制台中执行以下检查：

```javascript
// 一键诊断
Promise.all([
  AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl'),
  AsyncStorage.getItem('xianyu:selfhost:authToken'),
  AsyncStorage.getItem('xianyu:selfhost:username')
]).then(values => {
  const [apiUrl, token, username] = values;
  console.log('=== 诊断结果 ===');
  console.log('API地址:', apiUrl[1] || '未设置（使用默认）');
  console.log('用户名:', username[1] || '未登录');
  console.log('Token:', token[1] ? '✓ 存在 (长度:' + token[1].length + ')' : '✗ 不存在');

  if (!token[1]) {
    console.log('');
    console.log('【诊断】Token不存在');
    console.log('【建议】退出登录后重新登录，并等待5-10秒');
  } else if (!apiUrl[1]) {
    console.log('');
    console.log('【诊断】使用默认API地址');
    console.log('【建议】确认默认地址是否正确，或重新登录时手动输入');
  } else {
    console.log('');
    console.log('【诊断】配置看起来正常');
    console.log('【建议】执行第5步完整测试配对码生成');
  }
});
```

## 需要提供的信息

如果以上步骤都无法解决，请提供：

1. **第2步显示的API地址**
2. **第3步的Token检查结果**
3. **第4步的测试结果**
4. **你的电脑实际IP地址**
5. **手机浏览器能否访问** `http://你的电脑IP:13000/health`

---

**记住**：最常见的问题是API地址不正确。应用默认使用 `192.168.3.106`，但你的实际IP可能不同。
