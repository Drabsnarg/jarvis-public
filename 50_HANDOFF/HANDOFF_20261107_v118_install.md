# Handoff: v1.1.8 install record, 2026-11-07

Builder: Claude Code. For: Codex (auditor) and CJ. Docs and records only; no code, tag or `C:\Jarvis` change by this session.

## 1. What changed and why

CJ ran step 10b on 2026-11-07 and v1.1.8 is installed. This session finished the record: it re-ran step 11 read-only, committed the signed runbook, closed the window, and updated RESUME.md, `10_DOCS/RELEASES.md` and `10_DOCS/DESIGN_v119.md`. CJ authorized the re-run because the first step 11 run (13:40, previous session) was not observed by this session.

## 2. Files touched

| File | Change |
|---|---|
| `10_DOCS/RELEASE_v118_INSTALL_RUNBOOK.md` | Committed as `4be2594`: CJ's signature and date lines, the step 10a fills, the desktop-app ruling note |
| `RESUME.md` | v1.1.8 installed and verified; stage and next action; standing tripwire rule; standing health-check rule |
| `10_DOCS/RELEASES.md` | v1.1.8 section and table row |
| `10_DOCS/DESIGN_v119.md` | v1.1.11 follow-up: dashboard stall, 7 degraded checks, `private_listener` row |
| `50_HANDOFF/HANDOFF_20261107_v118_install.md` | This file |
| `70_LOGS/` (gitignored) | Re-run scripts and outputs, `v118_window_close_20261107.txt` |

## 3. Install evidence (CONFIRMED by the install log and by step 11)

- Install log `C:\Jarvis\logs\install_20261107-112251.txt`, SHA-256 `e4b382874dd0b968a31d3608d215642880bb9fdfc1b28a24fd11f961117e12a5`: `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`, `DEPLOYED v1.1.8 (previous: v1.1.7)`.
- D4: `Ran 1523 tests in 922.181s`, `OK (skipped=18)`, 0 `M1 RETRY` lines. The scratch folder is `C:\Jarvis\scratch\u4-v1.1.8-20261107-110719`. `.staging-v1.1.8` is gone.
- Signed runbook blob `98f2fc7c5675dc764a04fe19c4c7d2f60d9dc46e`, equal to `70_LOGS/v118_tw_runbook_blob.txt`. Against the pre-sign copy (blob `bbca2d51a2e7c0966506ef82c8ea13bb87fa3a0e`, SHA-256 `8732ecb1f559c6530f47f581b389015f22d0d06a7df2fe99a570881eae3e571e`) only the Signature and Date lines differ. The guard `v118_pin_signature.ps1 -Test` printed `SIGNATURE PIN TEST OK`.
- History: `releases\history.json` has exactly one new entry, `v1.1.8` at `2026-11-07T16:22:47+00:00`. `current` points to `C:\Jarvis\releases\v1.1.8`.

## 4. Step 11 re-run (CONFIRMED, read-only, tools clone `jx-recovery-tools-2fff0ddcb173`)

Run 2026-11-07 about 15:25 local time with `70_LOGS/v118_step11_rerun.ps1`, a copy of the previous session's script that writes only `_rerun` files. Outputs:

| File | SHA-256 |
|---|---|
| `v118_step11_rerun_console.txt` | `aec66787b940ddd0dd20a476cd51b99631a8752997e12453e1fe1aa999b70cfa` |
| `v118_step11_rerun_classified.txt` | `1af0810c364c10126adc455dfbacef2931644dedab1ee4ef79eba52aa04de853` |
| `v118_postinstall_state_rerun.txt` | `748a8d5f36fdafea3a1b35ee339a07ab16e790ea18dfd6fb5cf0e02765a15019` |
| `v118_postinstall_post_rerun_t0apply.txt` | `ba51f2d0a9c5ad308014b75d9c50485dd5705bdbb4ddfe9c0e62c6888e2524a5` |

First run (previous session, 13:40), files hashed this session: console `v118_step11_console.txt` SHA-256 `9592ac476cd18a7fd4919151104d9ee32cbe46a6e7252ffc2988c0083796ca3c`; classified `v118_step11_classified.txt` SHA-256 `fb64d0d814766e11d34d60af1dcf04f5f5b87ff0cf1f0caf8f3d1e3620b7a8b2`.

