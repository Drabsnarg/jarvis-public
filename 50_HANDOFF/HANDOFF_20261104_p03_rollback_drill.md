# Handoff: P-03 disposable rollback drill — 2026-11-04

Builder: Claude Code (Opus). Run with CJ's authorization and five conditions. Nothing was tagged or installed, and no code, script, test or config changed.

**Result: scenarios A, B, C and D all PASS on the final run (45 of 45 checks).** The real core started on v1.1.6 and v1.1.7, so the fake-start fallback was never used. The production fingerprint was identical before the drill, after it and after cleanup.

**The drill also found four things P-03 does not say. One of them would make a data-restore rollback hit a stop condition after the rollback had worked.** See "Findings for P-03". P-03's procedure text is unchanged, pending CJ's decision.

## Scenario results

Final run: root `jx-p03-e01f15ff`, 12:12:30 to 12:13:16. Five core starts, three recorded stops, no tripwire.

| Scenario | Result | Checks | Evidence |
|---|---|---|---|
| Setup (replayed install) | PASS | 4 of 4 | v1.1.6 core created a schema-22 DB. `previous` was v1.1.5 before install and v1.1.6 after. |
| **A. Normal rollback** | **PASS** | 15 of 15 | `From=v1.1.7 To=v1.1.6 Started=True Database=''`. Stop called once. Manifest verifies and its SHA-256 is `3dbaff73…`, the installed v1.1.6 value. 7 of 7 pins true. DB `ok 22`. Post-install row and files kept. No `rolled-back` folder. Latest `core_start` is `release=v1.1.6`, on a DB last used by v1.1.7. |
| **B. Second-run hazard** | **PASS** | 3 of 3 | `previous` printed `v1.1.7`, so a second run would go forward. v1.1.7 was not marked failed. Read only, never run. |
| **C. Fall-through hazard** | **PASS** | 5 of 5 | With one byte changed in v1.1.6, `verify` refused it and `previous` printed `v1.1.5`. After undoing it, `verify` passed and `previous` printed `v1.1.6`. |
| **D. Data restore** | **PASS** | 18 of 18 | Damaged DB failed `schema` (`DatabaseError`). `Database='restored'`, `Started=True`. Restored DB `ok 22`. Seed row back, post-install row gone from the live DB. Manager files back to the snapshot. Failed set kept in `rolled-back_v1.1.7_*`, and its `jarvis.db` is byte-identical to the damaged DB. Post-install manager files kept in `restore-kept-*`. Retained backup still reads `ok 22`. No restore marker left. |

## Three runs, not one

The drill was run three times. Each used a fresh root, and each root was removed by the cleanup in condition 4.

| Run | Root | Outcome | Cause | Harness change afterwards |
|---|---|---|---|---|
| 1 | `jx-p03-22da0843` | A, B, C passed. D not run. | My guard refused to damage the DB because `-wal` and `-shm` files existed. The WAL was 0 bytes, so nothing was pending. | Guard now refuses only if the WAL holds data. |
| 2 | `jx-p03-c0523787` | A, B, C passed. D 16 of 17: one FAIL. | My check counted `jarvis_*_pre-v1.1.7.db*` and expected 2, but the pattern also matched the `-shm` and `-wal` files. Both real files were present and valid. | Check now uses exact names and reads the retained backup. Harness exit code now fails on any FAIL. Added the `core_start` code to the record. |
| 3 | `jx-p03-e01f15ff` | **All PASS** | | None. This run is the result. |

Neither stop came from the rollback code, and no check on the rollback's result was weakened. Run 3 added one check.

## Before and after fingerprint

| Reading | Time | Rows 1-11 | SHA-256 of the whole fingerprint |
|---|---|---|---|
| Before | 12:09:04 | All pass | `d47a8d95d887229a971e72ab5d925d75215c4349445dd4a6f14056b145ddf64f` |
| After the runs, before cleanup | 12:13:34 | All pass | Same |
| After cleanup | 12:13:37 | All pass | Same |

**No difference, so no STOP.** Compared values: 1-6 rows 1-11, `history.json` SHA-256 `defc9604…`, junction target `C:\Jarvis\releases\v1.1.6`, and 36 entries under `C:\Jarvis\backups` (name, size, mtime). Latest `core_start` stayed at 2026-11-02T04:58:55.933, so the real engine was not restarted.

