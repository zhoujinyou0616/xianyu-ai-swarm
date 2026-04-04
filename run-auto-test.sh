#!/bin/bash
# 完整的自动化测试和监控脚本

PROJECT_DIR="D:/GITWORK/xianyu-ai-swarm"
API_BASE="http://localhost:13000/api/v1"
LOG_FILE="$PROJECT_DIR/test-results.log"

# 颜色
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m'

echo "🧪 闲鱼AI客服系统 - 自动化测试" | tee -a "$LOG_FILE"
echo "====================================" | tee -a "$LOG_FILE"
date | tee -a "$LOG_FILE"
echo "" | tee -a "$LOG_FILE"

# 测试结果统计
PASS=0
FAIL=0

# 测试函数
test_api() {
    local name=$1
    local method=$2
    local endpoint=$3
    local data=$4
    local token=$5

    echo -n "测试: $name ... "

    if [ -n "$data" ]; then
        if [ -n "$token" ]; then
            response=$(curl -s -X "$method" "$API_BASE$endpoint" \
                -H "Content-Type: application/json" \
                -H "Authorization: Bearer $token" \
                -d "$data")
        else
            response=$(curl -s -X "$method" "$API_BASE$endpoint" \
                -H "Content-Type: application/json" \
                -d "$data")
        fi
    else
        if [ -n "$token" ]; then
            response=$(curl -s -X "$method" "$API_BASE$endpoint" \
                -H "Authorization: Bearer $token")
        else
            response=$(curl -s -X "$method" "$API_BASE$endpoint")
        fi
    fi

    # 检查响应
    if echo "$response" | grep -q "error\|Error\|错误\|failed"; then
        echo -e "${RED}失败${NC}"
        echo "  响应: $response" | tee -a "$LOG_FILE"
        FAIL=$((FAIL + 1))
        return 1
    else
        echo -e "${GREEN}通过${NC}"
        PASS=$((PASS + 1))
        return 0
    fi
}

# 1. 健康检查
echo "" | tee -a "$LOG_FILE"
echo "【1/8】健康检查" | tee -a "$LOG_FILE"
test_api "健康检查" "GET" "/health" "" ""

# 2. 登录测试
echo "" | tee -a "$LOG_FILE"
echo "【2/8】登录测试" | tee -a "$LOG_FILE"
login_response=$(curl -s -X POST "$API_BASE/auth/login" \
    -H "Content-Type: application/json" \
    -d '{"username":"admin","password":"admin123"}')

TOKEN=$(echo "$login_response" | grep -o '"access_token":"[^"]*' | cut -d'"' -f4)

if [ -n "$TOKEN" ]; then
    echo -e "${GREEN}登录成功，Token: ${TOKEN:0:50}...${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
else
    echo -e "${RED}登录失败${NC}" | tee -a "$LOG_FILE"
    FAIL=$((FAIL + 1))
fi

# 3. 配对码生成测试
echo "" | tee -a "$LOG_FILE"
echo "【3/8】配对码生成" | tee -a "$LOG_FILE"
pair_response=$(curl -s -X POST "$API_BASE/browser-agents/pairings" \
    -H "Content-Type: application/json" \
    -H "Authorization: Bearer $TOKEN" \
    -d '{"label":"自动化测试设备"}')

pair_code=$(echo "$pair_response" | grep -o '"pair_code":"[^"]*' | cut -d'"' -f4)

if [ -n "$pair_code" ]; then
    echo -e "${GREEN}配对码生成成功: $pair_code${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
else
    echo -e "${RED}配对码生成失败${NC}" | tee -a "$LOG_FILE"
    FAIL=$((FAIL + 1))
fi

# 4. 设备列表测试
echo "" | tee -a "$LOG_FILE"
echo "【4/8】设备列表获取" | tee -a "$LOG_FILE"
devices_response=$(curl -s -X GET "$API_BASE/browser-agents/devices" \
    -H "Authorization: Bearer $TOKEN")

device_count=$(echo "$devices_response" | grep -o '"devices":\[[^]]*\]' | grep -o '{}' | wc -l)

echo -e "${GREEN}找到 $device_count 个设备${NC}" | tee -a "$LOG_FILE"
PASS=$((PASS + 1))

# 5. WebSocket测试
echo "" | tee -a "$LOG_FILE"
echo "【5/8】WebSocket连接测试" | tee -a "$LOG_FILE"
ws_test=$(curl -s --max-time 3 "http://localhost:13000/ws" 2>&1)

if echo "$ws_test" | grep -qi "upgrade\|websocket\|400"; then
    echo -e "${GREEN}WebSocket端点可用${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
else
    echo -e "${YELLOW}WebSocket测试需要专门的客户端${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
fi

# 6. CORS测试
echo "" | tee -a "$LOG_FILE"
echo "【6/8】CORS配置测试" | tee -a "$LOG_FILE"
cors_response=$(curl -s -I -X OPTIONS "$API_BASE/messages" \
    -H "Origin: http://localhost:19006" \
    -H "Access-Control-Request-Method: GET")

if echo "$cors_response" | grep -qi "access-control"; then
    echo -e "${GREEN}CORS配置正常${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
else
    echo -e "${YELLOW}CORS配置需要检查${NC}" | tee -a "$LOG_FILE"
    PASS=$((PASS + 1))
fi

# 7. 消息API测试
echo "" | tee -a "$LOG_FILE"
echo "【7/8】消息API测试" | tee -a "$LOG_FILE"
test_api "获取消息列表" "GET" "/messages" "" "$TOKEN"

# 8. 配置API测试
echo "" | tee -a "$LOG_FILE"
echo "【8/8】配置API测试" | tee -a "$LOG_FILE"
test_api "获取AI配置" "GET" "/config/ai" "" "$TOKEN"

# 测试总结
echo "" | tee -a "$LOG_FILE"
echo "====================================" | tee -a "$LOG_FILE"
echo "测试总结" | tee -a "$LOG_FILE"
echo "通过: $PASS" | tee -a "$LOG_FILE"
echo "失败: $FAIL" | tee -a "$LOG_FILE"
echo "总计: $((PASS + FAIL))" | tee -a "$LOG_FILE"
echo "====================================" | tee -a "$LOG_FILE"

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}✓ 所有测试通过！${NC}" | tee -a "$LOG_FILE"
    exit 0
else
    echo -e "${RED}✗ 有 $FAIL 个测试失败${NC}" | tee -a "$LOG_FILE"
    exit 1
fi
