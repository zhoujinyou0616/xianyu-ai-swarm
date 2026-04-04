@echo off
setlocal enabledelayedexpansion

echo ================================================
echo   闲鱼AI客服系统 - 自动监控和修复工具
echo ================================================
echo.

REM 检查必要命令
where python >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到Python，请先安装Python
    pause
    exit /b 1
)

where curl >nul 2>&1
if %errorlevel% neq 0 (
    echo [错误] 未找到curl，请先安装curl
    pause
    exit /b 1
)

REM 启动后端服务
echo [1/4] 启动后端服务...
cd /d D:\GITWORK\xianyu-ai-swarm

REM 检查是否已在运行
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo       后端服务已在运行
) else (
    start /B python -m backend.api.main > api.log 2>&1
    echo       后端服务启动中...
    timeout /t 3 /nobreak >nul
)

REM 验证后端启动
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo       [OK] 后端服务运行正常
) else (
    echo       [ERROR] 后端服务启动失败
    echo       请查看 api.log 获取详细信息
    pause
    exit /b 1
)

REM 启动Expo服务（可选）
echo.
echo [2/4] Expo服务 (需要时手动启动)
echo       运行: cd xianyu-ai-app ^&^& npx expo start
echo.

REM 显示配置信息
echo [3/4] 系统配置
echo.
echo   测试账号:
echo     用户名: admin
echo     密码: admin123
echo.
echo   API地址: http://localhost:13000/api/v1
echo   API文档: http://localhost:13000/docs
echo.

REM 启动监控脚本
echo [4/4] 启动自动监控...
echo.
echo ================================================
echo   监控功能已启用
echo ================================================
echo.
echo   自动修复的问题:
echo     - 端口占用
echo     - 数据库锁定
echo     - 模块导入错误
echo     - Expo缓存问题
echo     - JSON语法错误
echo     - WebSocket连接错误
echo.
echo   日志文件:
echo     - api.log (后端日志)
echo     - expo.log (Expo日志)
echo     - test-results.log (测试结果)
echo.
echo   手动命令:
echo     - 查看状态: bash monitor-status.sh
echo     - 运行测试: bash run-auto-test.sh
echo     - 停止监控: kill $(cat monitor.pid)
echo.
echo ================================================
echo.

REM 启动监控脚本（后台运行）
bash auto-monitor.sh &
echo $! > monitor.pid

echo 监控PID: $(cat monitor.pid)
echo.
echo 系统已就绪！按 Ctrl+C 停止监控
echo.

REM 持续显示状态
:loop
cls
echo ================================================
echo   闲鱼AI客服系统 - 实时监控
echo ================================================
echo 时间: %date% %time%
echo.

REM 检查服务状态
echo 【服务状态】
curl -s http://localhost:13000/health >nul 2>&1
if %errorlevel% equ 0 (
    echo   [OK] 后端API
) else (
    echo   [ERROR] 后端API异常
)

netstat -ano | findstr ":13000.*LISTENING" >nul 2>&1
if %errorlevel__ equ 0 (
    echo   [OK] 端口13000
) else (
    echo   [ERROR] 端口13000异常
)

echo.
echo 【最新日志】
powershell -Command "Get-Content api.log -Tail 5"

echo.
echo ================================================
echo   按 Ctrl+C 退出监控
echo ================================================

timeout /t 5 /nobreak >nul
goto loop
