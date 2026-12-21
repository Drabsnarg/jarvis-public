# Handoff: v1.1.7 installed and verified, runbook steps 6 to 11 closed — 2026-11-06

Builder: Claude Code (Opus 5.5). CJ ran step 10b. The builder ran step 11 under CJ's pre-authorization, read-only, from a tools clone. This file is also step 11's journal entry, because the section 10.4 journal is not built.

**Result: v1.1.7 is installed, healthy and verified on this PC. Step 11 passed with no STOP.** No recovery step ran. Apply ran once. No code changed: every commit stays docs-only, and `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty.

## What changed and why

| Item | Change |
|---|---|
| Installed release | v1.1.6 to v1.1.7, tag object `0b8e0c87b78b126aa22713ac90b12ebfeda74199` on `562a62c15b376543211185c55317de1ec206fb97` |
| Purpose of the release | Bounds the in-memory event list to 1,024 entries and closes the database on the covered failures |
| Runbook | Committed as CJ signed it at 07:22 EST, in `294b517`, blob `d10f2a052f833ebdce3b0e0a4c977070be98e744` |
| Window | Opened 06:54, closed 07:52, 2026-11-06. Record: `70_LOGS/v117_window_close_20261106.txt` |

## Files touched

`10_DOCS/RELEASE_v117_INSTALL_RUNBOOK.md`, `10_DOCS/RELEASES.md`, `RESUME.md` and this handoff. New gitignored evidence is in `70_LOGS`, listed below.

## Step 10b, as CJ reported it (07:44 EST)

`DEPLOYED v1.1.7 (previous: v1.1.6; database: BACKED UP C:\Jarvis\backups\jarvis_20261106-072715_pre-v1.1.7.db)`, then `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`, exit 0. The installer's own log, read in step 11, carries the same lines. D4 in the staged release: `Ran 1448 tests in 892.497s`, `OK (skipped=18)`.

## Step 11 results (all CONFIRMED: run and read this session)

| # | Check | Required | Result |
|---|---|---|---|
| 1 | `current_tag` | `v1.1.7` | PASS |
| 2 | `release_json` | tag, commit `562a62c…`, audited `2b4f0a8…`, tests 1448 | PASS |
| 3 | `manifest_problems` | Empty | PASS |
| 4 | `manifest_sha256` | `2b519935e6e65e5c14c00438e51b16f3e8b0c5319b5f51588851a07a8421bac9` | PASS |
| 5 | `pins` | 7, all true | PASS |
| 6 | `schema_version` | 22 | PASS |
| 7 | `integrity_check` | `ok` | PASS |
| 8 | `latest_core_start` | `release=v1.1.7`, newer than Apply | PASS, 12:42:16 UTC |
| 9 | `task_status` | `JarvisEngine` running | PASS |
| 10 | `healthz` | 200 | PASS |
| 11 | `restore_marker_present` | False | PASS |
| 12 | `previous` | `v1.1.6` | PASS |
| 13 | `previous_manifest_problems` | Empty | PASS |
| 14 | `local_switch` | Equal to the request | PASS, `on` |
| 15 | `brain_settings` | Equal to the request | PASS. Only the `at` refresh time inside `brain:models` moved, as in the 10a record |
| 16 | `providers`, `lanes` | Equal to the request | PASS |
| 17 | `ollama` | Equal to the request | PASS, same digest |

| Also required | Result |
|---|---|
| Matched backup | `$bk.Count` 1. `jarvis_20261106-072715_pre-v1.1.7.db`, 5,447,680 bytes, with its `.manager.zip`, 898,515 bytes. `schema` prints `ok 22`. `-shm` and a 0-byte `-wal` are present, which the runbook allows. All four files hash the same before and after that read |
| Rollback target | `verify` on v1.1.6 prints `VERIFIED` |
| Bounded `recorded` list | `core.py:53` `RECORDED_EVENT_LIMIT = 1024`, `core.py:73` `deque(maxlen=RECORDED_EVENT_LIMIT)`, SHA-256 `62806fb683761ef5c863647095a739c0a5533fec02d307bbd611e5cfb2741219` |
| `pause` | `running`. `node_restrictions` unchanged from step 7a, and no refusals since Apply |
| Private access | Still enabled, port 8766, same as the request |

## Effects reconciled against the runbook's list

The tripwire's baseline predates Apply, so it reports every Apply change as a stop: both runs printed `TRIPWIRE STOP` and exit 1. That was expected. Each run was classified item by item, 978 items each, with the same items in both.

| Effect | Items | On the runbook's list? |
|---|---|---|
| Codex or repo change | **0** | Would be a STOP. There were none |
| New release folder `releases\v1.1.7` | 969 | Yes. `verify` prints `VERIFIED`, and no `.staging-v1.1.7` is left |
| Moved `current` | 1 | Yes. Now `C:\Jarvis\releases\v1.1.7` |
| Backup pair, with `-shm` and `-wal` | 4 | Yes |
| Scratch folder `scratch\u4-v1.1.7-20261106-072715` | 2 | Yes |
| `bin\jarvis.cmd` | 1 | Yes. Same size, 168 bytes, rewritten |
| **`releases\history.json`** | 1 | **No. See below** |
| Install log | Live folder | Yes, `logs\install_20261106-074218.txt` |
| Shortcuts | Outside `C:\Jarvis` | Yes. All three written 07:42:16 |
| Restarted tray | Process | Yes. `powershell.exe` #11644 started 07:42:17, running `current\20_SRC\jarvis_tray` |

The other live changes are the engine's own: `home\data\jarvis.db`, `-shm`, `-wal` and `home\watcher\latest.json`. Nothing was removed, and the top level of `C:\Jarvis` shows no new item.

**`releases\history.json` is the one change the runbook does not list.** I treated it as explained, not as a failure, and CJ may overrule that. `switch` writes it (`jarvis_release.py:368` onward), `previous()` reads it, and row 12 could not pass without it. It went from 971 to 1,059 bytes. Its first 11 entries re-serialize to exactly the 971 baseline bytes, and the only addition is `{"tag": "v1.1.7", "at": "2026-11-06T12:42:14+00:00", "event": "switch"}`.

## How to re-run

Read-only, and it needs CJ's authorization because it reads `C:\Jarvis`:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\70_LOGS\v117_step11.ps1
```