The fingerprint covers those items only, not every file under `C:\Jarvis`.

## CJ's conditions

| # | Condition | Outcome |
|---|---|---|
| 1 | Before and after fingerprint | Done, identical. Rows 12-17 left out, so it made no Ollama call. |
| 2 | No real credentials | Met. `backup-db` is a plain SQLite copy and `deployment-snapshot` reads no credential store, so no key was needed and **no `JarvisTest:` entry was created**. Inside the drill core, the hook would have ended the process on any `Cred*` or DPAPI symbol lookup, and none occurred. |
| 3 | Ports and contact | Met, no violation in any of 14 core runs across the three runs. Details below. |
| 4 | Cleanup | Met on all three roots. The only reparse point each time was `current`, and it pointed inside the root. Removed with `cmd /c rmdir`, its target was confirmed still present, then the marker-checked root was deleted. No `jx-p03-*` folder remains. |
| 5 | Fake `core_start` is INCONCLUSIVE | Not needed. All core starts were real. |

**How condition 3 was enforced, and its limits:**

- **In-process tripwire (the strong check).** A Python audit hook ended the drill core on any socket connect, bind or name lookup, any child process, any access under `C:\Jarvis`, or any write outside the root. The drill core also passes no `models_lister` and runs no tick, so it has no route to Ollama.
- **External watcher.** Compared TCP listeners machine-wide with a snapshot taken before each core start (64 each time), and watched for any TCP or UDP socket owned by the drill's process tree. It polled about 4 times per core run, so it is coarse.
- **Both were proven to fire first.** Self-tests tripped the hook on net, path, cred, process and write cases, and the watcher killed a real loopback test listener. These passed again on the final harness. The tests never connected, read a credential or wrote the file: the hook fires before the action, and the test listener used a port Windows picked.
- **Limit: "anything" was scoped to the drill.** Production's own traffic to these ports cannot be told apart from outside, so contact was judged per drill process, not machine-wide. UDP was not watched machine-wide.
- **Limit: the hook and watcher covered the drill core only.** `jarvis_release.py` and `manager-recovery.py` ran as the real tools, unhooked. They use no network by reading.
- **Deliberate contact:** each fingerprint called `127.0.0.1:8765/healthz` once, as row 10 requires. Those three calls were outside every core window.

## Findings for P-03

None of these is a code defect. All four are gaps in the playbook.

**1. After a data restore, Jarvis comes back paused, and P-03 would treat that as a failure. This matters most.**
- CONFIRMED by the drill: after scenario D, `pause` is `paused` and the `core_start` code is `paused`. `Started` is still `True`.
- CONFIRMED by reading: `backup_state.py` `safe_database` sets this on purpose, and `test_manager_release.py` tests it. While paused, `supervisor.py:73` refuses every start, including the `dashboard` autostart (`registry.json`), which serves 8765.
- UNVERIFIED end to end: the drill's registry was empty, so no real dashboard was refused. Settling test: a real data-restore rollback, or a drill variant with the dashboard entry, which CJ's port conditions currently rule out.
- Effect: section 7's Health and Listeners rows could not pass until CJ resumes, and section 8 says any failed "after" check is a stop. Section 11 then pre-approves nothing. So a good restore would look like a failed rollback.
- Proposed: add a data-restored branch to sections 7 and 8. Expect paused, no 8765 listener and no health 200. Check everything else, then let CJ decide on `jarvis resume`.

**2. The success line does not say whether data was restored.** `rollback-jarvis.ps1:23` prints From, To and Started, and drops `Database`. Both paths print the same line. Proposed: make the `rolled-back_v1.1.7_*` check in section 7 the first post-check, since it decides which branch applies.

**3. A data restore does more than bring old rows back, and P-03 does not say so.** By reading `safe_database`: managed approvals expire, queued and running tasks are cancelled, connected accounts need reconnecting, and private access is turned off. CONFIRMED in code only, because the synthetic DB held none of these. Proposed: list them in section 7 or 13.

