#!/bin/bash
# 闲鱼AI客服系统 - 一键启动公网服务

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║   🚀 闲鱼AI客服系统 - 启动公网服务                      ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""

# 步骤1：检查API服务
echo "1️⃣  检查后端API服务..."
if curl -s http://localhost:13000/health | grep -q "healthy"; then
    echo "   ✅ API服务已运行"
else
    echo "   ⚠️  API服务未运行，正在启动..."
    # 检查虚拟环境
    if [ ! -d "venv" ]; then
        echo "   创建虚拟环境..."
        python -m venv venv
        source venv/bin/activate
        pip install -q -r requirements.txt
    fi

    # 启动API服务
    echo "   启动API服务..."
    nohup uvicorn backend.api.main:app --host 0.0.0.0 --port 13000 > api.log 2>&1 &
    sleep 3

    if curl -s http://localhost:13000/health | grep -q "healthy"; then
        echo "   ✅ API服务启动成功"
    else
        echo "   ❌ API服务启动失败"
        echo "   💡 请手动启动: python -m uvicorn backend.api.main:app --host 0.0.0.0 --port 13000"
        exit 1
    fi
fi
echo ""

# 步骤2：启动内网穿透
echo "2️⃣  启动内网穿透服务..."
echo "   正在启动localtunnel..."

# 停止旧的隧道进程
pkill -f "lt.*13000" 2>/dev/null || true

# 启动新隧道
SUBDOMAIN="xianyu-ai-$(date +%s)"
nohup lt --port 13000 --subdomain $SUBDOMAIN > tunnel.log 2>&1 &
sleep 3

# 获取公网地址
if [ -f "tunnel.log" ]; then
    URL=$(grep "your url is:" tunnel.log | tail -1 | awk '{print $4}')
    if [ -n "$URL" ]; then
        echo "   ✅ 隧道启动成功"
        echo ""
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "   🌍 公网访问地址:"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo "   $URL"
        echo ""
        echo "   📱 API文档: $URL/docs"
        echo "   🔐 测试账号: admin / admin123"
        echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
        echo ""

        # 验证公网访问
        if curl -s "$URL/health" | grep -q "healthy"; then
            echo "   ✅ 公网访问验证成功"
        else
            echo "   ⚠️  公网访问可能需要等待几秒..."
            echo "   💡 请稍后访问: $URL/health"
        fi
    else
        echo "   ❌ 无法获取公网地址"
        echo "   💡 查看日志: cat tunnel.log"
    fi
else
    echo "   ❌ 隧道启动失败"
    echo "   💡 查看日志: cat tunnel.log"
fi
echo ""

# 步骤3：显示管理命令
echo "3️⃣  管理命令:"
echo "   ┌─────────────────────────────────────────────┐"
echo "   │ 查看公网地址: bash show-url.sh              │"
echo "   │ 检查服务状态: bash monitor.sh               │"
echo "   │ 查看API日志:   tail -f api.log              │"
echo "   │ 查看隧道日志:  tail -f tunnel.log           │"
echo "   │ 停止所有服务: pkill -f 'lt|uvicorn'        │"
echo "   └─────────────────────────────────────────────┘"
echo ""

echo "✅ 公网服务启动完成！"
echo ""
echo "📱 现在可以使用手机访问公网地址进行测试"
echo "📖 查看完整文档: cat QUICK-REF.md"
