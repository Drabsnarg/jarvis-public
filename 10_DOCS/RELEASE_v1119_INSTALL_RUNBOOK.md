# v1.1.19 install runbook and approval request

**PREPARED ONLY. Nothing here has been run, and nothing here authorizes a tag or an install.**

DRAFT. Written 2026-11-12 by Claude Code (builder), docs-only. Models: `RELEASE_v117_INSTALL_RUNBOOK.md` (v1.1.7) and `RELEASE_v118_INSTALL_RUNBOOK.md` (that is v1.1.8, not v1.1.18). Release class is **Full** (D92, `10_DOCS/EXPEDITED_LOCAL_RELEASE_POLICY.md:20,37-40`): the qualified-tag path. Do not pass `-ExpeditedLocalInstall` (`install-jarvis.ps1:28`; `jarvis-install-lib.ps1:357` refuses Full on that path without the D93 switch, and D93 was a one-time exception for v1.1.18 only, `jarvis-install-lib.ps1:286`).

Labels: **CONFIRMED** (seen), **UNVERIFIED** (read in code, not run), **HYPOTHESIS**.

## Facts and placeholders

| Item | Value | Label |
|---|---|---|
| Proposed version | `v1.1.19`. CJ to confirm. | UNVERIFIED |
| v1.1.18 | **No v1.1.18 tag exists and none will be made.** v1.1.18 is the documented unqualified local install (D93) of `fe30a54a2d889548516da664d222f6cddcab1e96`. Never tag `fe30a54` later. Never move a tag. | CONFIRMED (`git tag --list`, RESUME.md) |
| Last tag | `v1.1.17`, tag object `31e021f`, commit `c6114b7` (`v1.1.16` also has a tag but failed staged D4 and was never installed) | CONFIRMED |
| Commits since `dfbb554` | `f61fe71` (11 test fixes), `c0be7f0` (`/brief` answered by the dashboard; engine no longer imports the GUI), `7654c20` (GuiServer request queue 64), `3a3b01b` (tests) | CONFIRMED (`git log`) |
| `<CANDIDATE_SHA>` | The commit Codex audits READY. `3a3b01b761f28714c7a878215c09e8c941c7db6d` was HEAD at writing. | UNVERIFIED |
| `<AUDIT_FILE>` | `60_AUDIT/<AUDIT_FILE>.md`. Verdict must be exactly `READY`. | placeholder |
| `<FULL_RESULT>`, `<TESTS_N>` | Clean-clone full suite on `3a3b01b`: `Ran 1767 tests`, `OK (skipped=18)`, exit 0, 1147 s, log `70_LOGS\daytime_20261112_full_3a3b01b.txt` (gitignored; SHA-256 `C10F055AF1E9AE14275CF6B8690A949431FF6EF1587AA833357FE8EF6212378B`). If the audited commit differs from `3a3b01b` in 20_SRC/30_SCRIPTS/40_TESTS, this run does not count. | CONFIRMED |
| `<TAG_COMMIT>`, `<TAG_OBJECT>`, `<MANIFEST_SHA256>` | Filled at steps 4 and 6 | placeholder |
| `<ROLLBACK_TARGET>` | Whatever is installed at install time. Verified at step 8. Today that would be `v1.1.18` (unqualified). The previous qualified one is `v1.1.17`. | UNVERIFIED |
| Installed at writing | `C:\Jarvis\current` -> `releases\v1.1.18`; its `RELEASE.json` commit `fe30a54a2d889548516da664d222f6cddcab1e96`. Schema 41. | CONFIRMED by the lead's read-only orientation (this author read nothing under `C:\Jarvis`) |
| Candidate schema | **42** (migration 42 in `20_SRC/jarvis_engine/db.py`, added in `04ecd3d`: research tables, `agent_grant` rebuilt). Installed is 41. | CONFIRMED by `git diff fe30a54 HEAD` |
| Gmail and Calendar mutation gates | OFF. Install must not change them. | Check at step 12 |

## Pre-install check items (carry into step 8; do not explain away)

