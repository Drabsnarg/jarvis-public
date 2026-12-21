<#
  Tests for 20_SRC\jarvis_tray\jarvis-tray-lib.ps1 and the shortcut specs in
  30_SCRIPTS\jarvis-install-lib.ps1 (D37, A107 B3), run by test_tray_ps.py in Windows PowerShell
  5.1 and PowerShell 7. No icon is shown, no shortcut is written, no browser is opened: every
  effect is a recorder. -Work is a disposable jx-* folder; -FakeEntry is a fake run_jarvis.py that
  echoes its arguments (the real process call path, without the engine).
#>
param([string]$Work, [string]$Python, [string]$FakeEntry)

$repo = Split-Path -Parent $PSScriptRoot
. (Join-Path $repo '20_SRC\jarvis_tray\jarvis-tray-lib.ps1')
# A108-01: the installer library defines its own Find-JarvisEdge too; keep the tray's for its checks.
$trayEdge = ${function:Find-JarvisEdge}
. (Join-Path $repo '30_SCRIPTS\jarvis-install-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function Status([string]$json, [int]$code = 0) { return [pscustomobject]@{ Code = $code; Lines = @('noise', $json) } }

# ---------------------------------------------------------------- state and colour
$green = '{"status": "green", "text": "Jarvis is healthy.", "paused": false, "core_running": true, "notifications_unread": 2, "dashboard": {"state": "running", "paused": false, "failed": false, "beat_age_s": 3}}'
$s = Get-JarvisTrayState -RunCli { param($a) Status $green }
$s = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"dashboard":', '"command_palette":{"shortcut":"Ctrl+Alt+Space","startup":"palette"},"dashboard":') }
Check ($s.Colour -eq 'green' -and $s.Dashboard -eq 'running' -and -not $s.Paused -and $s.Shortcut -eq 'Ctrl+Alt+Space' -and $s.Startup -eq 'palette') 'tray reads configured palette shortcut and startup behavior'
$hk = ConvertTo-JarvisHotkey 'Ctrl+Alt+Space'
Check ($hk.Modifiers -eq (2 -bor 1 -bor 0x4000) -and $hk.VirtualKey -eq 0x20) 'configured chord maps to Win32 modifiers and virtual key'
$hk = ConvertTo-JarvisHotkey 'Win+Shift+K'
Check ($hk.Modifiers -eq (8 -bor 4 -bor 0x4000) -and $hk.VirtualKey -eq 75) 'Windows shortcut chord maps'
Check ($null -eq (ConvertTo-JarvisHotkey 'Ctrl+Alt+Delete') -and $null -eq (ConvertTo-JarvisHotkey 'Ctrl+Ctrl+K')) 'unsupported and duplicate chords use fallback'
$s = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"green"', '"amber"' -replace '"paused": false, "core', '"paused": true, "core') }
Check ($s.Colour -eq 'amber' -and $s.Paused) 'amber and paused'
$s = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"green"', '"red"') }
Check ($s.Colour -eq 'red') 'red'
foreach ($bad in @({ param($a) throw 'boom' }, { param($a) Status $green 1 }, { param($a) Status 'not json' },
                   { param($a) Status ($green -replace '"green"', '"purple"') }, { param($a) $null })) {
    Check ((Get-JarvisTrayState -RunCli $bad).Colour -eq 'grey') 'anything unreadable is grey'
}
$asked = @()
$null = Get-JarvisTrayState -RunCli { param($a) $script:asked = $a; Status $green }
Check (($script:asked -join ' ') -eq 'tray-status') 'the refresh asks only tray-status (read-only)'
$s = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"dashboard": \{[^}]*\}', '"dashboard": null') }
Check ($s.Dashboard -eq 'not installed') 'no dashboard entry (an older release)'
$s = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"failed": false', '"failed": true') }
Check ($s.Dashboard -eq 'failed') 'a failed dashboard'

