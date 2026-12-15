$ErrorActionPreference = 'Stop'
$inspectionBackend = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $inspectionBackend
$Host.UI.RawUI.WindowTitle = 'UniSport inspection staff checks - hidden passwords'
Write-Host 'Actual localhost:8000 login and read-only checks for existing staff.'
Write-Host 'Enter passwords only here. Input is hidden. Do not paste passwords into chat.'
& (Join-Path $inspectionBackend '.venv\Scripts\python.exe') -B -m ops.inspection_live_smoke --staff
$inspectionSmokeCode = $LASTEXITCODE
if ($inspectionSmokeCode -eq 0) {
    & (Join-Path $inspectionBackend '.venv\Scripts\python.exe') -B -m ops.inspection_rollout_snapshot after
    if ($LASTEXITCODE -ne 0) { Write-Host 'Preservation check needs review.' }
} else {
    Write-Host 'Staff checks stopped. No automatic retry. Review safe result in chat.'
}
