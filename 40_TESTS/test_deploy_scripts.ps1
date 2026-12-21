<#
  Tests for 30_SCRIPTS\jarvis-deploy-lib.ps1 (STEP4_DESIGN section 7), run by test_deploy_ps.py in
  Windows PowerShell 5.1 and PowerShell 7. Only disposable folders: -Repo is a jx-repo-* fixture
  repo, -Root a jx-deploy-* stand-in for C:\Jarvis. The engine is a fake: -FakeEngine writes the
  core_start row a real core would write. No scheduled task, no real C:\Jarvis.
  Prints one PASS/FAIL line per check and "RESULT: PASS (<n> checks)" at the end.
#>
param([string]$Repo, [string]$Root, [string]$Python, [string]$ReleaseTool, [string]$FakeEngine)

. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-deploy-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function Deploy([string]$Tag, [scriptblock]$Start = $script:goodStart, [string]$DeployRoot = $Root) {
    try {
        $res = Invoke-JarvisDeploy -Tag $Tag -Root $DeployRoot -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
            -StopEngine { $script:stops++ } -StartEngine $Start -HealthTimeout 3 -LabelOf { param($p) 'AITOOLS' }
        return $res
    } catch { return $_.Exception.Message }
}
function Current { (Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)).Last }

$script:stops = 0
$script:goodStart = { $null = & $Python -I -B $FakeEngine $Root; $true }
$script:noTask = { $false }

# --- first deploy: no database yet, no previous release
$r = Deploy 'v1.0.0'
Check ($r.Tag -eq 'v1.0.0' -and $r.Started) "first deploy of v1.0.0 started ($r)"
Check ($r.Backup -eq 'NO DATABASE YET') 'first deploy: nothing to back up'
Check ((Current) -eq 'v1.0.0') 'current points at v1.0.0'
Check (Test-Path -LiteralPath "$Root\releases\v1.0.0\MANIFEST.json") 'the manifest is written'

# --- second deploy: the database is backed up first
$r = Deploy 'v1.0.1'
Check ($r.Tag -eq 'v1.0.1' -and $r.Previous -eq 'v1.0.0') "second deploy of v1.0.1 ($r)"
Check ($r.Backup -like 'BACKED UP *pre-v1.0.1.db') 'the live database was backed up first'
Check ((Current) -eq 'v1.0.1') 'current points at v1.0.1'

# --- U4 fail-fast: a failing test and a wrong count stop before anything changes
$r = Deploy 'v1.0.2'
Check ($r -like 'DEPLOY FAILED (D4 tests): the release''s tests exited 1*') "a failing release test stops it ($r)"
Check (-not (Test-Path -LiteralPath "$Root\releases\v1.0.2")) 'no release folder for the failed tag'
Check ((Current) -eq 'v1.0.1') 'current is unchanged after the failed test'
Check (-not (Get-ChildItem "$Root\backups" -Filter '*pre-v1.0.2*' -ErrorAction SilentlyContinue)) 'no later step ran (no backup)'
$r = Deploy 'v1.0.3'
Check ($r -eq 'DEPLOY FAILED (D4 tests): ran 2 tests, the release says 5') "a wrong test count stops it ($r)"
Check ((Current) -eq 'v1.0.1') 'current is unchanged after the wrong count'

# --- refusals before anything is made (f.3 (a))
$r = Deploy 'v0.0.1'
Check ($r -like 'DEPLOY FAILED (D1 qualify): REFUSED: v0.0.1 is not an annotated tag*') "a tag without its release record ($r)"
Check (-not (Test-Path -LiteralPath "$Root\releases\.staging-v0.0.1")) 'nothing was staged for it'
$r = Deploy 'v1.0.0'
Check ($r -like 'DEPLOY FAILED (D0 inputs): releases\v1.0.0 already exists*') "an existing release is never overwritten ($r)"
$r = Deploy 'v9.9.9' -DeployRoot 'C:\Windows'
Check ($r -like 'DEPLOY FAILED (D0 inputs): a test root must be*') "an unknown root is refused ($r)"
$r = Deploy 'latest'
Check ($r -like 'DEPLOY FAILED (D0 inputs): the tag must look like*') 'a malformed tag is refused'
$why = Test-JarvisDeployRoot -Root 'C:\Jarvis'
Check ($why -eq '') 'the real root is exactly C:\Jarvis'
Check ((Test-JarvisDeployRoot -Root 'C:\Jarvis2') -ne '') 'anything else is refused without -TestRoot'
$labelled = $null
try { Invoke-JarvisDeploy -Tag 'v1.0.4' -Root $Root -Repo $Repo -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
        -StopEngine {} -StartEngine {} -LabelOf { param($p) 'Windows' } } catch { $labelled = $_.Exception.Message }
Check ($labelled -like 'DEPLOY FAILED (D0 inputs): the repo is not on the AITOOLS drive*') 'the repo must be on the AITOOLS drive'