# ---------------------------------------------------------------- menu
$st = Get-JarvisTrayState -RunCli { param($a) Status $green }
$m = Get-JarvisTrayMenu -State $st
Check ((($m | ForEach-Object Label) -join '|') -eq 'Open dashboard|The Situation|Command palette|Notifications (2 unread)|Stop dashboard|Pause Jarvis|Quit tray') "menu while running ($((($m | ForEach-Object Label) -join '|')))"
Check (-not ($m | Where-Object { $_.Label -match 'kill' -or $_.Id -match 'kill' })) 'no kill item'
$st2 = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace '"paused": false, "failed"', '"paused": true, "failed"' -replace '"paused": false, "core', '"paused": true, "core') }
$m = Get-JarvisTrayMenu -State $st2
Check ((($m | ForEach-Object Label) -join '|') -eq 'Open dashboard|The Situation|Command palette|Notifications (2 unread)|Start dashboard|Resume Jarvis|Quit tray') 'menu while paused'
$m = Get-JarvisTrayMenu -State (Get-JarvisTrayState -RunCli { param($a) $null })
Check ((($m | Where-Object { -not $_.Enabled } | ForEach-Object Id) -join ',') -eq 'dashboard,jarvis') 'grey: notification center remains available'
$long = Get-JarvisTrayState -RunCli { param($a) Status ($green -replace 'Jarvis is healthy.', ('x' * 200)) }
Check ((Get-JarvisTrayTip -State $long).Length -le 63) 'tooltip fits 63 characters'
Check ((Get-JarvisTrayTip -State $long).EndsWith(' - 2 unread')) 'tooltip preserves unread count on long health text'

# ---------------------------------------------------------------- actions (recorders)
$script:cli = @(); $script:opened = 0; $script:questions = @()
$run = { param($a) $script:cli += , ($a -join ' '); [pscustomobject]@{ Code = 0; Lines = @('ok') } }
$open = { param($path) $script:opened++; $script:openedUrl = $path }
$yes = { param($q) $script:questions += $q; $true }
$no = { param($q) $script:questions += $q; $false }
$r = Invoke-JarvisTrayAction -Id 'open' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:opened -eq 1 -and $script:cli.Count -eq 0) 'Open dashboard opens the page and runs nothing'
$r = Invoke-JarvisTrayAction -Id 'situation' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:opened -eq 2 -and $script:cli.Count -eq 0 -and $r -eq 'Opened The Situation.' -and $script:openedUrl -eq '#drawer=situation') 'The Situation opens from the tray'
$r = Invoke-JarvisTrayAction -Id 'palette' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:opened -eq 3 -and $script:cli.Count -eq 0 -and $r -eq 'Opened the command palette.' -and $script:openedUrl -eq '#palette') 'Palette opens through the dashboard link'
$r = Invoke-JarvisTrayAction -Id 'notifications' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:opened -eq 4 -and $script:cli.Count -eq 0 -and $r -eq 'Opened notifications.' -and $script:openedUrl -eq '#drawer=notify') 'Notifications opens the shared center without running commands'
$r = Invoke-JarvisTrayAction -Id 'dashboard' -State $st -RunCli $run -OpenUrl $open -Confirm $no
Check ($script:cli[-1] -eq 'pause --service dashboard' -and $script:questions.Count -eq 0) 'Stop dashboard = per-service pause, no question'
$r = Invoke-JarvisTrayAction -Id 'dashboard' -State $st2 -RunCli $run -OpenUrl $open -Confirm $no
Check ($script:cli[-1] -eq 'resume --service dashboard') 'Start dashboard = per-service resume'
$n = $script:cli.Count
$r = Invoke-JarvisTrayAction -Id 'jarvis' -State $st -RunCli $run -OpenUrl $open -Confirm $no
Check ($script:cli.Count -eq $n -and $r -eq 'Nothing changed.' -and $script:questions[-1] -like 'Pause Jarvis?*') 'Pause Jarvis asks first; No changes nothing'
$r = Invoke-JarvisTrayAction -Id 'jarvis' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:cli[-1] -eq 'pause' -and $r -eq 'Jarvis is paused.') 'Pause Jarvis after Yes = the kill switch'
$r = Invoke-JarvisTrayAction -Id 'jarvis' -State $st2 -RunCli $run -OpenUrl $open -Confirm $yes
Check ($script:cli[-1] -eq 'resume' -and $script:questions[-1] -like 'Resume Jarvis?*') 'Resume Jarvis asks, then resumes'
$r = Invoke-JarvisTrayAction -Id 'quit' -State $st -RunCli $run -OpenUrl $open -Confirm $yes
Check ($r -eq 'quit' -and $script:cli[-1] -eq 'resume') 'Quit tray runs nothing'
$r = Invoke-JarvisTrayAction -Id 'dashboard' -State $st -RunCli { param($a) [pscustomobject]@{ Code = 3; Lines = @('Refused: its parent (or all of Jarvis) is still paused; resume that first.') } } -OpenUrl $open -Confirm $yes
Check ($r -like 'Not done: Refused:*') 'a refusal is shown, not hidden'
$all = ($script:cli | Sort-Object -Unique) -join ','
Check ($all -eq 'pause,pause --service dashboard,resume,resume --service dashboard') "the only CLI commands used ($all)"

