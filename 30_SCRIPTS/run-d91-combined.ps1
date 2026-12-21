$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot
$head = (& git -C $repo rev-parse HEAD).Trim()
$short = $head.Substring(0,8)
$log = "70_LOGS/d91_combined_full_$short.txt"
$stdout = Join-Path $repo "70_LOGS/d91_combined_launcher_stdout_$short.txt"
$stderr = Join-Path $repo "70_LOGS/d91_combined_launcher_stderr_$short.txt"
$suite = Join-Path $PSScriptRoot 'run-test-suite.ps1'
$args = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', ('"' + $suite + '"'),
    '-Log', $log, '-CopyName', ('d91-' + $short))
$process = Start-Process -FilePath 'powershell.exe' -ArgumentList $args -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdout -RedirectStandardError $stderr
$process.PriorityClass = 'BelowNormal'
$process.WaitForExit()
$process.Refresh()
$exitCode = $process.ExitCode
if ($null -eq $exitCode) { throw 'Suite launcher could not read child process exit code' }
Write-Output "HEAD=$head"
Write-Output "PRIORITY=BelowNormal"
Write-Output "PROCESS_EXIT=$exitCode"
Write-Output "LOG=$log"
if ($exitCode -ne 0) { exit $exitCode }
