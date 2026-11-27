$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
Set-Location $Root

$Python = Join-Path $Root ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    python -m venv .venv
    & $Python -m pip install -r requirements.txt
}

$env:SPANNER_EMULATOR_HOST = "localhost:9010"
$env:SPANNER_DISABLE_BUILTIN_METRICS = "true"
& $Python -m spanner.run_local
exit $LASTEXITCODE
