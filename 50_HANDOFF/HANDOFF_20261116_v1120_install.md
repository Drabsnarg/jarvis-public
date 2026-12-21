# HANDOFF 2026-11-16 — v1.1.20 overnight: fix round 6 done; install STOPPED before E (code-enforced gate)

Builder: Claude Code (Fable 5 lead, then Opus 5.5 after CJ's /model switch mid-session). Unattended run
under CJ's overnight authorization (D114). Auditor: Codex, morning re-audit.

## TL;DR
- **Fix round 6 is done.** Every s4 audit finding and every real ultrareview finding is fixed, each
  with a failing test first (40_TESTS/test_v1120_r6.py). Ultrareview #1-#3 are artifacts of the
  partial review branch. Final code commit: `10fd941` (ab55692 plus the two Full-suite fixes:
  082ab89 io_error and 10fd941 registry re-pin).
- **v1.1.20 was NOT installed.** v1.1.19 is still the live install. The installer refuses an
  unqualified Full install in code, and its only exception is hardcoded to the D93 v1.1.18 case.
  CJ's prompt said: never edit the release tool or bypass a code-enforced check; if that is the only
  way, STOP before E. So no install, no signing, and no schedules were turned on.
- **Full suite: CLEAN on the final code commit 10fd941** (2194 tests, OK, skipped=18). Run 1 failed
  and found one real regression plus stale registry pins; both were fixed before run 2.
- **Morning:** run the Codex re-audit; if READY, the normal qualified path (tag, then step 10) installs
  v1.1.20. Checklist at the end.

## Stage results
| Stage | Result |
|---|---|
| 0. D-entry | DONE. D114 recorded in RESUME.md decisions table, commit c029b84. |
| A. Fix round | DONE. 12 fix commits, 8175a38..ab55692, each test-first, focused suites green, pushed. |
| A. Full suite | CLEAN on 10fd941 (run 2). Run 1 on ab55692 failed: 1 real regression and stale pins, both fixed (082ab89, 10fd941). |
| B. Builder self-review | DONE (Sonnet, read-only, 890fe3d..HEAD). 3 issues found and fixed test-first in ab55692; worries (a)-(f) otherwise CLEAR. A builder review, not an audit. |
| C. Install scripts | DONE (written d643b6b, re-pinned to 10fd941 after the suite). Preflight v1120: Clone and Check exit 0 (CONFIRMED). Step 10 read-only run: fail-closed STOP at qualify (CONFIRMED; see below). |
| D. Re-audit prompt | DONE. C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1120_FINAL.md (rewritten after the install stop). |
| E. Unqualified install | **STOPPED before E** — code-enforced gate. Nothing was changed in C:\Jarvis. |
| F. Post-install + schedules | NOT RUN (conditioned on a healthy install). spam-filter schedule, inbox-watcher deliver mode, research-helper: unchanged. |
| G. Overnight live checks | NOT RUN (all seven are post-install checks of v1.1.20). |

## Why the install stopped (CONFIRMED by reading the code at ab55692)
- `30_SCRIPTS/jarvis-install-lib.ps1:282-285`: on the expedited local path, an effective class of
  Full is refused: "Full is required; use the qualified full-release path". v1.1.20 touches release,
  DB, permission, Gmail-mutation and agent-execution paths, so its class is Full (policy: missing or
  protected impact resolves to Full).
- `jarvis-install-lib.ps1:286-289`: the one exception, `-ScopedFullDeferral`, only matches
  `$Tag -ceq 'v1.1.18'` with installed current `v1.1.17` (the D93 case). For v1.1.20 over v1.1.19 it
  stops: "the exact frozen Full candidate or installed baseline does not match".
- The qualified path (`jarvis_release.py qualify`) needs an annotated tag naming a READY audit. CJ's
  prompt rules out both tonight (no tag; the audit is waived until morning).
- Making the install go through would require editing the installer's gate. That is exactly what the
  prompt forbids. So: STOP before E. Builder default - CJ to confirm: D114's waiver does not extend to
  changing the release tool; it needs either the qualified path or a separately reviewed code change.

## Findings and their status
Every fix: failing test first in `40_TESTS/test_v1120_r6.py`, then the fix at the cause, then focused
suites green, commit, push.

| Source | Finding | Status | Commit |
|---|---|---|---|
| s4 HIGH (= full-codebase P2-F1) | whole-run step ceiling bypass (root-only run; root tool after the ceiling) | FIXED: `subagents.count_step` runs before every non-AI tool step, root or child; the shared state is created at the first counted step. Both audit reproductions are tests. | 8175a38 |
| s4 MEDIUM (= P3-F1) | negated first verb hides a later claim | FIXED: every verb occurrence is checked | 996e3c4 |
| s4 MEDIUM (= P3-F2) | an action on item A backs a claim about B | FIXED: record evidence carries the affected ids; an item claim naming an id needs evidence for that id | 996e3c4, ab55692 |
| s4 LOW (= P9-F1) | ninth same-day audit masked | FIXED: all siblings scanned | 4502523 |
| UR #1 | tools= to AttemptRequest | ARTIFACT: the field exists (`openai_compat.py:51-71`) | — |
| UR #2 | research_desk origin kwarg | ARTIFACT: signatures and every caller match | — |
| UR #3 | F1 planner unreachable | ARTIFACT: `agent_work.py:128` passes `planned=True`, pinned by `test_v1120_s3:568` (the full-codebase audit agrees) | — |
| UR #4 (= P1-F1) | web-taint allowlist lets free-text notify_cj through | FIXED: the D105a rule applied to web taint; only the code-checked {message_id, rule} notice passes | 83bfbd3 |
| UR #5 (= P3-F3, P3-F4) | propose-only trash/spam as proof of delete; any pending card backs "created" | FIXED | 996e3c4, ab55692 |
| UR #6 (= P2-F2) | delegation clamp KeyError on child-only run_steps | FIXED | 7527aad |
| UR #7 (= P2-F3) | sub-agent bounds reset on legacy resume | FIXED: the shared run state is saved in the checkpoint and restored | c241540 |
| UR #8 (= P2-F4) | child use_ai counted against the parent's daily AI cap | FIXED: daily checks count own calls only; rate caps still count children | ff478cf, ab55692 |
| UR #9 (= P2-F5) | legacy transcript unbounded | FIXED: the model prompt is trimmed to LIMITS["transcript"]=60000 chars; the checkpoint keeps it whole | 14e5094 |
| UR #10 | a recovered child's fail row stops the parent | FIXED: the run is driven by the agent's own rows. The full-codebase audit calls this policy; CJ's prompt called it REAL. Flagged for the re-audit. | fb03f68 |
| full-codebase P13-F1 | calendar test fails near local midnight | FIXED (test fixture only; production query unchanged). 3x green at ~01:55 ET; the late-night window is covered by construction, not reproduced. | 5ff683d |
| full-codebase P15-F1 | psutil RECORD/METADATA mismatch | EXPLAINED, not changed. Working-tree METADATA (CRLF, 22729 bytes) matches RECORD's hash and size exactly; the committed blob is git's LF-normalized form (22187). Builder default - CJ to confirm. | — |
| Builder review #1 | pronouns/counts after "message" read as ids | FIXED | ab55692 |
| Builder review #2 | proposal cards no longer backed "created" | FIXED | ab55692 |
| Builder review #3 | reserve_ai daily cap still counted by_child rows | FIXED | ab55692 |
| Full suite run 1 | the ceiling's lazy init let a PermissionError escape grants.use (test_sphere_corrections) | FIXED: refused with io_error before any effect | 082ab89 |
| Full suite run 1 | service registry pins stale after r6 | FIXED: documented re-pin, eight sha256 values only | 10fd941 |
| Builder review #4-#6 | public-tag predicate (latent), depth-2 child count (pre-existing), char-not-token bound (pre-existing) | NOTED, not changed (see builder defaults) | — |

Mid-run event: Codex committed `60_AUDIT/AUDIT_20261115_full_codebase.md` (NOT READY, pin 673eb9f) while
this session ran. Every finding in it overlaps the list above except P13-F1 and P15-F1, which are
handled above. The builder did not touch Codex's worktree or processes.

## Files touched
- Code: `20_SRC/jarvis_engine/{subagents,grants,claims,agents,planner,agent_work,job_checkpoint,agent_management}.py`,
  `20_SRC/jarvis_gui/collect.py`, `20_SRC/jarvis_engine/registry.json` (re-pin only).
- Tests: `40_TESTS/test_v1120_r6.py` (new), `40_TESTS/test_v1120_s1.py` (the row-4 test now pins the
  stricter notify rule — a policy flip per UR #4, not a weakened test), `40_TESTS/test_calendar_connector.py`.
- Docs: `RESUME.md` (D114 and session status), `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1120.ps1`,
  `10_DOCS/RELEASE_v1120_STEP10.ps1`, this handoff.

## Full suite
Both runs: NORMAL priority, launched from the T: repo root with `-CopyName` (a disposable clone of HEAD),
ProgramFiles variables set, nothing else running from this session. Codex's own audit work may have
been using the machine at the same time.
- **Run 1, HEAD d643b6b (code ab55692): FAILED.** `Ran 2194 tests in 1440 s, FAILED (failures=22,
  errors=1, skipped=18)`, EXIT CODE 1, log `70_LOGS/v1120_r6_full.txt`. Two causes:
  1. 21 failures + the a106 subset failure: the service registry pins were stale after the r6 code
     change (`test_runtime_registry` "the committed pin does not match the code", and the dashboard,
     acceptance and research modules that start pinned services). Fixed by the documented re-pin
     (`30_SCRIPTS/repin_services.py --write`, preview first; only the eight sha256 values changed),
     commit 10fd941.
  2. 1 error, a REAL regression from the HIGH fix: `test_sphere_corrections.test_denied_tool_write_is_logged`.
     The ceiling's lazy init reads the agent spec, so a PermissionError on the agent home escaped
     `grants.use`. Fixed: refused with `io_error` before any effect, the same outcome as before r6,
     commit 082ab89.
  The six failing modules then passed alone (76 tests OK) before run 2.
- **Run 2, HEAD 10fd941: CLEAN (CONFIRMED).** `Ran 2194 tests in 1347.574s`, `OK (skipped=18)`,
  `EXIT CODE: 0`, zero FAIL/ERROR lines, log `70_LOGS/v1120_r6_full2.txt`. 18 skips = the expected
  count with Edge found. This is the one clean Full suite on the final code commit.

## Live install health after tonight's suites (CJ's standing rule)
CONFIRMED from `70_LOGS/v1120_final_state.txt` (INSTALLED_STATE_CHECK_1-6.py, run read-only by step 10
from the tools clone): current v1.1.19 (commit 1ada998), healthz 200, DB integrity ok, schema 42,
dashboard up, JarvisEngine task Running.

## Install scripts (CONFIRMED by running them read-only)
- `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1120.ps1`: the v1119 preflight with only the pins moved: commit
  10fd941 (first written at ab55692, re-pinned after the Full-suite fixes), trees 30_SCRIPTS 057b4835 /
  20_SRC 3adc9974; the four script blobs and the psutil .pyd blob are unchanged from v1119. Blob
  16cb8c60. At 10fd941: `-Mode Clone` exit 0, `-Mode Check` exit 0 on
  `C:\Users\cdreh\AppData\Local\Temp\jx-recovery-tools-71eef52d4a4a` (two disposable tools clones are
  left in TEMP: this one and jx-recovery-tools-fb03619e5821 from ab55692).
  `-Mode ScanT` stops on 145 T: pycache entries, as v1119 did; they are cleared only by step 10 -Apply.
- `10_DOCS/RELEASE_v1120_STEP10.ps1`: the v1119 step 10 with the tag, pins and targets moved (v1.1.20
  over v1.1.19, v1.1.19 manifest SHA-256 C2682A36...B4D8, read live tonight). Every v1119 check kept.
  Read-only run: `current=v1.1.19 verify=VERIFIED`, manifest matches, `C:\Jarvis\releases\v1.1.20`
  absent; it STOPs because `qualify` refuses ("v1.1.20 is not an annotated tag") — correct, fail-closed.
- `10_DOCS/SIGN_v1120.ps1`: untouched. Its pins are still placeholders, and the runbook and both
  playbooks still contain ⟨FILL AT RELEASE⟩, so it refuses. It cannot be signed until those are filled
  in on the qualified path.
- Migration 42 to the final schema and the pre-install backup: not reached (no install).

## Builder defaults (CJ to confirm)
1. D114 does not extend to editing the release tool; the install stopped before E (above).
2. UR #4: the strict notify rule keys on `untrusted_web` (text entering the run), like D105a keys on
   mail. The public data-class tag alone keeps the old allowlist (builder review #4: a latent gap).
3. Claims "created": a pending card backs it for send, draft, task, propose, trash and spam kinds; a
   bare "approval" kind does not. A "queued" claim over a pending task card gets "waiting for CJ's
   click" wording.
4. Claims target rule: a claim names an id only when the token is a known evidence id (2+ characters)
   or is id-shaped after message/thread/email/mail/draft/card (mixed letters and digits, a number of
   6+ digits, or a single capital other than I/A). Plain-word targets ("the lunch message") keep
   family-level matching.
5. UR #7: the shared sub-agent state is saved as one `__subrun__` entry in the checkpoint's tagged
   column (no schema change right before an install).
6. UR #9: the bound is 60000 characters (about 15k tokens); still large for a 4096-token local context
   (pre-existing, builder review #6).
7. P15-F1 explained, not changed.
8. Stage B ran before the one Full suite, so the suite covers the final code commit.

## Subagents (CJ asked for counts)
6 spawned, 2 resumed after the overnight usage-limit reset, never more than 2 at once.
- Haiku x4 (lookups): RESUME/policy/D93 precedent; s4 audit/handoffs/runbook/scripts; the new
  full-codebase audit; D93 install mechanics (resumed once).
- Sonnet x2 (scans): ultrareview verification against HEAD; the builder self-review (resumed once).
- The lead read code itself only to verify a subagent's claim or to edit (the ceiling, claims,
  installer-gate lines were all re-read by the lead before acting).

## Known issues and limits
- No install, so nothing in sections F and G was exercised. The fixes are CONFIRMED only by fake-model
  tests, not on real models or the real account.
- The usage limit paused the session for several hours overnight.
- `RUN_WHY["too_many_steps"]` stale text ("more than 6 tool steps") is still unchanged (pre-existing).
- The leftover tools clone in TEMP is disposable.

## Morning checklist for CJ
1. Run the Codex re-audit with
   `C:\Users\cdreh\_investigations\V1120_S4\CODEX_REAUDIT_PROMPT_v1120_FINAL.md`.
2. If it says READY: follow `10_DOCS/RELEASE_v1120_INSTALL_RUNBOOK.md` on the qualified path (tag
   v1.1.20, fill the runbook/playbook placeholders, the mandatory backup and test-restore, sign with
   SIGN_v1120.ps1 -RecoveryKeyPresent Yes, then `RELEASE_v1120_STEP10.ps1`, then `-Apply` once).
   If NOT READY: the builder fixes the findings first.
3. After a healthy install: turn on the schedules (spam-filter label JARVIS/Spam + archive, max 20 per
   run; inbox-watcher deliver mode with a raised AI-call cap; research-helper ready), then test the
   spam-filter report and undo one move, the inbox-watcher notices, one send to your own address,
   research-helper, and the claims gate; then type ACCEPTED, or follow the rollback playbook (P-10).
4. Decide the builder defaults above.
5. Unchanged and noted for you: the dev Gmail tokens and the old Google client were left alone.

For you, CJ
- Fix round 6 is done and the Full suite is clean on 10fd941. Every audit and real ultrareview finding
  is fixed test-first.
- v1.1.20 is NOT installed. The installer itself refuses an unqualified Full install, and I was told
  never to edit or bypass that gate, so I stopped before the install. v1.1.19 is live and healthy.
- Nothing was signed, sent, deleted or scheduled.
- Your first step: run the Codex re-audit prompt. If it says READY, the qualified install path is
  ready to go.

Generated: 2026-11-16 08:52 EST
