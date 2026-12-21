<#
  v1.1.33 install runbook step 8c, automated under D147: test-restore ONE encrypted backup (.jvbk) into a
  new scratch folder and check what comes out. Same checks as BACKUP_TESTRESTORE_v1119.ps1 (via BACKUP_TESTRESTORE_v1128_AUTO.ps1); the only
  change is where the key comes from.

    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1133_AUTO.ps1 -File C:\JarvisBackup\<file>.jvbk

  THE KEY. Not typed by CJ (D147 replaces the key test-restore by CJ). It is read by
  jarvis_engine.keystore.BackupKey().read() (Credential Manager "Jarvis/backup/key", 32 bytes as base64),
  in a child `python -I -B` whose stdout is an anonymous pipe read by this process only: the same
  transport backup.py uses to hand the key to backup_crypto.ps1, in the other direction. The key is never
  an argument, an environment variable, a file, console output or a log line. The child's stderr is
  shown only as its last line, and keystore errors never carry the value. The 32 key bytes are zeroed in
  `finally`. Known limit: the base64 text exists briefly as a .NET string (and a Python str in the
  child), which cannot be wiped; the reference is dropped immediately.

  It NEVER touches live data. restore-jarvis.ps1 is NOT used (it always replaces the live database).
  This one only:
    1. checks the backup's tag with the key BEFORE writing anything (wrong key or changed file: REFUSED,
       nothing written);
    2. decrypts into a NEW folder <ScratchRoot>\testrestore-v1133auto-<time> (refuses if it exists);
    3. checks every SHA-256 listed in the bundle's BACKUP.json against the bundle's entries;
    4. takes out jarvis.db only and runs `jarvis_release.py schema` on that copy (integrity + version);
    5. deletes the scratch folder (the plain copy) at the end, whatever happened, and checks that the
       .jvbk is byte-for-byte unchanged.
  It does not stop Jarvis, write to C:\Jarvis\home, C:\JarvisBackup or T:, or print the key.
  It ends with a table and RESTORE TEST PASSED (exit 0) or RESTORE TEST FAILED / REFUSED (exit 1).

  Builder tests only: -ScratchRoot and -TestKeyBase64, for a synthetic backup made with a throwaway key.
  -TestKeyBase64 is refused for any file under C:\JarvisBackup and any scratch root under C:\Jarvis.
  There is no parameter that takes the real key.
#>
param([string]$File = '', [string]$ScratchRoot = 'C:\Jarvis\scratch', [string]$TestKeyBase64 = '')

