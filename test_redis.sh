#!/bin/bash

# 闲鱼 AI 客服系统 - Redis 快速测试脚本

echo "🦞 闲鱼 AI 客服系统 - Redis 连接测试"
echo "===================================="
echo ""

# Docker 命令路径
DOCKER_CMD="/Applications/Docker.app/Contents/Resources/bin/docker"

# 检查 Docker 是否运行
echo "1️⃣ 检查 Docker 状态..."
if ! pgrep -f "Docker Desktop" > /dev/null; then
    echo "❌ Docker Desktop 未运行"
    echo "💡 正在启动 Docker Desktop..."
    open -a Docker
    sleep 10
fi
echo "✅ Docker Desktop 运行中"
echo ""

# 检查 Redis 容器状态
echo "2️⃣ 检查 Redis 容器状态..."
REDIS_STATUS=$($DOCKER_CMD ps -a --filter "name=redis-xianyu" --format "{{.Status}}")

if [ -z "$REDIS_STATUS" ]; then
    echo "❌ Redis 容器不存在"
    echo "💡 正在创建 Redis 容器..."
    $DOCKER_CMD run -d --name redis-xianyu -p 6379:6379 --restart=unless-stopped redis:7-alpine
    sleep 3
elif [[ "$REDIS_STATUS" == *"Up"* ]]; then
    echo "✅ Redis 容器运行中: $REDIS_STATUS"
else
    echo "⚠️  Redis 容器已停止: $REDIS_STATUS"
    echo "💡 正在启动 Redis 容器..."
    $DOCKER_CMD start redis-xianyu
    sleep 3
fi
echo ""

# 测试 Redis 连接
echo "3️⃣ 测试 Redis 连接..."
PING_RESULT=$($DOCKER_CMD exec redis-xianyu redis-cli ping)

if [ "$PING_RESULT" == "PONG" ]; then
    echo "✅ Redis 连接成功: $PING_RESULT"
else
    echo "❌ Redis 连接失败"
    exit 1
fi
echo ""

# 获取 Redis 信息
echo "4️⃣ Redis 信息..."
$DOCKER_CMD exec redis-xianyu redis-cli INFO server | grep -E "redis_version|redis_mode|os" | head -3
echo ""

# 测试 Python 连接
echo "5️⃣ 测试 Python 连接..."
if [ -f "redis_config.py" ]; then
    python3 redis_config.py
else
    echo "⚠️  redis_config.py 文件不存在"
fi
echo ""

echo "===================================="
echo "✅ Redis 测试完成！"
echo ""
echo "📖 完整文档:"
echo "   /Users/eugene/ownerspace/xianyu-ai-swarm/XIANYU-REDIS-SETUP.md"
