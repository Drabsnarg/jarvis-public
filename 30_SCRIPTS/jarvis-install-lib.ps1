<#
  Functions for install-jarvis.ps1 (D37; 10_DOCS/INSTALLER_DESIGN.md sections 3-5). Dot-source
  only; defining these functions does nothing. Windows PowerShell 5.1 and PowerShell 7.

  This part (A107 B3): what the "Jarvis" shortcuts and the tray's Startup item are. Each spec is
  plain data; New-JarvisShortcut is the one real writer and is called only by install-jarvis.ps1
  with -Apply. Tests check the specs and pass recorders instead of the writer.
#>

$script:JarvisDashboardUrl = 'http://127.0.0.1:8765/'

function Get-JarvisPowerShell51 {
    <# Windows PowerShell 5.1 by its absolute path (never a PATH lookup). #>
    $sr = $env:SystemRoot
    if (-not $sr) { $sr = 'C:\Windows' }
    return (Join-Path $sr 'System32\WindowsPowerShell\v1.0\powershell.exe')
}

function Get-JarvisShortcutSpecs {
    <# The three items: "Jarvis" in the Start menu and on the Desktop (Edge app mode, or an Internet
       shortcut to the same address when Edge is missing), and "Jarvis tray" in the Startup folder. #>
    param([string]$Root = 'C:\Jarvis', [string]$Python, [string]$Edge, [string]$StartMenuDir, [string]$DesktopDir,
          [string]$StartupDir, [string]$Url = $script:JarvisDashboardUrl)
    $full = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    $specs = @()
    foreach ($place in @(@('start-menu', $StartMenuDir), @('desktop', $DesktopDir))) {
        if ($Edge) {
            $specs += [pscustomobject]@{ Id = $place[0]; Path = ([System.IO.Path]::Combine($place[1], 'Jarvis.lnk')); Kind = 'lnk'; Target = $Edge
                                        Arguments = "--app=$Url"; WorkingDirectory = (Split-Path -Parent $Edge)
                                        Description = 'Jarvis dashboard (this PC only)'; WindowStyle = 1
                                        IconLocation = "$full\current\20_SRC\jarvis_gui\static\jarvis.ico,0" }
        } else {
            $specs += [pscustomobject]@{ Id = $place[0]; Path = ([System.IO.Path]::Combine($place[1], 'Jarvis.url')); Kind = 'url'; Target = $Url
                                        Arguments = ''; WorkingDirectory = ''; Description = 'Jarvis dashboard (this PC only)'
                                        WindowStyle = 1 }
        }
    }
    $tray = "$full\current\20_SRC\jarvis_tray\jarvis-tray.ps1"
    $specs += [pscustomobject]@{ Id = 'tray-startup'; Path = ([System.IO.Path]::Combine($StartupDir, 'Jarvis tray.lnk')); Kind = 'lnk'
                                Target = (Get-JarvisPowerShell51)
                                Arguments = ('-NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "{0}" -Root "{1}" -Python "{2}"' -f $tray, $full, $Python)
                                WorkingDirectory = $full; Description = 'Jarvis tray icon'; WindowStyle = 7 }
    return $specs
}

function Find-JarvisEdge {
    <# A108-01: msedge.exe's full path, or '' when Edge is missing (the shortcuts then fall back to an
       Internet shortcut, which opens the default browser). Looks in the standard per-machine and
       per-user install folders, then reads App Paths in the registry (read only). Never throws.
       -Paths and -AppPathKeys replace the standard places (tests only). The release's tray has its
       own Find-JarvisEdge (20_SRC\jarvis_tray\jarvis-tray-lib.ps1, folders only); a caller that
       dot-sources both gets this one, so -Candidates means what it means there: those files only. #>
    param([string[]]$Paths, [string[]]$AppPathKeys, [string[]]$Candidates)
    if ($PSBoundParameters.ContainsKey('Candidates')) {
        $Paths = $Candidates
        if (-not $PSBoundParameters.ContainsKey('AppPathKeys')) { $AppPathKeys = @() }
    }
    if ($null -eq $Paths) {
        $Paths = @()
        foreach ($base in @(${env:ProgramFiles(x86)}, $env:ProgramFiles, $env:LOCALAPPDATA)) {
            if ($base) { $Paths += (Join-Path $base 'Microsoft\Edge\Application\msedge.exe') }
        }
    }
    if ($null -eq $AppPathKeys) {
        $AppPathKeys = @('HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe',
                         'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe',
                         'HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe')
    }
    $found = @($Paths)
    foreach ($k in $AppPathKeys) {
        try {
            $v = (Get-ItemProperty -LiteralPath $k -ErrorAction Stop).'(default)'
            if ($v) { $found += "$v".Trim().Trim('"') }
        } catch { }
    }
    foreach ($p in $found) {
        try {
            if ($p -and (Split-Path -Leaf $p) -ieq 'msedge.exe' -and [System.IO.Path]::IsPathRooted($p) -and
                (Test-Path -LiteralPath $p -PathType Leaf)) { return [System.IO.Path]::GetFullPath($p) }
        } catch { }
    }
    return ''
}

function Test-JarvisShortcutSpecs {
    <# A108-01: '' when the specs are the three items with full paths, else why not. #>
    param([object[]]$Specs)
    $want = @('start-menu', 'desktop', 'tray-startup')
    $list = @($Specs | Where-Object { $null -ne $_ })
    if ($list.Count -eq 0) { return 'the shortcut specs are missing (none were built)' }
    $ids = @($list | ForEach-Object { "$($_.Id)" })
    if ($list.Count -ne $want.Count -or (Compare-Object $want $ids)) {
        return "the shortcut specs are incomplete (found: $($ids -join ', '); need: $($want -join ', '))"
    }
    foreach ($s in $list) {
        if (-not $s.Path -or -not [System.IO.Path]::IsPathRooted("$($s.Path)") -or -not $s.Target) {
            return "the shortcut spec $($s.Id) has no full path or target"
        }
    }
    return ''
}

