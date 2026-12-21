<#
.SYNOPSIS
  The one Jarvis installer (D37; 10_DOCS/INSTALLER_DESIGN.md section 5). CJ runs it from his own,
  non-elevated prompt. A DRY RUN by default: it prints the checks and the full plan and changes
  nothing. Add -Apply to do it.

.DESCRIPTION
  -Tag vX.Y.Z   install, or upgrade the installed release (for example v1.0.2 -> v1.0.3): deploy
                with deploy-jarvis.ps1's own steps and audit gate (a qualified tag only; the
                release's tests; database backup; a failed start rolls back), register the
                JarvisEngine logon task if it is missing, write the "Jarvis" Start-menu and Desktop
                shortcuts and the tray's Startup item, write the jarvis command
                (C:\Jarvis\bin\jarvis.cmd, added to your user PATH), start the tray, and wait for HEALTHY.
  -Repair       put back whatever is missing for the installed release (no new deploy).
  -Uninstall    stop and remove the JarvisEngine task, stop the tray, remove the shortcuts and the
                Startup item, the jarvis command and its PATH entry. It NEVER deletes C:\Jarvis (data, releases, logs, backups),
                C:\JarvisBackup or any Credential Manager entry, and it says what it left.
  It reports INSTALLED, STARTED and HEALTHY separately, and with -Apply writes its log to
  C:\Jarvis\logs\install_<time>.txt. It needs no admin rights.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.3
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.3 -Apply
#>
[CmdletBinding(DefaultParameterSetName = 'install')]
param(
    [Parameter(ParameterSetName = 'install', Mandatory = $true)][string]$Tag,
    [Parameter(ParameterSetName = 'install')][switch]$ExpeditedLocalInstall,
    [Parameter(ParameterSetName = 'install')][ValidateSet('Rapid','Standard','Full')][string]$ReleaseClass = 'Full',
    [Parameter(ParameterSetName = 'install')][string]$ReleaseJustification = '',
    [Parameter(ParameterSetName = 'install')][string[]]$FocusedTest = @(),
    [Parameter(ParameterSetName = 'install')][switch]$MajorRelease,
    [Parameter(ParameterSetName = 'install')][switch]$PublicRelease,
    [Parameter(ParameterSetName = 'install')][switch]$UnexplainedCrossComponentBehavior,
    [Parameter(ParameterSetName = 'install')][string]$PlanId = '',
    [Parameter(ParameterSetName = 'install')][switch]$ScopedFullDeferral,
    [Parameter(ParameterSetName = 'install')][string]$FrozenCommit = '',
    [Parameter(ParameterSetName = 'repair', Mandatory = $true)][switch]$Repair,
    [Parameter(ParameterSetName = 'uninstall', Mandatory = $true)][switch]$Uninstall,
    [switch]$Apply,
    [int]$HealthTimeout = 420
)

. (Join-Path $PSScriptRoot 'jarvis-deploy-lib.ps1')
. (Join-Path $PSScriptRoot 'jarvis-task-lib.ps1')
. (Join-Path $PSScriptRoot 'jarvis-install-lib.ps1')

