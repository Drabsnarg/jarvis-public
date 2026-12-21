<#
  Tests for audit A106-01 (30_SCRIPTS\run-test-suite.ps1 and jarvis-suite-lib.ps1), run by
  test_suite_runner_ps.py in Windows PowerShell 5.1 and PowerShell 7. -Root is a disposable jx-*
  folder; every junction, sentinel and base is made inside it. The real TEMP\jarvis-suite-copy is
  never made or touched, and the runner is only ever run with a TEMP it must refuse.
#>
param([string]$Root)

$repo = Split-Path -Parent $PSScriptRoot
. (Join-Path $repo '30_SCRIPTS\jarvis-suite-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function Try-It([scriptblock]$b) { try { & $b } catch { $_.Exception.Message } }
function New-TestJunction([string]$Link, [string]$To) {
    cmd /c mklink /J "$Link" "$To" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "mklink failed for $Link" }
}
function Remove-TestJunction([string]$Link) {
    # Removes the link only, never what it points at.
    if (Test-JarvisSuiteExists $Link) { [System.IO.Directory]::Delete($Link) }
}
function New-Sentinel([string]$Dir) {
    $null = New-Item -ItemType Directory -Force -Path $Dir
    $f = Join-Path $Dir 'sentinel.txt'
    [System.IO.File]::WriteAllText($f, 'outside data')
    return $f
}
function Test-Sentinel([string]$f) { (Test-Path -LiteralPath $f) -and ([System.IO.File]::ReadAllText($f) -eq 'outside data') }

$shell = (Get-Process -Id $PID).Path
$runner = Join-Path $repo '30_SCRIPTS\run-test-suite.ps1'
$logRel = '70_LOGS\a106_01_refused_run_never_written.txt'
$logAbs = Join-Path $repo $logRel
function Invoke-Runner([string]$Temp) {
    <# Run the real runner with TEMP set to -Temp; returns exit code and output lines. #>
    $saved = $env:TEMP
    $env:TEMP = $Temp
    try { $out = @(& $shell -NoProfile -ExecutionPolicy Bypass -File $runner -Log $logRel -CopyName a106-01-probe 2>&1 | ForEach-Object { "$_" }); $rc = $LASTEXITCODE }
    finally { $env:TEMP = $saved }
    return [pscustomobject]@{ Code = $rc; Lines = $out }
}
function Test-Refused($r, [string]$line) {
    <# A106-01b: non-zero exit and one output line that is exactly the runner's own refusal. #>
    $r.Code -ne 0 -and @($r.Lines | Where-Object { $_ -ceq $line }).Count -eq 1
}

$outside = Join-Path $Root 'outside'
$sentinel = New-Sentinel $outside
$null = New-Item -ItemType Directory -Path (Join-Path $outside 'inner')
$link = Join-Path $Root 'tlink'
New-TestJunction $link $outside

# 1. TEMP itself is an owned junction: refused before jarvis-suite-copy exists anywhere.
$r = Invoke-Runner $link
Check (Test-Refused $r "SUITE REFUSED: TEMP is not a plain folder on C: ($link is a junction or link)") "runner refuses TEMP that is a junction (exit $($r.Code))"
Check (-not (Test-JarvisSuiteExists (Join-Path $outside 'jarvis-suite-copy'))) 'nothing made behind the TEMP junction'
Check (-not (Test-JarvisSuiteExists (Join-Path $link 'jarvis-suite-copy'))) 'nothing made through the TEMP junction'

# 2. A junction above TEMP: refused the same way.
$r = Invoke-Runner (Join-Path $link 'inner')
Check (Test-Refused $r "SUITE REFUSED: TEMP is not a plain folder on C: ($link is a junction or link)") "runner refuses TEMP below a junction (exit $($r.Code))"
Check (-not (Test-JarvisSuiteExists (Join-Path $outside 'inner\jarvis-suite-copy'))) 'nothing made behind the ancestor junction'
Check (-not (Test-Path -LiteralPath $logAbs)) 'the refused runs wrote no log'
Check (Test-Sentinel $sentinel) 'outside sentinel intact after the refused runs'

