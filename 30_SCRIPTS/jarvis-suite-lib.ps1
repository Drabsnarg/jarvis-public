<#
  Path guard for run-test-suite.ps1 -CopyName (audit A106-01). Dot-source only; defining these
  functions does nothing. Works in Windows PowerShell 5.1 and PowerShell 7.

  The disposable clone lives in <TEMP>\jarvis-suite-copy. A lexical "starts with C:\" check is not
  containment: TEMP, or any folder above it, could be a junction or link to somewhere else. So,
  like the deploy guard (resolved path, no link or junction on any component): TEMP must be an
  absolute C:\ path whose every component exists, is a folder and is not a reparse point. This is
  checked before anything is written, the base is checked again right after it is made, and again
  right before the recursive cleanup; a failed check refuses and names the reason. A swap in the
  instant between a check and the next step is not covered (same accepted risk as D27).
#>

$script:JarvisSuiteBaseName = 'jarvis-suite-copy'

function Test-JarvisSuitePath {
    <# '' if -Path is an absolute C:\ folder with no junction or link on any component, else why not. #>
    param([string]$Path)
    if ([string]::IsNullOrWhiteSpace($Path)) { return 'no path given' }
    if ($Path -notmatch '^[A-Za-z]:\\') { return "not an absolute drive path ($Path)" }
    $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
    if ($full -notlike 'C:\?*') { return "not under C:\ ($full)" }
    $p = $full
    while ($p) {
        try { $a = [System.IO.File]::GetAttributes($p) } catch { return "cannot read $p ($($_.Exception.Message))" }
        if ($a -band [System.IO.FileAttributes]::ReparsePoint) { return "$p is a junction or link" }
        if (-not ($a -band [System.IO.FileAttributes]::Directory)) { return "$p is not a folder" }
        $p = [System.IO.Path]::GetDirectoryName($p)
    }
    return ''
}

function Test-JarvisSuiteExists([string]$Path) {
    <# True if anything is at -Path, a dangling link included (Test-Path misses those). #>
    try { $null = [System.IO.File]::GetAttributes($Path); return $true } catch { return $false }
}

function Get-JarvisSuiteBase {
    <# The owned base folder for -Temp (the TEMP value), after -Temp passes Test-JarvisSuitePath.
       Creates nothing; throws "SUITE REFUSED: <why>". #>
    param([string]$Temp)
    $why = Test-JarvisSuitePath $Temp
    if ($why) { throw "SUITE REFUSED: TEMP is not a plain folder on C: ($why)" }
    return (Join-Path ([System.IO.Path]::GetFullPath($Temp).TrimEnd('\')) $script:JarvisSuiteBaseName)
}

function Test-JarvisSuiteBase {
    <# '' if -Base is exactly <Temp>\jarvis-suite-copy and it and every folder above it are plain
       folders on C:, else why not. #>
    param([string]$Base, [string]$Temp)
    try { $want = Get-JarvisSuiteBase $Temp } catch { return $_.Exception.Message }
    if ([System.IO.Path]::GetFullPath($Base).TrimEnd('\') -ne $want) { return "$Base is not $want" }
    return (Test-JarvisSuitePath $want)
}

function New-JarvisSuiteBase {
    <# Make the base for -Temp and check it is a plain folder; returns its path or throws. #>
    param([string]$Temp)
    $base = Get-JarvisSuiteBase $Temp
    if (Test-JarvisSuiteExists $base) { throw "SUITE REFUSED: $base already exists; remove it first (it is only ever made by this script)" }
    $null = New-Item -ItemType Directory -Path $base
    $why = Test-JarvisSuiteBase $base $Temp
    if ($why) { throw "SUITE REFUSED: the new base failed its check ($why)" }
    return $base
}

function Remove-JarvisSuiteBase {
    <# Check the base again, then delete it. '' when removed, else why it was refused or left. #>
    param([string]$Base, [string]$Temp)
    $why = Test-JarvisSuiteBase $Base $Temp
    if ($why) { return "REFUSED, nothing deleted: $why" }
    Remove-Item -LiteralPath $Base -Recurse -Force
    if (Test-JarvisSuiteExists $Base) { return "$Base NOT removed" }
    return ''
}
