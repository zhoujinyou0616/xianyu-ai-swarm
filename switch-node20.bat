@echo off
echo ========================================
echo 切换到 Node.js 20 并启动 EXPO
echo ========================================
echo.

echo [1] 切换 Node.js 版本...
call nvm use 20.11.0
if errorlevel 1 (
    echo.
    echo ❌ Node.js 20 未安装
    echo 请先运行: nvm install 20.11.0
    echo.
    pause
    exit /b 1
)

echo [2] 验证版本...
node -v
echo.

echo [3] 清理 npm 缓存...
call npm cache clean --force
echo.

echo [4] 重启 EXPO 开发服务器...
call start-expo.bat
