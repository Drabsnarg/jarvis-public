<#
  Tests for 30_SCRIPTS\jarvis-task-lib.ps1, run by test_task_ps.py in Windows PowerShell 5.1 and
  PowerShell 7. No task is ever registered: -Register / -Unregister / -Exists are recorders.
  -Root is a disposable jx-* folder with a fake current\20_SRC\jarvis_engine\run_jarvis.py.
#>
param([string]$Root, [string]$Python)

. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-task-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function Try-It([scriptblock]$b) { try { & $b } catch { $_.Exception.Message } }

# A107: CJ's real JarvisEngine task may exist (go-live, and deploy's D4 runs these tests on his PC), so
# the proof is that this test changes no Jarvis task: the same names and definitions before and after.
function Get-JarvisTaskSnapshot {
    (@(Get-ScheduledTask -ErrorAction SilentlyContinue | Where-Object TaskName -like '*Jarvis*' | Sort-Object TaskPath, TaskName |
        ForEach-Object { "$($_.TaskPath)$($_.TaskName)|$(Export-ScheduledTask -TaskName $_.TaskName -TaskPath $_.TaskPath)" })) -join "`n"
}
$before = Get-JarvisTaskSnapshot
$spec = Get-JarvisTaskSpec -Root 'C:\Jarvis' -Python 'C:\Py\python.exe' -User 'PC\cj'
Check ($spec.Name -eq 'JarvisEngine') 'task name'
Check ($spec.Execute -eq 'C:\Py\pythonw.exe') 'runs pythonw next to the chosen python'
Check ($spec.Argument -eq '-I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" core') "action arguments ($($spec.Argument))"
Check ($spec.WorkingDirectory -eq 'C:\Jarvis') 'working folder C:\Jarvis'

$parts = New-JarvisTaskParts -Spec $spec
Check ($parts.Trigger.CimClass.CimClassName -eq 'MSFT_TaskLogonTrigger' -and $parts.Trigger.UserId -eq 'PC\cj') 'at logon of CJ only'
Check ($parts.Principal.UserId -eq 'PC\cj' -and "$($parts.Principal.LogonType)" -eq 'Interactive') 'runs as CJ, only while logged on'
Check ("$($parts.Principal.RunLevel)" -eq 'Limited') 'not elevated'
Check ("$($parts.Settings.MultipleInstances)" -eq 'IgnoreNew') 'one instance'
Check ($parts.Settings.ExecutionTimeLimit -eq 'PT0S') 'no time limit'
Check ($parts.Settings.RestartCount -eq 3 -and $parts.Settings.RestartInterval -eq 'PT1M') 'restart every minute, 3 times'
Check (-not $parts.Settings.StopIfGoingOnBatteries -and -not $parts.Settings.DisallowStartIfOnBatteries) 'battery is fine'

$script:registered = @()
$rec = { param($n, $p) $script:registered += , @($n, $p) }
$r = Try-It { Install-JarvisTask -Root $Root -Python $Python -TestRoot -Exists { param($n) $false } -Register $rec }
Check ($r.Name -eq 'JarvisEngine' -and $script:registered.Count -eq 1) "install registers once ($r)"
Check ($script:registered[0][1].Action.Arguments -like '-I -B *\current\20_SRC\jarvis_engine\run_jarvis.py*core') 'the registered action'
$r = Try-It { Install-JarvisTask -Root $Root -Python $Python -TestRoot -Exists { param($n) $true } -Register $rec }
Check ($r -like 'INSTALL REFUSED: the JarvisEngine task already exists*') 'an existing task is not replaced'
$r = Try-It { Install-JarvisTask -Root 'C:\JarvisDev' -Python $Python -Exists { param($n) $false } -Register $rec }
Check ($r -eq 'INSTALL REFUSED: the root must be exactly C:\Jarvis') 'only C:\Jarvis'
[System.IO.File]::Delete((Join-Path $Root 'current\20_SRC\jarvis_engine\run_jarvis.py'))
$r = Try-It { Install-JarvisTask -Root $Root -Python $Python -TestRoot -Exists { param($n) $false } -Register $rec }
Check ($r -like 'INSTALL REFUSED: no deployed release yet*') 'not before the first deploy'
Check ($script:registered.Count -eq 1) 'nothing else was registered'

$script:removed = @()
$un = { param($n) $script:removed += $n }
Check ((Uninstall-JarvisTask -Exists { param($n) $true } -Unregister $un) -and $script:removed -eq @('JarvisEngine')) 'uninstall removes it'
Check (-not (Uninstall-JarvisTask -Exists { param($n) $false } -Unregister $un) -and $script:removed.Count -eq 1) 'nothing to remove'
$after = Get-JarvisTaskSnapshot
Check ($after -ceq $before) 'no Jarvis task was registered, removed or changed (same names and definitions before and after)'

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
