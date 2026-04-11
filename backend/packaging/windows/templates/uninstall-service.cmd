@echo off
setlocal
powershell -ExecutionPolicy Bypass -File "%~dp0uninstall-service.ps1"
exit /b %errorlevel%
