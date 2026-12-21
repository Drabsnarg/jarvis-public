# Handoff — v1.1.19 candidate: /brief boundary (Option B), backlog fix, Full suite (2026-11-12)

Builder: Claude Code (Opus 5.5), Session B. Auditor: Codex. Candidate code commit: `3a3b01b`. Nothing was
tagged, dry-run or installed, and C:\Jarvis was not touched.

## What changed and why
| Commit | Change | Why |
|---|---|---|
| f61fe71 (Session 1) | 11 fixes for the dfbb554 Full failures | See HANDOFF_20261112_v118_takeover_qualification.md |
| c0be7f0 | The dashboard's chat endpoint answers a Daily Brief request when it is sent: `chat.check`, `is_brief_request`, `brief_wanted`, `record_answered`, and `RuntimeView._brief_chat_text`. The engine's /brief branch and its `jarvis_gui.runtime` import are removed. A brief that reaches the worker gets `chat.BRIEF_IN_DASHBOARD`. | test_step2_gates (engine must not import the GUI); Option B chosen by CJ |
| 7654c20 | `GuiServer.request_queue_size = 64`, matching the private-access proxy (private_access.py:259) | Addendum hypothesis: the default backlog of 5 reset bursts |
| 3a3b01b | Tests only: /brief action-log rows and the all-or-nothing write | Sonnet pre-check |

Files: 20_SRC/jarvis_engine/chat.py, 20_SRC/jarvis_gui/runtime.py, 20_SRC/jarvis_gui/server.py,
20_SRC/jarvis_engine/registry.json (sha256 pins only: 7 in c0be7f0, 2 in 7654c20),
40_TESTS/test_brief_gui_answer.py (new), 40_TESTS/test_gui_server_backlog.py (new), 40_TESTS/test_chat_gmail.py
(the two /brief tests now use the dashboard send path, with the same assertions).

## Intended behaviour differences (accepted by CJ with Option B)
- The /brief reply is immediate, with no pending row and no thinking stage.
- The POST waits for the Gmail/Calendar read, as the Situation page already does.
- `chat_answered` is logged with actor `cj_gui` instead of `core`. No consumer filters on the actor
  (grep, CONFIRMED).
- A /brief row queued before the upgrade gets the plain dashboard sentence.

## How to test
```
$env:PYTHONPATH='T:\010_AITOOLS\JARVIS-ENGINE\40_TESTS'
python -B -m unittest test_step2_gates test_brief_gui_answer test_chat_gmail test_gui_server_backlog test_system_monitor_packaging
```

## CONFIRMED
- Golden text: captured from the engine path at ee11af7 (scratch `capture_brief_golden.py` →
  `brief_golden_ee11af7.json`). The dashboard path reproduces it for an empty home and for a home with
  Gmail and Calendar connected (fakes).
- One harness note: the parity test ticks the core before sending. Without the tick, `health=` read
  "unhealthy" because the fixture services had not yet started. The engine path always read after a tick.
- Pre-change, 3 of 9 new tests were red for the right reasons. All are green post-change.
- Entry points: `chat.send` is called only from runtime.py `chat_action`. The GUI and production build
  Gmail/Calendar access the same way (production.py:78-91 vs runtime.py:1515,1748). `_calendar_vault` and
  `_calendar_transport_factory` are never set in 20_SRC.
- Affected modules: 124 OK, then 121 OK (scratch `sessionB_affected_1.txt`, `sessionB_affected_2.txt`).
- Backlog reproduction (scratch `backlog_repro.py` / `.json`, real GuiServer, parallel GETs):
  - At backlog 5: bursts of 64 had resets or refusals in 8 of 9 runs. Bursts of 200 had 942 failures
    out of 1800.
  - At backlog 128 (script only): 0 of 2520 failed.
  - test_gui_server_backlog: red at 5; green at 64, 3 of 3.
- Full suite on a clean clone of 3a3b01b at BelowNormal: `Ran 1767 tests`, `OK (skipped=18)`, exit 0.
  - Log: 70_LOGS/daytime_20261112_full_3a3b01b.txt (gitignored), SHA-256
    C10F055AF1E9AE14275CF6B8690A949431FF6EF1587AA833357FE8EF6212378B.
  - test_private_access_browser passed (log line 4580). The log has 0 RemoteDisconnected or
    ConnectionResetError lines.

## UNVERIFIED / open
- **test_private_access_browser intermittent: UNRESOLVED.**
  - Evidence: the dfbb554 Full had RemoteDisconnected in the proxy (log 4262-4371). The ordering repro
    went 0 of 10. The backlog defect is reproduced. The f61fe71 Full passed, and so did the 3a3b01b Full.
  - That the backlog caused it is a HYPOTHESIS: the proxy accepts 64 and the backend accepted 5.
  - Two completed Full-run failures would make it a release blocker.
- The proposed version v1.1.19 needs CJ's confirmation.
- Schema 41 → 42 (migration 42 came in 04ecd3d, after the installed fe30a54). Rollback after start is the
  data-restored path.
- No v1.1.19 recovery-tools preflight exists. The v1.1.8 one pins an older 30_SCRIPTS tree.
- Drafts (PREPARED ONLY, written by a Sonnet subagent, spot-checked by the lead):
  - 10_DOCS/RELEASE_v1119_INSTALL_RUNBOOK.md
  - 10_DOCS/RECOVERY_PLAYBOOK_P10_ROLLBACK_v1119.md
  - 10_DOCS/RECOVERY_PLAYBOOK_P11_FAILED_APPLY_v1119.md
- On disk, v1.1.18's RELEASE.json has `"current": "v1.1.17"` while `current` points at v1.1.18. The cause
  is unknown. It is a pre-install check item.

## Known issues (recorded, not fixed)
- jarvis_engine/pilot.py:80,104,126 import `jarvis_services.prospecting.sources`. That is a second upward
  import, and test_step2_gates does not cover it.

## Codex audit prompt
`C:\Users\cdreh\_investigations\V1118_COMPLETE_20261112\CODEX_AUDIT_PROMPT_v1119.md`. It is diff-scoped
(dfbb554..3a3b01b) and asks for focused tests only, not the Full suite.