function Get-JarvisShortcutDirs {
    <# CJ's own folders (no admin, no all-users folder). #>
    return [pscustomobject]@{
        StartMenu = [Environment]::GetFolderPath('Programs')
        Desktop = [Environment]::GetFolderPath('Desktop')
        Startup = [Environment]::GetFolderPath('Startup')
    }
}

function New-JarvisShortcut {
    <# The real writer: one .lnk through WScript.Shell, or one .url file. Replaces an older one. #>
    param($Spec)
    if ($Spec.Kind -eq 'url') {
        Set-Content -LiteralPath $Spec.Path -Value @('[InternetShortcut]', "URL=$($Spec.Target)") -Encoding ASCII -ErrorAction Stop
        return
    }
    $sh = New-Object -ComObject WScript.Shell
    $lnk = $sh.CreateShortcut($Spec.Path)
    $lnk.TargetPath = $Spec.Target
    $lnk.Arguments = $Spec.Arguments
    $lnk.WorkingDirectory = $Spec.WorkingDirectory
    $lnk.Description = $Spec.Description
    $lnk.WindowStyle = $Spec.WindowStyle
    if ($Spec.PSObject.Properties['IconLocation'] -and $Spec.IconLocation) { $lnk.IconLocation = $Spec.IconLocation }  # A109
    $lnk.Save()
}

# ======================================================================== UI round PART 1: the jarvis command
# A small jarvis.cmd in <Root>\bin, on CJ's user PATH, so `jarvis doctor` works in any new window
# (PowerShell's built-in alias R broke CJ's old shortcut). Plain data here; the writer, the PATH
# reader and writer are effects in $Fx.

function Get-JarvisCommandSpec {
    <# The jarvis.cmd shim: the release's run_jarvis.py with the deployed home, every argument passed on. #>
    param([string]$Root = 'C:\Jarvis', [string]$Python)
    $full = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    $dir = "$full\bin"
    $content = @('@echo off', ('"{0}" -I -B "{1}\current\20_SRC\jarvis_engine\run_jarvis.py" --home "{1}\home" %*' -f $Python, $full))
    return [pscustomobject]@{ Id = 'command'; Dir = $dir; Path = "$dir\jarvis.cmd"; Content = $content }
}