# --- S4-01: a pre-existing redirect is refused before anything is created (the audit's fixture)
$tmp = [System.IO.Path]::GetTempPath()
$jroot = Join-Path $tmp ('jx-deploy-junc-' + [guid]::NewGuid().ToString('N'))
$jtarget = Join-Path $tmp ('jx-deploy-target-' + [guid]::NewGuid().ToString('N'))
$jlink = Join-Path $tmp ('jx-deploy-link-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $jroot, $jtarget | Out-Null
try {
    $null = cmd /c mklink /J "$jroot\releases" "$jtarget"
    $null = cmd /c mklink /J "$jlink" "$jtarget"
    $r = Deploy 'v1.0.4' -DeployRoot $jroot
    Check ($r -like 'DEPLOY FAILED (D2-D3 stage): REFUSED: *redirected*') "a releases junction is refused before staging ($r)"
    Check (@(Get-ChildItem -LiteralPath $jtarget -Force).Count -eq 0) 'nothing was written through the junction'
    $r = Deploy 'v1.0.4' -DeployRoot $jlink
    Check ($r -like 'DEPLOY FAILED (D0 inputs): REFUSED: *redirected*') "a root that is itself a junction is refused at D0 ($r)"
    $rb = $null
    try { Invoke-JarvisRollback -Root $jlink -Python $Python -ReleaseTool $ReleaseTool -TestRoot -StopEngine {} -StartEngine {} }
    catch { $rb = $_.Exception.Message }
    Check ($rb -like 'ROLLBACK FAILED (R0 inputs): REFUSED: *redirected*') "rollback refuses it too ($rb)"
    Check (@(Get-ChildItem -LiteralPath $jtarget -Force).Count -eq 0) 'still nothing behind the junction'
} finally {
    foreach ($l in "$jroot\releases", $jlink) { if (Test-Path -LiteralPath $l) { [System.IO.Directory]::Delete($l, $false) } }
    foreach ($d in $jroot, $jtarget) { if (Test-Path -LiteralPath $d) { [System.IO.Directory]::Delete($d, $true) } }
}

# --- a release that does not start: switched back automatically (f.3 (d))
$script:d = 0
$deadOnce = { $script:d++; if ($script:d -eq 1) { return $true }; & $script:goodStart }  # "started", never reports in; the old one does
$r = Deploy 'v1.0.4' -Start $deadOnce
Check ($r -like 'DEPLOY FAILED (D9 start): REFUSED: the core did not start release v1.0.4*; rolled back to v1.0.1, and it reported in') "a failed start rolls back ($r)"
Check ((Current) -eq 'v1.0.1') 'the previous release is current again'

# --- S4-03: a release that migrates the database and dies before core_start: R3 puts it back
function Schema { (Invoke-JarvisPy $Python @($ReleaseTool, 'schema', '--file', "$Root\home\data\jarvis.db")).Last }
Check ((Schema) -eq 'ok 5') "the live database is at version 5 ($(Schema))"
$script:m = 0
$migrating = { $script:m++; if ($script:m -eq 1) { $null = & $Python -I -B $FakeEngine $Root 'migrate-only'; return $true }; & $script:goodStart }
$r = Deploy 'v1.0.6' -Start $migrating
Check ($r -like 'DEPLOY FAILED (D9 start): REFUSED: the core did not start release v1.0.6*; rolled back to v1.0.1, the database was put back from the pre-deploy copy, and it reported in') "a migrating release that fails is recovered ($r)"
Check ((Current) -eq 'v1.0.1' -and (Schema) -eq 'ok 5') "v1.0.1 is current on its own database again ($(Current), $(Schema))"
Check (@(Get-ChildItem "$Root\backups" -Directory -Filter 'rolled-back_v1.0.6_*').Count -eq 1) 'the migrated database was moved aside, not deleted'

# --- S4-03: a start that throws goes through the same recovery
$script:t = 0
$throwing = { $script:t++; if ($script:t -eq 1) { throw 'fake task start failed' }; & $script:goodStart }
$r = Deploy 'v1.0.7' -Start $throwing
Check ($r -like 'DEPLOY FAILED (D9 start): the start of v1.0.7 failed: fake task start failed; rolled back to v1.0.1, and it reported in') "a thrown start is recovered ($r)"
Check ((Current) -eq 'v1.0.1') 'v1.0.1 is current after the thrown start'

# --- rollback by hand
$rb = $null
try { $rb = Invoke-JarvisRollback -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine $script:goodStart -HealthTimeout 3 }
catch { $rb = $_.Exception.Message }
Check ($rb.From -eq 'v1.0.1' -and $rb.To -eq 'v1.0.0') "rollback skips the release that failed to start ($($rb.From) -> $($rb.To))"
Check ((Current) -eq $rb.To) 'current follows the rollback'

# --- S4B-02, the audit's case with the real tool: history.json has a second name (a static hard
# link) when a rollback runs: the switch is refused BEFORE current moves, and the report reads the
# real current back
$twinDir = Join-Path $tmp ('jx-deploy-twin-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $twinDir | Out-Null
try {
    $null = cmd /c mklink /H "$twinDir\history.json" "$Root\releases\history.json"
    $twinBefore = [System.IO.File]::ReadAllBytes("$twinDir\history.json")
    $rb = $null
    try { Invoke-JarvisRollback -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot -ExpectedCurrent 'v1.0.0' -ExpectedTarget 'v1.0.1' -StopEngine {} -StartEngine $script:goodStart -HealthTimeout 3 }
    catch { $rb = $_.Exception.Message }
    Check ($rb -like 'ROLLBACK FAILED (R2 switch): REFUSED: *redirected*nothing was changed (current is v1.0.0); Jarvis is stopped and current is v1.0.0') "a linked history refuses the rollback before current moves ($rb)"
    Check ((Current) -eq 'v1.0.0') "current really is unchanged ($(Current))"
    Check ([Convert]::ToBase64String($twinBefore) -eq [Convert]::ToBase64String([System.IO.File]::ReadAllBytes("$twinDir\history.json"))) 'nothing was written through the link'
} finally {
    if (Test-Path -LiteralPath "$twinDir\history.json") { Remove-Item -LiteralPath "$twinDir\history.json" -Force }
    [System.IO.Directory]::Delete($twinDir, $true)
}

# --- the task not installed: deployed but not started
$r = Deploy 'v1.0.5' -Start $script:noTask
Check ($r.Tag -eq 'v1.0.5' -and -not $r.Started) 'without the logon task the release is deployed but not started'

Write-Host ("stops asked: {0}" -f $script:stops)
if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
