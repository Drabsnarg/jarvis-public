<#
.SYNOPSIS
  Make Jarvis's backup key, store it in Windows Credential Manager and show its recovery key ONCE
  (D30). CJ runs this once, before the first backup.

.DESCRIPTION
  Makes 32 random bytes with the system's cryptographic random source and stores them (as base64)
  in Credential Manager as "Jarvis/backup/key". Then it shows the same text ONE time as your
  RECOVERY KEY: save it in your password manager right away. Without it, a backup cannot be opened
  on another PC or after Credential Manager is lost. This is the only place Jarvis ever shows a
  secret (D30 #1). The key is never written to a file, an environment variable, the Jarvis database
  or a log. If a key already exists it is kept and nothing is shown, unless you pass -Replace
  (backups made with the old key then need the OLD recovery key). Writes nothing to T:.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-backup-key.ps1
#>
[CmdletBinding()]
param([switch]$Replace)

$repo = Split-Path -Parent $PSScriptRoot
$letter = $repo.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was stored." -f $letter, $label) -ForegroundColor Red
    exit 1
}
. (Join-Path $PSScriptRoot 'jarvis-backup-lib.ps1')

$source = @'
using System;
using System.Runtime.InteropServices;
using System.Security;
using System.Text;

public static class JarvisBackupCred {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct CREDENTIAL {
        public int Flags; public int Type; public string TargetName; public string Comment;
        public long LastWritten; public int CredentialBlobSize; public IntPtr CredentialBlob;
        public int Persist; public int AttributeCount; public IntPtr Attributes;
        public string TargetAlias; public string UserName;
    }

    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "CredWriteW")]
    private static extern bool CredWrite(ref CREDENTIAL credential, int flags);
    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "CredReadW")]
    private static extern bool CredRead(string target, int type, int flags, out IntPtr credential);
    [DllImport("advapi32.dll")]
    private static extern void CredFree(IntPtr buffer);

    // True if a credential with this name exists (its value is not read out).
    public static bool Exists(string target) {
        IntPtr p;
        if (!CredRead(target, 1, 0, out p)) { return false; }
        CredFree(p);
        return true;
    }

    // 0 = stored; -1 = empty; otherwise the Win32 error number.
    public static int Write(string target, SecureString secret) {
        if (secret == null || secret.Length == 0) { return -1; }
        IntPtr bstr = IntPtr.Zero; IntPtr blob = IntPtr.Zero;
        char[] chars = null; byte[] bytes = null; int size = 0;
        try {
            bstr = Marshal.SecureStringToGlobalAllocUnicode(secret);
            chars = new char[secret.Length];
            Marshal.Copy(bstr, chars, 0, chars.Length);
            bytes = Encoding.UTF8.GetBytes(chars);
            size = bytes.Length;
            blob = Marshal.AllocHGlobal(size);
            Marshal.Copy(bytes, 0, blob, size);
            CREDENTIAL c = new CREDENTIAL();
            c.Type = 1;               // CRED_TYPE_GENERIC
            c.TargetName = target;
            c.CredentialBlobSize = size;
            c.CredentialBlob = blob;
            c.Persist = 2;            // CRED_PERSIST_LOCAL_MACHINE
            c.UserName = "jarvis";
            if (!CredWrite(ref c, 0)) { return Marshal.GetLastWin32Error(); }
            return 0;
        } finally {
            if (chars != null) { Array.Clear(chars, 0, chars.Length); }
            if (bytes != null) { Array.Clear(bytes, 0, bytes.Length); }
            if (blob != IntPtr.Zero) { Marshal.Copy(new byte[size], 0, blob, size); Marshal.FreeHGlobal(blob); }
            if (bstr != IntPtr.Zero) { Marshal.ZeroFreeGlobalAllocUnicode(bstr); }
        }
    }
}
'@
if (-not ('JarvisBackupCred' -as [type])) { Add-Type -TypeDefinition $source -Language CSharp }

$r = Set-JarvisBackupKey -Replace:$Replace -Exists { [JarvisBackupCred]::Exists('Jarvis/backup/key') } `
    -Writer { param($target, $secure) [JarvisBackupCred]::Write($target, $secure) }
Write-Host ("backup key: {0}" -f $r.Status)
if ($r.Status -ne 'stored') { exit 1 }
Write-Host ''
Write-Host 'YOUR RECOVERY KEY (shown only this once; save it in your password manager now):' -ForegroundColor Yellow
Write-Host $r.RecoveryKey
Write-Host ''
Write-Host 'Without it a backup cannot be opened on another PC. Close this window when it is saved.'
$r = $null
exit 0
