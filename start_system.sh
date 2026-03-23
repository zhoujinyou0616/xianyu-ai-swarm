#!/bin/bash

# 闲鱼 AI 客服系统 - 一键启动脚本
# 使用方法: ./start_system.sh [test|monitor]

set -e

echo "🦞 闲鱼 AI 客服系统 - 启动脚本"
echo "================================"
echo ""

# 项目目录
PROJECT_DIR="/Users/eugene/ownerspace/xianyu-ai-swarm"
DOCKER_CMD="/Applications/Docker.app/Contents/Resources/bin/docker"

# 进入项目目录
cd "$PROJECT_DIR"

# 1. 检查 Docker
echo "1️⃣ 检查 Docker..."
if ! pgrep -f "Docker Desktop" > /dev/null; then
    echo "  💡 启动 Docker Desktop..."
    open -a Docker
    sleep 10
fi
echo "  ✅ Docker Desktop 运行中"

# 2. 检查 Redis
echo ""
echo "2️⃣ 检查 Redis..."
REDIS_STATUS=$($DOCKER_CMD ps -a --filter "name=redis-xianyu" --format "{{.Status}}")

if [ -z "$REDIS_STATUS" ]; then
    echo "  💡 创建 Redis 容器..."
    $DOCKER_CMD run -d --name redis-xianyu -p 6379:6379 --restart=unless-stopped redis:7-alpine
    sleep 3
elif [[ "$REDIS_STATUS" == *"Up"* ]]; then
    echo "  ✅ Redis 运行中: $REDIS_STATUS"
else
    echo "  💡 启动 Redis 容器..."
    $DOCKER_CMD start redis-xianyu
    sleep 3
fi

# 测试 Redis 连接
REDIS_PING=$($DOCKER_CMD exec redis-xianyu redis-cli ping 2>/dev/null || echo "FAILED")
if [ "$REDIS_PING" == "PONG" ]; then
    echo "  ✅ Redis 连接成功"
else
    echo "  ❌ Redis 连接失败"
    exit 1
fi

# 3. 激活虚拟环境
echo ""
echo "3️⃣ 激活虚拟环境..."
if [ -d "venv" ]; then
    source venv/bin/activate
    echo "  ✅ 虚拟环境已激活"
else
    echo "  ❌ 虚拟环境不存在"
    echo "  💡 正在创建虚拟环境..."
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
fi

# 4. 运行模式选择
echo ""
MODE=${1:-test}

if [ "$MODE" == "test" ]; then
    echo "4️⃣ 运行测试模式..."
    echo ""
    python test_all_agents.py
elif [ "$MODE" == "monitor" ]; then
    echo "4️⃣ 启动监控模式..."
    echo ""
    python xianyu_ai_swarm_main.py --mode=monitor
else
    echo "❌ 未知模式: $MODE"
    echo "💡 使用方法: ./start_system.sh [test|monitor]"
    exit 1
fi

echo ""
echo "================================"
echo "✅ 系统运行完成"
