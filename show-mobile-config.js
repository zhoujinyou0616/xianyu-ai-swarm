// 在Expo Go调试控制台执行这个一键诊断脚本

import AsyncStorage from '@react-native-async-storage/async-storage';

console.log('========================================');
console.log('   Expo Go 配置诊断');
console.log('========================================');

Promise.all([
  AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl'),
  AsyncStorage.getItem('xianyu:selfhost:authToken'),
  AsyncStorage.getItem('xianyu:selfhost:username')
]).then(values => {
  const [apiUrl, token, username] = values;

  console.log('');
  console.log('【当前配置】');
  console.log('API地址:', apiUrl[1] || '未设置（将使用默认地址）');
  console.log('用户名:', username[1] || '未登录');
  console.log('Token:', token[1] ? '✓ 存在 (长度:' + token[1].length + ')' : '✗ 不存在');

  console.log('');
  console.log('【诊断结果】');

  if (!username[1]) {
    console.log('状态: 未登录');
    console.log('建议: 请先登录应用');
  } else if (!token[1]) {
    console.log('状态: Token不存在');
    console.log('建议: 退出登录后重新登录，并等待5-10秒');
  } else {
    console.log('状态: 已登录，Token存在');

    const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';
    console.log('使用的API地址:', baseUrl);
    console.log('');
    console.log('【测试配对码生成】');

    fetch(baseUrl + '/browser-agents/pairings', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token[1]
      },
      body: JSON.stringify({ label: '诊断测试' })
    })
    .then(r => {
      console.log('HTTP状态:', r.status);
      return r.json();
    })
    .then(data => {
      if (data.device && data.device.pair_code) {
        console.log('✓✓✓ 成功！配对码:', data.device.pair_code);
        console.log('');
        console.log('【下一步】');
        console.log('现在可以在应用的"浏览器执行器"页面生成配对码了');
      } else if (data.detail) {
        console.log('✗✗✗ 失败:', data.detail);
        console.log('');
        console.log('【可能原因】');
        console.log('1. API地址不正确');
        console.log('2. 需要退出登录，使用正确的API地址重新登录');
      }
    })
    .catch(err => {
      console.log('✗✗✗ 网络错误:', err.message);
      console.log('');
      console.log('【可能原因】');
      console.log('1. 手机和电脑不在同一WiFi');
      console.log('2. API地址不正确');
      console.log('3. 电脑防火墙阻止连接');
    });
  }

  console.log('');
  console.log('========================================');
});