1. **Inconsistency to flag:** v1.1.18's `RELEASE.json` shows a `"current": "v1.1.17"` field, but the symlink points at v1.1.18. Cause unknown. Record both reads at step 8 and ask CJ before going on.
2. **Schema moves 41 to 42.** Rollback to `<ROLLBACK_TARGET>` after the new release has started is the **data-restored path**: the pre-install backup replaces the database, everything written since install is moved aside, and Jarvis comes back **paused** (`jarvis-deploy-lib.ps1:325-351`; see the P-10 playbook). CJ must accept this before signing.
3. **Service pins changed.** `20_SRC/jarvis_engine/registry.json` differs from `fe30a54`. The v1.1.7 pin table is void. Step 6 reads the new pins.
4. **New outbound behaviour.** The candidate adds Research Desk (public SearXNG search, page fetch). Record the network policy and the grant tools in the request. Watchlists are opt-in and off by default (RESUME.md, daytime build entry). UNVERIFIED.
5. **Open defect:** `test_private_access_browser` is intermittent and UNRESOLVED. A possible cause is the backend backlog fixed in `7654c20`. HYPOTHESIS. Record it in Accepted defects.
6. **No v1.1.19 recovery tools preflight exists.** NOT FOUND: `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v118.ps1:41-46` pins `30_SCRIPTS` tree `fa19bd28...`, but the tree is now `5369025b60583f4568f61a0fea8e1915bd0ad9cf` (CONFIRMED by `git rev-parse HEAD:30_SCRIPTS`). Reusing it would stop. A new reviewed preflight is a prerequisite (step 7).
7. `30_SCRIPTS/rollback-jarvis.ps1` has the same blob as at `fe30a54` (`58920df7...`, CONFIRMED), and `30_SCRIPTS` is unchanged since `fe30a54`.

## Rules for every step

- In order. Any failed, missing or unverified gate blocks the release.
- Every commit after `<CANDIDATE_SHA>` stays inside `10_DOCS/`, `50_HANDOFF/`, `60_AUDIT/`, `70_LOGS/` or `RESUME.md`. Anything else voids the audit (`jarvis_release.py:54,375-378`). After each commit: `git diff <CANDIDATE_SHA> HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty.
- Suite runs alone (CJ standing rule). A browser failure is not proof of load: check Developer Mode first, re-run the test alone 3 times, then one full run. The same test failing in two full runs is a finding.
- After any agent load test: check `healthz`, the dashboard and failed marks, and report them in the handoff.
- Agents never read credentials, never run Apply, never run `jarvis resume`. Reads of `C:\Jarvis` need CJ's authorization each time.
- Save every output to a new file in `70_LOGS` and record its SHA-256.
- Steps 8 to 12 are one exclusive maintenance window: no other release, restore, cleanup or agent session on `C:\Jarvis` or the T: repo.
- No tag on `fe30a54`. No `--force`. No moved tag.

## Order

| Step | What | Who |
|---|---|---|
| 1 | Freeze: candidate SHA, full suite result | Builder |
| 2 | Codex audit says exactly READY | Codex |
| 3 | Docs-only closing commit | Builder |
| 4 | Clean-copy suite at the tag commit, then the annotated tag | CJ authorizes; builder runs |
| 5 | `qualify --remote-check` | Builder |
| 6 | Identity: stage to a disposable folder, manifest hash, pins | Builder |
| 7 | Tools clone with the new preflight | Builder |
| 8 | Dry run, then target, rollback target, backup, recovery key | CJ authorizes; builder runs; CJ for key |
| 9 | Signed request, playbooks signed | CJ |
| 10 | Final check, then Apply | CJ |
| 11 | Post-release verification | CJ authorizes; builder runs |
| 12 | Handoff, RESUME, RELEASES | Builder |

## Step 1: freeze and suite

Read `70_LOGS\daytime_20261112_full_3a3b01b.txt` when it ends. Record `<FULL_RESULT>`, `<TESTS_N>` and the skip set.

- **Expected:** 0 failed, 0 errors. A different count from the later D4 run is a stop.
- **Stop:** any failure. `test_private_access_browser` failing once goes to the standing rule above and is reported. Do not edit tests to pass.
- **Send back:** the final summary line and the log's SHA-256.

## Step 2: audit

Codex reviews `dfbb554..<CANDIDATE_SHA>` and the full-suite log, and writes `60_AUDIT/<AUDIT_FILE>.md`. The parser (`jarvis_release.py:337-349`) needs:

- a heading `Verdict` (optionally numbered), then the first bold words under it equal to `READY`. `READY WITH MINOR FIXES` does not qualify (`:369-370`);
- a line `Audited HEAD: <40-hex sha>` or `Range reviewed: <a>..<40-hex sha>` (`:346`).

**Stop:** any other verdict. Code fixes void the candidate; the audit must be redone on the new SHA.

## Step 3: closing commit

Commit the audit file, handoff and RESUME. Docs paths only (`jarvis_release.py:54`). `git diff <CANDIDATE_SHA> HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty. The result is `<TAG_COMMIT>`.

