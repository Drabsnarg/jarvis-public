<#
  Self-test for BACKUP_TESTRESTORE_v1122_AUTO.ps1 on SYNTHETIC backups only (throwaway random key, a
  synthetic database with schema_version 42, all under a new folder in TEMP). Never touches C:\Jarvis,
  C:\JarvisBackup or the stored key.

    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\BACKUP_TESTRESTORE_v1122_AUTO_SELFTEST.ps1

  Cases: good (PASSED, ok 42), wrong key (REFUSED), flipped byte (REFUSED), bad hash in BACKUP.json
  (FAILED), listed file missing from the bundle (FAILED), missing .jvbk (REFUSED), test key with a
  C:\Jarvis scratch root (REFUSED before anything is written). Each: verdict, exit code, the throwaway key's base64 nowhere in the
  output, no testrestore folder left behind. Ends SELFTEST PASSED (exit 0) or SELFTEST FAILED (exit 1).
#>
$ErrorActionPreference = 'Stop'
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$auto = "$repo\10_DOCS\BACKUP_TESTRESTORE_v1122_AUTO.ps1"
. "$repo\20_SRC\jarvis_engine\backup_crypto.ps1"
Add-Type -AssemblyName System.IO.Compression, System.IO.Compression.FileSystem

$root = Join-Path $env:TEMP ('jx-v1122-trselftest-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
$scratch = Join-Path $root 'scratch'
$null = New-Item -ItemType Directory -Path $scratch
function Get-Sha([byte[]]$Bytes) { $h = [System.Security.Cryptography.SHA256]::Create(); try { -join ($h.ComputeHash($Bytes) | ForEach-Object { $_.ToString('x2') }) } finally { $h.Dispose() } }
function New-Key { $k = New-Object byte[] 32; $r = [System.Security.Cryptography.RandomNumberGenerator]::Create(); try { $r.GetBytes($k) } finally { $r.Dispose() }; , $k }

# A synthetic database at schema 42
$db = Join-Path $root 'synthetic.db'
python -I -B -c "import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); c.execute('CREATE TABLE schema_version(version INTEGER)'); c.executemany('INSERT INTO schema_version VALUES (?)', [(v,) for v in range(1,43)]); c.execute('CREATE TABLE note(t TEXT)'); c.execute('INSERT INTO note VALUES (?)', ('synthetic',)); c.commit(); c.close()" $db
if ($LASTEXITCODE -ne 0) { throw 'could not make the synthetic database' }
$dbBytes = [IO.File]::ReadAllBytes($db)
$cfgBytes = [Text.Encoding]::UTF8.GetBytes('{"synthetic": true}')

function New-Bundle([hashtable]$Listed, [hashtable]$Entries) {
    $info = [ordered]@{ format = 'jarvis-backup/1'; created = '2026-11-16T00:00:00'; schema = 42; release = 'synthetic'; files = $Listed }
    $ms = New-Object IO.MemoryStream
    $z = New-Object IO.Compression.ZipArchive($ms, [IO.Compression.ZipArchiveMode]::Create, $true)
    foreach ($n in $Entries.Keys) { $e = $z.CreateEntry($n); $s = $e.Open(); $s.Write($Entries[$n], 0, $Entries[$n].Length); $s.Dispose() }
    $j = [Text.Encoding]::UTF8.GetBytes(($info | ConvertTo-Json -Compress)); $e = $z.CreateEntry('BACKUP.json'); $s = $e.Open(); $s.Write($j, 0, $j.Length); $s.Dispose()
    $z.Dispose(); , $ms.ToArray()
}
$key = New-Key; $keyB64 = [Convert]::ToBase64String($key)
$other = New-Key; $otherB64 = [Convert]::ToBase64String($other)
$goodListed = @{ 'jarvis.db' = (Get-Sha $dbBytes); 'config.json' = (Get-Sha $cfgBytes) }
$entries = @{ 'jarvis.db' = $dbBytes; 'config.json' = $cfgBytes }

$files = @{}
$files.good = Join-Path $root 'good.jvbk'; [IO.File]::WriteAllBytes($files.good, (Protect-JvBytes -Master $key -Plain (New-Bundle $goodListed $entries)))
$flip = [IO.File]::ReadAllBytes($files.good); $flip[40] = $flip[40] -bxor 0x01
$files.flipped = Join-Path $root 'flipped.jvbk'; [IO.File]::WriteAllBytes($files.flipped, $flip)
$badListed = @{ 'jarvis.db' = ('0' * 64); 'config.json' = (Get-Sha $cfgBytes) }
$files.badhash = Join-Path $root 'badhash.jvbk'; [IO.File]::WriteAllBytes($files.badhash, (Protect-JvBytes -Master $key -Plain (New-Bundle $badListed $entries)))
$missListed = @{ 'jarvis.db' = (Get-Sha $dbBytes); 'config.json' = (Get-Sha $cfgBytes); 'extra.json' = (Get-Sha $cfgBytes) }
$files.missing = Join-Path $root 'missingentry.jvbk'; [IO.File]::WriteAllBytes($files.missing, (Protect-JvBytes -Master $key -Plain (New-Bundle $missListed $entries)))

$cases = @(
    @{ Name = 'good';            File = $files.good;    Key = $keyB64;   Scratch = $scratch; Exit = 0; Want = '^RESTORE TEST PASSED'; Also = 'ok 42' },
    @{ Name = 'wrong key';       File = $files.good;    Key = $otherB64; Scratch = $scratch; Exit = 1; Want = '^RESTORE TEST REFUSED'; Also = 'wrong key or a changed file' },
    @{ Name = 'flipped byte';    File = $files.flipped; Key = $keyB64;   Scratch = $scratch; Exit = 1; Want = '^RESTORE TEST REFUSED'; Also = 'wrong key or a changed file' },
    @{ Name = 'bad hash';        File = $files.badhash; Key = $keyB64;   Scratch = $scratch; Exit = 1; Want = '^RESTORE TEST FAILED'; Also = 'jarvis.db sha256 differs' },
    @{ Name = 'missing entry';   File = $files.missing; Key = $keyB64;   Scratch = $scratch; Exit = 1; Want = '^RESTORE TEST FAILED'; Also = 'extra.json missing' },
    @{ Name = 'missing .jvbk';   File = (Join-Path $root 'nothere.jvbk'); Key = $keyB64; Scratch = $scratch; Exit = 1; Want = '^RESTORE TEST REFUSED'; Also = 'missing:' },
    @{ Name = 'test key, C:\Jarvis scratch'; File = $files.good; Key = $keyB64; Scratch = 'C:\Jarvis\scratch'; Exit = 1; Want = '^RESTORE TEST REFUSED'; Also = 'TestKeyBase64 is for synthetic backups' }
)
$fail = 0
foreach ($c in $cases) {
    $childLines = @(powershell -NoProfile -ExecutionPolicy Bypass -File $auto -File $c.File -ScratchRoot $c.Scratch -TestKeyBase64 $c.Key 2>&1 | ForEach-Object { "$_" })
    $exit = $LASTEXITCODE; $text = $childLines -join "`n"
    $lines = @($text -split "`r?`n")
    $verdict = @($lines | Where-Object { $_ -match '^RESTORE TEST' })[-1]
    $leak = $text.Contains($keyB64) -or $text.Contains($otherB64)
    $left = @(Get-ChildItem $scratch -Directory -Filter 'testrestore-*').Count
    $ok = ($exit -eq $c.Exit) -and ("$verdict" -match $c.Want) -and ($text -match $c.Also) -and -not $leak -and $left -eq 0
    if (-not $ok) { $fail++ }
    '{0,-28} {1,-5} exit={2} leak={3} leftover={4} | {5}' -f $c.Name, ($(if ($ok) { 'PASS' } else { 'FAIL' })), $exit, $leak, $left, $verdict
    if (-not $ok) { $lines | ForEach-Object { "    $_" } }
}
[Array]::Clear($key, 0, 32); [Array]::Clear($other, 0, 32); $keyB64 = $null; $otherB64 = $null
Remove-Item -LiteralPath $root -Recurse -Force
if ($fail) { "SELFTEST FAILED: $fail case(s)"; exit 1 }
'SELFTEST PASSED: 7 of 7 synthetic cases'; exit 0
