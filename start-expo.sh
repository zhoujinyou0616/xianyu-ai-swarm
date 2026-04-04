#!/bin/bash
# 闲鱼AI客服 - 启动移动端开发服务器

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR/xianyu-ai-app"

echo "╔══════════════════════════════════════════════════════════╗"
echo "║   📱 启动闲鱼AI客服 - 移动端开发服务器                  ║"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "🔧 正在启动 Expo 开发服务器..."
echo ""

# 检查环境
if [ ! -d "node_modules" ]; then
    echo "📦 正在安装依赖..."
    npm install
fi

# 启动 Expo
echo "✅ 依赖检查完成"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "📱 手机连接方式："
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "方式1：使用 Expo Go app（推荐）"
echo "  1. 在手机上安装 'Expo Go'"
echo "  2. 扫描下方二维码"
echo "  3. 或访问 https://expo.dev/client"
echo ""
echo "方式2：手动输入地址"
echo "  1. 打开 Expo Go"
echo "  2. 点击 'Enter URL manually'"
echo "  3. 输入显示的地址"
echo ""
echo "方式3：同一 WiFi"
echo "  1. 确保手机和电脑在同一 WiFi"
echo "  2. Expo Go 会自动发现设备"
echo ""
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""
echo "🌍 后端API: https://xianyu-ai-1774492571.loca.lt"
echo "🔐 测试账号: admin / admin123"
echo ""
echo "按 Ctrl+C 停止服务器"
echo ""

# 启动 Expo（前台，显示二维码）
npx expo start --tunnel --port 13001