## Step 4: clean-copy suite, then the tag

**4a. Suite at `<TAG_COMMIT>`.** Uses a disposable C: clone (`30_SCRIPTS/run-test-suite.ps1:17`, params `-Log -Live -CopyName -Python`). Run from the T: repo with HEAD at `<TAG_COMMIT>`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -Command "[System.Diagnostics.Process]::GetCurrentProcess().PriorityClass='BelowNormal'; & '.\30_SCRIPTS\run-test-suite.ps1' -Log 70_LOGS\v1119_pretag_clean.txt -CopyName v1119-pretag; exit (Get-Variable LASTEXITCODE -ValueOnly)"
```

(form from `RELEASE_v118_INSTALL_RUNBOOK.md:202`.) **Expected:** `<TESTS_N>` total, 0 failed, same skip set as step 1. The D4 run during Apply must print the same total (`jarvis-deploy-lib.ps1:35-46`; where it is compared with `Tests:` is UNVERIFIED, read it again at step 8).

**4b. Tag.** The qualifier needs (`jarvis_release.py`): tag looks like `v1.2.3` (`:51,355`); annotated (`:357`); message line `Audit: 60_AUDIT/<file>.md` (`:55,361-363`); message line `Tests: <N>` (`:56,361-363`); the audit file inside the tagged commit (`:365-367`); verdict `READY` (`:369-370`); audited SHA named (`:371-372`) and an ancestor of the tag commit (`:373-374`); nothing outside doc paths changed since (`:375-378`).

```powershell
$c = '<TAG_COMMIT>'
git rev-parse --verify "$c^{commit}"
git merge-base --is-ancestor <CANDIDATE_SHA> $c; $LASTEXITCODE
git diff --name-only <CANDIDATE_SHA> $c -- 20_SRC 30_SCRIPTS 40_TESTS
git cat-file -e "${c}:60_AUDIT/<AUDIT_FILE>.md"; $LASTEXITCODE
git tag -a v1.1.19 $c `
  -m "JARVIS v1.1.19" `
  -m "<one-paragraph summary: Research Desk, readable settings, /brief answered by the dashboard, test fixes. Known defects accepted by CJ: list them.>" `
  -m "Clean-copy regression: <TESTS_N> run, <skipped> skipped, no failures or errors." `
  -m "Audit: 60_AUDIT/<AUDIT_FILE>.md" `
  -m "Tests: <TESTS_N>"
git cat-file -t v1.1.19
git cat-file -p v1.1.19
python -I -B $tool qualify --repo $repo --tag v1.1.19
git push origin refs/tags/v1.1.19
```

(shape from `RELEASE_v117_INSTALL_RUNBOOK.md:180-194`; `$tool` and `$repo` come from step 7.) **Expected:** rev-parse prints the SHA; merge-base exit 0; diff prints nothing; cat-file exit 0 and `tag`; `qualify` prints one JSON line; push reports `[new tag]`.

