<#
.SYNOPSIS
  Create the Jarvis dev venv at C:\JarvisDev\venv with the exact pinned packages (D25 #1). CJ runs this once.

.DESCRIPTION
  1. Checks that this repo's drive is labelled exactly AITOOLS.
  2. Checks the venv destination (audit S2-4). Only C:\JarvisDev\venv is accepted; there is no
     option to choose another folder. Every existing part of that path, from C:\ down, must be a
     plain folder (no junction, symlink or mount point) whose final path is itself; it must be on
     the same volume as C:\ itself, identified by volume GUID and serial, never by letter or label
     alone; and that volume must not be, or partly match, an AITOOLS volume. If any of this cannot
     be read (an unknown volume, an unreadable label, an incomplete volume list), it stops.
  3. Checks Python 3.12.
  4. Checks the destination again, creates the venv (if missing), then checks that the venv's
     python.exe is a plain file at exactly C:\JarvisDev\venv\Scripts\python.exe before running it
     to install 30_SCRIPTS\requirements-dev-venv.txt with --no-deps --no-cache-dir (needs the
     internet for PyPI).
  5. Imports openpyxl and dotenv from the venv to confirm.
  Writes nothing to T:. Works in Windows PowerShell 5.1 and PowerShell 7.
  The checks are functions above the "# ---- main" line, so 40_TESTS\test_setup_dev_venv.ps1 can
  load and test them on disposable paths without running this script.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\setup-dev-venv.ps1
#>
[CmdletBinding()]
param(
    [string]$Python = 'python'
)

$ErrorActionPreference = 'Stop'
$ApprovedVenvDir = 'C:\JarvisDev\venv'
$repo = Split-Path -Parent $PSScriptRoot
$req = Join-Path $PSScriptRoot 'requirements-dev-venv.txt'

function Add-JarvisVenvNative {
    # Read-only Windows questions: a path's final location, a volume's identity, the AITOOLS volumes.
    if ('JarvisVenvNative' -as [type]) { return }
    $source = @'
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;

public static class JarvisVenvNative {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr CreateFileW(string name, uint access, uint share, IntPtr sa, uint disposition, uint flags, IntPtr template);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool CloseHandle(IntPtr h);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern uint GetFinalPathNameByHandleW(IntPtr h, StringBuilder buf, uint size, uint flags);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool GetVolumePathNameW(string path, StringBuilder buf, uint size);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool GetVolumeNameForVolumeMountPointW(string mount, StringBuilder buf, uint size);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool GetVolumeInformationW(string root, StringBuilder label, uint labelSize, out uint serial,
                                                     out uint maxLength, out uint flags, StringBuilder fs, uint fsSize);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern IntPtr FindFirstVolumeW(StringBuilder buf, uint size);
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    private static extern bool FindNextVolumeW(IntPtr h, StringBuilder buf, uint size);
    [DllImport("kernel32.dll", SetLastError = true)]
    private static extern bool FindVolumeClose(IntPtr h);
    [DllImport("kernel32.dll")]
    private static extern uint SetErrorMode(uint mode);

    private static readonly IntPtr Invalid = new IntPtr(-1);

    // The final path of an existing file or folder (links followed), or null.
    public static string FinalPath(string path) {
        // no access rights needed; share all; OPEN_EXISTING; FILE_FLAG_BACKUP_SEMANTICS (folders too)
        IntPtr h = CreateFileW(path, 0, 7, IntPtr.Zero, 3, 0x02000000, IntPtr.Zero);
        if (h == Invalid) { return null; }
        try {
            StringBuilder sb = new StringBuilder(1024);
            uint n = GetFinalPathNameByHandleW(h, sb, 1024, 0);
            if (n == 0 || n >= 1024) { return null; }
            string p = sb.ToString();
            if (p.StartsWith(@"\\?\UNC\")) { return @"\\" + p.Substring(8); }
            if (p.StartsWith(@"\\?\")) { return p.Substring(4); }
            return p;
        } finally { CloseHandle(h); }
    }

    private static string[] Info(string root) {
        StringBuilder label = new StringBuilder(261);
        StringBuilder fs = new StringBuilder(261);
        uint serial, maxLength, flags;
        uint old = SetErrorMode(1);  // no dialog for an empty drive
        try {
            if (!GetVolumeInformationW(root, label, 261, out serial, out maxLength, out flags, fs, 261)) { return null; }
        } finally { SetErrorMode(old); }
        return new string[] { label.ToString(), serial.ToString() };
    }

    // { volume GUID path, serial, label } of the volume holding an existing path, or null.
    public static string[] VolumeOf(string path) {
        StringBuilder mount = new StringBuilder(1024);
        if (!GetVolumePathNameW(path, mount, 1024)) { return null; }
        string root = mount.ToString();
        if (!root.EndsWith("\\")) { root += "\\"; }
        StringBuilder guid = new StringBuilder(64);
        if (!GetVolumeNameForVolumeMountPointW(root, guid, 64)) { return null; }
        string[] info = Info(root);
        if (info == null) { return null; }
        return new string[] { guid.ToString(), info[1], info[0] };
    }

    // Every volume labelled AITOOLS as { GUID path, serial, label }. Null, with the reason, unless the
    // list ends normally (ERROR_NO_MORE_FILES) and every volume's details could be read.
    public static string[][] AitoolsVolumes(out string reason) {
        reason = null;
        List<string[]> found = new List<string[]>();
        StringBuilder buf = new StringBuilder(64);
        IntPtr h = FindFirstVolumeW(buf, 64);
        if (h == Invalid) { reason = "listing volumes failed (Windows error " + Marshal.GetLastWin32Error() + ")"; return null; }
        try {
            while (true) {
                string[] info = Info(buf.ToString());
                if (info == null) { reason = "the details of volume " + buf.ToString() + " could not be read"; return null; }
                if (info[0] == "AITOOLS") { found.Add(new string[] { buf.ToString(), info[1], info[0] }); }
                if (!FindNextVolumeW(h, buf, 64)) {
                    int err = Marshal.GetLastWin32Error();
                    if (err != 18) { reason = "listing volumes stopped early (Windows error " + err + ")"; return null; }
                    break;
                }
            }
        } finally { FindVolumeClose(h); }
        return found.ToArray();
    }
}
'@
    Add-Type -TypeDefinition $source -Language CSharp
}

function New-JarvisVenvResolver {
    # The real answers. Tests pass their own hashtable with the same four entries.
    Add-JarvisVenvNative
    return @{
        Attributes     = {
            param($p)
            # The entry's own attributes (a link is not followed), or $null if it does not exist.
            try { return [System.IO.File]::GetAttributes($p) }
            catch {
                $e = $_.Exception
                if ($e -is [System.Management.Automation.MethodInvocationException] -and $e.InnerException) { $e = $e.InnerException }
                if ($e -is [System.IO.FileNotFoundException] -or $e -is [System.IO.DirectoryNotFoundException]) { return $null }
                throw
            }
        }
        FinalPath      = { param($p) [JarvisVenvNative]::FinalPath($p) }
        VolumeOf       = {
            param($p)
            $v = [JarvisVenvNative]::VolumeOf($p)
            if ($null -eq $v) { return $null }
            return [pscustomobject]@{ Guid = $v[0]; Serial = $v[1]; Label = $v[2] }
        }
        AitoolsVolumes = {
            $why = $null
            $rows = [JarvisVenvNative]::AitoolsVolumes([ref]$why)
            if ($null -eq $rows) { throw $why }
            return , @($rows | ForEach-Object { [pscustomobject]@{ Guid = $_[0]; Serial = $_[1]; Label = $_[2] } })
        }
    }
}

function Test-JarvisVenvPath {
    # $null if $Path is exactly $Approved and safe to create or use; otherwise the reason (fail closed).
    param([string]$Path, [string]$Approved, [hashtable]$Resolver)
    if ([string]::IsNullOrWhiteSpace($Path) -or [string]::IsNullOrWhiteSpace($Approved)) { return 'no venv folder was given' }
    if ($Path -match '^(\\\\|//)' -or $Path -notmatch '^[A-Za-z]:\\' -or $Path.IndexOf(':', 2) -ge 0) {
        return ("'{0}' is not a plain drive path" -f $Path)
    }
    try {
        $full = [System.IO.Path]::GetFullPath($Path).TrimEnd('\')
        $want = [System.IO.Path]::GetFullPath($Approved).TrimEnd('\')
    } catch { return ("'{0}' is not a usable path" -f $Path) }
    if ($full -ne $want) { return ("only {0} is allowed (got {1})" -f $Approved, $Path) }

    # Every existing part, from the drive root down: a plain folder, never a link.
    $root = [System.IO.Path]::GetPathRoot($full)
    $deepest = $root
    $cur = $root
    foreach ($part in ($full.Substring($root.Length).Split('\') | Where-Object { $_ })) {
        $cur = [System.IO.Path]::Combine($cur, $part)
        try { $attr = & $Resolver.Attributes $cur } catch { return ("{0} could not be checked ({1})" -f $cur, $_.Exception.Message) }
        if ($null -eq $attr) { break }
        if ($attr -band [System.IO.FileAttributes]::ReparsePoint) { return ("{0} is a link or junction" -f $cur) }
        if (-not ($attr -band [System.IO.FileAttributes]::Directory)) { return ("{0} is not a folder" -f $cur) }
        $deepest = $cur
    }
    $final = & $Resolver.FinalPath $deepest
    if ($null -eq $final -or $final.TrimEnd('\') -ne $deepest.TrimEnd('\')) {
        return ("{0} resolves elsewhere ({1})" -f $deepest, $final)
    }

    # Volume identity, not the letter: the same volume as the drive root itself, and not AITOOLS.
    $vol = & $Resolver.VolumeOf $deepest
    $rootVol = & $Resolver.VolumeOf $root
    foreach ($v in @(@($deepest, $vol), @($root, $rootVol))) {
        $o = $v[1]
        if ($null -eq $o -or [string]::IsNullOrEmpty($o.Guid) -or $null -eq $o.Serial -or $null -eq $o.Label) {
            return ("the volume of {0} cannot be identified" -f $v[0])
        }
    }
    if ($vol.Guid -ne $rootVol.Guid -or "$($vol.Serial)" -ne "$($rootVol.Serial)") {
        return ("{0} is not on the same volume as {1}" -f $deepest, $root)
    }
    if ($vol.Label -ceq 'AITOOLS') { return 'the destination volume is labelled AITOOLS' }
    try { $aitools = & $Resolver.AitoolsVolumes } catch { return ("the volume list could not be read ({0})" -f $_.Exception.Message) }
    if ($null -eq $aitools) { return 'the volume list could not be read' }
    foreach ($a in $aitools) {
        if ($a.Guid -eq $vol.Guid -or "$($a.Serial)" -eq "$($vol.Serial)") {
            return 'the destination is on the AITOOLS volume (matched by volume GUID or serial)'
        }
    }
    return $null
}

function Test-JarvisVenvPython {
    # $null if the venv's python.exe is a plain file at exactly <Approved>\Scripts\python.exe.
    param([string]$VenvDir, [string]$Approved, [hashtable]$Resolver)
    $why = Test-JarvisVenvPath -Path $VenvDir -Approved $Approved -Resolver $Resolver
    if ($why) { return $why }
    $scripts = [System.IO.Path]::Combine([System.IO.Path]::GetFullPath($Approved), 'Scripts')
    $py = [System.IO.Path]::Combine($scripts, 'python.exe')
    foreach ($p in @($scripts, $py)) {
        try { $attr = & $Resolver.Attributes $p } catch { return ("{0} could not be checked ({1})" -f $p, $_.Exception.Message) }
        if ($null -eq $attr) { return ("{0} does not exist" -f $p) }
        if ($attr -band [System.IO.FileAttributes]::ReparsePoint) { return ("{0} is a link or junction" -f $p) }
        $isDir = [bool]($attr -band [System.IO.FileAttributes]::Directory)
        if (($p -eq $scripts) -ne $isDir) { return ("{0} is not the expected kind of entry" -f $p) }
    }
    $final = & $Resolver.FinalPath $py
    if ($null -eq $final -or $final -ne $py) { return ("{0} resolves elsewhere ({1})" -f $py, $final) }
    return $null
}

function Stop-Setup([string]$Why) {
    Write-Host ("STOP: {0}. Nothing more was done." -f $Why) -ForegroundColor Red
    exit 1
}

# ---- main (everything above only defines things; the tests load those definitions without running this part)

# 1. The repo must be on the AITOOLS drive (case-sensitive label).
$letter = $repo.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was done." -f $letter, $label) -ForegroundColor Red
    exit 1
}

# 2. The venv goes only to C:\JarvisDev\venv, a plain path on C:'s own volume, never AITOOLS.
$resolver = New-JarvisVenvResolver
$why = Test-JarvisVenvPath -Path $ApprovedVenvDir -Approved $ApprovedVenvDir -Resolver $resolver
if ($why) { Stop-Setup $why }

# Work from C:\ so nothing is written next to the repo; no bytecode next to the code.
Set-Location 'C:\'
$env:PYTHONDONTWRITEBYTECODE = '1'
$env:PIP_DISABLE_PIP_VERSION_CHECK = '1'

# 3. Python 3.12.
$ver = & $Python -c "import sys; print('%d.%d' % sys.version_info[:2])"
if ($LASTEXITCODE -ne 0) { Stop-Setup ("'{0}' did not run. Install Python 3.12 and try again" -f $Python) }
if ($ver.Trim() -ne '3.12') { Stop-Setup ("Python {0} found; this venv is pinned for 3.12" -f $ver.Trim()) }

# 4. Create the venv (checked again right before), then check its python before running it.
$venvPython = [System.IO.Path]::Combine($ApprovedVenvDir, 'Scripts\python.exe')
if (-not (Test-Path -LiteralPath $venvPython)) {
    $why = Test-JarvisVenvPath -Path $ApprovedVenvDir -Approved $ApprovedVenvDir -Resolver $resolver
    if ($why) { Stop-Setup $why }
    & $Python -m venv $ApprovedVenvDir
    if ($LASTEXITCODE -ne 0) { Stop-Setup 'creating the venv failed' }
    Write-Host ("Created {0}" -f $ApprovedVenvDir)
} else {
    Write-Host ("Using the existing venv {0}" -f $ApprovedVenvDir)
}
$why = Test-JarvisVenvPython -VenvDir $ApprovedVenvDir -Approved $ApprovedVenvDir -Resolver $resolver
if ($why) { Stop-Setup $why }
& $venvPython -m pip install --no-deps --no-cache-dir --require-virtualenv -r $req
if ($LASTEXITCODE -ne 0) { Stop-Setup 'installing the pinned packages failed' }

# 5. Confirm.
& $venvPython -B -c "import openpyxl, dotenv, importlib.metadata as m; print('openpyxl', openpyxl.__version__, '| python-dotenv', m.version('python-dotenv'))"
if ($LASTEXITCODE -ne 0) { Stop-Setup 'the packages do not import' }

Write-Host ''
Write-Host 'Done. Next, the old tracker tests against a real spreadsheet:' -ForegroundColor Green
Write-Host ("  {0} -B -m unittest discover -s {1}\40_TESTS\legacy -t {1}\40_TESTS -v" -f $venvPython, $repo)
exit 0
