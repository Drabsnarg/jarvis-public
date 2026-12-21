<#
  P-08 D8 branch gate. READ-ONLY. Used by 10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md section 3.1.

  It answers one question: is this exactly the D8 state P-08's branch covers? A failed v1.1.8 Apply
  stopped at D8 with `current` left on v1.1.8, the engine stopped, v1.1.8 never started, the history
  intact, and the attempt's backup pair complete. Any other answer is a STOP. It starts, stops,
  writes, repairs and deletes nothing. It does not decide anything: CJ does.

  The caller reads the scheduled task and the listeners and passes them in, so this script takes
  every other fact from the files it is pointed at, and the P-08 drill runs the same file against a
  disposable root.

  powershell -NoProfile -ExecutionPolicy Bypass -File P08_D8_GATE.ps1 -Root C:\Jarvis -Tool <jarvis_release.py>
      -Post <P03_POST_CHECKS.py> -ApplyOutput <saved Apply output> -TaskState <state> -Listeners <a,b or none>

  Prints one line per row, starting PASS or STOP, then `D8 GATE PASSED` (exit 0) or `D8 GATE STOPPED`
  (exit 1). A gate that could not finish also stops, with exit 1.

  In Windows PowerShell 5.1 it imports the native Utility module by full path before anything else, so
  Get-FileHash does not depend on the inherited PSModulePath. If that import fails, the gate stops.
#>
param(
    [string]$Root = 'C:\Jarvis',
    [Parameter(Mandatory = $true)][string]$Tool,
    [Parameter(Mandatory = $true)][string]$Post,
    [Parameter(Mandatory = $true)][string]$ApplyOutput,
    [Parameter(Mandatory = $true)][string]$TaskState,
    [Parameter(Mandatory = $true)][string]$Listeners,
    [string]$Python = 'python',
    [string]$Failed = 'v1.1.8',
    [string]$Target = 'v1.1.7',
    [string]$AfterPrevious = 'v1.1.6',
    [string]$TargetManifest = '2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9'
)
$ErrorActionPreference = 'Stop'
$script:stops = 0

function Row([bool]$Ok, [string]$Name, [string]$Detail) {
    if ($Ok) { Write-Output "PASS ${Name}: $Detail" } else { $script:stops++; Write-Output "STOP ${Name}: $Detail" }
}
function Tool([string[]]$ToolArgs) {
    # One tool call: its exit code and last line. Never throws on a refusal.
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $lines = @(& $Python -I -B $Tool @ToolArgs 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previous }
    $last = ''
    if ($lines.Count -gt 0) { $last = $lines[-1].Trim() }
    return [pscustomobject]@{ Code = $code; Last = $last }
}