function Test-JarvisCommandIsOurs {
    <# Uninstall removes jarvis.cmd only if it is the installer's (it runs run_jarvis.py with --home). #>
    param([string[]]$Text)
    $t = "$($Text -join "`n")"
    return ($t -like '@echo off*' -and $t -like '*\current\20_SRC\jarvis_engine\run_jarvis.py" --home "*\home" %*')
}

function Test-JarvisPathHas([string]$PathValue, [string]$Dir) {
    $want = $Dir.TrimEnd('\')
    foreach ($e in ("$PathValue" -split ';')) { if ($e.Trim().TrimEnd('\') -ieq $want) { return $true } }
    return $false
}

function Add-JarvisPathEntry([string]$PathValue, [string]$Dir) {
    <# The user PATH with Dir added at the end (unchanged if it is there already). #>
    if (Test-JarvisPathHas $PathValue $Dir) { return $PathValue }
    $v = "$PathValue".TrimEnd(';')
    if ($v) { return "$v;$Dir" }
    return $Dir
}

function Remove-JarvisPathEntry([string]$PathValue, [string]$Dir) {
    <# The user PATH without Dir (every other entry kept, in order). #>
    $want = $Dir.TrimEnd('\')
    return ((@("$PathValue" -split ';') | Where-Object { $_ -ne '' -and $_.Trim().TrimEnd('\') -ine $want }) -join ';')
}

function Get-JarvisUserPathRaw {
    <# The user PATH exactly as stored (unexpanded, so %VARS% in it survive a rewrite). #>
    $k = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment')
    if (-not $k) { return '' }
    try { return [string]$k.GetValue('Path', '', [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames) } finally { $k.Close() }
}

function Set-JarvisUserPathRaw([string]$Value) {
    <# Write the user PATH (keeping its value type) and tell Windows, so new windows see it. #>
    $k = [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey('Environment')
    try {
        $kind = [Microsoft.Win32.RegistryValueKind]::ExpandString
        if ($k.GetValueNames() -contains 'Path') { $kind = $k.GetValueKind('Path') }
        $k.SetValue('Path', $Value, $kind)
    } finally { $k.Close() }
    if (-not ('JarvisEnvBroadcast' -as [type])) {
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class JarvisEnvBroadcast {
    [DllImport("user32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint msg, UIntPtr wParam, string lParam, uint flags, uint timeout, out UIntPtr result);
    public static void Send() { UIntPtr r; SendMessageTimeout(new IntPtr(0xffff), 0x001A, UIntPtr.Zero, "Environment", 0x0002, 5000, out r); }
}
'@
    }
    [JarvisEnvBroadcast]::Send()
}

# ======================================================================== A107 B4: the installer
# Every effect below goes through $Fx (a hashtable of script blocks) that install-jarvis.ps1 fills
# with the real ones; tests pass recorders. Deploy itself is jarvis-deploy-lib.ps1's
# Invoke-JarvisDeploy, unchanged (its audit gate, D4 tests, backup and rollback), and the task is
# jarvis-task-lib.ps1's Install-JarvisTask / Uninstall-JarvisTask. Dot-source those two first.

function New-JarvisCheck([string]$Name, [string]$Status, [string]$Detail) {
    return [pscustomobject]@{ Name = $Name; Status = $Status; Detail = $Detail }
}

function Test-JarvisVerifiedClone {
    <# D43: is -Repo exactly <Root>\source, a plain folder (no link), with origin Drabsnarg/Jarvis on GitHub? #>
    param([string]$Repo, [string]$Root, [hashtable]$Fx)
    try {
        $want = [System.IO.Path]::GetFullPath((Join-Path $Root 'source')).TrimEnd('\')
        $have = [System.IO.Path]::GetFullPath($Repo).TrimEnd('\')
        if ($have -ine $want) { return $false }
        $item = Get-Item -LiteralPath $have -Force -ErrorAction Stop
        if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { return $false }
        if (-not $Fx.ContainsKey('OriginOf')) { return $false }
        return ("$(& $Fx.OriginOf $have)".Trim() -match '^https://github\.com/Drabsnarg/Jarvis(\.git)?/?$')
    } catch { return $false }
}

function Get-JarvisInstallPreflight {
    <# OK / WARN / STOP per check. Reads only (the qualify step only reads the repo). #>
    param([string]$Mode, [string]$Tag, [string]$Root, [string]$Repo, [string]$Python, [string]$ReleaseTool,
          [switch]$TestRoot, [switch]$RemoteCheck, [switch]$ExpeditedLocalInstall, [hashtable]$Fx,
          [ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass = 'Full', [string]$ReleaseJustification = '', [string[]]$FocusedTests = @(),
          [switch]$MajorRelease, [switch]$PublicRelease, [switch]$UnexplainedCrossComponentBehavior,
          [string]$PlanId = '', [switch]$Apply, [switch]$ScopedFullDeferral, [string]$FrozenCommit = '')
    $out = @()
    if ($ScopedFullDeferral -and -not $ExpeditedLocalInstall) {
        $out += New-JarvisCheck 'D93 scoped exception' 'STOP' 'the one-time Full deferral requires the local staging path'
    }
    if ([Environment]::OSVersion.Platform -eq 'Win32NT') { $out += New-JarvisCheck 'Windows' 'OK' ([Environment]::OSVersion.VersionString) }
    else { $out += New-JarvisCheck 'Windows' 'STOP' 'Jarvis runs only on Windows' }
    $ps51 = & $Fx.PowerShell51
    if ($ps51 -and (Test-Path -LiteralPath $ps51)) { $out += New-JarvisCheck 'Windows PowerShell 5.1' 'OK' $ps51 }
    else { $out += New-JarvisCheck 'Windows PowerShell 5.1' 'STOP' 'powershell.exe not found (the tray runs in it)' }
    $pwsh = & $Fx.FindPwsh
    if ($pwsh) { $out += New-JarvisCheck 'PowerShell 7' 'OK' $pwsh }
    else { $out += New-JarvisCheck 'PowerShell 7' 'WARN' 'pwsh not found (only the tests use it)' }
    $pyOk = $false
    if (-not $Python -or -not (Test-Path -LiteralPath $Python)) { $out += New-JarvisCheck 'Python 3.12' 'STOP' "python.exe not found ($Python)" }
    else {
        $v = & $Fx.PythonVersion $Python
        $w = Join-Path (Split-Path -Parent $Python) 'pythonw.exe'
        if ($v -ne '3.12') { $out += New-JarvisCheck 'Python 3.12' 'STOP' "found Python $v at $Python" }
        elseif (-not (Test-Path -LiteralPath $w)) { $out += New-JarvisCheck 'Python 3.12' 'STOP' "pythonw.exe is missing next to $Python" }
        else { $out += New-JarvisCheck 'Python 3.12' 'OK' $Python; $pyOk = $true }
    }
    if ($Mode -ne 'uninstall') {
        # D43: the repo is on the AITOOLS drive, or it is the bootstrap's verified clone <Root>\source
        # (a git work tree whose origin is Drabsnarg/Jarvis on GitHub). Either way the release itself is
        # built from the qualified tag, never from the working tree, and the engine only ever reads T:.
        $label = & $Fx.LabelOf $Repo
        $clone = Test-JarvisVerifiedClone -Repo $Repo -Root $Root -Fx $Fx
        if ($label -ceq 'AITOOLS') { $out += New-JarvisCheck 'AITOOLS drive' 'OK' "the repo $Repo is on AITOOLS" }
        elseif ($clone) { $out += New-JarvisCheck 'AITOOLS drive' 'OK' "the repo is the verified clone of Drabsnarg/Jarvis at $Repo" }
        else { $out += New-JarvisCheck 'AITOOLS drive' 'STOP' "the repo is not on the AITOOLS drive (label '$label') and is not the verified clone at $Root\source" }
    }
    $why = Test-JarvisDeployRoot -Root $Root -TestRoot:$TestRoot
    if (-not $why -and $pyOk) { $why = Test-JarvisGuard -Python $Python -ReleaseTool $ReleaseTool -Root $Root }
    if (-not $why -and -not $pyOk) { $why = 'not checked (no usable Python)' }
    $pathsOk = -not $why
    if ($why) { $out += New-JarvisCheck 'Paths' 'STOP' $why } else { $out += New-JarvisCheck 'Paths' 'OK' "$Root passes the containment guard" }
    if ($Mode -eq 'install' -and $ExpeditedLocalInstall) {
        if ($Tag -notmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') { $out += New-JarvisCheck 'Expedited local install' 'STOP' 'the local identity must look like v1.2.3' }
        elseif (-not ($pyOk -and $pathsOk)) { $out += New-JarvisCheck 'Expedited local install' 'STOP' 'not checked (fix the problems above first)' }
        else {
            $args = @($ReleaseTool,'classify-local','--repo',$Repo,'--root',$Root,'--release-class',$ReleaseClass)
            $args += @('--identity',$Tag)
            foreach ($test in $FocusedTests) { $args += @('--focused-test',$test) }
            if ($ReleaseJustification) { $args += @('--justification',$ReleaseJustification) }
            if ($MajorRelease) { $args += '--major' }
            if ($PublicRelease) { $args += '--public' }
            if ($UnexplainedCrossComponentBehavior) { $args += '--unexplained-cross-component' }
            $decision = Invoke-JarvisPy $Python $args
            if ($decision.Code -ne 0) { $out += New-JarvisCheck 'D92 release class' 'STOP' $decision.Last }
            else {
                try { $d = $decision.Last | ConvertFrom-Json } catch { $d = $null }
                if (-not $d -or ($d.release_class -eq 'Full' -and -not $ScopedFullDeferral)) {
                    $whyClass = 'Full is required; use the qualified full-release path'
                    if ($d) { $whyClass += '; ' + $d.release_class_reason }
                    $out += New-JarvisCheck 'D92 release class' 'STOP' $whyClass
                } elseif ($ScopedFullDeferral -and -not ($Tag -ceq 'v1.1.18' -and $d.current -ceq 'v1.1.17' -and
                        $d.release_class -ceq 'Full' -and $ReleaseClass -ceq 'Full' -and
                        $FrozenCommit -match '^[0-9a-f]{40}$' -and $FrozenCommit -ceq $d.commit)) {
                    $out += New-JarvisCheck 'D93 scoped exception' 'STOP' 'the exact frozen Full candidate or installed baseline does not match'
                } else {
                    $minimum = if ($d.release_class -eq 'Rapid') { 1 } else { 2 }
                    $count = @($FocusedTests | Sort-Object -Unique).Count
                    if ($count -lt $minimum) { $out += New-JarvisCheck 'D92 focused evidence' 'STOP' "$($d.release_class) requires $minimum distinct focused test modules" }
                    elseif ($Apply -and -not $PlanId) { $out += New-JarvisCheck 'D92 dry-run plan' 'STOP' 'Apply requires the Plan ID printed by a matching dry run' }
                    elseif ($PlanId -and $PlanId -cne $d.plan_id) { $out += New-JarvisCheck 'D92 dry-run plan' 'STOP' 'Plan ID does not match current candidate, class, tests, or install state' }
                    else {
                        $statusText = if ($ScopedFullDeferral) { 'UNQUALIFIED LOCAL DEVELOPMENT INSTALL; Full suite pending 2026-11-12; read-only reviewer required' } else { 'full-suite=deferred; independent-audit=deferred' }
                        $out += New-JarvisCheck 'D92 release class' 'OK' ("requested={0}; effective={1}; reason={2}; tests={3}; plan-id={4}; {5}" -f $ReleaseClass,$d.release_class,$d.release_class_reason,($FocusedTests -join ','),$d.plan_id,$statusText)
                    }
                }
            }
        }
    } elseif ($Mode -eq 'install') {
        if ($Tag -notmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') { $out += New-JarvisCheck 'Release qualification' 'STOP' 'the tag must look like v1.2.3' }
        elseif ($ReleaseClass -ne 'Full') { $out += New-JarvisCheck 'D92 release class' 'STOP' 'Rapid/Standard must use the explicit expedited local path; qualified-tag installs are Full' }
        elseif (-not ($pyOk -and $pathsOk)) { $out += New-JarvisCheck 'Release qualification' 'STOP' 'not checked (fix the problems above first)' }
        else {
            $qa = @($ReleaseTool, 'qualify', '--repo', $Repo, '--tag', $Tag)
            if ($RemoteCheck) { $qa += '--remote-check' }
            $q = Invoke-JarvisPy $Python $qa
            if ($q.Code -eq 0) {
                $d = "$Tag qualifies (ReleaseClass=Full; complete suite and READY audit required)"
                try { $f = $q.Last | ConvertFrom-Json; $d = "$Tag qualifies (Tests: $($f.tests); $($f.audit))" } catch { }
                $out += New-JarvisCheck 'Release qualification' 'OK' $d
            } else { $out += New-JarvisCheck 'Release qualification' 'STOP' $q.Last }
        }
    }
    return $out
}

function Get-JarvisInstallState {
    <# What is there now: the current release tag ('' for none), the task, each shortcut item. #>
    param([string]$Root, [string]$Python, [string]$ReleaseTool, [object[]]$Specs, [hashtable]$Fx, $Command)
    $cur = ''
    if ((Test-Path -LiteralPath (Join-Path $Root 'current')) -and $Python -and (Test-Path -LiteralPath $Python)) {
        $c = Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)
        if ($c.Code -eq 0) { $cur = "$($c.Last)".Trim() }
    }
    # A108-01: from here any error stops the state (the caller refuses) instead of leaving it half built.
    # Not above: the release tool's stderr comes back through 2>&1, which Stop would turn into a throw.
    $ErrorActionPreference = 'Stop'
    $items = @{}
    foreach ($s in $Specs) { $items[$s.Id] = [bool](& $Fx.ItemExists $s.Path) }
    $cmdPresent = $false; $onPath = $false
    if ($Command) {
        $cmdPresent = [bool](& $Fx.ItemExists $Command.Path)
        $onPath = [bool](Test-JarvisPathHas (& $Fx.GetUserPath) $Command.Dir)
    }
    return [pscustomobject]@{ Current = $cur; TaskPresent = [bool](& $Fx.TaskExists 'JarvisEngine'); Items = $items
                              CommandPresent = $cmdPresent; OnPath = $onPath }
}

function Test-JarvisItemIsOurs {
    <# Uninstall removes a shortcut only if it is one the installer makes (never a same-named one of CJ's). #>
    param($Spec, $Read)
    if ($null -eq $Read) { return $false }
    if ($Spec.Kind -eq 'url') { return ("$($Read.Target)" -eq $script:JarvisDashboardUrl) }
    if ($Spec.Id -eq 'tray-startup') { return ("$($Read.Arguments)" -like '*\20_SRC\jarvis_tray\jarvis-tray.ps1*') }
    return ((Split-Path -Leaf "$($Read.Target)") -ieq 'msedge.exe' -and "$($Read.Arguments)" -eq "--app=$($script:JarvisDashboardUrl)")
}

function Get-JarvisInstallPlan {
    param([string]$Mode, [string]$Tag, $State, [object[]]$Specs, [int]$HealthTimeout, $Command, [switch]$ExpeditedLocalInstall,
          [ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass = 'Full', [string]$ReleaseJustification = '', [string]$PlanId = '',
          [switch]$ScopedFullDeferral)
    $ErrorActionPreference = 'Stop'
    if ($ExpeditedLocalInstall -and $ReleaseClass -eq 'Full' -and -not $ScopedFullDeferral) { throw 'Full requires the qualified full-release path.' }
    $steps = @(); $kind = $Mode; $stop = ''
    if ($Mode -eq 'install') {
        if ($State.Current) {
            $cv = $null; $tv = $null
            $okv = [version]::TryParse($State.Current.TrimStart('v'), [ref]$cv) -and [version]::TryParse($Tag.TrimStart('v'), [ref]$tv)
            if ($State.Current -eq $Tag) { $stop = "Jarvis $Tag is already installed; run -Repair to put back anything missing" }
            elseif ($okv -and $tv -lt $cv) { $stop = "$Tag is older than the installed $($State.Current); use rollback-jarvis.ps1 to go back" }
            else { $kind = 'upgrade' }
        }
        if ($kind -eq 'upgrade') { $steps += "Upgrade $($State.Current) -> $Tag (the database and every earlier release are kept)" }
        else { $steps += "Install $Tag (nothing installed yet)" }
        if ($ExpeditedLocalInstall) {
            $disposition = if ($ScopedFullDeferral) { 'D93 one-time Full timing exception: full suite pending 2026-11-12; read-only reviewer required' } else { 'complete suite and independent audit are deferred only for Rapid/Standard' }
            $steps += "D92 ReleaseClass=$ReleaseClass; justification=$ReleaseJustification; plan-id=$PlanId; focused checks run before promotion; $disposition; backup and verified rollback remain mandatory"
            $steps += "ExpeditedLocalInstall: stage the exact committed source with CJ authorization recorded; promote, stop JarvisEngine, back up the database and manager files, switch current, start and wait for health; failed start rolls back"
        } else {
            $steps += "Deploy $Tag with deploy-jarvis.ps1's steps: qualify, stage, the release's own tests, promote, stop JarvisEngine, back up the database, switch current, start, wait for it to report in; a failed start rolls back"
        }
        if (-not $State.TaskPresent) { $steps += 'Register the JarvisEngine logon task (as you, not elevated), start it and wait for it to report in' }
        foreach ($s in $Specs) { $steps += "Write $($s.Path)" }
        $steps += "Write $($Command.Path) (the jarvis command)"
        if (-not $State.OnPath) { $steps += "Add $($Command.Dir) to your user PATH (a NEW PowerShell window, or a fully restarted Windows Terminal, then knows jarvis)" }
        $steps += 'Start the tray icon (restart it if it runs)'
        $steps += "Wait up to $HealthTimeout s for HEALTHY (core health green, dashboard answering)"
    } elseif ($Mode -eq 'repair') {
        if (-not $State.Current) { $stop = 'nothing is installed here (no current release); run with -Tag vX.Y.Z' }
        $steps += "Repair the installed $($State.Current) (no new deploy)"
        if (-not $State.TaskPresent) { $steps += 'Register the JarvisEngine logon task' }
        foreach ($s in $Specs) {
            if ($State.Items[$s.Id]) { $steps += "Keep $($s.Path) (present)" } else { $steps += "Write the missing $($s.Path)" }
        }
        if ($State.CommandPresent) { $steps += "Keep $($Command.Path) (present)" } else { $steps += "Write the missing $($Command.Path) (the jarvis command)" }
        if (-not $State.OnPath) { $steps += "Add $($Command.Dir) to your user PATH (a NEW PowerShell window, or a fully restarted Windows Terminal, then knows jarvis)" }
        $steps += 'Start JarvisEngine if it is not running; restart the tray icon'
        $steps += "Wait up to $HealthTimeout s for HEALTHY"
    } else {
        if ($State.TaskPresent) { $steps += 'Stop JarvisEngine and remove the logon task' } else { $steps += 'No JarvisEngine task to remove' }
        $steps += 'Stop the tray icon'
        foreach ($s in $Specs) { if ($State.Items[$s.Id]) { $steps += "Remove $($s.Path) (only if it is the installer's)" } }
        if ($State.CommandPresent) { $steps += "Remove $($Command.Path) (only if it is the installer's)" }
        if ($State.OnPath) { $steps += "Take $($Command.Dir) off your user PATH" }
        $steps += 'Leave in place: everything under the Jarvis folder (data, releases, logs, backups), C:\JarvisBackup and every Credential Manager entry'
    }
    if ($Mode -ne 'uninstall') {
        # A108-01: a plan that leaves out a shortcut or the tray Startup item is never shown as complete.
        foreach ($s in $Specs) {
            if (-not @($steps | Where-Object { "$_".Contains(" $($s.Path)") }).Count) { throw "the plan leaves out $($s.Id) ($($s.Path))" }
        }
        if (-not @($steps | Where-Object { "$_".Contains(" $($Command.Path)") }).Count) { throw "the plan leaves out the jarvis command ($($Command.Path))" }
    }
    return [pscustomobject]@{ Kind = $kind; Steps = $steps; Stop = $stop }
}

function Wait-JarvisHealthy {
    <# '' once tray-status says green and the dashboard runs with a fresh beat, else why not (at the deadline). #>
    param([scriptblock]$Probe, [int]$TimeoutSeconds, [scriptblock]$Sleep, [scriptblock]$Now)
    $end = (& $Now).AddSeconds($TimeoutSeconds)
    $why = 'no health report'
    while ($true) {
        $j = $null
        try { $j = (& $Probe) | ConvertFrom-Json } catch { $j = $null }
        if ($null -ne $j) {
            $d = $j.dashboard
            $dashOk = ($null -ne $d -and "$($d.state)" -eq 'running' -and $null -ne $d.beat_age_s -and [int]$d.beat_age_s -le 60)
            if ("$($j.status)" -eq 'green' -and $dashOk) { return '' }
            $ds = 'not listed'
            if ($null -ne $d) { $ds = "$($d.state)" }
            $why = "health $($j.status) ($($j.text)); dashboard $ds"
        }
        if ((& $Now) -ge $end) { return "not healthy after $TimeoutSeconds s: $why" }
        $null = & $Sleep
    }
}

function Write-JarvisInstallLog {
    <# The run's lines into <Root>\logs\install_<time>.txt (folder made through the guarded mkdir). #>
    param([string]$Root, [string]$Python, [string]$ReleaseTool, $Lines, [datetime]$When)
    New-JarvisFolder -Python $Python -ReleaseTool $ReleaseTool -Root $Root -Path (Join-Path $Root 'logs') -What 'INSTALL' -Step 'log'
    $path = Join-Path $Root ("logs\install_{0}.txt" -f $When.ToString('yyyyMMdd-HHmmss'))
    Set-Content -LiteralPath $path -Value (@($Lines) + "LOG: $path") -Encoding UTF8 -ErrorAction Stop
    return $path
}

function Invoke-JarvisInstall {
    <# Dry run unless -Apply. Returns Code (0 done, 1 failed, 2 stopped before changing anything),
       Installed / Started / Healthy (YES, or NO with why), Lines and the Log path (-Apply only). #>
    param([ValidateSet('install', 'repair', 'uninstall')][string]$Mode, [string]$Tag, [switch]$Apply,
          [switch]$ExpeditedLocalInstall, [string]$AuthorizationRecord,
          [ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass = 'Full', [string]$ReleaseJustification = '', [string[]]$FocusedTests = @(),
          [switch]$MajorRelease, [switch]$PublicRelease, [switch]$UnexplainedCrossComponentBehavior, [string]$PlanId = '',
          [switch]$ScopedFullDeferral, [string]$FrozenCommit = '',
          [string]$Root, [string]$Repo, [string]$Python, [string]$ReleaseTool, [switch]$TestRoot, [switch]$RemoteCheck,
          [hashtable]$Fx, [object[]]$Specs, [int]$HealthTimeout = 420, $Command)
    $lines = New-Object System.Collections.ArrayList
    $say = { param([string]$l) $null = $lines.Add($l); $null = & $Fx.Say $l }
    $res = [pscustomobject]@{ Code = 2; Installed = 'NO'; Started = 'NO'; Healthy = 'NO'; Lines = $lines; Log = '' }
    $tagText = ''
    if ($Tag) { $tagText = " $Tag" }
    $how = 'DRY RUN'
    if ($Apply) { $how = 'APPLY' }
    & $say ("Jarvis installer: {0}{1}, root {2}, {3}" -f $Mode, $tagText, $Root, $how)
    # A108-01: fail closed. Missing specs or any error while building the state or the plan refuses
    # the run (Code 1) in a dry run and with -Apply alike; a partial plan is never shown as complete.
    $refuse = {
        param([string]$why)
        if ($why -notlike 'INSTALL REFUSED:*') { $why = "INSTALL REFUSED: $why" }
        & $say "$why. Nothing was changed."
        $res.Code = 1
        return $res
    }
    $bad = Test-JarvisShortcutSpecs -Specs $Specs
    if ($bad) { return (& $refuse $bad) }
    if (-not $Command -or -not $Command.Path -or -not [System.IO.Path]::IsPathRooted("$($Command.Path)") -or -not $Command.Dir) {
        return (& $refuse 'the jarvis command spec is missing')
    }
    & $say 'Preflight:'
    try {
        $pre = Get-JarvisInstallPreflight -Mode $Mode -Tag $Tag -Root $Root -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool `
            -TestRoot:$TestRoot -RemoteCheck:$RemoteCheck -ExpeditedLocalInstall:$ExpeditedLocalInstall -Fx $Fx `
            -ReleaseClass $ReleaseClass -ReleaseJustification $ReleaseJustification -FocusedTests $FocusedTests `
            -MajorRelease:$MajorRelease -PublicRelease:$PublicRelease `
            -UnexplainedCrossComponentBehavior:$UnexplainedCrossComponentBehavior -PlanId $PlanId -Apply:$Apply `
            -ScopedFullDeferral:$ScopedFullDeferral -FrozenCommit $FrozenCommit
    } catch { return (& $refuse "the preflight failed: $($_.Exception.Message)") }
    foreach ($c in $pre) { & $say ("  [{0}] {1}: {2}" -f $c.Status, $c.Name, $c.Detail) }
    if ($pre | Where-Object Status -eq 'STOP') {
        & $say 'STOPPED: a preflight check failed; nothing was changed.'
        return $res
    }
    $planLines = @()
    $eap = $ErrorActionPreference
    try {
        $state = Get-JarvisInstallState -Root $Root -Python $Python -ReleaseTool $ReleaseTool -Specs $Specs -Fx $Fx -Command $Command
        $ErrorActionPreference = 'Stop'
        foreach ($s in $Specs) {
            if (-not ($state.Items -is [hashtable]) -or -not $state.Items.ContainsKey($s.Id)) { throw "the state has no entry for $($s.Id)" }
        }
        $cur = 'none'
        if ($state.Current) { $cur = $state.Current }
        $task = 'absent'
        if ($state.TaskPresent) { $task = 'present' }
        $found = @($Specs | ForEach-Object { if ($state.Items[$_.Id]) { "$($_.Id) present" } else { "$($_.Id) absent" } }) -join ', '
        if ($state.CommandPresent) { $found += ', command present' } else { $found += ', command absent' }
        if ($state.OnPath) { $found += ' (on PATH)' } else { $found += ' (not on PATH)' }
        $plan = Get-JarvisInstallPlan -Mode $Mode -Tag $Tag -State $state -Specs $Specs -HealthTimeout $HealthTimeout -Command $Command `
            -ExpeditedLocalInstall:$ExpeditedLocalInstall -ReleaseClass $ReleaseClass -ReleaseJustification $ReleaseJustification -PlanId $PlanId `
            -ScopedFullDeferral:$ScopedFullDeferral
        $planLines += ("Found: current release {0}; JarvisEngine task {1}; {2}" -f $cur, $task, $found)
        if (-not $plan.Stop) {
            # A109-02: a stop (for example the same release already installed) prints no plan, so
            # nothing above it says "Install ... (nothing installed yet)"; the stop line comes next.
            $planLines += ("Plan ({0}):" -f $plan.Kind)
            $i = 0
            foreach ($s in $plan.Steps) { $i++; $planLines += ("  {0}. {1}" -f $i, $s) }
        }
    } catch {
        return (& $refuse "the plan could not be built: $($_.Exception.Message)")
    } finally {
        $ErrorActionPreference = $eap
    }
    foreach ($l in $planLines) { & $say $l }
    if ($plan.Stop) { & $say "STOPPED: $($plan.Stop). Nothing was changed."; return $res }
    if (-not $Apply) {
        & $say 'DRY RUN: nothing was changed. Run again with -Apply to do this.'
        $res.Code = 0
        return $res
    }
    $res.Code = 1
    try {
        if ($Mode -eq 'uninstall') {
            if ($state.TaskPresent) {
                $null = & $Fx.StopEngine
                $null = Uninstall-JarvisTask -Exists $Fx.TaskExists -Unregister $Fx.UnregisterTask
                & $say 'REMOVED: the JarvisEngine task (Jarvis is stopped)'
            }
            $null = & $Fx.StopTray
            & $say 'STOPPED: the tray icon'
            foreach ($s in $Specs) {
                if (-not $state.Items[$s.Id]) { continue }
                if (Test-JarvisItemIsOurs -Spec $s -Read (& $Fx.ReadItem $s)) { $null = & $Fx.RemoveItem $s.Path; & $say "REMOVED: $($s.Path)" }
                else { & $say "LEFT: $($s.Path) (not one the installer made)" }
            }
            if ($state.CommandPresent) {
                if (Test-JarvisCommandIsOurs (& $Fx.ReadCommand $Command.Path)) { $null = & $Fx.RemoveItem $Command.Path; & $say "REMOVED: $($Command.Path)" }
                else { & $say "LEFT: $($Command.Path) (not one the installer made)" }
            }
            if ($state.OnPath) {
                $null = & $Fx.SetUserPath (Remove-JarvisPathEntry (& $Fx.GetUserPath) $Command.Dir)
                & $say "REMOVED: $($Command.Dir) from your user PATH"
            }
            & $say "LEFT: $Root (data, releases, logs, backups), C:\JarvisBackup and every Credential Manager entry (Jarvis/...)"
            $res.Code = 0
            return $res
        }
        $tag = $Tag
        if ($Mode -eq 'install') {
            if ($ExpeditedLocalInstall) {
                if (-not $AuthorizationRecord) { throw 'ExpeditedLocalInstall requires a recorded CJ authorization.' }
                $d = Invoke-JarvisDeploy -Tag $Tag -Root $Root -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool `
                    -ExpeditedLocalInstall -AuthorizationRecord $AuthorizationRecord -ReleaseClass $ReleaseClass `
                    -ReleaseJustification $ReleaseJustification -FocusedTests $FocusedTests -MajorRelease:$MajorRelease `
                    -PublicRelease:$PublicRelease -UnexplainedCrossComponentBehavior:$UnexplainedCrossComponentBehavior `
                    -PlanId $PlanId -ScopedFullDeferral:$ScopedFullDeferral -FrozenCommit $FrozenCommit `
                    -StopEngine $Fx.StopEngine -StartEngine $Fx.StartEngine `
                    -TestRoot:$TestRoot -LabelOf $Fx.LabelOf
                $qualification = if ($ScopedFullDeferral) {
                    ('UNQUALIFIED LOCAL DEVELOPMENT INSTALL ' + [char]0x2014 + ' FULL SUITE PENDING; D93 one-time timing exception; read-only reviewer completed; no qualified tag claimed.')
                } else {
                    'focused checks passed; full suite and independent audit deferred by class; no qualified tag claimed.'
                }
                & $say ("D92 QUALIFICATION: class={0}; {1}" -f $d.ReleaseClass,$qualification)
            } else {
                $d = Invoke-JarvisDeploy -Tag $Tag -Root $Root -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool -RemoteCheck:$RemoteCheck `
                    -StopEngine $Fx.StopEngine -StartEngine $Fx.StartEngine -TestRoot:$TestRoot -LabelOf $Fx.LabelOf
            }
            $prev = 'none'
            if ($d.Previous) { $prev = $d.Previous }
            & $say ("DEPLOYED {0} (previous: {1}; database: {2})" -f $d.Tag, $prev, $d.Backup)
            if ($d.Started) { $res.Started = 'YES' }
        } else {
            $tag = $state.Current
        }
        if (-not $state.TaskPresent) {
            $spec = Install-JarvisTask -Root $Root -Python $Python -TestRoot:$TestRoot -Exists $Fx.TaskExists -Register $Fx.RegisterTask
            & $say "REGISTERED: $($spec.Name) ($($spec.Execute) $($spec.Argument))"
        }
        $res.Installed = 'YES'
        if ($res.Started -ne 'YES') {
            if ($Mode -eq 'repair' -and (& $Fx.EngineRunning)) { $res.Started = 'YES'; & $say 'JarvisEngine is already running' }
            else {
                $why = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ (Join-Path $Root 'home') -Tag $tag `
                    -StartEngine $Fx.StartEngine -HealthTimeout 60
                if ($why -eq '') { $res.Started = 'YES' } else { $res.Started = "NO ($why)" }
            }
        }
        foreach ($s in $Specs) {
            if ($Mode -eq 'repair' -and $state.Items[$s.Id]) { continue }
            $null = & $Fx.WriteItem $s
            & $say "WROTE: $($s.Path)"
        }
        if (-not ($Mode -eq 'repair' -and $state.CommandPresent)) {
            New-JarvisFolder -Python $Python -ReleaseTool $ReleaseTool -Root $Root -Path $Command.Dir -What 'INSTALL' -Step 'jarvis command'
            $null = & $Fx.WriteCommand $Command
            & $say "WROTE: $($Command.Path) (the jarvis command)"
        }
        if (-not $state.OnPath) {
            $null = & $Fx.SetUserPath (Add-JarvisPathEntry (& $Fx.GetUserPath) $Command.Dir)
            & $say "ADDED: $($Command.Dir) to your user PATH. jarvis works only in a NEW PowerShell window, or after closing Windows Terminal completely (a new tab in an open Terminal keeps the old PATH); then: jarvis doctor"
        }
        $null = & $Fx.StopTray
        $null = & $Fx.StartTray ($Specs | Where-Object Id -eq 'tray-startup')
        & $say 'STARTED: the tray icon'
        if ($res.Started -eq 'YES') {
            $h = Wait-JarvisHealthy -Probe $Fx.Probe -TimeoutSeconds $HealthTimeout -Sleep $Fx.Sleep -Now $Fx.Now
            if ($h -eq '') { $res.Healthy = 'YES' } else { $res.Healthy = "NO ($h; the doctor says why: python -B $Root\current\20_SRC\jarvis_engine\run_jarvis.py --home $Root\home doctor)" }
        } else { $res.Healthy = 'NO (not started)' }
        if ($res.Healthy -eq 'YES' -and $Mode -ne 'uninstall' -and $Fx.InstallSearxng) {
            # v1.1.20 A1: best effort. Jarvis runs without it; the searxng service and Research Desk say why.
            try { $sx = & $Fx.InstallSearxng } catch { $sx = $_.Exception.Message }
            if ("$sx" -eq '0') { & $say 'BUILT-IN SEARCH: installed (SearXNG on 127.0.0.1:8891; Research Desk can switch to it)' }
            else { & $say "BUILT-IN SEARCH: not installed ($sx). Jarvis works without it; run 30_SCRIPTS\install-searxng.ps1 later." }
        }
        $res.Code = 0
        if ($res.Healthy -ne 'YES') { $res.Code = 3 }  # undoes nothing, but must not read as success to a caller
        elseif ($Mode -eq 'install') {
            $acceptance = ''
            if ($Fx.AcceptWorkflow) { try { $acceptance = (& $Fx.AcceptWorkflow $Tag $d.ReleaseClass) } catch { $acceptance = '' } }
            if ($acceptance -is [string] -and $acceptance.StartsWith('ACCEPTED:') -and $acceptance.Trim().Length -ge 12 -and $acceptance.Length -le 500) {
                $accepted = Invoke-JarvisPy $Python @($ReleaseTool,'acceptance','--root',$Root,'--tag',$Tag,'--record',$acceptance)
                if ($accepted.Code -eq 0) { & $say ("WORKFLOW ACCEPTANCE ({0}): {1}; appended to release history" -f $d.ReleaseClass,$acceptance.Trim()) }
                else { & $say "WORKFLOW ACCEPTANCE: not recorded ($($accepted.Last)); release is incomplete"; $res.Code = 4 }
            } else {
                if ($d.ReleaseClass -in @('Rapid','Standard')) {
                    & $say 'WORKFLOW ACCEPTANCE: PENDING; installation is healthy but incomplete. The next release is forced to Full.'
                } else { & $say 'WORKFLOW ACCEPTANCE: PENDING; Full release installed health is recorded, but verification is incomplete.' }
                $res.Code = 4
            }
        }
        return $res
    } catch {
        & $say $_.Exception.Message
        return $res
    } finally {
        if ($Mode -ne 'uninstall') {
            & $say "INSTALLED: $($res.Installed)"
            & $say "STARTED: $($res.Started)"
            & $say "HEALTHY: $($res.Healthy)"
        }
        try {
            $res.Log = Write-JarvisInstallLog -Root $Root -Python $Python -ReleaseTool $ReleaseTool -Lines $lines -When (& $Fx.Now)
            $null = & $Fx.Say "LOG: $($res.Log)"
        } catch {
            $null = & $Fx.Say "The log could not be written: $($_.Exception.Message)"
        }
    }
}
