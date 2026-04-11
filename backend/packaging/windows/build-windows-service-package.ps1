$ErrorActionPreference = "Stop"

$PackagingRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendRoot = Resolve-Path (Join-Path $PackagingRoot "..\..")
$WorkspaceRoot = Resolve-Path (Join-Path $BackendRoot "..")
$VenvPython = Join-Path $BackendRoot "venv\Scripts\python.exe"
$PyInstallerExe = Join-Path $BackendRoot "venv\Scripts\pyinstaller.exe"
$BackendSpecPath = Join-Path $PackagingRoot "xianyu_bridge_backend.spec"
$InstallerSpecPath = Join-Path $PackagingRoot "xianyu_service_installer.spec"
$TemplatesRoot = Join-Path $PackagingRoot "templates"
$BuildWorkspace = Join-Path $BackendRoot "build\windows-service"
$BackendDist = Join-Path $BackendRoot "dist\XianyuBridgeBackend"
$InstallerDist = Join-Path $BackendRoot "dist\XianyuAICustomerService-Installer.exe"
$ArtifactsRoot = Join-Path $WorkspaceRoot "artifacts\windows-service"
$PackageRoot = Join-Path $ArtifactsRoot "XianyuAICustomerService"
$InstallerExe = Join-Path $ArtifactsRoot "XianyuAICustomerService-Installer.exe"
$ZipPath = Join-Path $ArtifactsRoot "XianyuAICustomerService-Package.zip"
$WinSWUrl = "https://github.com/winsw/winsw/releases/latest/download/WinSW-x64.exe"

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

if (-not (Test-Path $VenvPython)) {
    throw "Python virtual environment not found: $VenvPython"
}

Write-Step "Install packaging dependencies"
Invoke-Checked {
    & $VenvPython -m pip install pyinstaller
} "Failed to install PyInstaller"

Write-Step "Clean previous artifacts"
Remove-Item -Path $BuildWorkspace -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item -Path $BackendDist -Recurse -Force -ErrorAction SilentlyContinue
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

Write-Step "Assemble Windows service package"
New-Item -Path $PackageRoot -ItemType Directory -Force | Out-Null
New-Item -Path (Join-Path $PackageRoot "app") -ItemType Directory -Force | Out-Null
Copy-Item -Path (Join-Path $BackendDist "*") -Destination (Join-Path $PackageRoot "app") -Recurse -Force
Copy-Item -Path (Join-Path $BackendRoot ".env.example") -Destination (Join-Path $PackageRoot "app\.env.example") -Force
Copy-Item -Path (Join-Path $TemplatesRoot "*") -Destination $PackageRoot -Recurse -Force

Write-Step "Download WinSW service wrapper"
Invoke-WebRequest -Uri $WinSWUrl -OutFile (Join-Path $PackageRoot "XianyuAICustomerService.exe")

Write-Step "Create ZIP package"
Compress-Archive -Path (Join-Path $PackageRoot "*") -DestinationPath $ZipPath -Force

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

Write-Step "Run installer smoke test in custom path"
$InstallerSmokeRoot = Join-Path $BuildWorkspace "installer-smoke"
Remove-Item -Path $InstallerSmokeRoot -Recurse -Force -ErrorAction SilentlyContinue
$InstallerRuntimeRoot = Join-Path $BuildWorkspace "installer-runtime"
Remove-Item -Path $InstallerRuntimeRoot -Recurse -Force -ErrorAction SilentlyContinue
New-Item -Path $InstallerRuntimeRoot -ItemType Directory -Force | Out-Null
Copy-Item -Path $ZipPath -Destination (Join-Path $InstallerRuntimeRoot (Split-Path $ZipPath -Leaf)) -Force
Invoke-Checked {
    & $VenvPython -c "from pathlib import Path; import importlib.util, sys; module_path = Path(sys.argv[1]) / 'installer_entry.py'; spec = importlib.util.spec_from_file_location('installer_entry', module_path); module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module); sys._MEIPASS = sys.argv[2]; module.install(Path(sys.argv[3]), skip_service_install=True)" `
        $PackagingRoot `
        $InstallerRuntimeRoot `
        $InstallerSmokeRoot
} "Installer smoke test failed"

$InstalledAppDir = Join-Path $InstallerSmokeRoot "app"
$InstalledEnv = Join-Path $InstalledAppDir ".env"
if (-not (Test-Path (Join-Path $InstalledAppDir "XianyuBridgeBackend.exe"))) {
    throw "Installer smoke test failed: backend executable missing in custom install path"
}
if (-not (Test-Path $InstalledEnv)) {
    throw "Installer smoke test failed: .env was not created"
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
