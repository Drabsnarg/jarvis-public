<#
.SYNOPSIS
  Go back to the previous deployed Jarvis release (STEP4_DESIGN section 7). CJ runs this.

.DESCRIPTION
  Takes the release it expects to leave and the release it expects to reach, and refuses before
  anything changes unless both match what it reads. The target is the release before the current
  one in C:\Jarvis\releases\history.json that still matches its manifest. It stops the logon
  task, restores the pre-deploy database backup if the failed release changed the database's
  version (moving the failed files aside, never deleting them), points C:\Jarvis\current back in
  one step and starts the task again. Writes only under C:\Jarvis.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\rollback-jarvis.ps1 -ExpectedCurrent v1.1.8 -ExpectedTarget v1.1.7
#>
[CmdletBinding()]
param([string]$ExpectedCurrent = '', [string]$ExpectedTarget = '')

. (Join-Path $PSScriptRoot 'jarvis-deploy-lib.ps1')
$python = (Get-Command python.exe -ErrorAction Stop).Source
try {
    $r = Invoke-JarvisRollback -Root 'C:\Jarvis' -Python $python -ReleaseTool (Join-Path $PSScriptRoot 'jarvis_release.py') `
        -ExpectedCurrent $ExpectedCurrent -ExpectedTarget $ExpectedTarget -StopEngine { Stop-JarvisEngineTask } -StartEngine { Start-JarvisEngineTask }
    Write-Host (Format-JarvisRollbackResult $r)
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