# ---------------------------------------------------------------- open: Edge app mode or the default browser
$edge = Join-Path $Work 'msedge.exe'
Set-Content -LiteralPath $edge -Value 'x'
Check ((& $trayEdge -Candidates @((Join-Path $Work 'none.exe'), $edge)) -eq $edge) 'Edge found'
Check ((& $trayEdge -Candidates @((Join-Path $Work 'none.exe'))) -eq '') 'no Edge'
$e = (Find-JarvisEdge -Candidates @((Join-Path $Work 'none.exe'), $edge)) -eq [IO.Path]::GetFullPath($edge) -and (Find-JarvisEdge -Candidates @((Join-Path $Work 'none.exe'))) -eq ''
Check $e 'the installer''s Find-JarvisEdge answers -Candidates the same way'
$c = Get-JarvisOpenCommand -Edge $edge
Check ($c.File -eq $edge -and $c.Arguments -eq '--app=http://127.0.0.1:8765/') 'Edge app mode'
$c = Get-JarvisOpenCommand -Edge ''
Check ($c.File -eq 'http://127.0.0.1:8765/' -and $c.Kind -eq 'default-browser') 'falls back to the default browser'

# ---------------------------------------------------------------- the real CLI call path (fake entry)
$paths = Get-JarvisTrayPaths -Root (Join-Path $Work 'root') -Python $Python
$paths.Entry = $FakeEntry
$r = Invoke-JarvisTrayCli -Paths $paths -Arguments @('pause', '--service', 'dashboard')
Check ($r.Code -eq 0 -and ($r.Lines -join '|') -like "*--home|*\root\home|pause|--service|dashboard*") "runs python -I -B entry --home home args ($($r.Lines -join '|'))"
$p = Get-JarvisTrayPaths -Root 'C:\Jarvis' -Python 'C:\Py\python.exe'
Check ($p.Entry -eq 'C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py' -and $p.Home -eq 'C:\Jarvis\home') 'the deployed entry and home'