| Check | Result |
|---|---|
| Rows 1-13 | All PASS: `v1.1.8`; release_json tag `v1.1.8`, commit `2e871ad2…`, audited `91ff1523…`, tests 1523; manifest problems empty; manifest `44cd235a66ba1232ea2fd7ecc766e05ca68ffac2470d98d3dbe5a797e05a002f`; 7 of 7 pins; schema 22; integrity `ok`; core_start `release=v1.1.8` at `16:22:49.824Z`; task running; healthz 200; no restore marker; `previous` = `v1.1.7`; previous manifest problems empty |
| Rows 14-17 | PASS: local switch, brain settings (apart from the `brain:models` time), providers, lanes, ollama equal the signed request |
| Matched backup | Count 1, `jarvis_20261107-110719_pre-v1.1.8.db` with `.manager.zip`; `schema` prints `ok 22` |
| Rollback target | `verify` on v1.1.7 prints `VERIFIED` |
| Installed code | `RECORDED_EVENT_LIMIT = 1024`, `class RecentEvents`; core.py SHA-256 `df17d6732b8f224e7875f8668eb982058761f118af4bbba61003bdfb3ec91a1d` |
| Listeners | 127.0.0.1:8765 and 127.0.0.1:8766 |
| Effects reconciled | Of 1,537 tripwire items, 1,480 are expected Apply effects (moved `current` 1, new release folder 1,471, scratch folder 2, backup pair and side files 4, `jarvis.cmd` 1, `history.json` 1). I did not separately check the shortcuts or the tray restart in this session; the install log lists them as written and started. |
| Not on the list | 57 Codex app items: `codex-windows-sandbox-service.exe#40196` and 56 compressed session files. CJ cleared these as explained (see 6) |

**Health check after load (standing rule).** No load test ran in this session. Read after the re-run: `healthz` 200, dashboard `running`, `failed_marks=[]`, `own_pauses=[]`, core tick age 1.3 s, no refusals since the Apply start. `research-helper` is paused: CJ's own setting, from 07:59 EST on 2026-11-06.

**One discrepancy, UNEXPLAINED.** `core_start_after_t0` read `False` in the re-run and `True` in the 13:40 run. The comparison in `P03_POST_CHECKS.py` is a string compare of the core_start time (`2026-11-07T16:22:49.824+00:00`) with `--t0`. The script's `t0` is `2026-11-07T16:22:51`, which is later than the core start, so `False` is the correct output for that value. I cannot say why the 13:40 run printed `True` for the same script text; the previous console shows `True` and the script file is dated 13:39:55. A re-read with `--t0 2026-11-07T16:07:19` (the Apply start, from the backup stamp) printed `True`. Row 8 (core_start newer than the Apply) passes in both runs. Settling test: Codex re-runs `P03_POST_CHECKS.py --t0 2026-11-07T16:07:19` and reads the log, or reads the previous session's transcript for the `t0` it passed.

## 5. Events of the window that belong on the record

- **Dashboard outage.** The dashboard was marked failed from 12:49 EST on 2026-11-06 until CJ resumed it at about 21:47 EST. It followed the builder's M1 load test: timing CONFIRMED, causation HYPOTHESIS. `<paste output>` was left unfilled in CJ's 21:47 message; step 7a confirmed the resume instead. Accepted by CJ as a defect for v1.1.11 (see RESUME and `DESIGN_v119.md`). Evidence: `70_LOGS/v118_dash_read.txt`, `v118_dash_read2.txt`, `v118_preinstall_state.txt`.
- **Fast 3a and the tag wording.** CJ dropped step 3a's full suite for this release because the code trees equal the audited `91ff152`. See `HANDOFF_20261106_v118_tag.md`.
- **Step 10a re-run.** It was repeated 2026-11-07 10:56 with the fresh tools clone `jx-recovery-tools-2fff0ddcb173`, because the 21:50 run was too old, after CJ's step 7c at 10:15. Pre-sign SHA-256 above. The evidence bundle SHA-256 is `bdcfed9265329a8e16ef3a4e5c23d03c3c523c08ef95c4cbc82f35a4cb8d128a`. The previous session slipped on the bundle's order (the sequence was hashed before its base changed) and rebuilt it before presign.
- **Tripwire stop at 10:17 on 2026-11-07.** Two Codex session files from 08:02:51 were ruled explained by CJ at 10:55 and the session cutoff moved to 10:56:32 (`70_LOGS/v118_window_open_20261106.txt`).
- **Research-helper paused** by CJ at 07:59 EST on 2026-11-06.

## 6. Rulings recorded

- CJ's standing tripwire rule for Codex app self-updates and session-file compression (today, 12:29:56 update to 26.1103.4239.0, 12:32 compression of 56 files): in RESUME.md. The re-run showed HEAD, origin/main, tags and the working tree unchanged before and after.
- Rules from the pending list: health check after any load test; the 12-hourly session-file rewrite rule (10:55 EST).
- P-08 is the live rollback playbook. P-09 expired by its terms when v1.1.8 was installed and verified.

## 7. UNVERIFIED

- P-08 and its D8 branch on a real install, and `rollback-jarvis.ps1` with the real library.
- The engine past its first hours on v1.1.8; a restart or reboot; the next 02:00 backup under v1.1.8 (the 2026-11-07 02:00 backup was made by v1.1.7).
- The dashboard past a long engine stall (known defect).
- `core_start_after_t0` at the script's own t0: see section 4.
- A retry on a real M1 stall: none fired in D4.

## 8. Known issues

D90 and M1 (v1.1.11); the dashboard stall (v1.1.11); the 7 degraded checks up to 16:43 EST and the `private_listener` `invalid` row of 2026-11-06 07:42 EST are unexplained. D66 stays on. `.aider*` files and `da` remain untracked and untouched.

## 9. Next

Claude cross-audit of the v1.1.x backlog (needs CJ's go), then CJ decides on lifting D66, then v1.1.9.