$root = 'C:\Jarvis'
$repo = Split-Path -Parent $PSScriptRoot
$tool = Join-Path $PSScriptRoot 'jarvis_release.py'
$python = ''
$cmd = Get-Command python.exe -ErrorAction SilentlyContinue
if ($cmd) { $python = $cmd.Source }
$mode = $PSCmdlet.ParameterSetName
# A108-01: any error here refuses the run (exit 1) before anything is printed as a plan.
try {
    $ErrorActionPreference = 'Stop'
    $dirs = Get-JarvisShortcutDirs
    $specs = Get-JarvisShortcutSpecs -Root $root -Python $python -Edge (Find-JarvisEdge) -StartMenuDir $dirs.StartMenu `
        -DesktopDir $dirs.Desktop -StartupDir $dirs.Startup
    $command = Get-JarvisCommandSpec -Root $root -Python $python
} catch {
    Write-Host "INSTALL REFUSED: the shortcut specs could not be built: $($_.Exception.Message). Nothing was changed."
    exit 1
} finally {
    $ErrorActionPreference = 'Continue'
}
$trayLike = '*\20_SRC\jarvis_tray\jarvis-tray.ps1*'

$fx = @{
    Say = { param($l) Write-Host $l }
    PowerShell51 = { Get-JarvisPowerShell51 }
    FindPwsh = { $c = Get-Command pwsh.exe -ErrorAction SilentlyContinue; if ($c) { $c.Source } else { '' } }
    PythonVersion = { param($py) "$(& $py -I -B -c 'import sys; sys.stdout.write(str(sys.version_info[0]) + chr(46) + str(sys.version_info[1]))' 2>$null)".Trim() }
    LabelOf = { param($p) Get-JarvisDriveLabel $p }
    OriginOf = { param($r) "$(& git -C $r remote get-url origin 2>$null)".Trim() }  # D43: the bootstrap's clone
    TaskExists = { param($n) [bool](Get-ScheduledTask -TaskName $n -ErrorAction SilentlyContinue) }
    EngineRunning = { $t = Get-ScheduledTask -TaskName 'JarvisEngine' -ErrorAction SilentlyContinue; [bool]($t -and $t.State -eq 'Running') }
    StopEngine = { Stop-JarvisEngineTask }
    StartEngine = { Start-JarvisEngineTask }
    RegisterTask = {
        param($name, $parts)
        Register-ScheduledTask -TaskName $name -Action $parts.Action -Trigger $parts.Trigger -Principal $parts.Principal `
            -Settings $parts.Settings -ErrorAction Stop | Out-Null
    }
    UnregisterTask = { param($name) Unregister-ScheduledTask -TaskName $name -Confirm:$false -ErrorAction Stop }
    ItemExists = { param($p) Test-Path -LiteralPath $p -PathType Leaf }
    WriteItem = { param($s) New-JarvisShortcut -Spec $s }
    ReadItem = {
        param($s)
        if ($s.Kind -eq 'url') {
            $u = (Get-Content -LiteralPath $s.Path -ErrorAction SilentlyContinue | Where-Object { $_ -like 'URL=*' } | Select-Object -First 1)
            if ($u) { [pscustomobject]@{ Target = $u.Substring(4); Arguments = '' } }
        } else {
            $l = (New-Object -ComObject WScript.Shell).CreateShortcut($s.Path)
            [pscustomobject]@{ Target = $l.TargetPath; Arguments = $l.Arguments }
        }
    }
    RemoveItem = { param($p) Remove-Item -LiteralPath $p -ErrorAction Stop }
    WriteCommand = { param($c) Set-Content -LiteralPath $c.Path -Value $c.Content -Encoding ASCII -ErrorAction Stop }
    ReadCommand = { param($p) Get-Content -LiteralPath $p -ErrorAction SilentlyContinue }
    GetUserPath = { Get-JarvisUserPathRaw }
    SetUserPath = { param($v) Set-JarvisUserPathRaw $v }
    StartTray = { param($s) Start-Process -FilePath $s.Target -ArgumentList $s.Arguments -WindowStyle Hidden }
    StopTray = {
        Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" -ErrorAction SilentlyContinue |
            Where-Object { $_.CommandLine -like $trayLike } | ForEach-Object { Stop-Process -Id $_.ProcessId -ErrorAction SilentlyContinue }
    }
    Probe = { (Invoke-JarvisPy $python @("$root\current\20_SRC\jarvis_engine\run_jarvis.py", '--home', "$root\home", 'tray-status')).Last }
    AcceptWorkflow = {
        param($releaseTag, $releaseClass)
        Read-Host "After checking the installed $releaseClass workflow for $releaseTag in JARVIS, enter ACCEPTED: <what you verified>; leave blank if pending"
    }
    Sleep = { Start-Sleep -Seconds 10 }
    # v1.1.20 A1: Jarvis's built-in search (SearXNG) into the data root, from this checkout; best effort
    InstallSearxng = {
        $savedPath = $env:PYTHONPATH
        try {
            & (Join-Path $repo '30_SCRIPTS\install-searxng.ps1') -DataRoot "$root\home" -Python $python | ForEach-Object { Write-Host "  $_" }
            $LASTEXITCODE
        } finally { $env:PYTHONPATH = $savedPath }
    }
    Now = { Get-Date }
}

try {
    $authorization = ''
    if ($ExpeditedLocalInstall) {
        $authorization = if ($ScopedFullDeferral) {
            'D93: CJ authorized one unqualified local development install of the exact frozen v1.1.18 Full candidate on 2026-11-11; only Full-suite timing is deferred to 2026-11-12.'
        } else {
            'CJ authorized the expedited local release path under D91; D92 class, justification, checks, and deferrals are recorded in release evidence.'
        }
    }
    $r = Invoke-JarvisInstall -Mode $mode -Tag $Tag -Apply:$Apply -ExpeditedLocalInstall:$ExpeditedLocalInstall `
        -AuthorizationRecord $authorization -ReleaseClass $ReleaseClass -ReleaseJustification $ReleaseJustification `
        -FocusedTests $FocusedTest -MajorRelease:$MajorRelease -PublicRelease:$PublicRelease `
        -UnexplainedCrossComponentBehavior:$UnexplainedCrossComponentBehavior -PlanId $PlanId `
        -ScopedFullDeferral:$ScopedFullDeferral -FrozenCommit $FrozenCommit `
        -Root $root -Repo $repo -Python $python -ReleaseTool $tool `
        -RemoteCheck -Fx $fx -Specs $specs -HealthTimeout $HealthTimeout -Command $command
} catch {
    Write-Host "INSTALL REFUSED: $($_.Exception.Message)"
    exit 1
}
exit $r.Code
