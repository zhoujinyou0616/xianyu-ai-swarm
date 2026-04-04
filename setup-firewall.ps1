# 闲鱼AI客服 - 防火墙配置脚本
# 需要管理员权限运行

Write-Host "配置防火墙规则..." -ForegroundColor Green

# 添加后端API规则
Write-Host "添加后端API规则 (端口 13000)..." -ForegroundColor Yellow
netsh advfirewall firewall add rule name="xianyu-api" dir=in action=allow protocol=TCP localport=13000 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ 后端API规则添加成功" -ForegroundColor Green
} else {
    Write-Host "✗ 后端API规则添加失败" -ForegroundColor Red
}

# 添加Expo开发服务器规则
Write-Host "添加Expo开发服务器规则 (端口 13001)..." -ForegroundColor Yellow
netsh advfirewall firewall add rule name="expo-dev" dir=in action=allow protocol=TCP localport=13001 | Out-Null
if ($LASTEXITCODE -eq 0) {
    Write-Host "✓ Expo开发服务器规则添加成功" -ForegroundColor Green
} else {
    Write-Host "✗ Expo开发服务器规则添加失败" -ForegroundColor Red
}

Write-Host ""
Write-Host "防火墙配置完成！" -ForegroundColor Green
Write-Host "当前IP: 192.168.3.106" -ForegroundColor Cyan
Write-Host "后端API: http://192.168.3.106:13000" -ForegroundColor Cyan
Write-Host "Expo地址: exp://192.168.3.106:13001" -ForegroundColor Cyan
Write-Host ""
Write-Host "按任意键退出..."
$null = $Host.UI.RawUI.ReadKey("NoEcho,IncludeKeyDown")
