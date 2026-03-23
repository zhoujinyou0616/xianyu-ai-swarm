#!/bin/bash

# 闲鱼 AI 客服系统后端启动脚本

echo "🚀 启动闲鱼 AI 客服系统后端..."

# 进入项目目录
cd /Users/eugene/ownerspace/xianyu-ai-swarm

# 检查 Redis（可选）
echo "🔍 检查 Redis..."
if command -v redis-cli &> /dev/null; then
    if redis-cli ping &> /dev/null; then
        echo "   ✅ Redis 运行中"
    else
        echo "   ⚠️  Redis 未运行，AI Agent 将降级运行"
    fi
else
    echo "   ⚠️  Redis 未安装，AI Agent 将降级运行"
fi

# 检查数据库
echo "🔍 检查数据库..."
if [ -f "./data/xianyu.db" ]; then
    echo "   ✅ 数据库存在"
else
    echo "   📝 创建数据库..."
    python3 -c "from database import *; print('✅ 数据库创建成功')"
fi

# 启动服务
echo ""
echo "🌐 启动 FastAPI 服务..."
echo "   API 文档: http://localhost:13000/docs"
echo "   WebSocket: ws://localhost:13000/ws"
echo ""
echo "按 Ctrl+C 停止服务"
echo ""

uvicorn backend.api.main:app --reload --host 0.0.0.0 --port 13000
