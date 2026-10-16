# CallMate AI — One-Click Development Starter
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting CallMate AI (FastAPI Backend + Next.js Frontend) " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

# 1. Start Backend in new background terminal
Write-Host "Starting Python FastAPI Backend on http://127.0.0.1:8000..." -ForegroundColor Green
$backendProcess = Start-Process -FilePath "powershell.exe" -ArgumentList "-NoExit", "-Command", "cd '$PSScriptRoot'; `$env:PYTHONPATH='.'; .\backend\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000" -PassThru

Start-Sleep -Seconds 2

# 2. Start Frontend
Write-Host "Starting Next.js Frontend on http://localhost:3000..." -ForegroundColor Green
cd "$PSScriptRoot\frontend"
npm run dev
