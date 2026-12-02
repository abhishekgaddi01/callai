# CallMate AI — Automated Test Runner
$backendTestRunner = Join-Path $PSScriptRoot "backend\run_tests.ps1"
if (-Not (Test-Path $backendTestRunner)) {
    Write-Host "Backend test runner not found at $backendTestRunner!" -ForegroundColor Red
    exit 1
}

& $backendTestRunner
exit $LASTEXITCODE