try {
    # Audit C1: with PowerShell 7's module folders first in an inherited PSModulePath, 5.1 resolves Utility by
    # name to PowerShell 7's manifest, so Get-FileHash is not found. A full path takes 5.1's own. 7 needs nothing.
    if ($PSVersionTable.PSEdition -cne 'Core') {
        Import-Module (Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1') -ErrorAction Stop
    }
    $releases = Join-Path $Root 'releases'
    $backups = Join-Path $Root 'backups'
    $data = Join-Path $Root 'home\data'
    $escapedFailed = [regex]::Escape($Failed)

    # 1. The saved evidence: exactly this failure, and nothing later than it.
    $text = @()
    if (Test-Path -LiteralPath $ApplyOutput -PathType Leaf) { $text = @(Get-Content -LiteralPath $ApplyOutput) }
    $d8 = @($text | Where-Object { $_ -cmatch 'DEPLOY FAILED \(D8 switch\)' })
    $other = @($text | Where-Object { $_ -cmatch 'DEPLOY FAILED \((?!D8 switch\))' })
    $no = @($text | Where-Object { $_ -cmatch '^INSTALLED: NO\s*$' })
    $yes = @($text | Where-Object { $_ -cmatch '^INSTALLED: YES\s*$' })
    Row ($d8.Count -eq 1 -and $other.Count -eq 0 -and $no.Count -eq 1 -and $yes.Count -eq 0) 'saved evidence' "D8 lines $($d8.Count), other deploy failures $($other.Count), INSTALLED: NO lines $($no.Count), INSTALLED: YES lines $($yes.Count)"
    $why = ''
    if ($d8.Count -eq 1) { $why = $d8[0] }
    $stuck = ($why -cmatch "putting current back (failed|did not hold).*current is $escapedFailed") -and ($why -cnotmatch 'current was put back')
    Row $stuck 'failure kind' $why

    # 2. Current identity. Unknown or anything else is outside the branch.
    $c = Tool @('current', '--root', $Root)
    Row ($c.Code -eq 0 -and $c.Last -ceq $Failed) 'current' "exit $($c.Code), '$($c.Last)'"
    $v = Tool @('verify', '--dir', (Join-Path $Root 'current'))
    Row ($v.Code -eq 0 -and $v.Last -ceq 'VERIFIED') 'current verifies' "exit $($v.Code), '$($v.Last)'"

    # 3. Target identity.
    $p = Tool @('previous', '--root', $Root)
    Row ($p.Code -eq 0 -and $p.Last -ceq $Target) 'target' "exit $($p.Code), '$($p.Last)'"
    $tDir = Join-Path $releases $Target
    $v = Tool @('verify', '--dir', $tDir)
    Row ($v.Code -eq 0 -and $v.Last -ceq 'VERIFIED') 'target verifies' "exit $($v.Code), '$($v.Last)'"
    $hash = ''
    if (Test-Path -LiteralPath (Join-Path $tDir 'MANIFEST.json') -PathType Leaf) {
        $hash = (Get-FileHash -LiteralPath (Join-Path $tDir 'MANIFEST.json') -Algorithm SHA256).Hash.ToLowerInvariant()
    }
    Row ($hash -ceq $TargetManifest) 'target manifest' $hash

    # 4 and 5. Nothing is running: the task is stopped and nothing survived it.
    Row ($TaskState -ceq 'Ready') 'task' "state '$TaskState'"
    Row ($Listeners -ceq 'none') 'listeners' "'$Listeners'"

    # 6. History: readable, in the expected order, and no leftover.
    $tmp = @([System.IO.Directory]::GetFileSystemEntries($releases, 'history.json.tmp'))
    Row ($tmp.Count -eq 0) 'no history leftover' "$($tmp.Count) entries"
    $hist = $null
    # Assigned first: in PowerShell 5.1 a piped JSON array arrives as ONE object, so @(... | ConvertFrom-Json) would
    # hold a single row. The P-08 drill caught this.
    try { $parsed = Get-Content -LiteralPath (Join-Path $releases 'history.json') -Raw | ConvertFrom-Json; $hist = @($parsed) } catch { $hist = $null }
    if ($null -eq $hist -or $hist.Count -eq 0) {
        Row $false 'history intact' 'history.json is missing, empty or unreadable'
    } else {
        $bad = @($hist | Where-Object { -not $_.tag })
        $last = $hist[-1]
        $lastEvent = "$($last.event)"
        $failedRows = @($hist | Where-Object { "$($_.tag)" -ceq $Failed })
        $targetFailed = @($hist | Where-Object { "$($_.tag)" -ceq $Target -and "$($_.event)" -ceq 'failed_start' })
        $ok = ($bad.Count -eq 0) -and ("$($last.tag)" -ceq $Target) -and ($lastEvent -ceq 'switch' -or -not $lastEvent) -and ($failedRows.Count -eq 0) -and ($targetFailed.Count -eq 0)
        Row $ok 'history intact' "rows $($hist.Count), last '$($last.tag)' '$lastEvent', $Failed rows $($failedRows.Count), $Target failed rows $($targetFailed.Count)"

        # 7. What `previous` will print afterwards: the same walk the tool makes, with the target as current.
        $failedTags = @($hist | Where-Object { "$($_.event)" -ceq 'failed_start' } | ForEach-Object { "$($_.tag)" })
        $after = ''
        for ($i = $hist.Count - 1; $i -ge 0 -and -not $after; $i--) {
            $tag = "$($hist[$i].tag)"; $event = "$($hist[$i].event)"
            if ($tag -ceq $Target -or $failedTags -ccontains $tag -or ($event -and $event -cne 'switch')) { continue }
            $dir = Join-Path $releases $tag
            if (-not (Test-Path -LiteralPath $dir -PathType Container)) { continue }
            if ((Tool @('verify', '--dir', $dir)).Code -eq 0) { $after = $tag }
        }
        Row ($after -ceq $AfterPrevious) 'previous afterwards' "will be '$after', expected '$AfterPrevious'"
    }

    # 8. The complete backup pair from this attempt. The stamp ties it to the attempt's scratch folder.
    $all = @(Get-ChildItem -LiteralPath $backups -Filter "jarvis_*_pre-$Failed.db" -ErrorAction SilentlyContinue |
        Where-Object { $_.Name -cmatch "^jarvis_(\d{8}-\d{6})_pre-$escapedFailed\.db$" })
    if ($all.Count -ne 1) {
        Row $false 'backup pair' "$($all.Count) backups found, exactly one is required"
    } else {
        $file = $all[0]
        $null = $file.Name -cmatch "^jarvis_(\d{8}-\d{6})_pre-"
        $stamp = $Matches[1]
        $zip = Test-Path -LiteralPath ($file.FullName + '.manager.zip') -PathType Leaf
        $s = Tool @('schema', '--file', $file.FullName)
        Row ($zip -and $s.Code -eq 0 -and $s.Last -ceq 'ok 22') 'backup pair' "$($file.Name), manager zip $zip, schema '$($s.Last)'"
        $scratch = @(Get-ChildItem -LiteralPath (Join-Path $Root 'scratch') -Directory -Filter "u4-$Failed-*" -ErrorAction SilentlyContinue)
        $match = ($scratch.Count -eq 1) -and ($scratch[0].Name -ceq "u4-$Failed-$stamp")
        Row $match 'backup matches the attempt' "stamp $stamp, scratch folders $(@($scratch | ForEach-Object { $_.Name }) -join ', ')"
    }

    # 9 to 11. The live database, the pause state and the restore marker.
    $liveDb = Join-Path $data 'jarvis.db'
    $s = Tool @('schema', '--file', $liveDb)
    Row ($s.Code -eq 0 -and $s.Last -ceq 'ok 22') 'live database' "exit $($s.Code), '$($s.Last)'"
    $previous = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $postText = @(& $Python -I -B $Post --db $liveDb 2>&1 | ForEach-Object { "$_" })
        $postCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $previous }
    $state = $null
    if ($postCode -eq 0) { try { $state = ($postText -join "`n") | ConvertFrom-Json } catch { $state = $null } }
    if ($null -eq $state) {
        Row $false 'pause' "the post-checks could not read the database (exit $postCode)"
        Row $false 'never started' 'unknown'
    } else {
        Row ("$($state.pause)" -ceq 'running' -or "$($state.pause)" -ceq 'running (no row)') 'pause' "'$($state.pause)'"
        $detail = "$($state.core_start.detail)"
        Row ($detail -cmatch "release=$([regex]::Escape($Target))" -and $detail -cnotmatch "release=$escapedFailed") 'never started' "latest core_start '$detail'"
    }
    $marker = Test-Path -LiteralPath (Join-Path $Root 'home\manager-restore.json')
    Row (-not $marker) 'no restore marker' "$marker"
} catch {
    $script:stops++
    Write-Output "STOP gate: it could not finish: $($_.Exception.Message)"
}
if ($script:stops -eq 0) {
    Write-Output 'D8 GATE PASSED'
    exit 0
}
Write-Output "D8 GATE STOPPED: $($script:stops) rows"
exit 1
