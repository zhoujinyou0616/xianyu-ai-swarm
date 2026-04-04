#!/bin/bash
# 快速启动脚本（本地开发）

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "🚀 启动闲鱼 AI 后端 API..."
echo ""
echo "📍 API: http://localhost:13000"
echo "📖 文档: http://localhost:13000/docs"
echo ""
echo "按 Ctrl+C 停止"
echo ""

# 检查虚拟环境
if [ ! -d "venv" ]; then
    echo "📦 创建虚拟环境..."
    python -m venv venv
fi

# 激活虚拟环境
source venv/bin/activate

# 安装依赖（如果需要）
if [ ! -f "venv/.installed" ]; then
    echo "📦 安装依赖..."
    pip install -q -r requirements.txt
    touch venv/.installed
fi

# 启动 API
uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 --reload
