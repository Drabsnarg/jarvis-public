# HANDOFF 2026-11-17 — v1.1.21 fix round (Fix 1, Fix 2, Fix 3) under D116

Builder: Claude Code (Opus 5.5). Scope (D116): v1.1.21 = v1.1.20 (tag 103d5e8, never moved) + Fix 1, Fix 2, Fix 3.
Code commit: `982e6f9b30458b61872a91617a616895a9998ab4` (42ec08d + the focused runner moved out of 30_SCRIPTS). Later commits are docs/logs only.

## Step 0 (before the fix round)
- **"Dashboard held" (CJ 05:37)**: a stale record, not a new hold. The only dashboard refuse/held is 2026-11-09
  12:08:25 UTC (core started v1.1.10, `refuse changed at=load`, held_approval id 1); 3 min later v1.1.9 started and the
  dashboard ran; the row was never closed and `control.py:210` counts every held_approval row (state and fingerprint
  ignored), so GUI/digest show "Waiting for your OK". Live dashboard running (pid 54252), `registry.verify` None,
  `jarvis_release verify` VERIFIED. No resume needed; nothing approved. Display defect proposed for v1.1.22 (outside D116).
- **Builder `.pyc` in the install**: my own capture (`python -I`, no `-B`, importing C:\Jarvis\current\20_SRC) wrote 20
  `.pyc` files (05:36:34-05:37:00 EST). Not pinned (registry skips __pycache__), not the hold. Removed exactly those 20
  under CJ's pre-authorization (`30_SCRIPTS/v1121_step0_remove_pyc.py`, each: regular file, no reparse point, not in
  MANIFEST, mtime window); re-verify VERIFIED; 20_SRC diff 0/0/0. New rule (runbook): `-B` for every Python run
  against C:\Jarvis; step 11 re-verifies the tree after the live checks. Logs `70_LOGS/v1121_step0_*`.
- **Planner capture, installed code, live specs, read-only** (`30_SCRIPTS/v1121_planner_capture.py`,
  `70_LOGS/v1121_step0_capture_installed.txt`, 3 trials): spam-filter 0/3 first AND 0/3 re-prompt (same `[...]`
  fault: the re-prompt failure was UNVERIFIED before, now CONFIRMED); inbox-watcher 0/3 and 0/3, same cause (was
  UNVERIFIED); research-helper 3/3 but one `web_search` step, no fetch; send-card 3/3 with `"draft_id": "..."` (2) or
  `null` (1) run as values. Source of `[...]`: the live agents' own instructions (`agent_templates.py`, copied into
  the specs) and the tool help (`agents.TOOL_HELP`).

## Fix 1 (HIGH) — planner placeholders (CONFIRMED by tests and by the real model)
Changes (`task_record.py`, `planner.py`, `agents.py`):
- `parse_plan`: strict JSON first; on failure one tolerant pass `_unplaceholder` maps a bare `[...]`, `{...}`, `...`
  or `…` OUTSIDE JSON strings to null. `expect` of any JSON type is kept as text. Args holding a placeholder (null
  value, "...", "<angle>", empty list, nested) become null (asked at the step from the record). A `web_fetch` after a
  `web_search`, and a gmail non-search step after a gmail search/scan, get null args (their URL/ids cannot be known
  at plan time). Model-supplied tool names in refusal text are sanitized (`_name`). Every other refusal unchanged.
- Planning prompt: `planner.planning_system` = the agent prompt WITHOUT the TOOL-line paragraph + `plan_system`: one
  concrete valid PLAN example line built for the agent's tools and Gmail ops (label/archive steps when granted), the
  one-key `{"steps": [...]}` rule, no placeholders. Tool help (`TOOL_HELP`) rewritten with concrete values, no
  three-dot placeholders. `STEP_ASK`, `REPROMPT` without `{...}`. `reprompt()` names the exact fault (not JSON /
  missing steps wrapper / other detail).
- Step time: `_op_as_tool` reads `TOOL {"tool": "label", ...}` at a gmail step as gmail op label; still through
  grants.use (granted ops, read-ids rule, caps, F0); not at non-gmail steps; never overrides a conflicting op.
Iteration (all real qwen3:8b, recorded): prompt v1 (prose first + TOOL example) REGRESSED (model dropped the steps
wrapper, copied the TOOL example) -> v3 (no TOOL paragraph in planning) fixed it; e2e replay then showed vague
"handled" steps, `"ids": []`, guessed ids, op-as-tool -> the ops-aware example and the step rules above.
Evidence:
- Tests `40_TESTS/test_v1121_fixround.py` (34): 12 red on the 103d5e8 code (`70_LOGS/v1121_fix12_red_on_103d5e8.txt`,
  code diff vs 103d5e8 was empty), all green after.
