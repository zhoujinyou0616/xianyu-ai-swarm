@echo off
chcp 65001 >nul
echo ================================================
echo   获取你的IP地址和端口信息
echo ================================================
echo.
for /f "tokens=2 delims=:" %%a in ('ipconfig ^| findstr /c:"IPv4"') do (
    set IP=%%a
    set IP=!IP: =!
    echo   【你的IP地址】: !IP!
    echo.
    echo ================================================
    echo   确认的端口信息
    echo ================================================
    echo.
    echo   后端API端口: 13000
    echo   Expo开发端口: 19000
    echo.
    echo   ⚠️ 重要: 端口是13000，不是13001！
    echo.
    echo ================================================
    echo   在手机上使用的完整地址
    echo ================================================
    echo.
    echo   1. Expo连接地址:
    echo      exp://!IP!:19000
    echo.
    echo   2. API登录地址:
    echo      http://!IP!:13000/api/v1
    echo.
    echo   3. 健康检查地址:
    echo      http://!IP!:13000/health
    echo.
    echo ================================================
    echo   测试账号
    echo ================================================
    echo.
    echo   用户名: admin
    echo   密码: admin123
    echo.
    echo ================================================
    echo   验证连接
    echo ================================================
    echo.
    echo   在手机浏览器中访问:
    echo   http://!IP!:13000/health
    echo.
    echo   应该显示: {"status":"healthy"}
    echo.
    echo ================================================
    goto :end

:end
pause
