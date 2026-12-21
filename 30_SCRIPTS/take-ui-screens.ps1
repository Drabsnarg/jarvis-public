<#
.SYNOPSIS
  Builder tool (UI round D42; sphere round D45-D49): headless Edge screenshots of a dashboard on
  127.0.0.1 for CJ.

.DESCRIPTION
  Point it at a running dashboard on THIS PC, normally the throwaway demo
  (python -B 40_TESTS\demo_fullrun.py --port 8799). Only http://127.0.0.1:<port>/ is opened, with a
  throwaway Edge profile and Edge's background networking, sync, component updates and pings off.
  Each shot is one link (the page's # options open groups, a side tab, a node's overlay or an agent
  console tab, the light theme) saved as a PNG. The 3D sphere needs WebGL: headless Edge draws it in
  software (SwiftShader), so the stills show the picture, not its speed on the real graphics card.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File 30_SCRIPTS\take-ui-screens.ps1 -Port 8799 -Out 70_LOGS\sphere_screens
#>
param([ValidateRange(1024, 65535)][int]$Port = 8799, [Parameter(Mandatory = $true)][string]$Out,
      [string]$ProfileDir = (Join-Path $env:TEMP 'jx-ui-screens-profile'))
$ErrorActionPreference = 'Stop'
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
          "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $edge) { Write-Output 'REFUSED: Edge was not found'; exit 1 }
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)  # relative to this window's folder
$null = New-Item -ItemType Directory -Force -Path $Out
$base = "http://127.0.0.1:$Port/"
$all = 'aitools,grp:core,prospecting-manager,brain,grp:agents'
$shots = [ordered]@{
    '01_sphere_collapsed' = ''
    '02_sphere_expanded' = "#open=$all"
    '03_edit_layout' = "#open=grp:core,grp:agents&edit=1"
    '04_agent_overview' = '#node=agent:week-planner&overlay=1&tab=overview'
    '05_agent_tasks' = '#node=agent:week-planner&overlay=1&tab=tasks'
    '06_agent_grants' = '#node=agent:week-planner&overlay=1&tab=grants'
    '07_agent_schedule' = '#node=agent:week-planner&overlay=1&tab=schedule'
    '08_prospecting_manager' = '#node=prospecting-manager&overlay=1'
    '09_jarvis_chat' = '#drawer=chat'
    '10_settings' = '#drawer=settings'
    '11_agents_tab' = '#drawer=agents&open=grp:agents'
    '12_health' = "#drawer=health&open=$all"
    '13_node_overlay_brain' = '#open=brain&node=brain&overlay=1'
    '14_light_sphere' = "#open=$all&theme=light"
    '15_light_agent_console' = '#node=agent:week-planner&overlay=1&tab=grants&theme=light'
    '16_light_chat' = '#drawer=chat&theme=light'
}
foreach ($name in $shots.Keys) {
    $png = [IO.Path]::GetFullPath((Join-Path $Out "$name.png"))
    if (Test-Path -LiteralPath $png) { Remove-Item -LiteralPath $png }  # never report an old picture as new
    $url = $base + $shots[$name]
    $prof = Join-Path $ProfileDir $name  # a fresh throwaway profile per shot (a lingering Edge keeps one locked)
    $a = @('--headless=new', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', "--user-data-dir=$prof", '--no-first-run',
           '--disable-extensions', '--disable-background-networking', '--disable-sync', '--disable-component-update', '--no-pings',
           '--disable-default-apps', '--hide-scrollbars', '--window-size=1600,1000', '--virtual-time-budget=8000', "--screenshot=$png", $url)
    $null = & $edge @a 2>&1
    $until = (Get-Date).AddSeconds(30)  # Edge can finish the file a moment after it returns
    while (-not (Test-Path -LiteralPath $png) -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 300 }
    if (Test-Path -LiteralPath $png) { Write-Output ("SHOT {0} {1} bytes ({2})" -f $name, (Get-Item -LiteralPath $png).Length, $url) }
    else { Write-Output "MISSING $name ($url)" }
}
