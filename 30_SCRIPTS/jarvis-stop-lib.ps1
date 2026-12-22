<#
  Asking the running Jarvis to end cleanly before its task is stopped (D176). Dot-source only;
  defining these functions does nothing. Works in Windows PowerShell 5.1 and PowerShell 7.

  Request-JarvisGracefulStop runs the INSTALLED release's own command, "stop --wait 45", found from
  the task's own action. It only asks: it never stops the task or a Jarvis process, and it never
  throws. Every caller goes on with Stop-ScheduledTask afterwards, whatever happened here, so a
  release without the command (v1.1.42 and older), a broken one or a hung one is ended as before.
#>

function Get-JarvisStopCommand {
    <# The stop command for a task action made by jarvis-task-lib.ps1, or $null for any other shape. #>
    param($Action)
    $a = @($Action)
    if ($a.Count -ne 1) { return $null }
    if ("$($a[0].Execute)".Trim('"') -notmatch '^(?<dir>[A-Za-z]:\\.*)\\pythonw?\.exe$') { return $null }
    $python = Join-Path $Matches['dir'] 'python.exe'
    if ("$($a[0].Arguments)" -notmatch '^(?<head>-I -B "[A-Za-z]:\\[^"]+\\run_jarvis\.py" --home "[A-Za-z]:\\[^"]+") core$') { return $null }
    return [pscustomobject]@{ Python = $python; Arguments = ($Matches['head'] + ' stop --wait 45') }
}

function Request-JarvisGracefulStop {
    <# Ask, wait at most -LimitSeconds, print what the command said (Write-Host: the callers discard
       the output stream). Returns nothing. Only the helper started here is ended if it overruns. #>
    param([string]$Name = 'JarvisEngine', [int]$LimitSeconds = 60)
    $ErrorActionPreference = 'Stop'
    $asked = $false
    $why = ''
    $p = $null
    try {
        $task = Get-ScheduledTask -TaskName $Name -ErrorAction SilentlyContinue
        if (-not $task -or "$($task.State)" -ne 'Running') { return }
        $cmd = Get-JarvisStopCommand $task.Actions
        if (-not $cmd) {
            $why = 'its task does not have the usual command'
        } else {
            $info = New-Object System.Diagnostics.ProcessStartInfo
            $info.FileName = $cmd.Python
            $info.Arguments = $cmd.Arguments
            $info.UseShellExecute = $false
            $info.CreateNoWindow = $true
            $info.RedirectStandardOutput = $true
            $info.RedirectStandardError = $true
            Write-Host 'Asking Jarvis to stop cleanly.'
            $p = [System.Diagnostics.Process]::Start($info)
            $out = $p.StandardOutput.ReadToEndAsync()
            $null = $p.StandardError.ReadToEndAsync()
            if (-not $p.WaitForExit($LimitSeconds * 1000)) {
                $why = "it did not answer within $LimitSeconds s"
                try { $p.Kill() } catch { $why += ' and the question could not be withdrawn' }
            } elseif ($p.ExitCode -eq 2) {
                $why = 'this release does not have the stop command'
            } elseif ($p.ExitCode -ne 0) {
                $why = "the command ended with exit code $($p.ExitCode)"
            }
            if ($out.Wait(5000)) {
                foreach ($line in @($out.Result -split "`r?`n" | Where-Object { $_ })) {
                    Write-Host "  $line"
                    if ($line -like 'Held emails*were refused*') { $asked = $true }
                }
            }
        }
    } catch {
        $why = $_.Exception.Message
    } finally {
        if ($p) { $p.Dispose() }
    }
    if ($why) {
        Write-Host "Jarvis did not stop by itself ($why). Its task is stopped the usual way now."
        if (-not $asked) { Write-Host 'Emails held for your trusted list were NOT refused: one could still be sent after the next start.' }
    }
}
