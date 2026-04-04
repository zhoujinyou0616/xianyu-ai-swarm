#!/bin/bash
# 闲鱼AI客服系统 - 健康监控脚本

echo "🔍 检查服务状态..."
echo ""

# 检查本地API
echo "1️⃣  本地API服务:"
if curl -s http://localhost:13000/health | grep -q "healthy"; then
    echo "   ✅ 运行正常"
else
    echo "   ❌ 服务异常"
fi
echo ""

# 检查公网地址
echo "2️⃣  公网访问:"
if curl -s https://xianyu-ai-test.loca.lt/health | grep -q "healthy"; then
    echo "   ✅ 可访问"
    echo "   🌍 地址: https://xianyu-ai-test.loca.lt"
else
    echo "   ❌ 无法访问"
    echo "   💡 可能需要重启隧道服务"
fi
echo ""

# 检查隧道进程
echo "3️⃣  内网穿透:"
if ps aux | grep -v grep | grep "lt.*13000" > /dev/null; then
    echo "   ✅ 隧道运行中"
else
    echo "   ❌ 隧道未运行"
    echo "   💡 运行: lt --port 13000 --subdomain xianyu-ai-test"
fi
echo ""

# 显示数据库状态
echo "4️⃣  数据库:"
if [ -f "data/xianyu.db" ]; then
    SIZE=$(du -h data/xianyu.db | cut -f1)
    echo "   ✅ 数据库存在 (大小: $SIZE)"
else
    echo "   ❌ 数据库不存在"
fi
echo ""

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "✅ 监控完成"
echo ""
echo "📖 查看完整文档: cat QUICK-REF.md"
echo "🌍 访问API文档: https://xianyu-ai-test.loca.lt/docs"
