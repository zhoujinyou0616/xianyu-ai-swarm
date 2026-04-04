@echo off
echo ===================================================
echo   GitHub SSH 密钥自动配置助手
echo ===================================================
echo.

REM 步骤1: 复制SSH公钥到剪贴板
echo [1/3] 正在复制SSH公钥到剪贴板...
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILG904DpuhIYLruJbwx9C318QTZZBscvrrII+70vtaqx xianyu-ai-dev@LAPTOP-LREL6DRR | clip
echo ✓ 公钥已复制到剪贴板
echo.

REM 步骤2: 打开GitHub SSH设置页面
echo [2/3] 正在打开GitHub SSH设置页面...
start https://github.com/settings/keys
echo ✓ 浏览器已打开
echo.

REM 步骤3: 显示操作指引
echo [3/3] 请按以下步骤操作：
echo.
echo ┌──────────────────────────────────────────────┐
echo │  1. 在打开的网页中点击 "New SSH key"        │
echo │  2. Title 填写: xianyu-ai-dev                │
echo │  3. Key 粘贴 (Ctrl+V) 已复制的公钥          │
echo │  4. 点击 "Add SSH key"                       │
echo └──────────────────────────────────────────────┘
echo.
echo 完成后，在此窗口按任意键继续...
pause >nul

REM 测试SSH连接
echo.
echo ===================================================
echo   正在测试SSH连接...
echo ===================================================
ssh -o StrictHostKeyChecking=no -T git@github.com 2>&1
if %ERRORLEVEL% EQU 1 (
    echo.
    echo ✓ SSH连接成功！密钥配置完成。
) else (
    echo.
    echo ✗ SSH连接失败。请检查：
    echo   1. 密钥是否正确添加到GitHub
    echo   2. 私钥文件是否存在: %USERPROFILE%\.ssh\id_ed25519
)
echo.
pause
