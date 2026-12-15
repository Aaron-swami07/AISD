$ErrorActionPreference = 'Stop'
$backupBackend = [System.IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
$backupRoot = Join-Path $backupBackend '.local-ops'
$backupDestination = Join-Path $backupRoot 'backups'
$backupUser = [System.Security.Principal.WindowsIdentity]::GetCurrent().User
$backupSystem = [System.Security.Principal.SecurityIdentifier]::new('S-1-5-18')

foreach ($backupPath in @($backupRoot, $backupDestination)) {
    if (-not (Test-Path -LiteralPath $backupPath)) {
        New-Item -ItemType Directory -Path $backupPath | Out-Null
    }
    $backupItem = Get-Item -LiteralPath $backupPath -Force
    if (-not $backupItem.PSIsContainer -or ($backupItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
        throw 'Backup path must be a local directory without reparse points.'
    }
    # Change the DACL only. Windows PowerShell Set-Acl can try to persist audit
    # sections and require SeSecurityPrivilege even for an owner-owned directory.
    $backupOwner = [System.IO.Directory]::GetAccessControl($backupPath, 'Owner').GetOwner([System.Security.Principal.SecurityIdentifier])
    if ($backupOwner.Value -ne $backupUser.Value) { throw 'Backup directory must be owned by the current user.' }
    $backupAcl = [System.IO.Directory]::GetAccessControl($backupPath, 'Access')
    $backupAcl.SetAccessRuleProtection($true, $false)
    foreach ($backupOldRule in @($backupAcl.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier]))) {
        $backupAcl.RemoveAccessRuleSpecific($backupOldRule)
    }
    foreach ($backupSid in @($backupUser, $backupSystem)) {
        $backupRule = [System.Security.AccessControl.FileSystemAccessRule]::new(
            $backupSid, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
        $backupAcl.AddAccessRule($backupRule)
    }
    [System.IO.Directory]::SetAccessControl($backupPath, $backupAcl)
    $backupActual = [System.IO.Directory]::GetAccessControl($backupPath, 'Access')
    if (-not $backupActual.AreAccessRulesProtected) { throw 'Backup ACL inheritance remains enabled.' }
    $backupRules = $backupActual.GetAccessRules($true, $true, [System.Security.Principal.SecurityIdentifier])
    foreach ($backupRule in $backupRules) {
        if ($backupRule.IdentityReference.Value -notin @($backupUser.Value, $backupSystem.Value) -or
            $backupRule.AccessControlType -ne 'Allow') { throw 'Unexpected backup ACL entry.' }
    }
}
Write-Output 'PRIVATE_BACKUP_ACL_VERIFIED'
