<#
  DRAFT. Not reviewed, not run. Written 2026-11-15 by Claude Code (builder), adapted from SIGN_v1119.ps1.

  CJ's sign-off for the v1.1.20 install (runbook step 9): the approval request at the end of
  RELEASE_v1120_INSTALL_RUNBOOK.md, and playbooks P-10 and P-11. CJ runs it, in CJ's own non-elevated
  Windows PowerShell. It writes only those three files, all or nothing, and commits nothing.

    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\SIGN_v1120.ps1 -RecoveryKeyPresent Yes
        Preview: shows each file and the exact lines it would change. Nothing is written.
    ... the same with -Apply
        Writes the lines, re-reads each file and verifies it.

  BEFORE THIS SCRIPT CAN RUN, the builder fills the values marked FILL AT RELEASE below (the SHA-256 and
  git blob of each of the three files as the builder read them). Until then the script refuses: a pinned
  value that is not a real hash stops it. The three documents must also have every FILL AT RELEASE
  placeholder replaced by real values first; the check for non-ASCII bytes below refuses a file that
  still has one (the placeholder is not plain ASCII).

  -RecoveryKeyPresent Yes is CJ's step 8d answer (the password-manager recovery-key entry exists). Any
  other value stops: the runbook's step 8d says stop if it is no.
  It refuses if a file is missing, already signed, or differs from the exact text the builder read
  (pinned SHA-256 below), or if the session is elevated.

  The release tool (30_SCRIPTS/jarvis_release.py) does NOT read signatures: its only use of the word is
  writing "signature": "NOT_CLAIMED" into RELEASE.json. So the verification after -Apply checks the
  runbook's and playbooks' own format: each signed line present exactly once, each placeholder gone,
  file SHA-256 equal to the predicted value.
  -Root is for builder tests on scratch copies only. Default is the repo.
#>
param([switch]$Apply, [string]$RecoveryKeyPresent = '', [string]$Root = 'T:\010_AITOOLS\JARVIS-ENGINE')

$ErrorActionPreference = 'Stop'

function Get-Sha([byte[]]$Bytes) {
    $h = [System.Security.Cryptography.SHA256]::Create()
    try { -join ($h.ComputeHash($Bytes) | ForEach-Object { $_.ToString('X2') }) } finally { $h.Dispose() }
}
function Get-Count([string]$Text, [string]$Find) { [regex]::Matches($Text, [regex]::Escape($Find)).Count }
function Show-Table($Rows) { $Rows | Format-Table File, Status, HashBefore, HashAfter -AutoSize -Wrap | Out-String -Width 400 }

$ts = Get-Date -Format 'yyyy-MM-dd HH:mm zzz'
$sigBy = 'CJ (Christopher Dreher)'
$pbNote = 'Signed without a different-model review or a drill unless the rows above say otherwise. Applied by CJ with `10_DOCS/SIGN_v1120.ps1`.'

# Unsigned text the builder read and committed (commit FILL AT RELEASE). SHA-256 of the file bytes, and the git blob.
# Every Sha and Blob below must be replaced by the builder with the real value before CJ runs this. Until then it refuses.
$files = @(
    @{ Name = 'Request (runbook)'; Rel = '10_DOCS\RELEASE_v1120_INSTALL_RUNBOOK.md'
       Sha = '⟨FILL AT RELEASE⟩'; Blob = '⟨FILL AT RELEASE⟩'
       Signed = @('Signature: CJ (') },
    @{ Name = 'P-10 rollback'; Rel = '10_DOCS\RECOVERY_PLAYBOOK_P10_ROLLBACK_v1120.md'
       Sha = '⟨FILL AT RELEASE⟩'; Blob = '⟨FILL AT RELEASE⟩'
       Signed = @('**SIGNED by CJ', '| CJ signature | CJ (') },
    @{ Name = 'P-11 failed Apply'; Rel = '10_DOCS\RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1120.md'
       Sha = '⟨FILL AT RELEASE⟩'; Blob = '⟨FILL AT RELEASE⟩'
       Signed = @('**SIGNED by CJ', '| CJ signature | CJ (') }
)
$p10Blob = $files[1].Blob
$p11Blob = $files[2].Blob
foreach ($f in $files) {
    $text = "blob $($f.Blob), SHA-256 $($f.Sha)"
    if ($f.Rel -like '*RUNBOOK*') {
        $f.Edits = @(
            @{ Old = 'key present (CJ only): ______ |'
               New = "key present (CJ only): yes (CJ, step 8d, $ts) |" },
            @{ Old = 'Signature: ______________________   Date and time: ______________________'
               New = "Signature: $sigBy, applied by CJ with ``10_DOCS/SIGN_v1120.ps1``   Date and time: $ts   Text signed: request $text; P-10 blob $p10Blob; P-11 blob $p11Blob" })
    } else {
        $f.Edits = @(
            @{ Old = '**DRAFT. Not signed.**'
               New = "**SIGNED by CJ, $ts (approval record at the end). It was DRAFT until then.**" },
            @{ Old = '| CJ signature | CJ | pending | blob and SHA-256 recorded at signing |'
               New = "| CJ signature | $sigBy | $ts | Text signed: $text. $pbNote |" })
    }
}

