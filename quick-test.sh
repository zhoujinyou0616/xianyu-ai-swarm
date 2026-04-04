#!/bin/bash
# 快速测试脚本

echo "====== 测试1：后端健康检查 ======"
curl -s https://xianyu-ai-1774492571.loca.lt/health
echo -e "\n"

echo "====== 测试2：登录API ======"
curl -s -X POST https://xianyu-ai-1774492571.loca.lt/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"admin123"}'
echo -e "\n"

echo "====== 测试3：查看后端进程 ======"
ps aux | grep uvicorn | grep -v grep
echo -e "\n"

echo "====== 测试4：查看端口 ======"
netstat -ano | findstr ":13000"
echo -e "\n"

echo "====== 测试5：最新的后端日志 ======"
tail -20 api.log
