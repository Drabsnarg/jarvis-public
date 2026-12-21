<#
  The tray icon's logic (D37; 10_DOCS/INSTALLER_DESIGN.md section 3). Dot-source only; defining
  these functions does nothing. Windows PowerShell 5.1 and PowerShell 7.

  Every effect goes through a script block the caller passes: -RunCli (Jarvis's own CLI through
  the release's run_jarvis.py), -OpenUrl, -Confirm. jarvis-tray.ps1 passes the real ones; the tests
  pass recorders. The tray only ever runs these CLI commands: tray-status (read-only),
  pause/resume --service dashboard, and pause/resume (the kill switch, after a confirmation).
  There is no "kill engine" action.
#>

$script:JarvisTrayUrl = 'http://127.0.0.1:8765/'
$script:JarvisTrayColours = @('green', 'amber', 'red', 'grey')

function Get-JarvisTrayPaths {
    param([string]$Root = 'C:\Jarvis', [string]$Python)
    $full = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    return [pscustomobject]@{
        Root = $full
        Entry = "$full\current\20_SRC\jarvis_engine\run_jarvis.py"
        Home = "$full\home"
        Python = $Python
        Url = $script:JarvisTrayUrl
    }
}

function Invoke-JarvisTrayCli {
    <# The real -RunCli: python -I -B <entry> --home <home> <args>, no window; returns Code and Lines.
       A107-C02: one deadline (-TimeoutMs) covers the whole call, the child and both pipes. stdout
       and stderr are drained at the same time (neither can fill and stall the child), no wait is
       longer than -StepMs, and -Idle runs between waits (the tray passes DoEvents, so the icon and
       its menu stay live). On expiry the child is killed and reaped, and Code is -1 (grey). #>
    param($Paths, [string[]]$Arguments, [int]$TimeoutMs = 30000, [scriptblock]$Idle = {}, [int]$StepMs = 50)
    $failed = [pscustomobject]@{ Code = -1; Lines = @() }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $Paths.Python
    $quoted = @('-I', '-B', ('"{0}"' -f $Paths.Entry), '--home', ('"{0}"' -f $Paths.Home)) + $Arguments
    $psi.Arguments = $quoted -join ' '
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $clock = [System.Diagnostics.Stopwatch]::StartNew()
    $p = [System.Diagnostics.Process]::Start($psi)
    try {
        $reads = [System.Threading.Tasks.Task[]]@($p.StandardOutput.ReadToEndAsync(), $p.StandardError.ReadToEndAsync())
        while (-not ($p.HasExited -and $reads[0].IsCompleted -and $reads[1].IsCompleted)) {
            $left = $TimeoutMs - $clock.ElapsedMilliseconds
            if ($left -le 0) {
                try { $p.Kill() } catch { }  # it may have exited already, its pipes still held open
                $null = $p.WaitForExit(5000)
                return $failed
            }
            $step = [int][Math]::Min($StepMs, $left)
            if ($p.HasExited) {
                try { $null = [System.Threading.Tasks.Task]::WaitAll($reads, $step) } catch { }  # a failed read: Code -1 below
            } else { $null = $p.WaitForExit($step) }
            & $Idle
        }
        if ($reads[0].IsFaulted -or $reads[1].IsFaulted) { return $failed }
        return [pscustomobject]@{ Code = $p.ExitCode; Lines = @($reads[0].Result -split "`r?`n" | Where-Object { $_ }) }
    } finally {
        $p.Dispose()
    }
}

function New-JarvisTrayGate {
    <# A107-C02: one CLI call at a time. While one runs (its waits let the UI run), a timer tick or
       menu click that arrives is skipped instead of starting a second call inside the first. #>
    return [pscustomobject]@{ Busy = $false }
}

function Invoke-JarvisTrayGated {
    <# Runs -Work unless the gate is busy; $true when it ran. The gate is free again afterwards,
       even when -Work throws. #>
    param($Gate, [scriptblock]$Work)
    if ($Gate.Busy) { return $false }
    $Gate.Busy = $true
    try { $null = & $Work } finally { $Gate.Busy = $false }
    return $true
}

function Get-JarvisTrayState {
    <# What the icon shows, from tray-status. Never throws: anything unreadable is grey. #>
    param([scriptblock]$RunCli)
    $grey = [pscustomobject]@{ Colour = 'grey'; Text = "Jarvis's status could not be read."; Paused = $false; NotificationsUnread = 0; Shortcut = 'Ctrl+Alt+Space'; Startup = 'dashboard'
                               CoreRunning = $false; Dashboard = 'unknown'; DashboardPaused = $false }
    try { $r = & $RunCli @('tray-status') } catch { return $grey }
    if ($null -eq $r -or $r.Code -ne 0 -or @($r.Lines).Count -lt 1) { return $grey }
    try { $j = (@($r.Lines)[-1]) | ConvertFrom-Json } catch { return $grey }
    if ($script:JarvisTrayColours -notcontains "$($j.status)") { return $grey }
    $dash = 'not installed'; $dashPaused = $false
    if ($null -ne $j.dashboard) {
        $dash = "$($j.dashboard.state)"
        $dashPaused = [bool]$j.dashboard.paused
        if ($j.dashboard.failed) { $dash = 'failed' }
    }
    $unread = 0
    try { $unread = [Math]::Max(0, [int]$j.notifications_unread) } catch { }
    $shortcut = 'Ctrl+Alt+Space'; $startup='dashboard'; try { if ($j.command_palette.shortcut -match '^(?:(?:Ctrl|Alt|Shift|Win)\+){1,3}(?:[A-Z0-9]|F(?:[1-9]|1[0-2])|Space)$') { $shortcut = $j.command_palette.shortcut }; if($j.command_palette.startup -eq 'palette'){$startup='palette'} } catch { }
    return [pscustomobject]@{ Colour = "$($j.status)"; Text = "$($j.text)"; Paused = [bool]$j.paused; NotificationsUnread = $unread; Shortcut = $shortcut; Startup=$startup
                              CoreRunning = [bool]$j.core_running; Dashboard = $dash; DashboardPaused = $dashPaused }
}

function ConvertTo-JarvisHotkey {
    param([string]$Shortcut)
    if ($Shortcut -notmatch '^(?:(?:Ctrl|Alt|Shift|Win)\+){1,3}(?:[A-Z0-9]|F(?:[1-9]|1[0-2])|Space)$') { return $null }
    $parts = $Shortcut.Split('+'); $key = $parts[-1]; $mods = 0
    if (@($parts[0..($parts.Length - 2)] | Select-Object -Unique).Count -ne ($parts.Length - 1)) { return $null }
    foreach ($m in $parts[0..($parts.Length - 2)]) {
        switch ($m) { 'Ctrl' { $mods = $mods -bor 2 }; 'Alt' { $mods = $mods -bor 1 }; 'Shift' { $mods = $mods -bor 4 }; 'Win' { $mods = $mods -bor 8 } }
    }
    if ($key -eq 'Space') { $vk = 0x20 }
    elseif ($key -match '^F([1-9]|1[0-2])$') { $vk = 0x70 + [int]$Matches[1] - 1 }
    elseif ($key -match '^[A-Z0-9]$') { $vk = [int][char]$key }
    else { return $null }
    return [pscustomobject]@{ Modifiers = ($mods -bor 0x4000); VirtualKey = $vk }
}

function Get-JarvisTrayMenu {
    <# The menu for this state, in order. Ids: open, dashboard, jarvis, quit. #>
    param($State)
    $dashLabel = 'Stop dashboard'
    if ($State.DashboardPaused -or $State.Dashboard -in @('paused', 'failed', 'not running', 'stopped')) { $dashLabel = 'Start dashboard' }
    $jarvisLabel = 'Pause Jarvis'
    if ($State.Paused) { $jarvisLabel = 'Resume Jarvis' }
    return @(
        [pscustomobject]@{ Id = 'open'; Label = 'Open dashboard'; Enabled = $true },
        [pscustomobject]@{ Id = 'situation'; Label = 'The Situation'; Enabled = $true },
        [pscustomobject]@{ Id = 'palette'; Label = 'Command palette'; Enabled = $true },
        [pscustomobject]@{ Id = 'notifications'; Label = $(if ($State.NotificationsUnread) { "Notifications ($($State.NotificationsUnread) unread)" } else { 'Notifications' }); Enabled = $true },
        [pscustomobject]@{ Id = 'dashboard'; Label = $dashLabel; Enabled = ($State.Colour -ne 'grey' -and $State.Dashboard -ne 'not installed') },
        [pscustomobject]@{ Id = 'jarvis'; Label = $jarvisLabel; Enabled = ($State.Colour -ne 'grey') },
        [pscustomobject]@{ Id = 'quit'; Label = 'Quit tray'; Enabled = $true }
    )
}

function Get-JarvisTrayTip {
    <# The icon's tooltip (Windows allows 63 characters). #>
    param($State)
    $suffix = if ($State.NotificationsUnread -gt 0) { " - $($State.NotificationsUnread) unread" } else { '' }
    $prefix = "Jarvis: $($State.Text)"
    $maxPrefix = 63 - $suffix.Length
    if ($prefix.Length -gt $maxPrefix) { $prefix = $prefix.Substring(0, [Math]::Max(0, $maxPrefix - 3)) + '...' }
    return $prefix + $suffix
}

function Find-JarvisEdge {
    <# msedge.exe's path, or '' when Edge is not installed. #>
    param([string[]]$Candidates = @(
        (Join-Path ${env:ProgramFiles(x86)} 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:ProgramFiles 'Microsoft\Edge\Application\msedge.exe'),
        (Join-Path $env:LOCALAPPDATA 'Microsoft\Edge\Application\msedge.exe')))
    foreach ($c in $Candidates) { if ($c -and (Test-Path -LiteralPath $c -PathType Leaf)) { return $c } }
    return ''
}

function Get-JarvisOpenCommand {
    <# How "Open dashboard" opens the page: Edge app mode when Edge is there, else the default browser. #>
    param([string]$Url = $script:JarvisTrayUrl, [string]$Edge)
    if ($Edge) { return [pscustomobject]@{ File = $Edge; Arguments = "--app=$Url"; Kind = 'edge-app' } }
    return [pscustomobject]@{ File = $Url; Arguments = ''; Kind = 'default-browser' }
}

function Invoke-JarvisTrayAction {
    <# Do what the menu item asks. Returns a short line for the balloon/log. Pause and resume of
       all of Jarvis need -Confirm to answer $true first. #>
    param([string]$Id, $State, [scriptblock]$RunCli, [scriptblock]$OpenUrl, [scriptblock]$Confirm)
    switch ($Id) {
        'open' { $null = & $OpenUrl; return 'Opened the dashboard.' }
        'situation' { $null = & $OpenUrl '#drawer=situation'; return 'Opened The Situation.' }
        'palette' { $null = & $OpenUrl '#palette'; return 'Opened the command palette.' }
        'notifications' { $null = & $OpenUrl '#drawer=notify'; return 'Opened notifications.' }
        'dashboard' {
            $menu = Get-JarvisTrayMenu -State $State
            $verb = 'pause'
            if (($menu | Where-Object Id -eq 'dashboard').Label -eq 'Start dashboard') { $verb = 'resume' }
            $r = & $RunCli @($verb, '--service', 'dashboard')
            if ($r.Code -ne 0) { return "Not done: $(@($r.Lines)[-1])" }
            if ($verb -eq 'pause') { return 'The dashboard is stopping. Jarvis runs on.' }
            return 'The dashboard is starting.'
        }
        'jarvis' {
            $verb = 'pause'; $ask = 'Pause Jarvis? Every helper stops (the dashboard too) until you resume.'
            if ($State.Paused) { $verb = 'resume'; $ask = 'Resume Jarvis? Its helpers start again.' }
            if (-not (& $Confirm $ask)) { return 'Nothing changed.' }
            $r = & $RunCli @($verb)
            if ($r.Code -ne 0) { return "Not done: $(@($r.Lines)[-1])" }
            if ($verb -eq 'pause') { return 'Jarvis is paused.' }
            return 'Jarvis is resuming.'
        }
        'quit' { return 'quit' }
        default { return "Unknown item $Id" }
    }
}
