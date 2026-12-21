# v1.1.7 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

Written 2026-11-04 by Claude Code (builder), docs-only, unattended, and revised 2026-11-05 for audit findings H2, M3 and N1 to N8 and for CJ's rulings of that day. It covers every step between now and a verified install, in the order of the governing sequence in `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`. Step numbers match that sequence. Authority: D68, D69, ADR-113, ADR-114, A8 and Session B section 10.2.

Every behaviour below comes from reading the code at file:line. **None of the commands were run.** The exceptions are marked CONFIRMED.

**Candidate:** `2b4f0a8f582b17761b3a2c3492403c5068c43117`, audited READY. **State on 2026-11-05:** v1.1.7 tagged and pushed (step 3b), tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199` on commit `562a62c15b376543211185c55317de1ec206fb97`. v1.1.6 installed; v1.1.7 not installed.

## Rules for every step

- Do the steps in order. Any failed, missing or unverified gate blocks the release.
- Every commit after `2b4f0a8` stays inside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` or `RESUME.md`. Anything else voids the candidate (`jarvis_release.py:54,166-169`).
- After each commit: `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty.
- Reads of `C:\Jarvis` need CJ's authorization each time. "Agent" means the builder, under that authorization.
- Agents never read credentials, and never run Apply or `jarvis resume`.
- Save every output to a new file in `70_LOGS`, and record its SHA-256 for step 8.
- Every tool runs under the executable-input control below (audit H2).
- **Steps 6 to 11 are one exclusive maintenance window** (audit M3): one step at a time, and no parallel release, restore, cleanup or other agent session on `C:\Jarvis` or the T: repo. If that cannot be assured, stop.

## Where each tool runs (audit H2)

A matching git tree does not pin what Python imports, and plain `git status` hides ignored files. **`-I -B` is not source-only execution:** `-B` stops Python writing bytecode, not reading it. P-03 section 2 has the full reasoning and the limits. The rule: run each tool from a fresh clone at the pinned commit. Where a tool cannot leave T:, run it only after clear and scan passes.

| Step | Tool | Runs from | Why |
|---|---|---|---|
| 3a | `run-test-suite.ps1` | T:, after clear and scan | It clones its own repo and writes its log relative to it (`run-test-suite.ps1:20-21,53`). Python then runs inside that new clone. |
| 3b, 4 | `jarvis_release.py qualify` | Tools clone, with `--repo $repo` | The tool never needs to live in the repo it reads (`jarvis_release.py:143-174`) |
| 5 | `jarvis_release.py stage`, `verify` | Tools clone, with `--repo $repo` | Same |
| 6, 10 | `install-jarvis.ps1` | **T: only, after clear and scan** | **It cannot run from a clone.** It takes the repo from its own path (`install-jarvis.ps1:39`), and both its preflight and D0 refuse a repo off the AITOOLS drive (`jarvis-install-lib.ps1:250-254`, `jarvis-deploy-lib.ps1:126-127`). Its one exception, `C:\Jarvis\source`, is under `C:\Jarvis`, and D0 still refuses it. |
| 7a, 11 | `INSTALLED_STATE_CHECK_1-6.py`, `P03_POST_CHECKS.py` | Tools clone | The older `70_LOGS\installed_state_1-6.py` hard-codes the T: repo, so this copy takes it from its own location. Only that line differs. |
| 7a, 7b, 11 | `jarvis_release.py verify`, `schema` | Tools clone | Same as 3b |
| 7c | `jarvis.cmd doctor` | Installed release, CJ only | Not a repo tool |

**Pinned commit:** `8daf384a406aeec843483c0bde1ce001f8a5cdc4`. Its `30_SCRIPTS` and `20_SRC` trees equal the candidate's.

**Set up the tools clone.** Run this once in each PowerShell window that runs a clone step. It makes a new `jx-recovery-tools-<id>` folder in `%TEMP%` on C:, never under `C:\Jarvis`.

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '8daf384a406aeec843483c0bde1ce001f8a5cdc4'
$pre  = "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1"
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

- **Expected:** the blob `178d0465968d00e684d8bdcf8dc5e219b013c73c`, then the folder path as the last line, and exit 0.
- **Stop:** any other blob, a line starting `PREFLIGHT STOP:`, or any other exit code.
- **CONFIRMED:** the first real C: clone ran on 2026-11-05 for step 3b: exit 0, HEAD at the pin, `-Mode Check` exit 0.

**Clear and scan.** Run this immediately before step 3a and step 6. Step 10b has the same step built into its block, and step 10a lists the caches without clearing them. It is the same gate each time, because one simple rule is easier to follow.

CJ authorized this on 2026-11-05 as a runbook step, not a one-off. Those caches are gitignored and Python rebuilds them, and running tests or Python from T: can recreate them, so the clearing happens right before each T: step.

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
$pb = git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1
if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc' -and $pb -eq '178d0465968d00e684d8bdcf8dc5e219b013c73c') {
    powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1"
    $LASTEXITCODE
    powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT.ps1" -Mode ScanT
    $LASTEXITCODE
} else { 'STOP: a script differs from its pinned blob. Nothing was cleared.' }
```

- **Expected:** `CLEARED: <n> .pyc files in <m> __pycache__ folders under 20_SRC and 30_SCRIPTS`, then 0, then `OK: no import candidates in T:\010_AITOOLS\JARVIS-ENGINE`, then 0.
- **Stop:** any line starting `STOP:`, `CLEAR STOP:` or `PREFLIGHT STOP:`, or any other exit code. Do not run the T: step.
- **What it clears:** only files in a `__pycache__` folder under `20_SRC` or `30_SCRIPTS` whose name maps to a tracked `.py` source in that folder's parent, as `<module>.cpython-<ver>.pyc` or `<module>.cpython-<ver>.opt-<n>.pyc`, then the emptied folders. It never touches `40_TESTS` or `70_LOGS`, which the scan does not cover.
- **What stops it, with nothing deleted (audit N1):** a junction or link anywhere from the drive root through the repo to either tree root; or an orphan, a misnamed file, a non-`.pyc`, a nested folder, a reparse point or a tracked file in a `__pycache__`.
- **Before each deletion** it checks again that the path is still inside a tree, in a `__pycache__`, with every folder above it plain.
- **Limit:** the rule reads names, not contents. A file with a correct cache name beside a tracked source is treated as a rebuilt cache without its bytes being examined.
- **What it does not clear:** any other candidate, such as a loose `.pyc`, a `.pyd`, a `.pth` or a stray `.py`. The scan stops on those. Clearing them still needs a separate CJ authorization, which is what the pinned scan's stop message means.
- **If `CLEAR STOP` comes after deleting started,** such as a locked file or a failed re-check, some caches are gone, and the message says how many. That is harmless, because Python rebuilds them, but stop and report all the same.
- **CONFIRMED:** 110 of 110 checks on disposable roots under `70_LOGS`, including each tree root replaced by a junction, orphans and misnamed files with external canaries, a path swapped after planning, and stop, clear, pass with the real scan on a clone of the pinned commit. `-ListOnly` with this script on the real T: on 2026-11-05 listed 104 files in 5 folders, passed the name rule and changed nothing.
- **CONFIRMED:** the first real clearing of T: ran in step 3a on 2026-11-05: 104 `.pyc` files in 5 folders, exit 0, then a passing scan.

