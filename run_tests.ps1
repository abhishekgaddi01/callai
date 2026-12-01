# CallMate AI — Automated Test Runner
Write-Host "==========================================================" -ForegroundColor Cyan
Write-Host "  Running CallMate AI Backend Automated Tests (Pytest)     " -ForegroundColor Cyan
Write-Host "==========================================================" -ForegroundColor Cyan

$pythonExe = Join-Path $PSScriptRoot "backend\.venv\Scripts\python.exe"

if (-Not (Test-Path $pythonExe)) {
    Write-Host "Virtual environment not found at $pythonExe!" -ForegroundColor Red
    exit 1
}

& $pythonExe -m pytest backend/tests/ -v
$exitCode = $LASTEXITCODE

# Clean up temporary test database artifacts
if (Test-Path (Join-Path $PSScriptRoot "test_callmate.db")) {
    Remove-Item -Force (Join-Path $PSScriptRoot "test_callmate.db") -ErrorAction SilentlyContinue
}
if (Test-Path (Join-Path $PSScriptRoot "backend\test_callmate.db")) {
    Remove-Item -Force (Join-Path $PSScriptRoot "backend\test_callmate.db") -ErrorAction SilentlyContinue
}

exit $exitCode
