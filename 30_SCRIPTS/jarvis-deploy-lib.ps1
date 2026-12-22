<#
  Functions for deploy-jarvis.ps1 and rollback-jarvis.ps1 (STEP4_DESIGN section 7). Dot-source
  only; defining these functions does nothing. Works in Windows PowerShell 5.1 and PowerShell 7.

  Fail-fast like Phase 0 U4: every step checks its own result before the next one starts, and the
  first failure throws "DEPLOY FAILED (<step>): <why>" (or "ROLLBACK FAILED (...)"), so nothing
  later runs. Native commands are checked through $LASTEXITCODE on the very next line. The
  preference stays at Continue (under 5.1, Stop turns a test run's normal stderr into an error).

  The real root is C:\Jarvis. -TestRoot (tests only) allows a disposable jx-* folder in %TEMP%
  instead. Containment (audit S4-01): that text check is only the first gate. Before anything is
  created the root passes the release tool's guard (the runtime data-root guard: resolved path, no
  link or junction on any component, a known volume that is not AITOOLS), every folder is made
  through the tool's guarded mkdir, and the tool checks each destination again itself. The repo is only read. The engine is stopped and started only through the
  -StopEngine / -StartEngine script blocks the caller passes.
#>

$script:JarvisRealRoot = 'C:\Jarvis'

function Stop-JarvisStep([string]$What, [string]$Step, [string]$Why) {
    throw ("{0} FAILED ({1}): {2}" -f $What, $Step, $Why)
}

function Invoke-JarvisPy {
    param([string]$Python, [string[]]$Arguments)
    $out = & $Python -I -B @Arguments 2>&1
    $rc = $LASTEXITCODE
    $lines = @($out | ForEach-Object { if ($_ -is [System.Management.Automation.ErrorRecord]) { $_.Exception.Message } else { "$_" } })
    $last = ''
    if ($lines.Count -gt 0) { $last = $lines[$lines.Count - 1] }
    return [pscustomobject]@{ Code = $rc; Lines = $lines; Last = $last }
}

function Read-JarvisUnittestSummary {
    <# A test's stdout may be merged between unittest's Ran and terminal OK lines. #>
    param([string[]]$Lines)
    $text = @($Lines | ForEach-Object { "$($_)".Trim() } | Where-Object { $_ })
    $runs = @($text | Where-Object { $_ -match '^Ran \d+ tests? in ' })
    if ($runs.Count -ne 1) { return $null }
    $index = [array]::IndexOf($text, $runs[0])
    if ($index + 1 -ge $text.Count) { return $null }
    $statuses = @($text[($index + 1)..($text.Count - 1)] | Where-Object { $_ -match '^(OK( \(.+\))?|FAILED \(.+\))$' })
    if ($statuses.Count -ne 1 -or $statuses[0] -notmatch '^OK( \(.+\))?$') { return $null }
    $skipped = 0
    if ($statuses[0] -match 'skipped=(\d+)') { $skipped = [int]$Matches[1] }
    return [pscustomobject]@{ Total = [int]([regex]::Match($runs[0], '^Ran (\d+)').Groups[1].Value); Skipped = $skipped }
}

function Get-JarvisCurrentText {
    <# Audit S4B-02: the release C:\Jarvis\current really points at NOW, read back through the release
       tool for a failure report (never assumed): the tag, 'none', or 'unknown (<why>)'. Never throws. #>
    param([string]$Python, [string]$ReleaseTool, [string]$Root)
    try { $c = Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root) } catch { return "unknown ($($_.Exception.Message))" }
    if ($c.Code -ne 0) { return "unknown ($($c.Last))" }
    if (-not $c.Last) { return 'none' }
    return $c.Last
}

