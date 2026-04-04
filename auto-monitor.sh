#!/bin/bash
# 自动监控和修复脚本

LOG_DIR="D:/GITWORK/xianyu-ai-swarm"
API_LOG="$LOG_DIR/api.log"
EXPO_LOG="$LOG_DIR/expo.log"
ERROR_LOG="$LOG_DIR/error-summary.log"

# 颜色定义
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo "🔍 开始监控系统日志..."
echo "按 Ctrl+C 停止监控"
echo "================================"

# 初始化错误计数
declare -A error_counts
declare -A last_fix_time

# 检查并修复特定错误
fix_error() {
    local error_type=$1
    local log_file=$2

    # 防止频繁修复同一个错误（冷却时间：60秒）
    local now=$(date +%s)
    local last_fix=${last_fix_time[$error_type]:-0}
    if [ $((now - last_fix)) -lt 60 ]; then
        return
    fi

    case $error_type in
        "port_in_use")
            echo -e "${YELLOW}[自动修复] 端口被占用，尝试释放端口...${NC}"
            npx kill-port 13000 2>/dev/null
            npx kill-port 19000 2>/dev/null
            sleep 2
            # 重启后端
            cd "$LOG_DIR"
            python -m backend.api.main > api.log 2>&1 &
            echo $! > api.pid
            last_fix_time[$error_type]=$now
            ;;

        "database_locked")
            echo -e "${YELLOW}[自动修复] 数据库锁定，尝试重置...${NC}"
            cd "$LOG_DIR"
            rm -f *.db-journal *.db-wal *.db-shm 2>/dev/null
            sleep 1
            last_fix_time[$error_type]=$now
            ;;

        "import_error")
            echo -e "${YELLOW}[自动修复] 模块导入错误，检查依赖...${NC}"
            cd "$LOG_DIR"
            pip install -q -r requirements.txt 2>/dev/null
            last_fix_time[$error_type]=$now
            ;;

        "expo_cache")
            echo -e "${YELLOW}[自动修复] Expo缓存问题，清理缓存...${NC}"
            cd "$LOG_DIR/xianyu-ai-app"
            rm -rf .expo node_modules/.cache 2>/dev/null
            sleep 2
            last_fix_time[$error_type]=$now
            ;;

        "json_syntax")
            echo -e "${YELLOW}[自动修复] JSON语法错误，验证并修复...${NC}"
            cd "$LOG_DIR"
            python -c "import json; json.load(open('xianyu-ai-app/app.json'))" 2>/dev/null
            if [ $? -ne 0 ]; then
                echo "检测到app.json损坏，尝试恢复..."
                git checkout xianyu-ai-app/app.json 2>/dev/null
            fi
            last_fix_time[$error_type]=$now
            ;;

        "cors_error")
            echo -e "${YELLOW}[检测] CORS错误 - 请检查后端配置${NC}"
            # CORS问题通常不需要自动修复
            ;;

        "auth_error")
            echo -e "${YELLOW}[检测] 认证错误 - 请确认客户端已登录${NC}"
            # 认证错误需要用户操作
            ;;

        "websocket_error")
            echo -e "${YELLOW}[自动修复] WebSocket错误，尝试重启服务...${NC}"
            cd "$LOG_DIR"
            pkill -f "backend.api.main" 2>/dev/null
            sleep 2
            python -m backend.api.main > api.log 2>&1 &
            echo $! > api.pid
            last_fix_time[$error_type]=$now
            ;;

        *)
            echo -e "${YELLOW}[未知错误类型] $error_type${NC}"
            ;;
    esac
}

