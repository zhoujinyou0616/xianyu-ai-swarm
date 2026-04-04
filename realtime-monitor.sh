#!/bin/bash
# 持续监控服务状态和错误日志

echo "========================================="
echo "闲鱼AI客服系统 - 实时监控"
echo "开始时间: $(date '+%Y-%m-%d %H:%M:%S')"
echo "========================================="
echo ""

# 服务健康检查
check_health() {
    echo "[$(date '+%H:%M:%S')] 服务健康检查:"
    echo "-----------------------------------"

    # 检查EXPO前端
    if netstat -ano | grep -q "13001.*LISTENING"; then
        echo "✅ EXPO前端 (13001) - 运行中"
        # 测试HTTP响应
        http_code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:13001 2>/dev/null)
        if [ "$http_code" = "200" ]; then
            echo "   └─ HTTP响应: $http_code ✓"
        fi
    else
        echo "❌ EXPO前端 (13001) - 未运行"
    fi

    # 检查后端API
    if netstat -ano | grep -q "13000.*LISTENING"; then
        echo "✅ 后端API (13000) - 运行中"
        # 测试API响应
        api_code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:13000/docs 2>/dev/null)
        if [ "$api_code" = "200" ]; then
            echo "   └─ API文档: $api_code ✓"
        fi
    else
        echo "❌ 后端API (13000) - 未运行"
    fi

    echo ""
}

# 检查错误日志
check_errors() {
    local found_errors=0

    # 检查EXPO日志
    if [ -f "xianyu-ai-app/expo-realtime.log" ]; then
        expo_errors=$(tail -20 xianyu-ai-app/expo-realtime.log 2>/dev/null | grep -i "error\|fail\|exception" | wc -l)
        if [ "$expo_errors" -gt 0 ]; then
            echo "⚠️  发现 EXPO 错误日志:"
            tail -20 xianyu-ai-app/expo-realtime.log | grep -i "error\|fail\|exception"
            found_errors=1
        fi
    fi

    return $found_errors
}

# 主监控循环
counter=0
while true; do
    clear
    check_health

    # 每5分钟显示一次错误摘要
    if [ $((counter % 12)) -eq 0 ]; then
        echo "错误日志摘要 (最近5分钟):"
        echo "-----------------------------------"
        if ! check_errors; then
            echo "✅ 未发现错误"
        fi
        echo ""
    fi

    echo "监控运行中... (按 Ctrl+C 停止)"
    echo "刷新间隔: 25秒 | 已运行: $((counter * 25 / 60)) 分钟"
    echo ""

    counter=$((counter + 1))
    sleep 25
done
