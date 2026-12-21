@echo off
rem Jarvis installer (D43). Run it from a normal window: Install-Jarvis.cmd [-WhatIf] [-Tag vX.Y.Z] [-Mode Repair|Uninstall]
rem Everything below the marker line is the PowerShell bootstrap (30_SCRIPTS\bootstrap-jarvis.ps1), copied as it is.
setlocal
set "JX_CMD=%~f0"
set "JX_PS=%TEMP%\jarvis-bootstrap-%RANDOM%%RANDOM%.ps1"
if exist "%JX_PS%" ( echo BOOTSTRAP REFUSED: %JX_PS% already exists. Nothing was changed. & exit /b 1 )
powershell.exe -NoProfile -ExecutionPolicy Bypass -Command "$t = [IO.File]::ReadAllText($env:JX_CMD); $m = '#=== JARVIS BOOTSTRAP ' + 'POWERSHELL ===#'; $i = $t.IndexOf($m); if ($i -lt 0) { exit 3 }; [IO.File]::WriteAllText($env:JX_PS, $t.Substring($i + $m.Length).TrimStart([char]13, [char]10), (New-Object Text.UTF8Encoding($true)))"
if errorlevel 1 ( echo BOOTSTRAP REFUSED: its PowerShell part could not be unpacked. Nothing was changed. & exit /b 1 )
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%JX_PS%" %*
set "JX_RC=%ERRORLEVEL%"
del "%JX_PS%" >nul 2>&1
exit /b %JX_RC%
#=== JARVIS BOOTSTRAP POWERSHELL ===#
<#
.SYNOPSIS
  The Jarvis bootstrap installer (D43). Downloaded as Install-Jarvis.cmd, which carries this exact
  file and runs it. Windows PowerShell 5.1 and PowerShell 7; built-ins only.

.DESCRIPTION
  1. Shows what it found and its plan, then asks "Proceed? [y/N]". With -WhatIf it only shows the
     plan: no question, no install, no download, no change.
  2. Installs what is missing with winget, for you only where winget allows it: Python 3.12 and Git;
     PowerShell 7 and Ollama only if you say yes to each (asked one by one).
  3. Gets the code: clones Drabsnarg/Jarvis from GitHub into C:\Jarvis\source (or updates that
     clone). If the repo is private, Git Credential Manager's normal sign-in window appears; this
     script never asks for, stores or passes a password or token.
  4. Picks the newest QUALIFIED tag (a READY audit and a test count, checked against GitHub by the
     release tool), or the -Tag you give, which must qualify too. It can never skip that gate.
  5. Puts the clone on that tag and runs ITS OWN install-jarvis.ps1 (-Tag ... -Apply), which checks
     everything again, deploys with the release's own tests, adds the jarvis command, the shortcuts,
     the tray and the logon task, and prints INSTALLED / STARTED / HEALTHY.
  -Mode Repair and -Mode Uninstall hand over to the clone's install-jarvis.ps1 -Repair or
  -Uninstall. Nothing here ever deletes data, backups, releases, the clone or a saved secret.

.EXAMPLE
  Install-Jarvis.cmd -WhatIf
  Install-Jarvis.cmd
  Install-Jarvis.cmd -Tag v1.0.5
  Install-Jarvis.cmd -Mode Repair
#>
[CmdletBinding()]
param([ValidateSet('Install', 'Repair', 'Uninstall')][string]$Mode = 'Install', [string]$Tag = '', [switch]$WhatIf)

$script:JarvisRepoUrl = 'https://github.com/Drabsnarg/Jarvis.git'
$script:JarvisRoot = 'C:\Jarvis'
$script:WingetIds = [ordered]@{ python = 'Python.Python.3.12'; git = 'Git.Git'; pwsh = 'Microsoft.PowerShell'; ollama = 'Ollama.Ollama' }

function Test-JarvisOrigin([string]$Url) {
    <# Is this the Jarvis repo on GitHub (https, with or without .git)? #>
    return ("$Url".Trim() -match '^https://github\.com/Drabsnarg/Jarvis(\.git)?/?$')
}

