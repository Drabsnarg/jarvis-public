<#
  D43 tests, run by test_bootstrap.py in Windows PowerShell 5.1 and PowerShell 7. The bootstrap is
  dot-sourced (its main part does not run) and driven with FAKE effects: no winget, no git, no
  network, no installer, no prompt reaches the real PC. -Root is a disposable jx-* folder.
  Prints PASS/FAIL per check and "RESULT: PASS (<n> checks)".
#>
param([string]$Root)
. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\bootstrap-jarvis.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++; $script:log | Select-Object -Last 25 | ForEach-Object { Write-Host "    | $_" } }
}

function New-Fake([hashtable]$over = @{}) {
    $script:log = New-Object System.Collections.ArrayList
    $script:calls = New-Object System.Collections.ArrayList
    $script:answers = New-Object System.Collections.Queue
    $script:have = @{ winget = 'C:\fake\winget.exe'; git = 'C:\fake\git.exe'; pwsh = ''; ollama = ''; python = 'C:\fake\python.exe' }
    $script:dirs = @{}
    $script:origin = 'https://github.com/Drabsnarg/Jarvis.git'
    $script:qualified = @{ 'v1.0.5' = $true }
    $script:tags = "v1.0.3`nv1.0.4`nv1.0.5`nv1.0.6"
    $fx = @{
        Say = { param($l) $null = $script:log.Add($l) }
        Ask = { param($q) $null = $script:calls.Add("ask:$q"); if ($script:answers.Count) { $script:answers.Dequeue() } else { 'n' } }
        Find = { param($n) $script:have[$n] }
        FindPython = { $script:have['python'] }
        IsDir = { param($p) [bool]$script:dirs[$p] }
        MakeDir = { param($p) $null = $script:calls.Add("mkdir:$p") }
        GitOut = { param($dir, $a) $k = ($a -join ' '); if ($k -eq 'remote get-url origin') { $script:origin } elseif ($k -eq 'tag -l v*') { $script:tags } else { '' } }
        Git = { param($a) $null = $script:calls.Add('git:' + ($a -join ' ')); if (($a -join ' ') -like 'clone*') { $script:dirs[$a[-1]] = $true }; 0 }
        Winget = { param($a) $null = $script:calls.Add('winget:' + ($a -join ' ')); $script:have[@{ 'Python.Python.3.12' = 'python'; 'Git.Git' = 'git'; 'Microsoft.PowerShell' = 'pwsh'; 'Ollama.Ollama' = 'ollama' }[$a[2]]] = 'C:\new\x.exe'; 0 }
        RefreshPath = { $null = $script:calls.Add('refresh') }
        Qualify = { param($py, $tool, $repo, $t) $null = $script:calls.Add("qualify:$t"); if ($script:qualified[$t]) { [pscustomobject]@{ Code = 0; Last = '{"tests": 1060}' } } else { [pscustomobject]@{ Code = 1; Last = 'REFUSED: the tag message must name the audit' } } }
        RunInstaller = { param($path, $a) $null = $script:calls.Add("installer:$path " + ($a -join ' ')); 0 }
    }
    foreach ($k in $over.Keys) { $fx[$k] = $over[$k] }
    return $fx
}
function Logged([string]$like) { [bool]($script:log | Where-Object { $_ -like $like }) }
function Called([string]$like) { [bool]($script:calls | Where-Object { $_ -like $like }) }
function Effects { @($script:calls | Where-Object { $_ -notlike 'ask:*' -and $_ -notlike 'qualify:*' }) }
$src = Join-Path $Root 'source'

# ---------------------------------------------------------------- -WhatIf: the plan only
$fx = New-Fake
$code = Invoke-JarvisBootstrap -WhatIf -Root $Root -Fx $fx
Check ($code -eq 0 -and (Logged 'DRY RUN: nothing was changed.*')) "WhatIf: a complete dry run (code $code)"
Check ($script:calls.Count -eq 0) "WhatIf: no question, no install, no git, no installer ($($script:calls -join '; '))"
Check ((Logged "*Clone https://github.com/Drabsnarg/Jarvis.git into $src*") -and (Logged '*Pick the newest tag that qualifies*') -and (Logged '*own install-jarvis.ps1 -Tag <tag> -Apply*')) 'WhatIf: the plan names the clone, the gate and the installer'
Check ((Logged '*asked whether to install PowerShell 7*') -and (Logged '*asked whether to install Ollama*')) 'WhatIf: says the optional two would be asked'
Check (Logged '*Never delete: C:\Jarvis*') 'WhatIf: says what is never deleted'

# ---------------------------------------------------------------- no consent: nothing happens
$fx = New-Fake; $script:have['python'] = ''; $script:have['git'] = ''
$script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('n')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 2 -and (Logged 'Not confirmed. Nothing was changed.')) "no consent: stopped (code $code)"
Check ((Effects).Count -eq 0) "no consent: no effect at all ($((Effects) -join '; '))"
Check ((Logged '*Install Python 3.12 with winget, for you only*') -and (Logged '*Install Git with winget*')) 'the plan names the two missing prerequisites'
Check (@($script:calls | Where-Object { $_ -like 'ask:*' }).Count -eq 3) 'asked three times: PowerShell 7, Ollama, Proceed'

