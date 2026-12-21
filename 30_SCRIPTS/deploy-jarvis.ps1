<#
.SYNOPSIS
  Deploy a qualified Jarvis release to C:\Jarvis (STEP4_DESIGN section 7). CJ runs this.

.DESCRIPTION
  A qualified release is an annotated tag vX.Y.Z whose message names a READY Codex audit
  (Audit: 60_AUDIT/<file>.md) and the test count (Tests: <N>), with no code change after the
  audited commit, and the same tag on GitHub. The script checks that, exports the tag into
  C:\Jarvis\releases\<tag>, checks every file against git, runs the release's own tests, backs up
  the database, points C:\Jarvis\current at the new folder in one step and restarts the logon
  task (if installed), then waits for the new version to report in. Any failure stops it with
  "DEPLOY FAILED (<step>): <why>"; a failed start switches back to the previous release.
  It only reads this repo; it writes only under C:\Jarvis.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\deploy-jarvis.ps1 -Tag v1.0.0
#>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$Tag)

. (Join-Path $PSScriptRoot 'jarvis-deploy-lib.ps1')
$python = (Get-Command python.exe -ErrorAction Stop).Source
try {
    $r = Invoke-JarvisDeploy -Tag $Tag -Root 'C:\Jarvis' -Repo (Split-Path -Parent $PSScriptRoot) -Python $python `
        -ReleaseTool (Join-Path $PSScriptRoot 'jarvis_release.py') -RemoteCheck `
        -StopEngine { Stop-JarvisEngineTask } -StartEngine { Start-JarvisEngineTask }
    Write-Host ("DEPLOYED {0} (previous: {1}; started: {2})" -f $r.Tag, $r.Previous, $r.Started)
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
