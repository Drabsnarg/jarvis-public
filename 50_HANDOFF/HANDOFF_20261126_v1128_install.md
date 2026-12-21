# HANDOFF 2026-11-26 — v1.1.28 INSTALLED, healthy, workflow ACCEPTED (D138, D139); schema 47; brand UI live; planner runs clean on live mail

Installer: Claude Code (Opus 5.5) under **D138** (CJ via chat 2026-11-26, received 06:34 EST; recorded first, `daa6d9a`).
Labels: CONFIRMED (run and seen), UNVERIFIED, HYPOTHESIS. Every commit after the audited `7a2aa9a` is docs/logs only
(`git diff --name-only 7a2aa9a HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` empty, re-checked after each commit).

## Result in one line
v1.1.28 is live and healthy on schema 47. Every step 11 row passes, again after the live checks. All live checks pass. The next
scheduled spam-filter run (task 276) and inbox-watcher run (task 275) on v1.1.28 code completed `done/ok` with no
`tool_error`, no `incomplete_spam_judgement` and no blank-answer failure. The inbox-watcher task needed 3 attempts: the
first two hit an **Ollama-side HTTP 500** (gpt-oss output parser) on its plan call (see Known issues). ACCEPTED is recorded
in `history.json` (12:43:11 UTC) and in RESUME and RELEASES.

## What changed and why
- D138 recorded first: the standing approval carries to the v1.1.28 install on the qualified path; the spam-move switch,
  schedules, grants, routing and the centerpiece setting stay CJ's.
- v1.1.28 release docs written from the v1.1.27 set (`7c425c0`; generator `70_LOGS/v1128_make_docs.py`, runbook prose
  `v1128_runbook_edit.py`, playbook prose by hand). Two differences from v1.1.27: **both preflight tree pins changed**
  (`30_SCRIPTS` gained seven new `v1128_*` build scripts, no existing file changed; `20_SRC` = v1.1.28 code); and **P-10
  now describes a data-restoring rollback**: migration 47 makes the live database schema 47, the v1.1.27 engine refuses a
  newer database (`db.py:628-629` at `20124de`), so a rollback restores the matched pre-install backup (schema 46),
  everything written after the install leaves the live system, and Jarvis comes back paused.
- The release was tagged, qualified, installed ONCE, verified, live-checked and accepted (D139).

