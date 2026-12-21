<#
.SYNOPSIS
  Start the Jarvis GUI alpha (D17: read-only, localhost-only, dev-run) and open it in the default browser.

.DESCRIPTION
  1. Checks that the drive holding -Root has the volume label exactly AITOOLS.
  2. Checks Python 3.10+.
  3. Sets PYTHONDONTWRITEBYTECODE=1 and GIT_OPTIONAL_LOCKS=0, puts 20_SRC on PYTHONPATH.
  4. Runs: python -B -m jarvis_gui --port <Port> --root <Root>
  5. Opens http://127.0.0.1:<Port>/ once the port answers. Ctrl+C stops the server.
  Works in Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\run-gui-alpha.ps1
.EXAMPLE
  powershell -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-gui-alpha.ps1 -Port 8800 -NoBrowser
#>
[CmdletBinding()]
param(
    [int]$Port = 8765,
    [string]$Root = 'T:\010_AITOOLS',
    [switch]$NoBrowser
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$src = Join-Path $repo '20_SRC'
if ($Root.Length -gt 3) { $Root = $Root.TrimEnd('\') }

# 1. Volume label must be exactly AITOOLS (case-sensitive).
$letter = $Root.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was started." -f $letter, $label) -ForegroundColor Red
    exit 1
}
Write-Host ("Label check: {0}: = AITOOLS. OK." -f $letter)

# 2. Python 3.10 or newer.
$py = Get-Command python -ErrorAction SilentlyContinue
if (-not $py) {
    Write-Host 'STOP: python is not on PATH. Install Python 3.10+ from https://www.python.org/downloads/ and run this again.' -ForegroundColor Red
    exit 1
}
$ver = (& $py.Source -c "import sys; print('%d.%d' % sys.version_info[:2])").Trim()
if ([version]$ver -lt [version]'3.10') {
    Write-Host ("STOP: Python {0} found at {1}; the GUI needs 3.10 or newer." -f $ver, $py.Source) -ForegroundColor Red
    exit 1
}

# 3. Environment: no bytecode next to the code, git never takes optional locks.
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:GIT_OPTIONAL_LOCKS = '0'
$env:PYTHONPATH = $src

# 4. Refuse a busy port up front (otherwise another program answering it would look like our server).
$url = 'http://127.0.0.1:{0}/' -f $Port
$probe = New-Object System.Net.Sockets.TcpClient
$busy = $false
try { $probe.Connect('127.0.0.1', $Port); $busy = $true } catch { $busy = $false } finally { $probe.Close() }
if ($busy) {
    Write-Host ("STOP: port {0} on 127.0.0.1 is already in use. If the GUI is already running, open {1}; otherwise start with -Port <other>." -f $Port, $url) -ForegroundColor Red
    exit 2
}

# 5. Start the server in this console.
$argLine = '-B -m jarvis_gui --port {0} --root "{1}"' -f $Port, $Root
$proc = Start-Process -FilePath $py.Source -ArgumentList $argLine -NoNewWindow -PassThru -WorkingDirectory $repo
$null = $proc.Handle  # keeps ExitCode readable in PowerShell 5.1

# 6. Wait until the port answers (max 15 s) and our process is still alive, then open the browser.
$up = $false
for ($i = 0; $i -lt 60 -and -not $up; $i++) {
    if ($proc.HasExited) { break }
    $client = New-Object System.Net.Sockets.TcpClient
    try { $client.Connect('127.0.0.1', $Port); $up = $true } catch { Start-Sleep -Milliseconds 250 } finally { $client.Close() }
}
if ($up) { Start-Sleep -Milliseconds 300; if ($proc.HasExited) { $up = $false } }
if (-not $up) {
    if ($proc.HasExited) {
        Write-Host ("The GUI server exited with code {0} (see the message above)." -f $proc.ExitCode) -ForegroundColor Red
        exit $proc.ExitCode
    }
    Write-Host ("The GUI server did not answer on {0} within 15 s; stopping it." -f $url) -ForegroundColor Red
    Stop-Process -Id $proc.Id -Confirm:$false
    exit 1
}
if (-not $NoBrowser) { Start-Process $url }
Write-Host ("GUI alpha running at {0}  (Ctrl+C to stop)" -f $url)
try {
    $proc.WaitForExit()
} finally {
    if (-not $proc.HasExited) { Stop-Process -Id $proc.Id -Confirm:$false }
}
exit $proc.ExitCode