- Real model, live specs, read-only, 5 trials (`70_LOGS/v1121_fix1_capture_dev.txt`): FIRST-attempt plan
  spam-filter 5/5, inbox-watcher 5/5, send-card-check 5/5 (draft_id deferred), research-helper 3/5 (2 genuine JSON
  typos in long 5-fetch plans; 5/5 within two attempts). **research-helper outcome**: it now plans web_search +
  web_fetch (fetch URLs deferred to the step) instead of search only.
- End-to-end replay, real model on the suite's fake Gmail (`30_SCRIPTS/v1121_e2e_replay.py`,
  `70_LOGS/v1121_e2e_replay_try4.txt`): spam-filter 3/3 done (search -> label JARVIS/Spam -> archive -> mark_spam
  proposal; planned first try); inbox-watcher 3/3 done, 3 notices by code. It picked 2 of 3 obvious spam (judgement).
- UNVERIFIED: the live account runs (step-11 live checks after install).
Known: the spam-filter answer text claimed "labelled and archived" in the earlier replay runs where it had not
(the claims gate handles answer claims; not re-tested here).

## Fix 2 (MEDIUM) — refused plans (CONFIRMED by tests)
`agents.run`: a planned run that ends `no_valid_plan` refunds its runs_per_day count (it ran no tool); every model
call still counted in ai_calls_per_day (grants.use use_ai rows). `agent_work.settle`: the attempt row keeps the
code-written fault (`no_valid_plan: <detail>`); the second identical one sets the task `refused` with the plain
reason "Stopped retrying: the AI's plan was refused twice for the same reason (<fault>). No tool ran; no daily run
was used." Different faults keep the normal retry; cancel/pause/kill/cap still take precedence (tests).

## Fix 3 (MEDIUM, WATCH LIST 8) — harness only; NO code change; STALE_S unchanged
`30_SCRIPTS/v1121_fix3_harness.py`, one bounded run (`70_LOGS/v1121_fix3_harness.json`): live-like dashboard (same
GuiServer + production telemetry, scratch home) self-checking every 2 s; 120 s baseline, load = 24 CPU spinners +
1 disk churner + test_system_monitor_browser (then private_access), 120 s recovery; live dashboard polled read-only
with a guard. Result (CONFIRMED): after ~90 s of load the LIVE beat age reached **83 s** (STALE_S 90) and the guard
stopped the load; live HTTP healthz kept answering (1/11 failed, p50 2.5 s, max 6.9 s); the live-like self-check
failed 2/31 (p95 3.97 s, longest no-pass 13.7 s); system_monitor browser test failed under load; private_access not
run (guard). Baseline and recovery clean; live dashboard never restarted (same pid), healthy after
(`70_LOGS/v1121_fix3_after_health.txt`). Cause NOT shown. HYPOTHESIS: under disk+CPU load the beat's SQLite write on
C: (or self-checks clustering past the 5 s timeout) stalls the beat while HTTP still answers. Next test (v1.1.22):
instrument the beat loop (self-check latency and beat-write latency separately) under the same load. WATCH LIST 8 open.

## Other changes
- Service registry re-pinned (sha256 only, `repin_services.py`; WATCH LIST 13). `test_agent_gmail.py:185` text pin
  updated to the new gmail help head (deliberate Fix 1 change; intent kept).
- Focused suites (`v1121_focused2.txt`): Ran 655, 1 failure = that text pin; after the fix gmail + 39 pin modules
  Ran 410 OK. Full suite: see below.
- Release docs `10_DOCS/*v1121*` from the v1.1.20 set at 103d5e8 (generator `70_LOGS/v1121_make_release_docs.py`):
  pins, version, rollback target v1.1.20/103d5e8/manifest D6B0100C...05D9, D116 wording. **Not pins only, by
  necessity:** v1.1.21 is schema 46 -> 46, so P-10/P-11/runbook schema rows were rewritten: a rollback is expected
  CODE-ONLY (`database: unchanged`, data kept; `jarvis-deploy-lib.ps1:325-351`, code read) and schema no longer
  tells P-11 from P-10 (use `current`/history). `BACKUP_TESTRESTORE_v1121_AUTO.ps1` (+selftest) added: the v1.1.20
  AUTO script did not exist at 103d5e8 (added after the tag in 5e018c3), so CJ's reuse condition (empty diff since
  103d5e8) is not met; the v1121 copy (tag/pin/names only) is audited with this release instead.

