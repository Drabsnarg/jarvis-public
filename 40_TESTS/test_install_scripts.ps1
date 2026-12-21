<#
  Tests for 30_SCRIPTS\install-jarvis.ps1's library (jarvis-install-lib.ps1; D37, A107 B4), run by
  test_install_ps.py in Windows PowerShell 5.1 and PowerShell 7. Only disposable folders: -Repo is
  a jx-repo-* fixture repo (v1.0.2 and v1.0.3 qualified, v0.0.1 a plain tag, v1.0.9 with a failing
  test), -Root a jx-deploy-* stand-in for C:\Jarvis, -Work a jx-* folder for the "Start menu",
  "Desktop" and "Startup" folders and a fake msedge.exe. Deploy is the REAL Invoke-JarvisDeploy
  (its audit gate, the release's tests, backup, switch); the engine is a fake that writes core_start.
  Recorders: task register/unregister, engine start/stop, tray start/stop, the health probe.
  No scheduled task, no real shortcut, no tray, no real C:\Jarvis.
#>
param([string]$Repo, [string]$Root, [string]$Work, [string]$Python, [string]$ReleaseTool, [string]$FakeEngine)

$repoDir = Split-Path -Parent $PSScriptRoot
. (Join-Path $repoDir '30_SCRIPTS\jarvis-deploy-lib.ps1')
. (Join-Path $repoDir '30_SCRIPTS\jarvis-task-lib.ps1')
. (Join-Path $repoDir '30_SCRIPTS\jarvis-install-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else {
        Write-Host "FAIL $what"; $script:fails++
        if ($script:log) { $script:log | Select-Object -Last 30 | ForEach-Object { Write-Host "    | $_" } }
    }
}
function Snap([string]$p) {
    if (-not (Test-Path -LiteralPath $p)) { return '<none>' }
    # names, and each file's size and SHA-256 (folder times are updated lazily by NTFS, so not compared)
    return ((Get-ChildItem -LiteralPath $p -Recurse -Force | Sort-Object FullName | ForEach-Object {
        if ($_.PSIsContainer) { "$($_.FullName)\" } else { "$($_.FullName)|$($_.Length)|$((Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash)" }
    }) -join "`n")
}
function Current { (Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)).Last }

foreach ($d in 'menu', 'desk', 'startup') { New-Item -ItemType Directory -Path (Join-Path $Work $d) -Force | Out-Null }
$edge = Join-Path $Work 'msedge.exe'
Set-Content -LiteralPath $edge -Value 'x'
$specs = Get-JarvisShortcutSpecs -Root $Root -Python $Python -Edge $edge -StartMenuDir (Join-Path $Work 'menu') `
    -DesktopDir (Join-Path $Work 'desk') -StartupDir (Join-Path $Work 'startup')

$command = Get-JarvisCommandSpec -Root $Root -Python $Python
$script:userPath = 'C:\Tools;%USERPROFILE%\bin'; $script:pathWrites = 0

$script:log = New-Object System.Collections.ArrayList
$script:task = $false; $script:registered = 0; $script:unregistered = @(); $script:engineStarts = 0; $script:engineStops = 0
$script:trayStarts = @(); $script:trayStops = 0; $script:searxngInstalls = 0; $script:probes = @(); $script:sleeps = 0; $script:clock = Get-Date '2026-10-27T12:00:00'
$green = '{"status": "green", "text": "Jarvis is healthy.", "paused": false, "core_running": true, "dashboard": {"state": "running", "paused": false, "failed": false, "beat_age_s": 4}}'
$amber = '{"status": "amber", "text": "Jarvis is running, but its health isn''t confirmed.", "paused": false, "core_running": true, "dashboard": {"state": "running", "paused": false, "failed": false, "beat_age_s": 4}}'
$script:answers = @($green)
function Fx([hashtable]$over = @{}) {
    $fx = @{
        Say = { param($l) $null = $script:log.Add($l) }
        PowerShell51 = { Get-JarvisPowerShell51 }
        FindPwsh = { 'C:\pwsh\pwsh.exe' }
        PythonVersion = { param($py) '3.12' }
        LabelOf = { param($p) 'AITOOLS' }
        OriginOf = { param($r) 'https://github.com/Drabsnarg/Jarvis.git' }
        TaskExists = { param($n) $script:task }
        EngineRunning = { $true }
        StopEngine = { $script:engineStops++ }
        StartEngine = { if (-not $script:task) { return $false }; $script:engineStarts++; $null = & $Python -I -B $FakeEngine $Root; $true }
        RegisterTask = { param($name, $parts) $script:registered++; $script:task = $true }
        UnregisterTask = { param($name) $script:unregistered += $name; $script:task = $false }
        ItemExists = { param($p) Test-Path -LiteralPath $p -PathType Leaf }
        WriteItem = { param($s) New-JarvisShortcut -Spec $s }
        ReadItem = {
            param($s)
            if ($s.Kind -eq 'url') { return [pscustomobject]@{ Target = ((Get-Content -LiteralPath $s.Path)[1]).Substring(4); Arguments = '' } }
            $l = (New-Object -ComObject WScript.Shell).CreateShortcut($s.Path)
            [pscustomobject]@{ Target = $l.TargetPath; Arguments = $l.Arguments }
        }
        RemoveItem = { param($p) Remove-Item -LiteralPath $p -ErrorAction Stop }
        WriteCommand = { param($c) Set-Content -LiteralPath $c.Path -Value $c.Content -Encoding ASCII -ErrorAction Stop }
        ReadCommand = { param($p) Get-Content -LiteralPath $p -ErrorAction SilentlyContinue }
        GetUserPath = { $script:userPath }
        SetUserPath = { param($v) $script:pathWrites++; $script:userPath = $v }
        StartTray = { param($s) $script:trayStarts += $s.Arguments }
        StopTray = { $script:trayStops++ }
        Probe = { $a = $script:answers[[Math]::Min($script:probes.Count, $script:answers.Count - 1)]; $script:probes += $a; $a }
        AcceptWorkflow = { param($tag, $class) 'ACCEPTED: fixture workflow verified' }
        InstallSearxng = { $script:searxngInstalls++; 0 }
        Sleep = { $script:sleeps++; $script:clock = $script:clock.AddSeconds(10) }
        Now = { $script:clock }
    }
    foreach ($k in $over.Keys) { $fx[$k] = $over[$k] }
    return $fx
}
function Install([string]$Mode, [string]$Tag, [switch]$Apply, [hashtable]$Over = @{}, [string]$At = $Root, [int]$Timeout = 60, [object[]]$With,
                 $Cmd = $command) {
    $script:log.Clear()
    $use = $specs
    if ($PSBoundParameters.ContainsKey('With')) { $use = $With }
    return Invoke-JarvisInstall -Mode $Mode -Tag $Tag -Apply:$Apply -Root $At -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool `
        -TestRoot -Fx (Fx $Over) -Specs $use -HealthTimeout $Timeout -Command $Cmd
}
function Logged([string]$like) { return [bool]($script:log | Where-Object { $_ -like $like }) }

