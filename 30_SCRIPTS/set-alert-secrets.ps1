<#
.SYNOPSIS
  Store Jarvis's four alert secrets in Windows Credential Manager, typed with no echo
  (STEP4_DESIGN sections 3 and 9). CJ runs this once (and again to change one).

.DESCRIPTION
  Asks for your own email address, a Gmail app password, your ntfy topic and the Healthchecks.io
  ping URL. The ntfy topic works like a password: make one up FIRST (16-64 letters, digits, - or _),
  subscribe to it in the ntfy app on your phone, then type it here. This script never makes up or
  shows a topic (D30 #2). Each is read with Read-Host -AsSecureString, converted to UTF-8 bytes
  inside a small compiled helper and written straight to Credential Manager as
  "Jarvis/alert/<name>". Prints only "stored" or "not stored: <reason>" per item. Nothing is put
  in an environment variable, a file, the Jarvis database or a log. Writes nothing to T:.

.PARAMETER Only
  Set just one of: email, gmail_app_password, ntfy_topic, healthchecks_url.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\set-alert-secrets.ps1
#>
[CmdletBinding()]
param([ValidateSet('email', 'gmail_app_password', 'ntfy_topic', 'healthchecks_url')][string]$Only)

$repo = Split-Path -Parent $PSScriptRoot
$letter = $repo.Substring(0, 1)
$label = $null
try { $label = (Get-Volume -DriveLetter $letter -ErrorAction Stop).FileSystemLabel } catch { $label = $null }
if ($label -cne 'AITOOLS') {
    Write-Host ("STOP: drive {0}: has label '{1}', expected exactly 'AITOOLS'. Nothing was stored." -f $letter, $label) -ForegroundColor Red
    exit 1
}
. (Join-Path $PSScriptRoot 'jarvis-secrets-lib.ps1')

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

$names = $script:AlertSecretNames
if ($Only) { $names = @($Only) }
$bad = Invoke-AlertSecretsSetup -Names $names -Read { param($prompt) Read-Host -AsSecureString -Prompt $prompt } `
    -Writer { param($target, $secure) [JarvisCredWrite]::Write($target, $secure) }
if ($bad) { exit 1 }
exit 0
