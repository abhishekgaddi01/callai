# CallMate AI — Independent Backend Starter
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting CallMate AI Backend (FastAPI Service)          " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$pythonExe = Join-Path $scriptDir ".venv\Scripts\python.exe"

if (-Not (Test-Path $pythonExe)) {
    $pythonExe = Join-Path $scriptDir "..\backend\.venv\Scripts\python.exe"
}

if (-Not (Test-Path $pythonExe)) {
    Write-Host "Python virtual environment not found!" -ForegroundColor Red
    Write-Host "Please create one using: python -m venv .venv" -ForegroundColor Yellow
    exit 1
}

Write-Host "FastAPI server running at http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "Interactive Swagger Docs: http://127.0.0.1:8000/docs" -ForegroundColor Yellow

Set-Location $scriptDir
& $pythonExe run.py