function Get-JarvisBootstrapState {
    <# What is on this PC now. Reads only. #>
    param([string]$Root, [hashtable]$Fx)
    $src = Join-Path $Root 'source'
    $st = [ordered]@{
        Windows = ([Environment]::OSVersion.Platform -eq 'Win32NT')
        Winget = [string](& $Fx.Find 'winget')
        Python = [string](& $Fx.FindPython)
        Git = [string](& $Fx.Find 'git')
        Pwsh = [string](& $Fx.Find 'pwsh')
        Ollama = [string](& $Fx.Find 'ollama')
        Source = $src
        Clone = 'absent'
    }
    if (& $Fx.IsDir $src) {
        $st.Clone = 'other'
        if ($st.Git -and (Test-JarvisOrigin (& $Fx.GitOut $src @('remote', 'get-url', 'origin')))) { $st.Clone = 'jarvis' }
    }
    return [pscustomobject]$st
}

function Get-JarvisBootstrapPlan {
    param([string]$Mode, [string]$Tag, $State, [bool]$WantPwsh, [bool]$WantOllama, [switch]$WhatIf)
    $steps = @(); $stop = ''
    if (-not $State.Windows) { $stop = 'Jarvis runs only on Windows' }
    $needWinget = (-not $State.Python) -or (-not $State.Git) -or $WantPwsh -or $WantOllama
    if ($needWinget -and -not $State.Winget) { $stop = 'winget (App Installer from the Microsoft Store) is needed to install what is missing' }
    if ($Mode -eq 'Install') {
        if (-not $State.Python) { $steps += 'Install Python 3.12 with winget, for you only (winget install --id Python.Python.3.12 --scope user)' }
        if (-not $State.Git) { $steps += 'Install Git with winget, for you only where it allows (winget install --id Git.Git --scope user)' }
        if ($WantPwsh) { $steps += 'Install PowerShell 7 with winget (winget install --id Microsoft.PowerShell --scope user)' }
        if ($WantOllama) { $steps += 'Install Ollama (local AI) with winget (winget install --id Ollama.Ollama --scope user); it downloads no model' }
    }
    if ($State.Clone -eq 'other') { $stop = "$($State.Source) exists but is not a clone of Drabsnarg/Jarvis; move it away first" }
    elseif ($State.Clone -eq 'jarvis') { $steps += "Update the clone at $($State.Source) (git fetch --tags --prune origin)" }
    elseif ($Mode -eq 'Install') { $steps += "Clone $($script:JarvisRepoUrl) into $($State.Source) (a private repo opens Git Credential Manager's own sign-in)" }
    else { $stop = "there is no Jarvis clone at $($State.Source); run without -Mode first" }
    if ($Mode -eq 'Install') {
        if ($Tag) { $steps += "Check that $Tag qualifies (a READY audit and its test count, checked against GitHub); refuse it if not" }
        else { $steps += 'Pick the newest tag that qualifies (a READY audit and its test count, checked against GitHub)' }
        $steps += 'Put the clone on that tag and run its own install-jarvis.ps1 -Tag <tag> -Apply (it checks everything again, deploys, adds the jarvis command, shortcuts, tray and logon task)'
    } elseif ($Mode -eq 'Repair') {
        $steps += 'Run the clone''s install-jarvis.ps1 -Repair -Apply (puts back what is missing)'
    } else {
        $steps += 'Run the clone''s install-jarvis.ps1 -Uninstall -Apply (stops Jarvis and removes the task, tray, shortcuts and the jarvis command)'
    }
    $steps += 'Never delete: C:\Jarvis (data, releases, logs, the clone), C:\JarvisBackup or any saved secret'
    return [pscustomobject]@{ Steps = $steps; Stop = $stop }
}

