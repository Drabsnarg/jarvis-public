<#
  D30 tests, run by test_backup_ps.py in Windows PowerShell 5.1 and PowerShell 7. Disposable
  folders only (-Root is a jx-deploy-* stand-in for C:\Jarvis that the wrapper prepared with one
  deployed fixture release); no Credential Manager, no scheduled task, no C:\JarvisBackup.
  -KeyB64 / -OtherB64 are TEST keys. -File is a real encrypted backup of a schema-4 database;
  -Tampered the same with one byte changed. The engine is the fake from test_deploy_ps.py.
  Prints PASS/FAIL per check and "RESULT: PASS (<n> checks)".
#>
param([string]$Root, [string]$File, [string]$Tampered, [string]$KeyB64, [string]$OtherB64, [string]$Python,
      [string]$ReleaseTool, [string]$FakeEngine, [string]$JunctionRoot)

. (Join-Path (Split-Path -Parent $PSScriptRoot) '30_SCRIPTS\jarvis-backup-lib.ps1')
$script:fails = 0; $script:checks = 0
function Check([bool]$ok, [string]$what) {
    $script:checks++
    if ($ok) { Write-Host "PASS $what" } else { Write-Host "FAIL $what"; $script:fails++ }
}
function HexB([string]$h) { $b = New-Object byte[] ($h.Length / 2); for ($i = 0; $i -lt $b.Length; $i++) { $b[$i] = [Convert]::ToByte($h.Substring(2 * $i, 2), 16) }; return , $b }
function HexS([byte[]]$b) { -join ($b | ForEach-Object { $_.ToString('x2') }) }

# --- the cipher: known-answer vectors (NIST SP 800-38A F.2.1 / F.2.5 CBC, RFC 4231 case 2)
$pt = HexB '6bc1bee22e409f96e93d7e117393172aae2d8a571e03ac9c9eb76fac45af8e5130c81c46a35ce411e5fbc1191a0a52eff69f2445df4f9b17ad2b417be66c3710'
$iv = HexB '000102030405060708090a0b0c0d0e0f'
$c128 = HexS (Invoke-JvAesCbc -Key (HexB '2b7e151628aed2a6abf7158809cf4f3c') -IV $iv -Data $pt -NoPadding)
Check ($c128 -eq '7649abac8119b246cee98e9b12e9197d5086cb9b507219ee95db113a917678b273bed6b8e3c1743b7116e69e222295163ff1caa1681fac09120eca307586e1a7') 'AES-128-CBC NIST vector'
$k256 = HexB '603deb1015ca71be2b73aef0857d77811f352c073b6108d72d9810a30914dff4'
$c256 = Invoke-JvAesCbc -Key $k256 -IV $iv -Data $pt -NoPadding
Check ((HexS $c256) -eq 'f58c4c04d6e5f1ba779eabfb5f7bfbd69cfc4e967edb808d679f777bc6702c7d39f23369a9d9bacfa530e26304231461b2eb05e2c39be9fcda6c19078c6a9d1b') 'AES-256-CBC NIST vector'
Check ((HexS (Invoke-JvAesCbc -Key $k256 -IV $iv -Data $c256 -NoPadding -Decrypt)) -eq (HexS $pt)) 'AES-256-CBC NIST vector decrypts'
$mac = HexS (Get-JvHmac ([Text.Encoding]::ASCII.GetBytes('Jefe')) ([Text.Encoding]::ASCII.GetBytes('what do ya want for nothing?')))
Check ($mac -eq '5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843') 'HMAC-SHA256 RFC 4231 vector'

# --- the file format: round trip, wrong key, any changed byte
$key = [Convert]::FromBase64String($KeyB64); $other = [Convert]::FromBase64String($OtherB64)
$plain = [Text.Encoding]::UTF8.GetBytes(('Jarvis backup test ' * 50))
$f = Protect-JvBytes -Master $key -Plain $plain
Check ($f.Length -eq 8 + 16 + ([Math]::Floor($plain.Length / 16) + 1) * 16 + 32) "the file has magic, IV, padded ciphertext and tag ($($f.Length) bytes)"
Check ((HexS (Unprotect-JvBytes -Master $key -File $f)) -eq (HexS $plain)) 'round trip'
Check ((Test-JvTag -Master $other -File $f) -like '*wrong key or a changed file*') 'a wrong key fails the check'
$bad = $f.Clone(); $bad[30] = $bad[30] -bxor 1
Check ((Test-JvTag -Master $key -File $bad) -ne '') 'a changed byte fails the check'
$threw = $false; try { $null = Unprotect-JvBytes -Master $key -File $bad } catch { $threw = $_.Exception.Message -like 'REFUSED*' }
Check $threw 'decryption refuses before decrypting'
Check ((HexS (Protect-JvBytes -Master $key -Plain $plain)) -ne (HexS $f)) 'each encryption uses a new IV'

