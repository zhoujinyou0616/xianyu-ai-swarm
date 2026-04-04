@echo off
echo ========================================
echo 闲鱼AI客服 - Node.js 环境修复工具
echo ========================================
echo.

echo [步骤 1/4] 检查当前 Node.js 版本...
node -v
echo.

echo [步骤 2/4] 下载 nvm-windows...
if not exist "%USERPROFILE%\Downloads\nvm-setup.exe" (
    echo 正在下载 nvm-windows...
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/coreybutler/nvm-windows/releases/download/1.1.12/nvm-setup.exe' -OutFile '%USERPROFILE%\Downloads\nvm-setup.exe'"
    echo 下载完成: %USERPROFILE%\Downloads\nvm-setup.exe
) else (
    echo nvm-windows 已下载
)
echo.

echo [步骤 3/4] 安装 Node.js 20 LTS...
echo 请手动运行安装程序: %USERPROFILE%\Downloads\nvm-setup.exe
echo 安装完成后，在新终端运行:
echo   nvm install 20.11.0
echo   nvm use 20.11.0
echo.

echo [步骤 4/4] 重启开发服务器...
echo 切换到 Node 20 后，运行此脚本:
cd /d D:\gitwork\xianyu-ai-swarm\xianyu-ai-app
call start-expo.bat
echo.

echo ========================================
echo 完成！请按照上述步骤操作
echo ========================================
pause
