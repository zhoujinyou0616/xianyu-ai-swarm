@echo off
echo ================================================
echo   移动端配对码问题 - 快速修复工具
echo ================================================
echo.

REM 1. 显示配置信息
echo 【当前网络配置】
echo   本机IP: 192.168.3.106
echo   后端API: http://192.168.3.106:13000/api/v1
echo   Expo地址: exp://192.168.3.106:19000
echo.

REM 2. 测试后端可访问性
echo 【1/4】测试后端服务...
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo   ✓ 后端服务运行正常
) else (
    echo   ✗ 后端服务未运行
    echo   正在启动后端服务...
    cd /d D:\GITWORK\xianyu-ai-swarm
    start /B python -m backend.api.main > api.log 2>&1
    timeout /t 5 /nobreak >nul
)
echo.

REM 3. 测试配对码生成
echo 【2/4】测试配对码生成功能...
curl -s -X POST http://localhost:13000/api/v1/auth/login ^
  -H "Content-Type: application/json" ^
  -d "{\"username\":\"admin\",\"password\":\"admin123\"}" > %TEMP%\login.json

findstr /C:"access_token" %TEMP%\login.json >nul
if %errorlevel% equ 0 (
    echo   ✓ 登录功能正常

    REM 使用文件方式避免Windows命令行引号问题
    echo {"label":"快速测试"} > %TEMP%\pair.json
    curl -s -X POST http://localhost:13000/api/v1/browser-agents/pairings ^
      -H "Content-Type: application/json" ^
      -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJ1c2VyX2lkIjoiNGNkZWUxMzAtMWQzYy00YjhmLThlYmYtZTIzZGNlNjc2Mjg5IiwidXNlcm5hbWUiOiJhZG1pbiIsInJvbGUiOiJvcGVyYXRvciIsImV4cCI6MTc3NTE0MTkzOX0.A4G84llDNAJwRnBNZqj_UhCyDR5dQQmCmb_S7Iuc-tc" ^
      -d @%TEMP%\pair.json > %TEMP%\pair_result.json

    findstr /C:"pair_code" %TEMP%\pair_result.json >nul
    if %errorlevel% equ 0 (
        echo   ✓ 配对码生成功能正常
    ) else (
        echo   ✗ 配对码生成失败
    )
) else (
    echo   ✗ 登录功能异常
)
echo.

REM 4. 显示手机端操作步骤
echo 【3/4】手机端操作步骤
echo.
echo 1. 清除Expo Go应用数据:
echo    手机设置 ^> 应用 ^> Expo Go ^> 存储 ^> 清除数据
echo.
echo 2. 重新连接Expo:
echo    打开Expo Go ^> 输入: exp://192.168.3.106:19000
echo.
echo 3. 登录应用:
echo    API地址: http://192.168.3.106:13000/api/v1
echo    用户名: admin
echo    密码: admin123
echo.
echo 4. 重要: 登录成功后等待5-10秒
echo    让Token正确保存到应用存储
echo.
echo 5. 测试配对码生成:
echo    进入"浏览器执行器"页面
echo    点击"生成配对码"按钮
echo.
echo 6. 验证网络连接:
echo    在手机浏览器访问: http://192.168.3.106:13000/health
echo    应该显示: {"status":"healthy"}
echo.

REM 5. 显示常见问题
echo 【4/4】常见问题诊断
echo.
echo 如果仍然失败，请检查:
echo.
echo 问题1: "Network request failed"
echo 原因: API地址错误或网络不通
echo 解决: 确认手机和电脑在同一WiFi，检查防火墙
echo.
echo 问题2: "缺少 Authorization 头"
echo 原因: Token未保存
echo 解决: 清除应用数据，重新登录，等待5-10秒
echo.
echo 问题3: "生成失败请稍后重试"
echo 原因: 后端连接失败
echo 解决: 在手机浏览器测试后端地址是否可访问
echo.

echo ================================================
echo   诊断完成
echo ================================================
echo.
echo 详细文档: MOBILE-PAIRING-FIX.md
echo 测试脚本: bash test-mobile-connection.sh
echo.
pause
