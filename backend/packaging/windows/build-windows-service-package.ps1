$ErrorActionPreference = "Stop"

$PackagingRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendRoot = Resolve-Path (Join-Path $PackagingRoot "..\..")
$WorkspaceRoot = Resolve-Path (Join-Path $BackendRoot "..")
$VenvPython = Join-Path $BackendRoot "venv\Scripts\python.exe"
$PyInstallerExe = Join-Path $BackendRoot "venv\Scripts\pyinstaller.exe"
$BackendSpecPath = Join-Path $PackagingRoot "xianyu_bridge_backend.spec"
$AdminPanelSpecPath = Join-Path $PackagingRoot "xianyu_admin_panel.spec"
$InstallerSpecPath = Join-Path $PackagingRoot "xianyu_service_installer.spec"
$TemplatesRoot = Join-Path $PackagingRoot "templates"
$BuildWorkspace = Join-Path $BackendRoot "build\windows-service"
$BackendDist = Join-Path $BackendRoot "dist\XianyuBridgeBackend"
$AdminPanelDist = Join-Path $BackendRoot "dist\XianyuAdminPanel.exe"
$InstallerDist = Join-Path $BackendRoot "dist\XianyuAICustomerService-Installer.exe"
$ArtifactsRoot = Join-Path $WorkspaceRoot "artifacts\windows-service"
$PackageRoot = Join-Path $ArtifactsRoot "XianyuAICustomerService"
$InstallerExe = Join-Path $ArtifactsRoot "XianyuAICustomerService-Installer.exe"
$ZipPath = Join-Path $ArtifactsRoot "XianyuAICustomerService-Package.zip"
$WinSWUrl = "https://github.com/winsw/winsw/releases/latest/download/WinSW-x64.exe"
$LocalWinSWCandidates = @(
    (Join-Path $ArtifactsRoot "XianyuAICustomerService.exe"),
    "C:\Program Files\XianyuAICustomerService\XianyuAICustomerService.exe"
)
$PlaywrightBrowserRoot = Join-Path $BackendRoot "venv\Lib\site-packages\playwright\driver\package\.local-browsers"
$UserPlaywrightBrowserRoot = Join-Path $env:USERPROFILE "AppData\Local\ms-playwright"

function Write-Step([string]$Message) {
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Invoke-Checked([scriptblock]$ScriptBlock, [string]$ErrorMessage) {
    & $ScriptBlock
    if ($LASTEXITCODE -ne 0) {
        throw "$ErrorMessage (exit code: $LASTEXITCODE)"
    }
}

function Copy-WithFallback([string]$SourcePath, [string]$PreferredDestination) {
    try {
        Copy-Item -Path $SourcePath -Destination $PreferredDestination -Force
        return $PreferredDestination
    } catch [System.IO.IOException] {
        $directory = Split-Path -Parent $PreferredDestination
        $name = [System.IO.Path]::GetFileNameWithoutExtension($PreferredDestination)
        $extension = [System.IO.Path]::GetExtension($PreferredDestination)
        $timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $fallbackDestination = Join-Path $directory "$name-$timestamp$extension"
        Copy-Item -Path $SourcePath -Destination $fallbackDestination -Force
        Write-Warning "Preferred installer path is in use. Wrote updated installer to: $fallbackDestination"
        return $fallbackDestination
    }
}

function Get-FirstChromiumDir([string]$RootPath) {
    if (-not (Test-Path $RootPath)) {
        return $null
    }
    return Get-ChildItem -Path $RootPath -Directory -Filter "chromium-*" -ErrorAction SilentlyContinue | Select-Object -First 1
}

function Invoke-Robocopy([string]$Source, [string]$Destination) {
    New-Item -Path $Destination -ItemType Directory -Force | Out-Null
    & robocopy $Source $Destination /E /R:1 /W:1 /MT:16 /NFL /NDL /NJH /NJS /NP | Out-Null
    if ($LASTEXITCODE -gt 7) {
        throw "Robocopy failed from $Source to $Destination (exit code: $LASTEXITCODE)"
    }
}

function Copy-WinSWWrapper([string]$DestinationPath) {
    foreach ($candidate in $LocalWinSWCandidates) {
        if ($candidate -and (Test-Path $candidate)) {
            try {
                Copy-Item -Path $candidate -Destination $DestinationPath -Force
                return
            } catch {
                Write-Warning "Failed to copy local WinSW wrapper from $candidate, trying next candidate."
            }
        }
    }
    Invoke-WebRequest -Uri $WinSWUrl -OutFile $DestinationPath
}

function Stop-StalePackagingProcesses() {
    $targets = @(
        (Join-Path $ArtifactsRoot "XianyuAICustomerService\app\XianyuBridgeBackend.exe"),
        (Join-Path $BuildWorkspace "installer-smoke\app\XianyuBridgeBackend.exe")
    )
    $running = Get-CimInstance Win32_Process -ErrorAction SilentlyContinue |
        Where-Object {
            if ($_.Name -ne "XianyuBridgeBackend.exe" -or -not $_.CommandLine) {
                return $false
            }
            foreach ($target in $targets) {
                if ($target -and $_.CommandLine -like "*$target*") {
                    return $true
                }
            }
            return $false
        }
    foreach ($process in $running) {
        try {
            Stop-Process -Id $process.ProcessId -Force -ErrorAction Stop
        } catch {
            Write-Warning "Failed to stop stale packaging process $($process.ProcessId)."
        }
    }
}

if (-not (Test-Path $VenvPython)) {
    throw "Python virtual environment not found: $VenvPython"
}

Write-Step "Install packaging dependencies"
Invoke-Checked {
    & $VenvPython -m pip install pyinstaller pywebview
} "Failed to install PyInstaller"

Write-Step "Ensure Playwright Chromium runtime is available"
if (-not (Test-Path $PlaywrightBrowserRoot)) {
    New-Item -Path $PlaywrightBrowserRoot -ItemType Directory -Force | Out-Null
}

$InstalledChromium = Get-FirstChromiumDir $PlaywrightBrowserRoot
if (-not $InstalledChromium -and (Test-Path $UserPlaywrightBrowserRoot)) {
    Write-Host "Copying Playwright browsers from user cache..." -ForegroundColor DarkCyan
    Get-ChildItem -Path $UserPlaywrightBrowserRoot -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        Copy-Item -Path $_.FullName -Destination $PlaywrightBrowserRoot -Recurse -Force
    }
    if (Test-Path (Join-Path $UserPlaywrightBrowserRoot ".links")) {
        Copy-Item -Path (Join-Path $UserPlaywrightBrowserRoot ".links") -Destination $PlaywrightBrowserRoot -Recurse -Force -ErrorAction SilentlyContinue
    }
    $InstalledChromium = Get-FirstChromiumDir $PlaywrightBrowserRoot
}