`70_LOGS\v117_11_compare.py` reads only the saved files. It needs `python -I -B`.

## Deviations from the runbook block

- **Absolute paths and a script.** The commands are the runbook's, in `70_LOGS/v117_step11.ps1`, because shell state does not persist here and `30_SCRIPTS` is frozen.
- **Read-only additions:** clone `-Mode Check`, the 1-6 blob check, backup hashes before and after, `$post --t0 2026-11-06T12:27:15+00:00`, `verify` on v1.1.7, `history.json`, the D4 result, the install log, shortcut times and the process list.
- **Two helper fixes, no effect on results.** My first comparison flagged row 15 for the timestamp and missed the bare release-folder row with its regex. A rewrite through a bash heredoc then lost backslashes, so those runs produced errors, not results. The final `v117_11_compare.py` and `v117_11_live.ps1` were rewritten directly, and only their output is cited here.
- **The window close is a new file.** `v117_window_stop_20261106.txt` is hashed in the signed evidence bundle, so it stays unchanged. The bundle still verifies: 20 of 20 items, SHA-256 `78cc536af1ba44428c790750301c59a568a8db93d7f148fd985bb819e0b3e203`.

## Evidence

In `70_LOGS`, which is gitignored.

| File | SHA-256 |
|---|---|
| `v117_postinstall_state.txt` | `bc3cd9eca32d9e934ac0e1a2532f706a4eb7a251677c9f09372c6442b4080c6c` |
| `v117_11_post_checks.txt` | `fecf0f66a68bd4842153f3f03966da84f2c6f820360cb54bbb167b48e03e7bbe` |
| `v117_11_output.txt` | `082e043630c67d5c33ff9f7bd9260d2dbaaa23fc763a0183cfce7f1e0dc1350c` |
| `v117_11_compare.txt` | `61fe8a26ef2f4898fa161b8bd5f15ede9fb3133a2c298cec374f9d00f19409e3` |
| `v117_11_live.txt` | `dc4cf380d41e492bfa33aa7fd51ae907ded48eaf1334a230ab33af3d9276b8d9` |
| `v117_11_tripwire_raw.txt` | `a430f916a83b4fc1724a95d91627af4e1a6bf458d978e5ea990081388c4b34bf` |
| `v117_11_tripwire_after_raw.txt` | `a37ae6ab081ff7c753ced380cf9bac14a45396f3b131e9b3012761357bdc2b82` |
| `v117_tripwire_log.txt` | `f65632dda3350ad6840f6a10b329013e3408bd357d87299ecacd177b82b82a5f` |
| `v117_window_close_20261106.txt` | `2e7313207ec83c7a6b7ef1dbb80e23caf493640eae2d428972efeaae52c6c004` |
| `v117_step11.ps1` | `f93615d2722733055fb61374c3a2332e8579c6d0d446bb34fe2728fee2f09c2b` |
| `v117_11_compare.py` | `29a679c3cf4dedc11270169758b04b0ed335e3d61ed08257fc88995e56bd0838` |
| `v117_11_live.ps1` | `58b5a67ced9acd60dba400767004b3b35048c1b8a9b7c4ff70eef61ed328ef5a` |
| `v117_preinstall_state.txt` | `8ed71d52457b84f82af4a53938982fa29cf0a66f4d84d48d0d38eaf5ff26118e` |
| `v117_dry_run.txt` | `e4a04ded196f3acbcc36856f6c881cbb628fc363a2e09f7d05b70b96c806049f` |
| `v117_7c_cj_report.txt` | `8fe244c5e291e2005950cda8674a2614bfe32965370b5856169e258def4fd5ab` |
| `v117_10a_output.txt` | `0a113f87da48a0ffe7b116daa3a1833b4644e2455845b9c9c2ee06979751e568` |
| `v117_final_state.txt` | `6836261d768140d3358fdc50a8e354aaf72df61a9a22a46586505487eeb8a190` |
| `v117_evidence_bundle.txt` | `78cc536af1ba44428c790750301c59a568a8db93d7f148fd985bb819e0b3e203` |
| `v117_tw_runbook_blob.txt` | `fb749ff3640e35026a01d1ac9ed193fd57f8c837e3c04adf977c0c4684fbaa7d` |