Placeholders:

| Placeholder | Meaning | Filled at |
|---|---|---|
| `<TAG_COMMIT>` | Full SHA the tag points at: `562a62c15b376543211185c55317de1ec206fb97` | Step 3 |
| `<MANIFEST_SHA256>` | SHA-256 of the staged `MANIFEST.json`: `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` | Step 5 |
| `<P03_BLOB>` | Git blob of the signed P-03 | Step 2 |
| `<P07_BLOB>` | Git blob of the signed P-07 | Step 2 |

## Order at a glance

| Step | What | Who |
|---|---|---|
| 2a | Different-model review of P-03: done, then re-check of P-03 and first review of P-07 | CJ pastes the prompt; Codex runs |
| 2b | Fix findings | Builder |
| 2c | CJ signs P-03 and P-07 | CJ |
| 2d | Clear-and-scan gate: authorized by CJ, first run in step 3a | Done, CJ's ruling of 2026-11-05 |
| 3a | Clean-copy suite at the proposed tag commit (added by the builder). **Done 2026-11-05.** | CJ authorizes; agent runs |
| 3b | Create and push the tag. **Done 2026-11-05.** | CJ authorizes; release owner |
| 4 | Remote qualification | Agent |
| 5 | Record candidate identity | Agent |
| 6 | Host dry run, no Apply | CJ authorizes; agent runs |
| 7 | Verify target, rollback target, backup, recovery key | CJ authorizes; agent, plus CJ for the key |
| 8 | Record material state, risk, evidence bundle | Agent |
| 10a | Read-only final check. **Runs before step 9.** | CJ |
| 9 | Exact CJ approval, against step 10a's output | CJ |
| 10b | Repeat the check, then installer Apply | CJ |
| 11 | Post-release verification | CJ authorizes; agent runs |

Step 1, the 1-6 read, was done on 2026-11-04 with no STOP. Step 10 was split on 2026-11-05 so that CJ can see the final check before signing (audit N5).

## Step 2: P-03 reviewed and signed

**2a. Review.** Codex reviewed P-03 draft 3 on 2026-11-04: `NEEDS CORRECTIONS` (`60_AUDIT/AUDIT_20261104_p03_review.md`). It re-checked P-03 draft 5 and reviewed P-07 draft 2 on 2026-11-05: `NEEDS CORRECTIONS` (`60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`). The current versions are P-03 draft 7 and P-07 draft 3, both signed.

- **Expected:** `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md` is pushed, by a non-Claude model, with exactly one verdict.
- **Stop:** `NEEDS CORRECTIONS`, or any finding that needs a code change. A code change voids the candidate.
- **Evidence:** the audit file and its commit.

**2b. Fixes.** The builder fixes findings in severity order, docs only. If a playbook's text changes, its blob changes, so a further re-check is the reviewer's and CJ's call. If a helper changes, the pinned commit changes too, and every pin in P-03, P-07 and this runbook must move with it.

**2c. Signature.** CJ fills in section 14 of each playbook and the builder records it. The title and status stop saying DRAFT. This commit is the normal candidate for `<TAG_COMMIT>`.

- P-03's expiry wording was settled by CJ on 2026-11-05 (P-03 section 12).
- P-07's ID and expiry were settled by CJ on 2026-11-05 (P-07 sections 1 and 12).
- **Expected:** `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` gives `<P03_BLOB>`, and the same for P-07 gives `<P07_BLOB>`.

**2d. Clear-and-scan gate.** Without clearing, the T: scan stops: on 2026-11-05 it found 109 candidates in `20_SRC` and `30_SCRIPTS`, which are 104 `.pyc` files and their 5 `__pycache__` folders (CONFIRMED). Nothing suggests any is wrong. They are simply outside every pin.

CJ ruled on 2026-11-05 that clearing them is a runbook step, not a one-off, so steps 3a, 6 and 10b are no longer blocked. The first clearing ran in step 3a on 2026-11-05. Clearing happens only inside those three steps, through the clear-and-scan step above, which each step's own authorization covers.

## Step 3: the tag

### 3a. Clean-copy suite at the proposed tag commit

**Done 2026-11-05 at `562a62c`, with CJ's authorization:** 1,448 total, 1,430 passed, 18 skipped, 0 failed, exit 0, the audited skip set, clone removed. Log `70_LOGS/v117_pretag_clean.txt`, SHA-256 `a014577612463fd536ff2542550bb521d5eb03fd0bd3ee169081cd5c55cb0826`. Record: `50_HANDOFF/HANDOFF_20261105_v117_tag.md`.

**This step is not in the governing sequence. The builder added it. CJ may drop it.**

Why it is here: tags are immutable. D4 runs at the tagged commit during Apply, and its checkout holds docs the audits never ran against. `test_gui_turn.py:235-243` reads the real `RESUME.md`. That is the only doc a test reads that changed since the last full run at `5b85817` (CONFIRMED by comparing the files changed with the files tests read). By reading, that test accepts any `PLAIN SUMMARY` text but would raise if the line were missing. If D4 failed on a tagged commit, `v1.1.7` could not be fixed or reused. A run now costs nothing permanent.

