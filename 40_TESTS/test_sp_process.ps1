param([Parameter(Mandatory=$true)][string]$FixtureJson)
$ErrorActionPreference = 'Stop'
. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-backup-lib.ps1')
$f = Get-Content -LiteralPath $FixtureJson -Raw | ConvertFrom-Json
$script:items = @($f.processes)
function Get-CimInstance { param($ClassName, $Filter, $ErrorAction) return $script:items }
$found = Get-JarvisDbHolderProcess -Root $f.root
$ids = @($found | ForEach-Object { $_.Id })
if (($ids -join ',') -ne '101,102,103') { throw "Wrong selection: $($ids -join ',')" }
# No real process can be stopped, including in the PID-reuse test.
$script:killed = @()
function Stop-Process { param($Id, [switch]$Force, $ErrorAction) $script:killed += $Id }
$selected = $found[0]
$script:items = @($f.reused)
Stop-JarvisDbHolderProcess -Root $f.root -Selected $selected
if ($script:killed.Count) { throw 'Reused PID was killed' }
$script:items = @($f.processes[0])
Stop-JarvisDbHolderProcess -Root $f.root -Selected $selected
if (($script:killed -join ',') -ne '101') { throw 'Verified process was not passed to fake stop' }
Write-Output 'SP-01 identity, negative cases and PID reuse passed; fake stop only'
