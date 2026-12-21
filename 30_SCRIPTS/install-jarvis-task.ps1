<#
.SYNOPSIS
  Register the "JarvisEngine" logon task (STEP4_DESIGN section 8). CJ runs this once, after the
  first deploy, from his own non-elevated prompt.

.DESCRIPTION
  At CJ's logon, as CJ (not elevated, only while logged on), it runs:
    pythonw.exe -I -B C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home core
  One instance, no time limit, restart every minute up to 3 times if it fails. It does not start
  the task now; log off and on, or run: Start-ScheduledTask -TaskName JarvisEngine

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis-task.ps1
#>
[CmdletBinding()]
param()

. (Join-Path $PSScriptRoot 'jarvis-task-lib.ps1')
try {
    $python = (Get-Command python.exe -ErrorAction Stop).Source
    $spec = Install-JarvisTask -Root 'C:\Jarvis' -Python $python -Register {
        param($name, $parts)
        Register-ScheduledTask -TaskName $name -Action $parts.Action -Trigger $parts.Trigger -Principal $parts.Principal `
            -Settings $parts.Settings -ErrorAction Stop | Out-Null
    }
    Write-Host ("INSTALLED {0}: {1} {2}" -f $spec.Name, $spec.Execute, $spec.Argument)
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
}
