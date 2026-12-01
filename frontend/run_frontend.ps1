# CallMate AI — Independent Frontend Starter
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Starting CallMate AI Frontend (Next.js Application)     " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path

Set-Location $scriptDir
Write-Host "Next.js running at http://localhost:3000" -ForegroundColor Green
npm run dev