$ErrorActionPreference = 'Stop'
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = 'cc6aff0c26fb5e6c13a8506b28a9331903edf6fd'
$tool = "$repo\30_SCRIPTS\jarvis_release.py"
$pinned = @('20_SRC/jarvis_engine/backup_crypto.ps1', '30_SCRIPTS/jarvis_release.py', '20_SRC/jarvis_engine/keystore.py', '20_SRC/jarvis_engine/__init__.py')
$rows = New-Object System.Collections.ArrayList
function Add-Row([string]$Check, [string]$Result, [string]$Detail) { $null = $rows.Add([pscustomobject]@{ Check = $Check; Result = $Result; Detail = $Detail }) }
function Get-Sha([byte[]]$Bytes) {
    $h = [System.Security.Cryptography.SHA256]::Create()
    try { -join ($h.ComputeHash($Bytes) | ForEach-Object { $_.ToString('x2') }) } finally { $h.Dispose() }
}
function Finish([string]$Verdict, [int]$Code) {
    $rows | Format-Table Check, Result, Detail -AutoSize -Wrap | Out-String -Width 300
    $Verdict
    exit $Code
}
function Read-StoredBackupKey {
    <# The stored key's base64 text via keystore.BackupKey, over a pipe; @{ Text; Why }. #>
    $code = "import sys`nsys.path.insert(0, sys.argv[1])`ntry:`n    from jarvis_engine.keystore import BackupKey`n    k = BackupKey().read()`nexcept Exception as e:`n    sys.stderr.write('%s: %s' % (type(e).__name__, e)); sys.exit(2)`nif not k:`n    sys.stderr.write('no backup key is stored'); sys.exit(3)`nsys.stdout.write(k)"
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = 'python'
    $psi.Arguments = '-I -B -c "' + $code.Replace('"', '\"') + '" "' + "$repo\20_SRC" + '"'
    $psi.UseShellExecute = $false; $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true; $psi.RedirectStandardError = $true; $psi.RedirectStandardInput = $true
    $p = [System.Diagnostics.Process]::Start($psi)
    try {
        $p.StandardInput.Close()
        $text = $p.StandardOutput.ReadToEnd(); $err = $p.StandardError.ReadToEnd(); $p.WaitForExit()
        if ($p.ExitCode -ne 0) { $text = $null; return @{ Text = $null; Why = "keystore read exit $($p.ExitCode): $((("$err" -split "`n") | Where-Object { $_.Trim() } | Select-Object -Last 1))" } }
        return @{ Text = $text; Why = '' }
    } finally { $p.Dispose() }
}

# 0. Where and who
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($admin) { Add-Row 'window' 'REFUSED' 'elevated; use a normal PowerShell'; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
$label = (Get-Volume -DriveLetter T).FileSystemLabel
if ($label -ne 'AITOOLS') { Add-Row 'T: label' 'REFUSED' "'$label'"; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
git -C $repo diff --quiet $pin -- @pinned
if ($LASTEXITCODE -ne 0) { Add-Row 'tools' 'REFUSED' "backup_crypto.ps1, jarvis_release.py or keystore.py differs from $pin"; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
Add-Row 'tools' 'ok' "backup_crypto.ps1, jarvis_release.py, keystore.py equal $($pin.Substring(0,7))"

if (-not $File) {
    $f = @(Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' -File | Where-Object { $_.Name -match '^jarvis-backup-\d{8}-\d{6}\.jvbk$' } | Sort-Object Name)
    if ($f.Count -eq 0) { Add-Row 'backup' 'REFUSED' 'no .jvbk in C:\JarvisBackup'; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
    $File = $f[-1].FullName
}
if (-not (Test-Path -LiteralPath $File -PathType Leaf)) { Add-Row 'backup' 'REFUSED' "missing: $File"; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
$File = (Resolve-Path -LiteralPath $File).Path
$ScratchRoot = [IO.Path]::GetFullPath($ScratchRoot)
if ($TestKeyBase64 -and ($File -like 'C:\JarvisBackup\*' -or $ScratchRoot -like 'C:\Jarvis*')) {
    Add-Row 'test key' 'REFUSED' '-TestKeyBase64 is for synthetic backups outside C:\JarvisBackup and C:\Jarvis only'; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1
}
if (-not (Test-Path -LiteralPath $ScratchRoot -PathType Container)) { Add-Row 'scratch' 'REFUSED' "no folder $ScratchRoot"; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }

$bytes = [IO.File]::ReadAllBytes($File)
$shaBefore = Get-Sha $bytes
Add-Row 'backup' 'selected' "$File ($($bytes.Length) bytes, sha256 $shaBefore)"

# Functions only: dot-sourced without -Mode, backup_crypto.ps1 defines and does nothing else.
. "$repo\20_SRC\jarvis_engine\backup_crypto.ps1"

# 1. The key and the tag, before anything is written
if ($TestKeyBase64) { $keyText = $TestKeyBase64; $keySource = 'throwaway test key' } else {
    $kr = Read-StoredBackupKey
    if ($kr.Why) { Add-Row 'key' 'REFUSED' $kr.Why; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
    $keyText = $kr.Text; $kr = $null; $keySource = 'keystore.BackupKey (Credential Manager Jarvis/backup/key)'
}
try { $key = [Convert]::FromBase64String(("$keyText").Trim()) } catch { $key = $null }
$keyText = $null
if ($null -eq $key -or $key.Length -ne 32) { if ($key) { [Array]::Clear($key, 0, $key.Length) }; Add-Row 'key' 'REFUSED' 'not a 32-byte base64 key'; Finish 'RESTORE TEST REFUSED. Nothing was written.' 1 }
Add-Row 'key' 'ok' "32 bytes from $keySource (value not shown)"

$work = $null; $verdict = 'RESTORE TEST FAILED'; $code = 1
try {
    $why = Test-JvTag -Master $key -File $bytes
    if ($why) { Add-Row 'tag (key check)' 'REFUSED' $why; $verdict = 'RESTORE TEST REFUSED. Nothing was written.'; return }
    Add-Row 'tag (key check)' 'ok' 'HMAC-SHA256 matches: the key opens this backup'

    # 2. Decrypt into a new scratch folder
    $work = Join-Path $ScratchRoot ('testrestore-v1133auto-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    if (Test-Path -LiteralPath $work) { Add-Row 'scratch' 'REFUSED' "$work exists"; $work = $null; $verdict = 'RESTORE TEST REFUSED. Nothing was written.'; return }
    $null = New-Item -ItemType Directory -Path $work
    $plain = Unprotect-JvBytes -Master $key -File $bytes
    $zipPath = Join-Path $work 'bundle.zip'
    [IO.File]::WriteAllBytes($zipPath, $plain)
    Add-Row 'decrypt' 'ok' "$($plain.Length) plain bytes into $work"
    [Array]::Clear($plain, 0, $plain.Length)

    # 3. The bundle's own manifest
    Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem
    $z = [IO.Compression.ZipFile]::OpenRead($zipPath)
    try {
        $entries = @{}; foreach ($e in $z.Entries) { $entries[$e.FullName] = $e }
        if (-not $entries.ContainsKey('BACKUP.json')) { Add-Row 'manifest' 'FAILED' 'no BACKUP.json'; return }
        $sr = New-Object IO.StreamReader($entries['BACKUP.json'].Open())
        try { $info = $sr.ReadToEnd() | ConvertFrom-Json } finally { $sr.Dispose() }
        Add-Row 'manifest' 'read' "format $($info.format), created $($info.created), release $($info.release), schema $($info.schema)"
        $listed = @($info.files.PSObject.Properties)
        $bad = @()
        foreach ($p in $listed) {
            if (-not $entries.ContainsKey($p.Name)) { $bad += "$($p.Name) missing"; continue }
            $ms = New-Object IO.MemoryStream
            $s = $entries[$p.Name].Open(); try { $s.CopyTo($ms) } finally { $s.Dispose() }
            $b = $ms.ToArray(); $ms.Dispose()
            if ((Get-Sha $b) -ne $p.Value) { $bad += "$($p.Name) sha256 differs" }
            [Array]::Clear($b, 0, $b.Length)
        }
        $unlisted = @($entries.Keys | Where-Object { $_ -ne 'BACKUP.json' -and $_ -notin $listed.Name })
        if ($bad.Count) { Add-Row 'file hashes' 'FAILED' ($bad -join '; '); return }
        Add-Row 'file hashes' 'ok' "$($listed.Count) listed files match; $($unlisted.Count) entries not listed"
        if (-not $entries.ContainsKey('jarvis.db')) { Add-Row 'database' 'FAILED' 'no jarvis.db in the bundle'; return }
        $dbPath = Join-Path $work 'jarvis.db'
        [IO.Compression.ZipFileExtensions]::ExtractToFile($entries['jarvis.db'], $dbPath)
    } finally { $z.Dispose() }

    # 4. The database copy: integrity and schema version
    # Not $out: dot-sourcing backup_crypto.ps1 leaves its [string]$Out parameter in this scope.
    $schemaLines = @(& python -I -B $tool schema --file $dbPath 2>&1)
    $sx = $LASTEXITCODE; $last = "$($schemaLines[-1])"
    if ($sx -ne 0 -or $last -notmatch '^ok (\d+)$') { Add-Row 'database' 'FAILED' "schema exit $sx`: $last"; return }
    if ([int]$Matches[1] -ne [int]$info.schema) { Add-Row 'database' 'FAILED' "$last, but BACKUP.json says schema $($info.schema)"; return }
    Add-Row 'database' 'ok' "$last (integrity ok; equals BACKUP.json schema)"
    $verdict = 'RESTORE TEST PASSED: the stored key opens this backup and its database is intact. Live data was not touched.'; $code = 0
} finally {
    if ($key) { [Array]::Clear($key, 0, $key.Length) }
    if ($work) {
        Remove-Item -LiteralPath $work -Recurse -Force -ErrorAction SilentlyContinue
        if (Test-Path -LiteralPath $work) { Add-Row 'cleanup' 'FAILED' "plain copy still at $work; delete it by hand"; $verdict = 'RESTORE TEST FAILED'; $code = 1 }
        else { Add-Row 'cleanup' 'ok' "scratch folder deleted" }
    }
    $shaAfter = Get-Sha ([IO.File]::ReadAllBytes($File))
    if ($shaAfter -ne $shaBefore) { Add-Row 'backup unchanged' 'FAILED' "sha256 now $shaAfter"; $verdict = 'RESTORE TEST FAILED'; $code = 1 }
    else { Add-Row 'backup unchanged' 'ok' 'same sha256 as before' }
    Finish $verdict $code
}