function Select-JarvisQualifiedTag {
    <# The newest tag (or -Tag) that the clone's release tool qualifies against GitHub; '' when none. #>
    param([string]$Source, [string]$Tag, [string]$Python, [hashtable]$Fx, [scriptblock]$Say)
    $tool = Join-Path $Source '30_SCRIPTS\jarvis_release.py'
    $tags = @()
    if ($Tag) { $tags = @($Tag) } else {
        $tags = @((& $Fx.GitOut $Source @('tag', '-l', 'v*')) -split "`r?`n" | Where-Object { $_ -match '^v\d{1,4}\.\d{1,4}\.\d{1,4}$' } |
                  Sort-Object { [version]($_.TrimStart('v')) } -Descending)
    }
    foreach ($t in $tags) {
        if ($t -notmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') { & $Say "  $t is not a release tag (v1.2.3)"; continue }
        $q = & $Fx.Qualify $Python $tool $Source $t
        if ($q.Code -eq 0) { & $Say "  $t qualifies ($($q.Last))"; return $t }
        & $Say "  $t does not qualify: $($q.Last)"
    }
    return ''
}

function Invoke-JarvisBootstrap {
    <# Returns 0 done (or a complete dry run), 1 failed or refused, 2 stopped before changing anything. #>
    param([string]$Mode = 'Install', [string]$Tag = '', [switch]$WhatIf, [string]$Root = $script:JarvisRoot, [hashtable]$Fx)
    $say = $Fx.Say
    & $say ("Jarvis bootstrap: {0}{1}{2}" -f $Mode, $(if ($Tag) { " $Tag" } else { '' }), $(if ($WhatIf) { ' (dry run: -WhatIf)' } else { '' }))
    if ($Tag -and $Tag -notmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') { & $say "BOOTSTRAP REFUSED: $Tag is not a release tag (v1.2.3). Nothing was changed."; return 1 }
    $st = Get-JarvisBootstrapState -Root $Root -Fx $Fx
    & $say 'Found:'
    foreach ($k in 'Winget', 'Python', 'Git', 'Pwsh', 'Ollama') { & $say ("  {0}: {1}" -f $k, $(if ($st.$k) { $st.$k } else { 'not found' })) }
    & $say ("  Clone at {0}: {1}" -f $st.Source, @{ absent = 'none'; jarvis = 'Drabsnarg/Jarvis'; other = 'SOMETHING ELSE' }[$st.Clone])
    $wantPwsh = $false; $wantOllama = $false
    if ($Mode -eq 'Install' -and -not $WhatIf) {  # the two optional ones, asked one at a time
        if (-not $st.Pwsh) { $wantPwsh = ("$(& $Fx.Ask 'Also install PowerShell 7 (only the tests use it)? [y/N]')".Trim() -match '^(y|yes)$') }
        if (-not $st.Ollama) { $wantOllama = ("$(& $Fx.Ask 'Also install Ollama for local AI on this PC? [y/N]')".Trim() -match '^(y|yes)$') }
    }
    $plan = Get-JarvisBootstrapPlan -Mode $Mode -Tag $Tag -State $st -WantPwsh $wantPwsh -WantOllama $wantOllama -WhatIf:$WhatIf
    & $say 'Plan:'
    $i = 0
    foreach ($s in $plan.Steps) { $i++; & $say ("  {0}. {1}" -f $i, $s) }
    if ($WhatIf -and $Mode -eq 'Install') {
        if (-not $st.Pwsh) { & $say '  (You would be asked whether to install PowerShell 7 too.)' }
        if (-not $st.Ollama) { & $say '  (You would be asked whether to install Ollama too.)' }
    }
    if ($plan.Stop) { & $say "STOPPED: $($plan.Stop). Nothing was changed."; return 2 }
    if ($WhatIf) { & $say 'DRY RUN: nothing was changed. Run again without -WhatIf to do this.'; return 0 }
    if ("$(& $Fx.Ask 'Proceed? [y/N]')".Trim() -notmatch '^(y|yes)$') { & $say 'Not confirmed. Nothing was changed.'; return 2 }

    # ---- prerequisites
    $need = @()
    if ($Mode -eq 'Install') {
        if (-not $st.Python) { $need += 'python' }
        if (-not $st.Git) { $need += 'git' }
        if ($wantPwsh) { $need += 'pwsh' }
        if ($wantOllama) { $need += 'ollama' }
    }
    foreach ($n in $need) {
        $id = $script:WingetIds[$n]
        & $say "Installing $id with winget..."
        $rc = & $Fx.Winget @('install', '--id', $id, '--exact', '--scope', 'user', '--silent', '--accept-package-agreements', '--accept-source-agreements')
        if ($rc -ne 0) { & $say "BOOTSTRAP FAILED: winget could not install $id (exit $rc). Install it yourself, then run this again."; return 1 }
    }
    if ($need.Count) { $null = & $Fx.RefreshPath }
    $python = [string](& $Fx.FindPython)
    $git = [string](& $Fx.Find 'git')
    if (-not $python) { & $say 'BOOTSTRAP FAILED: Python 3.12 is still not found. Open a new window and run this again.'; return 1 }
    if (-not $git) { & $say 'BOOTSTRAP FAILED: Git is still not found. Open a new window and run this again.'; return 1 }

    # ---- the code
    $src = $st.Source
    if ($st.Clone -eq 'absent') {
        $null = & $Fx.MakeDir $Root
        & $say "Cloning $($script:JarvisRepoUrl) into $src (sign in if Git asks)..."
        if ((& $Fx.Git @('clone', '--no-hardlinks', '--', $script:JarvisRepoUrl, $src)) -ne 0) { & $say 'BOOTSTRAP FAILED: the clone did not work (no sign-in, or no network). Nothing else was changed.'; return 1 }
    } else {
        & $say "Updating the clone at $src..."
        if ((& $Fx.Git @('-C', $src, 'fetch', '--tags', '--prune', 'origin')) -ne 0) { & $say 'BOOTSTRAP FAILED: the clone could not be updated.'; return 1 }
    }
    if (-not (Test-JarvisOrigin (& $Fx.GitOut $src @('remote', 'get-url', 'origin')))) { & $say "BOOTSTRAP REFUSED: $src is not a clone of Drabsnarg/Jarvis."; return 1 }

    # ---- the release
    $installer = Join-Path $src '30_SCRIPTS\install-jarvis.ps1'
    if ($Mode -eq 'Install') {
        & $say 'Checking which release qualifies:'
        $use = Select-JarvisQualifiedTag -Source $src -Tag $Tag -Python $python -Fx $Fx -Say $say
        if (-not $use) { & $say 'BOOTSTRAP REFUSED: no release qualifies (each needs a READY audit and its test count). Nothing was installed.'; return 1 }
        if ((& $Fx.Git @('-C', $src, 'checkout', '-q', '--detach', $use)) -ne 0) { & $say "BOOTSTRAP FAILED: the clone could not be put on $use."; return 1 }
        & $say "Running $use's own installer..."
        return [int](& $Fx.RunInstaller $installer @('-Tag', $use, '-Apply'))
    }
    $flag = @{ Repair = '-Repair'; Uninstall = '-Uninstall' }[$Mode]
    & $say "Running the clone's installer ($flag)..."
    return [int](& $Fx.RunInstaller $installer @($flag, '-Apply'))
}

function Get-JarvisBootstrapFx {
    <# The real effects. Only Invoke-JarvisBootstrap without -WhatIf, after "Proceed? [y/N]", reaches
       Winget, Git (clone/fetch/checkout), MakeDir and RunInstaller. #>
    return @{
        Say = { param($l) Write-Host $l }
        Ask = { param($q) Read-Host $q }
        Find = { param($n) $c = Get-Command "$n.exe" -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1; if ($c) { $c.Source } else { '' } }
        FindPython = {
            foreach ($c in @(Get-Command python.exe -CommandType Application -ErrorAction SilentlyContinue)) {
                if ($c.Source -like '*\WindowsApps\*') { continue }  # the Store's placeholder, not a Python
                $v = "$(& $c.Source -I -B -c 'import sys; print(str(sys.version_info[0]) + chr(46) + str(sys.version_info[1]))' 2>$null)".Trim()
                if ($v -eq '3.12') { return $c.Source }
            }
            $base = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
            if (Test-Path -LiteralPath $base) { return $base }
            return ''
        }
        IsDir = { param($p) Test-Path -LiteralPath $p -PathType Container }
        MakeDir = { param($p) $null = New-Item -ItemType Directory -Force -Path $p }
        GitOut = { param($dir, $a) "$(& git -C $dir @a 2>$null)".Trim() }
        Git = { param($a) & git @a; $LASTEXITCODE }
        Winget = { param($a) & winget @a; $LASTEXITCODE }
        RefreshPath = {
            $env:Path = [Environment]::GetEnvironmentVariable('Path', 'Machine') + ';' + [Environment]::GetEnvironmentVariable('Path', 'User')
        }
        Qualify = {
            param($py, $tool, $repo, $t)
            $out = @(& $py -I -B $tool 'qualify' '--repo' $repo '--tag' $t '--remote-check' 2>&1 | ForEach-Object { "$_" })
            [pscustomobject]@{ Code = $LASTEXITCODE; Last = ($out | Select-Object -Last 1) }
        }
        RunInstaller = {
            param($path, $a)
            $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
            & $ps -NoProfile -ExecutionPolicy Bypass -File $path @a
            $LASTEXITCODE
        }
    }
}

if ($MyInvocation.InvocationName -ne '.') {  # run, not dot-sourced (the tests dot-source it)
    $code = Invoke-JarvisBootstrap -Mode $Mode -Tag $Tag -WhatIf:$WhatIf -Fx (Get-JarvisBootstrapFx)
    exit $code
}
