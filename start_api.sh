#!/bin/bash
cd /Users/eugene/ownerspace/xianyu-ai-swarm
source venv/bin/activate

echo "🚀 启动闲鱼 AI 客服系统 API..."
echo "📍 地址: http://localhost:13000"
echo "📖 文档: http://localhost:13000/docs"

uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 --reload