Run clear and scan first. Then run from `T:\010_AITOOLS\JARVIS-ENGINE`, with HEAD at the proposed `<TAG_COMMIT>`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\v117_pretag_clean.txt -CopyName v117-pretag
$LASTEXITCODE
```

- **Who:** CJ authorizes; agent runs. It uses the guarded disposable C: clone, never `C:\Jarvis` (`run-test-suite.ps1:4-8`).
- **Expected:** 1,448 total, 18 skipped, 0 failed, exit 0, clone removed. The 18 are the audited set.
- **Stop:** any other count, any failure, or a different skip set.
- **Evidence:** the log and its SHA-256.

### 3b. Create and push the tag

**What the qualifier enforces** (`jarvis_release.py:143-174`):

| Requirement | Code | Status today |
|---|---|---|
| Tag looks like `v1.2.3` | `:146` | `v1.1.7` fits |
| It is an annotated tag | `:148` | Use `git tag -a` |
| Message has `Audit: 60_AUDIT/<file>.md` on its own line | `:55,152-154` | CONFIRMED: the proposed text matches the regex |
| Message has `Tests: <N>` on its own line | `:56,152-154` | CONFIRMED; `1448` is the number D4 must see (`jarvis-deploy-lib.ps1:102-105`) |
| The audit file exists **in the tagged commit** | `:156-158` | So the tag cannot point at `2b4f0a8` |
| Its verdict is exactly `READY` | `:159-161` | CONFIRMED: `audit_facts` reads `READY` from the confirm audit. The first audit reads `READY WITH MINOR FIXES`, so it can never be named. |
| It names the audited commit | `:162-163` | CONFIRMED: `2b4f0a8f582b17761b3a2c3492403c5068c43117` |
| That commit is an ancestor of the tagged commit | `:164-165` | Check at tag time |
| Nothing outside the doc paths changed since | `:166-169` | CONFIRMED at writing: 0 paths |
| With `--remote-check`, GitHub's peeled tag equals the commit | `:170-173` | After the push |

**Which commit, and why.** Point the tag at **the commit on `main` that records CJ's P-03 signature**, or the latest docs-only commit after it, as long as step 3a ran on exactly that commit.

- **Not `2b4f0a8`:** it does not contain the audit, so `:157` refuses it.
- **Not `ac2f244`,** though it is the earliest commit that would qualify. The release folder is a full checkout of the tagged commit (`jarvis_release.py:222-228`). Tagging the signed commit means the immutable tag records the signed playbook and L3-fixed release plan that the approval relies on. The cost is that docs differ from the audited runs, which is why step 3a exists. If CJ drops step 3a, `ac2f244` becomes the safer choice.
- **The code is the same either way.** All trees under `20_SRC`, `30_SCRIPTS` and `40_TESTS` equal the candidate's.

**Done 2026-11-05 with CJ's authorization:** tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199`, `qualify` exit 0, pushed, and `git ls-remote` matches. Record: `50_HANDOFF/HANDOFF_20261105_v117_tag.md`. The block stays as the record of what ran. Set up the tools clone first, then run from the repo, on the local PC. ASCII only, so PowerShell 5.1 cannot change the text.

```powershell
$c = '<TAG_COMMIT>'
git rev-parse --verify "$c^{commit}"
git merge-base --is-ancestor 2b4f0a8f582b17761b3a2c3492403c5068c43117 $c; $LASTEXITCODE
git diff --name-only 2b4f0a8f582b17761b3a2c3492403c5068c43117 $c -- 20_SRC 30_SCRIPTS 40_TESTS
git cat-file -e "${c}:60_AUDIT/AUDIT_20261104_claude_v117_confirm.md"; $LASTEXITCODE
git tag -a v1.1.7 $c `
  -m "JARVIS v1.1.7 - maintenance release" `
  -m "Bound the core's in-memory event list to 1,024 entries; every event stays in SQLite. Close the database on the covered startup and shutdown failures. No feature, schema, dependency or network-policy change. Known defects L1 and L2 accepted by CJ on 2026-11-04." `
  -m "Clean-copy regression: 1448 run, 18 skipped, no failures or errors." `
  -m "Audit: 60_AUDIT/AUDIT_20261104_claude_v117_confirm.md" `
  -m "Tests: 1448"
git cat-file -t v1.1.7
git cat-file -p v1.1.7
python -I -B $tool qualify --repo $repo --tag v1.1.7
git push origin refs/tags/v1.1.7
```

- **Who:** CJ authorizes; the release owner runs it.
- **Expected:** the `rev-parse` prints the full SHA. `merge-base` and `cat-file -e` print exit code 0. The `git diff` prints nothing. `cat-file -t` prints `tag`. `qualify` prints the JSON in step 4. The push reports `[new tag]`.
- **Stop:** any other result. **If `qualify` refuses, do not push.** A local unpushed tag that is wrong goes to CJ. Never use `--force`, and never move or reuse a pushed tag.
- **Evidence:** the whole console output, plus `git rev-parse v1.1.7`, the tag object SHA.

## Step 4: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.7 --remote-check
$LASTEXITCODE
```

- **Who:** agent. It reads the repo and runs `git ls-remote` only (`jarvis_release.py:177-181`).
- **Expected:** exit 0 and this one line:

```json
{"tag": "v1.1.7", "commit": "<TAG_COMMIT>", "audited": "2b4f0a8f582b17761b3a2c3492403c5068c43117", "audit": "60_AUDIT/AUDIT_20261104_claude_v117_confirm.md", "tests": 1448}
```

- **Stop:** any line starting `REFUSED:`. For example, `the tag on GitHub points somewhere else (a moved tag)` means the push failed or the tag differs.
- **Evidence:** the output, saved as `70_LOGS/v117_qualify_remote.txt`.

## Step 5: record candidate identity

`MANIFEST.json` names the commit, so its hash exists only after a stage (`jarvis_release.py:250-251`). This stages into a disposable folder, using the unchanged tool.

```powershell
git rev-parse v1.1.7 "v1.1.7^{commit}" "v1.1.7^{tree}"
$r = Join-Path $env:TEMP ('jx-v117-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.7 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.7"
(Get-FileHash "$r\releases\.staging-v1.1.7\MANIFEST.json" -Algorithm SHA256).Hash
python -I -B -c "import json,subprocess; d=json.loads(subprocess.run(['git','show','v1.1.7:20_SRC/jarvis_engine/registry.json'],capture_output=True).stdout.decode('utf-8-sig')); [print(k,e['sha256']) for k,e in d['services'].items()]"
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
$m = Get-Content "$r\releases\.staging-v1.1.7\MANIFEST.json" -Raw | ConvertFrom-Json
$files = @($m.files.PSObject.Properties).Count; $files
$core = $m.files.'20_SRC/jarvis_engine/core.py'; $core
$rp = @(Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint); $rp.Count
if ($files -eq 356 -and $core -eq '62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219' -and $rp.Count -eq 0) {
    Remove-Item -LiteralPath $r -Recurse -Force
    'REMOVED: the disposable stage'
} else { "STOP: stage kept at $r" }
```

