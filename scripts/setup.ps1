# Wesal one-time setup for Windows (PowerShell).
# Run from the repo root:  powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venv = Join-Path $backend ".venv"

Write-Host "== Wesal setup ==" -ForegroundColor Cyan

# 1. Python virtual environment (prefers Python 3.12, then 3.11, via the py launcher)
if (-not (Test-Path $venv)) {
    $created = $false
    if (Get-Command py -ErrorAction SilentlyContinue) {
        foreach ($v in "3.12", "3.11") {
            py -$v -m venv $venv 2>$null
            if ($LASTEXITCODE -eq 0) { $created = $true; Write-Host "Using Python $v"; break }
        }
    }
    if (-not $created) { python -m venv $venv }
}
$python = Join-Path $venv "Scripts\python.exe"
& $python -m pip install --upgrade pip
& $python -m pip install -r (Join-Path $backend "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "pip install failed" }

# 2. Backend config
$envFile = Join-Path $backend ".env"
if (-not (Test-Path $envFile)) { Copy-Item (Join-Path $backend ".env.example") $envFile; Write-Host "Created backend\.env" }

# 3. Frontend dependencies (postinstall copies MediaPipe WASM and downloads the hand model)
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw "Node.js 20+ is required: https://nodejs.org" }
Push-Location $frontend
npm install
if ($LASTEXITCODE -ne 0) { Pop-Location; throw "npm install failed" }
Pop-Location

# 4. Tests
Push-Location $backend
& $python -m pytest -q
Pop-Location

Write-Host "`nSetup complete. Start the app with: powershell -ExecutionPolicy Bypass -File scripts\start.ps1" -ForegroundColor Green
