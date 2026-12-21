# v1.1.8 install runbook and approval request

**DRAFT until CJ signs the request at the end. Steps 3 to 5 have run: v1.1.8 is tagged. Nothing here authorizes an install.**

Written 2026-11-06 by Claude Code (builder), docs-only, under CJ's decision 4. It follows the signed v1.1.7 runbook (`10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`, blob `d10f2a052f833ebdce3b0e0a4c977070be98e744` as signed) and adds every lesson from the install of 2026-11-06. Authority: D68, D69, ADR-113, ADR-114, A8 and Session B section 10.2.

Values known on 2026-11-06 are filled in. The rest stay `<PLACEHOLDERS>`, filled at the step named below. Every behaviour comes from reading the code, or from the v1.1.7 run where marked CONFIRMED. **Steps 3 to 5 ran on 2026-11-06. Steps 6 onward have not run.**

## What changed from the v1.1.7 runbook

| Lesson of 2026-11-06 | Where it goes |
|---|---|
| Codex background processes survive quitting the app. CJ's JARVIS-scoped tripwire replaced a blanket stop. | "The maintenance window" below |
| CJ's window had no way to prove the runbook stayed as reviewed while it was being signed | Signature pin guard, step 9 |
| The tripwire and signature checks were separate from the block that runs Apply | Signature and tripwire gate, built into step 10b |
| Step 10a runs before CJ signs, and CJ authorized the builder to run it | Step 10a: agent runs it, under CJ's authorization |
| Step 10b needs CJ's own window, so variables from the agent's window do not carry over | Step 10b sets its own variables |
| Step 11 ran under CJ's pre-authorization, so verification started at once | Step 9's approval includes step 11 |
| `releases\history.json` changes during Apply | Step 11 effects list (CJ's ruling, 2026-11-06) |
| The `brain:models` time moves by itself | Steps 7a and 11 |
| Step 5's block deleted the stage before its values could be read | Step 5 reads first |
| After Apply the tripwire reports every Apply change as a stop | Step 11 classifies them item by item |
| The installer now exits 3 on `HEALTHY: NO` | Step 10b |
| Item 9 changes the rollback, and P-07 has expired | Step 2 and "Recovery plan" |
| Codex's audit of 2026-11-06: P-08 gains a D8 branch, and P-09 covers a failed Apply | Step 2, step 7d, step 10b and "Recovery plan" |
| A Windows PowerShell window that inherits PowerShell 7's module folders first cannot find `Get-FileHash` (confirm finding C1) | "Launch check", before the tools clone |
| `cmd /c start ... /wait` returned 0 on failed and interrupted suites, and `exit $LASTEXITCODE` inside double quotes returns 0 from a PowerShell prompt | Step 3a uses CJ's standing launch form, at BelowNormal |
| A test run can fail for reasons that are not the code | CJ's standing test-run rule, under "Rules for every step" |

## Rules for every step

- Do the steps in order. Any failed, missing or unverified gate blocks the release.
- Every commit after `91ff152318d13a5e5ef7d354b1a915a48289dc4e` stays inside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` or `RESUME.md`. Anything else voids the candidate (`jarvis_release.py:54,166-169`).
- After each commit: `git diff 91ff152318d13a5e5ef7d354b1a915a48289dc4e HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty.
- Reads of `C:\Jarvis` need CJ's authorization each time. "Agent" means the builder, under that authorization.
- Agents never read credentials, and never run Apply or `jarvis resume`.
- Save every output to a new file in `70_LOGS`, and record its SHA-256 for step 8.
- Every tool runs under the executable-input control below (audit H2).
- **Steps 6 to 11 are one exclusive maintenance window** (audit M3).
- **CJ's standing test-run rule (2026-11-06) governs every suite run here.** Normal desktop use during a run is allowed. Do not run another agent session on this repo, another suite or build, or other heavy jobs at the same time. On any failure, re-run that test alone 3 times, then the full suite once. A gate needs one complete clean full-suite run. The same test failing in two full runs is a finding.

## The maintenance window

**Before it opens, CJ quits the Codex desktop app.** The window opens when CJ names a start time. **Replaced by CJ's standing ruling of 2026-11-06 21:35 EST: the desktop app and its children may stay open, under the tripwire below.**

Quitting the app does not end everything. On 2026-11-06, three Codex background processes kept running: `codex.exe app-server --managed-daemon`, `codex.exe daemon pid-update-loop` and `codex-windows-sandbox-service.exe`. **Never stop or change a Codex process.** Each window's processes are read fresh, and CJ accepts them by process ID, or the window does not open.

**The tripwire, by CJ's ruling of 2026-11-06.** Codex activity that does not involve JARVIS-ENGINE or `C:\Jarvis` is logged and is not a stop. It stops only if:

1. a Codex process has a working directory or command line under the repo or `C:\Jarvis`;
2. a new or changed Codex session file has its working folder there;
3. the repo changes in a way the builder did not cause: HEAD, `origin/main`, `index.lock`, a tag, the working tree, or untracked files beyond the known ones;
4. `C:\Jarvis` changes in a way the step does not explain.

**Cannot tell means stop.** A process whose working directory cannot be read is a stop, except a service CJ accepted, which is watched by its service path and stops if it ever has a child process or a TCP connection.

**Preparing it.** `70_LOGS/v118_tripwire.ps1` is adapted from `70_LOGS/v117_tripwire.ps1`, with the values below taken fresh at window open. It reads `C:\Jarvis` as names, sizes and times only, and it writes only its own files in `70_LOGS`. It prints `TRIPWIRE PASS` or `TRIPWIRE STOP`, with exit 0 or 1.

| Value | Source |
|---|---|
| `<WINDOW_HEAD>` | `git rev-parse HEAD` at window open |
| Tag object and commit | Step 3 |
| Runbook path and blob | This file. The pinned blob changes once, at step 9. |
| Known untracked items | `.aider.chat.history.md`, `.aider.input.history`, `.aider.tags.cache.v4/`, `da` |
| Accepted processes | IDs and start times CJ accepts |
| Newest session file time | Read at window open |
| Live paths | `home\data\`, `home\watcher\`, `logs\`: the running engine writes there |

**Limits.** The tripwire does not cover gitignored files in the repo or the contents of the known untracked items. Live paths are counted, not read. It pins HEAD, so it retires with the window: record commits after it would stop it.

**HYPOTHESIS, unsettled:** a 12-hourly Codex task near 10:16 and 22:16. Plan the window away from those times unless this is settled first. Settling test: look for a new session file with this repo as its folder near those times.

## Where each tool runs (audit H2)

**`-I -B` is not source-only execution.** P-03 section 2 has the reasoning. The rule: run each tool from a fresh clone at the pinned commit. Where a tool cannot leave T:, run it only after clear and scan passes.

| Step | Tool | Runs from | Why |
|---|---|---|---|
| 3a | `run-test-suite.ps1` | T:, after clear and scan | It clones its own repo. Python then runs inside that clone. |
| 3b, 4 | `jarvis_release.py qualify` | Tools clone, with `--repo $repo` | The tool never needs to live in the repo it reads |
| 5 | `jarvis_release.py stage`, `verify` | Tools clone, with `--repo $repo` | Same |
| 6, 10b | `install-jarvis.ps1` | **T: only, after clear and scan** | It takes the repo from its own path, and its preflight and D0 refuse a repo off the AITOOLS drive |
| 7a, 10a, 11 | `INSTALLED_STATE_CHECK_1-6.py`, `P03_POST_CHECKS.py` | Tools clone | |
| 7a, 7b, 11 | `jarvis_release.py verify`, `schema` | Tools clone | |
| 7c | `jarvis.cmd doctor` | Installed release, CJ only | Not a repo tool |

**Pinned commit:** `91ff152318d13a5e5ef7d354b1a915a48289dc4e`. Its `30_SCRIPTS` and `20_SRC` trees equal the candidate's.

**Launch check.** Run this first in each PowerShell window that runs a step.

```powershell
$PSVersionTable.PSVersion.ToString()
if (-not (Get-Command Get-FileHash -ErrorAction SilentlyContinue)) { Import-Module "$env:WINDIR\System32\WindowsPowerShell\v1.0\Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1" -ErrorAction Stop }
(Get-Command Get-FileHash -ErrorAction Stop).CommandType
```

Expected: a version line, then `Function` in Windows PowerShell 5.1 or `Cmdlet` in PowerShell 7. **An error: stop. Nothing has changed.** Why it exists: a Windows PowerShell window that inherits PowerShell 7's module folders first cannot find `Get-FileHash` by itself, and later steps in this window use it. This repairs that window only.

**Set up the tools clone.** Run this once in each PowerShell window that runs a clone step.

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '91ff152318d13a5e5ef7d354b1a915a48289dc4e'
$pre  = "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1"
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

- **Expected:** the blob `0343b54c67c13c1f5289644de0affb21d6331fdb`, then the folder path as the last line, and exit 0.
- **Stop:** any other blob, a line starting `PREFLIGHT STOP:`, or any other exit code.

**Clear and scan.** Run this immediately before step 3a and step 6. Step 10b has it built in, and step 10a lists without clearing.

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
$pb = git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1
if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc' -and $pb -eq '0343b54c67c13c1f5289644de0affb21d6331fdb') {
    powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1"
    $LASTEXITCODE
    powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1" -Mode ScanT
    $LASTEXITCODE
} else { 'STOP: a script differs from its pinned blob. Nothing was cleared.' }
```

- **Expected:** `CLEARED: <n> .pyc files in <m> __pycache__ folders under 20_SRC and 30_SCRIPTS`, then 0, then `OK: no import candidates in T:\010_AITOOLS\JARVIS-ENGINE`, then 0.
- **Stop:** any line starting `STOP:`, `CLEAR STOP:` or `PREFLIGHT STOP:`, or any other exit code. Do not run the T: step.
- The v1.1.7 runbook's notes on what it clears and what stops it apply unchanged. `RECOVERY_CLEAR_T_CACHES.ps1` holds no release pins. **CJ's authorization of 2026-11-05 named the v1.1.7 steps. CJ authorized clear and scan at steps 3a, 6 and 10b for v1.1.8 on 2026-11-06 at 21:26 EST (step 2).**

Filled on 2026-11-06:

| Value | Meaning | Source |
|---|---|---|
| `91ff152318d13a5e5ef7d354b1a915a48289dc4e` | Audited candidate commit, the last commit that changed `20_SRC`, `30_SCRIPTS` or `40_TESTS`. It is also the tools commit P-08 and P-09 pin. | `git log -1 -- 20_SRC 30_SCRIPTS 40_TESTS`. Codex's READY audit must name it. If it names another commit, stop. |
| `0343b54c67c13c1f5289644de0affb21d6331fdb` | Git blob of `RECOVERY_TOOLS_PREFLIGHT_v118.ps1` | `git rev-parse` at that commit |
| 1523 | Exact test count | Full suite at that commit, `70_LOGS/v118_d90_suite.txt` |
| `af383f2a05164fc0742a1d6ed051920751353d58` | Git blob of signed P-08. Recording the signature changed the blob, as it did for P-03, so this differs from the text CJ signed (step 2). | `git hash-object` at the commit recording the signature |
| `96af8a67e5a6ef8d0a3f1f8fa20532baa51a07d7` | Git blob of signed P-09, the same way | `git hash-object` at the commit recording the signature |

Filled at the tag, 2026-11-06:

| Value | Meaning | Filled at |
|---|---|---|
| `60_AUDIT/AUDIT_20261106_v118_d90.md` | `60_AUDIT/AUDIT_<date>_v118_d90.md`, exact READY verdict. Codex sets the date when it writes the file. | Step 2 |
| `2e871ad233ff4a12090c4e40f855dab685275977` | Full SHA the tag points at | Step 3 |
| `309b78de6003cdebe2f01a242a59eeba514a2da1` | Tag object SHA | Step 3b |
| `60b76adc0c41f114fb5710afb1b6a6e18ad5dd09` | Tree of the tag | Step 5 |
| `44cd235a66ba1232ea2fd7ecc766e05ca68ffac2470d98d3dbe5a797e05a002f` | SHA-256 of the staged `MANIFEST.json` | Step 5 |
| `364` | Files in the manifest | Step 5 |
| `df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d` | SHA-256 of `20_SRC/jarvis_engine/core.py` in the manifest | Step 5 |

## Order at a glance

| Step | What | Who |
|---|---|---|
| 2 | Codex audit READY; findings fixed; P-08 reviewed, drilled and signed; P-09 reviewed and signed; CJ's open decisions made | Codex, builder, CJ |
| 3a | Clean-copy suite at the proposed tag commit | CJ authorizes; agent runs |
| 3b | Create and push the tag | CJ authorizes; release owner |
| 4 | Remote qualification | Agent |
| 5 | Record candidate identity | Agent |
| | **Window opens** | CJ |
| 6 | Host dry run, no Apply | CJ authorizes; agent runs |
| 7 | Verify target, rollback target, backup, recovery key | CJ authorizes; agent, plus CJ for the key |
| 8 | Record material state, risk, evidence bundle | Agent |
| 10a | Read-only final check. **Runs before step 9.** | CJ authorizes; agent runs |
| 9 | Exact CJ approval against step 10a's output, then the signature pin | CJ, then agent |
| 10b | Signature and tripwire gate, repeat the check, then Apply | CJ |
| 11 | Post-release verification | Pre-authorized in step 9; agent runs |
| | **Window closes** | Agent records it |

## Step 2: audit, playbook and decisions

- **Audit.** `60_AUDIT/AUDIT_20261106_v118_d90.md` is pushed, by a non-Claude model, with exactly one verdict. The qualifier accepts only the exact verdict `READY` (`jarvis_release.py:160`), so a `READY WITH MINOR FIXES` needs a confirming audit that says READY, as v1.1.7 did. `60_AUDIT/AUDIT_20261106_v118_confirm2.md` said READY WITH MINOR FIXES, so it does not qualify. The prompt for the confirming audit is at the end of `50_HANDOFF/HANDOFF_20261106_v118_d90.md`. A code change after the audit voids it.
- **P-08.** `10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` draft 5 is reviewed by Codex, its pins are final, and it is **SIGNED by CJ, 2026-11-06**. Text CJ signed: blob `99b310831f7edad52ff9b49290b51dcf203d8c2b`, SHA-256 `6a0d70ea6d51e583195e4ed3347b95661d203c75116c9d12227f596ffb5d1a29`. Any code change moves its pins and the preflight's.
- **D8 branch. Adopted by CJ on 2026-11-06.** It is P-08 section 3.1, so signing P-08 signs it. Its gate is `10_DOCS/P08_D8_GATE.ps1`.
- **P-09, failed-Apply cover.** `10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` draft 4 is reviewed by Codex, its pins are final, and it is **SIGNED by CJ, 2026-11-06**. Text CJ signed: blob `776d294ad5f1a45e3ff0bbe9ed581a5f83ad7f42`, SHA-256 `44d90414fa550f96a42e58fcc2c6b62916ac61cca00d50640eae7a735638eafe`. No drill covers it. Unsigned, a failure at D6, D7 or D8 that leaves Jarvis stopped on v1.1.7 stays uncovered: stop, take no pre-approved action, and report.
- **Clear and scan.** Authorized by CJ at steps 3a, 6 and 10b, 2026-11-06 21:26 EST.
- **Expected:** `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` gives `af383f2a05164fc0742a1d6ed051920751353d58`, and `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P09_FAILED_APPLY_v118.md` gives `96af8a67e5a6ef8d0a3f1f8fa20532baa51a07d7`.
- **Stop:** any finding open, any decision unmade.

**CJ's decisions, 2026-11-06 21:26 and 21:29 EST:**

- **Clear and scan** is authorized at steps 3a, 6 and 10b.
- **The whole-test D90 retry** is accepted.
- **D4-failure retry path, pre-authorized.** After a `DEPLOY FAILED (D4 tests)`, the agent may remove ONLY `C:\Jarvis\releases\.staging-v1.1.8`, after a reparse check. A second Apply needs a fresh CJ approval.
- **The tag's audit** is Codex's D90 READY: `60_AUDIT/AUDIT_20261106_v118_d90.md`, commit `34e7e57`.
- **L1 LOW accepted.** This is the single LOW finding in `60_AUDIT/AUDIT_20261106_v118_confirm2.md`, the script-inventory omission, fixed in commit `a0a62a4`. CJ accepts that fix without a further Codex confirm under the sign-off rule. It is NOT the L1 in `AUDIT_20261106_v118.md` (no-job force timeout), which was fixed and confirmed in `AUDIT_20261106_v118_confirm.md`.
- **Step 3a's full suite is dropped for this release,** because the code trees equal the Codex-audited `91ff152318d13a5e5ef7d354b1a915a48289dc4e`. The installer's D4 full suite still runs.

## Step 3: the tag

### 3a. Clean-copy suite at the proposed tag commit

**Replaced for v1.1.8 by CJ's decision of 2026-11-06 21:26 EST.** The full suite below does not run. Instead, at the proposed tag commit: `git diff --exit-code 91ff152318d13a5e5ef7d354b1a915a48289dc4e HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty, clear and scan passes, and only the tests that read repo files changed since that commit run, at BelowNormal, and all pass. Evidence: `70_LOGS/v118_pretag_fast.txt`. The installer's D4 full suite still runs. The text below is kept as the normal form.

Tags are immutable, and D4 runs at the tagged commit during Apply. If D4 failed on a tagged commit, the version could not be fixed or reused. Run clear and scan first. The standing test-run rule applies. Then, from the repo root, with HEAD at the proposed `2e871ad233ff4a12090c4e40f855dab685275977`. The first line reads Developer Mode, which decides the skip count:

```powershell
(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\AppModelUnlock').AllowDevelopmentWithoutDevLicense
powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' -Log 70_LOGS\v118_pretag_clean.txt -CopyName v118-pretag; exit (Get-Variable LASTEXITCODE -ValueOnly)"
$LASTEXITCODE
```

- **Expected, Developer Mode reads 0 or nothing:** 1,523 total, 1,505 passed, 18 skipped, 0 failed. CONFIRMED at `91ff152318d13a5e5ef7d354b1a915a48289dc4e`.
- **Expected, Developer Mode reads 1:** 1,523 total, 1,508 passed, 15 skipped, 0 failed. The three extra passes are the file-symlink security tests. Not run at this commit.
- **Expected, either way:** `EXIT CODE: 0` in the log as well as exit 0 returned, and the clone removed. Count the `M1 RETRY:` lines in the log and record them. A retry is not a failure under D90, but every one is evidence for v1.1.11.
- **Stop:** any other count, a different skip set, or a failure the standing test-run rule does not clear. A failure is re-run alone 3 times, then the full suite once, and the gate is one complete clean full-suite run. The same test failing in two full runs is a finding: stop.
- **Evidence:** the log and its SHA-256, and any failed run's log too.

### 3b. Create and push the tag

The qualifier's requirements are the v1.1.7 runbook's table: annotated, `Audit:` and `Tests:` on their own lines, the audit file in the tagged commit with the exact verdict `READY`, naming an ancestor commit, and nothing outside the doc paths changed since. **Point the tag at the commit recording CJ's P-08 and P-09 signatures,** or a later docs-only commit, as long as step 3a ran on exactly that commit. It cannot be `91ff152318d13a5e5ef7d354b1a915a48289dc4e` itself, which does not contain the audit.

Set up the tools clone first. ASCII only, so PowerShell 5.1 cannot change the text.

```powershell
$c = '2e871ad233ff4a12090c4e40f855dab685275977'
git rev-parse --verify "$c^{commit}"
git merge-base --is-ancestor 91ff152318d13a5e5ef7d354b1a915a48289dc4e $c; $LASTEXITCODE
git diff --name-only 91ff152318d13a5e5ef7d354b1a915a48289dc4e $c -- 20_SRC 30_SCRIPTS 40_TESTS
git cat-file -e "${c}:60_AUDIT/AUDIT_20261106_v118_d90.md"; $LASTEXITCODE
git tag -a v1.1.8 $c `
  -m "JARVIS v1.1.8 - maintenance release" `
  -m "Safe read of recorded events (L2). Failure-safe core shutdown (L1), and a service with no confirmed exit stays held. GUI README hard-link wording (K3). list_md skips multiply linked files (F-4). Rollback checks its expected tags and prints the data path (item 9). Installer exits 3 on HEALTHY: NO. No feature, schema, dependency or network-policy change." `
  -m "Clean-copy regression at audited commit 91ff152: 1523 run, no failures or errors." `
  -m "Audit: 60_AUDIT/AUDIT_20261106_v118_d90.md" `
  -m "Tests: 1523"
git cat-file -t v1.1.8
git cat-file -p v1.1.8
python -I -B $tool qualify --repo $repo --tag v1.1.8
git push origin refs/tags/v1.1.8
```

- **Expected:** the `rev-parse` prints the full SHA. `merge-base` and `cat-file -e` print 0. The `git diff` prints nothing. `cat-file -t` prints `tag`. `qualify` prints the JSON in step 4. The push reports `[new tag]`.
- **Stop:** any other result. **If `qualify` refuses, do not push.** Never use `--force`, and never move or reuse a pushed tag.

## Step 4: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.8 --remote-check
$LASTEXITCODE
```

- **Expected:** exit 0 and `{"tag": "v1.1.8", "commit": "2e871ad233ff4a12090c4e40f855dab685275977", "audited": "91ff152318d13a5e5ef7d354b1a915a48289dc4e", "audit": "60_AUDIT/AUDIT_20261106_v118_d90.md", "tests": 1523}`.
- **Stop:** any line starting `REFUSED:`.
- **Evidence:** `70_LOGS/v118_qualify_remote.txt`.

## Step 5: record candidate identity

`MANIFEST.json` names the commit, so its hash exists only after a stage. This stages into a disposable folder. **The values print before the delete, and the delete runs only if all three checks pass.**

```powershell
git rev-parse v1.1.8 "v1.1.8^{commit}" "v1.1.8^{tree}"
$r = Join-Path $env:TEMP ('jx-v118-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.8 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.8"
(Get-FileHash "$r\releases\.staging-v1.1.8\MANIFEST.json" -Algorithm SHA256).Hash
python -I -B -c "import json,subprocess; d=json.loads(subprocess.run(['git','show','v1.1.8:20_SRC/jarvis_engine/registry.json'],capture_output=True).stdout.decode('utf-8-sig')); [print(k,e['sha256']) for k,e in d['services'].items()]"
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
$m = Get-Content "$r\releases\.staging-v1.1.8\MANIFEST.json" -Raw | ConvertFrom-Json
$files = @($m.files.PSObject.Properties).Count; $files
$core = $m.files.'20_SRC/jarvis_engine/core.py'; $core
$rp = @(Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint); $rp.Count
if ($files -eq 364 -and $core -eq 'df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d' -and $rp.Count -eq 0) {
    Remove-Item -LiteralPath $r -Recurse -Force
    'REMOVED: the disposable stage'
} else { "STOP: stage kept at $r" }
```

`364` and `df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d` come from the audited set, computed before this block runs. Do not fill them from this block's own output.

- **Who:** CJ authorizes the disposable stage; agent runs. No `C:\Jarvis` access.
- **Expected:** `STAGED …`, `VERIFIED`, the hash, the seven pins, an empty reparse listing, `364`, `df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d`, `0`, then `REMOVED: the disposable stage`.
- **Stop:** any refusal, a pin that differs, `STOP: stage kept`, or any reparse point. A reparse point means do not delete: report.
- **Evidence:** `70_LOGS/v118_identity.txt`.

## Step 6: host dry run, no Apply

The window is open. Run clear and scan first.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.8 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v118_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.**

- **Who:** CJ authorizes; agent runs. This reads `C:\Jarvis`. It writes nothing.
- **Expected:** as the v1.1.7 runbook's step 6, with `current release v1.1.7`, `Upgrade v1.1.7 -> v1.1.8`, `v1.1.8 qualifies (Tests: 1523; 60_AUDIT/AUDIT_20261106_v118_d90.md)`, and `DRY RUN: nothing was changed.` Exit 0.
- **Stop:** exit 1 or 2, any `[STOP]`, any line starting `STOPPED:` or `INSTALL REFUSED:`, or a current release other than v1.1.7.
- **Evidence:** `70_LOGS/v118_dry_run.txt`.

## Step 7: target, rollback readiness, backup, recovery key

**7a. Target and rollback target.**

```powershell
git -C $clone rev-parse HEAD:10_DOCS/INSTALLED_STATE_CHECK_1-6.py   # 0d64fbc609b8e571289ebec4c1a0a40afa0bf72f
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v118_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v118_preinstall_state.txt 2>&1
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
```

- **Who:** CJ authorizes; agent runs. Read-only.
- **Expected:** rows 1 to 11 pass with v1.1.7 values: manifest `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9`, tests 1448, schema 22. `pause` is `running`, `node_restrictions` shows nothing unexplained, and `verify` prints `VERIFIED`. `previous` is `v1.1.6` today, and must become `v1.1.7` after install.
- **Not a difference:** the `at` refresh time inside `brain:models`.
- **Stop:** any row-1-to-11 failure, or any RECORD row that differs from the approval request.

**7b. Backups.** The matched pre-install backup cannot exist yet: Apply makes it at D7, and step 11 checks it.

```powershell
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

- **Expected:** `ok 22`, and a recent backup with non-zero size. Listing only: nothing is decrypted. **Stop:** not `ok 22`, or no recent file.

**7c. Recovery key: CJ only. No agent reads it.** CJ confirms the password-manager entry exists without revealing it, and runs `C:\Jarvis\bin\jarvis.cmd doctor`, reading `the backup key is stored` and `last good backup`. **Send back only:** "recovery key entry present: yes or no", "backup key stored: yes or no", and the last good backup date. **Stop:** either answer is no.

**7d. Playbooks signed.** Section 14 of P-08 is complete, the title no longer says DRAFT, and its blob equals `af383f2a05164fc0742a1d6ed051920751353d58`. The same for P-09 and `96af8a67e5a6ef8d0a3f1f8fa20532baa51a07d7`, unless CJ decided in step 2 to leave it unsigned. **Stop** if not.

## Step 8: material state, risk, evidence bundle

**Who:** agent, read-only, from the step 7 output.

- **Material state:** fill in the approval request from `70_LOGS/v118_preinstall_state.txt` plus `(Get-CimInstance Win32_OperatingSystem).BuildNumber`. Every value is read fresh.
- **Evidence bundle:** one line per item, `<SHA-256>  <path>`, sorted by path, covering the audits, the P-08 drill log, the M1 repetition results, `v118_pretag_clean.txt`, `v118_qualify_remote.txt`, `v118_identity.txt`, `v118_dry_run.txt`, `v118_preinstall_state.txt`, and the Developer Mode rerun log.

```powershell
(Get-FileHash 70_LOGS\v118_evidence_bundle.txt -Algorithm SHA256).Hash
```

**Before CJ signs, save the unsigned text:** copy this file to `70_LOGS\v118_runbook_presign.md`. Step 9's guard compares against it.

## Step 10a: read-only final check, before CJ signs

**This runs before step 9.** Its output is what CJ reviews and signs against. It applies nothing and deletes nothing. Its only write is the saved state file in `70_LOGS`.

**CJ authorizes; the agent runs it,** in the agent's own window with the tools clone set up, and reports the output and `$base`. That worked on 2026-11-06 (CONFIRMED). GitHub must be reachable, and T: must be mounted.

```powershell
$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc') { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1" -ListOnly; $clrExit = $LASTEXITCODE } else { $clr = 'CLEAR NOT RUN: the script differs from its pinned blob'; $clrExit = 1 }
$scan = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode ScanT; $scanExit = $LASTEXITCODE
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$q = python -I -B $tool qualify --repo $repo --tag v1.1.8 --remote-check; $qExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
$tgt = Test-Path C:\Jarvis\releases\v1.1.8
$tag = git -C $repo rev-parse 'v1.1.8^{commit}'
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > "$repo\70_LOGS\v118_final_state.txt" 2>&1
$clr
$scan
"list=$clrExit scan=$scanExit check=$chkExit qualify=$qExit current=$cur verify=$ver target_exists=$tgt tag=$tag"
if ($clrExit -eq 0 -and $scanExit -eq 0 -and $chkExit -eq 0 -and $qExit -eq 0 -and $cur -eq 'v1.1.7' -and $ver -eq 'VERIFIED' -and -not $tgt -and $tag -eq '2e871ad233ff4a12090c4e40f855dab685275977') {
    'FINAL CHECK PASSED: CJ may review and sign. Nothing was changed.'
} else { 'STOP: a final check failed. Do not sign.' }
```

- **Expected:** `WOULD CLEAR: 0 .pyc files ...`, `OK: no import candidates ...`, the status line, then `FINAL CHECK PASSED`. Rows 1 to 11 in `70_LOGS\v118_final_state.txt` match the request.
- **Stop:** the `STOP` line, or any row that differs. A scan stop on caches alone means something ran Python from T: after step 6: report it, and CJ decides.

## Step 9: exact CJ approval

CJ reads the completed request at the end of this file, straight after step 10a passes, fills in its re-check table from step 10a's output, and signs. **Autonomous preparation is never approval.**

**Signature pin guard.** After CJ signs, the agent compares this file with the saved unsigned copy, using `70_LOGS/v118_pin_signature.ps1`, adapted from `v117_pin_signature.ps1`. It accepts **only** a filled-in `Signature:` line and a filled-in `Date and time:` line. Any other changed line, or a different line count, prints `SIGNATURE PIN STOP` and pins nothing. On success it writes the runbook's blob to `70_LOGS/v118_tw_runbook_blob.txt`, which the tripwire then checks.

- **Expected:** `SIGNATURE PINNED: only the signature and date changed. Runbook blob <blob>`.
- **Stop:** `SIGNATURE PIN STOP`. The approval does not count until this is fixed and re-signed.

**Step 11 is pre-authorized by this approval.** CJ's signature covers the read-only step 11 straight after Apply, so verification starts without another request. It authorizes nothing else.

## Step 10b: gate, repeat the check, then installer Apply

**CJ runs this only after signing and after the signature pin.** It runs in CJ's own window, so it sets its own variables: `$base` is the folder the agent reported from step 10a. `-RemoteCheck` is always on, so GitHub must be reachable.

Paste this as one block, with the real values. **The signature and tripwire gate comes first:** if the pinned runbook blob differs, or the tripwire stops, nothing else runs. It then clears the T: caches and repeats step 10a's gate. Apply runs once, and only if every check passes. **Do not run it a second time, whatever it prints.** If it stops, Apply did not run: report to CJ.

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'; $pin = '91ff152318d13a5e5ef7d354b1a915a48289dc4e'; $base = 'C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-2fff0ddcb173'
$pre = "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v118.ps1"; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"
$rb = git -C $repo hash-object 10_DOCS\RELEASE_v118_INSTALL_RUNBOOK.md
$rbPin = "$(Get-Content "$repo\70_LOGS\v118_tw_runbook_blob.txt" -ErrorAction SilentlyContinue)".Trim()
$tw = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\70_LOGS\v118_tripwire.ps1" -Label 'before Apply'; $twExit = $LASTEXITCODE
"runbook=$rb pinned=$rbPin tripwire=$twExit"
if ($rb -ceq $rbPin -and $rbPin -and $twExit -eq 0) {
    $cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
    if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc') { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1"; $clrExit = $LASTEXITCODE } else { $clr = 'CLEAR NOT RUN: the script differs from its pinned blob'; $clrExit = 1 }
    $scan = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode ScanT; $scanExit = $LASTEXITCODE
    $chk = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
    $q = python -I -B $tool qualify --repo $repo --tag v1.1.8 --remote-check; $qExit = $LASTEXITCODE
    $cur = python -I -B $tool current --root C:\Jarvis
    $ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
    $tgt = Test-Path C:\Jarvis\releases\v1.1.8
    $tag = git -C $repo rev-parse 'v1.1.8^{commit}'
    $clr
    $scan
    "clear=$clrExit scan=$scanExit check=$chkExit qualify=$qExit current=$cur verify=$ver target_exists=$tgt tag=$tag"
    if ($clrExit -eq 0 -and $scanExit -eq 0 -and $chkExit -eq 0 -and $qExit -eq 0 -and $cur -eq 'v1.1.7' -and $ver -eq 'VERIFIED' -and -not $tgt -and $tag -eq '2e871ad233ff4a12090c4e40f855dab685275977') {
        powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.8 -Apply
        $LASTEXITCODE
    } else { 'STOP: a final check failed. Apply did not run.' }
} else { 'STOP: the signature pin or the tripwire failed. Nothing else ran.' }
```

**The recheck narrows the race; it does not close it.** The installer reads the same state again itself, and imports from T: while it runs. The exclusive window is the control for what remains.

**UNVERIFIED on the host:** this exact block has never run for real. Parsed, and its gate branches checked with every outside command mocked, in the sequence given to CJ: 15 of 15 in both shells, 2026-11-06. `70_LOGS/v118_10b_sequence.ps1`, `70_LOGS/v118_10b_check.ps1`, `70_LOGS/v118_10b_check_ps51.txt`, SHA-256 `f0d5c5e096cec2d786175e1c51854649f485c0a1b41be1c4012d9512802af853`.

**What happens, in order:** as the v1.1.7 runbook's table, D0 to D9, with `Ran 1523 tests`.

**Expected final lines, and all three must say YES:**

```text
DEPLOYED v1.1.8 (previous: v1.1.7; database: BACKED UP C:\Jarvis\backups\jarvis_<time>_pre-v1.1.8.db)
INSTALLED: YES
STARTED: YES
HEALTHY: YES
LOG: C:\Jarvis\logs\install_<time>.txt
```

**Exit codes, new in this release.** The installer that runs is the T: checkout at the candidate, so the v1.1.8 rule applies here:

| Exit | Means |
|---|---|
| 0 | All three YES |
| 1 | Refused or failed |
| 2 | Stopped by a check, or failed during Apply |
| 3 | Installed, but `HEALTHY: NO`. The install stands. |

Read the lines as well as the code.

**Stop conditions:**

- Any `DEPLOY FAILED (...)`, `INSTALL REFUSED` or `recovery FAILED` line, any of the three lines not YES, any exit but 0, or `Ran` not `1523`. Keep the output, do not retry, and report to CJ.
- **A failed Apply uses up v1.1.8.** After D5 the release folder blocks a re-run, and the tag cannot move.
- **If D4 fails during Apply** (`DEPLOY FAILED (D4 tests)`, `jarvis-deploy-lib.ps1:100-107`). From reading the code, not run. It stops before D5 promote (`:145`) and D6 stop (`:147`), so Jarvis keeps running v1.1.7, and `current`, the DB and the task are untouched. No backup is made, and `releases\v1.1.8` does not exist. Left behind: `releases\.staging-v1.1.8` and `scratch\u4-v1.1.8-<stamp>`, which holds `release_tests.txt`. **The same tag can be applied again with a fresh approval,** because D0 refuses only `releases\v1.1.8` (`:129`) and the tag is unchanged. **But `.staging-v1.1.8` must go first:** `stage` refuses while it exists (`jarvis_release.py:216-217`), and no code removes it. Removing it is a delete under `C:\Jarvis` that no playbook covers. **CJ pre-authorized it on 2026-11-06 at 21:26 EST:** after a D4 failure the agent may remove ONLY `C:\Jarvis\releases\.staging-v1.1.8`, after a reparse check. A second Apply needs a fresh CJ approval. D90's retries make this stop rarer, not impossible. Do not re-run: report, and CJ decides.
- **A failure at D6, D7 or D8 usually leaves Jarvis stopped on v1.1.7, with no automatic restart.** That is P-09, if signed. If it was not signed: stop, take no pre-approved action, and report.
- **A D8 failure that leaves `current` on v1.1.8** is P-08 section 3.1, never P-09. An unknown `current`, or a history failure nobody can explain, is neither: stop and report.
- **Any case no signed playbook covers means stop: take no pre-approved action, and report** (CJ's ruling, 2026-11-05).
- **If D9's automatic recovery ran,** P-08 does not apply. Report what the message says.

**Evidence:** the console output, and `C:\Jarvis\logs\install_<time>.txt`.

## Step 11: post-release verification

**Who:** pre-authorized by CJ's signature in step 9; the agent runs it, read-only, from the tools clone. Start when CJ reports the three lines.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v118_postinstall_state.txt 2>&1
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.8\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.8.db*' | Select-Object Name, Length, LastWriteTime
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.7
Select-String -Path C:\Jarvis\current\20_SRC\jarvis_engine\core.py -Pattern 'RECORDED_EVENT_LIMIT','class RecentEvents'
(Get-FileHash C:\Jarvis\current\20_SRC\jarvis_engine\core.py -Algorithm SHA256).Hash
python -I -B $post --t0 <APPLY_T0>
```

**1-6 rows with v1.1.8 values:**

| # | Check | Required after install |
|---|---|---|
| 1 | `current_tag` | `v1.1.8` |
| 2 | `release_json` | tag `v1.1.8`, commit `2e871ad233ff4a12090c4e40f855dab685275977`, audited `91ff152318d13a5e5ef7d354b1a915a48289dc4e`, tests `1523` |
| 3 | `manifest_problems` | Empty list |
| 4 | `manifest_sha256` | `44cd235a66ba1232ea2fd7ecc766e05ca68ffac2470d98d3dbe5a797e05a002f` |
| 5 | `pins` | 7 entries, all true |
| 6 | `schema_version` | 22 |
| 7 | `integrity_check` | `ok` |
| 8 | `latest_core_start` | Contains `release=v1.1.8`, and is newer than the Apply |
| 9 | `task_status` | `JarvisEngine` present and running |
| 10 | `healthz` | 200 |
| 11 | `restore_marker_present` | False |
| 12 | `previous` | **`v1.1.7`** |
| 13 | `previous_manifest_problems` | Empty list |
| 14-17 | Local switch, brain, providers, lanes, models | Equal to the approval request. The `at` time inside `brain:models` is not a difference. |

**Also required:**

| Check | Required |
|---|---|
| Matched backup | `$bk.Count` is exactly 1, counting actual `.db` files, with its `.manager.zip` beside it. `schema` prints `ok 22`. `-shm` and `-wal` may appear. Anything else is a stop: P-08 could not run. |
| Rollback target | `verify` on v1.1.7 prints `VERIFIED` |
| Installed code | `core.py` shows `RECORDED_EVENT_LIMIT = 1024` and `class RecentEvents`, and its SHA-256 is `df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d` |
| Effects reconciled | Only: new release folder, moved `current`, `releases\history.json` with exactly one new entry for the installed tag, backup pair and side files, scratch folder, install log, shortcuts, `jarvis.cmd`, restarted tray |
| Tripwire | Its baseline predates Apply, so it prints `TRIPWIRE STOP` for every Apply change. **That is expected here.** Classify each item against the effects list. Any Codex or repo item, or any item off the list, is a real stop. |
| Private access | Unchanged from the request. CJ's phone test is CJ-reported and optional. |
| Journal entry | The section 10.4 journal is not built, so write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v118_install.md` |

**When P-08 applies:** P-08 section 3. A failure in step 11 goes to P-08 only: no ad-hoc fix, no second install, no hand-copying. P-09 does not apply after a finished install.

**Then:** record the window close in a new file. The window stop file stays unchanged, because the evidence bundle hashes it. Update `RESUME.md`, `10_DOCS/RELEASES.md` and the handoff, docs only.

---

# CJ release approval request (ADR-114)

**NOT VALID YET.** This approval is not valid until every earlier step is green **and** the request has been re-checked against fresh state immediately before install. A blank field means the request is incomplete and cannot be signed.

**What is being approved:** one install, once, of the exact release below, on the exact target below, and the read-only step 11 that follows it. It approves nothing else.

## Candidate

| Field | Value |
|---|---|
| Audited candidate commit | `91ff152318d13a5e5ef7d354b1a915a48289dc4e` |
| Proposed tag | `v1.1.8` (annotated, immutable) |
| Tag commit | `2e871ad233ff4a12090c4e40f855dab685275977` |
| Tag object SHA | `309b78de6003cdebe2f01a242a59eeba514a2da1` |
| Tree hash of the tag | `60b76adc0c41f114fb5710afb1b6a6e18ad5dd09` |
| Manifest SHA-256 | `44cd235a66ba1232ea2fd7ecc766e05ca68ffac2470d98d3dbe5a797e05a002f` |
| Service pins | 7: aitools-watcher and dashboard `2e8ef56ded2534351e0a4273adcd5e5f592a9188f31efc03167adcc32d613411`; acceptance-fixture, prospecting-manager, site-finder, sample-maker and research-agent `b43738af042a88dd42327f6a740db1a4001e2c6b83cc4eb89a5b9745ce2d3e4c` |
| Change | L2, L1, K3, F-4, rollback expected tags and data-path line, installer exit 3, the audit's M2 and L1, diagnostics for M1 (M1 itself stays open: see Accepted defects), confirm fixes C1 and C2, and D90's bounded retry in six tests. No feature, schema, dependency or network-policy change. |

## Target

| Field | Value |
|---|---|
| Host | This PC, Windows 11 Home, build 26300 *(Read fresh: 26300, 2026-11-07)* |
| Install path | `C:\Jarvis` |
| Installed version | v1.1.7. Fresh: v1.1.7, 2026-11-07 10:56 EST |
| Installed manifest SHA-256 | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9`. Fresh: the same, 2026-11-07 10:56 EST |

## Material state

| Field | From step 11 of v1.1.7, 2026-11-06 | Fresh, step 10a, 2026-11-07 10:56 EST |
|---|---|---|
| Schema, from and to | 22 to 22 | 22, `ok 22` |
| DB integrity | `ok` | `ok` |
| Local model | `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` as reported by Ollama | The same |
| Local switch | `on` | `on` |
| Lanes | All six lanes in `local` mode | The same |
| Cloud providers | claude, groq, cerebras, openrouter all disabled | The same |
| Enabled integrations | None for cloud. 0 accounts, 0 project waivers | The same |
| Private access (enabled, port) | Enabled, port 8766, 127.0.0.1 only | The same, listening again since CJ resumed the dashboard |
| Config or switch changes in this release | None expected: `default_config.json` unchanged since v1.1.7 | None: no diff between v1.1.7 and v1.1.8 |
| Dashboard | Running, `healthz` 200 | Running, `healthz` 200, no failed marks, 2026-11-07 10:56 EST. CJ resumed it at about 21:47 EST on 2026-11-06 after it had been failed since 12:49 EST: see Accepted defects. `70_LOGS/v118_preinstall_state.txt` keeps the failed read |
| Paused agents | None at v1.1.7's pre-install read | `research-helper`, paused by `cj_gui` at 07:59 EST on 2026-11-06, CJ's own setting. `70_LOGS/v118_agent_pause_read.txt` |

## Evidence

| Item | Value |
|---|---|
| Different-model audit (named in the tag) | `60_AUDIT/AUDIT_20261106_v118_d90.md`, commit `34e7e57`, SHA-256 `6dabc59572fafaff51a2a67fb08851fd1f0873a0efbd74e4ce8d1936130c3ae4`, verdict **READY** |
| P-08 review and drill | Reviews: `60_AUDIT/AUDIT_20261106_v118.md`, `AUDIT_20261106_v118_confirm.md`, `AUDIT_20261106_v118_confirm2.md` (READY WITH MINOR FIXES, nothing above LOW, none in P-08). Drill on disposable roots: 121 of 121 under both module paths, builder at `eb522ee`. Codex's replay at `fa5b81b`: 121 of 121. |
| P-09 review | `60_AUDIT/AUDIT_20261106_v118_confirm.md` reviewed draft 1 against P-07 and the code. `AUDIT_20261106_v118_confirm2.md` checked step 0 only. No drill covers P-09. Mocked block checks: 25 of 25 in both shells. |
| Step 10a cache list and T: scan | `WOULD CLEAR: 0 .pyc files in 0 __pycache__ folders`, `OK: no import candidates`, 2026-11-07 10:56 EST, fresh tools clone. `70_LOGS/v118_10a_output_20261107.txt`, SHA-256 `19d6d37242d66566b0a3f7547a3cd0994e53970dd71fad88039a44954bb9b7b5` |
| Clean copy, normal host | `91ff152`: 1,523 total, 1,505 passed, 18 skipped, 0 failed, no retry fired, `70_LOGS/v118_d90_suite.txt`, SHA-256 `0de1d0222187cfeb6f0ccb11ac099fce3dbf558eb39f25f522038b9ae1506d03`. Step 3a's full suite was dropped by CJ for this release, 2026-11-06 21:26 EST: the code trees equal this commit. |
| Clean copy, Developer Mode on | Before D90, 13 fewer tests. `a938d64`: 1,510 total, 1,495 passed, 15 skipped, 0 failed, `70_LOGS/v118_gate_suite.txt`, SHA-256 `0595979e495c4f99683223cedbb6dd3ed145300d6a6d3541ffa593c1571b9923`. Codex at `fa5b81b`: first full run failed one test on M1 (`70_LOGS/v118_confirm2_audit_suite.txt`, SHA-256 `6132478d29eb5b7d2b6789a887778bc212798487061a3c558810096351ca4202`). That test then passed alone 3 of 3, and the repeat was clean: 1,510 total, 1,495 passed, 15 skipped, 0 failed (`70_LOGS/v118_confirm2_audit_suite_retry.txt`, SHA-256 `99624fd47384f753cf3ca8b2ecc86fe5551f015ac0435de8561591ac7311ae00`). |
| Clean copy at the tag commit (step 3a) | Full suite dropped by CJ. Fast 3a at `2e871ad233ff4a12090c4e40f855dab685275977`: code diff empty, clear and scan passed, the 24 tests that read changed repo files, 18 passed, 6 skipped, 0 failed, `EXIT CODE: 0`, `70_LOGS/v118_pretag_fast.txt`, SHA-256 `dbb2396c5cc1cede05e60fad033aceeef5fcc841b92ad8c91e22afa4b8b3a3b4` |
| Qualification with remote check | Exit 0, `70_LOGS/v118_qualify_remote.txt`, SHA-256 `b56ec287d7e577f6889eb32771e4e22fe35512a6ee77f7567a43b0fe7810ef6e` |
| Host dry run | Exit 0, `DRY RUN: nothing was changed.`, `Upgrade v1.1.7 -> v1.1.8`. `70_LOGS/v118_dry_run.txt`, SHA-256 `89734be1b34a3bbdddde9622b941c3e908fb75dec4ba1c5f3e7451854b0a552d` |
| Evidence bundle SHA-256 | `bdcfed9265329a8e16ef3a4e5c23d03c3c523c08ef95c4cbc82f35a4cb8d128a`, 40 items, `70_LOGS/v118_evidence_bundle.txt` |

## Accepted defects

| ID | Defect | Accepted by | Fix |
|---|---|---|---|
| M1 | Intermittent browser test failure in full-suite runs, cause unknown. It failed 3 of the 8 complete full runs since `6bf7157`, and each failed test passed alone. Not seen on an installed release. D90 retries the six tests it has hit, up to 3 attempts. | CJ, D90, 2026-11-06 20:26 EST: it does not block installs until fixed | v1.1.11, `10_DOCS/DESIGN_v119.md` section 1.1. D90 expires then. |
| Dashboard stall | A long engine stall can exhaust the dashboard's restart budget and leave it failed until CJ resumes it. It happened on 2026-11-06 at 12:49 EST, caused by the agent M1 load test. v1.1.8 does not change this. | CJ, 2026-11-06 21:47 EST | v1.1.11, with M1: recover by itself or alert clearly once the stall clears |

## Recovery plan

| Field | Value |
|---|---|
| Playbook | P-08, `10_DOCS/RECOVERY_PLAYBOOK_P08_ROLLBACK_v117.md` |
| Signed blob | `af383f2a05164fc0742a1d6ed051920751353d58` |
| Text CJ signed | Blob `99b310831f7edad52ff9b49290b51dcf203d8c2b`, SHA-256 `6a0d70ea6d51e583195e4ed3347b95661d203c75116c9d12227f596ffb5d1a29` |
| Tools commit | `91ff152318d13a5e5ef7d354b1a915a48289dc4e` |
| Rollback target | v1.1.7, manifest `2b519935…`, freshly verified: `VERIFIED`, 2026-11-07 10:56 EST |
| Matched backup | Made by Apply at D7, checked at step 11 |
| Latest encrypted backup | `jarvis-backup-20261107-020001.jvbk`, 966,120 bytes, 2026-11-07 02:00:02. Listed only, not decrypted or restored |
| Recovery key entry present | yes (CJ only, 2026-11-07 10:15 EST). Backup key stored: yes. Last good backup per `doctor`: `jarvis-backup-20261107-020001.jvbk`, 2026-11-07 07:00:02 UTC. Doctor: nothing wrong, runs from v1.1.7, `JarvisEngine` Running, core running, 0 held approvals, 0 open alerts |
| If Apply fails at D6, D7 or D8 with Jarvis stopped on v1.1.7 | P-09, blob `96af8a67e5a6ef8d0a3f1f8fa20532baa51a07d7` (text CJ signed: blob `776d294ad5f1a45e3ff0bbe9ed581a5f83ad7f42`, SHA-256 `44d90414fa550f96a42e58fcc2c6b62916ac61cca00d50640eae7a735638eafe`). Signed by CJ, 2026-11-06 |
| If Apply fails at D8 with `current` on v1.1.8 | P-08 section 3.1, the D8 branch |

## Risk statement, in plain English

This release changes little. It makes one in-memory list safe to read, makes shutdown keep going past a failure and never report a service stopped until its exit is confirmed, skips hard-linked files in lists, tightens the rollback tool and makes the installer report an unhealthy result. The schema does not change, so the database stays compatible both ways.

The main risks are in the install, not the code:

- Jarvis stops briefly during the install.
- A failure part-way could leave Jarvis stopped until CJ acts. P-09 and P-08's D8 branch cover the cases they name, and neither has run on a real install.
- Rollback has been drilled only on disposable data, never on this PC. If rollback needs a data restore, Jarvis comes back paused and P-08 leaves it paused.
- The installer has to run from T:, so its imports are covered only by clear and scan just before Apply.
- The known browser failure, M1, could still stop the install at D4 if a test stalls on all 3 of its attempts, or if it hits a test not yet on the list. That stop comes before Jarvis is touched, so v1.1.7 keeps running, but a new approval and a cleanup are then needed. CJ dropped step 3a's full suite, so D4 is the first full run on this exact commit; the code trees equal the audited `91ff152`, where it was clean.

## Expiry and voiding (proposed; CJ may change)

This approval is **single use**. It expires at the earliest of:

- the moment Apply starts;
- the end of the calendar day it is signed;
- any material change: a new commit to `20_SRC`, `30_SCRIPTS` or `40_TESTS`, a moved tag, a changed manifest, any field in Target or Material state changing, or a changed P-08 or P-09.

Any of those voids it, and a new approval is needed. Its step 11 pre-authorization lasts until step 11 finishes.

## Re-check, immediately before install

| Check | Result |
|---|---|
| Every step 2 to 8 is green | Yes. Step 3a by CJ's fast form. Step 7c by CJ's report, 2026-11-07 10:15 EST |
| Step 10a printed every expected value and `FINAL CHECK PASSED` | Yes, 2026-11-07 10:56 EST, re-run at CJ's decision of 10:15 EST because the 21:50 run was too old. Run by the builder |
| Exclusive maintenance window in force, with the accepted processes named | Yes, since 2026-11-06 21:36 EST. Accepted: daemon 45648, pid loop 14128, sandbox service 24428, and the Codex desktop app and its children under CJ's ruling of 21:35 EST. The tripwire stopped at 2026-11-07 10:17 on two Codex session files from 08:02:51; CJ ruled them explained at 10:55 and the session cutoff moved to 10:56:32. `70_LOGS/v118_window_open_20261106.txt` |
| `qualify --remote-check` run again just now, in step 10a | Yes, exit 0, 2026-11-07 10:56 EST |
| 1-6 rows 1-11 run again just now, in step 10a, same values as above | Yes. Same values as 2026-11-06 21:50; only the `brain:models` time differs. `70_LOGS/v118_final_state_20261107.txt`, SHA-256 `6d7bcdef0e7b1334facbfaabd2fcc916820dd83d10e17ab131efb74fe51aeb72` |
| No blank field left in this request | Yes, apart from CJ's signature and date below |

## CJ's approval

I approve one install of the exact release above, on this PC, with the recovery plan above, and the read-only step 11 that follows it.

Signature: CJ (Christopher Dreher)

Date and time: 2026-11-07 11:06 EST
