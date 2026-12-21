<#
.SYNOPSIS
  Jarvis's tray icon (D37; 10_DOCS/INSTALLER_DESIGN.md section 3). Started at logon, as CJ, from
  the deployed release by the Startup shortcut the installer makes:
    powershell.exe -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass
        -File C:\Jarvis\current\20_SRC\jarvis_tray\jarvis-tray.ps1 -Python <python.exe>

.DESCRIPTION
  A green / amber / red (grey: unreadable) dot from Jarvis's own health, refreshed every 15 s
  through the read-only "tray-status" command. Menu: Open dashboard; Stop or Start dashboard (the
  core's per-service pause); Pause or Resume Jarvis (the kill switch, after a Yes/No question);
  Quit tray. One copy only. Needs no admin rights and changes nothing by itself.
#>
[CmdletBinding()]
param([string]$Root = 'C:\Jarvis', [Parameter(Mandatory = $true)][string]$Python, [int]$RefreshSeconds = 15)

. (Join-Path $PSScriptRoot 'jarvis-tray-lib.ps1')
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -ReferencedAssemblies System.Windows.Forms -TypeDefinition @'
using System;
using System.Windows.Forms;
using System.Runtime.InteropServices;
public sealed class JarvisHotkeyWindow : NativeWindow, IDisposable {
  [DllImport("user32.dll", SetLastError=true)] static extern bool RegisterHotKey(IntPtr h, int id, uint mod, uint key);
  [DllImport("user32.dll", SetLastError=true)] static extern bool UnregisterHotKey(IntPtr h, int id);
  const int ID=0x4A52, WM_HOTKEY=0x0312; public bool Pressed { get; private set; }
  public JarvisHotkeyWindow(){ CreateHandle(new CreateParams()); }
  public bool Register(uint mod,uint key){ return RegisterHotKey(Handle,ID,mod,key); }
  public bool Take(){ bool p=Pressed; Pressed=false; return p; }
  protected override void WndProc(ref Message m){ if(m.Msg==WM_HOTKEY && m.WParam.ToInt32()==ID) Pressed=true; base.WndProc(ref m); }
  public void Dispose(){ UnregisterHotKey(Handle,ID); DestroyHandle(); }
}
'@

$created = $false
$mutex = New-Object System.Threading.Mutex($true, 'Local\JarvisTray', [ref]$created)
if (-not $created) { exit 0 }  # one tray only

$paths = Get-JarvisTrayPaths -Root $Root -Python $Python
# A107-C02: each CLI call has one 30 s deadline and lets the UI run while it waits (DoEvents), so
# a stuck CLI never freezes the icon or its menu; the gate skips a tick or click that arrives meanwhile.
$runCli = { param([string[]]$a) Invoke-JarvisTrayCli -Paths $paths -Arguments $a -Idle { [System.Windows.Forms.Application]::DoEvents() } }
$gate = New-JarvisTrayGate
$openUrl = {
    param([string]$Path)
    $url = $paths.Url
    if ($Path) { $url += $Path }
    $cmd = Get-JarvisOpenCommand -Url $url -Edge (Find-JarvisEdge)
    if ($cmd.Arguments) { Start-Process -FilePath $cmd.File -ArgumentList $cmd.Arguments } else { Start-Process -FilePath $cmd.File }
}
$confirm = {
    param([string]$q)
    [System.Windows.Forms.MessageBox]::Show($q, 'Jarvis', 'YesNo', 'Question') -eq [System.Windows.Forms.DialogResult]::Yes
}

function New-Dot([string]$colour) {
    $rgb = @{ green = '#2E9E4F'; amber = '#E0A100'; red = '#D23B3B'; grey = '#8A8A8A' }[$colour]
    $bmp = New-Object System.Drawing.Bitmap 16, 16
    $g = [System.Drawing.Graphics]::FromImage($bmp)
    $g.SmoothingMode = 'AntiAlias'
    $brush = New-Object System.Drawing.SolidBrush ([System.Drawing.ColorTranslator]::FromHtml($rgb))
    $g.FillEllipse($brush, 1, 1, 14, 14)
    $g.Dispose(); $brush.Dispose()
    return [System.Drawing.Icon]::FromHandle($bmp.GetHicon())
}
$icons = @{}
foreach ($c in $script:JarvisTrayColours) { $icons[$c] = New-Dot $c }
# The project-owned multi-size ICO is also the installed app icon. Status remains in
# the tooltip and menu; a missing or malformed package asset keeps the old dots.
$brandPath = Join-Path $PSScriptRoot '..\jarvis_gui\static\jarvis.ico'
try {
    if (Test-Path -LiteralPath $brandPath -PathType Leaf) {
        $brandIcon = New-Object System.Drawing.Icon($brandPath)
        foreach ($c in $script:JarvisTrayColours) { $icons[$c] = $brandIcon }
    }
} catch { } # invalid ICO must not prevent the tray from starting

$tray = New-Object System.Windows.Forms.NotifyIcon
$menu = New-Object System.Windows.Forms.ContextMenuStrip
$tray.ContextMenuStrip = $menu
$tray.Icon = $icons['grey']
$tray.Text = 'Jarvis: reading status...'
$tray.Visible = $true
$script:state = $null
$script:hotkey = New-Object JarvisHotkeyWindow
$script:registeredShortcut = $null
$script:hotkeyStatus = 'unknown'
$script:conflictNotified = $false
$script:startupHandled = $false

function Set-TrayHotkey([string]$Shortcut) {
    if ($script:registeredShortcut -eq $Shortcut -and $script:hotkeyStatus -eq 'active') { return }
    $script:hotkey.Dispose()
    $script:hotkey = New-Object JarvisHotkeyWindow
    $spec = ConvertTo-JarvisHotkey $Shortcut
    $active = $false
    if ($spec) { $active = $script:hotkey.Register([uint32]$spec.Modifiers, [uint32]$spec.VirtualKey) }
    $status = if ($active) { 'active' } else { 'conflict' }
    $script:registeredShortcut = $Shortcut
    if ($status -ne $script:hotkeyStatus) {
        $script:hotkeyStatus = $status
        try { $null = & $runCli @('tray-shortcut-state', $status) } catch { }
        if (-not $active -and -not $script:conflictNotified) { $tray.ShowBalloonTip(5000, 'Jarvis shortcut unavailable', 'Windows reports this shortcut is in use. Open the command palette from the tray menu.', 'Warning'); $script:conflictNotified=$true }
    }
    if ($active) { $script:conflictNotified=$false }
}

function Update-Tray {
    $null = Invoke-JarvisTrayGated -Gate $gate -Work { Show-TrayState }
}

function Show-TrayState {
    $script:state = Get-JarvisTrayState -RunCli $runCli
    Set-TrayHotkey $script:state.Shortcut
    if (-not $script:startupHandled) {
        $script:startupHandled = $true
        if ($script:state.Startup -eq 'palette') { $tray.BalloonTipTitle='Jarvis'; $tray.BalloonTipText='Opening the command palette at startup.'; $tray.ShowBalloonTip(1500); Start-Sleep -Milliseconds 800; & $openUrl '#palette' }
    }
    $tray.Icon = $icons[$script:state.Colour]
    $tray.Text = Get-JarvisTrayTip -State $script:state
    $menu.Items.Clear()
    foreach ($item in Get-JarvisTrayMenu -State $script:state) {
        $mi = New-Object System.Windows.Forms.ToolStripMenuItem $item.Label
        $mi.Enabled = $item.Enabled
        $mi.Tag = $item.Id
        $mi.add_Click({
            param($sender, $e)
            $script:msg = $null
            $id = $sender.Tag
            if (-not (Invoke-JarvisTrayGated -Gate $gate -Work { $script:msg = Invoke-JarvisTrayAction -Id $id -State $script:state -RunCli $runCli -OpenUrl $openUrl -Confirm $confirm })) {
                $tray.ShowBalloonTip(3000, 'Jarvis', 'Jarvis is busy; try again in a moment.', 'Info')
                return
            }
            $msg = $script:msg
            if ($msg -eq 'quit') { [System.Windows.Forms.Application]::Exit(); return }
            $tray.ShowBalloonTip(3000, 'Jarvis', $msg, 'Info')
            Update-Tray
        })
        $null = $menu.Items.Add($mi)
    }
    # One claimed reminder per tray tick. Titles are the only task content shown here.
    try {
        $reminders = & $runCli @('task-reminders')
        if ($reminders.Code -eq 0 -and @($reminders.Lines).Count -gt 0) {
            $due = @(@($reminders.Lines)[-1] | ConvertFrom-Json)
            if ($due.Count -gt 0 -and $due[0].title) {
                # A mail notice from the inbox-watcher carries its own heading ("Mail: <rule>").
                $heading = if ($due[0].heading) { [string]$due[0].heading } else { 'Jarvis reminder' }
                $tray.ShowBalloonTip(10000, $heading, [string]$due[0].title, 'Info')
            }
        }
    } catch { }  # tray status remains available if reminder delivery is temporarily unavailable
}

$tray.add_MouseDoubleClick({ & $openUrl })
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = [Math]::Max(5, $RefreshSeconds) * 1000
$timer.add_Tick({ Update-Tray })
$hotkeyTimer = New-Object System.Windows.Forms.Timer
$hotkeyTimer.Interval = 200
$hotkeyTimer.add_Tick({ if ($script:hotkey.Take()) { & $openUrl '#palette' } })
Update-Tray
$timer.Start()
$hotkeyTimer.Start()
try {
    [System.Windows.Forms.Application]::Run()
} finally {
    $hotkeyTimer.Stop(); $hotkeyTimer.Dispose(); $script:hotkey.Dispose()
    $timer.Stop()
    $tray.Visible = $false
    $tray.Dispose()
    $mutex.ReleaseMutex()
}
