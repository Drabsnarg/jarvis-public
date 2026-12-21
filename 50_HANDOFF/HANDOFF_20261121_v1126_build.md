# HANDOFF 2026-11-21 — v1.1.26 BUILD (D128): "Functional Jarvis" Section 1, mail actually moves; ready for the Codex audit

**Audited HEAD for Codex: code candidate `48fb00e`** (the commit the clean Full suite ran on). Commits after it are
docs/logs only (`git diff 48fb00e HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty). No install, no tag.
Code commits: `d40dbba` (tests, red), `3053b66` (build), `48fb00e` (registry re-pin, 8 sha256 values only).
Live: v1.1.25 (ACCEPTED under D127), untouched by this build.

Decision record first: D128 (`6abac38`, docs-only). Tests first: `d40dbba` (46 tests, red on the v1.1.25 code).

## Grant scope (auditors: check it is exactly this; the grant itself is approved by CJ, not a finding)
D128: the spam-filter agent may move high-confidence spam to Gmail Spam (add `SPAM`, remove `INBOX`). Reversible,
journaled, undoable. No Trash, no delete, no other label moves, no other agent.
- Central check, `20_SRC/jarvis_engine/permissions.py`: action `spam_move` on path `gmail` only.
  `SPAM_MOVE_AGENTS = {"spam-filter"}`, `SPAM_MOVE_CHANGE = {"add": ("SPAM",), "remove": ("INBOX",)}`;
  `_spam_move_ok` accepts only that agent and exactly that change (`{"add","remove"}` keys, those lists, in order).
  Checked in `check()` before the general rules; refusal = `permission_spam_move_scope`. `_decide` is unchanged.
- Three call sites, all calling the central check: `grants.give` (a grant naming `move_spam` for any other agent is
  refused), `agent_tools.gmail` (before any Gmail call; then `fixed_sweep_only`: not in a planned, legacy, child or
  delegated run), `gmail_triage.Triage.apply_agent` (before any journal row or effect). The effect itself uses only
  `SPAM_MOVE_CHANGE`.
- Op name `move_spam` (new, in `db.GMAIL_CHANGE_OPS`, so D118's `planned_mail_change` refuses it in planned runs,
  the per-run change cap counts it, and the read-ids + flagged-ids rules apply). The propose-only `mark_spam`
  (CJ confirms) is unchanged and separate.
- Trash/delete: `apply_agent` has no Trash or delete code (test reads its source); unknown ops raise. The undo never
  adds `TRASH` or `SPAM` back (`NEVER_RESTORED`), even from a damaged journal row.
- Shipped OFF: the spam-filter template still has no `move_spam`. CJ turns it on with one switch on the agent card
  ("Move high-confidence spam to Gmail Spam", spam-filter only), the same path as the D117 archive switch.

## What changed and why (each item test-first)
1. **API 401 pause (v1.1.25 audit LOW, deferred by D127).** A Gmail API 401 is recorded with why `api_401` (was
   `authorization_refused`) and joins the existing streak. Every recorded failure sets `pause`;
   `gmail_auth.scheduled_paused` / `agent_paused`: the agent schedule (`agent_work.schedule`) and the event loop
   (`event_loop._start` -> `refused_gmail_auth`) start no run for an agent holding a Gmail grant while its account is
   paused, so no task is made and nothing reaches Google. The pause lifts when an auth check passes (Settings ->
   Gmail -> Test, or any CJ-started Gmail call that works: the existing `record_success`) or when CJ reconnects
   (`accounts.finish` -> `gmail_auth.reconnected`: pause off, the alert stays until the next call works and posts
   "works again"). `status()` shows `paused`. Alert and clear behavior unchanged (one notice + one toast per streak).
2. **Spam move.** The judge did NOT have unsure or confidence (it answered `KEEP`/`JUNK`). Added: the fixed sweep's
   judge (`agent_tools.SWEEP_CHECK`, same criteria wording) answers `{"verdict": spam|not_spam|unsure, "confidence"}`;
   `sweep_verdict` reads it (old `KEEP`/`JUNK` still read; `JUNK` carries no confidence, so it never acts).
   `high_confidence_spam`: verdict spam and confidence >= max(0.9, CJ's Gmail `confidence_threshold`). Only those are
   flagged, so labelling, moving and the breaker count use only high-confidence spam; unsure and low-confidence spam
   get no change at all. CJ's own blocklist still flags (as before). `fixed_mail.sweep`: with `move_spam` granted,
   label JARVIS/Spam then move (the move replaces archive); preview says "and move to Gmail Spam". Per-run cap 20
   and the breaker (30 % / 10, fixed-sweep maxima) unchanged.
3. **Exact undo.** `apply_agent` journals `labels_before` (the full set Gmail showed just before the effect) for every
   agent op, saved before the effect. Undo of a move (`_restore_exact`) adds what is missing and removes what was not
   there, reads Gmail back, and says `reverted` only if the set matches (else `revert_uncertain`, CJ can retry).
   `Triage.undo_task(account, agent, task_id)` undoes every batch of one run, newest first. GUI: `/api/gmail`
   `undo_run {account_id, agent, task_id}` (exact keys, int task id), "Undo this whole run" in Gmail Review, `moved_spam`
   states undoable per message and per batch. The run report (from the journal records) names the move and no longer
   says "Nothing was ... moved to Spam" when it did.
4. **Send-card readiness.** No code change needed. New end-to-end test: the fixed send-card check drafts to CJ's own
   address, the dashboard card lists exact recipient/subject/body + a 64-hex digest + expiry, a wrong digest never
   reaches Gmail, CJ's click builds `Approval("send", "cj_gui", card id, digest)` that the central check accepts, and
   reaches `confirm_send` with exactly that; the provider send is replaced by a recorder, so **nothing is sent**.
   A scheduled run cannot make a card. These tests pass on the old code too (by design: readiness, not a fix).
5. **Grant plumbing.** As in "Grant scope" above.

## Files touched
`20_SRC/jarvis_engine/`: permissions.py, grants.py, db.py, agent_tools.py, fixed_mail.py, gmail_triage.py,
gmail_auth.py, gmail_oauth.py, agent_work.py, event_loop.py, accounts.py, agents.py (report text).
`20_SRC/jarvis_gui/`: runtime.py (undo_run), static/settings.js, static/agent-console.js.
`40_TESTS/`: test_v1126.py (new, 46 tests). Fixture-only updates (fake judge reply format; which ids are spam and
every assertion unchanged): test_v1120_s3.py (`judge_reply` helper + 1 site), test_v1122_fixround.py,
test_v1122_d118_sweep.py, test_v1122_r2.py, test_v1123.py (1 line each).
`20_SRC/jarvis_engine/registry.json`: 8 service sha256 pins re-hashed with `30_SCRIPTS/repin_services.py --write`
(`48fb00e`, same 8 services as v1.1.25's `6fb4226`; nothing else in the file changed).
No release tool, installer, STEP10, schema or migration change (schema 46). 30_SCRIPTS unchanged.

## How to run and test
- `cd 40_TESTS; python -B -m unittest test_v1126` (46).
- Focused: the 23 Gmail/agent modules in `70_LOGS/v1126_focused_2.txt` (638 OK).
- Full: `powershell -NoProfile -File 70_LOGS\v1126_full_clean.ps1 -Commit 48fb00e` (clean clone, Normal priority,
  recorder beside it, renderer auto).

## Test evidence (what is CONFIRMED)
| Stage | Result | Log |
|---|---|---|
| Red (new tests on v1.1.25 code) | 46 tests: 39 red (7 fail, 53 errors counting subtests); 7 pass on the old code by design: 3 send-card readiness, and 4 guards that already held (template has no move, the old triage refuses an unknown op twice, a schedule with no failure runs) | `70_LOGS/v1126_red.txt` |
| New tests after the build | 46 OK | (in the focused run) |
| Focused (23 Gmail/agent/planner modules + v1126) | Ran 638, OK | `70_LOGS/v1126_focused_2.txt` (first try before fixture updates: `v1126_focused_1.txt`, 27 fail on the old judge format + 1 on a `_decide` signature, both fixed) |
| Full run 1, clean clone of `3053b66` | Ran 2481, **22 failures**, skipped 17: every one the stale service registry pin (`the committed pin does not match the code`) | `70_LOGS/v1126_run1_full_clean.txt`, `v1126_run1_suite_cpu*.{csv,txt}` |
| Re-pin, then the 8 pin-dependent modules alone | 95 OK | `70_LOGS/v1126_repin_check.txt` |
| **Full run 2, clean clone of `48fb00e`** | **Ran 2481, OK (skipped=17), EXIT CODE 0**, 1370 s, 20:46-21:09 EST | `70_LOGS/v1126_full_clean.txt` (SHA-256 `82E07D47...3A604`), console `v1126_full_clean_console.txt` |
| Recorder beside run 2 | 126 samples (10 s); missed healthz **0/126**; worst heartbeat **17.6 s**; peak CPU **51.4 %** at 20:48:33 (MsMpEng 8.8 %, suite python 5.2 %) | `70_LOGS/v1126_suite_cpu.csv` (SHA-256 `63797F5A...A0931`), `v1126_suite_cpu_summary.txt` |
| Browser renderer | 40 Edge runs: 36 **NVIDIA Quadro RTX 5000, ANGLE Direct3D11**, 4 the fake program; 0 fallback (JARVIS_TEST_RENDERER unset = auto) | `EDGE RUN` lines in `v1126_full_clean.txt` |
| Live install after the suites | v1.1.25, healthz 200, `failed_marks []`, integrity ok, schema 46, doctor "nothing wrong", Gmail authorization works | `70_LOGS/v1126_postsuite_state.txt` (runner `v1126_postsuite_state.ps1`) |

Counts: 2435 (v1.1.25) + 46 = 2481. skipped 17 (Developer Mode off, value 0; the installer's D4 showed 18).
Run conditions: CJ used the PC; CJ's Codex desktop app and a Codex CLI process were open (not started by this
session); live Jarvis + SearXNG running. Run 1's failures were deterministic (pin), not load; the rule "the same test
failing in two full runs is a finding" does not apply (0 failures in run 2).

UNVERIFIED (exact test that settles each):
- The real Gmail API move and undo (fakes only): after install, turn on the card switch, run the spam-filter on the real
  inbox, check one moved message in Gmail Spam, press Undo in Gmail Review, check its labels match the report.
- The new judge prompt on the live model (qwen3:14b / Groq): "Test without acting" on the card, read the preview.
- A real Google 401 (fake opener only): not reproducible on demand; the unit path is tested.
- The dashboard buttons on screen (source-string tests + route test only): open Gmail Review after a real run.

## Known issues and limitations
- **Gmail deletes mail left in Spam after about 30 days, and it does not pass through Trash** (Google community answer,
  support.google.com/mail/thread/5219271, read 2026-11-21; the repo's own `db.py` comment also says "Gmail purges Spam").
  So a moved message is undoable only within that window. This sits close to the "no permanent delete" hard line; CJ
  approved the move in D128, and the card switch text says it. HYPOTHESIS (not tested here): Gmail's timer counts from
  when the message entered Spam.
- Whether an API move to SPAM trains Google's own filter like "Report spam": UNVERIFIED, not promised.
- The new judge prompt has not run against the live model. It may flag less than the old KEEP/JUNK prompt. Test that
  settles it: after install, spam-filter card -> "Test without acting" on the real inbox and read the preview.
- Exact restore removes labels CJ added after the move (by design: "exactly that set").
- After a reconnect the pause lifts but the alert stays until a Gmail call works (the next scheduled run or Test).
- The send card expires 10 minutes after it is made (unchanged); CJ's real send test must click within that.

## Open for the install session (not done here)
Turning the move on in the live install is one grant change on the spam-filter card (CJ, or the builder under an
install approval that names it). Live "done when" (advisory): a live sweep moves at least one real spam message, it is
journaled, and CJ's Undo puts it back exactly.
