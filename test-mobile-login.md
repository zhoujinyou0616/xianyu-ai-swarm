# 移动端登录调试指南

## 问题：登录失败

### 第一步：查看后端日志

运行以下命令查看后端是否收到登录请求：

```bash
# 实时查看后端日志
tail -f api.log | grep -E "登录|login|用户|密码|ERROR"
```

### 第二步：在手机上测试登录

1. 在 Expo Go 中打开应用
2. 输入用户名：`admin`
3. 输入密码：`admin123`
4. 点击登录

**立即查看后端日志，看是否有新的登录请求记录**

### 第三步：检查 API 地址

在 Expo Go 的登录界面，查看"服务器地址"输入框，应该显示：

```
https://xianyu-ai-1774492571.loca.lt/api/v1
```

**如果不是这个地址，手动修改为上述地址**

### 第四步：测试连接

点击登录界面的"测试连接"或"检查连接"按钮，确认能连接到后端。

### 第五步：在浏览器控制台运行调试脚本

1. 在手机浏览器中打开：http://localhost:19006
2. 打开浏览器开发者工具（F12）
3. 在控制台中粘贴并运行以下代码：

```javascript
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
    } else {
      console.log('\n❌ 登录失败！');
      console.log('错误:', loginData);
    }

  } catch (error) {
    console.error('\n❌ 发生错误:', error);
  }
}

testLogin();
```

### 第六步：查看 Expo Go 日志

在 Expo Go 中：
1. 摇动手机（或双指按住屏幕）
2. 选择 "Debug" 或 "调试"
3. 查看控制台输出
4. 看是否有网络请求错误

---

## 可能的问题和解决方案

### 问题1：后端没有收到登录请求

**原因**：移动端没有使用正确的 API 地址

**解决**：
1. 在登录界面手动修改服务器地址为：`https://xianyu-ai-1774492571.loca.lt/api/v1`
2. 点击"测试连接"确认
3. 重新登录

### 问题2：后端收到请求但返回 401

**原因**：用户名或密码错误

**解决**：
1. 确认用户名：`admin`
2. 确认密码：`admin123`
3. 查看后端日志中的错误信息

### 问题3：网络连接失败

**原因**：手机无法访问公网地址

**解决**：
1. 检查手机网络连接
2. 确保可以访问：https://xianyu-ai-1774492571.loca.lt/health
3. 如果不行，使用本地地址：`http://192.168.1.23:13000/api/v1`

---

## 需要提供的信息

如果问题仍未解决，请提供：

1. **后端日志**：运行 `tail -50 api.log` 的输出
2. **Expo Go 界面截图**：显示登录界面和服务器地址
3. **浏览器控制台日志**：运行上述调试脚本的输出
4. **具体的错误提示**：在手机上显示的任何错误信息

---

## 快速测试命令

```bash
# 测试后端健康状态
curl https://xianyu-ai-1774492571.loca.lt/health

# 测试登录API
curl -X POST https://xianyu-ai-1774492571.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'

# 查看后端日志
tail -f api.log
```
