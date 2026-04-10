$ErrorActionPreference = "Stop"

$workspaceRoot = Split-Path -Parent $PSScriptRoot
$backendRoot = Join-Path $workspaceRoot "backend"
$venvPython = Join-Path $backendRoot "venv\\Scripts\\python.exe"

if (Test-Path $venvPython) {
    & $venvPython -m xianyu_bridge.main
    exit $LASTEXITCODE
}

Set-Location $backendRoot
python -m xianyu_bridge.main
