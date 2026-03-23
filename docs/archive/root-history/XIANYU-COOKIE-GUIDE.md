# 闲鱼 Cookie 获取指南

## 方法一：浏览器开发者工具（推荐）

### 步骤
1. 打开 Chrome 浏览器
2. 访问 https://www.goofish.com
3. 按 `F12` 打开开发者工具
4. 切换到 `Network`（网络）标签
5. 刷新页面
6. 找到任意请求（如 `mtop.*`）
7. 右键点击请求 → `Copy` → `Copy as cURL`
8. 从 cURL 命令中提取 Cookie 字符串

### 示例
```bash
curl 'https://h5api.m.goofish.com/h5/mtop.idle.trade.pc.message.headinfo/1.0/' \
  -H 'cookie: cookie2=xxx; t=xxx; _tb_token_=xxx; ...'
```

从 `-H 'cookie:` 后面的内容就是完整的 Cookie。

---

## 方法二：使用 EditThisCookie 擴展（更简单）

1. 安装 Chrome 扩展： [EditThisCookie](https://chrome.google.com/webstore/detail/editthiscookie/)
2. 访问 https://www.goofish.com
3. 点击扩展图标
4. 点击 "Export" 导出所有 Cookie
5. 选择 "Header String" 格式
6. 复制导出的内容

---

## ⚠️ 重要提示
- **Cookie 有效期**: 约 20 小时
- **风控机制**: 不要频繁请求
- **滑块验证**: 如果遇到，需要在浏览器中完成验证

---

## 更新 Cookie
```bash
# 更新命令（替换 YOUR_NEW_COOKIE）
curl -X PUT http://localhost:9000/cookie/xianyu_account_1 \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"value":"YOUR_NEW_COOKIE"}'
```
