# GitHub SSH 密钥配置脚本
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  GitHub SSH 密钥快速配置" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""

# SSH公钥
$sshPublicKey = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAILG904DpuhIYLruJbwx9C318QTZZBscvrrII+70vtaqx xianyu-ai-dev@LAPTOP-LREL6DRR"

# 步骤1：复制到剪贴板
Write-Host "[1/3] 复制SSH公钥到剪贴板..." -ForegroundColor Yellow
Set-Clipboard -Value $sshPublicKey
Write-Host "✓ 已复制到剪贴板" -ForegroundColor Green
Write-Host ""

# 步骤2：显示公钥
Write-Host "[2/3] SSH公钥内容：" -ForegroundColor Yellow
Write-Host $sshPublicKey -ForegroundColor White
Write-Host ""

# 步骤3：打开GitHub页面
Write-Host "[3/3] 打开GitHub配置页面..." -ForegroundColor Yellow
Start-Process "https://github.com/settings/ssh/new"
Write-Host "✓ 浏览器已打开" -ForegroundColor Green
Write-Host ""

# 显示操作指引
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  请按以下步骤操作：" -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "1. 在打开的网页中，填写以下信息：" -ForegroundColor White
Write-Host "   - Title: xianyu-ai-dev" -ForegroundColor Yellow
Write-Host "   - Key type: Authentication Key" -ForegroundColor Yellow
Write-Host "   - Key: 按 Ctrl+V 粘贴公钥" -ForegroundColor Yellow
Write-Host ""
Write-Host "2. 点击 'Add SSH key' 按钮" -ForegroundColor White
Write-Host ""
Write-Host "3. 完成后，返回这里按任意键继续..." -ForegroundColor White
Write-Host ""

$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")

# 测试连接
Write-Host ""
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host "  测试SSH连接..." -ForegroundColor Cyan
Write-Host "===================================================" -ForegroundColor Cyan
Write-Host ""

# 添加GitHub到known_hosts
ssh-keyscan github.com 2>$null | Out-File -Append "$env:USERPROFILE\.ssh\known_hosts" -Encoding utf8

# 测试连接
$output = ssh -o StrictHostKeyChecking=no -T git@github.com 2>&1
if ($LASTEXITCODE -eq 1) {
    Write-Host "✓ SSH连接成功！" -ForegroundColor Green
    Write-Host ""
    Write-Host "现在可以推送代码到GitHub了！" -ForegroundColor Green
} else {
    Write-Host "✗ SSH连接失败" -ForegroundColor Red
    Write-Host ""
    Write-Host "请检查：" -ForegroundColor Yellow
    Write-Host "1. 密钥是否正确添加到GitHub" -ForegroundColor White
    Write-Host "2. 网络连接是否正常" -ForegroundColor White
}
Write-Host ""
Write-Host "按任意键退出..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
