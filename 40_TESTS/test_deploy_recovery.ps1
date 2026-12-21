<#
  Audit S4-03: a failed start (thrown, or no core_start in time) goes through ONE checked recovery
  path, and the message reports what recovery really did. Run by test_deploy_recovery_ps.py in
  Windows PowerShell 5.1 and PowerShell 7.

  Every release-tool step is a fake here (Invoke-JarvisPy is redefined after the library is loaded,
  as in the audit's codex_s4_deploy_probe.ps1), so each step can be made to fail on purpose. The
  fake keeps the state a real deploy would change: which release is current, the database's
  version, whether the engine runs. Nothing is written anywhere except one jx-* temp folder.
  -Lib picks the library under test (the committed one by default).
#>
param([string]$Lib)

if (-not $Lib) { $Lib = Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-deploy-lib.ps1' }
. $Lib
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}

$probeRoot = Join-Path ([System.IO.Path]::GetTempPath()) ('jx-deploy-rec-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $probeRoot | Out-Null

function Reset([string]$Current = 'v1.0.0') {
    $script:calls = @(); $script:current = $Current; $script:schema = 4; $script:running = $false
    $script:fail = @{}; $script:starts = 0; $script:reported = @{}; $script:failAfter = @{}
}

function Get-SwitchTag([string[]]$Arguments) {
    $tagIndex = [Array]::IndexOf($Arguments, '--tag')
    if ($tagIndex -ge 0 -and $tagIndex + 1 -lt $Arguments.Count) { return $Arguments[$tagIndex + 1] }
    return $Arguments[-1]
}

function Invoke-JarvisPy {
    param([string]$Python, [string[]]$Arguments)
    $step = $Arguments[1]; $script:calls += $step
    $code = 0; $last = ''
    if ($script:fail.ContainsKey($step)) { return [pscustomobject]@{ Code = 1; Last = $script:fail[$step]; Lines = @() } }
    if ($step -eq 'switch' -and $script:failAfter.ContainsKey('switch')) {
        # S4B-02: the switch retargeted current, then failed (and could not put it back)
        $script:current = Get-SwitchTag $Arguments
        return [pscustomobject]@{ Code = 1; Last = $script:failAfter['switch']; Lines = @() }
    }
    switch ($step) {
        'guard' { $last = "SAFE $($Arguments[3])" }
        'mkdir' { $last = 'MADE x' }
        'qualify' { $last = '{"tests":2}' }
        'stage' { $last = 'STAGED x' }
        'promote' { $last = 'PROMOTED x' }
        'current' { $last = $script:current }
        'backup-db' { $last = 'BACKED UP C:\fake\backups\jarvis_pre.db' }
        'switch' { $script:current = Get-SwitchTag $Arguments; $last = 'SWITCHED x' }
        'mark-failed' { $last = 'MARKED x' }
        'previous' { $last = 'v1.0.0' }
        'schema' { if ($Arguments[-1] -like '*pre*') { $last = 'ok 4' } else { $last = "ok $($script:schema)" } }
        'restore-db' { $script:schema = 4; $last = 'RESTORED ok 4' }
        'wait-start' {
            $tag = $Arguments[5]
            if ($script:reported[$tag]) { $last = "STARTED $tag" } else { $code = 1; $last = "REFUSED: the core did not start release $tag within 1 s" }
        }
    }
    return [pscustomobject]@{ Code = $code; Last = $last; Lines = @($last) }
}
function Invoke-JarvisReleaseTests { return 2 }
# the fake live database and one pre-deploy copy exist as (empty) files; the fake schema step answers for them
New-Item -ItemType Directory -Path (Join-Path $probeRoot 'home\data'), (Join-Path $probeRoot 'backups') | Out-Null
New-Item -ItemType File -Path (Join-Path $probeRoot 'home\data\jarvis.db'), (Join-Path $probeRoot 'backups\jarvis_x_pre-v1.0.1.db') | Out-Null

# A start: v1.0.1 (the new release) migrates the database to 5 and never reports in; the old
# release reports in only if the database is back at 4 (it cannot open 5).
$script:migratingStart = {
    $script:starts++
    $script:running = $true
    if ($script:current -eq 'v1.0.1') { $script:schema = 5; return $true }
    if ($script:schema -le 4) { $script:reported[$script:current] = $true }
    return $true
}
function Deploy([scriptblock]$Start, [scriptblock]$Stop = { $script:running = $false }) {
    try {
        Invoke-JarvisDeploy -Tag 'v1.0.1' -Root $probeRoot -Repo $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot `
            -LabelOf { 'AITOOLS' } -StopEngine $Stop -StartEngine $Start -HealthTimeout 1 | Out-Null
        return 'no failure'
    } catch { return $_.Exception.Message }
}

try {
    # 1. a migrating release that fails before core_start: the DB is restored, and the old one reports in
    Reset
    $msg = Deploy $script:migratingStart
    Check ($script:calls -contains 'restore-db') "the pre-deploy database is restored ($($script:calls -join ','))"
    Check ($script:schema -eq 4 -and $script:current -eq 'v1.0.0') "back on v1.0.0 with schema 4 (now $($script:current), $($script:schema))"
    Check ($msg -like 'DEPLOY FAILED (D9 start): REFUSED: the core did not start release v1.0.1*; rolled back to v1.0.0, the database was put back from the pre-deploy copy, and it reported in') "the message says what really happened ($msg)"
    Check ([array]::IndexOf($script:calls, 'restore-db') -lt [array]::LastIndexOf($script:calls, 'switch')) 'the database is restored before switching back'
    Check ($script:calls -contains 'mark-failed') 'the failed release is recorded'

    # 2. a thrown start error takes the same path
    Reset
    $script:n = 0
    $throwing = { $script:n++; if ($script:n -eq 1) { throw 'fake task start failed' }; & $script:migratingStart }
    $msg = Deploy $throwing
    Check ($msg -like 'DEPLOY FAILED (D9 start): the start of v1.0.1 failed: fake task start failed; rolled back to v1.0.0, and it reported in') "a thrown start is recovered ($msg)"
    Check ($script:current -eq 'v1.0.0' -and $script:calls -contains 'mark-failed') "current is v1.0.0 again ($($script:calls -join ','))"

    # 3. the switch back fails: reported as a failed recovery, never "switched back"
    Reset
    $script:sw = 0
    $script:fail = @{}
    $failSecondSwitch = {
        $script:starts++; $script:running = $true
        if ($script:current -eq 'v1.0.1') { $script:schema = 5; $script:fail['switch'] = 'REFUSED: could not point current at v1.0.0' }
        return $true
    }
    $msg = Deploy $failSecondSwitch
    Check ($msg -like '*recovery FAILED: could not switch back to v1.0.0 (REFUSED: could not point current at v1.0.0); Jarvis is stopped and current is v1.0.1*') "a failed switch back is reported ($msg)"
    Check ($msg -notlike '*switched back to*' -and $msg -notlike '*rolled back*') 'it never claims a switch back'
    Check (-not $script:running) 'Jarvis was stopped'

    # 4. the recovery start fails: reported truthfully
    Reset
    $deadOld = { $script:starts++; $script:running = $true; if ($script:current -eq 'v1.0.1') { $script:schema = 5 }; return $true }
    $msg = Deploy $deadOld
    Check ($msg -like '*recovery FAILED: switched back to v1.0.0, the database was put back from the pre-deploy copy, but it did not start (REFUSED: the core did not start release v1.0.0*') "a failed recovery start is reported ($msg)"
    Reset
    $script:k = 0
    $throwOld = { $script:k++; if ($script:k -eq 1) { $script:schema = 5; return $true }; throw 'the task scheduler said no' }
    $msg = Deploy $throwOld
    Check ($msg -like '*recovery FAILED: switched back to v1.0.0, the database was put back*but it did not start (the start of v1.0.0 failed: the task scheduler said no)*') "a thrown recovery start is reported ($msg)"

    # 5. the database restore fails: nothing is switched, and it says so
    Reset
    $script:fail = @{}
    $restoreFails = { $script:starts++; $script:schema = 5; $script:fail['restore-db'] = 'REFUSED: the failed database files are still in place'; return $true }
    $msg = Deploy $restoreFails
    Check ($msg -like '*recovery FAILED: the database could not be put back (REFUSED: the failed database files are still in place); Jarvis is stopped and current is v1.0.1*') "a failed restore is reported ($msg)"
    Check ($script:current -eq 'v1.0.1') 'and nothing was switched onto a database it cannot open'

    # 6. the stop throws: recovery stops there and says so
    Reset
    $msg = Deploy $script:migratingStart { if ($script:starts -ge 1) { throw 'the task did not stop within 60 s' } }
    Check ($msg -like '*recovery FAILED: Jarvis could not be stopped (the task did not stop within 60 s); current is v1.0.1*') "a failed stop is reported ($msg)"

    # 7. a first deploy that fails: no earlier release, said plainly
    Reset ''
    $msg = Deploy { $true }
    Check ($msg -like '*there is no earlier release to go back to; Jarvis is stopped and current is v1.0.1*') "first deploy failure ($msg)"

    # S4B-02: a switch that changed current and then failed is reported with the REAL current
    Reset
    $script:failAfter['switch'] = 'REFUSED: OSError (disk full); putting current back failed (x); current is v1.0.1'
    $msg = Deploy { $true }
    Check ($msg -like 'DEPLOY FAILED (D8 switch): REFUSED: OSError (disk full)*; Jarvis is stopped and current is v1.0.1') "a D8 switch that moved current reports where it points ($msg)"
    Reset
    $script:n = 0
    $switchBackMoves = {
        $script:starts++; $script:running = $true
        if ($script:current -eq 'v1.0.1') { $script:failAfter['switch'] = 'REFUSED: history could not be written; putting current back failed (x); current is v1.0.0' }
        return $true
    }
    $msg = Deploy $switchBackMoves
    Check ($msg -like '*recovery FAILED: could not switch back to v1.0.0 (REFUSED: history could not be written*); Jarvis is stopped and current is v1.0.0') "a failed switch back that did move current says so ($msg)"
    Check ($msg -notlike '*current is v1.0.1*') 'it never repeats an assumed current'
    Reset
    $msg = Deploy $script:migratingStart { if ($script:starts -ge 1) { $script:fail['current'] = 'FAILED: OSError'; throw 'stop failed' } }
    Check ($msg -like '*recovery FAILED: Jarvis could not be stopped (stop failed); current is unknown (FAILED: OSError)*') "an unreadable current is reported as unknown ($msg)"

    # 8. rollback by hand: checked, and a failure says where it left things
    Reset 'v1.0.1'
    $script:schema = 5
    $rb = $null
    try { $rb = Invoke-JarvisRollback -Root $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine $script:migratingStart -HealthTimeout 1 }
    catch { $rb = $_.Exception.Message }
    Check ($rb.From -eq 'v1.0.1' -and $rb.To -eq 'v1.0.0' -and $rb.Database -eq 'restored' -and $rb.Started) "a rollback restores, switches and starts ($($rb.From) -> $($rb.To), $($rb.Database), $($rb.Started))"
    $line = Format-JarvisRollbackResult $rb
    Check ($line -ceq 'ROLLED BACK from v1.0.1 to v1.0.0 (started: True; database: restored)') "the report says the data path ran ($line)"
    Reset 'v1.0.1'
    $script:schema = 5
    $script:fail['switch'] = 'REFUSED: could not point current'
    $rb = $null
    try { Invoke-JarvisRollback -Root $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine { $true } -HealthTimeout 1 }
    catch { $rb = $_.Exception.Message }
    Check ($rb -eq 'ROLLBACK FAILED (R2 switch): REFUSED: could not point current; Jarvis is stopped and current is v1.0.1') "a failed rollback switch says where things are ($rb)"
    # S4B-02, the audit's case: the rollback's switch moved current to v1.0.0, then was refused
    Reset 'v1.0.1'
    $script:failAfter['switch'] = 'REFUSED: releases is not a safe place to write (redirected); putting current back failed (x); current is v1.0.0'
    $rb = $null
    try { Invoke-JarvisRollback -Root $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine { $true } -HealthTimeout 1 }
    catch { $rb = $_.Exception.Message }
    Check ($rb -like 'ROLLBACK FAILED (R2 switch): *; Jarvis is stopped and current is v1.0.0') "a manual rollback reports the real current ($rb)"
    Check ($rb -notlike '*current is still*' -and $rb -notlike '*current is v1.0.1*') 'not the release it assumed'
    Reset 'v1.0.1'
    $script:fail['previous'] = 'REFUSED: there is no earlier release that still matches its manifest'
    $rb = $null
    try { Invoke-JarvisRollback -Root $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine { $true } -HealthTimeout 1 }
    catch { $rb = $_.Exception.Message }
    Check ($rb -eq 'ROLLBACK FAILED (R1 previous): REFUSED: there is no earlier release that still matches its manifest; nothing was changed (current is v1.0.1)') "no previous release: nothing changed, current read back ($rb)"
    Reset 'v1.0.1'
    $rb = $null
    try { Invoke-JarvisRollback -Root $probeRoot -Python $PSHOME -ReleaseTool $PSHOME -TestRoot -ExpectedCurrent 'v1.0.1' -ExpectedTarget 'v1.0.0' -StopEngine {} -StartEngine { $true } -HealthTimeout 1 }
    catch { $rb = $_.Exception.Message }
    Check ($rb -like 'ROLLBACK FAILED (R4 start): REFUSED: the core did not start release v1.0.0*; current is v1.0.0 and Jarvis is not confirmed running') "a rollback whose start fails says so ($rb)"
} catch {
    Check $false "the script stopped early: $($_.Exception.Message)"
} finally {
    $resolved = [System.IO.Path]::GetFullPath($probeRoot)
    if ((Split-Path -Leaf $resolved) -like 'jx-deploy-rec-*') { [System.IO.Directory]::Delete($resolved, $true) }
}

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
