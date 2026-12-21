<#
  Is this PC ready for a Full suite or an Apply? Read-only. With -Run, also starts the job on the fast CPU cores.

    powershell -NoProfile -ExecutionPolicy Bypass -File 80_GUARDRAILS\pc-preflight.ps1
    powershell -NoProfile -ExecutionPolicy Bypass -File 80_GUARDRAILS\pc-preflight.ps1 -Run 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\x.txt

  READY = exit 0. NOT READY = exit 1 and nothing is started. Never ask CJ to close a game: wait, or say the PC is busy.
  -Run: everything else on the line goes to the job; the exit code is the job's own. -Wait: look again every minute, up to that many times, before giving up.
  Cores: the i7-12700K's threads 0-15 are its fast cores (mask 0xFFFF). Windows once put the builder's runs on the slow
  ones and 21 speed tests failed (2026-12-11). Priority stays Normal.
#>
param([string]$Run = '', [int]$Wait = 0, [int]$MaxCpu = 40, [int]$MinFreeRamGB = 8, [int]$MinFreeDiskGB = 20)
$repo = Split-Path -Parent $PSScriptRoot

function Get-Problem {
    $bad = @()
    $label = (Get-Volume -DriveLetter T -ErrorAction SilentlyContinue).FileSystemLabel
    if ($label -ne 'AITOOLS') { $bad += "drive T: is labelled '$label', not AITOOLS" }
    foreach ($d in 'C', 'T') {
        $free = [math]::Round((Get-PSDrive $d -ErrorAction SilentlyContinue).Free / 1GB)
        if ($free -lt $MinFreeDiskGB) { $bad += "drive ${d}: has $free GB free (needs $MinFreeDiskGB)" }
    }
    $ram = [math]::Round((Get-CimInstance Win32_OperatingSystem).FreePhysicalMemory / 1MB)
    if ($ram -lt $MinFreeRamGB) { $bad += "$ram GB of memory free (needs $MinFreeRamGB)" }
    $start = @{}; Get-Process | ForEach-Object { if ($null -ne $_.CPU) { $start[$_.Id] = $_.CPU } }
    $t0 = Get-Date
    $cpu = (1..5 | ForEach-Object { Start-Sleep -Seconds 2; (Get-CimInstance Win32_Processor | Measure-Object LoadPercentage -Average).Average } | Measure-Object -Average).Average
    if ($cpu -gt $MaxCpu) {
        $secs = ((Get-Date) - $t0).TotalSeconds * [Environment]::ProcessorCount
        $top = Get-Process | Where-Object { $null -ne $_.CPU -and $start.ContainsKey($_.Id) } |
            ForEach-Object { [pscustomobject]@{ N = $_.ProcessName; P = [math]::Round(100 * ($_.CPU - $start[$_.Id]) / $secs) } } |
            Sort-Object P -Descending | Select-Object -First 3 | ForEach-Object { "$($_.N) $($_.P)%" }
        $bad += "CPU is $([math]::Round($cpu))% busy (limit $MaxCpu): $($top -join ', ')"
    }
    try { $h = [int](Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 http://127.0.0.1:8765/healthz).StatusCode } catch { $h = 0 }
    if ($h -ne 200) { $bad += 'Jarvis is not answering its health check' }
    $script:Seen = "cpu $([math]::Round($cpu))%, memory free $ram GB, healthz $h, label $label"
    return $bad
}

for ($i = 0; ; $i++) {
    $bad = @(Get-Problem)
    if ($bad.Count -eq 0 -or $i -ge $Wait) { break }
    Start-Sleep -Seconds 60
}
if ($bad.Count) { "NOT READY: $($bad -join '; ')"; exit 1 }
"READY: $script:Seen"
if (-not $Run) { exit 0 }
$me = Get-Process -Id $PID
if ([Environment]::ProcessorCount -gt 16) { $me.ProcessorAffinity = 0xFFFF }
$me.PriorityClass = 'Normal'
"starting $Run on cores mask $($me.ProcessorAffinity), priority $($me.PriorityClass)"
& powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $repo $Run) @args
exit $LASTEXITCODE
