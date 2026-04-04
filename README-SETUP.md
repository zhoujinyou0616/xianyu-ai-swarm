# 闲鱼AI客服 - Node.js 环境修复指南

## 问题诊断

- ❌ 当前 Node.js 版本: v24.14.0 (不兼容)
- ✅ 需要 Node.js 版本: v20.11.0 LTS
- 错误: `TypeError: fetch failed`

## 快速修复（3分钟）

### 方法 1: 自动化脚本（推荐）

```bash
# 1. 运行安装脚本
D:\gitwork\xianyu-ai-swarm\install-node20.bat

# 2. 按照提示手动安装 nvm-windows

# 3. 在新终端安装 Node 20
nvm install 20.11.0

# 4. 运行启动脚本
D:\gitwork\xianyu-ai-swarm\switch-node20.bat
```

### 方法 2: 手动命令

```bash
# 1. 下载 nvm-windows
# https://github.com/coreybutler/nvm-windows/releases/download/1.1.12/nvm-setup.exe

# 2. 安装后运行
nvm install 20.11.0
nvm use 20.11.0

# 3. 验证版本
node -v  # 应显示 v20.11.0

# 4. 启动 EXPO
cd D:\gitwork\xianyu-ai-swarm\xianyu-ai-app
npm start
```

## 启动服务器

```bash
# 使用快捷脚本
D:\gitwork\xianyu-ai-swarm\start-expo.bat

# 或手动启动
cd D:\gitwork\xianyu-ai-swarm\xianyu-ai-app
npm start
```

## 验证成功

启动成功后，你应该看到：

```
› Metro waiting on exp://192.168.x.x:13001
› Scan the QR code above with Expo Go (Android) or the Camera app (iOS)
```

## 访问地址

- **Metro Bundler**: http://localhost:13001
- **Expo DevTools**: http://localhost:13001/debug
- **API服务**: http://192.168.3.106:13000/api/v1

## 常见问题

### Q: nvm 命令不存在？
A: 重启终端或重新安装 nvm-windows

### Q: 端口被占用？
A: 运行 `start-expo.bat` 会自动清理

### Q: 依赖安装失败？
A: 切换 Node 版本后重新安装：
```bash
rm -rf node_modules package-lock.json
npm install
```

## 监控日志

```bash
# 实时查看日志
tail -f D:\gitwork\xianyu-ai-swarm\xianyu-ai-app\expo-realtime.log
```