# --- the backup key: made fresh, never replaced silently, shown only by the setup's return
$script:written = @()
$rec = { param($t, $s) $script:written += , @($t, $s.Length, $s.GetType().Name); 0 }
$r = Set-JarvisBackupKey -Exists { $false } -Writer $rec
Check ($r.Status -eq 'stored' -and [Convert]::FromBase64String($r.RecoveryKey).Length -eq 32) 'a new key is 32 random bytes, stored'
Check ($script:written[-1][0] -eq 'Jarvis/backup/key' -and $script:written[-1][1] -eq 44 -and $script:written[-1][2] -eq 'SecureString') 'it reaches the writer only as a SecureString'
$r2 = Set-JarvisBackupKey -Exists { $false } -Writer $rec
Check ($r2.RecoveryKey -ne $r.RecoveryKey) 'each key is new'
$n = $script:written.Count
$r3 = Set-JarvisBackupKey -Exists { $true } -Writer $rec
Check ($r3.Status -like 'not stored: a backup key already exists*' -and $null -eq $r3.RecoveryKey -and $script:written.Count -eq $n) 'an existing key is kept and nothing is shown'
$r4 = Set-JarvisBackupKey -Exists { $true } -Writer $rec -Replace
Check ($r4.Status -eq 'stored' -and $r4.RecoveryKey) '-Replace makes a new one'
$r5 = Set-JarvisBackupKey -Exists { $false } -Writer { param($t, $s) 1312 }
Check ($r5.Status -eq 'not stored: Windows error 1312' -and $null -eq $r5.RecoveryKey) 'a failed write shows no key'

