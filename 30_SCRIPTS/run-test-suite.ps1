<#
  Run the full Python test suite and save the output with its exit code (A1-06).

  Default: from this checkout. With -CopyName, from a disposable git clone of this repo's HEAD at
  %TEMP%\jarvis-suite-copy\<CopyName>, run the way deploy's D4 runs it (discover from the copy's
  40_TESTS, a throwaway JARVIS_HOME and working folder, JARVIS_GUI_LIVE off); the clone is removed
  afterwards. Never touches C:\Jarvis.

  Audit A106-01: TEMP must be a plain folder on C: with no junction or link on it or above it,
  checked before anything is written; the base is checked again after it is made and before the
  clean-up (jarvis-suite-lib.ps1). A refused clean-up deletes nothing, says why in the log, and
  turns a passing run's exit code into 1.

  powershell -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\x.txt [-Live]
  powershell -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\x.txt -CopyName u4-v1.0.0-check
#>
param([Parameter(Mandatory = $true)][string]$Log, [switch]$Live, [string]$CopyName = '', [string]$Python = 'python')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'jarvis-suite-lib.ps1')
$repo = Split-Path -Parent $PSScriptRoot
$logPath = [IO.Path]::GetFullPath((Join-Path $repo $Log))
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:GIT_OPTIONAL_LOCKS = '0'
if ($Live) { $env:JARVIS_GUI_LIVE = '1' } elseif (Test-Path Env:JARVIS_GUI_LIVE) { Remove-Item Env:JARVIS_GUI_LIVE }

$base = ''
if ($CopyName) {
    # A106-01b: a refusal is written here as one plain "SUITE REFUSED: <why>" line with exit 1, not
    # left to an uncaught throw, which Windows PowerShell 5.1 and PowerShell 7 print differently.
    if ($CopyName -notmatch '^[A-Za-z0-9._-]{1,64}$' -or $CopyName -in '.', '..') {
        Write-Output "SUITE REFUSED: bad -CopyName '$CopyName'"
        exit 1
    }
    $temp = $env:TEMP
    # The release and suite guards treat C:\Jarvis as protected installation data. Refuse a
    # TEMP rooted there instead of placing disposable clones or JARVIS_HOME beneath it.
    $tempFull = [IO.Path]::GetFullPath($temp).TrimEnd('\')
    if ($tempFull -ieq 'C:\Jarvis' -or $tempFull.StartsWith('C:\Jarvis\', [StringComparison]::OrdinalIgnoreCase)) {
        Write-Output "SUITE REFUSED: TEMP is inside the protected C:\Jarvis tree ($tempFull)"
        exit 1
    }
    try { $base = New-JarvisSuiteBase $temp } catch {
        $why = $_.Exception.Message
        if ($why -notlike 'SUITE REFUSED:*') { $why = "SUITE REFUSED: $why" }
        Write-Output $why
        exit 1
    }
    $code = Join-Path $base $CopyName
    # This base is created only after TEMP passes the protected-tree and reparse-point checks;
    # shared guarded cleanup removes both the clone and this disposable JARVIS_HOME.
    $scratch = Join-Path $base 'scratch'
    $null = New-Item -ItemType Directory -Path $scratch
    & git clone -q --no-hardlinks -- $repo $code
    if ($LASTEXITCODE -ne 0) { throw "git clone failed ($LASTEXITCODE)" }
    $env:JARVIS_HOME = $scratch
    $work = $scratch
} else {
    $code = $repo
    $work = $repo
}
$tests = Join-Path $code '40_TESTS'
$head = (& git -C $code rev-parse --short HEAD)
$started = Get-Date
Push-Location -LiteralPath $work
try {
    & cmd /c "`"$Python`" -B -m unittest discover -s `"$tests`" -t `"$tests`" -v > `"$logPath`" 2>&1"
    $exit = $LASTEXITCODE
} finally {
    Pop-Location
}
$mode = if ($Live) { 'JARVIS_GUI_LIVE=1' } else { 'non-live' }
$where = if ($CopyName) { "disposable clone $code" } else { "checkout $code" }
Add-Content -LiteralPath $logPath -Encoding UTF8 -Value @(
    '', "RUN: $mode, $where, HEAD $head, started $($started.ToString('s')), took $([int]((Get-Date) - $started).TotalSeconds) s",
    "EXIT CODE: $exit")
if ($base) {
    $why = Remove-JarvisSuiteBase $base $temp
    if (-not $why) {
        Add-Content -LiteralPath $logPath -Value "CLEANUP: $base removed"
    } else {
        Add-Content -LiteralPath $logPath -Value "CLEANUP: $why"
        Write-Output "CLEANUP: $why"
        if ($exit -eq 0) { $exit = 1 }
    }
}
Write-Output ("{0}: exit {1}" -f $Log, $exit)
exit $exit
