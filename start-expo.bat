@echo off
echo ========================================
echo 启动 EXPO 开发服务器
echo ========================================
echo.

echo [1] 检查 Node.js 版本...
for /f "tokens=*" %%i in ('node -v') do set NODE_VERSION=%%i
echo 当前 Node.js 版本: %NODE_VERSION%

echo %NODE_VERSION% | findstr "v20" >/dev/null
if errorlevel 1 (
    echo.
    echo ❌ 错误: 需要 Node.js 20.x LTS
    echo 当前版本: %NODE_VERSION%
    echo.
    echo 请运行以下命令切换版本:
    echo   nvm use 20.11.0
    echo.
    pause
    exit /b 1
)

echo ✅ Node.js 版本正确
echo.

echo [2] 清理旧进程...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr :13001 ^| findstr LISTENING') do (
    taskkill /F /PID %%a 2>/dev/null
)
echo 端口 13001 已清理
echo.

echo [3] 启动 EXPO 开发服务器...
echo 项目目录: D:\gitwork\xianyu-ai-swarm\xianyu-ai-app
echo 端口: 13001
echo API地址: http://192.168.3.106:13000/api/v1
echo.
echo ========================================
echo 服务器启动中...
echo 按 Ctrl+C 停止服务器
echo ========================================
echo.

cd /d D:\gitwork\xianyu-ai-swarm\xianyu-ai-app
npm start