$rows = @(); $stop = @()
if ($RecoveryKeyPresent -ne 'Yes') { $stop += "-RecoveryKeyPresent must be Yes (step 8d). Given: '$RecoveryKeyPresent'." }
$admin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($admin) { $stop += 'This window is elevated. Use a normal, non-elevated PowerShell.' }
if ($Root -like 'T:\*') {
    $label = (Get-Volume -DriveLetter T).FileSystemLabel
    if ($label -ne 'AITOOLS') { $stop += "T: is labeled '$label', not AITOOLS." }
}
# New in v1120: refuse while any pinned value is still the placeholder (not a real SHA-256 / git blob).
foreach ($f in $files) {
    if ($f.Sha -notmatch '^[0-9A-F]{64}$') { $stop += "$($f.Rel): the pinned SHA-256 is not filled in (builder must fill it first)." }
    if ($f.Blob -notmatch '^[0-9a-f]{40}$') { $stop += "$($f.Rel): the pinned git blob is not filled in (builder must fill it first)." }
}

foreach ($f in $files) {
    $f.Path = Join-Path $Root $f.Rel
    $row = [pscustomobject]@{ File = $f.Rel; Status = ''; HashBefore = '-'; HashAfter = '-' }
    $rows += $row
    if (-not (Test-Path -LiteralPath $f.Path -PathType Leaf)) { $row.Status = 'REFUSED: missing'; $stop += "$($f.Rel) is missing."; continue }
    $bytes = [System.IO.File]::ReadAllBytes($f.Path)
    $row.HashBefore = Get-Sha $bytes
    $f.Before = [System.Text.Encoding]::ASCII.GetString($bytes)
    if (@($bytes | Where-Object { $_ -gt 127 }).Count -gt 0) { $row.Status = 'REFUSED: not ASCII'; $stop += "$($f.Rel) has non-ASCII bytes (an unfilled FILL AT RELEASE placeholder?)."; continue }
    $already = @($f.Signed | Where-Object { (Get-Count $f.Before $_) -gt 0 })
    if ($already.Count -gt 0) { $row.Status = 'REFUSED: already signed'; $stop += "$($f.Rel) is already signed ('$($already[0])')."; continue }
    if ($row.HashBefore -ne $f.Sha) { $row.Status = 'REFUSED: changed since the builder read it'; $stop += "$($f.Rel) SHA-256 $($row.HashBefore) is not the pinned $($f.Sha)."; continue }
    $t = $f.Before
    foreach ($e in $f.Edits) {
        $n = Get-Count $t $e.Old
        if ($n -ne 1) { $row.Status = 'REFUSED: placeholder count'; $stop += "$($f.Rel): '$($e.Old)' found $n times, need 1."; break }
        $t = $t.Replace($e.Old, $e.New)
    }
    if ($row.Status) { continue }
    $f.After = $t
    $f.AfterBytes = [System.Text.Encoding]::ASCII.GetBytes($t)
    $f.AfterSha = Get-Sha $f.AfterBytes
    $row.Status = 'ready'
    $row.HashAfter = "$($f.AfterSha) (predicted)"
}

if ($stop.Count -gt 0) {
    $stop | ForEach-Object { "STOP: $_" }
    Show-Table $rows
    'Nothing was changed.'
    exit 1
}

foreach ($f in $files) {
    "=== $($f.Rel)"
    foreach ($e in $f.Edits) { "  - $($e.Old)"; "  + $($e.New)"; '' }
}

if (-not $Apply) {
    foreach ($r in $rows) { $r.Status = 'preview' }
    Show-Table $rows
    "PREVIEW ONLY. Nothing was changed. The time written will be the time of the -Apply run."
    exit 0
}

# Write all three, then verify by reading back.
foreach ($f in $files) { [System.IO.File]::WriteAllBytes($f.Path, $f.AfterBytes) }
$bad = 0
for ($i = 0; $i -lt $files.Count; $i++) {
    $f = $files[$i]; $row = $rows[$i]
    $back = [System.IO.File]::ReadAllBytes($f.Path)
    $row.HashAfter = Get-Sha $back
    $text = [System.Text.Encoding]::ASCII.GetString($back)
    $why = @()
    if ($row.HashAfter -ne $f.AfterSha) { $why += 'hash differs from prediction' }
    foreach ($e in $f.Edits) {
        if ((Get-Count $text $e.New) -ne 1) { $why += "signed line not found exactly once: $($e.New)" }
        if ((Get-Count $text $e.Old) -ne 0) { $why += "placeholder still present: $($e.Old)" }
    }
    if ($f.Rel -like '*RUNBOOK*') {
        if (@($text -split "`n" | Where-Object { $_ -match '^Signature: CJ \(Christopher Dreher\), .*Date and time: \d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{2}:\d{2}   Text signed: request blob [0-9a-f]{40}, SHA-256 [0-9A-F]{64};' }).Count -ne 1) { $why += 'signature line does not parse' }
    } else {
        if (@($text -split "`n" | Where-Object { $_ -match '^\| CJ signature \| CJ \(Christopher Dreher\) \| \d{4}-\d{2}-\d{2} \d{2}:\d{2} [+-]\d{2}:\d{2} \| Text signed: blob [0-9a-f]{40}, SHA-256 [0-9A-F]{64}\. ' }).Count -ne 1) { $why += 'signature row does not parse' }
    }
    if ($why.Count -eq 0) { $row.Status = 'signed, verified' } else { $row.Status = 'WRITTEN, CHECK FAILED: ' + ($why -join '; '); $bad++ }
}
Show-Table $rows
if ($bad -gt 0) { 'STOP: a written file failed its check. Do not run Apply. Report to the builder (git diff shows the change).'; exit 1 }
'SIGNED: all three files written and verified. The release tool does not read signatures; this check used the runbook and playbook format. The builder commits these files.'
exit 0