function Test-JarvisDeployRoot {
    param([string]$Root, [switch]$TestRoot)
    if ([string]::IsNullOrWhiteSpace($Root)) { return 'no root given' }
    $full = [System.IO.Path]::GetFullPath($Root).TrimEnd('\')
    if ($TestRoot) {
        $temp = [System.IO.Path]::GetFullPath($env:TEMP).TrimEnd('\')
        $leaf = Split-Path -Leaf $full
        if ((Split-Path -Parent $full) -ne $temp -or -not $leaf.StartsWith('jx-')) { return "a test root must be a jx-* folder directly in $temp" }
        return ''
    }
    if ($full -ne $script:JarvisRealRoot) { return "the deploy root must be exactly $($script:JarvisRealRoot)" }
    return ''
}

function Get-JarvisDriveLabel([string]$Path) {
    $letter = ([System.IO.Path]::GetFullPath($Path)).Substring(0, 1)
    try { return (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { return $null }
}

function Test-JarvisGuard {
    <# '' if -Path (default -Root) passes the release tool's containment guard, else the refusal. #>
    param([string]$Python, [string]$ReleaseTool, [string]$Root, [string]$Path)
    $a = @($ReleaseTool, 'guard', '--root', $Root)
    if ($Path) { $a += @('--path', $Path) }
    $g = Invoke-JarvisPy $Python $a
    if ($g.Code -ne 0 -or $g.Last -notlike 'SAFE *') {
        if ($g.Last) { return $g.Last }
        return 'the containment guard gave no answer'
    }
    return ''
}

function New-JarvisFolder {
    <# Make -Path under -Root through the release tool's guarded mkdir; throws "<What> FAILED (<Step>)". #>
    param([string]$Python, [string]$ReleaseTool, [string]$Root, [string]$Path, [string]$What, [string]$Step)
    $m = Invoke-JarvisPy $Python @($ReleaseTool, 'mkdir', '--root', $Root, '--path', $Path)
    if ($m.Code -ne 0 -or $m.Last -notlike 'MADE *') { Stop-JarvisStep $What $Step $m.Last }
}

function Invoke-JarvisReleaseTests {
    <# U4.1: the release's own suite, with a throwaway JARVIS_HOME and the live tests off. #>
    param([string]$Python, [string]$ReleaseDir, [int]$Expected, [string]$Scratch, [string]$ReleaseTool, [string]$Root)
    if (-not ($Expected -ge 1)) { Stop-JarvisStep 'DEPLOY' 'D4 tests' 'the release has no test count' }
    New-JarvisFolder -Python $Python -ReleaseTool $ReleaseTool -Root $Root -Path $Scratch -What 'DEPLOY' -Step 'D4 tests'
    $savedLive = $env:JARVIS_GUI_LIVE; $savedHome = $env:JARVIS_HOME
    if (Test-Path Env:JARVIS_GUI_LIVE) { Remove-Item Env:JARVIS_GUI_LIVE -ErrorAction Stop }
    $env:JARVIS_HOME = $Scratch
    Push-Location -LiteralPath $Scratch
    try {
        $r = Invoke-JarvisPy $Python @('-m', 'unittest', 'discover', '-s', "$ReleaseDir\40_TESTS", '-t', "$ReleaseDir\40_TESTS", '-v')
    } finally {
        Pop-Location
        if ($null -ne $savedLive) { $env:JARVIS_GUI_LIVE = $savedLive }
        if ($null -ne $savedHome) { $env:JARVIS_HOME = $savedHome } else { Remove-Item Env:JARVIS_HOME -ErrorAction SilentlyContinue }
    }
    Set-Content -LiteralPath (Join-Path $Scratch 'release_tests.txt') -Value $r.Lines -Encoding UTF8 -ErrorAction Stop
    if ($r.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D4 tests' "the release's tests exited $($r.Code); output in $Scratch\release_tests.txt" }
    $summary = Read-JarvisUnittestSummary -Lines $r.Lines
    if ($null -eq $summary) { Stop-JarvisStep 'DEPLOY' 'D4 tests' 'no complete OK unittest summary' }
    $n = $summary.Total
    if ($n -ne $Expected) { Stop-JarvisStep 'DEPLOY' 'D4 tests' "ran $n tests, the release says $Expected" }
    return $n
}

function Invoke-JarvisFocusedReleaseTests {
    param([string]$Python, [string]$ReleaseDir, [string[]]$Tests, [string]$Scratch,
          [string]$ReleaseTool, [string]$Root, [ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass)
    $minimum = if ($ReleaseClass -eq 'Rapid') { 1 } else { 2 }
    $unique = @($Tests | Sort-Object -Unique)
    if ($unique.Count -lt $minimum) { Stop-JarvisStep 'DEPLOY' 'focused tests' "$ReleaseClass requires at least $minimum distinct test modules" }
    foreach ($test in $unique) {
        if ($test -notmatch '^test_[A-Za-z0-9_]+\.py$') { Stop-JarvisStep 'DEPLOY' 'focused tests' "invalid focused test selector: $test" }
    }
    New-JarvisFolder -Python $Python -ReleaseTool $ReleaseTool -Root $Root -Path $Scratch -What 'DEPLOY' -Step 'focused tests'
    $savedLive = $env:JARVIS_GUI_LIVE; $savedHome = $env:JARVIS_HOME
    if (Test-Path Env:JARVIS_GUI_LIVE) { Remove-Item Env:JARVIS_GUI_LIVE -ErrorAction Stop }
    $env:JARVIS_HOME = $Scratch
    $all = New-Object System.Collections.ArrayList
    Push-Location -LiteralPath $Scratch
    try {
        foreach ($test in $unique) {
            $null = $all.Add("FOCUSED TEST: $test")
            $r = Invoke-JarvisPy $Python @('-m','unittest','discover','-s',"$ReleaseDir\40_TESTS",'-t',"$ReleaseDir\40_TESTS",'-p',$test,'-v')
            foreach ($line in $r.Lines) { $null = $all.Add($line) }
            if ($r.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'focused tests' "$test exited $($r.Code); output in $Scratch\focused_tests.txt" }
            $summary = Read-JarvisUnittestSummary -Lines $r.Lines
            if ($null -eq $summary) { Stop-JarvisStep 'DEPLOY' 'focused tests' "$test did not end with a complete OK summary" }
            if ($summary.Total -le $summary.Skipped) { Stop-JarvisStep 'DEPLOY' 'focused tests' "$test ran no non-skipped test; no focused pass is counted" }
        }
    } finally {
        Pop-Location
        if ($null -ne $savedLive) { $env:JARVIS_GUI_LIVE = $savedLive }
        if ($null -ne $savedHome) { $env:JARVIS_HOME = $savedHome } else { Remove-Item Env:JARVIS_HOME -ErrorAction SilentlyContinue }
        Set-Content -LiteralPath (Join-Path $Scratch 'focused_tests.txt') -Value $all -Encoding UTF8 -ErrorAction Stop
    }
    return $unique
}

function Invoke-JarvisDeploy {
    param(
        [string]$Tag, [string]$Root, [string]$Repo, [string]$Python, [string]$ReleaseTool,
        [scriptblock]$StopEngine, [scriptblock]$StartEngine, [switch]$RemoteCheck, [int]$HealthTimeout = 60,
        [switch]$TestRoot, [switch]$ExpeditedLocalInstall, [string]$AuthorizationRecord,
        [ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass = 'Full', [string]$ReleaseJustification = '',
        [string[]]$FocusedTests = @(), [switch]$MajorRelease, [switch]$PublicRelease, [switch]$UnexplainedCrossComponentBehavior,
        [switch]$ScopedFullDeferral, [string]$FrozenCommit = '',
        [scriptblock]$LabelOf = { param($p) Get-JarvisDriveLabel $p }, [string]$NeedLabel = 'AITOOLS'
    )
    $effectiveClass = 'Full'
    # D0 inputs
    if ($Tag -notmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') { Stop-JarvisStep 'DEPLOY' 'D0 inputs' "the tag must look like v1.2.3" }
    $why = Test-JarvisDeployRoot -Root $Root -TestRoot:$TestRoot
    if ($why) { Stop-JarvisStep 'DEPLOY' 'D0 inputs' $why }
    foreach ($p in $Python, $ReleaseTool, $Repo) {
        if (-not (Test-Path -LiteralPath $p)) { Stop-JarvisStep 'DEPLOY' 'D0 inputs' "missing $p" }
    }
    $why = Test-JarvisGuard -Python $Python -ReleaseTool $ReleaseTool -Root $Root
    if ($why) { Stop-JarvisStep 'DEPLOY' 'D0 inputs' $why }
    $label = & $LabelOf $Repo
    if ($label -cne $NeedLabel) { Stop-JarvisStep 'DEPLOY' 'D0 inputs' "the repo is not on the $NeedLabel drive (label '$label')" }
    $releases = Join-Path $Root 'releases'
    if (Test-Path -LiteralPath (Join-Path $releases $Tag)) { Stop-JarvisStep 'DEPLOY' 'D0 inputs' "releases\$Tag already exists (never overwritten)" }
    if ($ExpeditedLocalInstall) {
        $current = Invoke-JarvisPy $Python @($ReleaseTool,'current','--root',$Root)
        if ($current.Code -ne 0 -or -not $current.Last) { Stop-JarvisStep 'DEPLOY' 'D0 rollback readiness' 'a current rollback release is not available; require Full' }
        $rollback = Join-Path $Root ("releases\{0}" -f $current.Last)
        $verified = Invoke-JarvisPy $Python @($ReleaseTool,'verify','--dir',$rollback)
        if ($verified.Code -ne 0 -or $verified.Last -ne 'VERIFIED') { Stop-JarvisStep 'DEPLOY' 'D0 rollback readiness' "current rollback target $($current.Last) does not verify" }
        $db = Join-Path $Root 'home\data\jarvis.db'
        $integrity = Invoke-JarvisPy $Python @($ReleaseTool,'schema','--file',$db)
        if ($integrity.Code -ne 0 -or $integrity.Last -notmatch '^ok \d+$') { Stop-JarvisStep 'DEPLOY' 'D0 backup readiness' 'the current database does not pass read-only integrity/schema checks' }
    }
    # Normal release qualification remains the default and is unchanged. The explicit local path
    # stages only the committed HEAD and records deferred qualification facts in RELEASE.json.
    if ($ExpeditedLocalInstall) {
        if (-not $AuthorizationRecord -or $AuthorizationRecord.Length -gt 500) {
            Stop-JarvisStep 'DEPLOY' 'D1 expedited authorization' 'a bounded CJ authorization record is required'
        }
        $commit = (& git -C $Repo rev-parse HEAD 2>$null).Trim()
        if ($LASTEXITCODE -ne 0 -or $commit -notmatch '^[0-9a-f]{40}$') { Stop-JarvisStep 'DEPLOY' 'D1 frozen source' 'could not read exact source commit' }
        $dirty = & git -C $Repo status --porcelain --untracked-files=no 2>$null
        if ($LASTEXITCODE -ne 0 -or $dirty) { Stop-JarvisStep 'DEPLOY' 'D1 frozen source' 'tracked source changes exist; commit tested source first' }
        $classArgs = @($ReleaseTool,'classify-local','--repo',$Repo,'--root',$Root,'--release-class',$ReleaseClass)
        $classArgs += @('--identity',$Tag)
        foreach ($test in $FocusedTests) { $classArgs += @('--focused-test',$test) }
        if ($ReleaseJustification) { $classArgs += @('--justification',$ReleaseJustification) }
        if ($MajorRelease) { $classArgs += '--major' }
        if ($PublicRelease) { $classArgs += '--public' }
        if ($UnexplainedCrossComponentBehavior) { $classArgs += '--unexplained-cross-component' }
        $classified = Invoke-JarvisPy $Python $classArgs
        if ($classified.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D1 release class' $classified.Last }
        $classInfo = $classified.Last | ConvertFrom-Json
        $effectiveClass = $classInfo.release_class
        if ($classInfo.release_class -eq 'Full' -and -not $ScopedFullDeferral) { Stop-JarvisStep 'DEPLOY' 'D1 release class' 'Full is required; use the qualified full-release path, never the expedited path' }
        if ($ScopedFullDeferral -and -not ($Tag -ceq 'v1.1.18' -and $classInfo.current -ceq 'v1.1.17' -and
                $classInfo.release_class -ceq 'Full' -and $ReleaseClass -ceq 'Full' -and
                $FrozenCommit -match '^[0-9a-f]{40}$' -and $FrozenCommit -ceq $commit -and
                $AuthorizationRecord -match 'D93')) {
            Stop-JarvisStep 'DEPLOY' 'D93 scoped exception' 'the exact frozen Full candidate, installed baseline, or D93 authorization does not match'
        }
        if ($classInfo.commit -ne $commit) { Stop-JarvisStep 'DEPLOY' 'D1 release class' 'candidate changed after classification' }
        $facts = [pscustomobject]@{ commit = $commit; tests = 0; qualified = $false }
    } else {
        # D1 qualify
        $qa = @($ReleaseTool, 'qualify', '--repo', $Repo, '--tag', $Tag)
        if ($RemoteCheck) { $qa += '--remote-check' }
        $q = Invoke-JarvisPy $Python $qa
        if ($q.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D1 qualify' $q.Last }
        $facts = $q.Last | ConvertFrom-Json
    }
    # D2-D3 stage and check every file against git, write the manifest (the tool makes releases\ guarded)
    if ($ExpeditedLocalInstall) {
        $stageArgs = @($ReleaseTool, 'stage-local', '--repo', $Repo, '--tag', $Tag, '--root', $Root,
            '--commit', $facts.commit, '--authorization', $AuthorizationRecord, '--release-class', $ReleaseClass,
            '--justification', $ReleaseJustification, '--plan-id', $classInfo.plan_id)
        if ($MajorRelease) { $stageArgs += '--major' }
        if ($PublicRelease) { $stageArgs += '--public' }
        if ($UnexplainedCrossComponentBehavior) { $stageArgs += '--unexplained-cross-component' }
        if ($ScopedFullDeferral) { $stageArgs += '--scoped-full-deferral' }
        foreach ($test in $FocusedTests) { $stageArgs += @('--focused-test', $test) }
        $s = Invoke-JarvisPy $Python $stageArgs
    } else {
        $s = Invoke-JarvisPy $Python @($ReleaseTool, 'stage', '--repo', $Repo, '--tag', $Tag, '--root', $Root)
    }
    if ($s.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D2-D3 stage' $s.Last }
    $staging = Join-Path $releases ('.staging-' + $Tag)
    # D4 remains mandatory for normal installs. CJ may explicitly defer it for a local install;
    # that disposition is embedded in RELEASE.json and the installer log.
    $stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
    if (-not $ExpeditedLocalInstall) {
        $null = Invoke-JarvisReleaseTests -Python $Python -ReleaseDir $staging -Expected ([int]$facts.tests) -Scratch (Join-Path $Root "scratch\u4-$Tag-$stamp") `
            -ReleaseTool $ReleaseTool -Root $Root
    } else {
        $null = Invoke-JarvisFocusedReleaseTests -Python $Python -ReleaseDir $staging -Tests $FocusedTests `
            -Scratch (Join-Path $Root "scratch\u4-$Tag-$stamp") -ReleaseTool $ReleaseTool -Root $Root -ReleaseClass $classInfo.release_class
    }
    # D5 promote
    $pr = Invoke-JarvisPy $Python @($ReleaseTool, 'promote', '--root', $Root, '--tag', $Tag)
    if ($pr.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D5 promote' $pr.Last }
    # D6 stop the engine
    $c = Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)
    if ($c.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D6 stop' "the current release could not be read: $($c.Last)" }
    $cur = $c.Last
    try { $null = & $StopEngine } catch {
        Stop-JarvisStep 'DEPLOY' 'D6 stop' ("{0}; current is {1}" -f $_.Exception.Message, (Get-JarvisCurrentText $Python $ReleaseTool $Root))
    }
    # D7 back up the live database (none yet on a first deploy)
    $home_ = Join-Path $Root 'home'
    $b = Invoke-JarvisPy $Python @($ReleaseTool, 'backup-db', '--home', $home_, '--to', (Join-Path $Root "backups\jarvis_$($stamp)_pre-$Tag.db"),
                                   '--root', $Root)
    if ($b.Code -ne 0) {
        Stop-JarvisStep 'DEPLOY' 'D7 backup' ("{0}; Jarvis is stopped and current is {1}" -f $b.Last, (Get-JarvisCurrentText $Python $ReleaseTool $Root))
    }
    # Keep immutable manager files matched to the pre-deploy database. A database-only
    # downgrade leaves newer version filenames that legacy agent code cannot allocate.
    if ($b.Last -like 'BACKED UP *') {
        $managerRecovery = Join-Path $PSScriptRoot 'manager-recovery.py'
        $ms = Invoke-JarvisPy $Python @($managerRecovery, 'deployment-snapshot', '--root', $Root, '--backup', $b.Last.Substring(10))
        if ($ms.Code -ne 0) { Stop-JarvisStep 'DEPLOY' 'D7 backup' "manager files could not be saved; Jarvis is stopped and current is $cur" }
    }
    # D8 switch C:\Jarvis\current in one call (the tool checks every write before changing anything,
    # and puts current back itself if a later part fails); the report reads current back (S4B-02)
    $switchArgs = @($ReleaseTool, 'switch', '--root', $Root, '--tag', $Tag)
    if ($ExpeditedLocalInstall) {
        $switchArgs += @('--release-class', $classInfo.release_class, '--justification', $ReleaseJustification,
            '--class-reason', $classInfo.release_class_reason, '--plan-id', $classInfo.plan_id)
    } else {
        $switchArgs += @('--release-class', 'Full', '--justification', 'qualified tag and existing full gates', '--class-reason', 'Full is the compatibility default for qualified installs')
    }
    $sw = Invoke-JarvisPy $Python $switchArgs
    if ($sw.Code -ne 0) {
        Stop-JarvisStep 'DEPLOY' 'D8 switch' ("{0}; Jarvis is stopped and current is {1}" -f $sw.Last, (Get-JarvisCurrentText $Python $ReleaseTool $Root))
    }
    # D9 start and check; any failure (a thrown start or no report in time) goes through ONE checked
    # recovery path (audit S4-03) and the message says what that recovery really achieved
    $start = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ $home_ -Tag $Tag `
        -StartEngine $StartEngine -HealthTimeout $HealthTimeout
    if ($start -eq 'not_installed') {
        return [pscustomobject]@{ Tag = $Tag; Previous = $cur; Backup = $b.Last; Started = $false; ReleaseClass = $effectiveClass }
    }
    if ($start) {
        $backupFile = ''
        if ($b.Last -like 'BACKED UP *') { $backupFile = $b.Last.Substring(10) }
        $rec = Invoke-JarvisRecovery -Root $Root -Python $Python -ReleaseTool $ReleaseTool -Failed $Tag -Previous $cur `
            -Backup $backupFile -StopEngine $StopEngine -StartEngine $StartEngine -HealthTimeout $HealthTimeout
        Stop-JarvisStep 'DEPLOY' 'D9 start' ("{0}; {1}" -f $start, $rec)
    }
    return [pscustomobject]@{ Tag = $Tag; Previous = $cur; Backup = $b.Last; Started = $true; ReleaseClass = $effectiveClass }
}

function Invoke-JarvisStartCheck {
    <# Start the engine and wait for core_start from -Tag. '' when it reported in, 'not_installed'
       when -StartEngine started nothing (no logon task yet), else why it failed. Never throws. #>
    param([string]$Python, [string]$ReleaseTool, [string]$Home_, [string]$Tag, [scriptblock]$StartEngine,
          [int]$HealthTimeout)
    $after = [DateTime]::UtcNow.AddSeconds(-1).ToString('yyyy-MM-ddTHH:mm:ss') + '+00:00'
    try { $started = & $StartEngine } catch { return "the start of $Tag failed: $($_.Exception.Message)" }
    if ($started -ne $true) { return 'not_installed' }
    $w = Invoke-JarvisPy $Python @($ReleaseTool, 'wait-start', '--home', $Home_, '--tag', $Tag, '--after', $after, '--timeout', "$HealthTimeout")
    if ($w.Code -ne 0) {
        if ($w.Last) { return $w.Last }
        return "$Tag did not report in"
    }
    return ''
}

function Invoke-JarvisDbRestoreIfNeeded {
    <# R3 when the live database differs from -Backup (a migration ran, or it is damaged or gone):
       '' if nothing was needed, 'restored' if restored, else 'FAILED: <why>'. Never throws. #>
    param([string]$Root, [string]$Python, [string]$ReleaseTool, [string]$Backup, [string]$Failed)
    if (-not $Backup) { return '' }
    $home_ = Join-Path $Root 'home'
    $db = Join-Path $home_ 'data\jarvis.db'
    $then = Invoke-JarvisPy $Python @($ReleaseTool, 'schema', '--file', $Backup)
    if ($then.Code -ne 0) { return "FAILED: the pre-deploy copy could not be read ($($then.Last))" }
    if (Test-Path -LiteralPath $db) {
        $now = Invoke-JarvisPy $Python @($ReleaseTool, 'schema', '--file', $db)
        if ($now.Code -eq 0 -and $now.Last -eq $then.Last) { return '' }
    }
    if (Test-Path -LiteralPath ($Backup + '.manager.zip') -PathType Leaf) {
        $managerRecovery = Join-Path $PSScriptRoot 'manager-recovery.py'
        $r = Invoke-JarvisPy $Python @($managerRecovery, 'deployment-restore', '--root', $Root, '--backup', $Backup, '--tag', $Failed)
    } else {
        # Historical database-only backups cannot safely downgrade file-backed manager state.
        if ((Test-Path -LiteralPath (Join-Path $home_ 'agents')) -or (Test-Path -LiteralPath (Join-Path $home_ 'accounts'))) {
            return 'FAILED: no matching manager-file snapshot; keep Jarvis stopped and recover a complete backup'
        }
        $r = Invoke-JarvisPy $Python @($ReleaseTool, 'restore-db', '--home', $home_, '--backup', $Backup, '--tag', $Failed,
                                       '--backups', (Join-Path $Root 'backups'), '--root', $Root)
    }
    if ($r.Code -ne 0) { return "FAILED: $($r.Last)" }
    return 'restored'
}

function Invoke-JarvisRecovery {
    <# Audit S4-03: after -Failed did not start. Record it as failed; stop; if a migration ran, put
       back the pre-deploy database the R3 way (the failed files are moved aside, never deleted);
       switch back to -Previous; start it; and VERIFY that it reports core_start. Every step's result
       is checked, and every failure reads back where current really points (S4B-02). Returns one
       plain sentence saying what actually happened; never throws. #>
    param([string]$Root, [string]$Python, [string]$ReleaseTool, [string]$Failed, [string]$Previous, [string]$Backup,
          [scriptblock]$StopEngine, [scriptblock]$StartEngine, [int]$HealthTimeout = 60)
    $note = ''
    $m = Invoke-JarvisPy $Python @($ReleaseTool, 'mark-failed', '--root', $Root, '--tag', $Failed)
    if ($m.Code -ne 0) { $note = " ($Failed could not be marked as failed: $($m.Last))" }
    try { $null = & $StopEngine } catch {
        return "recovery FAILED: Jarvis could not be stopped ($($_.Exception.Message)); current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)$note"
    }
    if (-not $Previous) {
        return "there is no earlier release to go back to; Jarvis is stopped and current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)$note"
    }
    $db = Invoke-JarvisDbRestoreIfNeeded -Root $Root -Python $Python -ReleaseTool $ReleaseTool -Backup $Backup -Failed $Failed
    if ($db -like 'FAILED*') {
        return "recovery FAILED: the database could not be put back ($($db.Substring(8))); Jarvis is stopped and current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)$note"
    }
    $sw = Invoke-JarvisPy $Python @($ReleaseTool, 'switch', '--root', $Root, '--tag', $Previous, '--operation', 'rollback')
    if ($sw.Code -ne 0) {
        return "recovery FAILED: could not switch back to $Previous ($($sw.Last)); Jarvis is stopped and current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)$note"
    }
    $dbText = ''
    if ($db -eq 'restored') { $dbText = ', the database was put back from the pre-deploy copy' }
    $s = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ (Join-Path $Root 'home') -Tag $Previous `
        -StartEngine $StartEngine -HealthTimeout $HealthTimeout
    if ($s -eq 'not_installed') { return "switched back to $Previous$dbText; nothing was started (no logon task)$note" }
    if ($s) {
        return "recovery FAILED: switched back to $Previous$dbText, but it did not start ($s); current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)$note"
    }
    return "rolled back to $Previous$dbText, and it reported in$note"
}

function Test-JarvisHistoryTemp {
    <# '' if releases\history.json.tmp is absent, else why not. A failed history write leaves it, so
       it means a problem nobody has looked at yet. Any kind of entry counts, a dangling link too
       (this lists names and follows nothing). It is left in place for diagnosis. #>
    param([string]$Root)
    $releases = Join-Path $Root 'releases'
    if (-not (Test-Path -LiteralPath $releases -PathType Container)) { return '' }
    try { $found = @([System.IO.Directory]::GetFileSystemEntries($releases, 'history.json.tmp')) }
    catch { return "the releases folder could not be listed ($($_.Exception.Message))" }
    if ($found.Count -gt 0) { return 'releases\history.json.tmp is left from an earlier failed write' }
    return ''
}

function Invoke-JarvisRollback {
    <# CJ's rollback. Every step is checked; a failure says where it left things: which release is
       current (read back from the junction, never assumed: S4B-02) and whether Jarvis runs.
       v1.1.8 item 9: the caller names the release it expects to leave and the one it expects to
       reach. The tags read here are the ones compared and the ones used, and any difference, or an
       unrepaired history temp file, refuses before the engine is stopped. #>
    param([string]$Root, [string]$Python, [string]$ReleaseTool, [string]$ExpectedCurrent, [string]$ExpectedTarget,
          [scriptblock]$StopEngine, [scriptblock]$StartEngine, [int]$HealthTimeout = 60, [switch]$TestRoot)
    $why = Test-JarvisDeployRoot -Root $Root -TestRoot:$TestRoot
    if ($why) { Stop-JarvisStep 'ROLLBACK' 'R0 inputs' $why }
    $why = Test-JarvisGuard -Python $Python -ReleaseTool $ReleaseTool -Root $Root
    if ($why) { Stop-JarvisStep 'ROLLBACK' 'R0 inputs' $why }
    if ($ExpectedCurrent -cnotmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$' -or $ExpectedTarget -cnotmatch '^v\d{1,4}\.\d{1,4}\.\d{1,4}$') {
        Stop-JarvisStep 'ROLLBACK' 'R0 inputs' '-ExpectedCurrent and -ExpectedTarget are both required and must look like v1.2.3; nothing was changed'
    }
    $c = Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)
    if ($c.Code -ne 0) { Stop-JarvisStep 'ROLLBACK' 'R0 inputs' "the current release could not be read: $($c.Last)" }
    $cur = $c.Last
    if (-not $cur) { Stop-JarvisStep 'ROLLBACK' 'R0 inputs' 'no current release' }
    if ($cur -cne $ExpectedCurrent) { Stop-JarvisStep 'ROLLBACK' 'R0 expected' "current is $cur, not the expected $ExpectedCurrent; nothing was changed" }
    $p = Invoke-JarvisPy $Python @($ReleaseTool, 'previous', '--root', $Root)
    if ($p.Code -ne 0) { Stop-JarvisStep 'ROLLBACK' 'R1 previous' "$($p.Last); nothing was changed (current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root))" }
    $prev = $p.Last
    if ($prev -cne $ExpectedTarget) { Stop-JarvisStep 'ROLLBACK' 'R1 expected' "the target is $prev, not the expected $ExpectedTarget; nothing was changed (current is $cur)" }
    $why = Test-JarvisHistoryTemp -Root $Root
    if ($why) { Stop-JarvisStep 'ROLLBACK' 'R1 history' "$why; nothing was changed (current is $cur)" }
    try { $null = & $StopEngine } catch {
        Stop-JarvisStep 'ROLLBACK' 'R1 stop' "$($_.Exception.Message); nothing was changed (current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root))"
    }
    # R3: if the failed release changed the database, restore its pre-deploy backup
    $backup = Get-ChildItem -LiteralPath (Join-Path $Root 'backups') -Filter "jarvis_*_pre-$cur.db" -ErrorAction SilentlyContinue |
        Sort-Object Name | Select-Object -Last 1
    $bfile = ''
    if ($backup) { $bfile = $backup.FullName }
    $db = Invoke-JarvisDbRestoreIfNeeded -Root $Root -Python $Python -ReleaseTool $ReleaseTool -Backup $bfile -Failed $cur
    if ($db -like 'FAILED*') {
        Stop-JarvisStep 'ROLLBACK' 'R3 database' "$($db.Substring(8)); Jarvis is stopped and current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)"
    }
    $sw = Invoke-JarvisPy $Python @($ReleaseTool, 'switch', '--root', $Root, '--tag', $prev, '--operation', 'rollback')
    if ($sw.Code -ne 0) {
        Stop-JarvisStep 'ROLLBACK' 'R2 switch' "$($sw.Last); Jarvis is stopped and current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root)"
    }
    $s = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ (Join-Path $Root 'home') -Tag $prev `
        -StartEngine $StartEngine -HealthTimeout $HealthTimeout
    if ($s -and $s -ne 'not_installed') {
        Stop-JarvisStep 'ROLLBACK' 'R4 start' "$s; current is $(Get-JarvisCurrentText $Python $ReleaseTool $Root) and Jarvis is not confirmed running"
    }
    return [pscustomobject]@{ From = $cur; To = $prev; Started = ($s -eq ''); Database = $db }
}

function Format-JarvisRollbackResult {
    <# The one line a finished rollback reports, naming the data path that really ran. #>
    param($Result)
    $database = 'unchanged'
    if ($Result.Database) { $database = "$($Result.Database)" }
    return ("ROLLED BACK from {0} to {1} (started: {2}; database: {3})" -f $Result.From, $Result.To, $Result.Started, $database)
}

function Stop-JarvisEngineTask {
    <# The real -StopEngine: stop the logon task if it is installed and wait (60 s) until it is not running.
       D176: a running Jarvis is first asked to end cleanly (at most 60 s, never throws); the task is then
       stopped whatever came of that. #>
    param([string]$Name = 'JarvisEngine', [int]$AskSeconds = 60, [int]$StopSeconds = 60)
    $t = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
    if (-not $t) { return }
    try {
        . (Join-Path $PSScriptRoot 'jarvis-stop-lib.ps1')  # here: loading this library itself runs nothing (test_deploy_ps)
        Request-JarvisGracefulStop -Name $Name -LimitSeconds $AskSeconds
    } catch { Write-Host "Jarvis could not be asked to stop by itself ($($_.Exception.Message)). Its task is stopped the usual way now. Emails held for your trusted list were NOT refused: one could still be sent after the next start." }
    try { Stop-ScheduledTask -TaskName $Name -ErrorAction Stop } catch {
        # Jarvis ended by itself, so there may be nothing left to stop; a task still running is a real failure
        if ((Get-ScheduledTask -TaskName $Name).State -eq 'Running') { throw }
        Write-Host "The $Name task was already stopped ($($_.Exception.Message))."
    }
    $end = (Get-Date).AddSeconds($StopSeconds)
    while ((Get-ScheduledTask -TaskName $Name).State -eq 'Running') {
        if ((Get-Date) -gt $end) { Stop-JarvisStep 'DEPLOY' 'D6 stop' "the $Name task did not stop within $StopSeconds s" }
        Start-Sleep -Milliseconds 500
    }
}

function Start-JarvisEngineTask {
    <# The real -StartEngine: start the logon task if it is installed; $false if it is not. #>
    param([string]$Name = 'JarvisEngine')
    $t = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
    if (-not $t) {
        Write-Host "The $Name task is not installed yet, so nothing was started (run install-jarvis-task.ps1)."
        return $false
    }
    Start-ScheduledTask -TaskName $Name -ErrorAction Stop
    return $true
}