## CJ additions to the audit (2026-11-17) and builder pre-checks
Codex prompt items 8-10 added (op-as-tool limits, deferred args and the read-ids/privacy rules, claims gate on
the spam-filter answer); live-check row added to runbook step 11 (first live spam-filter answer passes the claims
gate). Builder probes, function level (CONFIRMED): `claims.gate` annotates the replay answers that claimed
labelled/archived without the steps ("Not done: no message was archived in this run.", "Not done: no label was
changed in this run.") and adds no note to the fully backed answer. `send`/`delete` are not in `db.GMAIL_OPS`, so
`_op_as_tool` leaves them unmapped (the step fails `no_matching_tool_call`); `trash`/`mark_spam`/`propose_send` map
to gmail and meet `grants.use` exactly as an explicit gmail op (ungranted -> refused, test
`Fix1StepRules.test_an_op_written_as_the_tool_name_runs_as_gmail_within_the_grant`). The read-ids rule refused a
guessed id live in the e2e replay (`not_read_in_this_run`, `70_LOGS/v1121_e2e_replay_try3.txt`).

## Full suite
- Run 1 on 42ec08d (own runner, `70_LOGS/v1121_full_clean.txt`, SHA-256 E71EA8CB...1429): `Ran 2244`, failures=3:
  `test_ps_commands` x2 shells = a REAL builder defect (the new `30_SCRIPTS/v1121_focused.ps1` called bare `python`;
  moved to `70_LOGS`, commit 982e6f9) and `test_private_access_browser` navigation = the known intermittent (alone
  3/3 OK, `70_LOGS/v1121_private_access_alone3.txt`). Live dashboard during run 1: same pid, no restart, but its beat
  stalled twice (06:25-06:26 and 06:46-06:47 EST, max beat age 106 s > STALE_S, 4 unanswered healthz; no
  `dashboard_hung` logged) -> WATCH LIST 8 evidence (`v1121_full_clean_healthz_poll.txt`, `v1121_full_after_health.txt`).
- **Run 2, the gate run (canonical `30_SCRIPTS/run-test-suite.ps1 -CopyName v1121-full2`, clean clone of HEAD 7177e32;
  `git diff 982e6f9 7177e32 -- 20_SRC 30_SCRIPTS 40_TESTS` empty): `Ran 2244 tests in 1399.048s`, `OK (skipped=18)`,
  `EXIT CODE: 0`**, Developer Mode 0 (18 skips expected). Log `70_LOGS/v1121_full_clean2.txt`, SHA-256
  `1B3C671798F1864EAE2A33750311A276454B30E1810CC6B9C467109E07576AE3`. Live poll beside it: 47 polls, 0 unanswered,
  max beat age 15.6 s (`v1121_full2_healthz_poll.txt`). CONFIRMED.

## Codex CLI sandbox on T: — diagnosis (read-only; nothing changed)
CONFIRMED by ACL read: `T:\010_AITOOLS\JARVIS-ENGINE` is owned by an orphaned SID from another machine
(`S-1-5-21-1971825751-3690510920-661289515-1001`; same for `T:\010_AITOOLS`). The current user
`drabsnargs-pc\cdreh` (`S-1-5-21-1500738355-620480463-2127847696-1001`) is not in the ACL; it gets Modify via
Authenticated Users, which lacks WRITE_DAC; BUILTIN\Administrators' Full control is filtered from the non-elevated
token. This matches the sandbox log `open ACL target for update (READ_CONTROL | WRITE_DAC): Access is denied`.
**One-time fix (CJ, in an ELEVATED PowerShell; HYPOTHESIS that it is sufficient until Codex is retried):**
`icacls "T:\010_AITOOLS\JARVIS-ENGINE" /setowner "drabsnargs-pc\cdreh" /T /C /Q`
(makes CJ's account the owner of the repo tree; an owner always has READ_CONTROL and WRITE_DAC). Narrower
alternative: `icacls "T:\010_AITOOLS\JARVIS-ENGINE" /grant "drabsnargs-pc\cdreh:(OI)(CI)(WDAC,RC)"`.
Test that settles it: `codex exec` with the sandbox ON from this repo runs one read command without
`helper_unknown_error`.

## CONFIRMED / UNVERIFIED
CONFIRMED: everything marked CONFIRMED above. UNVERIFIED: live account behaviour of the fixed planner (after
install), Codex audit, rollback code-only path on a real install, Fix 3 cause.

## Codex audit attempt (2026-11-17 07:23 EST) — STOPPED, CJ action needed
`codex exec --sandbox workspace-write` (sandbox ON, codex-cli 0.169.0), prompt
`C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1121.md` (audit head 4af583eb, code 982e6f9): every
command rejected `helper_unknown_error: setup refresh had errors`; Codex changed nothing. Sandbox log
`sandbox.2026-11-17.log`: `write ACE failed on T:\010_AITOOLS\JARVIS-ENGINE` and `deny ACE failed on ...\.git`:
`open ACL target for update (READ_CONTROL | WRITE_DAC): Access is denied` (CONFIRMED,
`70_LOGS/v1121_codex_cli_attempt.txt`). Same cause as 2026-11-16; the ownership fix above covers the root and `.git`.
Not run unsandboxed (hard line). Next: CJ starts the audit in the Codex app; after READY on origin/main the builder
verifies with `jarvis_release.audit_facts()` and continues: tag, steps 5-8, STEP10 10a, ONE -Apply, step 11, live
checks, ACCEPTED under D116.
