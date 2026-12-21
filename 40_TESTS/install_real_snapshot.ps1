<#
  A108-01: a read-only snapshot of what install-jarvis.ps1 could change on this PC, for
  test_install_real_dryrun.py to compare before and after a real dry run. Prints one line per item:
  the C:\Jarvis top level, its releases (name, size, write time), where current points and the
  install logs; the Start menu, Desktop and Startup folders; every scheduled task's path and name
  and the JarvisEngine task's definition; the tray processes. C:\Jarvis\home and the engine's own
  logs are left out on purpose: a running JarvisEngine writes there all the time. Writes nothing.
  With -Dirs it prints only the three shortcut folders (start menu, desktop, startup).
#>
param([switch]$Dirs)

$menu = [Environment]::GetFolderPath('Programs')
$desk = [Environment]::GetFolderPath('Desktop')
$startup = [Environment]::GetFolderPath('Startup')
if ($Dirs) {
    Write-Output "MENU=$menu"; Write-Output "DESK=$desk"; Write-Output "STARTUP=$startup"
    exit 0
}
function Files([string]$tag, [string]$p, [switch]$Recurse) {
    if (-not (Test-Path -LiteralPath $p)) { Write-Output "$tag <none>"; return }
    Get-ChildItem -LiteralPath $p -Force -Recurse:$Recurse -ErrorAction SilentlyContinue | Sort-Object FullName | ForEach-Object {
        if ($_.PSIsContainer) { Write-Output "$tag $($_.FullName)\" }
        else { Write-Output ("{0} {1}|{2}|{3}" -f $tag, $_.FullName, $_.Length, $_.LastWriteTimeUtc.ToString('o')) }
    }
}
$root = 'C:\Jarvis'
if (Test-Path -LiteralPath $root) {
    Get-ChildItem -LiteralPath $root -Force | Sort-Object Name | ForEach-Object { Write-Output "JARVIS-TOP $($_.Name)" }
    $cur = Get-Item -LiteralPath (Join-Path $root 'current') -Force -ErrorAction SilentlyContinue
    if ($cur) { Write-Output "JARVIS-CURRENT $($cur.LinkType) $(@($cur.Target) -join ',')" }
    Files 'JARVIS-RELEASES' (Join-Path $root 'releases') -Recurse
    Get-ChildItem -LiteralPath (Join-Path $root 'logs') -Filter 'install_*' -Force -ErrorAction SilentlyContinue |
        Sort-Object Name | ForEach-Object { Write-Output "JARVIS-INSTALL-LOG $($_.Name)" }
} else { Write-Output 'JARVIS-TOP <none>' }
Files 'MENU' $menu -Recurse
Files 'DESK' $desk
Files 'STARTUP' $startup
Get-ScheduledTask -ErrorAction SilentlyContinue | Sort-Object TaskPath, TaskName | ForEach-Object { Write-Output "TASK $($_.TaskPath)$($_.TaskName)" }
if (Get-ScheduledTask -TaskName 'JarvisEngine' -ErrorAction SilentlyContinue) {
    $xml = Export-ScheduledTask -TaskName 'JarvisEngine' -ErrorAction SilentlyContinue
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $h = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes("$xml"))) -replace '-', ''
    Write-Output "TASK-JARVISENGINE-XML $h"
}
Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -like '*\20_SRC\jarvis_tray\jarvis-tray.ps1*' } | Sort-Object ProcessId |
    ForEach-Object { Write-Output "TRAY $($_.ProcessId)" }
exit 0
