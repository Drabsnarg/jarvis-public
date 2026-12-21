<#
.SYNOPSIS
  Send one test email and one test push to you, then one test heartbeat to Healthchecks
  (STEP4_DESIGN section 9). CJ runs this after set-alert-secrets.ps1.

.DESCRIPTION
  Runs Jarvis's own "test-alert" command from this repo with the isolated interpreter:
    python -I -B 20_SRC\jarvis_engine\run_jarvis.py --home C:\Jarvis\home test-alert
  It reads the four secrets from Credential Manager, sends only to your own address, your own
  ntfy topic and your own Healthchecks URL, and prints one line per channel ("sent" or a short
  reason such as auth_error or no_secret). It needs no data folder and writes nothing anywhere.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\send-test-alert.ps1
#>
[CmdletBinding()]
param()

$python = (Get-Command python.exe -ErrorAction Stop).Source
$entry = Join-Path (Split-Path -Parent $PSScriptRoot) '20_SRC\jarvis_engine\run_jarvis.py'
& $python -I -B $entry --home 'C:\Jarvis\home' test-alert
exit $LASTEXITCODE