# ---------------------------------------------------------------- dry run: the plan, nothing changed
$before = Snap $Root; $beforeWork = Snap $Work
$r = Install 'install' 'v1.0.2'
Check ($r.Code -eq 0 -and (Logged 'Plan (install):') -and (Logged 'DRY RUN: nothing was changed.*')) "dry run prints the plan (code $($r.Code))"
Check ((Logged '  `[OK`] Release qualification: v1.0.2 qualifies (Tests: 2*') -and (Logged '  `[OK`] Python 3.12:*') -and (Logged '  `[OK`] Paths:*')) 'preflight: qualification, Python, paths'
Check ((Logged '*Deploy v1.0.2 with deploy-jarvis.ps1*') -and (Logged '*Register the JarvisEngine logon task*') -and (Logged "*Write $($specs[0].Path)")) 'the plan names deploy, the task and each shortcut'
Check ((Snap $Root) -eq $before -and (Snap $Work) -eq $beforeWork -and $r.Log -eq '') 'dry run: no file anywhere, no log'
Check ($script:registered -eq 0 -and $script:engineStarts -eq 0 -and $script:trayStarts.Count -eq 0 -and $script:probes.Count -eq 0) 'dry run: no effect ran'
Check ((Logged "*. Write $($command.Path) (the jarvis command)") -and (Logged "*. Add $($command.Dir) to your user PATH*") -and (Logged 'Found: *command absent (not on PATH)')) 'the plan names the jarvis command and the PATH step'
Check ($script:pathWrites -eq 0 -and $script:userPath -eq 'C:\Tools;%USERPROFILE%\bin') 'dry run: the user PATH is untouched'

