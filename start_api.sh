#!/bin/bash
# 闲鱼 AI 客服系统 - API 启动脚本

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ ! -d "venv" ]; then
    echo "❌ 虚拟环境不存在，正在创建..."
    python -m venv venv
    source venv/bin/activate
    pip install -q -r requirements.txt
fi

source venv/bin/activate

echo "🚀 启动闲鱼 AI 客服系统 API..."
echo "📍 地址: http://localhost:13000"
echo "📖 文档: http://localhost:13000/docs"
echo ""

uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 --reload