# 分析日志行并检测错误
analyze_log_line() {
    local line=$1
    local log_file=$2

    # 端口占用
    if echo "$line" | grep -qi "address already in use\|port.*already\|错误.*绑定\|端口.*被占用"; then
        if [ ${error_counts[port_in_use]:-0} -lt 3 ]; then
            echo -e "${RED}❌ 端口占用错误${NC}"
            error_counts[port_in_use]=$((${error_counts[port_in_use]:-0} + 1))
            fix_error "port_in_use" "$log_file"
        fi
    fi

    # 数据库锁定
    if echo "$line" | grep -qi "database.*locked\|sqlite.*locked\|数据库.*锁定"; then
        if [ ${error_counts[database_locked]:-0} -lt 3 ]; then
            echo -e "${RED}❌ 数据库锁定${NC}"
            error_counts[database_locked]=$((${error_counts[database_locked]:-0} + 1))
            fix_error "database_locked" "$log_file"
        fi
    fi

    # 导入错误
    if echo "$line" | grep -qi "ModuleNotFoundError\|ImportError\|No module named"; then
        if [ ${error_counts[import_error]:-0} -lt 3 ]; then
            echo -e "${RED}❌ 模块导入错误${NC}"
            error_counts[import_error]=$((${error_counts[import_error]:-0} + 1))
            fix_error "import_error" "$log_file"
        fi
    fi

    # Expo缓存
    if echo "$line" | grep -qi "expo.*error\|Unable to resolve.*module\|Failed to load"; then
        if [ ${error_counts[expo_cache]:-0} -lt 2 ]; then
            echo -e "${RED}❌ Expo缓存问题${NC}"
            error_counts[expo_cache]=$((${error_counts[expo_cache]:-0} + 1))
            fix_error "expo_cache" "$log_file"
        fi
    fi

    # JSON语法错误
    if echo "$line" | grep -qi "JSON5.*invalid\|SyntaxError.*JSON\|json.*parse.*error"; then
        if [ ${error_counts[json_syntax]:-0} -lt 2 ]; then
            echo -e "${RED}❌ JSON语法错误${NC}"
            error_counts[json_syntax]=$((${error_counts[json_syntax]:-0} + 1))
            fix_error "json_syntax" "$log_file"
        fi
    fi

    # CORS错误
    if echo "$line" | grep -qi "cors\|origin.*not allowed\|CORS policy"; then
        error_counts[cors_error]=$((${error_counts[cors_error]:-0} + 1))
        fix_error "cors_error" "$log_file"
    fi

    # 认证错误
    if echo "$line" | grep -qi "缺少.*Authorization\|401.*unauthorized\|authentication.*failed"; then
        error_counts[auth_error]=$((${error_counts[auth_error]:-0} + 1))
        fix_error "auth_error" "$log_file"
    fi

    # WebSocket错误
    if echo "$line" | grep -qi "websocket.*error\|ws.*failed\|connection.*lost"; then
        if [ ${error_counts[websocket_error]:-0} -lt 3 ]; then
            echo -e "${RED}❌ WebSocket错误${NC}"
            error_counts[websocket_error]=$((${error_counts[websocket_error]:-0} + 1))
            fix_error "websocket_error" "$log_file"
        fi
    fi

    # 通用错误
    if echo "$line" | grep -qi "error\|exception\|failed"; then
        error_counts[general_errors]=$((${error_counts[general_errors]:-0} + 1))
    fi
}

# 主监控循环
monitor_logs() {
    local last_api_size=0
    local last_expo_size=0

    while true; do
        # 检查API日志
        if [ -f "$API_LOG" ]; then
            current_size=$(stat -c%s "$API_LOG" 2>/dev/null || stat -f%z "$API_LOG" 2>/dev/null || echo 0)
            if [ "$current_size" -gt "$last_api_size" ]; then
                new_lines=$(tail -c +$((last_api_size + 1)) "$API_LOG" 2>/dev/null || tail -n 50 "$API_LOG")
                echo "$new_lines" | while IFS= read -r line; do
                    analyze_log_line "$line" "$API_LOG"
                done
                last_api_size=$current_size
            fi
        fi

        # 检查Expo日志
        if [ -f "$EXPO_LOG" ]; then
            current_size=$(stat -c%s "$EXPO_LOG" 2>/dev/null || stat -f%z "$EXPO_LOG" 2>/dev/null || echo 0)
            if [ "$current_size" -gt "$last_expo_size" ]; then
                new_lines=$(tail -c +$((last_expo_size + 1)) "$EXPO_LOG" 2>/dev/null || tail -n 50 "$EXPO_LOG")
                echo "$new_lines" | while IFS= read -r line; do
                    analyze_log_line "$line" "$EXPO_LOG"
                done
                last_expo_size=$current_size
            fi
        fi

        # 定期健康检查（每30秒）
        local now=$(date +%s)
        if [ $((now % 30)) -eq 0 ]; then
            health=$(curl -s http://localhost:13000/health 2>/dev/null)
            if echo "$health" | grep -q "healthy"; then
                echo -e "${GREEN}✓ 后端服务正常${NC}"
            else
                echo -e "${RED}✗ 后端服务异常，尝试重启...${NC}"
                fix_error "port_in_use" "$API_LOG"
            fi
        fi

        sleep 2
    done
}

# 显示错误摘要
show_summary() {
    echo ""
    echo "=== 错误统计摘要 ==="
    for error_type in "${!error_counts[@]}"; do
        count=${error_counts[$error_type]}
        echo "  $error_type: $count 次"
    done
}

# 启动监控
trap show_summary EXIT

echo "监控已启动，正在分析日志..."
echo "检测到的问题将自动修复"
echo ""

monitor_logs
