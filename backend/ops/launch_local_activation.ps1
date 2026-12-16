$ErrorActionPreference = 'Stop'
$localBackend = Split-Path $PSScriptRoot -Parent
Set-Location -LiteralPath $localBackend
$Host.UI.RawUI.WindowTitle = 'UniSport - activate local application - Administrator password'
Write-Host 'Enables registration and lobby creation using the existing audited settings service.'
Write-Host 'Enter the existing Administrator password here only. Do not send it in chat.'
& (Join-Path $localBackend '.venv\Scripts\python.exe') -B -m ops.activate_local_policy
if ($LASTEXITCODE -ne 0) { Write-Host 'Activation stopped. No automatic retry; review the safe result.' }
Read-Host 'Press Enter to close'