# ---------------------------------------------------------------- the jarvis command (UI round PART 1)
Check ($command.Path -eq "$Root\bin\jarvis.cmd" -and $command.Content[0] -eq '@echo off' -and
       $command.Content[1] -eq ('"{0}" -I -B "{1}\current\20_SRC\jarvis_engine\run_jarvis.py" --home "{1}\home" %*' -f $Python, $Root)) "the shim runs the release with the deployed home ($($command.Content[1]))"
Check ((Test-JarvisCommandIsOurs $command.Content) -and -not (Test-JarvisCommandIsOurs @('@echo off', 'notepad.exe %*'))) 'only the installer''s shim counts as ours'
Check ((Add-JarvisPathEntry 'C:\A;C:\B' 'C:\Jarvis\bin') -eq 'C:\A;C:\B;C:\Jarvis\bin' -and (Add-JarvisPathEntry '' 'C:\Jarvis\bin') -eq 'C:\Jarvis\bin' -and
       (Add-JarvisPathEntry 'C:\A;c:\jarvis\BIN\;' 'C:\Jarvis\bin') -eq 'C:\A;c:\jarvis\BIN\;') 'PATH: added once, at the end, never twice'
Check ((Remove-JarvisPathEntry 'C:\A;c:\jarvis\bin\;%X%\y' 'C:\Jarvis\bin') -eq 'C:\A;%X%\y' -and (Remove-JarvisPathEntry 'C:\A' 'C:\Jarvis\bin') -eq 'C:\A') 'PATH: only that entry is taken off, the rest kept in order'
$r = Install 'install' 'v1.0.2' -Cmd $null
Check ($r.Code -eq 1 -and (Logged 'INSTALL REFUSED: the jarvis command spec is missing. Nothing was changed.')) 'no command spec: refused'