On the host:

| File | SHA-256 |
|---|---|
| `C:\Jarvis\logs\install_20261106-074218.txt` | `942dd6a9f242fd8e6b58fdaa938075980bd6c5244d582d35537581b5b8c42f00` |
| `C:\Jarvis\scratch\u4-v1.1.7-20261106-072715\release_tests.txt` | `6298b7d1ce3d003dc05242c3d13289d7d0644a3efb9232b4b5632f9fc786f382` |
| `C:\Jarvis\backups\jarvis_20261106-072715_pre-v1.1.7.db` | `e4b9e9f574e3b45ce14979a05df53bd666acfabf7011b2c7ee805b96c67aac15` |
| `...pre-v1.1.7.db.manager.zip` | `5fa5fd3cf5be3cdda35979c151e91d63346b86da132c7f0f5d16deed9dddc1f7` |

## State left behind

- Jarvis v1.1.7 running, not paused. Rollback target v1.1.6 verified.
- **P-03** is now the live rollback playbook. It stays valid until a later release installs, v1.1.6 stops being the retained previous release, a pinned file changes, or 2027-02-04.
- **P-07 has expired** by its own terms: "v1.1.7 being installed and verified".
- **CJ's approval is spent.** It was single use and ended when Apply started.
- Six tools clones remain in `%TEMP%` as `jx-recovery-tools-*`, including `c87df2038efa` from this step. They hold no secrets. Nothing was deleted.
- The Codex processes were left as they were.

## CJ-reported after step 11

**Private HTTPS on v1.1.7: CONFIRMED (CJ-reported, not agent-observed), 2026-11-06 07:57 EST.** Tested from the phone, a Samsung Galaxy S25 FE: login works and access is restricted as before. The builder did not observe this test. This line was added after the handoff's first commit, and it moved the item off the list below.

## UNVERIFIED

| Item | Settling test |
|---|---|
| The engine stays healthy past the first minutes. The evidence covers about eight minutes after start | Read `healthz`, the core tick and `doctor` after a day of normal use |
| A restart of the logon task, or a reboot, on v1.1.7 | Normal next logon, then rows 8 to 10 |
| That the 02:00 encrypted backup still runs on v1.1.7 | List `C:\JarvisBackup` after 02:00 on 2026-11-07 |
| Whether the `recorded` cap holds in the live process. It cannot be read from outside; the installed code and the audited tests are the proof | None available from outside the process |
| P-03 on a real install. It has been drilled on synthetic data only, and the live part of K11 stays open | A CJ-authorized real rollback drill |
| HYPOTHESIS: a 12-hourly Codex task near 10:16. The window closed before that time | See whether a new Codex session file with this repo as its folder appears near 10:16 |

## Known issues

- L1 and L2 stay accepted for this release, and the fix belongs to the next candidate.
- The runbook header still says "PREPARED ONLY", and step 5's line "UNVERIFIED: this exact `stage` CLI form" is out of date. Both were left alone, because the signed blob had to be committed exactly.
- Suggested extras for the deferred runbook pass, not done, and CJ's call: add `releases\history.json` to step 11's effects list, and note that `brain:models` carries a moving timestamp.
- The D8 case stays uncovered until item 9 of the next-candidate plan exists.

## Next single action

The builder applies the deferred step-5 runbook fixes, docs only. Then CJ decides on v1.1.8 planning and build authorization. D66 stands.
