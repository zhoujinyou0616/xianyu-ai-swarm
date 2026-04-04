#!/bin/bash
echo "=== API连接测试 ==="

# 测试本地API
echo "1. 测试本地API..."
curl -s http://localhost:13000/health && echo " ✓ 后端API正常" || echo " ✗ 后端API失败"

# 测试配对码生成
echo "2. 测试配对码生成..."
curl -s -X POST http://localhost:13000/api/v1/browser-agents/pairings \
  -H "Content-Type: application/json" \
  -d '{"label":"测试设备"}' | head -c 200

echo -e "\n3. 如需测试完整登录流程，请运行："
echo "   curl -X POST http://localhost:13000/api/v1/auth/login \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"username\":\"admin\",\"password\":\"admin123\"}'"
