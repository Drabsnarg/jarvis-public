<#
.SYNOPSIS
  Read-only TLS check (A107-01): can Jarvis's own TLS context verify the alert email server
  (smtp.gmail.com:465), the phone push server (ntfy.sh) and the watchdog (hc-ping.com)?

.DESCRIPTION
  Makes one TLS handshake per address of each host with the engine's own context
  (jarvis_engine.outbound.client_context), certificate and host-name checks on, and prints OK or
  the reason per address. Nothing is sent after the handshake (no login, no ping), nothing is
  written, no certificate store is changed, and no admin rights are needed.

  By default it uses the deployed release (C:\Jarvis\current\20_SRC) when one exists, else this
  repo's 20_SRC. -CodeRoot picks another 20_SRC folder.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-tls.ps1
#>
[CmdletBinding()]
param([string]$CodeRoot)

if (-not $CodeRoot) {
    $deployed = 'C:\Jarvis\current\20_SRC'
    $CodeRoot = if (Test-Path -LiteralPath (Join-Path $deployed 'jarvis_engine\outbound.py')) { $deployed } `
                else { Join-Path (Split-Path -Parent $PSScriptRoot) '20_SRC' }
}
if (-not (Test-Path -LiteralPath (Join-Path $CodeRoot 'jarvis_engine\outbound.py'))) {
    Write-Host "STOP: no Jarvis engine code under $CodeRoot" -ForegroundColor Red
    exit 2
}
$python = (Get-Command python.exe -ErrorAction Stop).Source
& $python -I -B (Join-Path $PSScriptRoot 'check_tls.py') --code-root $CodeRoot
exit $LASTEXITCODE
