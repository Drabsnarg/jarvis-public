<#
.SYNOPSIS
  Installs Jarvis's built-in search (SearXNG, AGPL-3.0) into Jarvis's data root. v1.1.20 part A1.

.DESCRIPTION
  Downloads the pinned SearXNG commit from GitHub (Jarvis's strict TLS check), refuses it unless its
  searx/ tree matches the pin in jarvis_engine\searxng_builtin.py, creates a private Python
  environment with uv (no system-wide install, no admin, uv never downloads a Python), installs the
  dependencies from 30_SCRIPTS\requirements-searxng-win-py312.lock with --require-hashes, writes the
  shipped settings (127.0.0.1:8891, JSON on, a fresh secret key) and a manifest. Jarvis's registered
  `searxng` service then starts it; Research Desk shows its state and offers "Use the built-in search".

  It never touches any other SearXNG (CJ's WSL instance on 127.0.0.1:8888 stays as it is).
  Running it again does nothing while the install verifies; -Force reinstalls and keeps the previous
  install beside the new one.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File C:\Jarvis\current\30_SCRIPTS\install-searxng.ps1
  powershell -NoProfile -File 30_SCRIPTS\install-searxng.ps1 -DataRoot C:\Users\me\scratch\home -Status
#>
param(
    [string]$DataRoot = 'C:\Jarvis\home',
    [string]$Python = '',
    [string]$Uv = '',
    [switch]$Status,
    [switch]$Force
)
$ErrorActionPreference = 'Stop'
$codeRoot = Split-Path $PSScriptRoot -Parent
$src = Join-Path $codeRoot '20_SRC'
if (-not (Test-Path -LiteralPath (Join-Path $src 'jarvis_engine\searxng_builtin.py'))) { throw "Jarvis code not found under $src" }
if (-not $Python) { $Python = (Get-Command python.exe -ErrorAction Stop).Source }
if (-not $Uv) {
    $cmd = Get-Command uv.exe -ErrorAction SilentlyContinue
    if ($cmd) { $Uv = $cmd.Source }
}
$env:PYTHONPATH = $src
$argsList = @('-B', (Join-Path $PSScriptRoot 'searxng_provision.py'))
if ($Status) {
    $argsList += @('status', '--home', $DataRoot)
} else {
    if (-not $Uv) { throw 'uv was not found. Install uv for this user (https://docs.astral.sh/uv/), then run this again.' }
    $argsList += @('provision', '--home', $DataRoot, '--uv', $Uv, '--python', $Python)
    if ($Force) { $argsList += '--force' }
}
& $Python @argsList
exit $LASTEXITCODE