**4. Files stay behind after a restore, and P-03 does not list them.** CONFIRMED by the drill:
- `<root>\deploy-restore-<id>` holds a plain copy of the restored DB and is not removed.
- `home\restore-kept-<id>` holds the replaced manager files.
- `-shm` and `-wal` files appear beside a DB after a read-only `schema` read. They appeared beside the retained backup, so P-03's step 1 listing can show them. Step 2 must use the `.db` name.

HYPOTHESIS: `wait-start` left the sidecars beside the live DB in run 1. The WAL was 0 bytes, so no data was involved.

## What this does and does not prove

**Proven on disposable data:** the real `Invoke-JarvisRollback`, the real release tool and `manager-recovery.py`, against real v1.1.5, v1.1.6 and v1.1.7 trees and manifests. That includes the junction switch, `history.json`, a real schema-22 DB, snapshot and matched restore, both hazards, and v1.1.6's core opening a DB last used by v1.1.7.

**Not proven:**

- `rollback-jarvis.ps1` itself, and real `Stop/Start-JarvisEngineTask`.
- Real file locks. Nothing held the DB during restore.
- Real services, ports or health. The core had an empty registry and only started and shut down; no tick ran.
- Real data size and content, accounts, credentials, Serve or private access.
- A real v1.1.7 install. It was staged at `2b4f0a8` with injected facts. `qualify` and D4 were not replayed here, and no tag exists.
- The migration trigger for a restore. D used a damaged DB, which fits v1.1.7 because both releases are schema 22.

The drill supplies roadmap 1-2's three evidence items (drill log, restored DB integrity, manifest match) on synthetic data. **K11's live part stays open.** Whether 1-2 and its D80 gate count as closed is CJ's call, and this note does not claim it.

## Files

Files touched in the repository:

| File | Change |
|---|---|
| `50_HANDOFF/HANDOFF_20261104_p03_rollback_drill.md` | New |
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` | Status, section 1 point 3 and section 14 drill row only. Still DRAFT. |
| `RESUME.md` | Status block |

Scratch evidence, gitignored, stays on this PC in `70_LOGS`:

| File | SHA-256 |
|---|---|
| `p03_drill.ps1` (final harness) | `f2089d5d2e1a3968eb2b41e7b015c811462b895d4e95377a60c1476a2e483f81` |
| `p03_drill.py` (final harness) | `ebddbb3db0c8a66ba8bb6f8b2e92dc796249453fc71a0024d7edc1699647cd53` |
| `p03_drill.log` (all runs, cleanups and self-tests) | `b8e9ee0844778d5f8e3098827e1ded62440d0422ccac17d74910889aa71df00f` |
| `p03_drill_results.json` (run 3) | `597d26957dc5d47a7e72f9f54e0f1c53a4d8e32bea2c8ae63845549329f105da` |
| `p03_drill_run3_console.txt` | `928c2e051bb56aa27a2c730bd6074cce93c3af5b6abf0646b2370d0a69a45bfc` |
| `p03_drill_core_hooks.txt` | `8da16cef34adb13cbe92f043e138de58881748dda6ca2203cd97e6758dd1c79b` |
| `p03_drill_A.json` | `c100eafcd32365314a95b7e8a0fe8fd60f893bc035a64dbffb1338a741eb2abf` |
| `p03_drill_D.json` | `9797e713a4849690b54b47d56393326815b1a98792c0f0104b75abde2bc62652` |

Also there: `p03_fingerprint_before.json`, `p03_fingerprint_after-run.json`, `p03_fingerprint_after-cleanup.json`, and `p03_drill_results_run1.json` and `_run2.json`.

## How to re-run

From the repo, with CJ's authorization: `powershell -NoProfile -ExecutionPolicy Bypass -File 70_LOGS\p03_drill.ps1 -Mode <fingerprint -Label x | selftest | run | cleanup>`. `run` leaves the root in place, so run `cleanup` afterwards.

## Remaining steps

CJ decides the P-03 changes above, then the different-model review, then CJ's signature, then steps 3 to 11 of the governing sequence in `10_DOCS/RELEASE_PLAN_20261102_maintenance.md`.

**Next single action:** CJ decides whether to apply the four proposed P-03 changes before the different-model review.
