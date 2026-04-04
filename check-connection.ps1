# 连接诊断脚本
Write-Host "=== 闲鱼AI客服系统 - 连接诊断 ===" -ForegroundColor Green

# 1. 检查后端服务状态
Write-Host "`n1. 检查后端服务..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "http://localhost:13000/health" -UseBasicParsing -TimeoutSec 3
    Write-Host "   ✓ 后端服务运行正常" -ForegroundColor Green
} catch {
    Write-Host "   ✗ 后端服务无法访问 (端口13000)" -ForegroundColor Red
    Write-Host "     请先启动后端: python -m backend.api.main" -ForegroundColor Yellow
}

# 2. 获取本机IP地址
Write-Host "`n2. 获取本机IP地址..." -ForegroundColor Yellow
$ips = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -notlike "*Loopback*" -and $_.IPAddress -notlike "127.*" }
foreach ($ip in $ips) {
    Write-Host "   - $($ip.IPAddress) ($($ip.InterfaceAlias))" -ForegroundColor Cyan
}

# 3. 测试API端点
Write-Host "`n3. 测试API端点..." -ForegroundColor Yellow
$endpoints = @(
    "/health",
    "/api/v1/browser-agents/devices"
)

foreach ($endpoint in $endpoints) {
    try {
        $response = Invoke-WebRequest -Uri "http://localhost:13000$endpoint" -UseBasicParsing -TimeoutSec 3
        Write-Host "   ✓ $endpoint - OK ($($response.StatusCode))" -ForegroundColor Green
    } catch {
        Write-Host "   ✗ $endpoint - Failed" -ForegroundColor Red
    }
}

# 4. 检查端口占用
Write-Host "`n4. 检查端口占用..." -ForegroundColor Yellow
$ports = @(13000, 19000, 19006)
foreach ($port in $ports) {
    $listening = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue | Where-Object { $_.State -eq "Listen" }
    if ($listening) {
        Write-Host "   ✓ 端口 $port 已被占用 (服务运行中)" -ForegroundColor Green
    } else {
        Write-Host "   - 端口 $port 空闲" -ForegroundColor Gray
    }
}

Write-Host "`n=== 诊断完成 ===" -ForegroundColor Green
Write-Host "`n请在手机端使用的API地址格式：" -ForegroundColor Yellow
foreach ($ip in $ips) {
    Write-Host "  http://$($ip.IPAddress):13000/api/v1" -ForegroundColor Cyan
}
