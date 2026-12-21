<#
  Item 9 of the v1.1.8 plan: a rollback names the release it expects to leave and the release it
  expects to reach, and refuses before it stops anything if either differs. Acceptance is Codex's
  D8 drill (60_AUDIT/AUDIT_20261105_p03_p07_recheck.md, task 8). Run by test_rollback_expected_ps.py
  in Windows PowerShell 5.1 and PowerShell 7.

  Only disposable folders: -Repo is a jx-repo-* fixture, -Root a jx-deploy-* stand-in for C:\Jarvis.
  Everything is real except the engine (-FakeEngine writes the core_start row) and one fault:
  -FaultyTool is the real release tool with the history write and the put-back forced to fail, used
  for one deploy, so the D8 state comes from the real switch and not from arranging files by hand.
  No scheduled task, no real C:\Jarvis.
#>
param([string]$Repo, [string]$Root, [string]$Python, [string]$ReleaseTool, [string]$FaultyTool, [string]$FakeEngine)

. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-deploy-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
$script:stops = 0; $script:starts = 0
$script:goodStart = { $script:starts++; $null = & $Python -I -B $FakeEngine $Root; $true }
function Deploy([string]$Tag, [string]$Tool = $ReleaseTool) {
    try {
        return Invoke-JarvisDeploy -Tag $Tag -Root $Root -Repo $Repo -Python $Python -ReleaseTool $Tool -TestRoot `
            -StopEngine { $script:stops++ } -StartEngine $script:goodStart -HealthTimeout 3 -LabelOf { param($p) 'AITOOLS' }
    } catch { return $_.Exception.Message }
}
function Rollback([string]$From, [string]$To) {
    try {
        return Invoke-JarvisRollback -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot -ExpectedCurrent $From -ExpectedTarget $To `
            -StopEngine { $script:stops++ } -StartEngine $script:goodStart -HealthTimeout 3
    } catch { return $_.Exception.Message }
}
function Current { (Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)).Last }
function Previous { (Invoke-JarvisPy $Python @($ReleaseTool, 'previous', '--root', $Root)).Last }
function Ask([string]$Sql) { (Invoke-JarvisPy $Python @('-c', "import sqlite3,sys;print(sqlite3.connect(sys.argv[1]).execute(sys.argv[2]).fetchone()[0])", "$Root\home\data\jarvis.db", $Sql)).Last }
function Rows { [int](Ask 'SELECT COUNT(*) FROM action_log') }
function LastStart { Ask 'SELECT detail FROM action_log ORDER BY id DESC LIMIT 1' }
function HashOf([string]$p) { (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash }
function State {
    # what a refusal must leave alone: the junction, history, the database, and every name in the data folders
    $target = (Get-Item -LiteralPath "$Root\current" -Force).Target
    $names = @('home', 'backups', 'releases') | ForEach-Object {
        Get-ChildItem -LiteralPath "$Root\$_" -Force | Sort-Object FullName | ForEach-Object { "$($_.FullName)|$($_.Length)" }
    }
    return (@("$target", (HashOf "$Root\releases\history.json"), (HashOf "$Root\home\data\jarvis.db")) + $names) -join "`n"
}
function Refused([string]$From, [string]$To, [string]$Like, [string]$What) {
    $before = State; $script:stops = 0; $script:starts = 0
    $r = Rollback $From $To
    Check ($r -is [string] -and $r -clike $Like) "$What ($r)"
    Check ($script:stops -eq 0 -and $script:starts -eq 0) "$What`: the engine was not stopped or started"
    Check ((State) -eq $before) "$What`: nothing changed"
}

# --- the D8 state, from the real switch: history write failed, put-back failed, current on the new release
$null = Deploy 'v1.0.0'
$null = Deploy 'v1.0.1'
$r = Deploy 'v1.0.2' $FaultyTool
Check ($r -clike 'DEPLOY FAILED (D8 switch): *putting current back failed*Jarvis is stopped and current is v1.0.2') "the forced failure is a real D8 stop ($r)"
Check ((Current) -ceq 'v1.0.2') "current was left on the new release ($(Current))"
$history = Get-Content -LiteralPath "$Root\releases\history.json" -Raw
Check ($history -notlike '*v1.0.2*') 'history has no row for it'
Check ((Previous) -ceq 'v1.0.1') "previous still reads the release before ($(Previous))"
$rowsBefore = Rows

# --- wrong current, wrong target, missing or malformed tags: refused with nothing touched
Refused 'v1.0.1' 'v1.0.1' 'ROLLBACK FAILED (R0 expected): current is v1.0.2, not the expected v1.0.1; nothing was changed' 'a wrong expected current'
Refused 'v1.0.2' 'v1.0.0' 'ROLLBACK FAILED (R1 expected): the target is v1.0.1, not the expected v1.0.0; nothing was changed (current is v1.0.2)' 'a wrong expected target'
Refused '' 'v1.0.1' 'ROLLBACK FAILED (R0 inputs): -ExpectedCurrent and -ExpectedTarget are both required*nothing was changed' 'no expected current'
Refused 'v1.0.2' '' 'ROLLBACK FAILED (R0 inputs): -ExpectedCurrent and -ExpectedTarget are both required*nothing was changed' 'no expected target'
Refused 'latest' 'v1.0.1' 'ROLLBACK FAILED (R0 inputs): -ExpectedCurrent and -ExpectedTarget are both required*nothing was changed' 'a malformed expected current'
Refused 'V1.0.2' 'v1.0.1' 'ROLLBACK FAILED (R0 inputs): -ExpectedCurrent and -ExpectedTarget are both required*nothing was changed' 'a tag in the wrong case'

# --- an unrepaired history temp file: a plain file, then a folder. Never cleaned up by the rollback
$tmp = "$Root\releases\history.json.tmp"
Set-Content -LiteralPath $tmp -Value '[{"tag": "v1.0.2"' -Encoding Ascii
Refused 'v1.0.2' 'v1.0.1' 'ROLLBACK FAILED (R1 history): releases\history.json.tmp is left from an earlier failed write*nothing was changed (current is v1.0.2)' 'an unrepaired history temp file'
Check (Test-Path -LiteralPath $tmp) 'the temp file is left for diagnosis'
Remove-Item -LiteralPath $tmp
New-Item -ItemType Directory -Path $tmp | Out-Null
Refused 'v1.0.2' 'v1.0.1' 'ROLLBACK FAILED (R1 history): releases\history.json.tmp is left*' 'a folder in its place'
Remove-Item -LiteralPath $tmp

# --- unknown current: not a junction, then gone. Refused, and never guessed
$link = "$Root\current"
$target = (Get-Item -LiteralPath $link -Force).Target
if ($target -is [array]) { $target = $target[0] }
$null = cmd /c rmdir "$link"
New-Item -ItemType Directory -Path $link | Out-Null
$script:stops = 0; $script:starts = 0
$r = Rollback 'v1.0.2' 'v1.0.1'
Check ($r -ceq 'ROLLBACK FAILED (R0 inputs): no current release') "a current that is not a junction ($r)"
Check ($script:stops -eq 0 -and $script:starts -eq 0) 'unknown current: the engine was not stopped or started'
Remove-Item -LiteralPath $link
$r = Rollback 'v1.0.2' 'v1.0.1'
Check ($r -ceq 'ROLLBACK FAILED (R0 inputs): no current release') "a missing current ($r)"
Check ($script:stops -eq 0 -and $script:starts -eq 0) 'missing current: the engine was not stopped or started'
$null = cmd /c mklink /J "$link" "$target"
Check ((Current) -ceq 'v1.0.2') "the junction is back for the last case ($(Current))"

# --- the happy path from the D8 state: the actual rollback recovers it
$script:stops = 0; $script:starts = 0
$r = Rollback 'v1.0.2' 'v1.0.1'
Check ($r.From -ceq 'v1.0.2' -and $r.To -ceq 'v1.0.1' -and $r.Started -eq $true) "the rollback runs from the D8 state ($($r.From) -> $($r.To), started $($r.Started))"
Check ($r.Database -ceq '') "the code-only path ran ('$($r.Database)')"
$line = Format-JarvisRollbackResult $r
Check ($line -ceq 'ROLLED BACK from v1.0.2 to v1.0.1 (started: True; database: unchanged)') "the report says so ($line)"
Check ((Current) -ceq 'v1.0.1') "the target is current ($(Current))"
Check ((Previous) -ceq 'v1.0.0') "previous is the earlier release, not the failed one ($(Previous))"
Check ($script:stops -eq 1 -and $script:starts -eq 1) "stopped once, started once ($($script:stops), $($script:starts))"
Check (@(Get-ChildItem "$Root\backups" -Directory -Filter 'rolled-back_*').Count -eq 0) 'no data was moved aside'
Check (@(Get-ChildItem $Root -Directory -Filter 'deploy-restore-*').Count -eq 0) 'no restore folder'
Check ((LastStart) -ceq 'release=v1.0.1') "the target reported in ($(LastStart))"
Check ((Rows) -eq ($rowsBefore + 1)) "every earlier row is still in the live database ($(Rows), was $rowsBefore)"
Check ((Get-Content -LiteralPath "$Root\releases\history.json" -Raw) -notlike '*v1.0.2*') 'the failed release never entered history'
Check ((Invoke-JarvisPy $Python @($ReleaseTool, 'schema', '--file', "$Root\home\data\jarvis.db")).Last -ceq 'ok 5') 'its schema result is unchanged'

# --- the ordinary case: a successful install, then a rollback with matching tags
$r = Deploy 'v1.0.3'
Check ($r.Tag -ceq 'v1.0.3' -and $r.Started) "an ordinary deploy ($($r.Tag))"
$r = Rollback 'v1.0.3' 'v1.0.1'
Check ($r.From -ceq 'v1.0.3' -and $r.To -ceq 'v1.0.1' -and $r.Started -eq $true -and $r.Database -ceq '') "matching tags run as before ($($r.From) -> $($r.To))"
Check ((Current) -ceq 'v1.0.1') "current follows ($(Current))"
Check ((Previous) -ceq 'v1.0.3') "the release left behind is now previous ($(Previous))"

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
