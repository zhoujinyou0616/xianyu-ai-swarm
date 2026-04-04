#!/bin/bash
# 实时监控服务状态

clear
echo "========================================="
echo "闲鱼AI客服系统 - 服务状态"
echo "========================================="
echo ""

# 检查端口
check_port() {
    local name=$1
    local port=$2
    if netstat -ano | grep -q "$port.*LISTENING"; then
        echo "✅ $name - 端口 $port 正在监听"
    else
        echo "❌ $name - 端口 $port 未启动"
    fi
}

check_port "EXPO前端" "13001"
check_port "后端API" "13000"

echo ""
echo "访问地址:"
echo "  前端测试: http://127.0.0.1:13001/test-connection.html"
echo "  后端文档: http://127.0.0.1:13000/docs"
echo "  EXPO面板: http://127.0.0.1:13001"
echo ""