# --- restore on the disposable root (X0..X6)
function Schema { (Invoke-JarvisPy $Python @($ReleaseTool, 'schema', '--file', (Join-Path $Root 'home\data\jarvis.db'))).Last }
function Restore([string]$BackupFile, [byte[]]$K, [string]$R = $Root) {
    try {
        return Invoke-JarvisRestore -File $BackupFile -Key $K -Root $R -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
            -StopEngine { $script:stops++ } -StartEngine { $script:starts++; $null = & $Python -I -B $FakeEngine $Root; $true } -HealthTimeout 5 `
            -StopHolders $script:holders -DbWait 1
    } catch { return $_.Exception.Message }
}
$script:starts = 0
$script:holders = { param($r) $script:holderRoots += $r; , @() }
$script:holderRoots = @()
$script:stops = 0
Check ((Schema) -eq 'ok 5') "the live database starts at version 5 ($(Schema))"
$m = Restore $Tampered $key
Check ($m -like 'RESTORE FAILED (X1 check): the check failed: a wrong key or a changed file; nothing was changed') "a changed file is refused first ($m)"
$m = Restore $File $other
Check ($m -like 'RESTORE FAILED (X1 check): the check failed*nothing was changed') "a wrong key is refused first ($m)"
Check ((Schema) -eq 'ok 5' -and $script:stops -eq 0) 'nothing was stopped or changed'
Check (-not (Test-Path -LiteralPath (Join-Path $Root 'restore-work')) -or @(Get-ChildItem (Join-Path $Root 'restore-work')).Count -eq 0) 'no work files'
$m = Restore $File $key
Check ($m.Release -eq 'v1.0.0' -and $m.Started -and $m.Restored -like 'RESTORED ok 4*') "the backup is restored and Jarvis reported in ($($m.Restored))"
Check ((Schema) -eq 'ok 4') "the live database is the backup's (version 4) now"
Check (@(Get-ChildItem (Join-Path $Root 'backups') -Directory -Filter 'rolled-back_v1.0.0_*').Count -eq 1) 'the old database was moved aside, not deleted'
Check (@(Get-ChildItem (Join-Path $Root 'restore-work') -ErrorAction SilentlyContinue).Count -eq 0) 'the plain work files were deleted'
Check ($script:stops -eq 1) 'Jarvis was stopped once'
# S4B-06: the restore is noted truthfully in the restored database (never as a backup record)
Check ($m.Note -like 'restored from=jarvis-backup-20261021-020000.jvbk at 20*') "the restore is noted ($($m.Note))"
$q = 'import sqlite3,sys; c=sqlite3.connect(sys.argv[1]); print(c.execute(''SELECT kind,node,actor,code,detail FROM action_log WHERE code=?'', (sys.argv[2],)).fetchall()); c.close()'
$noted = & $Python -I -B -c $q (Join-Path $Root 'home\data\jarvis.db') 'restored'
Check ("$noted" -eq "[('run', 'backup', 'cj_cli', 'restored', 'from=jarvis-backup-20261021-020000.jvbk')]") "one restored row in the restored database ($noted)"
Check ($script:holderRoots.Count -eq 1 -and $script:holderRoots[0] -eq $Root) 'the Jarvis programs that can hold the database were stopped once, for this root'

# --- A108-02: a failed restore never leaves Jarvis stopped, and says why truthfully
$db = Join-Path $Root 'home\data\jarvis.db'
$script:hold = [IO.File]::Open($db, 'Open', 'Read', 'Read')
$script:stops = 0; $script:starts = 0
$m = try {
    Invoke-JarvisRestore -File $File -Key $key -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
        -StopEngine { $script:stops++ } -StartEngine { $script:hold.Dispose(); $script:starts++; $null = & $Python -I -B $FakeEngine $Root; $true } `
        -HealthTimeout 5 -StopHolders $script:holders -DbWait 1
} catch { $_.Exception.Message } finally { $script:hold.Dispose() }
Check ($m -like "RESTORE FAILED (X5 restore): REFUSED: the database is still in use by *(pid $PID)* after 1 s; nothing was changed. Jarvis was started again and reported in.") "a held database names the holder, changes nothing and starts Jarvis again ($m)"
Check ($script:stops -eq 1 -and $script:starts -eq 1) "stopped once, started again once ($($script:stops), $($script:starts))"
Check ((Schema) -eq 'ok 4') 'the live database is the one it had'
$script:holders = { param($r) , @('pythonw.exe (pid 4242)') }
$script:starts = 0
$m = Restore $File $key
Check ($m -like 'RESTORE FAILED (X4 stop): still running after being stopped: pythonw.exe (pid 4242); nothing was changed. Jarvis was started again and reported in.') "a Jarvis program that will not stop is named and Jarvis is started again ($m)"
Check ($script:starts -eq 1 -and (Schema) -eq 'ok 4') 'started again, the database unchanged'
$script:holders = { param($r) , @() }
$m = try {
    Invoke-JarvisRestore -File $File -Key $key -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
        -StopEngine { throw 'the JarvisEngine task did not stop within 60 s' } -StartEngine { $script:starts++; $null = & $Python -I -B $FakeEngine $Root; $true } `
        -HealthTimeout 5 -StopHolders $script:holders
} catch { $_.Exception.Message }
Check ($m -like 'RESTORE FAILED (X4 stop): the JarvisEngine task did not stop within 60 s; nothing was changed. Jarvis was started again and reported in.') "a failed stop starts Jarvis again ($m)"
$hold = [IO.File]::Open($db, 'Open', 'Read', 'Read')
try {
    $m = try {
        Invoke-JarvisRestore -File $File -Key $key -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
            -StopEngine { } -StartEngine { throw 'Access is denied' } -HealthTimeout 5 -StopHolders $script:holders -DbWait 1
    } catch { $_.Exception.Message }
} finally { $hold.Dispose() }
Check ($m -like 'RESTORE FAILED (X5 restore): *nothing was changed. Jarvis could NOT be started again (the start of v1.0.0 failed: Access is denied): start it from the tray or with Start-ScheduledTask JarvisEngine.') "a failed restart is reported, never hidden ($m)"
$m = try {
    Invoke-JarvisRestore -File $File -Key $key -Root $Root -Python $Python -ReleaseTool $ReleaseTool -TestRoot `
        -StopEngine { } -StartEngine { $false } -HealthTimeout 5 -StopHolders { param($r) , @('python.exe (pid 1)') }
} catch { $_.Exception.Message }
Check ($m -like '*Jarvis has no logon task here, so nothing was started.') "no logon task is said plainly ($m)"
# the real holder finder, on this disposable root: nothing of Jarvis's runs from it
$found = Get-JarvisDbHolderProcess -Root $Root
Check (@($found).Count -eq 0) "no program runs from the disposable root ($(@($found).Count))"
$gone = @{}
$left = Stop-JarvisDbHolders -Root $Root -GraceSeconds 1 -List { param($r) , @(@([pscustomobject]@{ Id = 11; Name = 'pythonw.exe' }, [pscustomobject]@{ Id = 12; Name = 'python.exe' }) | Where-Object { -not $gone[$_.Id] }) } -Kill { param($id) $gone[$id] = $true }
Check (@($left).Count -eq 0 -and $gone[11] -and $gone[12]) 'programs still running after the grace time are stopped, then the database is free'
$left = Stop-JarvisDbHolders -Root $Root -GraceSeconds 1 -List { param($r) , @([pscustomobject]@{ Id = 13; Name = 'pythonw.exe' }) } -Kill { param($id) }
Check ("$left" -eq 'pythonw.exe (pid 13)') "one that will not stop is named ($left)"
$script:holders = { param($r) , @() }

$m = Restore $File $key $JunctionRoot
Check ($m -like 'RESTORE FAILED (X0 inputs): REFUSED: *redirected*') "a redirected root is refused ($m)"
$m = Restore (Join-Path $Root 'nope.jvbk') $key
Check ($m -like 'RESTORE FAILED (X0 inputs): no backup file*') 'a missing file is refused'

if ($script:fails) { Write-Host "RESULT: FAIL ($($script:fails) of $($script:checks) checks)"; exit 1 }
Write-Host "RESULT: PASS ($($script:checks) checks)"
exit 0