- **Who:** CJ authorizes; the release owner runs it.
- **Stop:** any other result. If `qualify` refuses, do not push. Never `--force`. A wrong unpushed tag goes to CJ.
- **Send back:** the console output and `git rev-parse v1.1.19` (`<TAG_OBJECT>`).

## Step 5: remote qualification

```powershell
python -I -B $tool qualify --repo $repo --tag v1.1.19 --remote-check
$LASTEXITCODE
```

(`jarvis_release.py:1074`; remote compare `:379-382`.) **Expected:** exit 0 and `{"tag": "v1.1.19", "commit": "<TAG_COMMIT>", "audited": "<CANDIDATE_SHA>", "audit": "60_AUDIT/<AUDIT_FILE>.md", "tests": <TESTS_N>}`. **Stop:** any `REFUSED:` line. Save as `70_LOGS/v1119_qualify_remote.txt`.

## Step 6: identity

```powershell
git rev-parse v1.1.19 "v1.1.19^{commit}" "v1.1.19^{tree}"
$r = Join-Path $env:TEMP ('jx-v1119-id-' + [guid]::NewGuid().ToString('N').Substring(0, 8))
New-Item -ItemType Directory $r | Out-Null
python -I -B $tool stage --repo $repo --tag v1.1.19 --root $r
python -I -B $tool verify --dir "$r\releases\.staging-v1.1.19"
(Get-FileHash "$r\releases\.staging-v1.1.19\MANIFEST.json" -Algorithm SHA256).Hash
Get-ChildItem $r -Recurse -Force -Attributes ReparsePoint | Select-Object FullName
```

(parser args `jarvis_release.py:1070-1071`; shape from the v1.1.7 runbook step 5.) **Expected:** `STAGED`, `VERIFIED`, the hash (`<MANIFEST_SHA256>`), empty reparse list. Read the file count and the service pins from the staged `registry.json` and record them. **Do not delete the folder until the values are saved**; delete only if the reparse list is empty, otherwise report. Save as `70_LOGS/v1119_identity.txt`.

## Step 7: tools clone and preflight

**Prerequisite, met 2026-11-12:** `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1`, blob `d3acd65a1d78d1684c3c15b4356edd81c00167e9` (commit `35e876a`; Codex READY in `60_AUDIT/AUDIT_20261112_v1119_preflight.md`). It allows only the tracked `20_SRC\psutil\_psutil_windows.pyd` at blob `6c73e366`. Tools pin used: tag commit `1ada998f1b0db0b969c877681ff0d4b28a1d36ac` (its `20_SRC` and `30_SCRIPTS` trees equal the audited `ddf602f`). The preflight is not in the `1ada998` tree, so **every `-Mode Check` runs it from `$repo`, never from `$clone`** (also at step 10).

Run the launch check from the v1.1.8 P-08 playbook step 0, then:

```powershell
$repo = 'T:\010_AITOOLS\JARVIS-ENGINE'
$pin  = '<CANDIDATE_SHA>'
(Get-Volume -DriveLetter T).FileSystemLabel
git -C $repo hash-object 10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1
$out = powershell -NoProfile -ExecutionPolicy Bypass -File "$repo\10_DOCS\RECOVERY_TOOLS_PREFLIGHT_v1119.ps1" -Mode Clone -Commit $pin
$out; $LASTEXITCODE
$base = @($out)[-1]; $clone = "$base\repo"; $tool = "$clone\30_SCRIPTS\jarvis_release.py"; $post = "$clone\10_DOCS\P03_POST_CHECKS.py"
```

(modes `-Mode Clone|Check|ScanT`, `-Commit`, `-Base`: `RECOVERY_TOOLS_PREFLIGHT_v118.ps1:19-33`.) **Expected:** the label `AITOOLS`, the pinned blob, the folder as the last line, exit 0. **Stop:** any `PREFLIGHT STOP:` or other exit. Before steps 8 and 10, clear and scan T: with `10_DOCS/RECOVERY_CLEAR_T_CACHES.ps1` then `-Mode ScanT`, as in the v1.1.7 runbook ("Clear and scan"); its pinned blob there (`65507dc3...`) must be re-read at the candidate (UNVERIFIED that it is unchanged).

`INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` contain no `1.1.x` literal (grep, CONFIRMED), but whether their row expectations fit schema 42 is UNVERIFIED. Read them at the candidate before use.

## Step 8: dry run, target, rollback target, backup, key

**8a. Dry run.** Clear and scan first. Dry run is the default (`install-jarvis.ps1:4-5,40`).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.19 *> T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v1119_dry_run.txt
$LASTEXITCODE
```

**Never add `-Apply` here.** `-RemoteCheck` is always on (`install-jarvis.ps1:133`). **Expected:** `[OK]` preflight lines, `v1.1.19 qualifies (Tests: <TESTS_N>; 60_AUDIT/<AUDIT_FILE>.md)` (`jarvis-install-lib.ps1:313`), `Found: current release <ROLLBACK_TARGET>`, an upgrade plan, `DRY RUN: nothing was changed`. **Stop:** exit 1 or 2, any `[STOP]`, `STOPPED:` or `INSTALL REFUSED:`, or a current release that is not what step 8b records.

**8b. Target and rollback target.** CJ authorizes the reads; the agent runs them read-only (read-only; reads `C:\Jarvis`).

```powershell
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
Get-Content C:\Jarvis\releases\history.json -Raw
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1119_preinstall_state.txt 2>&1
python -I -B $post >> 70_LOGS\v1119_preinstall_state.txt 2>&1
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

(`jarvis_release.py:1070-1071`.) **Expected:** `current` prints the tag the dry run found. `<ROLLBACK_TARGET>` is that tag and **is written into the request from this read, not from this document**. `verify` prints `VERIFIED`; `schema` prints `ok 41`. Check the `RELEASE.json` `current` field against the symlink (check item 1) and report both. **Stop:** any mismatch, or an unexplained check item 1.

**8c. Backups.** The matched pre-install backup is made by Apply, not before. Check the nightly encrypted backup exists and is recent:

```powershell
Get-ChildItem C:\JarvisBackup -Filter 'jarvis-backup-*.jvbk' | Sort-Object Name | Select-Object -Last 3 Name, Length, LastWriteTime
```

Restorability of any `.jvbk` is UNVERIFIED.

**8d. Recovery key: CJ only.** Confirm the password-manager entry exists without revealing it. In PowerShell run `C:\Jarvis\bin\jarvis.cmd doctor` (installed command written by `jarvis-install-lib.ps1`; used in the v1.1.7 runbook step 7c) and read `the backup key is stored` and `last good backup`. **Send back only:** entry present yes/no, key stored yes/no, last good backup date. **Stop:** either is no.

## Step 9: signed request and playbooks

CJ reads the completed request below and the two playbooks: `RECOVERY_PLAYBOOK_P10_ROLLBACK_v1119.md` and `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1119.md`. Both stay DRAFT until CJ signs. Autonomous preparation is not approval.

## Step 10: final check, then Apply

Run from CJ's own non-elevated PowerShell on the local PC, in the step 7 window. Run clear and scan, `-Mode Check -Base $base -Commit $pin`, `qualify --remote-check`, `current` (must equal `<ROLLBACK_TARGET>`), `verify` on it, and `Test-Path C:\Jarvis\releases\v1.1.19` (must be False). Use the v1.1.7 runbook's step 10b block with the tag, pins and tags changed; it is not repeated here to avoid a second unreviewed copy. Apply is:

**Added 2026-11-12:** that adapted block is `10_DOCS/RELEASE_v1119_STEP10.ps1` (builder-written, not independently reviewed; CJ decides whether to use it). With no switch it is step 10a (read-only; also runs `jarvis doctor` for step 8d). With `-Apply` it is step 10b: clear, the same gate, then the Apply below once. Builder test of 10a with `-SkipDoctor`: `FINAL CHECK PASSED`, exit 0 (`70_LOGS/v1119_step10a_builder_test2.txt`). The `-Apply` path has not been run (UNVERIFIED).

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.1.19 -Apply
$LASTEXITCODE
```

(`-Apply`: `install-jarvis.ps1:40`.) Do not add `-ExpeditedLocalInstall`, `-ScopedFullDeferral` or `-FrozenCommit`. **Run it once. Do not run it a second time, whatever it prints.**

- **Read the lines, not the exit code.** Required: `DEPLOYED v1.1.19`, `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`. Exit codes: 0 all good; 3 means `HEALTHY` was not YES; 4 means the workflow acceptance is pending or not recorded (`jarvis-install-lib.ps1:615-630`). Health waits up to 420 s (`install-jarvis.ps1:41`).
- **Acceptance prompt:** the installer asks `enter ACCEPTED: <what you verified>` (`install-jarvis.ps1:110-112`). CJ types it only after exercising the installed workflow. Blank is allowed and leaves the install healthy but incomplete (exit 4).
- **D4** runs the release's own suite; it must print the same total as `<TESTS_N>` and an `OK` line.
- **Stop:** `DEPLOY FAILED (...)`, `INSTALL REFUSED`, `recovery FAILED`, any line not YES. Keep the output, do not retry. A failed Apply uses up v1.1.19 (the release folder blocks a re-run, and tags never move).
- **Which playbook:** `DEPLOY FAILED` at D6, D7 or D8 -> P-11. Install finished but `HEALTHY: NO` or step 11 fails -> P-10. A D9 failure ran the installer's own automatic recovery (`Invoke-JarvisRecovery`, `jarvis-deploy-lib.ps1:353`); neither playbook applies; report. Anything else: stop, take no pre-approved action, report.

## Step 11: post-release verification

Read-only, tools clone. Save as `70_LOGS/v1119_postinstall_state.txt`.

```powershell
python -I -B "$clone\10_DOCS\INSTALLED_STATE_CHECK_1-6.py" > 70_LOGS\v1119_postinstall_state.txt 2>&1
python -I -B $tool current --root C:\Jarvis
python -I -B $tool previous --root C:\Jarvis
python -I -B $tool verify --dir C:\Jarvis\current
python -I -B $tool verify --dir C:\Jarvis\releases\<ROLLBACK_TARGET>
$bk = @(Get-ChildItem C:\Jarvis\backups -Filter 'jarvis_*_pre-v1.1.19.db' | Where-Object { $_.Name -match '^jarvis_.+_pre-v1\.1\.19\.db$' })
$bk.Count
python -I -B $tool schema --file $bk[0].FullName
python -I -B $tool schema --file C:\Jarvis\home\data\jarvis.db
```

| Check | Required |
|---|---|
| `current` | `v1.1.19`; `RELEASE.json` tag, commit `<TAG_COMMIT>`, audited `<CANDIDATE_SHA>`, tests `<TESTS_N>` |
| Manifest | `VERIFIED`; hash equals `<MANIFEST_SHA256>`; service pins match step 6 |
| `previous` | `<ROLLBACK_TARGET>`; it verifies |
| Schema | live `ok 42` (UNVERIFIED expected string); matched backup `ok 41` |
| Matched backup | exactly one `.db`, its `.manager.zip` beside it |
| Health | `core_start` shows `release=v1.1.19`, task running, `healthz` 200, no failed marks (CJ health-check-after-load rule) |
| Gates | Gmail and Calendar mutation gates still OFF (read from settings, not from this document) |
| `history.json` | exactly one new `switch` entry for `v1.1.19`, plus one `workflow_acceptance` entry when ACCEPTED was typed (CJ's ruling, 2026-11-13: expected effect; reworded after signing, signed text in 60cdf4f) |
| Private access | enabled flag and port equal the request's recorded values |

Any failure goes to P-10 only. No ad-hoc fix and no second install.

## Step 12: records

Write `50_HANDOFF/HANDOFF_<YYYYMMDD>_v1119_install.md` (changes, evidence, CONFIRMED vs UNVERIFIED, known issues). Update `RESUME.md`, `10_DOCS/RELEASES.md`, commit, push, confirm the push.

---

# CJ release approval request

**Filled 2026-11-12 from this session's reads (logs in `70_LOGS`, gitignored).** Still invalid until CJ confirms the key (step 8d), signs, and step 10 re-checks fresh state. Blank means incomplete. It approves one install of the exact release below, once.

| Field | Value |
|---|---|
| Release class | Full (D92), qualified-tag path |
| Audited commit | `ddf602fc3ea02fef76f1249ea26314389b947082` |
| Tag, commit, object | `v1.1.19`, `1ada998f1b0db0b969c877681ff0d4b28a1d36ac`, `4c95682cfd54d967db2e0d736bd73a77f784349d` |
| Audit | `60_AUDIT/AUDIT_20261112_v1119_brief_boundary.md`, verdict READY |
| Suite | `Ran 1767 tests`, `OK (skipped=18)`, exit 0; logs: `70_LOGS/daytime_20261112_full_3a3b01b.txt`, `70_LOGS/v1119_pretag_clean.txt` (SHA-256 `C79EF3FF...81B6`) |
| Manifest SHA-256 / pins | `C2682A3652AE6D7517E067C3313B1F023BAD72E7C5E1D49BCD49EF71B1A7B4D8`, 2854 files / `registry.json` SHA-256 `06829A2B...0CCFD` (`70_LOGS/v1119_identity.txt`) |
| Dry run (step 8a) | exit 0, `v1.1.19 qualifies (Tests: 1767; ...)`, `Found: current release v1.1.18`, `DRY RUN: nothing was changed` (`70_LOGS/v1119_dry_run.txt`) |
| Target (fresh, step 8b) | `v1.1.18`, commit `fe30a54a2d889548516da664d222f6cddcab1e96`, schema `ok 41`, integrity `ok`, healthz 200, no failed marks (`70_LOGS/v1119_preinstall_state.txt`) |
| Rollback target (fresh, step 8b) | `v1.1.18`, `VERIFIED`, manifest SHA-256 `A48F1332D2ED6F6271EA2E173927CEBF96D34AFC37CEDF5960BC68872D55660D` |
| Schema change | 41 -> 42. Rollback after start restores data and ends paused (accepted: yes, CJ G1 2026-11-12) |
| `RELEASE.json` "current" inconsistency | explained: it records the rollback target at plan time (`jarvis_release.py:204-249`; handoff `HANDOFF_20261112_v1119_tag_preflight_stop.md`) |
| Accepted defects | `test_private_access_browser` intermittent (UNRESOLVED); audit LOW 1 and LOW 2; `pilot.py:80,104,126` upward import |
| Gmail and Calendar mutation gates | OFF before (no source outside `40_TESTS` sets `_gmail_mutations_enabled` / `_calendar_mutations_enabled`; default False); must be OFF after |
| Private access (enabled, port) | `false`, `8766` |
| Recovery | P-10 blob `36fb86d9d498fbc700fc2daa6c44245e09279188`, P-11 blob `0efda0d34363450fcfa0feb2cc4af1d9203d95a4`; tools preflight blob `d3acd65a1d78d1684c3c15b4356edd81c00167e9`; latest `.jvbk`: `jarvis-backup-20261112-020000.jvbk`; key present (CJ only): yes (CJ, step 8d, 2026-11-13 09:13 -05:00) |
| Expiry | Single use. Void on Apply start, end of the signing day, or any change to the tag, manifest, state above, or either playbook. |

Signature: CJ (Christopher Dreher), applied by CJ with `10_DOCS/SIGN_v1119.ps1`   Date and time: 2026-11-13 09:13 -05:00   Text signed: request blob de7fbaad18f7016200a439bcadbc5f4a41b88295, SHA-256 560BECAE8A4806B87F6B688804C4CF09F54381B427FF2B248BF7E5344B4F9E51; P-10 blob 36fb86d9d498fbc700fc2daa6c44245e09279188; P-11 blob 0efda0d34363450fcfa0feb2cc4af1d9203d95a4
