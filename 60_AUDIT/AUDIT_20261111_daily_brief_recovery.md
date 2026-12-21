# JARVIS-ENGINE recovery audit — Daily Operations Brief candidate (2026-11-11)

## Verdict

**NOT READY.** The requested Daily Operations Brief candidate is incomplete and a mandatory focused Situation test fails. No installation or release qualification was attempted.

## Findings

### HIGH — Daily brief lacks live Gmail items and Chat exposure

- **Location:** `20_SRC/jarvis_gui/runtime.py:1512-1602`; `20_SRC/jarvis_gui/static/useful-now.js:42-66`; `20_SRC/jarvis_engine/chat.py`.
- **What happens:** `/api/situation` shows Gmail account and scan status, but does not call the existing bounded `GmailWorkflows.important_unread` or `needs_reply` methods. The Situation UI shows Gmail review status, not important unread or apparently reply-needed messages. No Daily Operations Brief Chat tool or response path was found.
- **Expected:** A bounded read-only daily brief should include those available Gmail facts and be reachable through Chat, with accurate unavailable states and source/account/freshness labels.
- **Evidence:** Read the exact aggregation and UI paths; inventory confirmed `20_SRC/jarvis_engine/gmail_workflows.py:264,291` implements bounded source methods. No new candidate work was present at recovery.
- **Confidence:** **CONFIRMED** for absent aggregation and UI; **STRONGLY INDICATED** for Chat path absence.
- **Recommended fix:** Reuse the existing Gmail workflow service and wire a bounded brief response through Situation, UI, palette and Chat. Keep Gmail and Calendar mutation flags off.

### MEDIUM — Reading The Situation writes automation suggestions

- **Location:** `20_SRC/jarvis_gui/runtime.py:1578-1596`.
- **What happens:** `RuntimeView.situation()` invokes `automations.suggest` for overdue tasks, failed connectors, backup age and upcoming meetings during a GET request.
- **Expected:** The requested brief is read-only by default. Suggestions should be response data or require a separate explicit action before persistence.
- **Evidence:** Read the exact `situation()` code path and `/api/situation` GET dispatch at `20_SRC/jarvis_gui/server.py:421-422`.
- **Confidence:** **CONFIRMED**.
- **Recommended fix:** Remove database writes from the brief read path; derive bounded suggestions in memory.

### MEDIUM — Focused Situation suite fails at the Calendar state assertion

- **Location:** `40_TESTS/test_useful_now.py:125`; `20_SRC/jarvis_engine/google_calendar.py:307-352`.
- **What happens:** The test expects `consent_required` or `provider_pending`; the actual state is `adapter_error`.
- **Expected:** The fixture and production behavior should agree on the specific disconnected state, with any adapter failure investigated rather than relabeled without evidence.
- **Evidence:** `python -m unittest discover -s 40_TESTS -p 'test_useful_now.py' -v` ran twice: 6 tests, 5 passed, 1 failed. Full second output is `70_LOGS/daily_brief_baseline_20261111.txt`. The test inserts `private-id` with permissions `[]` at line 114. `GmailVault` requires a 32-character lowercase hex account ID (`20_SRC/jarvis_engine/gmail_oauth.py:101-105`); the resulting `OAuthRefused` is mapped to `adapter_error` at `google_calendar.py:319-323`. A valid ID and mapping without a seeded client secret returns `not_configured`.
- **Confidence:** **CONFIRMED**. This fixture is stale for the current OAuth contract; the failure is not evidence of a Calendar production regression.
- **Recommended fix:** Give the fixture a valid account ID and canonical permissions. Either expect `not_configured` for its current missing client secret, or inject a fake vault with a client secret and no Calendar token to exercise `consent_required`. Rerun the focused suite.

## What works

- Repository root is `T:\010_AITOOLS\JARVIS-ENGINE` on volume label `AITOOLS`; `main`, `HEAD` and `origin/main` were all `410d1ae2a3e1a935cd4209a2d218ba73611918d7` at recovery.
- Installed release record and live process command lines identify v1.1.17. Read-only SQLite checks found installed schema **40** (`MAX(schema_version.version)`) and `PRAGMA integrity_check = ok`.
- Five of six `test_useful_now.py` cases passed. `test_situation_browser.py` passed its one browser test. No stale test runner or installer process was present; running Python and tray processes belonged to v1.1.17.
- Project-owned `20_SRC/jarvis_gui/static/jarvis.ico` exists and is already packaged for app shortcuts. Tray still generates generic status circles at `20_SRC/jarvis_tray/jarvis-tray.ps1:60-75`.

## What I could not check

- No Daily Operations Brief service, API, persistence, Chat or installed smoke checks exist for the requested completed feature candidate; the feature was not completed in this audit session.
- No candidate freeze, focused installation gate, D-number exception record, installer dry run, backup/rollback verification or local installation was performed. The mandatory focused gate already failed.
- Existing modified `RESUME.md` and untracked `.aider*`, `da`, and handoffs were preserved. The worktree remains dirty, so installation is independently blocked by the request's clean-worktree condition.
- Real Gmail, Calendar and hosted-provider access was not exercised.
