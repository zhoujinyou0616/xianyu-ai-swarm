@echo off
echo ========================================
echo   获取手机连接地址
echo ========================================
echo.

echo 方法1：同一 WiFi 自动发现（推荐）
echo   1. 确保手机和电脑在同一 WiFi
echo   2. 打开 Expo Go
echo   3. 会自动发现设备，点击连接
echo.

echo 方法2：手动输入 IP 地址
echo   1. 查找你的电脑 IP：
ipconfig | findstr "IPv4"
echo.
echo   2. 在 Expo Go 中输入：exp://[你的IP]:19000
echo.

echo 方法3：Web 版本测试
echo   浏览器访问：http://localhost:13001
echo.

echo ========================================
echo   测试账号
echo ========================================
echo   用户名: admin
echo   密码: admin123
echo ========================================
echo.

pause
