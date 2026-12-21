<#
  v1.1.20 install runbook step 10 (RELEASE_v1120_INSTALL_RUNBOOK.md). Adapted from
  RELEASE_v1119_STEP10.ps1 with the tag, pins and targets changed; every v1119 safety check is kept.

  QUALIFIED PATH ONLY. This script runs install-jarvis.ps1 -Tag v1.1.20, which requires the annotated
  v1.1.20 tag whose message names a READY audit (jarvis_release.py qualify). Written overnight on
  2026-11-16 under D114. The D114 same-night UNQUALIFIED install was NOT performed: the installer's
  expedited local path refuses Full class (jarvis-install-lib.ps1 'Full is required'), and its one
  scoped exception is hardcoded to the D93 v1.1.18-over-v1.1.17 case. Bypassing or editing that gate
  was out of bounds, so this step waits for the morning Codex re-audit to be READY and CJ to create
  the tag (runbook step 4b).

  CJ runs this from CJ's own non-elevated Windows PowerShell on the local PC:
    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\RELEASE_v1120_STEP10.ps1
      Step 10a. Read-only: makes a fresh tools clone in TEMP, lists T: caches without clearing them, runs
      the gate, saves 70_LOGS\v1120_final_state.txt, runs `jarvis doctor`. Ends FINAL CHECK PASSED or STOP.
    ... same command with -Apply
      Step 10b. Only after CJ signs. Clears the T: caches, repeats the gate, and runs
      install-jarvis.ps1 -Tag v1.1.20 -Apply ONCE if every check passes. Never run -Apply a second time.
#>
param([switch]$Apply, [switch]$SkipDoctor)  # -SkipDoctor: builder test runs only (step 8d is CJ's)

$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '103d5e8401ace4ec674ec1536e67b516162eda95'
$pre  = "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1120.ps1"
$preBlob   = '5a4a8ed1058357905907e004b5ec7c6516803dff'
$clearBlob = '65507dc39b6fe6cae1a76c31d43329ede7196adc'
$target    = 'v1.1.19'
$targetMan = 'C2682A3652AE6D7517E067C3313B1F023BAD72E7C5E1D49BCD49EF71B1A7B4D8'

# P-08 step 0 launch check
'PowerShell ' + $PSVersionTable.PSVersion.ToString()
if (-not (Get-Command Get-FileHash -ErrorAction SilentlyContinue)) { Import-Module "$env:WINDIR\System32\WindowsPowerShell\v1.0\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1" -ErrorAction Stop }
$null = Get-Command Get-FileHash -ErrorAction Stop

$label = (Get-Volume -DriveLetter T).FileSystemLabel
$pb = git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1120.ps1
if ($label -ne 'AITOOLS' -or $pb -ne $preBlob) { "STOP: T: label '$label' or preflight blob '$pb' is wrong. Nothing was changed."; exit 1 }

$dirty = @(git -C $repo status --porcelain -- 20_SRC 30_SCRIPTS)
git -C $repo diff --quiet $pin HEAD -- 20_SRC 30_SCRIPTS; $codeDiff = $LASTEXITCODE
if ($dirty.Count -ne 0 -or $codeDiff -ne 0) { "STOP: 20_SRC or 30_SCRIPTS differ from $pin or have local changes. Nothing was changed."; $dirty; exit 1 }

$out = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Clone -Commit $pin
if ($LASTEXITCODE -ne 0) { $out; 'STOP: tools clone failed. Nothing was changed.'; exit 1 }
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"
"tools clone: $base"

$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
if ($cb -ne $clearBlob) { $clr = 'CLEAR NOT RUN: the script differs from its pinned blob'; $clrExit = 1 }
elseif ($Apply) { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1"; $clrExit = $LASTEXITCODE }
else { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1" -ListOnly; $clrExit = $LASTEXITCODE }
$scan = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode ScanT; $scanExit = $LASTEXITCODE
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$q = python -I -B $tool qualify --repo $repo --tag v1.1.20 --remote-check; $qExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir "C:\Jarvis\releases\$target"
$man = (Get-FileHash "C:\Jarvis\releases\$target\MANIFEST.json" -Algorithm SHA256).Hash
$tgt = Test-Path C:\Jarvis\releases\v1.1.20
$tag = git -C $repo rev-parse 'v1.1.20^{commit}'
if (-not $Apply) { python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > "$repo\70_LOGS\v1120_final_state.txt" 2>&1 }
$clr
$scan
$q
"clear=$clrExit scan=$scanExit check=$chkExit qualify=$qExit current=$cur verify=$ver manifest=$man target_exists=$tgt tag=$tag"
$ok = ($clrExit -eq 0 -and $scanExit -eq 0 -and $chkExit -eq 0 -and $qExit -eq 0 -and $cur -eq $target -and $ver -eq 'VERIFIED' -and $man -eq $targetMan -and -not $tgt -and $tag -eq $pin)

if (-not $Apply) {
    if (-not $SkipDoctor -and (Test-Path C:\Jarvis\bin\jarvis.cmd)) { '--- jarvis doctor (step 8d: read "the backup key is stored" and "last good backup")'; & C:\Jarvis\bin\jarvis.cmd doctor }
    if ($ok) { 'FINAL CHECK PASSED: CJ may review and sign. Nothing was changed.'; exit 0 }
    'STOP: a final check failed. Do not sign.'; exit 1
}
if (-not $ok) { 'STOP: a final check failed. Apply did not run.'; exit 1 }
powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\30_SCRIPTS\install-jarvis.ps1" -Tag v1.1.20 -Apply
$applyExit = $LASTEXITCODE
"APPLY EXIT $applyExit. Read the DEPLOYED / INSTALLED / STARTED / HEALTHY lines above, not this code. Do not run -Apply again."
exit $applyExit
