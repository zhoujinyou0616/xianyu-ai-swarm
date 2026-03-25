#!/bin/bash
# 闲鱼 AI 客服系统 - 完整启动脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -d "venv" ]; then
    echo "❌ 虚拟环境不存在，正在创建..."
    python -m venv venv
    source venv/bin/activate
    pip install -q -r requirements.txt
fi

source venv/bin/activate

echo "🦞 闲鱼 AI 客服系统启动中..."
echo ""

# 启动后端 API
echo "1️⃣ 启动后端 API (端口 13000)..."
uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 --reload &
API_PID=$!

sleep 2

echo ""
echo "✅ 系统启动完成！"
echo ""
echo "📍 API 地址: http://localhost:13000"
echo "📖 API 文档: http://localhost:13000/docs"
echo ""
echo "📱 App 启动: cd xianyu-ai-app && npm start"
echo "🖥️  Web 启动: cd xianyu-web && npm run dev"
echo ""
echo "🛑 停止系统: kill $API_PID"
