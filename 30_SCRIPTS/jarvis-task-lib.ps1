<#
  Functions for install-jarvis-task.ps1 and uninstall-jarvis-task.ps1 (STEP4_DESIGN section 8;
  Phase 0 f.4). Dot-source only; defining these functions does nothing. Windows PowerShell 5.1
  and PowerShell 7.

  The task "JarvisEngine" runs Jarvis while CJ is logged on: trigger at CJ's logon, CJ's own
  user, "run only when user is logged on", not elevated, one instance, no time limit, restart on
  failure every minute up to 3 times. Its action runs the CURRENT release's entry point from
  C:\Jarvis\current with the -I -B interpreter flags; Jarvis itself then refuses to run from
  anything but a verified release folder.

  Registering and removing go only through the -Register / -Unregister script blocks; the
  scripts pass the real cmdlets, the tests pass recorders. New-ScheduledTask* only build objects.
#>

$script:JarvisTaskName = 'JarvisEngine'

function Get-JarvisTaskSpec {
    param([string]$Root = 'C:\Jarvis', [string]$Python, [string]$User = "$env:USERDOMAIN\$env:USERNAME")
    $pythonw = Join-Path (Split-Path -Parent $Python) 'pythonw.exe'
    return [pscustomobject]@{
        Name = $script:JarvisTaskName
        Execute = $pythonw
        Argument = ('-I -B "{0}\current\20_SRC\jarvis_engine\run_jarvis.py" --home "{0}\home" core' -f $Root)
        WorkingDirectory = $Root
        User = $User
        EntryPoint = "$Root\current\20_SRC\jarvis_engine\run_jarvis.py"
    }
}

function New-JarvisTaskParts {
    param($Spec)
    return @{
        Action = New-ScheduledTaskAction -Execute $Spec.Execute -Argument $Spec.Argument -WorkingDirectory $Spec.WorkingDirectory
        Trigger = New-ScheduledTaskTrigger -AtLogOn -User $Spec.User
        Principal = New-ScheduledTaskPrincipal -UserId $Spec.User -LogonType Interactive -RunLevel Limited
        Settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) `
            -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    }
}

function Install-JarvisTask {
    param([string]$Root = 'C:\Jarvis', [string]$Python, [string]$User = "$env:USERDOMAIN\$env:USERNAME",
          [scriptblock]$Exists = { param($n) [bool](Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) },
          [scriptblock]$Register, [switch]$TestRoot)
    $full = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    if (-not $TestRoot -and $full -ne 'C:\Jarvis') { throw 'INSTALL REFUSED: the root must be exactly C:\Jarvis' }
    if ($TestRoot -and -not (Split-Path -Leaf $full).StartsWith('jx-')) { throw 'INSTALL REFUSED: a test root must be a jx-* folder' }
    if (-not (Test-Path -LiteralPath $Python)) { throw "INSTALL REFUSED: python not found at $Python" }
    $spec = Get-JarvisTaskSpec -Root $full -Python $Python -User $User
    if (-not (Test-Path -LiteralPath $spec.Execute)) { throw "INSTALL REFUSED: pythonw.exe not found next to $Python" }
    if (-not (Test-Path -LiteralPath $spec.EntryPoint)) { throw 'INSTALL REFUSED: no deployed release yet (run deploy-jarvis.ps1 first)' }
    if (& $Exists $spec.Name) { throw "INSTALL REFUSED: the $($spec.Name) task already exists (run uninstall-jarvis-task.ps1 first)" }
    $parts = New-JarvisTaskParts -Spec $spec
    & $Register $spec.Name $parts
    return $spec
}

function Uninstall-JarvisTask {
    param([scriptblock]$Exists = { param($n) [bool](Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) },
          [scriptblock]$Unregister)
    if (-not (& $Exists $script:JarvisTaskName)) { return $false }
    & $Unregister $script:JarvisTaskName
    return $true
}
