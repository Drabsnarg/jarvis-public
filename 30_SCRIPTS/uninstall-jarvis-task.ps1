<#
.SYNOPSIS
  Remove the "JarvisEngine" logon task (STEP4_DESIGN section 8). CJ runs this.

.DESCRIPTION
  Stops and unregisters the task if it exists. A running Jarvis is first asked to end cleanly. Touches nothing else: the releases, the data in
  C:\Jarvis\home and the backups stay as they are.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\uninstall-jarvis-task.ps1
#>
[CmdletBinding()]
param()

. (Join-Path $PSScriptRoot 'jarvis-task-lib.ps1')
try {
    $removed = Uninstall-JarvisTask -Unregister {
        param($name)
        try {
            . (Join-Path $PSScriptRoot 'jarvis-stop-lib.ps1')
            Request-JarvisGracefulStop -Name $name
        } catch { Write-Host "Jarvis could not be asked to stop by itself ($($_.Exception.Message)). Emails held for your trusted list were NOT refused: one could still be sent after the next start." }
        Stop-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
        Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction Stop
    }
    if ($removed) { Write-Host 'REMOVED JarvisEngine' } else { Write-Host 'NOT INSTALLED: nothing to remove' }
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
