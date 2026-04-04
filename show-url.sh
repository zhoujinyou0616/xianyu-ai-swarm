#!/bin/bash
# 显示当前公网访问地址

echo "🔍 获取当前公网地址..."
echo ""

# 从tunnel.log读取地址
if [ -f "tunnel.log" ]; then
    URL=$(grep "your url is:" tunnel.log | tail -1 | awk '{print $4}')
    if [ -n "$URL" ]; then
        echo "🌍 当前公网地址:"
        echo "   $URL"
        echo ""
        echo "📱 快速访问:"
        echo "   API文档: $URL/docs"
        echo "   健康检查: $URL/health"
        echo ""
        echo "🔐 测试账号: admin / admin123"
        echo ""
        echo "✅ 地址已复制到剪贴板（如果支持）"
        echo "$URL" | clip 2>/dev/null || true
    else
        echo "❌ 未找到公网地址"
        echo "💡 请先启动隧道: lt --port 13000"
    fi
else
    echo "❌ 隧道日志文件不存在"
    echo "💡 请先启动隧道: lt --port 13000"
fi
