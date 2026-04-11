$ErrorActionPreference = "Stop"

param(
    [string]$InstallDir = "$env:ProgramFiles\XianyuAICustomerService"
)

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

if (-not (Test-IsAdministrator)) {
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList @(
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`"",
        "-InstallDir", "`"$InstallDir`""
    ) | Out-Null
    exit 0
}

$ServiceExe = Join-Path $InstallDir "XianyuAICustomerService.exe"

if (Test-Path $ServiceExe) {
    try { & $ServiceExe stop | Out-Null } catch {}
    try { & $ServiceExe uninstall | Out-Null } catch {}
}

Write-Host ""
Write-Host "服务已卸载。"
Write-Host "程序文件仍保留在: $InstallDir"
Write-Host "如需彻底删除，可在确认备份数据后手动删除该目录。"
Write-Host ""