# ---------------------------------------------------------------- A107-C02: one deadline for the child and both pipes
function FakeCli([string]$file, [string]$code) {
    $f = Join-Path $Work $file
    Set-Content -LiteralPath $f -Value $code -Encoding ascii
    $q = Get-JarvisTrayPaths -Root (Join-Path $Work 'root') -Python $Python
    $q.Entry = $f
    return $q
}
function Gone([string]$pidFile) {
    $n = [int](Get-Content -LiteralPath $pidFile)
    return ($null -eq (Get-Process -Id $n -ErrorAction SilentlyContinue))
}
# Codex's stalled child (70_LOGS/codex_a107_tray_timeout_probe.py): it sleeps with both pipes open.
$stalled = FakeCli 'stalled.py' "import os, sys, time`nopen(sys.argv[0] + '.pid', 'w').write(str(os.getpid()))`ntime.sleep(60)`nprint('finished')"
$script:idles = 0
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$r = Invoke-JarvisTrayCli -Paths $stalled -Arguments @('tray-status') -TimeoutMs 3000 -Idle { $script:idles++ }
$ms = $sw.ElapsedMilliseconds
Check ($r.Code -eq -1 -and @($r.Lines).Count -eq 0) 'stalled child: the timeout result'
Check ($ms -ge 2900 -and $ms -lt 5000) "stalled child: back at the deadline plus a small margin ($ms ms for 3000)"
Check ($script:idles -ge 20) "stalled child: the wait let the UI run ($($script:idles) idle calls)"
Check (Gone "$($stalled.Entry).pid") 'stalled child: killed and reaped'
$s = Get-JarvisTrayState -RunCli { param($a) Invoke-JarvisTrayCli -Paths $stalled -Arguments $a -TimeoutMs 1500 }
Check ($s.Colour -eq 'grey') 'stalled child: the tray shows grey'
Check (((Get-JarvisTrayMenu -State $s | Where-Object { $_.Enabled } | ForEach-Object Id) -join ',') -eq 'open,situation,palette,notifications,quit') 'stalled child: notification center stays available'
# The child exits at once, but a grandchild holds both pipes open: the deadline still holds.
$held = FakeCli 'held.py' "import subprocess, sys`nc = subprocess.Popen([sys.executable, '-I', '-c', 'import time; time.sleep(8)'], stdout=sys.stdout, stderr=sys.stderr)`nopen(sys.argv[0] + '.pid', 'w').write(str(c.pid))`nprint('parent done', flush=True)"
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$r = Invoke-JarvisTrayCli -Paths $held -Arguments @('tray-status') -TimeoutMs 2000
$ms = $sw.ElapsedMilliseconds
Check ($r.Code -eq -1 -and $ms -ge 1900 -and $ms -lt 4000) "pipes held past the child's exit: the timeout result at the deadline ($ms ms for 2000)"
$n = [int](Get-Content -LiteralPath "$($held.Entry).pid")
Wait-Process -Id $n -Timeout 15 -ErrorAction SilentlyContinue
# A child that fills stderr before it writes stdout: the old in-turn reads deadlocked here.
$flood = FakeCli 'flood.py' "import sys`nsys.stderr.write('e' * 4000000)`nsys.stderr.flush()`nsys.stdout.write('o' * 4000000 + '\ndone\n')"
$sw = [System.Diagnostics.Stopwatch]::StartNew()
$r = Invoke-JarvisTrayCli -Paths $flood -Arguments @('tray-status') -TimeoutMs 20000
$ms = $sw.ElapsedMilliseconds
Check ($r.Code -eq 0 -and @($r.Lines)[-1] -eq 'done' -and $ms -lt 20000) "4 MB on stderr first: both pipes drained, no deadlock ($ms ms)"
$exit = FakeCli 'exit3.py' "import sys`nprint('Refused: no')`nsys.exit(3)"
$r = Invoke-JarvisTrayCli -Paths $exit -Arguments @('pause')
Check ($r.Code -eq 3 -and @($r.Lines)[-1] -eq 'Refused: no') 'a normal exit code and output come back'
$def = (Get-Command Invoke-JarvisTrayCli).ScriptBlock.Ast.Body.ParamBlock.Parameters | Where-Object { $_.Name.VariablePath.UserPath -eq 'TimeoutMs' }
Check ("$($def.DefaultValue)" -eq '30000') 'the default deadline is 30 s'
$libText = Get-Content -Raw -LiteralPath (Join-Path $repo '20_SRC\jarvis_tray\jarvis-tray-lib.ps1')
Check ($libText -notmatch 'ReadToEnd\(\)' -and $libText -notmatch 'WaitForExit\(\)') 'no unbounded read or wait is left'

# the gate: one CLI call at a time
$g = New-JarvisTrayGate
$script:inner = $null
$ran = Invoke-JarvisTrayGated -Gate $g -Work { $script:inner = Invoke-JarvisTrayGated -Gate $g -Work { 'x' } }
Check ($ran -eq $true -and $script:inner -eq $false -and -not $g.Busy) 'gate: a tick or click during a call is skipped'
try { $null = Invoke-JarvisTrayGated -Gate $g -Work { throw 'boom' } } catch { }
Check (-not $g.Busy -and (Invoke-JarvisTrayGated -Gate $g -Work { })) 'gate: free again after an error'