- **Who:** CJ authorizes the disposable stage; agent runs. No `C:\Jarvis` access.
- **Expected:** `STAGED …`, then `VERIFIED`, then the hash, recorded as `<MANIFEST_SHA256>`. The reparse listing is empty, then `356`, the `core.py` hash, `0`, and `REMOVED: the disposable stage`. The delete runs only after those three checks, so the values can be read first. The `files` map equals the audited 356-file set, so only `tag` and `commit` differ from `978db67d…`. `20_SRC/jarvis_engine/core.py` is `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` in the manifest.
- **Expected pins** (CONFIRMED at HEAD today, from `registry.json`):

| Service | SHA-256 |
|---|---|
| aitools-watcher, dashboard | `3034ced40337786a3498804909c715e2387899f2b73e6e899c4d509d3733e6a4` |
| acceptance-fixture, prospecting-manager, site-finder, sample-maker, research-agent | `332ffc050daf0525b598eb51ab0aea15b0902440726b48963330631e22d38980` |

- **Stop:** any refusal, a pin that differs, the line `STOP: stage kept`, or any reparse point in the folder. A reparse point means do not delete: report.
- **Evidence:** the output, saved as `70_LOGS/v117_identity.txt`.
- **Reading taken:** the release plan says "package hash", but no single package file exists. A release is a staged checkout. This runbook uses the tag's tree hash plus the manifest hash as the package identity.
- **CONFIRMED 2026-11-06:** this `stage` CLI form, run from a tools clone: `STAGED`, then `VERIFIED`, both exit 0. Evidence: `70_LOGS/v117_identity.txt`, SHA-256 `0220d77b8d3c835f1f01cd8831fb6fea5d94d9921844f106b6329b7062988214`, and `50_HANDOFF/HANDOFF_20261106_v117_identity.md`.

## Step 6: host dry run, no Apply

Run clear and scan first. Any `CLEAR STOP` or `PREFLIGHT STOP`: do not run this step. The maintenance window starts here.

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.7 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v117_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** Dry run is the default (`install-jarvis.ps1:4-5,30`).

- **Who:** CJ authorizes; agent runs. This reads `C:\Jarvis`.

| Part | Reads | Code |
|---|---|---|
| Specs | Shortcut folders, Edge's location, the Python path | `install-jarvis.ps1:48-51`, `jarvis-install-lib.ps1:46-83,103-110` |
| Preflight | Windows, PowerShell 5.1 and 7, Python 3.12 and `pythonw.exe`, the repo's drive label, the root guard, `qualify --remote-check` | `jarvis-install-lib.ps1:224-276` |
| State | `current`, the `JarvisEngine` task, the shortcuts, `jarvis.cmd`, the user PATH | `jarvis-install-lib.ps1:278-298` |

**Writes: none.** It returns before the code that does anything (`jarvis-install-lib.ps1:458-462`), and the install log is written only inside the Apply block (`:546-547`).

**Expected output,** in this order:

```text
Jarvis installer: install v1.1.7, root C:\Jarvis, DRY RUN
Preflight:
  [OK] Windows: ...
  [OK] Windows PowerShell 5.1: ...
  [OK] PowerShell 7: ...                    (WARN is acceptable: only the tests use it)
  [OK] Python 3.12: ...
  [OK] AITOOLS drive: the repo T:\010_AITOOLS\JARVIS-ENGINE is on AITOOLS
  [OK] Paths: C:\Jarvis passes the containment guard
  [OK] Release qualification: v1.1.7 qualifies (Tests: 1448; 60_AUDIT/AUDIT_20261104_claude_v117_confirm.md)
Found: current release v1.1.6; JarvisEngine task present; start-menu present, desktop present, tray-startup present, command present (on PATH)
Plan (upgrade):
  1. Upgrade v1.1.6 -> v1.1.7 (the database and every earlier release are kept)
  2. Deploy v1.1.7 with deploy-jarvis.ps1's steps: qualify, stage, the release's own tests, promote, stop JarvisEngine, back up the database, switch current, start, wait for it to report in; a failed start rolls back
  3-5. Write the three shortcut paths
  6. Write C:\Jarvis\bin\jarvis.cmd (the jarvis command)
  7. Start the tray icon (restart it if it runs)
  8. Wait up to 420 s for HEALTHY (core health green, dashboard answering)
DRY RUN: nothing was changed. Run again with -Apply to do this.
```

- A missing shortcut or a `not on PATH` result only adds or changes plan lines. It is not a stop, but record it.
- **Stop:** exit 1 or 2, any `[STOP]`, any line starting `STOPPED:` or `INSTALL REFUSED:`, or a current release other than v1.1.6.
- **Evidence:** `70_LOGS/v117_dry_run.txt`. Comparing `C:\Jarvis` before and after with the drill's fingerprint would prove "no writes" directly, if CJ authorizes it. This run also covers the suite's skipped `test_real_dry_runs_change_nothing`.

## Step 7: target, rollback readiness, backup, recovery key

**7a. Target and rollback target.** Run the 1-6 check from the tools clone. Check first that it is the reviewed file:

```powershell
git -C $clone rev-parse HEAD:10_DOCS/INSTALLED_STATE_CHECK_1-6.py   # 0d64fbc609b8e571289ebec4c1a0a40afa0bf72f
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v117_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v117_preinstall_state.txt 2>&1
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
```

- **Who:** CJ authorizes; agent runs. Read-only.
- **Expected:** rows 1 to 11 of `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` pass with their v1.1.6 values, `pause` is `running`, `node_restrictions` shows nothing unexplained, and `verify` prints `VERIFIED`. Record `private_access_enabled` and `private_access_port` in the approval request. `previous` is still `v1.1.5` today. It must become `v1.1.6` after install.
- **Not a difference:** the `at` refresh time inside `brain:models`, in `brain_settings`, moves on its own. Compare the rest of that value.
- **Stop:** any row-1-to-11 failure, or any RECORD row that differs from the approval request. A difference means the request must be redone.

**7b. Backups.** There are two kinds. **The matched pre-install backup cannot exist yet:** Apply makes it at step D7, so step 11 checks it. Before install, check the live DB and the nightly encrypted backup:

```powershell
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

- **Who:** CJ authorizes; agent runs. Listing only: nothing is decrypted.
- **Expected:** `ok 22`, and a recent backup file with non-zero size. These backups run nightly at 02:00 under the shipped defaults.
- **Stop:** not `ok 22`, or no recent file. A very old newest file also stops: report it, and CJ decides.
- **UNVERIFIED:** that any `.jvbk` can actually be restored. Only a real restore proves that, and none is authorized here.

**7c. Recovery key: CJ only. No agent reads it.** The recovery key is the text `set-backup-key.ps1` showed once, which CJ saved in a password manager. Nothing in Jarvis can check it, and it must never be pasted, typed or shown.

CJ does both of these:

1. Open the password manager and confirm the Jarvis recovery key entry exists and has a value. Do not reveal or copy it.
2. In PowerShell, run `C:\Jarvis\bin\jarvis.cmd doctor` and read the line `the backup key is stored` and the `last good backup` line. `doctor` reports presence only, never the value (`cli.py:664-667`, `keystore.py:177-178`). It opens the DB the engine's normal way, so CJ runs it, not an agent.

- **Send back:** only "recovery key entry present: yes or no", "backup key stored: yes or no", and the last good backup date.
- **Stop:** either answer is no.
- **Limit:** this proves the entry exists, not that it is the right key. P-03 itself needs no key (section 8), but the encrypted-backup route does.

**7d. Playbooks signed.** In P-03 and P-07, section 14 is complete and the title no longer says DRAFT. `git rev-parse HEAD:10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` equals `<P03_BLOB>`, and the same for P-07 equals `<P07_BLOB>`. **Stop** if not.

## Step 8: material state, risk, evidence bundle

**Who:** agent, read-only, from the step 7 output.

- **Material state:** fill in the approval request below from `70_LOGS/v117_preinstall_state.txt`, plus `(Get-CimInstance Win32_OperatingSystem).BuildNumber`. Every value must be read fresh.
- **Evidence bundle:** a text file with one line per item, `<SHA-256>  <path>`, sorted by path, covering at least both audits, `AUDIT_20261104_p03_review.md`, `AUDIT_20261105_p03_p07_recheck.md`, `AUDIT_20261105_n1-n8_confirm.md`, the saved T: scan output, `v117_pretag_clean.txt`, `v117_qualify_remote.txt`, `v117_identity.txt`, `v117_dry_run.txt`, `v117_preinstall_state.txt`, and the Developer Mode rerun log.

```powershell
(Get-FileHash 70_LOGS\v117_evidence_bundle.txt -Algorithm SHA256).Hash
```

- **Stop:** any item missing.
- **Reading taken:** nothing defines "evidence bundle hash", so this runbook defines it as the hash of that list.

## Step 10a: read-only final check, before CJ signs

**This runs before step 9.** Its output is what CJ reviews and signs against (audit N5). It applies nothing and deletes nothing: the clearing script runs with `-ListOnly`. Its only write is the saved state file in `70_LOGS`.

**CJ runs this, from CJ's own non-elevated PowerShell on the local PC.** GitHub must be reachable, and T: must be mounted. Set up the tools clone in that window, then paste this as one block, with the real `<TAG_COMMIT>`. **Keep the window open:** step 10b uses the same variables.

```powershell
$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc') { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1" -ListOnly; $clrExit = $LASTEXITCODE } else { $clr = 'CLEAR NOT RUN: the script differs from its pinned blob'; $clrExit = 1 }
$scan = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode ScanT; $scanExit = $LASTEXITCODE
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$q = python -I -B $tool qualify --repo $repo --tag v1.1.7 --remote-check; $qExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
$tgt = Test-Path C:\Jarvis\releases\v1.1.7
$tag = git -C $repo rev-parse 'v1.1.7^{commit}'
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > "$repo\70_LOGS\v117_final_state.txt" 2>&1
$clr
$scan
"list=$clrExit scan=$scanExit check=$chkExit qualify=$qExit current=$cur verify=$ver target_exists=$tgt tag=$tag"
if ($clrExit -eq 0 -and $scanExit -eq 0 -and $chkExit -eq 0 -and $qExit -eq 0 -and $cur -eq 'v1.1.6' -and $ver -eq 'VERIFIED' -and -not $tgt -and $tag -eq '<TAG_COMMIT>') {
    'FINAL CHECK PASSED: CJ may review and sign. Nothing was changed.'
} else { 'STOP: a final check failed. Do not sign.' }
```

- **Expected:** `WOULD CLEAR: 0 .pyc files in 0 __pycache__ folders ...`, `OK: no import candidates in T:\010_AITOOLS\JARVIS-ENGINE`, the status line, then `FINAL CHECK PASSED`. Rows 1 to 11 in `70_LOGS\v117_final_state.txt` match the request's Target and Material state.
- **Stop:** the `STOP` line, or any row that differs. Do not sign. A scan stop on caches alone means something ran Python from T: after step 6: report it, and CJ decides.
- **What CJ signs against:** this output and the completed request at the end of this file.

## Step 9: exact CJ approval

CJ reads the completed request at the end of this file, on the local PC, straight after step 10a passes and before step 10b. CJ fills in its re-check table from step 10a's output. **Autonomous preparation is never approval.** Steps 1 to 8 passing authorizes nothing.

## Step 10b: repeat the check, then installer Apply

**CJ runs this only after signing, in the same window as step 10a.** `-RemoteCheck` is always on, so GitHub must be reachable, and T: must be mounted.

Paste this as one block, with the real `<TAG_COMMIT>`. It clears the T: caches, then repeats step 10a's automatic gate fail-closed (audit M3). Apply runs once, and only if every check passes. **Do not run it a second time, whatever it prints.** If it stops, Apply did not run: report to CJ.

```powershell
$cb = git -C $repo hash-object 10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1
if ($cb -eq '65507dc39b6fe6cae1a76c31d43329ede7196adc') { $clr = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_CLEAR_T_CACHES.ps1"; $clrExit = $LASTEXITCODE } else { $clr = 'CLEAR NOT RUN: the script differs from its pinned blob'; $clrExit = 1 }
$scan = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode ScanT; $scanExit = $LASTEXITCODE
$chk = powershell -NoProfile -ExecutionPolicy Bypass -File $pre -Mode Check -Base $base -Commit $pin; $chkExit = $LASTEXITCODE
$q = python -I -B $tool qualify --repo $repo --tag v1.1.7 --remote-check; $qExit = $LASTEXITCODE
$cur = python -I -B $tool current --root C:\Jarvis
$ver = python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
$tgt = Test-Path C:\Jarvis\releases\v1.1.7
$tag = git -C $repo rev-parse 'v1.1.7^{commit}'
$clr
$scan
"clear=$clrExit scan=$scanExit check=$chkExit qualify=$qExit current=$cur verify=$ver target_exists=$tgt tag=$tag"
if ($clrExit -eq 0 -and $scanExit -eq 0 -and $chkExit -eq 0 -and $qExit -eq 0 -and $cur -eq 'v1.1.6' -and $ver -eq 'VERIFIED' -and -not $tgt -and $tag -eq '<TAG_COMMIT>') {
    powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.7 -Apply
    $LASTEXITCODE
} else { 'STOP: a final check failed. Apply did not run.' }
```

**The recheck narrows the race; it does not close it.** `$repo` and `$pre` come from the tools clone setup. The installer reads the same state again itself, and imports from T: while it runs. The exclusive window is the control for what remains.

**What happens, in order** (`jarvis-deploy-lib.ps1:111-189`, `jarvis-install-lib.ps1:490-536`):

| Step | Does | If it fails |
|---|---|---|
| D0 inputs | Tag, root, guard, drive label, `releases\v1.1.7` must not exist | Nothing changed |
| D1 qualify | Again, with the remote check | Nothing changed |
| D2-D3 stage | Clones to `releases\.staging-v1.1.7`, checks every file against git, writes the manifest | **v1.1.6 still running.** The staging folder may stay, and a re-run then refuses until it is looked at (`jarvis_release.py:216-217`). |
| D4 tests | The release's own suite in the staged checkout. Must print `Ran 1448 tests` then an `OK` line (`:100-107`). Scratch is `C:\Jarvis\scratch\u4-v1.1.7-<time>`. | **v1.1.6 still running.** Output in that folder's `release_tests.txt`. |
| D5 promote | Renames staging to `releases\v1.1.7`, verifies again | v1.1.6 still running. The folder now blocks a re-run (`:129`). |
| D6 stop | Stops the `JarvisEngine` task, waits up to 60 s | See the warning below |
| D7 backup | `backups\jarvis_<time>_pre-v1.1.7.db` and `.manager.zip` | **Jarvis stopped, current v1.1.6.** See the warning below. |
| D8 switch | Moves `current` to v1.1.7 in one call | **Jarvis stopped.** The message says where `current` is. See the warning below. |
| D9 start | Starts the task, waits up to 60 s for `core_start` with `release=v1.1.7` (`:114,199`) | Automatic recovery marks v1.1.7 failed and goes back to v1.1.6 (`:181-187`) |
| After | Writes shortcuts and `jarvis.cmd`, restarts the tray, waits up to 420 s for HEALTHY | Reported on the `HEALTHY:` line |

**Expected final lines, and all three must say YES:**

```text
DEPLOYED v1.1.7 (previous: v1.1.6; database: BACKED UP C:\Jarvis\backups\jarvis_<time>_pre-v1.1.7.db)
INSTALLED: YES
STARTED: YES
HEALTHY: YES
LOG: C:\Jarvis\logs\install_<time>.txt
```

**Read those lines, not the exit code.** `HEALTHY: NO` still exits 0 (`jarvis-install-lib.ps1:533-535`).

**Stop conditions:**

- Any `DEPLOY FAILED (...)`, `INSTALL REFUSED` or `recovery FAILED` line, any of the three lines not YES, or `Ran` not 1448. Keep the output, do not retry, and report to CJ.
- **A failed Apply uses up v1.1.7.** After D5 the release folder blocks a re-run, and the tag cannot move. Trying again needs CJ's decision and may need a new version.
- **A failure at D6, D7 or D8 usually leaves Jarvis stopped on v1.1.6, with no automatic restart.** P-03 does not apply, because `current` is not v1.1.7. Use `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md` once signed. Its section 3.1 lists what each stop leaves behind. Until it is signed, stop and report. That starting the task brings v1.1.6 back is still a HYPOTHESIS: this path has not been tested.
- **Any case no signed playbook covers means stop: take no pre-approved action, and report** (CJ's ruling, 2026-11-05). That includes a D6 stop where the engine may still be running, and a D8 failure that leaves `current` on v1.1.7 or unknown. CJ ruled on 2026-11-05 that P-03's trigger does not widen for that D8 case in v1.1.7.
- **If D9's automatic recovery ran,** P-03 does not apply either. Report what the message says. It marks v1.1.7 as failed.

**Evidence:** the console output, and `C:\Jarvis\logs\install_<time>.txt`.

## Step 11: post-release verification

**Who:** CJ authorizes; agent runs. Read-only. Use the tools clone.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v117_postinstall_state.txt 2>&1
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.7\.db$' })
$bk.Count
Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.7.db*' | Select-Object Name, Length, LastWriteTime
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool verify --dir C:\Jarvis\releases\v1.1.6
Select-String -Path C:\Jarvis\current\20_SRC\jarvis_engine\core.py -Pattern 'RECORDED_EVENT_LIMIT'
(Get-FileHash C:\Jarvis\current\20_SRC\jarvis_engine\core.py -Algorithm SHA256).Hash
```

**1-6 rows with v1.1.7 values:**

| # | Check | Required after install |
|---|---|---|
| 1 | `current_tag` | `v1.1.7` |
| 2 | `release_json` | tag `v1.1.7`, commit `<TAG_COMMIT>`, audited `2b4f0a8f582b17761b3a2c3492403c5068c43117`, tests 1448 |
| 3 | `manifest_problems` | Empty list |
| 4 | `manifest_sha256` | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` from step 5 |
| 5 | `pins` | 7 entries, all true |
| 6 | `schema_version` | 22 |
| 7 | `integrity_check` | `ok` |
| 8 | `latest_core_start` | Contains `release=v1.1.7`, and is newer than the Apply |
| 9 | `task_status` | `JarvisEngine` present and running |
| 10 | `healthz` | 200 |
| 11 | `restore_marker_present` | False |
| 12 | `previous` | **`v1.1.6`.** This now decides pass or stop. |
| 13 | `previous_manifest_problems` | Empty list |
| 14-17 | Local switch, brain, providers, lanes, models | Equal to the approval request's material state. The `at` refresh time inside `brain:models` moves on its own and is not a difference. |

**Also required:**

| Check | Required |
|---|---|
| Matched backup | `$bk.Count` is exactly 1, counting actual `.db` files only, with its `.manager.zip` beside it. `schema` on it prints `ok 22`. `-shm` and `-wal` may appear. Anything else is a stop: P-03 could not run. |
| Rollback target | `verify` on v1.1.6 prints `VERIFIED` |
| Bounded `recorded` list | `core.py` shows `RECORDED_EVENT_LIMIT = 1024` and `deque(maxlen=RECORDED_EVENT_LIMIT)`, and its SHA-256 is `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` |
| Effects reconciled | Only the changes the plan listed: new release folder, moved `current`, `releases\history.json` with exactly one new entry for the installed tag, backup pair, scratch folder, install log, shortcuts, `jarvis.cmd`, restarted tray |
| Journal entry | The section 10.4 journal is not built, so write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v117_install.md` with the evidence and the state left behind |

**Limit on the `recorded` check:** the list is in the running process's memory, so it cannot be read from outside. This proves the capped code is what is installed. The cap's behaviour is proved by the audited tests.

**When P-03 applies.** All of these must be true (P-03 section 3):

- `current` is v1.1.7, and the installer reported success.
- A check above failed and was recorded, or `healthz` stays non-200 after one normal restart of the logon task, or the engine repeatedly fails to report `core_start`.
- CJ decides to roll back.

A failure in step 11 goes to P-03 only: no ad-hoc fix, no second install, no hand-copying. P-03 itself starts with its own preflight. It does **not** apply to a data problem with a healthy schema, a security incident, or any failure while `current` is not v1.1.7.

**Then:** update `RESUME.md`, `10_DOCS/RELEASES.md` and the handoff, docs only.

## Post-install corrections (2026-11-06)

CJ directed these on 2026-11-06, after v1.1.7 was installed and verified. They change the instructions for any later use of this runbook. They do not change what was run, and they do not touch the approval request or CJ's signature below. The text CJ signed is commit `294b517`, blob `d10f2a052f833ebdce3b0e0a4c977070be98e744`.

| Where | Correction | Why |
|---|---|---|
| Step 5 block | Prints the file count and the `core.py` hash, and re-checks reparse points, before `Remove-Item`. The delete now runs only if all three pass. | As signed, the block deleted the stage without printing those values. On 2026-11-06 the builder paused before the delete to read them. The block now does the same. |
| Step 5 | "UNVERIFIED: this exact `stage` CLI form" becomes CONFIRMED 2026-11-06, with its evidence file. | It ran from a tools clone on 2026-11-06. |
| Step 11, Effects reconciled | Adds `releases\history.json`, with exactly one new entry for the installed tag. | **CJ's ruling, 2026-11-06:** this change during Apply is an expected effect of the `current` switch, not a stop. `switch` writes it, and `previous` reads it. |
| Steps 7a and 11 | The `brain:models` refresh time moves on its own and is not a difference. | It moved between the pre-install reads and step 11, with the rest of the value unchanged. |
| After step 11 (row added 2026-11-06, in the v1.1.8 build session) | Private HTTPS on v1.1.7: **CONFIRMED (CJ-reported, not agent-observed)**, 2026-11-06 07:57 EST, from the phone, a Samsung Galaxy S25 FE: login works and access is restricted as before. | Step 11 does not exercise the phone path. The builder did not observe this test. |

---

# CJ release approval request (ADR-114)

**NOT VALID YET.** This approval is not valid until every earlier step is green **and** the request has been re-checked against fresh state immediately before install. Values marked *from the 1-6 read* are dated 2026-11-04 and must be replaced by step 7 and step 8 values. A blank field means the request is incomplete and cannot be signed.

**What is being approved:** one install, once, of the exact release below, on the exact target below. It approves nothing else.

## Candidate

| Field | Value |
|---|---|
| Audited candidate commit | `2b4f0a8f582b17761b3a2c3492403c5068c43117` |
| Proposed tag | `v1.1.7` (annotated, immutable) |
| Tag commit | `562a62c15b376543211185c55317de1ec206fb97` |
| Tag object SHA | `0b8e0c87b78b126aa22713ac90b12ebfeda74199` |
| Tree hash of the tag | `75d73ef6457d48a3b77a4a896b8b84e7e5731246` |
| Manifest SHA-256 | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` |
| Service pins | 7, values in step 5: confirmed 2026-11-06 |
| Change | Bounded in-memory event list; DB closed on the covered failures. No feature, schema, dependency or network-policy change. |

## Target

| Field | Value |
|---|---|
| Host | This PC, Windows 11 Home, build 26300 *(Read fresh: Windows 11 Home, BuildNumber 26300, 2026-11-06 07:03)* |
| Install path | `C:\Jarvis` |
| Installed version | v1.1.6 *from the 1-6 read*. Fresh: v1.1.6, `core_start` `release=v1.1.6`, 2026-11-06 07:02 |
| Installed manifest SHA-256 | `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f` *from the 1-6 read*. Fresh: `3dbaff735ab27056523f779504934e849464afa8e6c1f83d23428f3b4f413e0f`, no manifest problems, seven pins true, 2026-11-06 07:02 |

## Material state

| Field | From the 1-6 read, 2026-11-04 | Fresh, step 7 |
|---|---|---|
| Schema, from and to | 22 to 22 | 22 live (`ok 22`). No migration among the seven code paths changed since v1.1.6, so 22 to 22 |
| DB integrity | `ok` | `ok` |
| Local model | `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` as reported by Ollama | `qwen3:8b`, digest `500a1f067a9f782620b40bee6f7b0c89e17ae61f686b92c24933e4ca4b2b8b41` as reported by Ollama |
| Local switch | `on` | `on` |
| Lanes | All six lanes in `local` mode | All six lanes in `local` mode |
| Cloud providers | claude, groq, cerebras, openrouter all disabled | claude, groq, cerebras, openrouter all disabled |
| Enabled integrations | None configured for cloud; private access not read at 1-6 | None for cloud. Private access is enabled, see the next row. 0 accounts, 0 project waivers |
| Private access (enabled, port) | Not read at 1-6 | **Enabled, port 8766**, listening on 127.0.0.1 only |
| Config or switch changes in this release | None | None: `default_config.json` is identical at v1.1.6 and v1.1.7 |

## Evidence

| Item | Value |
|---|---|
| Different-model audit, first | `60_AUDIT/AUDIT_20261104_claude_v117_release_gate.md`, commit `5b85817cba0a009f403223a63781b0d32809c9b8`, SHA-256 `4ce0f55006f768a2e6d9b6f53c9ba7eb9cfbea2f71a5201fb906d935e87e4a17`, verdict READY WITH MINOR FIXES |
| Different-model audit, confirmation (named in the tag) | `60_AUDIT/AUDIT_20261104_claude_v117_confirm.md`, commit `ac2f244522137acce839d2a8bd863e9acd465778`, SHA-256 `286b619fe8848fcd4a6777dc1ca31b6b84a487877468f4a26254eea80048195d`, verdict **READY** |
| P-03 review of draft 3 | `60_AUDIT/AUDIT_20261104_p03_review.md`, commit `b0bf0f9`, verdict NEEDS CORRECTIONS |
| P-03 re-check and P-07 review | `60_AUDIT/AUDIT_20261105_p03_p07_recheck.md`, commit `98ee0cc`, verdict NEEDS CORRECTIONS |
| Targeted confirm of P-03 draft 6, P-07 draft 3 and this runbook | `60_AUDIT/AUDIT_20261105_n1-n8_confirm.md`, commit `0274f7f`, verdict READY WITH MINOR FIXES |
| Step 10a cache list and T: scan | `WOULD CLEAR: 0 .pyc files in 0 __pycache__ folders`, `OK: no import candidates`, 2026-11-06 07:13. `70_LOGS/v117_10a_output.txt`, SHA-256 `0a113f87da48a0ffe7b116daa3a1833b4644e2455845b9c9c2ee06979751e568` |
| Clean copy and staged D4, normal host | 1,448 total, 1,430 passed, 18 skipped, 0 failed, exit 0 |
| Clean copy, Developer Mode on | 1,448 total, 1,433 passed, 15 skipped, 0 failed, exit 0 |
| Clean copy at the tag commit (step 3a) | 1,448 total, 1,430 passed, 18 skipped, 0 failed, exit 0, at `562a62c`. `70_LOGS/v117_pretag_clean.txt`, SHA-256 `a014577612463fd536ff2542550bb521d5eb03fd0bd3ee169081cd5c55cb0826` |
| Qualification with remote check | Exit 0, 2026-11-06. `70_LOGS/v117_qualify_remote.txt`, SHA-256 `0ffbffc0af719e2464eca94a0ce07d3818af9f36ac58195dd75f086e892d33d3` |
| Host dry run | Exit 0, 2026-11-06 07:01, matches step 6's expected output. `70_LOGS/v117_dry_run.txt`, SHA-256 `e4a04ded196f3acbcc36856f6c881cbb628fc363a2e09f7d05b70b96c806049f` |
| Evidence bundle SHA-256 | `78cc536af1ba44428c790750301c59a568a8db93d7f148fd985bb819e0b3e203`, `70_LOGS/v117_evidence_bundle.txt`, 20 items |

## Accepted defects

| ID | Defect | Accepted by | Fix |
|---|---|---|---|
| L1 | LOW. Remaining shutdown gaps in `core.py`: the DB can stay open and services unstopped on two paths | CJ, 2026-11-04 | Next candidate |
| L2 | LOW. A concurrent read of `recorded` can raise. Tests only; production has no reader. | CJ, 2026-11-04 | Next candidate |

Also held by CJ's ruling: L4/K3, GUI README wording, until after v1.1.7. F-1 and F-2 are not a gate, because v1.1.7 enables no cloud lane.

## Recovery plan

| Field | Value |
|---|---|
| Playbook | P-03, `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` |
| Signed blob | `2cb138823ca58f5963354eeae081954a4d4b9279` (draft 7 before signing: see `50_HANDOFF/HANDOFF_20261105_signoff_prep.md`) |
| Tools commit | `8daf384a406aeec843483c0bde1ce001f8a5cdc4` |
| Rollback target | v1.1.6, manifest `3dbaff73…`, freshly verified: `VERIFIED`, 2026-11-06 07:02 |
| Matched backup | Made by Apply at D7, checked at step 11 |
| Latest encrypted backup | `jarvis-backup-20261106-020000.jvbk`, 877,320 bytes, 2026-11-06 02:00:01. Listed only, not decrypted or restored |
| Recovery key entry present | yes (CJ only, 2026-11-06 07:10 EST). Backup key stored: yes. Last good backup per `doctor`: `jarvis-backup-20261106-020000.jvbk`, 2026-11-06 07:00:01 UTC. Doctor: nothing wrong |
| If Apply fails at D6, D7 or D8 | P-07, `10_DOCS/RECOVERY_PLAYBOOK_P07_FAILED_APPLY.md`, signed blob `407201bd2a16de2698a32c2bd423254f73eec70c`. Signed 2026-11-05, so no separate decision is needed |

## Risk statement, in plain English

This release changes very little: it stops one in-memory list growing forever and closes the database on some failures. The schema does not change, so the database stays compatible both ways.

The main risks are in the install, not the code:

- Jarvis stops briefly during the install.
- A failure part-way could leave Jarvis stopped until CJ acts.
- Rollback has been drilled only on disposable data, never on this PC. If rollback needs a data restore, Jarvis comes back paused and P-03 leaves it paused. Everything written since install moves aside, older grants and settings return, and resuming is a separate decision.
- The installer has to run from T:, so its imports are covered only by clear and scan just before Apply, not by a clone.
- Two known LOW defects are accepted.

## Expiry and voiding (proposed; CJ may change)

This approval is **single use**. It expires at the earliest of:

- the moment Apply starts;
- the end of the calendar day it is signed;
- any material change: a new commit to `20_SRC`, `30_SCRIPTS` or `40_TESTS`, a moved tag, a changed manifest, any field in Target or Material state changing, or a changed P-03 or P-07.

Any of those voids it, and a new approval is needed.

## Re-check, immediately before install

| Check | Result |
|---|---|
| Every step 2 to 8 is green | Yes. Step 7c is by CJ's report, 2026-11-06 07:10 EST |
| Step 10a printed every expected value and `FINAL CHECK PASSED` | Yes, 2026-11-06 07:13. Run by the builder under CJ's authorization of 07:12 EST |
| Exclusive maintenance window in force | Yes, since 06:54, with the three idle Codex background processes CJ accepted and CJ's amended tripwire. `70_LOGS/v117_window_stop_20261106.txt`, `70_LOGS/v117_tripwire_log.txt` |
| `qualify --remote-check` run again just now, in step 10a | Yes, exit 0, 2026-11-06 07:13 |
| 1-6 rows 1-11 run again just now, in step 10a, same values as above | Yes. Same values; only the `brain:models` timestamp differs. `70_LOGS/v117_final_state.txt`, SHA-256 `6836261d768140d3358fdc50a8e354aaf72df61a9a22a46586505487eeb8a190` |
| No blank field left in this request | Yes, apart from CJ's signature and date below |

Step 10b repeats step 10a's automatic gate after the signature, so it is not on this list. The 1-6 state read (`INSTALLED_STATE_CHECK_1-6.py`) remains step 10a's approval evidence for CJ and is not repeated in step 10b.

## CJ's approval

I approve one install of the exact release above, on this PC, with the recovery plan above.

Signature: CJ (Christopher Dreher)

Date and time: 2026-11-06 07:22 EST