# ---------------------------------------------------------------- A108-01: Find-JarvisEdge and fail closed
$noKeys = @('HKCU:\SOFTWARE\jx-no-such-key-a108\msedge.exe')
Check ((Find-JarvisEdge -Paths @((Join-Path $Work 'missing\msedge.exe'), $edge) -AppPathKeys $noKeys) -eq $edge) 'Edge: the first existing msedge.exe'
Check ((Find-JarvisEdge -Paths @((Join-Path $Work 'missing\msedge.exe')) -AppPathKeys $noKeys) -eq '') "Edge missing: '' (the default-browser fallback)"
Check ((Find-JarvisEdge -Paths @((Join-Path $Work 'menu'), 'msedge.exe', $FakeEngine) -AppPathKeys $noKeys) -eq '') 'Edge: a folder, a bare name or another file is not Edge'
$found = Find-JarvisEdge
Check ($found -eq '' -or ((Split-Path -Leaf $found) -ieq 'msedge.exe' -and (Test-Path -LiteralPath $found -PathType Leaf))) "Edge on this PC: '$found'"
$noEdge = Get-JarvisShortcutSpecs -Root $Root -Python $Python -Edge '' -StartMenuDir (Join-Path $Work 'menu') `
    -DesktopDir (Join-Path $Work 'desk') -StartupDir (Join-Path $Work 'startup')
Check ((Test-JarvisShortcutSpecs $specs) -eq '' -and (Test-JarvisShortcutSpecs $noEdge) -eq '') 'the specs pass, with Edge and without'
Check ((Test-JarvisShortcutSpecs $null) -like '*missing*' -and (Test-JarvisShortcutSpecs @()) -like '*missing*' -and
       (Test-JarvisShortcutSpecs @($specs[0], $specs[1])) -like '*incomplete*') 'null, empty and partial specs are refused'
$refusals = @(
    @{ What = 'null specs'; With = $null; Over = @{} },
    @{ What = 'empty specs'; With = @(); Over = @{} },
    @{ What = 'two of three specs'; With = @($specs[0], $specs[2]); Over = @{} },
    @{ What = 'a state error'; With = $specs; Over = @{ ItemExists = { param($p) throw 'disk gone' } } },
    @{ What = 'a non-terminating state error'; With = $specs; Over = @{ TaskExists = { param($n) Write-Error 'task query failed'; $false } } }
)
foreach ($c in $refusals) {
    foreach ($apply in $false, $true) {
        $before = Snap $Root; $beforeWork = Snap $Work
        $r = Install 'install' 'v1.0.2' -Apply:$apply -Over $c.Over -With $c.With
        $ok = $r.Code -eq 1 -and (Logged 'INSTALL REFUSED: *Nothing was changed.') -and -not (Logged 'Plan (*') -and
              -not (Logged 'DRY RUN*') -and -not (Logged 'INSTALLED:*') -and $r.Log -eq ''
        Check $ok "$($c.What), apply=$($apply): INSTALL REFUSED, code 1, no plan (code $($r.Code))"
        Check ((Snap $Root) -eq $before -and (Snap $Work) -eq $beforeWork -and $script:registered -eq 0 -and $script:trayStarts.Count -eq 0) "$($c.What), apply=$($apply): nothing changed"
    }
}
$r = Install 'repair' '' -At (Join-Path $Work 'jx-empty') -With $null
Check ($r.Code -eq 1 -and (Logged 'INSTALL REFUSED: the shortcut specs are missing*')) 'repair with null specs is refused too'

# ---------------------------------------------------------------- preflight refusals (with -Apply: still nothing changes)
$r = Install 'install' 'v1.0.2' -Apply -Over @{ PythonVersion = { param($py) '3.11' } }
Check ($r.Code -eq 2 -and (Logged '  `[STOP`] Python 3.12: found Python 3.11*') -and (Logged 'STOPPED: a preflight check failed; nothing was changed.')) 'wrong Python stops it'
$r = Install 'install' 'v1.0.2' -Apply -Over @{ LabelOf = { param($p) 'DATA' } }
Check ($r.Code -eq 2 -and (Logged "  ``[STOP``] AITOOLS drive: the repo is not on the AITOOLS drive (label 'DATA')*")) 'repo off AITOOLS stops it'
# D43: off AITOOLS, only the verified clone <Root>\source counts (exact path, a plain folder, origin Drabsnarg/Jarvis)
$cloneRoot = Join-Path $Work 'jx-clone-root'
$null = New-Item -ItemType Directory -Force -Path (Join-Path $cloneRoot 'source')
$fxc = Fx @{ LabelOf = { param($p) 'DATA' } }
Check (Test-JarvisVerifiedClone -Repo (Join-Path $cloneRoot 'source') -Root $cloneRoot -Fx $fxc) 'the verified clone is accepted off the AITOOLS drive'
Check (-not (Test-JarvisVerifiedClone -Repo (Join-Path $cloneRoot 'other') -Root $cloneRoot -Fx $fxc)) 'any other folder is not'
Check (-not (Test-JarvisVerifiedClone -Repo (Join-Path $cloneRoot 'source') -Root $cloneRoot -Fx (Fx @{ OriginOf = { param($r) 'https://github.com/someone/Jarvis.git' } }))) 'a clone of another repo is not'
Check (-not (Test-JarvisVerifiedClone -Repo (Join-Path $cloneRoot 'source') -Root $cloneRoot -Fx (Fx @{ OriginOf = { param($r) 'https://github.com/Drabsnarg/Jarvis.git.evil.example' } }))) 'a look-alike origin is not'
$jl = Join-Path $cloneRoot 'linked'
$null = & cmd /c mklink /J "$jl" "$(Join-Path $cloneRoot 'source')" 2>&1
if (Test-Path -LiteralPath $jl) {
    Check (-not (Test-JarvisVerifiedClone -Repo $jl -Root $cloneRoot -Fx $fxc)) 'a junction is not'
    cmd /c rmdir "$jl" | Out-Null
}
$pre = Get-JarvisInstallPreflight -Mode 'repair' -Tag '' -Root $cloneRoot -Repo (Join-Path $cloneRoot 'source') -Python $Python -ReleaseTool $ReleaseTool -TestRoot -Fx $fxc
Check (@($pre | Where-Object { $_.Name -eq 'AITOOLS drive' -and $_.Status -eq 'OK' -and $_.Detail -like '*verified clone of Drabsnarg/Jarvis*' }).Count -eq 1) 'the preflight says OK for the verified clone'
$pre = Get-JarvisInstallPreflight -Mode 'install' -Tag 'v1.0.2' -Root $Root -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool `
    -TestRoot -ExpeditedLocalInstall -Fx (Fx)
Check ((@($pre | Where-Object { $_.Name -eq 'D92 release class' -and $_.Status -eq 'STOP' }).Count -eq 1) -and
       (@($pre | Where-Object { $_.Name -eq 'Release qualification' }).Count -eq 0)) `
    'expedited local preflight defaults to Full and refuses an unmapped candidate without calling tag qualification'
$ep = Get-JarvisInstallPlan -Mode 'install' -Tag 'v1.0.2' -State ([pscustomobject]@{ Current = 'v1.0.1'; TaskPresent = $true; Items = @{}; CommandPresent = $true; OnPath = $true }) `
    -Specs @() -HealthTimeout 60 -Command $command -ExpeditedLocalInstall -ReleaseClass Standard `
    -ReleaseJustification 'bounded fixture' -PlanId 'fixture-plan-id'
Check ((@($ep.Steps | Where-Object { $_ -like '*complete suite and independent audit are deferred only for Rapid/Standard*' }).Count -eq 1) -and
       (@($ep.Steps | Where-Object { $_ -like '*manager files*' -and $_ -like '*failed start rolls back*' }).Count -eq 1)) `
    'D92 expedited plan defers only Rapid/Standard evidence and preserves manager backup and failed-start rollback'
$fullRefused = $false
try { $null = Get-JarvisInstallPlan -Mode 'install' -Tag 'v1.1.18' -State ([pscustomobject]@{ Current = 'v1.1.17'; TaskPresent = $true }) `
    -Specs @() -HealthTimeout 60 -Command $command -ExpeditedLocalInstall -ReleaseClass Full } catch { $fullRefused = $true }
Check $fullRefused 'ordinary expedited Full remains refused'
$d93plan = Get-JarvisInstallPlan -Mode 'install' -Tag 'v1.1.18' -State ([pscustomobject]@{ Current = 'v1.1.17'; TaskPresent = $true }) `
    -Specs @() -HealthTimeout 60 -Command $command -ExpeditedLocalInstall -ReleaseClass Full -ScopedFullDeferral
Check (@($d93plan.Steps | Where-Object { $_ -like '*D93 one-time Full timing exception*' }).Count -eq 1) 'D93 plan names pending Full suite explicitly'
$r = Install 'install' 'v0.0.1' -Apply
Check ($r.Code -eq 2 -and (Logged '  `[STOP`] Release qualification: REFUSED: v0.0.1 is not an annotated tag*')) 'an unqualified tag stops it (the audit gate)'
$r = Install 'install' 'latest' -Apply
Check ($r.Code -eq 2 -and (Logged '*the tag must look like v1.2.3')) 'a bad tag stops it'
$r = Install 'install' 'v1.0.2' -Apply -At 'C:\Windows'
Check ($r.Code -eq 2 -and (Logged '  `[STOP`] Paths: a test root must be*')) 'an unknown root stops it'
Check ((Snap $Root) -eq $before -and $script:registered -eq 0 -and -not (Test-Path "$Root\releases")) 'refusals changed nothing'
$r = Install 'install' 'v1.0.2' -Apply -Over @{ FindPwsh = { '' } }
Check ((Logged '  `[WARN`] PowerShell 7: pwsh not found*')) 'no pwsh is only a warning'

# ---------------------------------------------------------------- the pwsh-warning run above was a real fresh install
Check ($r.Code -eq 0 -and $r.Installed -eq 'YES' -and $r.Started -eq 'YES' -and $r.Healthy -eq 'YES') "fresh install: INSTALLED / STARTED / HEALTHY ($($r.Installed) / $($r.Started) / $($r.Healthy))"
Check ((Current) -eq 'v1.0.2' -and (Test-Path -LiteralPath "$Root\releases\v1.0.2\MANIFEST.json")) 'deployed through Invoke-JarvisDeploy'
Check ($script:registered -eq 1 -and (Logged 'REGISTERED: JarvisEngine (*pythonw.exe -I -B *\current\20_SRC\jarvis_engine\run_jarvis.py*core)')) 'the task was registered once'
Check ($script:engineStarts -ge 1) 'the engine was started after the task existed'
Check ((@($specs | Where-Object { Test-Path -LiteralPath $_.Path }).Count -eq 3)) 'the three shortcut items were written'
Check ((Test-Path -LiteralPath $command.Path) -and ((Get-Content -LiteralPath $command.Path) -join '|') -eq ($command.Content -join '|') -and (Logged "WROTE: $($command.Path) (the jarvis command)")) 'the jarvis command was written'
Check ($script:userPath -eq "C:\Tools;%USERPROFILE%\bin;$Root\bin" -and $script:pathWrites -eq 1 -and (Logged "ADDED: $Root\bin to your user PATH*")) "the user PATH gained the bin folder, keeping the rest ($($script:userPath))"
Check ($script:trayStops -ge 1 -and $script:trayStarts.Count -eq 1 -and $script:trayStarts[0] -like '*\current\20_SRC\jarvis_tray\jarvis-tray.ps1*') 'the tray was (re)started from the release'
Check ((Logged 'INSTALLED: YES') -and (Logged 'STARTED: YES') -and (Logged 'HEALTHY: YES')) 'three separate report lines'
Check ($script:searxngInstalls -eq 1 -and (Logged 'BUILT-IN SEARCH: installed*')) 'v1.1.20 A1: a healthy install also installs the built-in search once'
Check ($r.Log -like "$Root\logs\install_*.txt" -and (Test-Path -LiteralPath $r.Log)) "the log is written ($($r.Log))"
$logText = Get-Content -Raw -LiteralPath $r.Log
Check ($logText -like '*HEALTHY: YES*' -and $logText -like '*DEPLOYED v1.0.2*') 'the log holds the run'

# ---------------------------------------------------------------- the installed v1.0.2 is detected: an upgrade
$r = Install 'install' 'v1.0.3'
Check ($r.Code -eq 0 -and (Logged 'Plan (upgrade):') -and (Logged '*Upgrade v1.0.2 -> v1.0.3*') -and (Logged 'Found: current release v1.0.2; JarvisEngine task present*')) 'v1.0.2 installed: v1.0.3 is planned as an upgrade'
Check (-not (Logged '*Register the JarvisEngine logon task*')) 'an existing task is not registered again'
Check ((Logged 'Found: *command present (on PATH)') -and -not (Logged '*. Add * to your user PATH*')) 'an upgrade sees the command on PATH and does not add it again'
$script:answers = @($amber, $amber, $green); $script:probes = @()
$r = Install 'install' 'v1.0.3' -Apply -Over @{ InstallSearxng = { 'uv_missing' } }
Check (Logged 'BUILT-IN SEARCH: not installed (uv_missing)*') 'v1.1.20 A1: a failed built-in search install is reported and never fails the install'
Check ($r.Code -eq 0 -and $r.Installed -eq 'YES' -and $r.Started -eq 'YES' -and $r.Healthy -eq 'YES') "upgrade applied ($($r.Installed) / $($r.Started) / $($r.Healthy))"
Check ((Current) -eq 'v1.0.3' -and (Test-Path -LiteralPath "$Root\releases\v1.0.2") -and (Test-Path -LiteralPath "$Root\releases\v1.0.3")) 'current is v1.0.3; v1.0.2 is kept'
Check ((Logged 'DEPLOYED v1.0.3 (previous: v1.0.2; database: BACKED UP *pre-v1.0.3.db)') -and (Test-Path -LiteralPath "$Root\home\data\jarvis.db")) 'the database was backed up and kept'
Check ($script:registered -eq 1 -and $script:engineStops -ge 1) 'no second task; the deploy stopped and restarted the engine'
Check ($script:probes.Count -eq 3 -and $script:sleeps -ge 2) 'HEALTHY waited through amber to green'

$r = Install 'install' 'v1.0.3' -Apply
Check ($r.Code -eq 2 -and (Logged 'STOPPED: Jarvis v1.0.3 is already installed; run -Repair*')) 'the same tag again: use -Repair'
$at = [array]::IndexOf(@($script:log), (@($script:log) | Where-Object { $_ -like 'Found: *' } | Select-Object -Last 1))
Check ($at -ge 0 -and "$(@($script:log)[$at + 1])" -like 'STOPPED: Jarvis v1.0.3 is already installed*' -and -not (Logged '*nothing installed yet*')) 'A109-02: already installed is said up front, with no plan'

$r = Install 'install' 'v1.0.2' -Apply
Check ($r.Code -eq 2 -and (Logged 'STOPPED: v1.0.2 is older than the installed v1.0.3; use rollback-jarvis.ps1*')) 'an older tag is refused'

# ---------------------------------------------------------------- a failing deploy rolls nothing forward
$items = Snap $Work
$r = Install 'install' 'v1.0.9' -Apply
Check ($r.Code -eq 1 -and $r.Installed -eq 'NO' -and (Logged "DEPLOY FAILED (D4 tests): the release's tests exited 1*")) "a failing release test: INSTALLED NO ($($r.Installed))"
Check ((Current) -eq 'v1.0.3' -and (Snap $Work) -eq $items -and (Logged 'HEALTHY: NO')) 'current unchanged, no shortcut touched'

# ---------------------------------------------------------------- repair: only what is missing; HEALTHY NO undoes nothing, and the exit code says so (3)
Remove-Item -LiteralPath ($specs | Where-Object Id -eq 'desktop').Path
$deskWas = Snap (Join-Path $Work 'menu')
$script:answers = @($amber); $script:probes = @()
$r = Install 'repair' '' -Apply -Timeout 30
Check ($r.Code -eq 3 -and (Logged 'Plan (repair):') -and (Logged "WROTE: $(($specs | Where-Object Id -eq 'desktop').Path)") -and -not (Logged "WROTE: $(($specs | Where-Object Id -eq 'start-menu').Path)")) 'repair writes only the missing item'
Check ((Snap (Join-Path $Work 'menu')) -eq $deskWas) 'a present item is left alone'
Check ((Logged "*. Keep $($command.Path) (present)") -and -not (Logged "WROTE: $($command.Path)*")) 'repair keeps a present jarvis command'
Check ($r.Installed -eq 'YES' -and $r.Started -eq 'YES' -and $r.Healthy -like 'NO (not healthy after 30 s: health amber*') "HEALTHY NO says why ($($r.Healthy))"
Check ($r.Code -eq 3 -and $r.Installed -eq 'YES') "HEALTHY NO exits 3, and the install stands (code $($r.Code))"
$r = Install 'repair' '' -Apply -Timeout 30 -Over @{ EngineRunning = { $false }; StartEngine = { $false } }
Check ($r.Code -eq 3 -and $r.Healthy -eq 'NO (not started)') "not started counts as not healthy (code $($r.Code), $($r.Healthy))"
$script:answers = @($green); $script:probes = @()
$r = Install 'repair' '' -Apply -Timeout 30
Check ($r.Code -eq 0 -and $r.Healthy -eq 'YES') "HEALTHY YES still exits 0 (code $($r.Code))"
$script:answers = @($amber); $script:probes = @()
Remove-Item -LiteralPath $command.Path
$script:userPath = 'C:\Tools'
$r = Install 'repair' '' -Apply -Timeout 10
Check ((Logged "*. Write the missing $($command.Path) (the jarvis command)") -and (Test-Path -LiteralPath $command.Path) -and $script:userPath -eq "C:\Tools;$Root\bin") 'repair puts back a missing command and PATH entry'
$r = Install 'repair' '' -At (Join-Path $Work 'jx-empty')
Check ($r.Code -eq 2) 'repair with nothing installed stops'

# ---------------------------------------------------------------- uninstall: removes only ours, keeps every bit of data
$desk = $specs | Where-Object Id -eq 'desktop'
New-JarvisShortcut -Spec ([pscustomobject]@{ Id = 'x'; Path = $desk.Path; Kind = 'lnk'; Target = 'C:\Windows\notepad.exe'; Arguments = ''
                                              WorkingDirectory = 'C:\'; Description = 'CJ''s own'; WindowStyle = 1 })
$keep = Snap $Root
$r = Install 'uninstall' ''
if ((Snap $Root) -ne $keep) { Compare-Object ($keep -split "`n") ((Snap $Root) -split "`n") | ForEach-Object { Write-Host "    diff $($_.SideIndicator) $($_.InputObject)" } }
Check ($r.Code -eq 0 -and (Logged 'Plan (uninstall):') -and (Logged '*Stop JarvisEngine and remove the logon task*') -and (Snap $Root) -eq $keep) 'uninstall dry run changes nothing'
$r = Install 'uninstall' '' -Apply
Check ($r.Code -eq 0 -and $script:unregistered -contains 'JarvisEngine' -and -not $script:task) 'the task is removed'
Check ($script:trayStops -ge 1 -and (Logged 'STOPPED: the tray icon')) 'the tray is stopped'
Check (-not (Test-Path -LiteralPath ($specs | Where-Object Id -eq 'start-menu').Path) -and -not (Test-Path -LiteralPath ($specs | Where-Object Id -eq 'tray-startup').Path)) 'its shortcut and Startup item are removed'
Check ((Test-Path -LiteralPath $desk.Path) -and (Logged "LEFT: $($desk.Path) (not one the installer made)")) "a same-named shortcut of CJ's is left"
Check (-not (Test-Path -LiteralPath $command.Path) -and (Logged "REMOVED: $($command.Path)")) 'the jarvis command is removed'
Check ($script:userPath -eq 'C:\Tools' -and (Logged "REMOVED: $Root\bin from your user PATH")) "its PATH entry is taken off, the rest kept ($($script:userPath))"
foreach ($p in 'releases\v1.0.2', 'releases\v1.0.3', 'home\data\jarvis.db', 'backups', 'logs') {
    Check (Test-Path -LiteralPath (Join-Path $Root $p)) "kept: $p"
}
Check ((Logged 'LEFT: * (data, releases, logs, backups), C:\JarvisBackup and every Credential Manager entry*')) 'it says what it left'
Check ($r.Log -like "$Root\logs\install_*.txt") 'uninstall logs too'

Write-Host ("RESULT: {0} ({1} checks)" -f $(if ($script:fails) { "FAIL ($script:fails)" } else { 'PASS' }), $script:checks)
if ($script:fails) { exit 1 }
exit 0