if (-not $InstalledChromium) {
    $env:PLAYWRIGHT_BROWSERS_PATH = "0"
    try {
        Invoke-Checked {
            & $VenvPython -m playwright install chromium
        } "Failed to install Playwright Chromium runtime"
    } finally {
        Remove-Item Env:PLAYWRIGHT_BROWSERS_PATH -ErrorAction SilentlyContinue
    }
    $InstalledChromium = Get-FirstChromiumDir $PlaywrightBrowserRoot
}

if (-not (Test-Path $PlaywrightBrowserRoot) -or -not $InstalledChromium) {
    throw "Playwright browser runtime not found after installation: $PlaywrightBrowserRoot"
}

Write-Step "Clean previous artifacts"
Stop-StalePackagingProcesses
Remove-Item -Path $BuildWorkspace -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path $BackendDist -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path $AdminPanelDist -Force -ErrorAction SilentlyContinue
Remove-Item -Path $InstallerDist -Force -ErrorAction SilentlyContinue
Remove-Item -Path $PackageRoot -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path $InstallerExe -Force -ErrorAction SilentlyContinue
Remove-Item -Path $ZipPath -Force -ErrorAction SilentlyContinue
New-Item -Path $BuildWorkspace -ItemType Directory -Force | Out-Null
New-Item -Path $ArtifactsRoot -ItemType Directory -Force | Out-Null

Write-Step "Build backend executable"
Push-Location $BackendRoot
try {
    Invoke-Checked {
        & $PyInstallerExe --noconfirm $BackendSpecPath
    } "PyInstaller backend build failed"
} finally {
    Pop-Location
}

if (-not (Test-Path (Join-Path $BackendDist "XianyuBridgeBackend.exe"))) {
    throw "PyInstaller backend output not found"
}

Write-Step "Build desktop admin panel launcher"
Push-Location $BackendRoot
try {
    Invoke-Checked {
        & $PyInstallerExe --noconfirm $AdminPanelSpecPath
    } "PyInstaller admin panel build failed"
} finally {
    Pop-Location
}

if (-not (Test-Path $AdminPanelDist)) {
    throw "PyInstaller admin panel output not found"
}

Write-Step "Assemble Windows service package"
New-Item -Path $PackageRoot -ItemType Directory -Force | Out-Null
New-Item -Path (Join-Path $PackageRoot "app") -ItemType Directory -Force | Out-Null
Invoke-Robocopy -Source $BackendDist -Destination (Join-Path $PackageRoot "app")
Copy-Item -Path $AdminPanelDist -Destination (Join-Path $PackageRoot "XianyuAdminPanel.exe") -Force
Copy-Item -Path (Join-Path $BackendRoot ".env.example") -Destination (Join-Path $PackageRoot "app\.env.example") -Force
Copy-Item -Path (Join-Path $TemplatesRoot "*") -Destination $PackageRoot -Recurse -Force

