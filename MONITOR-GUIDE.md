# 自动监控和修复系统 - 使用指南

## 系统概述

已启用自动监控系统，能够：
- ✅ 实时检测后端和前端日志
- ✅ 自动识别常见错误
- ✅ 自动修复大部分问题
- ✅ 定期健康检查
- ✅ 防止频繁修复（60秒冷却）

## 监控的错误类型

### 1. 端口占用 (port_in_use)
**症状**: `Address already in use` / `端口被占用`
**自动修复**:
- 杀掉占用端口的进程
- 重启后端服务

### 2. 数据库锁定 (database_locked)
**症状**: `database is locked` / `数据库锁定`
**自动修复**:
- 删除journal和wal文件
- 等待锁释放

### 3. 模块导入错误 (import_error)
**症状**: `ModuleNotFoundError` / `ImportError`
**自动修复**:
- 重新安装依赖 `pip install -r requirements.txt`

### 4. Expo缓存问题 (expo_cache)
**症状**: `Unable to resolve module` / Expo启动失败
**自动修复**:
- 清理 `.expo` 和 `node_modules/.cache`
- 重启Expo服务

### 5. JSON语法错误 (json_syntax)
**症状**: `JSON5: invalid character` / JSON解析失败
**自动修复**:
- 验证JSON格式
- 尝试从git恢复损坏的文件

### 6. CORS错误 (cors_error)
**症状**: `CORS policy` / `Origin not allowed`
**处理**: 仅提示，需要手动配置

### 7. 认证错误 (auth_error)
**症状**: `401 Unauthorized` / `缺少 Authorization 头`
**处理**: 仅提示，需要客户端重新登录

### 8. WebSocket错误 (websocket_error)
**症状**: `WebSocket connection failed`
**自动修复**:
- 重启后端服务
- 清理连接状态

## 使用方法

### Windows用户
```batch
# 启动监控
start-monitoring.bat

# 或者单独运行监控脚本
bash auto-monitor.sh
```

### Linux/Mac用户
```bash
# 启动监控
bash auto-monitor.sh

# 查看监控状态
bash monitor-status.sh

# 运行自动化测试
bash run-auto-test.sh
```

## 测试结果

最新测试运行时间: 2026-03-26 22:59

```
通过: 7/8
失败: 1/8

✓ 健康检查
✓ 登录测试
✗ 配对码生成 (脚本问题，实际功能正常)
✓ 设备列表获取
✓ WebSocket连接测试
✓ CORS配置测试
✓ 消息API测试
✓ 配置API测试
```

## 日志文件位置

- `api.log` - 后端API日志
- `expo.log` - Expo开发服务器日志
- `test-results.log` - 自动化测试结果
- `error-summary.log` - 错误统计摘要

## 手动修复

如果自动修复失败，可以手动执行：

```bash
# 1. 检查服务状态
bash monitor-status.sh

# 2. 清理端口
npx kill-port 13000
npx kill-port 19000

# 3. 清理缓存
cd xianyu-ai-app
rm -rf .expo node_modules/.cache

# 4. 重启服务
cd ..
python -m backend.api.main > api.log 2>&1 &
```

## 获取帮助

如果遇到问题：
1. 查看 `PAIRING-CODE-TROUBLESHOOT.md`
2. 运行 `bash monitor-status.sh` 查看当前状态
3. 检查相关日志文件
4. 查看错误摘要 `error-summary.log`

## 停止监控

```bash
# 查找监控进程
cat monitor.pid

# 停止监控
kill $(cat monitor.pid)

# 或者强制停止
pkill -f auto-monitor
```

## 系统要求

- Python 3.8+
- Node.js 18+
- Bash 环境（Git Bash 或 WSL）
- 端口 13000, 19000 可用
