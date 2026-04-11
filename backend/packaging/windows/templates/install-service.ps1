$ErrorActionPreference = "Stop"

param(
    [string]$InstallDir = "$env:ProgramFiles\XianyuAICustomerService",
    [switch]$SkipServiceInstall
)

function Test-IsAdministrator {
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = New-Object Security.Principal.WindowsPrincipal($identity)
    return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function New-UrlSafeSecret([int]$bytesLength) {
    $bytes = New-Object byte[] $bytesLength
    [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_').TrimEnd('=')
}

function New-FernetKey {
    $bytes = New-Object byte[] 32
    [Security.Cryptography.RandomNumberGenerator]::Fill($bytes)
    return [Convert]::ToBase64String($bytes).Replace('+', '-').Replace('/', '_')
}

if (-not (Test-IsAdministrator)) {
    $argumentList = @(
        "-ExecutionPolicy", "Bypass",
        "-File", "`"$PSCommandPath`"",
        "-InstallDir", "`"$InstallDir`""
    )
    if ($SkipServiceInstall) {
        $argumentList += "-SkipServiceInstall"
    }
    Start-Process -FilePath "powershell.exe" -Verb RunAs -ArgumentList $argumentList | Out-Null
    exit 0
}

$SourceDir = Split-Path -Parent $PSCommandPath
$ServiceExe = Join-Path $InstallDir "XianyuAICustomerService.exe"

if (Test-Path $ServiceExe) {
    try { & $ServiceExe stop | Out-Null } catch {}
    try { & $ServiceExe uninstall | Out-Null } catch {}
    Start-Sleep -Seconds 2
}

New-Item -Path $InstallDir -ItemType Directory -Force | Out-Null
$null = robocopy $SourceDir $InstallDir /E /R:2 /W:2 /NFL /NDL /NJH /NJS /NP
if ($LASTEXITCODE -gt 7) {
    throw "复制安装文件失败，robocopy exit code: $LASTEXITCODE"
}

$AppDir = Join-Path $InstallDir "app"
New-Item -Path (Join-Path $AppDir "data") -ItemType Directory -Force | Out-Null
New-Item -Path (Join-Path $AppDir "logs") -ItemType Directory -Force | Out-Null

$EnvPath = Join-Path $AppDir ".env"
$EnvTemplatePath = Join-Path $AppDir ".env.example"

if (-not (Test-Path $EnvPath) -and (Test-Path $EnvTemplatePath)) {
    $envContent = Get-Content -Path $EnvTemplatePath -Raw -Encoding UTF8
    $envContent = [regex]::Replace($envContent, '^XIANYU_BRIDGE_SECRET=.*$', "XIANYU_BRIDGE_SECRET=$(New-UrlSafeSecret 48)", 'Multiline')
    $envContent = [regex]::Replace($envContent, '^XIANYU_ENCRYPTION_KEY=.*$', "XIANYU_ENCRYPTION_KEY=$(New-FernetKey)", 'Multiline')
    Set-Content -Path $EnvPath -Value $envContent -Encoding UTF8
}

if (-not $SkipServiceInstall) {
    & $ServiceExe install
    & $ServiceExe start
}

Write-Host ""
Write-Host "安装完成。"
Write-Host "安装目录: $InstallDir"
Write-Host "管理后台: http://127.0.0.1:13000/"
Write-Host ""
