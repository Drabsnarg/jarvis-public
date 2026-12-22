<# Run by test_graceful_stop_ps.py. Real Stop-JarvisEngineTask and Request-JarvisGracefulStop; the three task
   cmdlets are replaced by functions of the same name, so no scheduled task is read or changed. #>
param([string]$Root, [string]$PythonW)
$ErrorActionPreference = 'Continue'
$scripts = Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS'
. (Join-Path $scripts 'jarvis-deploy-lib.ps1')
$script:fails = 0
function Check([bool]$Ok, [string]$What) {
    if ($Ok) { "ok   $What" } else { $script:fails++; "FAIL $What" }
}
$script:calls = New-Object System.Collections.ArrayList
$script:task = $null
$script:stopThrows = $false
$script:hung = $false
function Get-ScheduledTask {
    [CmdletBinding()] param([string]$TaskName)
    # a real stop ends the core: the fake "command" leaves this file when it was asked and obeyed
    if ($script:task -and (Test-Path -LiteralPath (Join-Path $Root 'obeyed'))) { $script:task.State = 'Ready' }
    return $script:task
}
function Stop-ScheduledTask {
    [CmdletBinding()] param([string]$TaskName)
    $null = $script:calls.Add('stop')
    if ($script:stopThrows) { throw 'stop probe' }
    if (-not $script:hung) { $script:task.State = 'Ready' }
}
$entry = Join-Path $Root 'a folder\run_jarvis.py'
function Reset([string]$Mode, [string]$Arguments = ('-I -B "{0}" --home "{1}" core' -f $entry, (Join-Path $Root 'my home')), [string]$State = 'Running') {
    Remove-Item -LiteralPath (Join-Path $Root 'obeyed'), (Join-Path $Root 'argv.txt') -ErrorAction SilentlyContinue
    Set-Content -LiteralPath (Join-Path $Root 'mode') -Value $Mode -Encoding ASCII
    $script:calls.Clear(); $script:stopThrows = $false; $script:hung = $false
    $script:task = [pscustomobject]@{ State = $State; Actions = @([pscustomobject]@{ Execute = $PythonW; Arguments = $Arguments }) }
}
function Run([int]$Ask = 30, [int]$Stop = 2) {
    $script:threw = ''
    $t = Get-Date
    $script:said = (& { try { Stop-JarvisEngineTask -AskSeconds $Ask -StopSeconds $Stop } catch { $script:threw = $_.Exception.Message } } 6>&1 | Out-String)
    $script:took = ((Get-Date) - $t).TotalSeconds
}
$argv = Join-Path $Root 'argv.txt'

Reset 'obey'; Run
Check ($script:threw -eq '') "a clean stop raises nothing $script:threw"
Check ($script:said -match 'Jarvis has stopped' -and $script:said -match 'not be sent: 2') 'what the command said is shown'
Check ($script:said -notmatch 'NOT refused') 'no false warning about held emails'
Check ((Get-Content -LiteralPath $argv -Raw).Trim() -eq ('--home|{0}|stop|--wait|45' -f (Join-Path $Root 'my home'))) 'the paths with spaces arrive whole'
Check ($script:calls.Count -eq 1) 'the task is stopped as well'

Reset 'obey'; $script:stopThrows = $true; Run
Check ($script:threw -eq '' -and $script:said -match 'already stopped') 'a refused stop of a task at rest is only printed'

Reset 'usage'; Run
Check ($script:threw -eq '' -and $script:calls.Count -eq 1) 'an older release falls back'
Check ($script:said -match 'does not have the stop command' -and $script:said -match 'NOT refused') 'and says so'

Reset 'refuse'; Run
Check ($script:threw -eq '' -and $script:calls.Count -eq 1 -and $script:said -match 'exit code 1') 'a Jarvis that stays falls back'
Check ($script:said -notmatch 'NOT refused') 'its held emails were refused'

Reset 'hang'; Run -Ask 3
Check ($script:threw -eq '' -and $script:calls.Count -eq 1 -and $script:said -match 'within 3 s') 'a command that hangs is given up'
Check ($script:took -lt 20) "at its limit ($([int]$script:took) s)"
$helper = [int](Get-Content -LiteralPath (Join-Path $Root 'pid') -Raw)
Start-Sleep -Milliseconds 500
Check (-not (Get-Process -Id $helper -ErrorAction SilentlyContinue)) 'and that helper is ended'

Reset 'usage'; $script:hung = $true; Run
Check ($script:threw -match 'did not stop within 2 s') 'a task that never ends is still an error'
Reset 'usage'; $script:stopThrows = $true; Run
Check ($script:threw -match 'stop probe') 'a refused stop of a running task is still an error'

foreach ($bad in @('-c "import os" core', ('-I -B "{0}" --home "C:\x" core --tick 1' -f $entry), ('-I -B "{0}" core' -f $entry), '')) {
    Reset 'obey' $bad; Run
    Check ($script:calls.Count -eq 1 -and -not (Test-Path -LiteralPath $argv) -and $script:said -match 'usual command') "another command is never run: $bad"
}
Reset 'obey'; $script:task.Actions = @($script:task.Actions[0], $script:task.Actions[0]); Run
Check ($script:calls.Count -eq 1 -and -not (Test-Path -LiteralPath $argv)) 'nor one of two actions'
Reset 'obey'; $script:task.Actions[0].Execute = 'C:\no such folder\pythonw.exe'; Run
Check ($script:threw -eq '' -and $script:calls.Count -eq 1) 'a missing Python falls back'

Reset 'obey' -State 'Ready'; Run
Check (-not (Test-Path -LiteralPath $argv) -and $script:calls.Count -eq 1) 'a task at rest is not asked'
$script:task = $null; $script:calls.Clear(); Run
Check ($script:threw -eq '' -and $script:calls.Count -eq 0) 'no task: nothing happens'

# the stop library is missing: the hard stop must still follow
$alone = Join-Path $Root 'alone'
$null = New-Item -ItemType Directory -Path $alone
Copy-Item -LiteralPath (Join-Path $scripts 'jarvis-deploy-lib.ps1') -Destination $alone
. (Join-Path $alone 'jarvis-deploy-lib.ps1')
Reset 'obey'; Run
Check ($script:threw -eq '' -and $script:calls.Count -eq 1 -and $script:said -match 'could not be asked') "without its library the task is still stopped $script:threw"

if ($script:fails) { "RESULT: FAIL ($script:fails)"; exit 1 }
'RESULT: PASS'
exit 0