# Lexical cases, no writes.
Check ((Test-JarvisSuitePath 'D:\jx-not-there') -like 'not under C:\*') 'another drive is refused'
Check ((Test-JarvisSuitePath 'jx-relative') -like 'not an absolute drive path*') 'a relative TEMP is refused'
Check ((Test-JarvisSuitePath 'C:\') -like 'not under C:\*') 'C:\ itself is refused'
Check ((Test-JarvisSuitePath (Join-Path $Root 'missing')) -like 'cannot read*') 'a missing TEMP is refused'
Check ((Test-JarvisSuitePath $sentinel) -like '*is not a folder') 'a file as TEMP is refused'
Check ((Test-JarvisSuitePath $outside) -eq '') 'a plain owned folder passes'

# 3. Normal use on an owned TEMP: made, checked, removed (git keeps read-only files).
$t1 = Join-Path $Root 'temp1'
$null = New-Item -ItemType Directory -Path $t1
$base = Try-It { New-JarvisSuiteBase $t1 }
Check ($base -eq (Join-Path $t1 'jarvis-suite-copy') -and (Test-JarvisSuiteBase $base $t1) -eq '') "base made and checked ($base)"
Check ((Try-It { New-JarvisSuiteBase $t1 }) -like 'SUITE REFUSED:*already exists*') 'an existing base is refused'
$ro = Join-Path $base 'scratch\ro.txt'
$null = New-Item -ItemType Directory -Path (Split-Path -Parent $ro)
[System.IO.File]::WriteAllText($ro, 'x')
[System.IO.File]::SetAttributes($ro, 'ReadOnly')
Check ((Remove-JarvisSuiteBase $base $t1) -eq '' -and -not (Test-JarvisSuiteExists $base)) 'a checked base is removed'
Check ((Remove-JarvisSuiteBase (Join-Path $t1 'other') $t1) -like 'REFUSED*is not*') 'only the exact base may be removed'

# 4. The base swapped for a junction before clean-up: refused, nothing deleted.
$t2 = Join-Path $Root 'temp2'
$null = New-Item -ItemType Directory -Path $t2
$base = New-JarvisSuiteBase $t2
Rename-Item -LiteralPath $base -NewName 'jarvis-suite-copy-moved'
New-TestJunction $base $outside
$why = Remove-JarvisSuiteBase $base $t2
Check ($why -like "REFUSED, nothing deleted: $base is a junction or link") "swapped base refused ($why)"
Check (Test-Sentinel $sentinel) 'outside sentinel survives the swapped base'
Check ((Test-JarvisSuiteExists $base) -and (Test-Path -LiteralPath (Join-Path $t2 'jarvis-suite-copy-moved'))) 'the junction and the moved base are left alone'
Remove-TestJunction $base

# 5. A folder above the base swapped for a junction before clean-up: refused the same way.
$t3 = Join-Path $Root 'temp3'
$null = New-Item -ItemType Directory -Path $t3
$base = New-JarvisSuiteBase $t3
$elsewhere = Join-Path $Root 'outside2'
$sentinel2 = New-Sentinel (Join-Path $elsewhere 'jarvis-suite-copy')
Rename-Item -LiteralPath $t3 -NewName 'temp3-moved'
New-TestJunction $t3 $elsewhere
$why = Remove-JarvisSuiteBase $base $t3
Check ($why -like "REFUSED, nothing deleted: SUITE REFUSED: TEMP is not a plain folder on C: ($t3 is a junction or link)") "swapped TEMP refused at clean-up ($why)"
Check (Test-Sentinel $sentinel2) 'sentinel behind the swapped TEMP survives'
Remove-TestJunction $t3

Remove-TestJunction $link
Check (Test-Sentinel $sentinel) 'outside sentinel intact at the end'

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
