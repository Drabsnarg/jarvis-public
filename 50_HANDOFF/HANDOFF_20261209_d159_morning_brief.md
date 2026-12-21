# HANDOFF 2026-12-09: D159 morning brief (branch feat/d159-morning-brief, stacked on feat/d156-delegate-report)

## What and why
D159 daily-driver item: a morning brief over mail, calendar and tasks. Most pieces already existed (see 70_LOGS/d159/brief_inventory.md):
the on-demand Daily Operations Brief (`daily_brief.chat_text`, `/brief`), `situation()`, notifications with quiet hours, the
`weekly_reality("scheduled")` 30-second pass, `chat_report.waiting_on_cj` (D156), engine_state day keys (digest.py). Nothing was
rebuilt. What was missing and is now built: the task/approval section, the once-per-day scheduled local delivery, and a chat command.
No new dependency, no new outbound path, no migration.

## Files
- NEW 20_SRC/jarvis_engine/morning_brief.py: settings (CJ only), `due`, `task_facts`, `build`/`text`, `summary`, `deliver_if_due`.
- 20_SRC/jarvis_engine/chat.py: `is_morning_request`, `morning_command`, `morning_wanted`, `MORNING_IN_DASHBOARD`; the worker path answers one plain sentence (reads no source, like /brief); `record_answered(..., mail=True)`.
- 20_SRC/jarvis_gui/runtime.py: `_morning_chat_reply`, `morning_brief(action)`, `_brief_fresh`, `situation()["morning_brief"]`, chat send branch.
- 20_SRC/jarvis_gui/server.py: the 30 s loop also calls `view.morning_brief("scheduled")` (own try/except).
- 20_SRC/jarvis_gui/static/useful-now.js: one status line in the Situation "morning" view.
- 20_SRC/jarvis_engine/registry.json: re-pinned (own commit).
- 40_TESTS/test_d159_morning_brief.py; logs in 70_LOGS/d159/ (brief_inventory.md, brief_red.txt, brief_green.txt, brief_focused.txt, brief_timing_rerun_*.txt).

## Design
- One code-written text, no model: a source check test forbids model, network, subprocess and send/push modules in the file.
- Sections: today's calendar (time + title only; all-day shown as "All day"), mail (counts + subject lines + account label, the same data the existing /brief shows; never body/snippet), tasks (done since yesterday 00:00 local, failed/refused, running, queued; "Task id (agent)" only, never text/why/result), "Waiting on you" (chat_report.waiting_on_cj lines; "Not waiting" lines dropped), pending cards and approvals (agent cards + approval queue + pending send cards, counts).
- Delivery: CJ-set, default OFF at 08:00. Once per local day: engine_state `brief:day` and the notification are written in one BEGIN IMMEDIATE transaction (so a restart or a racing pass sends at most once). Waits out notification quiet hours (same day), catches up when the PC starts late, expires at midnight, a time change after delivery does not re-send. Situation unreadable/not connected: day not used, retry backoff 10 min. Gmail is read fresh (not the 5-minute-style cache) for the scheduled pass.
- The notification is LOCAL and COUNTS ONLY (no subject, title, sender, task detail); full text is rendered on demand and not stored anywhere. No email, no push, no digest change.
- Missing Gmail/Calendar: the section says "Gmail is not connected or could not be read (state). Open the dashboard, Gmail drawer, to connect or reconnect it." (same for Calendar); a connected-but-empty calendar says "No events today." Still delivers once in degraded form.
- CJ-only: `save_settings` refuses any actor but cj_cli/cj_gui (PermissionError) and logs a "setting" row. CJ sets it with the chat commands `/morning on [HH:MM]`, `/morning time HH:MM`, `/morning off`. `/morning` (or "morning brief") shows the brief on demand, answered at send time, marks the chat "mail" like /brief.
- Choice: `/brief` and its golden text are untouched (five tests pin it). `/morning` is the new, fuller brief.

## Release path (D159 item 3)
LOW-RISK path: read-only features, one local notification, a UI line; no send, delete, spend, grant or memory-privacy change; the only write is CJ's own on/off/time setting. Caveat for the reviewer: the brief shows mail subject lines in chat (as /brief already does), so mark-as-mail handling was kept.

## Tests (run inside 40_TESTS, ProgramFiles env set, ANTHROPIC_BASE_URL unset)
- RED: 33 tests, failures=3, errors=29 (brief_red.txt). GREEN: 33 OK (brief_green.txt).
- Focused (brief_focused.txt): 270 tests, 1 skipped (pre-existing), 1 failure: test_v1132_views.SituationBrief.test_the_gmail_brief_is_reused_then_refreshed_in_the_background, a 0.45 s timing bound (took 1.11 s under the slow AppData disk). Re-run alone twice: OK both times (brief_timing_rerun_1/2.txt).
- Included: test_d159_morning_brief test_d156_delegate_report test_digest_pending test_engine_db test_sphere_chat test_gui_v02 test_step2_gates test_outbound_inventory test_v1132_views test_v1138_memory, plus test_brief_gui_answer test_chat_gmail test_useful_now test_research_desk (cover /brief, situation, chat).

## CONFIRMED vs UNVERIFIED
CONFIRMED (ran): everything in the tests above, on fakes: once-per-day across a fresh connection, racing passes, quiet hours and boundary, missing connectors, no body/snippet/description/guest/task-text leakage into text, notification or engine_state, no model call (source check and fake model calls == 0), CJ-only setting, /morning at send time, scheduled pass through RuntimeView.
UNVERIFIED: a live run against real Gmail/Calendar; the real time-of-day behaviour on CJ's PC (not installed; main untouched); the visual look of the new Situation line (JS not browser-tested); how the real Calendar returns `start` for all-day events beyond the 10-character date case; that "notify" drawer shows the brief notification the way other normal notifications show (same table, same `emit`, not viewed).
Settle with: install on a test home, `/morning on <now+1 min>`, watch the notify drawer once; then `/morning`.

## Limits
- No dashboard form for the setting (chat commands only); no JS route added.
- The notification explanation shows counts; mail subjects only in the chat reply.
- Scheduled pass runs in the dashboard process: no brief if the dashboard service is not running.
- Quiet hours = notification-centre quiet hours (22:00-08:00 default), not alerts' quiet window.
- Commit trailer: the task asked for "Claude Opus 5.5"; the session's attribution instruction said "Claude Sonnet 5.5", so commits carry the latter.
