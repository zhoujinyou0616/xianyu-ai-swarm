# 登录后提示错误 - 问题诊断和修复

## 问题症状

登录成功后，应用提示错误，要求返回首页。

## 可能的原因

### 1. 首页数据加载失败（最可能）

登录后默认进入"消息"页面（MessageListScreen），该页面会自动加载消息列表。如果API调用失败，可能会提示错误。

### 2. Token保存问题

虽然登录成功，但Token可能没有正确保存或传递到API请求中。

### 3. API地址配置错误

保存的API地址可能与实际不匹配。

## 调试步骤

### 在Expo Go中调试

1. **摇动手机**，选择"Debug"
2. 在调试控制台中执行：

```javascript
// 检查登录状态
import AsyncStorage from '@react-native-async-storage/async-storage';

Promise.all([
  AsyncStorage.getItem('xianyu:selfhost:apiBaseUrl'),
  AsyncStorage.getItem('xianyu:selfhost:authToken'),
  AsyncStorage.getItem('xianyu:selfhost:username')
]).then(values => {
  const [apiUrl, token, username] = values;
  console.log('=== 登录状态 ===');
  console.log('API地址:', apiUrl[1]);
  console.log('用户名:', username[1]);
  console.log('Token:', token[1] ? '存在 (长度:' + token[1].length + ')' : '不存在');

  if (!token[1]) {
    console.error('问题：Token不存在！');
    console.log('解决：需要重新登录');
  } else {
    console.log('登录状态正常，测试消息列表API...');

    const baseUrl = apiUrl[1] || 'http://192.168.3.106:13000/api/v1';

    fetch(baseUrl + '/messages', {
      headers: {
        'Authorization': 'Bearer ' + token[1]
      }
    })
    .then(r => {
      console.log('消息列表API响应状态:', r.status);
      return r.json();
    })
    .then(data => {
      console.log('消息列表加载成功:', data);
    })
    .catch(err => {
      console.error('消息列表加载失败:', err.message);
    });
  }
});
```

3. **查看控制台输出**，会告诉我们：
   - Token是否存在
   - API地址是否正确
   - 消息列表API能否正常加载

### 查看应用错误日志

在Expo Go调试界面中，查看Console标签，找到红色的错误信息。

## 解决方案

### 方案1：Token未保存或丢失

如果调试显示Token不存在：

1. **退出登录**
2. **重新登录**
3. **重要：登录成功后等待5-10秒**
   - 让Token正确保存到AsyncStorage
   - 不要立即操作
4. **验证Token已保存**（重新执行上面的调试代码）

### 方案2：API地址错误

如果调试显示的API地址不正确：

1. **退出登录**
2. **重新登录**，手动输入正确的API地址：
   ```
   http://你的电脑IP:13000/api/v1
   ```
3. 确认IP地址：在电脑上运行 `ipconfig`

### 方案3：消息列表API失败

如果调试显示消息列表API调用失败：

这可能是因为：
- 后端消息数据为空
- API路由问题
- 权限问题

**临时解决**：
- 在"我的"页面可以正常使用
- 进入"浏览器执行器"生成配对码

**长期解决**：
检查后端API日志：
```bash
tail -f api.log
```

查看是否有错误信息。

### 方案4：清除应用缓存

如果以上都不行：

1. **清除Expo Go应用数据**
   - 设置 → 应用 → Expo Go → 存储 → 清除数据
2. **重新连接Expo**
   - 输入：`exp://你的电脑IP:19000`
3. **重新登录**
4. **等待5-10秒**

## 预防措施

### 正确的登录流程

1. 输入正确的API地址
2. 输入用户名和密码
3. 点击登录
4. **登录成功后等待5-10秒**
5. 让应用自动跳转到首页
6. 如果出现错误，记录错误信息

### 检查清单

登录前：
- [ ] 手机和电脑在同一WiFi
- [ ] 知道电脑的正确IP地址
- [ ] 后端服务正在运行

登录时：
- [ ] API地址格式正确：`http://IP:13000/api/v1`
- [ ] 用户名和密码正确

登录后：
- [ ] 等待5-10秒
- [ ] 不要立即点击其他按钮
- [ ] 让Token正确保存

## 快速修复命令

```bash
# 1. 检查后端服务
curl http://localhost:13000/health

# 2. 检查消息API
TOKEN=$(curl -s -X POST http://localhost:13000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}' \
  | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

curl http://localhost:13000/api/v1/messages \
  -H "Authorization: Bearer $TOKEN"
```

## 需要更多信息？

请提供：
1. 调试控制台的完整输出
2. 具体的错误提示内容
3. 错误发生在登录后多久
4. 是否能看到底部导航栏（消息、商品、我的）

---

**最常见的原因**：登录后没有等待Token保存，立即跳转到首页导致API调用失败。

**解决方法**：登录成功后等待5-10秒，让Token正确保存后再操作。
