# Starts the backend (Flask-SocketIO, port 5000) and frontend (Vite, port 5173) in two windows.
$root = Split-Path -Parent $PSScriptRoot
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$python = Join-Path $backend ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) { Write-Host "Run scripts\setup.ps1 first." -ForegroundColor Red; exit 1 }

Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$backend'; & '$python' run.py"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$frontend'; npm run dev"
Start-Sleep -Seconds 5
Start-Process "http://127.0.0.1:5173"
Write-Host "Wesal is starting at http://127.0.0.1:5173 (close the two windows to stop)."