# ---------------------------------------------------------------- consent: the whole install, gate kept
$fx = New-Fake; $script:have['python'] = ''; $script:have['git'] = ''
$script:answers.Enqueue('n'); $script:answers.Enqueue('yes'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 0) "install: done (code $code)"
Check ((Called 'winget:install --id Python.Python.3.12 --exact --scope user --silent*') -and (Called 'winget:install --id Git.Git --exact --scope user*')) 'install: Python and Git with winget, per user'
Check ((Called 'winget:install --id Ollama.Ollama*') -and -not (Called 'winget:install --id Microsoft.PowerShell*')) 'install: Ollama (yes), not PowerShell 7 (no)'
Check (Called "git:clone --no-hardlinks -- https://github.com/Drabsnarg/Jarvis.git $src") 'install: the clone, by its https address only'
Check ((Called 'qualify:v1.0.6') -and (Called 'qualify:v1.0.5') -and -not (Called 'qualify:v1.0.3')) 'install: newest first, stops at the first that qualifies'
Check ((Logged '*v1.0.6 does not qualify*') -and (Logged '*v1.0.5 qualifies*')) 'install: says which did not qualify'
Check (Called "git:-C $src checkout -q --detach v1.0.5") 'install: the clone is put on the qualified tag'
Check (Called "installer:$src\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.5 -Apply") "install: the tag's own installer runs with -Tag v1.0.5 -Apply"
$order = @($script:calls | Where-Object { $_ -like 'git:*checkout*' -or $_ -like 'installer:*' })
Check ($order.Count -eq 2 -and $order[0] -like 'git:*' -and $order[1] -like 'installer:*') 'install: checkout before the installer'

# ---------------------------------------------------------------- the gate cannot be skipped
$fx = New-Fake; $script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Tag 'v1.0.4' -Fx $fx
Check ($code -eq 1 -and (Logged 'BOOTSTRAP REFUSED: no release qualifies*') -and -not (Called 'installer:*')) "an unqualified -Tag is refused, no installer (code $code)"
$fx = New-Fake; $script:qualified = @{}; $script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 1 -and -not (Called 'installer:*') -and -not (Called 'git:*checkout*')) 'no qualified tag at all: refused before any checkout'
$fx = New-Fake
$code = Invoke-JarvisBootstrap -Root $Root -Tag 'latest' -Fx $fx
Check ($code -eq 1 -and (Logged 'BOOTSTRAP REFUSED: latest is not a release tag*') -and $script:calls.Count -eq 0) 'a bad -Tag is refused first'

# ---------------------------------------------------------------- the clone must be Jarvis
$fx = New-Fake; $script:dirs[$src] = $true; $script:origin = 'https://github.com/someone/Other.git'
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 2 -and (Logged "STOPPED: $src exists but is not a clone of Drabsnarg/Jarvis*") -and (Effects).Count -eq 0) 'another repo in the clone folder stops it'
$fx = New-Fake; $script:dirs[$src] = $true; $script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 0 -and (Called "git:-C $src fetch --tags --prune origin") -and -not (Called 'git:clone*')) 'an existing Jarvis clone is updated, not cloned again'
$fx = New-Fake; $script:origin = 'https://github.com/Drabsnarg/Jarvis.git.evil.example'
$script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 1 -and (Logged 'BOOTSTRAP REFUSED:*is not a clone of Drabsnarg/Jarvis*') -and -not (Called 'installer:*')) 'a look-alike origin after the clone is refused'

# ---------------------------------------------------------------- repair and uninstall hand over
$fx = New-Fake; $script:dirs[$src] = $true; $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Mode Repair -Root $Root -Fx $fx
Check ($code -eq 0 -and (Called "installer:$src\30_SCRIPTS\install-jarvis.ps1 -Repair -Apply") -and -not (Called 'winget:*') -and -not (Called 'qualify:*')) 'repair: the clone installer -Repair -Apply'
$fx = New-Fake; $script:dirs[$src] = $true; $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Mode Uninstall -Root $Root -Fx $fx
Check ($code -eq 0 -and (Called "installer:$src\30_SCRIPTS\install-jarvis.ps1 -Uninstall -Apply")) 'uninstall: the clone installer -Uninstall -Apply'
$fx = New-Fake
$code = Invoke-JarvisBootstrap -Mode Repair -Root $Root -Fx $fx
Check ($code -eq 2 -and (Logged '*there is no Jarvis clone*') -and (Effects).Count -eq 0) 'repair with no clone stops'

# ---------------------------------------------------------------- failures say so and stop
$fx = New-Fake @{ Winget = { param($a) $null = $script:calls.Add('winget'); 1 } }; $script:have['git'] = ''
$script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 1 -and (Logged 'BOOTSTRAP FAILED: winget could not install Git.Git*') -and -not (Called 'git:*')) 'a failed winget stops before the clone'
$fx = New-Fake; $script:have['winget'] = ''; $script:have['git'] = ''
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 2 -and (Logged 'STOPPED: winget*is needed*')) 'no winget and something missing: stopped first'
$fx = New-Fake @{ Git = { param($a) $null = $script:calls.Add('git:' + ($a -join ' ')); 128 } }
$script:answers.Enqueue('n'); $script:answers.Enqueue('n'); $script:answers.Enqueue('y')
$code = Invoke-JarvisBootstrap -Root $Root -Fx $fx
Check ($code -eq 1 -and (Logged 'BOOTSTRAP FAILED: the clone did not work*') -and -not (Called 'installer:*')) 'a failed clone (no sign-in) stops'
Check ((Test-JarvisOrigin 'https://github.com/Drabsnarg/Jarvis') -and (Test-JarvisOrigin 'https://github.com/Drabsnarg/Jarvis.git') -and
       -not (Test-JarvisOrigin 'git@github.com:Drabsnarg/Jarvis.git') -and -not (Test-JarvisOrigin 'https://user:pw@github.com/Drabsnarg/Jarvis.git')) 'only the plain https address counts (no address with a password in it)'

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
