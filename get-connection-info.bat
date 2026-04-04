@echo off
echo ================================================
echo   移动应用连接信息
echo ================================================
echo.

REM 获取本机IP
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set IP=%%a
    set IP=!IP: =!
)

echo 【网络配置】
echo   本机IP地址: !IP!
echo   后端API地址: http://!IP!:13000/api/v1
echo   Expo连接地址: exp://!IP!:19000
echo.

echo 【服务状态】
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✓ 后端API服务运行正常
) else (
    echo   ✗ 后端API服务未运行
)

netstat -ano | findstr ":19000.*LISTENING" >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✓ Expo开发服务器运行正常
) else (
    echo   ✗ Expo开发服务器未运行
)
echo.

echo 【测试账号】
echo   用户名: admin
echo   密码: admin123
echo.

echo ================================================
echo   手机端连接步骤
echo ================================================
echo.
echo 1. 确保手机和电脑在同一WiFi网络
echo.
echo 2. 打开手机上的 Expo Go 应用
echo.
echo 3. 在 Expo Go 中输入地址:
echo    exp://!IP!:19000
echo.
echo 4. 应用加载后，在登录界面输入:
echo    API地址: http://!IP!:13000/api/v1
echo    用户名: admin
echo    密码: admin123
echo.
echo 5. 登录成功后等待 5-10 秒
echo    让Token正确保存
echo.
echo 6. 进入"浏览器执行器"页面
echo    点击"生成配对码"按钮
echo.
echo ================================================
echo.
echo 【测试网络连接】
echo 在手机浏览器中访问:
echo   http://!IP!:13000/health
echo 应该显示: {"status":"healthy"}
echo.
echo 【遇到问题？】
echo   运行: quick-mobile-fix.bat
echo   查看: MOBILE-PAIRING-FIX.md
echo.
pause
