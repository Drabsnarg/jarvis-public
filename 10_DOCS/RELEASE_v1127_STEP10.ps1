<#
  v1.1.27 install runbook step 10 (RELEASE_v1127_INSTALL_RUNBOOK.md). Adapted from
  RELEASE_v1126_STEP10.ps1 with the tag, pins and targets changed; every v1126 safety check is kept.

  QUALIFIED PATH ONLY. This script runs install-jarvis.ps1 -Tag v1.1.27, which requires the annotated
  v1.1.27 tag whose message names a READY audit (jarvis_release.py qualify). Written 2026-11-25 for the
  v1.1.27 install (D134). Rollback target v1.1.26 (tag commit 23b42dc, schema 46; v1.1.27 adds no
  migration). $pin is the final code commit until READY; after READY and the tag, one docs-only re-pin
  sets it to the tag commit (as for v1.1.26). Under D134 the builder runs 10a and ONE 10b (no signature).

  Run from a non-elevated Windows PowerShell on the local PC:
    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\10_DOCS\RELEASE_v1127_STEP10.ps1
      Step 10a. Read-only: makes a fresh tools clone in TEMP, lists T: caches without clearing them, runs
      the gate, saves 70_LOGS\v1127_final_state.txt, runs `jarvis doctor`. Ends FINAL CHECK PASSED or STOP.
    ... same command with -Apply
      Step 10b. Only after the request is approved (D134). Clears the T: caches, repeats the gate, and runs
      install-jarvis.ps1 -Tag v1.1.27 -Apply ONCE if every check passes. Never run -Apply a second time.
#>
param([switch]$Apply, [switch]$SkipDoctor)  # -SkipDoctor: builder test runs only (step 8d is CJ's)

$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '20124de670a0bc7e5dcf1cf9ffe94e549a7c9124'
$pre  = "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1127.ps1"
$preBlob   = '620d667b0e342227ac3d12787a075d874039c000'
$clearBlob = '65507dc39b6fe6cae1a76c31d43329ede7196adc'
$target    = 'v1.1.26'
$targetMan = '200B2C7D9F7D7B88F8A2D8E32B86A8F1A6ABE8B2886494A911B5E50111C298CC'

# P-08 step 0 launch check
'PowerShell ' + $PSVersionTable.PSVersion.ToString()
if (-not (Get-Command Get-FileHash -ErrorAction SilentlyContinue)) { Import-Module "$env:WINDIR\System32\WindowsPowerShell\v1.0\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1" -ErrorAction Stop }
$null = Get-Command Get-FileHash -ErrorAction Stop

$label = (Get-Volume -DriveLetter T).FileSystemLabel
$pb = git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1127.ps1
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
$q = python -I -B $tool qualify --repo $repo --tag v1.1.27 --remote-check; $qExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir "C:\Jarvis\releases\$target"
$man = (Get-FileHash "C:\Jarvis\releases\$target\MANIFEST.json" -Algorithm SHA256).Hash
$tgt = Test-Path C:\Jarvis\releases\v1.1.27
$tag = git -C $repo rev-parse 'v1.1.27^{commit}'
if (-not $Apply) { python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > "$repo\70_LOGS\v1127_final_state.txt" 2>&1 }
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
powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\30_SCRIPTS\install-jarvis.ps1" -Tag v1.1.27 -Apply
$applyExit = $LASTEXITCODE
"APPLY EXIT $applyExit. Read the DEPLOYED / INSTALLED / STARTED / HEALTHY lines above, not this code. Do not run -Apply again."
exit $applyExit
