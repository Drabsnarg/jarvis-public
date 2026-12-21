<#
.SYNOPSIS
  Store one provider key in Windows Credential Manager, typed with no echo (D9, D25 #5). CJ runs this.

.DESCRIPTION
  Asks for the key with Read-Host -AsSecureString (nothing shows on screen), converts it to UTF-8
  bytes inside a small compiled helper without ever making a plain PowerShell string, writes it
  straight to Credential Manager as the generic credential "Jarvis/provider/<provider>", zeroes the
  buffers, and prints only "stored" or "not stored: <reason>".
  The key is never put in an environment variable, a file, the Jarvis database or a log.
  Writes nothing to T:. Works in Windows PowerShell 5.1 and PowerShell 7.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-provider-key.ps1 -Provider groq
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('groq', 'cerebras', 'openrouter')]
    [string]$Provider
)

$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent $PSScriptRoot

# The repo must be on the AITOOLS drive (case-sensitive label).
$letter = $repo.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was stored." -f $letter, $label) -ForegroundColor Red
    exit 1
}

$source = @'
using System;
using System.Runtime.InteropServices;
using System.Security;
using System.Text;

public static class JarvisCredWrite {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct CREDENTIAL {
        public int Flags; public int Type; public string TargetName; public string Comment;
        public long LastWritten; public int CredentialBlobSize; public IntPtr CredentialBlob;
        public int Persist; public int AttributeCount; public IntPtr Attributes;
        public string TargetAlias; public string UserName;
    }

    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "CredWriteW")]
    private static extern bool CredWrite(ref CREDENTIAL credential, int flags);

    // 0 = stored; -1 = empty; -2 = longer than 2560 bytes; otherwise the Win32 error number.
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
            if (size > 2560) { return -2; }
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
if (-not ('JarvisCredWrite' -as [type])) { Add-Type -TypeDefinition $source -Language CSharp }

$target = 'Jarvis/provider/' + $Provider
$secret = Read-Host -AsSecureString -Prompt ("Paste the {0} key (nothing will show)" -f $Provider)
try {
    $code = [JarvisCredWrite]::Write($target, $secret)
} finally {
    $secret.Dispose()
}
if ($code -eq 0) {
    Write-Host 'stored'
    exit 0
}
$why = switch ($code) { -1 { 'empty' } -2 { 'too long' } default { 'Windows error ' + $code } }
Write-Host ('not stored: ' + $why) -ForegroundColor Red
exit 1
