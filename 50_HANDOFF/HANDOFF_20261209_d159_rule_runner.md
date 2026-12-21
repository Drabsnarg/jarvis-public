# HANDOFF 2026-12-09: D159 mail rule runner (wired as its own background core job)

Branch `feat/d159-rule-runner` (from `origin/release/daily-driver`). Main untouched. Risk class: RISKY path (it moves mail):
full Codex audit before install (D159 item 3).

## UPDATE (coordinator decision: wired as its own background core job, option B variant)
The runner now runs as a core job of its own, never inside the inbox-watcher run, so that agent's "never changes mail" stays true.
- `core.Core._mail_rules` (core.py, called each tick after `_research_watchlists`): a `Worker("mail-rules")`, one pass at a time,
  off the tick thread. The tick does LOCAL checks only (Gmail wired, not paused, interval, `mail_rule_runner.due()` = switch on AND
  an active rule). Switch off or no rule = the worker never starts = ZERO Gmail calls (tested, including every Gmail call recorded).
- Interval 300 s (first pass 60 s after start; the mail watch ticks every 30 s and its schedules are hourly). A failed pass
  (gmail_unavailable / gmail_error / a worker exception) doubles the gap up to 1800 s; a clean pass resets it. A slow Gmail only
  holds the worker; the tick returns at once and no second pass starts (tested with a blocked service()).
- `mail_rule_runner.job()`: gates, rules check, ONE bounded read (`GmailAccess.service(read_only=True)`, then `search_ids` for
  in:inbox after:<2 days ago> -in:trash, page of 25, ids only), then `run()` with the same gates before every batch.
- Dashboard: Settings > Gmail, a "Mail rules move mail" card beside the auto-send card (NOTE: the spam-move switch lives in the
  spam-filter agent page; this switch is not an agent grant, so it sits with the other CJ-only Gmail switches). POST action
  `mail_rules_switch` on the EXISTING `/api/gmail` route (`runtime.mail_rules_switch`, actor cj_gui). Confirm card text via UI.confirm.
  Status (`mail_rules` in the GET /api/gmail payload) lists plain reasons nothing is moving and the last pass text (ids and rule
  numbers only). `/api/gmail` is not in `private_access.REMOTE_POSTS`, so the remote proxy refuses it (tested).
- Wording: `mail_rules.switch_words()` replaces "saved rules do not move mail yet"; it says ON or OFF live (card, `/rule list`).
- Permission check: the permission layer has no "read" action. A core listing is gated by what exists: switch, engine pause/kill,
  Agents group / inbox-watcher stop, `permissions.check("gmail","mail_change")` (declared, unchanged), GmailAccess connected state and
  the gmail_auth failure streak. Nothing was added or widened. The earlier source-scan test (no reference to the runner from
  agent_tools, grants, chat, chat_gmail, db, mail_watch, event_loop) is still true and unchanged; core.py, runtime.py and mail_rules.py
  are the wired modules.
- New tests: `40_TESTS/test_d159_rule_job.py` (31). Logs: `70_LOGS/d159/runner_job_red.txt` (4 failures, 25 errors on the pre-wiring
  sources), `runner_job_green.txt`, `runner_job_focused.txt`, `runner_job_focused_browser.txt`.

## What was built
- `20_SRC/jarvis_engine/mail_rule_runner.py` (new): switch, gates, strict matching, ledger, report. Module docstring lists it all.
- `gmail_triage.Triage.apply_agent(..., rule=None)`: optional rule id (`r\d+`) written into the journal record (no mail text).
- `mail_rules.py`: confirm() now stamps `confirmed` time per rule (`confirmed_at()`); the floor for "new mail". `matches()` is
  unchanged but is NOT used by the runner (its address search is not spoof-safe); the runner has its own strict matcher.
- `40_TESTS/test_d159_rule_runner.py` (46 tests). Logs: `70_LOGS/d159/runner_red.txt`, `runner_green.txt`, `runner_focused.txt`.
- `registry.json` re-pinned.

## Requirement map (file `mail_rule_runner.py`, tests in the new test file)
Use `grep -n` on the names: settings / save_settings (switch, CJ_ACTORS only, default off, damaged = off, stamps enabled_at),
gate() (switch, engine pause/kill, Agents group + inbox-watcher stop via agents.stopped, permissions gmail/mail_change; called
before EVERY apply_agent batch), sender_address / rule_matches (strict), run() (newness, protection, tie-break, ledger, cap).
- Active confirmed rules only: `mail_rules.rules()` (CJ-confirmed store). New mail only: Inbox + Gmail `received` >= max(switch-on
  time, rule confirm time), <= 3 days old, not future, zone required. Not a sweep: the caller supplies ids; the runner never lists.
- Actions: label JARVIS/*, archive, mark_read via `Triage.apply_agent` (agent "mail-rules", one message and one action per batch):
  claimed in the journal first, labels_before saved, undoable; rescue pass sees it (tested). Rule id in the record.
- Never send/draft/spam/trash/delete: only those three ops exist; a test inspects every transport write.
- Spam-move switch and every other setting untouched (tested: engine_state minus the new key unchanged; permissions.py unedited).
- No model: static import test; not referenced from agent_tools, grants, chat, db, mail_watch, event_loop.
- Spoofing: one address parsed from From (bare or last `<addr>`), display names never match, headers >=120 chars (cut by the
  snapshot) never match, two addresses never match. Domain rule = EXACT domain: `school.edu` does not match `evil-school.edu`,
  `school.edu.evil.com` or the subdomain `mail.school.edu` (write a rule for the subdomain).
- At most once: the triage journal is the ledger; any batch the runner ever claimed for a message blocks it for good (undo,
  rescue, crash, uncertain). A crash half way leaves a partly done message; CJ finishes by hand. Cap: per_run default 10, max 25.
- Two rules: lowest rule number wins, only its actions run (tested). If the winner is skipped by protection nothing runs.
- Disconnected / failed: `gmail_unavailable` / `gmail_error` / `uncertain` / `failed` in the report; only Gmail-confirmed changes
  count in `moved`; `report_text` says "moved nothing" otherwise.
- Protection: category or subject rules skip CJ's own address and the allow / never-spam list (all actions withheld).
  Explicit sender or domain rules still apply to those senders (CJ named them).

## CONFIRMED
RED: 46 of 46 errors with the module absent. GREEN: 46/46. Focused: see `runner_focused.txt` (one process per module).
Focused: 44 modules + 4 browser/gui modules (PowerShell), all OK, 0 failures (logs runner_focused.txt, runner_focused_browser.txt).
## UNVERIFIED / not done
- Real Gmail: never run. The dashboard card was syntax-checked (node --check) and string-tested, not seen in a browser.
- Never run against real Gmail (fakes only). Real `GmailAccess.service` journal persistence across calls is covered by the fake
  Access reopening the same journal file, not by the real vault path.
- Rescue pass lists label/archive only (mark_read moves have no rescue row; Undo in Gmail Review covers them).
- test_v1120_s3_perf was not run (it rewrites the leftover 70_LOGS/v1120_s3_perf.txt).
- Browser modules run: test_gui_v02, test_gmail_review_browser, test_v1128_overlays_browser, test_v1132_page_speed_browser (all OK).
- RESUME.md not edited (the row belongs with the wiring decision); coordinator to add.
