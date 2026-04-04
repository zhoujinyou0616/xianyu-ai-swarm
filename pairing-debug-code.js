// 在Expo Go调试控制台中执行这些代码

// === 第1步：检查保存的API地址 ===
import AsyncStorage from '@react-native-async-storage/async-storage';

console.log('=== 第1步：检查API地址 ===');
AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl').then(url => {
  console.log('保存的API地址:', url);
  console.log('如果不为null，使用这个地址');
  console.log('如果为null，会使用默认的 http://192.168.3.106:13000/api/v1');
});

// === 第2步：检查Token ===
console.log('=== 第2步：检查Token ===');
AsyncStorage.getItem('xianyu:selfhost:authToken').then(token => {
  if (token) {
    console.log('✓ Token存在，长度:', token.length);
    console.log('Token开头:', token.substring(0, 30) + '...');
  } else {
    console.log('✗ Token不存在！需要重新登录');
  }
});

// === 第3步：完整测试配对码生成 ===
console.log('=== 第3步：完整测试 ===');

// 先替换成你的实际IP地址
const YOUR_IP = '192.168.3.106'; // ← 修改这里！

AsyncStorage.multiGet(['xianyu:selfhost:apiBaseUrl', 'xianyu:selfhost:authToken'])
  .then(values => {
    const [apiUrl, token] = values;
    const baseUrl = apiUrl[1] || `http://${YOUR_IP}:13000/api/v1`;

    console.log('使用的API地址:', baseUrl);
    console.log('Token状态:', token[1] ? '存在' : '不存在');

    if (!token[1]) {
      throw new Error('Token不存在，请先登录');
    }

    const url = baseUrl + '/browser-agents/pairings';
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
  .then(response => {
    console.log('HTTP状态码:', response.status);
    return response.json();
  })
  .then(data => {
    console.log('完整响应:', data);

    if (data.device && data.device.pair_code) {
      console.log('✓✓✓ 成功！配对码:', data.device.pair_code);
      console.log('配对码有效期:', data.device.pair_code_expires_at);
    } else if (data.detail) {
      console.error('✗✗✗ 失败:', data.detail);
    } else {
      console.error('✗✗✗ 未知响应');
    }
  })
  .catch(error => {
    console.error('✗✗✗ 错误:', error.message);
    console.error('完整错误:', error);
  });
