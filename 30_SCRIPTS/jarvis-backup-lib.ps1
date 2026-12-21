<#
  Functions for set-backup-key.ps1 and restore-jarvis.ps1 (D30; STEP4_DESIGN section 14).
  Dot-source only; defining these functions does nothing. Windows PowerShell 5.1 and PowerShell 7.
  It loads the deploy library (guarded folders, the checked start) and the backup cipher
  (20_SRC\jarvis_engine\backup_crypto.ps1, functions only).

  The key: 32 random bytes as base64 in Credential Manager ("Jarvis/backup/key"). The recovery
  key CJ saves is that same base64 text; it is shown once, by set-backup-key.ps1 only (D30 #1).

  Restore (fail-fast, "RESTORE FAILED (<step>): <why>"): X0 inputs and the guard; X1 the check
  code is verified BEFORE anything is written (a wrong key or a changed file stops here and nothing
  is changed); X2 decrypt into a guarded work folder; X3 unpack and integrity-check jarvis.db;
  X4 stop Jarvis (checked), then wait for every Jarvis Python program that can hold the database
  (the core's helpers end a moment after the task; a stray dashboard or `jarvis` command) and stop
  the ones still running (A108-02); X5 the R3 restore (the live DB, WAL and SHM moved aside, never
  deleted; a held file is waited for, and on any failure the previous set is put back);
  X5b one "restored from <file> at <time>" row in the restored database (S4B-06; never a fake backup
  record); X6 start and wait for core_start of the current release. The plain work files are deleted
  at the end. A108-02: once Jarvis was stopped, ANY failure starts it again on the database it has
  and the report says so truthfully; Jarvis is never left stopped by a failed restore.
#>

. (Join-Path $PSScriptRoot 'jarvis-deploy-lib.ps1')
. (Join-Path (Split-Path -Parent $PSScriptRoot) '20_SRC\jarvis_engine\backup_crypto.ps1')

$script:BackupKeyTarget = 'Jarvis/backup/key'

function New-JarvisBackupKeyText {
    <# 32 bytes from the system's cryptographic random source, as base64 (44 characters). #>
    $b = New-Object byte[] 32
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($b) } finally { $rng.Dispose() }
    try { return [Convert]::ToBase64String($b) } finally { [Array]::Clear($b, 0, 32) }
}

function Set-JarvisBackupKey {
    <# Make and store a new key. $Exists() says whether one is stored; $Writer(target, secure)
       returns 0 on success. Returns @{ Status; RecoveryKey } - RecoveryKey only when stored now.
       An existing key is never replaced without -Replace (old backups need the old key). #>
    param([scriptblock]$Exists, [scriptblock]$Writer, [switch]$Replace)
    if ((& $Exists) -and -not $Replace) {
        return @{ Status = 'not stored: a backup key already exists (keep it; use -Replace only if you are sure)'; RecoveryKey = $null }
    }
    $text = New-JarvisBackupKeyText
    $secure = New-Object System.Security.SecureString
    foreach ($c in $text.ToCharArray()) { $secure.AppendChar($c) }
    $secure.MakeReadOnly()
    try { $code = & $Writer $script:BackupKeyTarget $secure } finally { $secure.Dispose() }
    if ($code -ne 0) { return @{ Status = "not stored: Windows error $code"; RecoveryKey = $null } }
    return @{ Status = 'stored'; RecoveryKey = $text }
}

function ConvertFrom-JarvisKeyText([string]$Text) {
    <# The 32-byte key from its base64 text, or $null. #>
    try { $k = [Convert]::FromBase64String(("$Text").Trim()) } catch { return $null }
    if ($k.Length -ne 32) { return $null }
    return , $k
}

function Remove-JarvisWorkFolder([string]$Root, [string]$Work) {
    <# Delete a restore work folder this script made, only if it is <Root>\restore-work\<stamp>. #>
    $full = [System.IO.Path]::GetFullPath($Work)
    $base = [System.IO.Path]::GetFullPath((Join-Path $Root 'restore-work')).TrimEnd('\') + '\'
    if ($full.StartsWith($base, [StringComparison]::OrdinalIgnoreCase) -and (Test-Path -LiteralPath $full)) {
        foreach ($f in Get-ChildItem -LiteralPath $full -Force) {
            if ($f.Attributes -band [IO.FileAttributes]::ReparsePoint) { return }
        }
        Remove-Item -LiteralPath $full -Recurse -Force -ErrorAction SilentlyContinue
    }
}

function ConvertFrom-JarvisProcessCommandLine([string]$CommandLine) {
    # Windows' parser, also handles the multiline -c launcher and quoted paths with spaces.
    if (-not ('Jarvis.ProcessArgv' -as [type])) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
namespace Jarvis {
 public static class ProcessArgv {
  [DllImport("shell32.dll", SetLastError=true, CharSet=CharSet.Unicode)]
  static extern IntPtr CommandLineToArgvW(string cmd, out int count);
  [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr ptr);
  public static string[] Parse(string cmd) {
   int n; IntPtr p = CommandLineToArgvW(cmd, out n);
   if (p == IntPtr.Zero) return new string[0];
   try { string[] a = new string[n]; for(int i=0;i<n;i++) a[i]=Marshal.PtrToStringUni(Marshal.ReadIntPtr(p,i*IntPtr.Size)); return a; }
   finally { LocalFree(p); }
  }
 }
}
"@
    }
    return , ([Jarvis.ProcessArgv]::Parse($CommandLine))
}

function Test-JarvisDbHolderIdentity {
    param([string]$Root, $Process)
    if (-not $Process.CommandLine -or -not $Process.ExecutablePath -or -not $Process.CreationDate) { return $false }
    try {
        $a = ConvertFrom-JarvisProcessCommandLine $Process.CommandLine
        if ($a.Count -lt 4 -or $a[0] -ine $Process.ExecutablePath -or
            [IO.Path]::GetFileName($a[0]) -notin @('python.exe', 'pythonw.exe')) { return $false }
        $r = [IO.Path]::GetFullPath($Root).TrimEnd('\')
        $i = 1
        while ($i -lt $a.Count -and $a[$i] -cin @('-I', '-B')) { $i++ }
        $service = $a[$i] -ceq '-c'
        if ($service) {
            # Only the exact fixed launcher, code-root and registered service identity qualify.
            if ($i -ne 3 -or $a[1] -cne '-I' -or $a[2] -cne '-B' -or $a.Count -lt 9) { return $false }
            $code = $a[$i+2]
        } else {
            $entry = $a[$i]
            if ($entry -inotmatch '\\20_SRC\\jarvis_engine\\run_jarvis\.py$') { return $false }
            $code = $entry.Substring(0, $entry.Length - '\jarvis_engine\run_jarvis.py'.Length)
        }
        # An exact current or a single release directory, with no relative components/look-alikes.
        $pattern = '^' + [regex]::Escape($r) + '\\(?:current|releases\\[A-Za-z0-9._-]+)\\20_SRC$'
        if ($code -inotmatch $pattern -or [IO.Path]::GetFullPath($code) -ine $code) { return $false }
        if ($service) {
            $source = [IO.File]::ReadAllText((Join-Path $code 'jarvis_engine\launcher.py')).Replace("`r`n", "`n")
            $m = [regex]::Match($source, '(?s)\nBOOT = r"""(.*?)"""')
            if (-not $m.Success -or $a[$i+1].Replace("`r`n", "`n") -cne $m.Groups[1].Value) { return $false }
            $names = @('jarvis_engine,jarvis_gui,jarvis_services', 'jarvis_engine,jarvis_services')
            if ($a[$i+3] -cnotin $names -or $a[$i+4] -cnotin @(
                'jarvis_services.dashboard', 'jarvis_services.aitools_watcher', 'jarvis_services.acceptance_fixture',
                'jarvis_services.prospecting_manager', 'jarvis_services.site_finder', 'jarvis_services.sample_maker',
                'jarvis_services.research_agent')) { return $false }
            $tail = $i + 5
        } else { $tail = $i + 1 }
        $homes = @(for ($j=$tail; $j -lt $a.Count; $j++) { if ($a[$j] -ceq '--home' -and $j+1 -lt $a.Count) { $a[$j+1] } })
        return $homes.Count -eq 1 -and $homes[0] -ieq "$r\home"
    } catch { return $false } # unreadable/ambiguous identity: never select for forced termination
}

function Get-JarvisDbHolderProcess {
    # Read-only identity selection, never a substring search of arbitrary arguments.
    param([string]$Root)
    $out = @()
    foreach ($p in @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'" -ErrorAction SilentlyContinue)) {
        if ($p.ProcessId -eq $PID -or -not (Test-JarvisDbHolderIdentity -Root $Root -Process $p)) { continue }
        $out += [pscustomobject]@{ Id = [int]$p.ProcessId; Name = [string]$p.Name;
            CreationDate = $p.CreationDate; CommandLine = $p.CommandLine; ExecutablePath = $p.ExecutablePath }
    }
    return , $out
}

function Stop-JarvisDbHolderProcess {
    param([string]$Root, $Selected)
    # Re-read immediately before stopping: a PID may have been reused during the grace period.
    $p = @(Get-CimInstance Win32_Process -Filter "ProcessId = $($Selected.Id)" -ErrorAction SilentlyContinue)
    if ($p.Count -ne 1 -or $p[0].ProcessId -ne $Selected.Id -or
        $p[0].CreationDate -ne $Selected.CreationDate -or $p[0].CommandLine -cne $Selected.CommandLine -or
        $p[0].ExecutablePath -ine $Selected.ExecutablePath) { return }
    if (Test-JarvisDbHolderIdentity -Root $Root -Process $p[0]) {
        Stop-Process -Id $Selected.Id -Force -ErrorAction SilentlyContinue
    }
}

function Stop-JarvisDbHolders {
    <# A108-02: after the task stopped, wait up to -GraceSeconds for Jarvis's own programs to end by
       themselves (the core's helpers are ended by Windows when the core's job closes), then stop
       the ones still running and wait up to -GraceSeconds again. Returns "name (pid N)" for each one
       still running at the end (empty = free). -List and -Kill are injected by tests. #>
    param([string]$Root, [int]$GraceSeconds = 15, [scriptblock]$List, [scriptblock]$Kill)
    if (-not $List) { $List = { param($r) Get-JarvisDbHolderProcess -Root $r } }
    if (-not $Kill) { $Kill = { param($id, $selected) Stop-JarvisDbHolderProcess -Root $Root -Selected $selected } }
    foreach ($round in 1, 2) {
        $end = (Get-Date).AddSeconds($GraceSeconds)
        while ($true) {
            $left = @(foreach ($x in @(& $List $Root)) { foreach ($y in @($x)) { if ($y) { $y } } })
            if ($left.Count -eq 0) { return , @() }
            if ((Get-Date) -gt $end) { break }
            Start-Sleep -Milliseconds 250
        }
        if ($round -eq 1) { foreach ($p in $left) { $null = & $Kill $p.Id $p } }
    }
    return , @($left | ForEach-Object { '{0} (pid {1})' -f $_.Name, $_.Id })
}

function Invoke-JarvisRestore {
    param([string]$File, [byte[]]$Key, [string]$Root, [string]$Python, [string]$ReleaseTool,
          [scriptblock]$StopEngine, [scriptblock]$StartEngine, [int]$HealthTimeout = 60, [switch]$TestRoot,
          [scriptblock]$StopHolders, [int]$DbWait = 30)
    # X0 inputs
    $why = Test-JarvisDeployRoot -Root $Root -TestRoot:$TestRoot
    if ($why) { Stop-JarvisStep 'RESTORE' 'X0 inputs' $why }
    $why = Test-JarvisGuard -Python $Python -ReleaseTool $ReleaseTool -Root $Root
    if ($why) { Stop-JarvisStep 'RESTORE' 'X0 inputs' $why }
    if ($null -eq $Key -or $Key.Length -ne 32) { Stop-JarvisStep 'RESTORE' 'X0 inputs' 'no usable key (32 bytes)' }
    if (-not $File -or -not (Test-Path -LiteralPath $File -PathType Leaf)) { Stop-JarvisStep 'RESTORE' 'X0 inputs' "no backup file at $File" }
    # X1 the check code, before anything is written
    $bytes = [IO.File]::ReadAllBytes($File)
    $why = Test-JvTag -Master $Key -File $bytes
    if ($why) { Stop-JarvisStep 'RESTORE' 'X1 check' "$why; nothing was changed" }
    $c = Invoke-JarvisPy $Python @($ReleaseTool, 'current', '--root', $Root)
    if ($c.Code -ne 0 -or -not $c.Last) { Stop-JarvisStep 'RESTORE' 'X1 check' "no current release to restart ($($c.Last)); nothing was changed" }
    $cur = $c.Last
    # X2 decrypt into a guarded work folder
    $work = Join-Path $Root ('restore-work\' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-JarvisFolder -Python $Python -ReleaseTool $ReleaseTool -Root $Root -Path $work -What 'RESTORE' -Step 'X2 decrypt'
    try {
        $plain = Unprotect-JvBytes -Master $Key -File $bytes
        $zip = Join-Path $work 'bundle.zip'
        $fs = New-Object System.IO.FileStream($zip, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        try { $fs.Write($plain, 0, $plain.Length) } finally { $fs.Dispose(); [Array]::Clear($plain, 0, $plain.Length) }
        # X3 unpack and check the database
        $managerRecovery = Join-Path $PSScriptRoot 'manager-recovery.py'
        $u = Invoke-JarvisPy $Python @($managerRecovery, 'unpack', '--bundle', $zip, '--work', $work, '--root', $Root)
        if ($u.Code -ne 0 -or $u.Last -notlike 'UNPACKED ok *') { Stop-JarvisStep 'RESTORE' 'X3 unpack' "$($u.Last); nothing was changed" }
        # X4 stop Jarvis, then every Jarvis program that can still hold the database (A108-02)
        if (-not $StopHolders) { $StopHolders = { param($r) Stop-JarvisDbHolders -Root $r } }
        # From the stop on, any failure starts Jarvis again before it is reported (A108-02).
        try {
            try { $null = & $StopEngine } catch { Stop-JarvisStep 'RESTORE' 'X4 stop' "$($_.Exception.Message); nothing was changed" }
            $left = @(foreach ($x in @(& $StopHolders $Root)) { foreach ($y in @($x)) { if ($y) { "$y" } } })
            if ($left.Count) { Stop-JarvisStep 'RESTORE' 'X4 stop' "still running after being stopped: $($left -join ', '); nothing was changed" }
            # X5 R3: move the live set aside, put the copy in, check it (the previous set goes back on failure)
            $r = Invoke-JarvisPy $Python @($managerRecovery, 'restore', '--work', $work,
                                           '--tag', $cur, '--root', $Root, '--wait', "$DbWait")
            if ($r.Code -ne 0) { Stop-JarvisStep 'RESTORE' 'X5 restore' "$($r.Last)" }
        } catch {
            $why = $_.Exception.Message
            $s = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ (Join-Path $Root 'home') -Tag $cur `
                -StartEngine $StartEngine -HealthTimeout $HealthTimeout
            if ($s -eq '') { throw "$why. Jarvis was started again and reported in." }
            if ($s -eq 'not_installed') { throw "$why. Jarvis has no logon task here, so nothing was started." }
            throw "$why. Jarvis could NOT be started again ($s): start it from the tray or with Start-ScheduledTask JarvisEngine."
        }
        # X5b S4B-06: one truthful "restored from <file> at <time>" row in the restored database (never
        # a backup record: its backup history stays as it was in the copy). A failure here is reported.
        $n = Invoke-JarvisPy $Python @($ReleaseTool, 'note-restore', '--home', (Join-Path $Root 'home'), '--file',
                                       (Split-Path -Leaf $File), '--root', $Root)
        $note = "the restore could not be noted in Jarvis's records ($($n.Last))"
        if ($n.Code -eq 0 -and $n.Last -like 'NOTED restored from=* at *') { $note = $n.Last.Substring(6) }
        # X6 start and confirm
        $s = Invoke-JarvisStartCheck -Python $Python -ReleaseTool $ReleaseTool -Home_ (Join-Path $Root 'home') -Tag $cur `
            -StartEngine $StartEngine -HealthTimeout $HealthTimeout
        if ($s -and $s -ne 'not_installed') { Stop-JarvisStep 'RESTORE' 'X6 start' "$s; the database WAS restored ($($r.Last))" }
        return [pscustomobject]@{ Release = $cur; Restored = $r.Last; Started = ($s -eq ''); Note = $note }
    } finally {
        Remove-JarvisWorkFolder -Root $Root -Work $work
    }
}
