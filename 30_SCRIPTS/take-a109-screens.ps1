<#
.SYNOPSIS
  Builder tool (A109 PART 3): headless Edge screenshots of the demo dashboard on 127.0.0.1, for the
  GUI polish's self-review (before/after pairs).

.DESCRIPTION
  Same rules as take-ui-screens.ps1: only http://127.0.0.1:<port>/ is opened, with a throwaway Edge
  profile per shot and Edge's background networking, sync, component updates and pings off. Point it
  at the throwaway demo: python -B 40_TESTS\demo_fullrun.py --port 8799 --chat-sample
  Each shot is one link (the page's # options) saved as <Out>\<name>.png. The 3D view is drawn in
  software (SwiftShader), so the stills show the picture, not its speed on the real graphics card.
  -Only takes a comma-separated subset of the shot names. -Width/-Height set the window (1600x1000;
  1280x800 checks the agent console's tab bar at 1280 px).

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File 30_SCRIPTS\take-a109-screens.ps1 -Port 8799 -Out 70_LOGS\a109_screens\after
#>
param([ValidateRange(1024, 65535)][int]$Port = 8799, [Parameter(Mandatory = $true)][string]$Out, [string]$Only = '',
      [int]$Width = 1600, [int]$Height = 1000, [int]$Budget = 9000,
      [string]$ProfileDir = (Join-Path $env:TEMP 'jx-a109-screens-profile'))
$ErrorActionPreference = 'Stop'
$edge = @("${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe", "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
          "$env:LOCALAPPDATA\Microsoft\Edge\Application\msedge.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $edge) { Write-Output 'REFUSED: Edge was not found'; exit 1 }
$Out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Out)
$repoRoot = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot)).TrimEnd('\') + '\'
if (-not $Out.StartsWith($repoRoot, [StringComparison]::OrdinalIgnoreCase)) { throw 'Screenshot output must stay inside this repository.' }
$ProfileDir = [IO.Path]::GetFullPath($ProfileDir)
if ((Split-Path -Leaf $ProfileDir) -notlike 'jx-*') { throw 'Screenshot profile folder must have a jx- name.' }
$null = New-Item -ItemType Directory -Force -Path $Out
$base = "http://127.0.0.1:$Port/"
$all = 'aitools,grp:core,prospecting-manager,brain,grp:agents'
$shots = [ordered]@{
    '01_sphere_collapsed' = ''
    '02_sphere_expanded' = "#open=$all"
    '03_node_closeup' = '#open=grp:core&node=grp:core'
    '04_particle_mid_edge' = '#open=grp:core,aitools&pulse=aitools-watcher,aitools'
    '05_agent_overview' = '#node=agent:week-planner&overlay=1&tab=overview'
    '06_agent_tab_scrolled' = '#node=agent:week-planner&overlay=1&tab=activity'
    '07_chat_streaming' = '#drawer=chat'
    '08_command_palette' = '#palette=agent'
    '09_settings_ai_brain' = '#drawer=settings'
    '10_light_sphere' = "#open=$all&theme=light"
    '11_light_agent_console' = '#node=agent:week-planner&overlay=1&tab=overview&theme=light'
    '12_light_chat' = '#drawer=chat&theme=light'
    '13_hover_focus' = "#open=$all&hover=grp:core"
}
$pick = @($Only.Split(',') | Where-Object { $_ })
foreach ($name in $shots.Keys) {
    if ($pick.Count -and $pick -notcontains $name) { continue }
    $png = [IO.Path]::GetFullPath((Join-Path $Out "$name.png"))
    if (Test-Path -LiteralPath $png) { Remove-Item -LiteralPath $png }  # never report an old picture as new
    $url = $base + $shots[$name]
    $prof = Join-Path $ProfileDir $name
    # a fresh profile per shot, so Edge never shows a cached older page (the folder is this script's own)
    if (Test-Path -LiteralPath $prof) {
        $resolvedProfile = (Resolve-Path -LiteralPath $prof).ProviderPath
        if ($resolvedProfile -ne [IO.Path]::GetFullPath($prof) -or
            -not $resolvedProfile.StartsWith($ProfileDir.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) -or
            ((Get-Item -LiteralPath $ProfileDir).Attributes -band [IO.FileAttributes]::ReparsePoint) -or
            ((Get-Item -LiteralPath $prof).Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Refused redirected screenshot profile.' }
        Remove-Item -LiteralPath $prof -Recurse -Force
    }
    $a = @('--headless=new', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', "--user-data-dir=$prof", '--no-first-run',
           '--disable-extensions', '--disable-background-networking', '--disable-sync', '--disable-component-update', '--no-pings',
           '--disable-default-apps', '--hide-scrollbars', "--window-size=$Width,$Height", "--virtual-time-budget=$Budget",
           "--screenshot=$png", $url)
    $null = & $edge @a 2>&1
    $until = (Get-Date).AddSeconds(30)
    while ((-not (Test-Path -LiteralPath $png) -or (Get-Item -LiteralPath $png).Length -eq 0) -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 300 }
    if ((Test-Path -LiteralPath $png) -and (Get-Item -LiteralPath $png).Length -gt 0) { Write-Output ("SHOT {0} {1} bytes ({2})" -f $name, (Get-Item -LiteralPath $png).Length, $url) }
    else { throw "MISSING $name ($url)" }
}
