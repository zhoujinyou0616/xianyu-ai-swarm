#!/bin/bash
# 移动应用连接测试脚本

PROJECT_DIR="D:/GITWORK/xianyu-ai-swarm"
API_BASE="http://192.168.3.106:13000/api/v1"
EXPO_URL="exp://192.168.3.106:19000"

echo "📱 闲鱼AI客服 - 移动应用连接测试"
echo "================================"
date
echo ""

echo "【网络配置】"
echo "  本机IP: 192.168.3.106"
echo "  后端API: $API_BASE"
echo "  Expo地址: $EXPO_URL"
echo ""

# 测试1: 后端API可访问性
echo "【1/5】测试后端API可访问性"
if curl -s --max-time 5 "http://192.168.3.106:13000/health" | grep -q "healthy"; then
    echo "  ✓ 后端API可以从局域网访问"
else
    echo "  ✗ 后端API无法访问"
    echo "  建议: 检查防火墙设置，确保13000端口允许局域网访问"
fi
echo ""

# 测试2: CORS配置
echo "【2/5】测试CORS配置"
cors_test=$(curl -s -I -X OPTIONS "$API_BASE/messages" \
    -H "Origin: http://localhost:19006" \
    -H "Access-Control-Request-Method: GET" 2>/dev/null)

if echo "$cors_test" | grep -qi "access-control"; then
    echo "  ✓ CORS配置正常"
else
    echo "  ✗ CORS配置可能有问题"
fi
echo ""

# 测试3: 移动端登录
echo "【3/5】测试移动端登录"
mobile_login=$(curl -s -X POST "$API_BASE/auth/login" \
    -H "Content-Type: application/json" \
    -d '{"username":"admin","password":"admin123"}')

if echo "$mobile_login" | grep -q "access_token"; then
    TOKEN=$(echo "$mobile_login" | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)
    echo "  ✓ 移动端登录成功"
    echo "  Token: ${TOKEN:0:30}..."
else
    echo "  ✗ 移动端登录失败"
    echo "  响应: $mobile_login"
    TOKEN=""
fi
echo ""

# 测试4: 配对码生成（移动端关键功能）
echo "【4/5】测试配对码生成（移动端关键功能）"
if [ -n "$TOKEN" ]; then
    echo '{"label":"移动端测试设备"}' > /tmp/mobile-pair-test.json
    pair_result=$(curl -s -X POST "$API_BASE/browser-agents/pairings" \
        -H "Content-Type: application/json" \
        -H "Authorization: Bearer $TOKEN" \
        -d @/tmp/mobile-pair-test.json)

    if echo "$pair_result" | grep -q "pair_code"; then
        PAIR_CODE=$(echo "$pair_result" | grep -o '"pair_code":"[^"]*' | cut -d'"' -f4)
        echo "  ✓ 配对码生成成功"
        echo "  配对码: $PAIR_CODE"
        echo ""
        echo "  在手机上使用以下命令配对:"
        echo "  python services/browser_agent/runner.py \\"
        echo "    --api-base-url http://192.168.3.106:13000 \\"
        echo "    --pair-code $PAIR_CODE"
    else
        echo "  ✗ 配对码生成失败"
        echo "  响应: $pair_result"
        echo ""
        echo "  可能原因:"
        echo "  1. Token无效 - 需要重新登录"
        echo "  2. 网络问题 - 检查手机和电脑是否在同一WiFi"
        echo "  3. API地址错误 - 确认移动端配置为 $API_BASE"
    fi
else
    echo "  ✗ 无法测试配对码生成（无有效Token）"
fi
echo ""

# 测试5: 设备列表获取
echo "【5/5】测试设备列表获取"
if [ -n "$TOKEN" ]; then
    devices_result=$(curl -s -X GET "$API_BASE/browser-agents/devices" \
        -H "Authorization: Bearer $TOKEN")

    if echo "$devices_result" | grep -q "devices"; then
        device_count=$(echo "$devices_result" | grep -o '"devices":\[[^]]*\]' | grep -o '{}' | wc -l)
        echo "  ✓ 设备列表获取成功"
        echo "  当前设备数: $device_count"
    else
        echo "  ✗ 设备列表获取失败"
    fi
else
    echo "  ✗ 无法测试设备列表（无有效Token）"
fi
echo ""

# 移动端连接指南
echo "================================"
echo "【移动端连接指南】"
echo ""
echo "1. 确保手机和电脑在同一WiFi网络"
echo ""
echo "2. 在手机Expo Go中输入地址:"
echo "   $EXPO_URL"
echo ""
echo "3. 应用启动后，在登录界面输入:"
echo "   API地址: $API_BASE"
echo "   用户名: admin"
echo "   密码: admin123"
echo ""
echo "4. 如果遇到'生成失败'错误:"
echo "   a) 检查Token是否保存（参考 MOBILE-DEBUG-GUIDE.md）"
echo "   b) 清除Expo Go应用数据"
echo "   c) 重新连接和登录"
echo "   d) 等待5-10秒让Token保存"
echo ""
echo "5. 测试网络连接:"
echo "   在手机浏览器中访问:"
echo "   http://192.168.3.106:13000/health"
echo "   应该显示: {\"status\":\"healthy\"}"
echo ""
echo "================================"
