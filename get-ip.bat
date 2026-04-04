@echo off
echo ===================================================
echo   获取本机IP地址 - 闲鱼AI客服系统
echo ===================================================
echo.

echo 正在获取IP地址...
powershell.exe -Command "Get-NetIPAddress -AddressFamily IPv4 | Where-Object {$_.InterfaceAlias -notlike '*Loopback*} | Select-Object IPAddress, InterfaceAlias | Format-Table"

echo.
echo ===================================================
echo   使用说明：
echo ===================================================
echo.
echo 1. 找到上面的IP地址（类似 192.168.x.x）
echo 2. 确保手机连接到相同的WiFi
echo 3. 在手机浏览器访问：http://[IP地址]:13000
echo 4. 例如：http://192.168.1.100:13000
echo.
echo ===================================================
echo.
pause