## Stages
| Stage | What happened | Evidence (70_LOGS) | Label |
|---|---|---|---|
| READY gate | `audit_facts` = (`READY`, `7a2aa9aa...86c27`), last line `VERDICT: READY`, code diff after `7a2aa9a` empty. The audit's header carries a stray 41st hex character (`...86c27c`); the parser reads the first 40, which are the real commit | `v1128_tag.txt` | CONFIRMED |
| Tag | `v1.1.28` object `e8ea9a8` on docs-only `7c425c0`. Local qualify exit 0 **before** the push; pushed `[new tag]`; `--remote-check` exit 0 | `v1128_tag.txt`, `v1128_qualify_remote.txt` | CONFIRMED |
| Identity | manifest `F54EDD15...5D88`, 544 files, registry `1452C4B0...BFAF`, 0 reparse points, 0 pyc; STEP10 + AUTO `$pin` re-pinned to `7c425c0` (`897f86d`) | `v1128_identity.txt` | CONFIRMED |
| 7/8a | tools clone `jx-recovery-tools-aecc4d3ac254` + preflight Check exit 0; T: caches 0 cleared, ScanT clean; dry run exit 0, `v1.1.28 qualifies (Tests: 2547)`, current v1.1.27 | `v1128_tools_clone.txt`, `v1128_dry_run.txt` | CONFIRMED |
| 8b | current v1.1.27 VERIFIED (manifest `48F57ECC...`), schema ok 46, healthz 200, failed_marks [], private access off/8766, 0 pyc; `.staging-v1.1.23` and the u4 scratch folder present, untouched. GPU Quadro RTX 5000, gpt-oss:20b 100 % GPU, NUM_PARALLEL 1, KEEP_ALIVE 24h. **Before:** spam-move switch ON, schedules+grants fingerprint `5da86aaa...`, failed tasks 125 | `v1128_step8b_reads.txt`, `v1128_preinstall_state.txt`, `v1128_step8b_gpu.txt`, `v1128_state_before.txt` | CONFIRMED |
| 8c | `jarvis-backup-20261126-065105.jvbk` (3399080 bytes, SHA-256 `49C2C3C2...7C87`, release v1.1.27, schema 46): self-test 7/7, **RESTORE TEST PASSED** (193 hashes, ok 46, `.jvbk` unchanged) | `v1128_backup_now.txt`, `v1128_backup_testrestore*.txt` | CONFIRMED |
| 8d | doctor nothing wrong, backup key stored; 0 mutation-gate assignments at the tag | `v1128_step8d_doctor.txt` | CONFIRMED |
| 9 | request, P-10, P-11 filled "Approved under D138"; 0 placeholders left | `v1128_fill_step9.txt` | CONFIRMED |
| 10a | FINAL CHECK PASSED | `v1128_step10a.txt` | CONFIRMED |
| 10b ONE Apply | 06:54:04-07:20:48 EST: `DEPLOYED v1.1.28 (previous: v1.1.27; database: BACKED UP ..._pre-v1.1.28.db)`, INSTALLED/STARTED/HEALTHY **YES**, exit 4 (acceptance pending, as designed). D4 **Ran 2547, OK (skipped=18)**, 1523 s; 44 Edge runs on the Quadro (D3D11), 0 SwiftShader fallback | `v1128_apply.txt`, `v1128_d4_release_tests.txt` (SHA-256 `35F5EFE9...4E68`) | CONFIRMED |
| D4 watch | healthz poll every 30 s: 55/56 returned 200; the one miss (07:20:10) is the restart (core process started 07:20:09, `core_start release=v1.1.28` 07:20:12). CPU recorder: D4 window 0/137 missed, worst heartbeat 16.3 s, peak CPU 49.8 % (Defender top); whole Apply 0/149. CJ used the PC during D4 | `v1128_d4_healthz_poll.txt`, `v1128_d4_cpu_summary.txt` | CONFIRMED |
| Step 11 | current v1.1.28 + previous v1.1.27 VERIFIED; manifest and registry = step 6; 268/268 `20_SRC` files, 0 extra/missing/changed; 0 pyc; 0 gates; one `switch` entry; **live schema ok 47, matched backup ok 46** (+ `.manager.zip`); 8c `.jvbk` unchanged; healthz 200; failed_marks []; doctor nothing wrong | `v1128_postinstall_state.txt` | CONFIRMED |
| Live 1 version | `current` v1.1.28; `/api/runtime` serves scripts from `releases\v1.1.28` | `v1128_live_1_version.txt` | CONFIRMED |
| Live 2/3 | healthz 200; doctor nothing wrong ("this code runs from release v1.1.28") | `v1128_live_2_3_health_doctor.txt` | CONFIRMED |
| Live 4 Gmail | Gmail connection test passed (http 200, 4.4 s) | `v1128_live_4_gmail_auth.txt` | CONFIRMED |
| Live 5 brand + fonts | headless Edge, throwaway profile, every page request intercepted: 100 requests, all to `127.0.0.1:8765`, **0 external**, 0 non-GET (nothing had to be blocked), no websockets. Inter / IBM Plex Mono / Big Shoulders Display / Big Shoulders Stencil loaded (`200 font/ttf` from 127.0.0.1); body font Inter, mono IBM Plex Mono; `brand.css` 200 | `v1128_live_5_7_ui.txt` | CONFIRMED |
| Live 6 icons | `/favicon.ico`, `/favicon.svg`, `/icon.svg`, `/jarvis.ico`, both header marks: 6/6 = the v1.1.28 files; installed `jarvis.ico` = v1.1.28 (differs from v1.1.27's); tray process restarted 07:20:14 from `C:\Jarvis\current` (-> `releases\v1.1.28`) | `v1128_live_5_7_ui.txt`, `v1128_live_6_tray.txt` | CONFIRMED (icon on screen: CJ's look) |
| Live 7 Appearance | Centerpiece radios `Sphere` (checked in the throwaway profile) and `Drabsnarg D (3D)`, both visible. CJ's own value (his app window's local storage) not read, not changed | `v1128_live_5_7_ui.txt` | CONFIRMED |
| Live 8 send card | `/api/send` 200, 2 cards (`sent` = CJ's 11-25 test, `expired`) with previews; `approvals.js` renders cards; nothing sent, no click | `v1128_live_8_sendcard.txt` | CONFIRMED (card not seen on screen) |
| Live 9 switch | spam-move switch **ON**, label + 30-day text served; schedules+grants fingerprint `5da86aaa...` identical to before for all 4 agents | `v1128_state_after.txt` | CONFIRMED |
| Live 10 spam-filter | task 276 (07:30 EST) done/ok, see Runs | `v1128_live_10_spamfilter.txt` | CONFIRMED |
| Live 11 inbox-watcher | task 275 (07:30-07:40 EST) done/ok on attempt 3, see Runs | `v1128_live_11_inboxwatcher.txt`, `v1128_live_12b_failures.txt`, `v1128_live_12c_httperr.txt` | CONFIRMED |
| Live 12 failures | failed tasks 125 before = 125 after; since the switch: tasks 275, 276 done/ok; 2 `agent_failed` rows = task 275's attempts 1-2 (`all_failed`); alert 43 `brain_forced_failed` (count 2) emailed 07:30:14 EST, now closed | `v1128_live_12_failed.txt`, `v1128_live_12b_failures.txt` | CONFIRMED |
| Re-verify | step 11 re-run after the live checks: all rows pass again | `v1128_postlive_state.txt` | CONFIRMED |
| ACCEPTED | `jarvis_release.py acceptance` -> `WORKFLOW ACCEPTED v1.1.28`, exit 0; `history.json` one `switch` + one `workflow_acceptance` for v1.1.28 (12:43:11 UTC); healthz 200 after | `v1128_acceptance.txt` | CONFIRMED |

## Runs CJ asked for (no mail text)
| | spam-filter, task 276 | inbox-watcher, task 275 |
|---|---|---|
| status | done / ok (07:30:12-07:32:41 EST) | done / ok on attempt 3 (07:40:19-07:40:40 EST) |
| attempts | 1 | 3: 07:30:04 `all_failed`, 07:35:14 `all_failed`, 07:40:19 ok (the task runner's normal retry) |
| work | search 25, classify 25; 0 could not be judged; "No changes recorded" (nothing labelled or moved); breaker not tripped | search 25 + 2 planned steps, pass |
| lane | Groq `openai/gpt-oss-120b` `refused_cap` on all 24 calls; local **gpt-oss:20b** answered 24/24 | Groq / claude / codex `refused_disabled`; local **gpt-oss:20b** answered 2/2 (attempt 3) |
| blank answers / retries | 0 / 0 | 0 / 0 (no `empty_thinking`, `thinking_no_answer`, `empty_reply`) |
| `no_answer_twice` | 0 | 0 |
| failed attempts | none | 2 x Ollama **HTTP 500** on the plan call (`harmonyparser.go:513` WARN, then `500 POST /api/chat`), 6.7 s and 4.6 s |
| `queue_wait_ms` min / median / max | n=24: **0 / 7.5 / 16** (the 24 Groq attempts are NULL by design: cloud) | n=2: **0 / 0 / 0** |
| answer tokens min / median / max | 28 / 41 / 77 | 89 / 94 / 99 (pre-install task 272 on v1.1.27: 279) |

Pass rule (D138): both complete without `tool_error` / `incomplete_spam_judgement` / blank-answer failure: **met**. The two
`all_failed` attempts are not in that list. They are reported here, not explained away.

## Files touched (all docs/logs)
- `RESUME.md` (D138, D139 rows; new top section), `10_DOCS/RELEASES.md` (v1.1.28 entry).
- `10_DOCS/RELEASE_v1128_INSTALL_RUNBOOK.md`, `RELEASE_v1128_STEP10.ps1`, `RECOVERY_TOOLS_PREFLIGHT_v1128.ps1`,
  `BACKUP_TESTRESTORE_v1128_AUTO.ps1`, `BACKUP_TESTRESTORE_v1128_AUTO_SELFTEST.ps1`, `RECOVERY_PLAYBOOK_P10_ROLLBACK_v1128.md`,
  `RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1128.md`.
- `70_LOGS/v1128_*` (step scripts and outputs) and `70_LOGS/v1128_live/` (read-only check scripts: `lc128_state.py`,
  `lc128_ui.py`, `lc128_run.py`, `lc128_wait.py`, `lc128_failed.py`, `lc128_failures.py`, `lc128_httperr.py`,
  `lc128_probe.py`; copies of `jv.py`, `lc126.py`, `lc_gmail_auth.py`).
- Live `C:\Jarvis`: only through the installer (ONE Apply) and the release tool's `acceptance` command. The database was
  read only (`mode=ro`); the live UI check blocked every non-GET request and ran in a throwaway browser profile.

## How to check
- `python -I -B C:\Jarvis\current\30_SCRIPTS\jarvis_release.py current --root C:\Jarvis` should print `v1.1.28`.
- `70_LOGS\v1128_step11.ps1 -Out <file>` re-runs every step 11 row.
- From `70_LOGS\v1128_live`: `python -B lc128_run.py tasks 276`, then `python -B lc128_run.py run <id>` for later
  spam-filter / inbox-watcher runs (queue wait, blank answers, `no_answer_twice`); `python -B lc128_ui.py` repeats the
  brand / fonts / icons / Appearance check.

## Known issues and limitations
- **Inbox-watcher plan call: Ollama HTTP 500 (gpt-oss output parser).** Task 275's first two attempts failed `all_failed`
  because Ollama answered 500 to the plan call (`harmonyparser.go` WARN in Ollama's own log). It is pre-existing: 4
  `all_failed` (and 18 `empty_thinking`) inbox-watcher failures in the 24 h before the switch on v1.1.27; the build's
  planning eval also saw http_error at both settings (3 default, 2 low). HYPOTHESIS: not a v1.1.28 regression; whether
  low reasoning changes its rate is UNKNOWN from one run. It raised alert 43 (`brain_forced_failed`), which was **emailed
  to CJ at 07:30:14 EST** and closed by the retry. Settle: count inbox-watcher `all_failed` vs `empty_thinking` /
  `no_answer_twice` over a day on v1.1.28 (`lc128_run.py`, `lc128_failures.py`) against the 24 h before (4 / 18 / 0).
- The blank-answer fix is CONFIRMED on one live inbox-watcher run only (0 blank answers); a day of runs is UNVERIFIED.
- Groq's judge lane answered `refused_cap` on every call; all judging ran on the local gpt-oss:20b (D133 stays CJ's).
- Spam-filter: 24 judge calls for 25 classified messages (as in v1.1.27; HYPOTHESIS one decided without AI); the
  per-message spam / not_spam / unsure split is not stored (carried).
- Audit LOW: Manrope is still declared in `fonts.css`; in the live load it was registered but **not requested**.
- UNVERIFIED: the brand and tray icon in CJ's own app window (his look); the D's GPU cost on a quiet PC; a 47 -> 46
  rollback (never drilled; P-10 describes it from code). Confirms for Don't send / Approve-Reject / Accept-Decline /
  Pause every agent are not in D137 (CJ decides).
- Observation, not investigated: `agent_task.ts` for tasks 275 / 276 reads `2026-11-26T07:30:00-05:00:00.000066`
  (an odd local-time string; `started_ts` / `finished_ts` are normal UTC).
- Left untouched: `C:\Jarvis\releases\.staging-v1.1.23`, the u4-v1.1.23 scratch folder, CJ's brand folder, the
  pre-existing uncommitted checkout files, older `%TEMP%` clones. New and also left: tools clones
  `jx-recovery-tools-aecc4d3ac254`, `-2280833c3bbf`, `-cec6fda63c79`; the installer's `u4-v1.1.28-20261126-065436`.
- Nothing left running (Apply, poller, recorder, monitor and waiter exited).

## Next single action
CJ opens the Jarvis window and looks at the new brand and tray icon (and switches Settings -> Appearance -> Centerpiece
himself if he wants the D). Owner: CJ.
