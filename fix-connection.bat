@echo off
echo === 闲鱼AI客服 - 连接修复工具 ===
echo.

REM 1. 清理Expo缓存
echo [1/4] 清理Expo缓存...
cd xianyu-ai-app
if exist .expo rmdir /s /q .expo
if exist node_modules\.cache rmdir /s /q node_modules\.cache
echo     Expo缓存已清理
cd ..

REM 2. 检查后端服务
echo.
echo [2/4] 检查后端服务...
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% == 0 (
    echo     ✓ 后端服务运行正常
) else (
    echo     ✗ 后端服务未运行，请先启动: python -m backend.api.main
    pause
    exit /b 1
)

REM 3. 获取本机IP
echo.
echo [3/4] 获取本机IP地址...
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set IP=%%a
    set IP=!IP: =!
    echo     !IP!
)

REM 4. 显示配置信息
echo.
echo [4/4] 配置信息
echo ========================================
echo 在手机上使用的API地址:
echo     http://%IP%:13000/api/v1
echo.
echo 测试账号:
echo     用户名: admin
echo     密码: admin123
echo ========================================
echo.
echo 完成后，请在手机上:
echo 1. 打开Expo Go
echo 2. 清除应用数据（设置 ^> 应用 ^> Expo Go ^> 存储 ^> 清除数据）
echo 3. 重新扫描二维码或输入exp://%IP%:19000
echo 4. 使用上述账号登录
echo 5. 进入"浏览器执行器"页面测试配对码生成
echo.
pause
