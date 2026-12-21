<#
.SYNOPSIS
  One-time check that Jarvis can use Windows Credential Manager (D25 #6). CJ runs this.

.DESCRIPTION
  Runs python -B -m jarvis_engine.credprobe, which writes ONE dummy credential named
  "JarvisTest:<random>" with a random dummy value, checks it is there and reads back the same,
  deletes it and checks it is gone. It prints each step, never the value, and ends with
  "RESULT: PASS" or "RESULT: FAIL". If a clean-up step fails it names the entry to delete by hand.
  Writes nothing to T: (no bytecode, run from C:\). Works in Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\probe-credential-store.ps1
#>
[CmdletBinding()]
param(
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot

# The repo must be on the AITOOLS drive (case-sensitive label).
$letter = $repo.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was done." -f $letter, $label) -ForegroundColor Red
    exit 1
}

$ver = & $Python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($LASTEXITCODE -ne 0 -or [version]$ver.Trim() -lt [version]'3.10') {
    Write-Host ("STOP: Python 3.10 or newer is needed ('{0}' gave '{1}')." -f $Python, $ver) -ForegroundColor Red
    exit 1
}

$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PYTHONPATH = Join-Path $repo '20_SRC'
Push-Location 'C:\'
try {
    & $Python -B -m jarvis_engine.credprobe
    $code = $LASTEXITCODE
} finally {
    Pop-Location
}
if ($code -ne 0) {
    Write-Host ("The probe did not pass (exit {0}). Send the lines above to Claude Code." -f $code) -ForegroundColor Red
    exit $code
}
Write-Host 'The probe passed. Credential Manager works for Jarvis on this account.' -ForegroundColor Green
exit 0