# ---------------------------------------------------------------- shortcut specs
$specs = Get-JarvisShortcutSpecs -Root 'C:\Jarvis' -Python 'C:\Py\python.exe' -Edge 'C:\Edge\msedge.exe' -StartMenuDir 'S:\menu' -DesktopDir 'S:\desk' -StartupDir 'S:\start'
Check ((($specs | ForEach-Object Id) -join ',') -eq 'start-menu,desktop,tray-startup') 'three items'
$sm = $specs | Where-Object Id -eq 'start-menu'
Check ($sm.Path -eq 'S:\menu\Jarvis.lnk' -and $sm.Target -eq 'C:\Edge\msedge.exe' -and $sm.Arguments -eq '--app=http://127.0.0.1:8765/') 'Start menu: Edge app mode'
Check (($specs | Where-Object Id -eq 'desktop').Path -eq 'S:\desk\Jarvis.lnk') 'Desktop: the same'
$t = $specs | Where-Object Id -eq 'tray-startup'
Check ($t.Path -eq 'S:\start\Jarvis tray.lnk' -and $t.Target -like '*\System32\WindowsPowerShell\v1.0\powershell.exe') 'tray: Windows PowerShell 5.1 by full path'
Check ($t.Arguments -eq '-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "C:\Jarvis\current\20_SRC\jarvis_tray\jarvis-tray.ps1" -Root "C:\Jarvis" -Python "C:\Py\python.exe"') "tray runs from the deployed release ($($t.Arguments))"
Check ($t.Arguments -notmatch '(?i)-Verb|RunAs|Elevat') 'no elevation'
$specs = Get-JarvisShortcutSpecs -Root 'C:\Jarvis' -Python 'C:\Py\python.exe' -Edge '' -StartMenuDir 'S:\menu' -DesktopDir 'S:\desk' -StartupDir 'S:\start'
$sm = $specs | Where-Object Id -eq 'start-menu'
Check ($sm.Kind -eq 'url' -and $sm.Path -eq 'S:\menu\Jarvis.url' -and $sm.Target -eq 'http://127.0.0.1:8765/') 'no Edge: an Internet shortcut (default browser)'

# the real writer, only on the disposable folder
$w = [pscustomobject]@{ Id = 'x'; Path = (Join-Path $Work 'Jarvis.url'); Kind = 'url'; Target = 'http://127.0.0.1:8765/' }
New-JarvisShortcut -Spec $w
Check ((Get-Content -LiteralPath $w.Path) -join '|' -eq '[InternetShortcut]|URL=http://127.0.0.1:8765/') 'the .url writer'
$w = [pscustomobject]@{ Id = 'y'; Path = (Join-Path $Work 'Jarvis.lnk'); Kind = 'lnk'; Target = $edge; Arguments = '--app=http://127.0.0.1:8765/'
                       WorkingDirectory = $Work; Description = 'test'; WindowStyle = 1 }
New-JarvisShortcut -Spec $w
$back = (New-Object -ComObject WScript.Shell).CreateShortcut($w.Path)
Check ($back.TargetPath -eq $edge -and $back.Arguments -eq '--app=http://127.0.0.1:8765/') 'the .lnk writer (read back)'

# ---------------------------------------------------------------- the UI script parses and names no kill
$errs = $null
$null = [System.Management.Automation.Language.Parser]::ParseFile((Join-Path $repo '20_SRC\jarvis_tray\jarvis-tray.ps1'), [ref]$null, [ref]$errs)
Check ($errs.Count -eq 0) 'jarvis-tray.ps1 parses'
$ui = Get-Content -Raw -LiteralPath (Join-Path $repo '20_SRC\jarvis_tray\jarvis-tray.ps1')
$ico = Join-Path $repo '20_SRC\jarvis_gui\static\jarvis.ico'
Check ((Test-Path -LiteralPath $ico -PathType Leaf) -and (Get-Item -LiteralPath $ico).Length -gt 1000) 'project-owned tray ICO is packaged under 20_SRC'
Check ($ui -match 'jarvis\.ico' -and $ui -match 'catch \{ \} # invalid ICO') 'tray loads branded ICO and retains malformed-asset fallback'
Check ($ui -match "Local\\JarvisTray" -and $ui -notmatch '(?i)Stop-Process|taskkill|Stop-ScheduledTask|Unregister-ScheduledTask') 'one instance; it stops nothing itself'
Check ($ui -match '-Idle \{ \[System\.Windows\.Forms\.Application\]::DoEvents\(\) \}') 'the tray waits on the CLI with its UI running (A107-C02)'
Check ($ui -match 'function Update-Tray \{\s*\$null = Invoke-JarvisTrayGated -Gate \$gate') 'setup and timer refreshes go through the gate'
Check (([regex]::Matches($ui, 'Invoke-JarvisTrayAction')).Count -eq 1 -and $ui -match 'Invoke-JarvisTrayGated -Gate \$gate -Work \{ \$script:msg = Invoke-JarvisTrayAction') 'menu actions go through the gate'
Check (([regex]::Matches($ui, 'Get-JarvisTrayState')).Count -eq 1 -and $ui -match "\`$tray\.Icon = \`$icons\['grey'\]") 'one status read; grey until the first answer'

Write-Host ("RESULT: {0} ({1} checks)" -f $(if ($script:fails) { "FAIL ($script:fails)" } else { 'PASS' }), $script:checks)
if ($script:fails) { exit 1 }
exit 0
