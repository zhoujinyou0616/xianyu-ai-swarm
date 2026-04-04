// 调试登录脚本
// 在手机浏览器控制台或 Expo Go 调试工具中运行

const API_BASE_URL = 'https://xianyu-ai-1774492571.loca.lt/api/v1';

async function testLogin() {
  console.log('开始测试登录...');
  console.log('API 地址:', API_BASE_URL);

  try {
    // 1. 测试健康检查
    console.log('\n1. 测试健康检查...');
    const healthResponse = await fetch(`${API_BASE_URL}/../health`);
    const healthData = await healthResponse.json();
    console.log('健康检查结果:', healthData);

    // 2. 测试登录
    console.log('\n2. 测试登录...');
    const loginResponse = await fetch(`${API_BASE_URL}/auth/login`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        username: 'admin',
        password: 'admin123'
      })
    });

    console.log('登录响应状态:', loginResponse.status);
    console.log('登录响应头:', Object.fromEntries(loginResponse.headers.entries()));

    const loginData = await loginResponse.json();
    console.log('登录响应数据:', loginData);

    if (loginData.access_token) {
      console.log('\n✅ 登录成功！');
      console.log('Token:', loginData.access_token.substring(0, 50) + '...');
    } else {
      console.log('\n❌ 登录失败！');
      console.log('错误:', loginData);
    }

  } catch (error) {
    console.error('\n❌ 发生错误:', error);
  }
}

// 运行测试
testLogin();
