# Source only. Run only after renewed approval for the application insert scope.
# Do not redirect native streams: password input must remain a hidden console.
$ErrorActionPreference = 'Stop'
$staffBackend = Split-Path $PSScriptRoot -Parent
$staffFolder = Join-Path $staffBackend '.local-ops\setup'
Set-Location -LiteralPath $staffBackend
$staffRunId = [Guid]::NewGuid().ToString('N')
$Host.UI.RawUI.WindowTitle = 'UniSport staff setup - safe logging - ' + $staffRunId.Substring(0,8)
$staffDiagnostic = Join-Path $staffFolder ('initializer-diagnostic-' + $staffRunId + '.json')
$staffResult = Join-Path $staffFolder ('initializer-launch-' + $staffRunId + '.json')
$staffExitCode = 1
$staffStage = 'LAUNCHER_START'
$staffCode = 'LAUNCHER_FAILED'
$staffCommitState = 'UNKNOWN_CHECK_READ_ONLY'
$staffExceptionType = $null
$staffCleanup = @()
$staffOperation = 'UNRESOLVED'
$staffPrivateVerified = $false

function Write-StaffLaunchResult {
    $staffValue = @{
        schema_version = 1; run_id = $staffRunId; status = 'FINISHED'
        stage = $staffStage; error_code = $staffCode; exit_code = $staffExitCode
        exception_type = $staffExceptionType; commit_state = $staffCommitState
        operation = $staffOperation
        cleanup_issues = @($staffCleanup); automatic_retry_permitted = $false
        utc_completed = [DateTime]::UtcNow.ToString('o'); details_redacted = $true
    }
    $staffValue | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $staffResult -Encoding UTF8
    # Keep each run and the original exit-code-only record; update only a pointer.
    @{ run_id = $staffRunId; result_file = [IO.Path]::GetFileName($staffResult) } |
        ConvertTo-Json | Set-Content -LiteralPath (Join-Path $staffFolder 'initializer-launch-latest.json') -Encoding UTF8
}

try {
    $staffStage = 'LAUNCHER_PRIVATE_DIRECTORY'
    $staffPrivate = & (Join-Path $PSScriptRoot 'protect_backup_directory.ps1')
    if ($staffPrivate -ne 'PRIVATE_BACKUP_ACL_VERIFIED') { throw 'Private directory prerequisite failed.' }
    $staffOwner = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    $staffFolderItem = Get-Item -LiteralPath $staffFolder -Force
    if ($staffFolderItem.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unsafe setup directory.' }
    $staffAcl = [IO.Directory]::GetAccessControl($staffFolder, 'Access')
    foreach ($staffRule in $staffAcl.GetAccessRules($true, $true, [Security.Principal.SecurityIdentifier])) {
        if ($staffRule.IdentityReference.Value -notin @($staffOwner, 'S-1-5-18')) { throw 'Unexpected private access.' }
    }
    $staffPrivateVerified = $true
    $staffSchema = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'initializer-diagnostic-schema.json') -Raw | ConvertFrom-Json
    Write-Host 'Scope: two UNVERIFIED staff, five sports and eight formats.'
    Write-Host 'Enter and confirm passwords locally (9-128 characters, a letter and a number).'
    Write-Host 'Input is hidden. Do not paste passwords into chat.'
    Write-Host 'Only stage names and safe error codes are logged; no console/input transcript.'
    $staffStage = 'INITIALIZER_RUNNING'
    & '.\.venv\Scripts\python.exe' -B -m ops.initialize_staff_catalog `
        --plan '.local-ops\setup\proposal.json' --apply --target application `
        --batch '.local-ops\setup\staff-catalog.application.batch.json' `
        --approved-proposal-sha256 '1ba3b2b6ee833374edf211a300a3a59b0cc94fa315f71b141aeef85b69480140' `
        --diagnostics-file $staffDiagnostic
    $staffExitCode = $LASTEXITCODE
    $staffCode = 'INITIALIZER_DIAGNOSTIC_UNAVAILABLE'
    if (Test-Path -LiteralPath $staffDiagnostic) {
        $staffSafe = Get-Content -LiteralPath $staffDiagnostic -Raw | ConvertFrom-Json
        if ($staffSafe.stage -in $staffSchema.stages) { $staffStage = $staffSafe.stage }
        if ($staffSafe.error_code -in $staffSchema.error_codes) { $staffCode = $staffSafe.error_code }
        if ($staffSafe.exception_type -in $staffSchema.exception_types) { $staffExceptionType = $staffSafe.exception_type }
        if ($staffSafe.commit_state -in $staffSchema.commit_states) { $staffCommitState = $staffSafe.commit_state }
        if ($staffSafe.operation -in $staffSchema.operations) { $staffOperation = $staffSafe.operation }
        $staffCleanup = @($staffSafe.cleanup_issues | Where-Object { $_ -in $staffSchema.cleanup_codes })
        if ($staffExitCode -ne 0 -and $staffCode -eq 'NONE') { $staffCode = 'INITIALIZER_INCOMPLETE' }
        if ($staffExitCode -eq 0 -and $staffSafe.status -ne 'SUCCEEDED') { $staffCode = 'INITIALIZER_RESULT_INCOMPLETE' }
    }
} catch {
    # Never serialize ErrorRecord, exception text, invocation details or buffers.
    $staffCode = 'LAUNCHER_FAILED'
    Write-Host 'Launcher stopped. Safe diagnostics identify the last known stage.'
} finally {
    if ($staffPrivateVerified) {
        try { Write-StaffLaunchResult } catch { Write-Host 'LAUNCHER_LOG_WRITE_FAILED; do not retry automatically.' }
    }
}
if ($staffExitCode -eq 0 -and $staffCode -eq 'NONE') {
    Write-Host 'Completed. Return to chat for independent read-only verification.'
} else {
    Write-Host ('Stopped at ' + $staffStage + '; code=' + $staffCode + '. Do not retry automatically.')
}
