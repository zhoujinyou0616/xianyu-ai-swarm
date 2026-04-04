#!/bin/bash
# 实时监控状态报告

echo "🔍 闲鱼AI客服系统 - 监控报告"
echo "================================"
date
echo ""

# 1. 服务状态
echo "【服务状态】"
if curl -s http://localhost:13000/health | grep -q "healthy"; then
    echo "  ✓ 后端API: 运行正常"
else
    echo "  ✗ 后端API: 异常"
fi

if netstat -ano 2>/dev/null | grep -q ":13000.*LISTENING" || ss -tuln 2>/dev/null | grep -q ":13000"; then
    echo "  ✓ 端口13000: 正常监听"
else
    echo "  ✗ 端口13000: 未监听"
fi

if ps aux 2>/dev/null | grep -v grep | grep -q "expo start" \
   || ps aux 2>/dev/null | grep -v grep | grep -q "expo-server"; then
    echo "  ✓ Expo服务: 运行中"
else
    echo "  - Expo服务: 未运行"
fi

echo ""

# 2. 最近错误统计
echo "【最近5分钟错误统计】"
if [ -f "api.log" ]; then
    error_count=$(tail -n 300 api.log 2>/dev/null | grep -ci "error\|exception\|failed" || echo "0")
    echo "  错误总数: $error_count"

    echo ""
    echo "【最新错误】"
    tail -n 100 api.log 2>/dev/null | grep -i "error\|exception" | tail -n 5 | while read line; do
        echo "  $line"
    done
fi

echo ""

# 3. 配对码功能测试
echo "【配对码功能快速测试】"
TOKEN=$(curl -s -X POST http://localhost:13000/api/v1/auth/login \
    -H "Content-Type: application/json" \
    -d '{"username":"admin","password":"admin123"}' \
    | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

if [ -n "$TOKEN" ]; then
    echo '{"label":"监控测试"}' > /tmp/test-pair.json
    pair_result=$(curl -s -X POST http://localhost:13000/api/v1/browser-agents/pairings \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer $TOKEN" \
        -d @/tmp/test-pair.json)

    if echo "$pair_result" | grep -q "pair_code"; then
        echo "  ✓ 配对码生成: 正常"
    else
        echo "  ✗ 配对码生成: 异常"
    fi
else
    echo "  ✗ 无法获取认证Token"
fi

echo ""

# 4. 数据库状态
echo "【数据库状态】"
db_files=$(ls *.db 2>/dev/null | wc -l)
if [ $db_files -gt 0 ]; then
    echo "  数据库文件: $db_files 个"
    ls -lh *.db 2>/dev/null | awk '{print "    " $9 " - " $5}'
else
    echo "  未找到数据库文件"
fi

echo ""

# 5. 网络配置
echo "【网络配置】"
echo "  后端地址: http://localhost:13000/api/v1"
echo "  WebSocket: ws://localhost:13000/ws"

# 获取本机IP
if command -v ipconfig >/dev/null 2>&1; then
    ip=$(ipconfig | grep -A 5 "IPv4" | grep -o '[0-9]\{1,3\}\.[0-9]\{1,3\}\.[0-9]\{1,3\}\.[0-9]\{1,3\}' | head -n 1)
    if [ -n "$ip" ]; then
        echo "  局域网IP: http://$ip:13000/api/v1"
    fi
fi

echo ""
echo "================================"
echo "监控持续运行中..."
echo "按 Ctrl+C 停止"
