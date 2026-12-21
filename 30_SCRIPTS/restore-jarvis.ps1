<#
.SYNOPSIS
  Put an encrypted Jarvis backup back (D30; STEP4_DESIGN section 14). CJ runs this.

.DESCRIPTION
  Checks the backup's check code with your key BEFORE anything is written (a wrong key or a
  changed file stops here and nothing changes), decrypts it into a work folder under C:\Jarvis,
  takes the database out and checks it, stops Jarvis and waits for (or stops) every Jarvis program
  that can still hold the database (A108-02; a program that holds it anyway is named), moves the
  live database files aside into
  C:\Jarvis\backups\rolled-back_<release>_<time> (never deletes them), puts the backup's database
  in, checks it, notes "restored from <file> at <time>" in Jarvis's records (S4B-06), starts
  Jarvis again and waits until it reports in. If anything fails after Jarvis was stopped, the
  previous database stays (or is put back) and Jarvis is started again; the message says so
  truthfully. The plain work files are
  deleted at the end. The key comes from Credential Manager, or with -UseRecoveryKey you type the
  recovery key you saved (nothing shows). Writes only under C:\Jarvis.

.PARAMETER File
  The backup to restore, for example C:\JarvisBackup\jarvis-backup-20261021-020000.jvbk.

.EXAMPLE
  powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\restore-jarvis.ps1 -File C:\JarvisBackup\jarvis-backup-20261021-020000.jvbk
#>
[CmdletBinding()]
param([Parameter(Mandatory = $true)][string]$File, [switch]$UseRecoveryKey)

$backupFile = $File
. (Join-Path $PSScriptRoot 'jarvis-backup-lib.ps1')
$python = (Get-Command python.exe -ErrorAction Stop).Source

$source = @'
using System;
using System.Runtime.InteropServices;
using System.Text;

public static class JarvisBackupKeyRead {
    [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
    private struct CREDENTIAL {
        public int Flags; public int Type; public string TargetName; public string Comment;
        public long LastWritten; public int CredentialBlobSize; public IntPtr CredentialBlob;
        public int Persist; public int AttributeCount; public IntPtr Attributes;
        public string TargetAlias; public string UserName;
    }
    [DllImport("advapi32.dll", SetLastError = true, CharSet = CharSet.Unicode, EntryPoint = "CredReadW")]
    private static extern bool CredRead(string target, int type, int flags, out IntPtr credential);
    [DllImport("advapi32.dll")]
    private static extern void CredFree(IntPtr buffer);

    // The 32-byte key decoded from the stored base64 text, or null.
    public static byte[] Read(string target) {
        IntPtr p;
        if (!CredRead(target, 1, 0, out p)) { return null; }
        try {
            CREDENTIAL c = (CREDENTIAL)Marshal.PtrToStructure(p, typeof(CREDENTIAL));
            byte[] blob = new byte[c.CredentialBlobSize];
            Marshal.Copy(c.CredentialBlob, blob, 0, blob.Length);
            try {
                byte[] key = Convert.FromBase64String(Encoding.ASCII.GetString(blob).Trim());
                return key.Length == 32 ? key : null;
            } catch (FormatException) { return null; }
            finally { Array.Clear(blob, 0, blob.Length); }
        } finally { CredFree(p); }
    }
}
'@
if ($UseRecoveryKey) {
    $secure = Read-Host -AsSecureString -Prompt 'Your recovery key (nothing will show)'
    $bstr = [Runtime.InteropServices.Marshal]::SecureStringToGlobalAllocUnicode($secure)
    try { $key = ConvertFrom-JarvisKeyText ([Runtime.InteropServices.Marshal]::PtrToStringUni($bstr)) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeGlobalAllocUnicode($bstr); $secure.Dispose() }
} else {
    if (-not ('JarvisBackupKeyRead' -as [type])) { Add-Type -TypeDefinition $source -Language CSharp }
    $key = [JarvisBackupKeyRead]::Read('Jarvis/backup/key')
}
if ($null -eq $key) {
    Write-Host 'RESTORE FAILED (X0 inputs): no usable backup key (run set-backup-key.ps1, or use -UseRecoveryKey). Nothing was changed.' -ForegroundColor Red
    exit 1
}
try {
    $r = Invoke-JarvisRestore -File $backupFile -Key $key -Root 'C:\Jarvis' -Python $python -ReleaseTool (Join-Path $PSScriptRoot 'jarvis_release.py') `
        -StopEngine { Stop-JarvisEngineTask } -StartEngine { Start-JarvisEngineTask }
    Write-Host ("RESTORED into release {0}: {1} (started: {2})" -f $r.Release, $r.Restored, $r.Started)
    Write-Host ("Jarvis's records now say: {0}." -f $r.Note)
    Write-Host 'Its backup history is the one inside that copy: the doctor shows that restore as "last restore", and as "last good backup" the newest backup recorded BEFORE that copy was made (or "none yet"), not the file you restored.'
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    exit 1
} finally {
    if ($key) { [Array]::Clear($key, 0, $key.Length) }
}