$PackagedPlaywrightRoot = Join-Path $PackageRoot "app\_internal\playwright\driver\package"
New-Item -Path $PackagedPlaywrightRoot -ItemType Directory -Force | Out-Null
$PackagedBrowserRoot = Join-Path $PackagedPlaywrightRoot ".local-browsers"
if (-not (Get-FirstChromiumDir $PackagedBrowserRoot)) {
    Invoke-Robocopy -Source $PlaywrightBrowserRoot -Destination $PackagedBrowserRoot
}

$PackagedChromium = Get-FirstChromiumDir $PackagedBrowserRoot
if (-not $PackagedChromium) {
    throw "Packaged Playwright Chromium runtime is missing"
}

Write-Step "Download WinSW service wrapper"
Copy-WinSWWrapper -DestinationPath (Join-Path $PackageRoot "XianyuAICustomerService.exe")

Write-Step "Create ZIP package"
Invoke-Checked {
    & $VenvPython -c "from pathlib import Path; import sys, zipfile; src = Path(sys.argv[1]); dst = Path(sys.argv[2]); dst.parent.mkdir(parents=True, exist_ok=True); 
with zipfile.ZipFile(dst, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for path in src.rglob('*'):
        if path.is_file():
            zf.write(path, path.relative_to(src))
" $PackageRoot $ZipPath
} "Failed to create ZIP package"

Write-Step "Build EXE installer"
Push-Location $BackendRoot
try {
    Invoke-Checked {
        & $PyInstallerExe --noconfirm $InstallerSpecPath
    } "PyInstaller installer build failed"
} finally {
    Pop-Location
}

if (-not (Test-Path $InstallerDist)) {
    throw "Installer executable was not created"
}
$BuiltInstallerExe = Copy-WithFallback -SourcePath $InstallerDist -PreferredDestination $InstallerExe

Write-Step "Run packaged backend smoke test"
$SmokeAppDir = Join-Path $PackageRoot "app"
$env:XIANYU_BRIDGE_PORT = "13020"
$env:XIANYU_BRIDGE_SECRET = "smoke-test-secret-32-chars-abcdefgh"
$env:XIANYU_ENCRYPTION_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
$env:XIANYU_DB_PATH = (Join-Path $BuildWorkspace "smoke.db")
$SmokeProcess = Start-Process -FilePath (Join-Path $SmokeAppDir "XianyuBridgeBackend.exe") -WorkingDirectory $SmokeAppDir -PassThru -WindowStyle Hidden
try {
    $healthy = $false
    for ($i = 0; $i -lt 20; $i++) {
        try {
            $response = Invoke-RestMethod -Uri "http://127.0.0.1:13020/health" -TimeoutSec 3
            if ($response.status -eq "ok") {
                $healthy = $true
                break
            }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) {
        throw "Packaged backend EXE failed the health check"
    }
} finally {
    if ($SmokeProcess -and -not $SmokeProcess.HasExited) {
        Stop-Process -Id $SmokeProcess.Id -Force
    }
    Remove-Item Env:XIANYU_BRIDGE_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_BRIDGE_SECRET -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_ENCRYPTION_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_DB_PATH -ErrorAction SilentlyContinue
}

Write-Step "Run packaged admin panel launcher smoke test"
$env:XIANYU_BRIDGE_PORT = "13023"
$env:XIANYU_BRIDGE_SECRET = "scan-test-secret-32-chars-abcdefgh"
$env:XIANYU_ENCRYPTION_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
$env:XIANYU_DB_PATH = (Join-Path $BuildWorkspace "launcher-smoke.db")
$LauncherSmokeProcess = Start-Process -FilePath (Join-Path $SmokeAppDir "XianyuBridgeBackend.exe") -WorkingDirectory $SmokeAppDir -PassThru -WindowStyle Hidden
try {
    $healthy = $false
    for ($i = 0; $i -lt 20; $i++) {
        try {
            $response = Invoke-RestMethod -Uri "http://127.0.0.1:13023/health" -TimeoutSec 3
            if ($response.status -eq "ok") {
                $healthy = $true
                break
            }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) {
        throw "Admin panel launcher smoke test failed: backend health check did not pass"
    }
    $launcherCheck = & (Join-Path $PackageRoot "XianyuAdminPanel.exe") --check
    if ($LASTEXITCODE -ne 0) {
        throw "Admin panel launcher smoke test failed: launcher check returned $LASTEXITCODE"
    }
} finally {
    if ($LauncherSmokeProcess -and -not $LauncherSmokeProcess.HasExited) {
        Stop-Process -Id $LauncherSmokeProcess.Id -Force
    }
    Remove-Item Env:XIANYU_BRIDGE_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_BRIDGE_SECRET -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_ENCRYPTION_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_DB_PATH -ErrorAction SilentlyContinue
}

Write-Step "Run installer smoke test in custom path"
$InstallerSmokeRoot = Join-Path $BuildWorkspace "installer-smoke"
Remove-Item -Path $InstallerSmokeRoot -Recurse -Force -ErrorAction SilentlyContinue
$InstallerRuntimeRoot = Join-Path $BuildWorkspace "installer-runtime"
Remove-Item -Path $InstallerRuntimeRoot -Recurse -Force -ErrorAction SilentlyContinue
New-Item -Path $InstallerRuntimeRoot -ItemType Directory -Force | Out-Null
Copy-Item -Path $ZipPath -Destination (Join-Path $InstallerRuntimeRoot (Split-Path $ZipPath -Leaf)) -Force
Invoke-Checked {
    & $VenvPython -c "from pathlib import Path; import importlib.util, sys; module_path = Path(sys.argv[1]) / 'installer_entry.py'; spec = importlib.util.spec_from_file_location('installer_entry', module_path); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); sys._MEIPASS = sys.argv[2]; module.install(Path(sys.argv[3]), skip_service_install=True, skip_shortcuts=True)" `
        $PackagingRoot `
        $InstallerRuntimeRoot `
        $InstallerSmokeRoot
} "Installer smoke test failed"

$InstalledAppDir = Join-Path $InstallerSmokeRoot "app"
$InstalledEnv = Join-Path $InstalledAppDir ".env"
if (-not (Test-Path (Join-Path $InstalledAppDir "XianyuBridgeBackend.exe"))) {
    throw "Installer smoke test failed: backend executable missing in custom install path"
}
if (-not (Test-Path (Join-Path $InstallerSmokeRoot "XianyuAdminPanel.exe"))) {
    throw "Installer smoke test failed: admin panel launcher missing in custom install path"
}
if (-not (Test-Path $InstalledEnv)) {
    throw "Installer smoke test failed: .env was not created"
}
$InstalledBrowserRoot = Join-Path $InstalledAppDir "_internal\playwright\driver\package\.local-browsers"
if (-not (Get-FirstChromiumDir $InstalledBrowserRoot)) {
    throw "Installer smoke test failed: Playwright Chromium runtime missing in installed package"
}
$EnvContent = Get-Content -Path $InstalledEnv -Raw -Encoding UTF8
if ($EnvContent -notmatch "XIANYU_BRIDGE_SECRET=") {
    throw "Installer smoke test failed: bridge secret missing from generated .env"
}

$env:XIANYU_BRIDGE_PORT = "13021"
$env:XIANYU_BRIDGE_SECRET = "smoke-test-secret-32-chars-abcdefgh"
$env:XIANYU_ENCRYPTION_KEY = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA="
$env:XIANYU_DB_PATH = (Join-Path $BuildWorkspace "installer-smoke.db")
$InstallerSmokeProcess = Start-Process -FilePath (Join-Path $InstalledAppDir "XianyuBridgeBackend.exe") -WorkingDirectory $InstalledAppDir -PassThru -WindowStyle Hidden
try {
    $healthy = $false
    for ($i = 0; $i -lt 20; $i++) {
        try {
            $response = Invoke-RestMethod -Uri "http://127.0.0.1:13021/health" -TimeoutSec 3
            if ($response.status -eq "ok") {
                $healthy = $true
                break
            }
        } catch {}
        Start-Sleep -Seconds 1
    }
    if (-not $healthy) {
        throw "Installer smoke test failed: installed backend could not pass health check"
    }
    $launcherCheck = & (Join-Path $InstallerSmokeRoot "XianyuAdminPanel.exe") --check
    if ($LASTEXITCODE -ne 0) {
        throw "Installer smoke test failed: admin panel launcher check returned $LASTEXITCODE"
    }
} finally {
    if ($InstallerSmokeProcess -and -not $InstallerSmokeProcess.HasExited) {
        Stop-Process -Id $InstallerSmokeProcess.Id -Force
    }
    Remove-Item Env:XIANYU_BRIDGE_PORT -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_BRIDGE_SECRET -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_ENCRYPTION_KEY -ErrorAction SilentlyContinue
    Remove-Item Env:XIANYU_DB_PATH -ErrorAction SilentlyContinue
}

Write-Step "Packaging completed"
Write-Host "Package directory: $PackageRoot"
Write-Host "ZIP package: $ZipPath"
Write-Host "EXE installer: $BuiltInstallerExe"
