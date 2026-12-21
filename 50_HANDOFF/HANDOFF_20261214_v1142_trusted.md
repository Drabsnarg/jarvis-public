# HANDOFF 2026-12-14: v1.1.42 part A, trusted-list sends held with Undo (D167 / D169)

Builder: Claude Code subagent (part A). Branch `feat/v1142-trusted`, based on `feat/v1142-looser`, which was merged in twice (most recently at
5dcb333). Both coordinator updates are applied:
- ACC_PLAN section 8, "Plan revision after plan audit r1": M3, M4, L1, L2, L4, L5, L8, L9, L10, L11
- "Plan revision after plan audit r2": R2-M1, plus the part A LOWs (memory runs refused outright, secret check, held notice)
- "Plan revision after plan audit r3" (base ca2bf8d / 6edf203): R3-M1 (withdrawn authority), L1 (the hold really waits; the stored
  row re-checked), L3 (profile read before transaction 1), L5 (held notice dashboard only; superseded by r4 L2), L7 (no send after reading folders)
- "Plan revision after plan audit r4" (base b8aa783), r5 (base e1d5938) and r6 (base 06e5c90): see the section "Plan audits r4, r5, r6"
  below. It overrides anything older in this handoff where they differ.

CJ's UI note also applies: existing helpers and classes only, with the words Turn on, Turn off, Undo, Add and Remove. Nothing is merged into any
other branch. RESUME.md is left to the lead, because parallel builders share it.

## Plan audits r4, r5, r6 (newest; overrides older text below)
- **r4 M1, every failed re-check is final.** The release whys are now `paused`, `area_off` (was `sending_off`), `switch_off` (was
  `trusted_send_off`), `not_on_list` (was `not_trusted`), `account_changed`, `tainted`, `late`, `secret`, `grant_revoked`, `agent_stopped`,
  `task_cancelled` (plus `bad_row`, `gmail_unavailable`, `message_build_failed`, `permission_trusted_send_scope`). Every one moves the row to
  final `refused`; nothing is left `held` for a later tick. `trusted_send.sweep()` runs first in every `release_due` and refuses EVERY held row
  (due or not) whose DB re-check fails, with no Gmail call. The core now runs the pass while any row is held (`trusted_send.pending`, replacing
  `due`), paused or not. `control.resume("all")` (Start again) refuses every held row (`paused`) inside its own transaction, before any release
  can see the engine running. `tainted` moved into the DB re-check (`_row_why`), so it is also checked inside transaction 1.
- **r5 M1 / r6 L1-L3, withdrawals.** `trusted_send.withdraw(conn, why)` moves EVERY held row to `refused` with that why (coarse on purpose).
  The implementation is `control._withdraw_held` (plain SQL: control is in the read-only services' import closure, which must not
  pull in trusted_send and the AI modules; test_runtime_registry); `trusted_send.withdraw` calls it.
  `control.withdraws(why_of)` is a decorator that opens ONE `BEGIN IMMEDIATE` (a SAVEPOINT when nested) around the withdrawal and the change;
  a change that fails rolls the withdrawal back with it. It runs `withdraw` before the change, so the outermost withdrawal names the why
  (archiving revokes grants inside, and the row still says `agent_stopped`). Wired on:
  - `freedoms.set_switch` (trusted_send off): `switch_off`; `freedoms.set_trusted` (remove): `not_on_list`
  - `autonomy.set_level` (Agents, Mail or Sending set to anything but On): `area_off`
  - `grants.give` and `grants.revoke` for the `gmail` tool (any change): `grant_revoked`
  - `agents.set_paused` (paused, including `"*"`), `agents.pause_by_code`, `agents.set_killed` (on), `agent_management.change_lifecycle` (not
    active): `agent_stopped`
  - `agents.task_cancel`: `task_cancelled`
  - `control.pause` (engine AND single-node), inside its own `BEGIN IMMEDIATE`: `paused`
  - Gmail disconnect (`GmailConnector._disconnect_locked`), inside its own transaction: `account_changed`
  The release-time re-checks and the sweep stay as the second line.
- **r7 (READY, base 93e6b7c), part A LOWs.** L1: `40_TESTS/test_v1142_withdraw_inventory.py` scans every function in `20_SRC` that
  writes withdrawal state (freedoms / autonomy settings, `agent_grant`, `agent_task_control`, `agent_lifecycle`, agent pause / kill keys,
  the engine and node pause keys, `connected_account`) and fails unless it withdraws or is on its named `EXEMPT` list with a reason
  (restore `safe_database`; `freedoms._save`, called only by the two withdrawing routes, checked; `PauseSwitch.pause/kill`, no caller
  outside tests; new agents in `create_child` / `duplicate`; `accounts.finish` and `accounts.set_calendar_permission`, which raise or touch
  Calendar only). L2: `agent_management.change_lifecycle` withdraws for every state but active (archive and trash, tested);
  `worker_config.lifecycle_action` withdraws (`paused`) beside its `pause:<node>` write, in its transaction (tested). L3: a failed Gmail
  profile read before release refuses the row `gmail_unavailable` (already so; tested); `accounts.save` withdraws `account_changed` in its
  transaction (tested). L4 (Help / Control Center wording) and L5 (trash needs Agents On) are not part A and are not done here.
- **r6 M1, three areas.** Hold AND release need Agents, Mail and Sending all On (`trusted_send.AREAS_NEEDED`); otherwise `area_off`. The
  hold-side code for an area that is off is now `area_off` (was `sending_off`); other hold codes are unchanged.
- **r4 L1.** The release runs as actor `core` (permission check and Sending-area check); tested with a spy.
- **r4 L2.** The hold also raises an alert `trusted_held` routed to push only (`alerts.routes`), with fixed text from `alerts.TEMPLATES`
  ("Jarvis is holding an email for 2 minutes; open Jarvis to Undo"). The alert row holds only its code: no address, subject or body
  (test). One push per hold, never merged. It uses the run's `ctx.raise_alert` when present. A failed push never blocks the hold. The
  dashboard notice (with the address) is unchanged and still feeds no channel.
- **r4 L5.** From the phone a raise needs `step_up == "fresh"`; "window" may only lower (final form after the f4d4554 merge below).
- **After the f4d4554 merge (parts C, E, F).** `freedoms.set_switch` / `set_trusted` and `autonomy.set_level` take `step_up` (None /
  "fresh" / "window"); `verified=` is gone (TypeError, tested). My `withdraws` decorators stay on all three. `freedoms._who` is the base's
  (phone raises only with "fresh"). `server.py` now passes `step_up=self.step_up` to `runtime.freedoms`, which passes it on (the D170
  TODO is closed). `phone_policy.FREE_ACTIONS["/api/freedoms"]` accepts only the exact shapes of switch off, address remove and Undo;
  raises stay fresh-only by default deny; `/api/freedoms` is NOT in `WINDOW_ACTIONS` (tested). The Help freedoms guide now names the
  real controls: Settings, Control Center, New freedoms, [Turn on], [Add] under Trusted list, [Undo] under Emails to your trusted list,
  [Remove] (test_v1142_help passes).
- Stated limit (r4 L4): a forward clock jump shortens the Undo window; a large jump ends `late`.
- `PauseSwitch.resume` (pause.py) has no caller outside tests and does not run the Start-again refusal; `control.resume` is the route the
  dashboard and the CLI use.

## What changed and why

### `20_SRC/jarvis_engine/trusted_send.py` (new)
This is a narrow action built on the D153 `self_send` pattern. It is NOT a hole in `ALWAYS_GATED "send"`.

**`hold()`** is called only by the agent op. Its checks and the INSERT run in ONE transaction (`BEGIN IMMEDIATE`, or a SAVEPOINT inside
a caller's transaction), so a withdrawal is serialized wholly before or wholly after it; a refusal is logged after the rollback. It refuses
with a code, and stores nothing, in this order:
1. `trusted_send_off`: the switch is off.
2. The arguments must be exactly to, subject and body: To only, one plain address, no CR or LF, and the size limits.
   Codes: `bad_args`, `recipient_not_allowed` (cc / bcc / reply_to / from / headers), `recipient_extra`, `recipient_not_trusted`, `bad_subject`, `bad_body`.
3. `recipient_not_trusted`: the address is not on the list.
4. `account_unknown`: the sending account's address is not one plain address.
5. `secret`: secretscan, the same check notify_cj and cards use.
6. `area_off`: the Agents, Mail or Sending area is not On (r6 M1).
7. `paused`: Jarvis is paused.
8. `per_run_limit`: 3 per run, counted in the DB.
9. `memory_facts.outbound_refusal`: `memory_run_no_auto_send` in any memory-marked run.
10. `permission_trusted_send_scope`: refused by the permission layer.

If every check passes, `hold()` inserts a `held` row with:
- the sending account's ADDRESS (migration 53 requires an address)
- `release_at = now + freedoms.UNDO_SECONDS`

It also emits a Jarvis notice, "Held for 2 minutes: email to <address>", which is resolved when the row ends. The notice is
not read by any event rule, channel or digest. The phone push is the separate fixed-text alert of r4 L2 (above).

**`undo()`**: only CJ actors and `cj_phone` may call it. It moves `held` to `undone` (`WHERE state='held'`, rowcount 1).

**`release_due()`**: the core job, one pass at a time. A non-blocking process lock (`_PASS`) makes a second caller return `busy`, and the core
runs the job on a single worker. Each due `held` row is re-checked; a failed check refuses the row with that reason, and nothing is sent:
- switch: `switch_off`
- list: `not_on_list`
- Agents, Mail or Sending area not On: `area_off`
- pause: `paused`
- more than 1 hour past due: `late`
- secret: `secret`
- the run's persisted `task_record.taint` shows the mail or web marker, or `public` (unreadable counts as tainted): `tainted`
- Gmail not wired, or the service or profile read fails: `gmail_unavailable`
- no connected account has the stored address, or the profile read now differs from it: `account_changed`
- message build or parse-back fails: `message_build_failed`
- the parsed-back recipients are not exactly `[to_addr]`, or the permission layer refuses (it re-reads the list): `permission_trusted_send_scope`
- the stored row itself (r3 L1): not a plain address or account address, or CR/LF in the subject: `bad_row`; a secret: `secret`
- the authority (r3 M1), checked before the Gmail work AND again inside transaction 1: the agent's live `gmail` grant no longer
  includes `send_to_trusted` (revoked or narrowed; unreadable counts too): `grant_revoked`; the agent stopped, killed, paused or
  not active (`agents.stopped`): `agent_stopped`; the task cancelled: `task_cancelled`

If every re-check passes, the send happens in two transactions:
0. The Gmail profile is read BEFORE transaction 1 (r3 L3).
1. Transaction 1 (R2-M1, r3 M1): every DB re-check again (list, switch, area, pause, stored row, authority), then `UPDATE ... SET state='sending' WHERE id=? AND state='held' AND release_at<=now`. The rowcount must be 1, then COMMIT.
2. The Gmail call (`GmailWorkflows.send_to_trusted`).
3. Transaction 2: `sent` with gmail_id in the same UPDATE, or `uncertain` on any exception. An uncertain row is never retried.

A release pass never touches a `sending` row.

**`recover()`**: called from `Core.start`. It turns every `sending` row into `uncertain` (why `restart`); such a row is never resent.

Final rows have their body blanked (L2). The action log never holds the address or the body.

### `gmail_workflows.py`
New methods `trusted_message`, `_trusted_recipients` and `send_to_trusted`.
- The message has To = the held address only, and the header X-Jarvis-Trusted-Send.
- It is parsed back from its bytes. Any Cc, Bcc, Reply-To, Resent-* header or other To refuses it.
- The profile is read again inside `send_to_trusted`.
- It uses the existing `create_draft` + `send_draft`; there is no new endpoint.

### `permissions.py`
- New action `trusted_send` on path `gmail`. `_trusted_send_decision(conn, path, recipients)` reads the list and the switch from the DB itself; the caller passes no list.
- `ALWAYS_GATED` is unchanged.
- `/api/freedoms` is added to GUI_ROUTES.

### `autonomy.py`
- (`gmail`, `trusted_send`) now maps to Sending.
- The new Sending sentence says the trusted list is used only if CJ turns it on, and each email waits 2 minutes with Undo.
- The locked line is now "Sending to anyone not on your trusted list without your click" (`view_locked()`).

### `agent_tools.py`
- New gmail op `send_to_trusted`, granted the same way as `send_to_me`.
- Refused in child or delegated runs (`child_cannot_send`) and after mail, web or MCP text. The MCP rule is L9, the same taint test `memory_propose` uses.
- Refused in a run that read folder text with `read_folders` (r3 L7): `folder_text_cannot_authorize_send` (`ctx.folders_read`, set by
  `read_folders`). Stated limit (r3 L7): taint is per run, so text an EARLIER run saved to a folder is not outside text to a later run
  unless that run reads it with `read_folders`.
- It stores the grant's account address, or else the connected one, and replies "Held, sends in 2 minutes unless CJ presses Undo."

### Touch list (L8)
- `db.GMAIL_OPS` and its comment; `clean_scope` validates against it.
- `grants.Context.trusted_holds`
- `memory_facts.outbound_refusal`
- `task_record.TOOL_CHECKED_OPS`
- the agent prompt in `agents.py`
- `claims.py`: the "sent" correction now says a trusted-list email waits for Undo and is sent later, not in this run
- the Agent Console op hint (`static/agent-console.js`)

### `core.py`
- New `trusted-send` worker, included in `workers()` so shutdown stops it.
- `start()` calls `recover()`.
- `_trusted_sends()` runs each tick. It only reads the DB (`pending`, r4), then submits `release_due(clock=self.wall, cancelled=w.stopping)`.
- Pause does NOT skip the pass. A row skipped while paused would send after Resume, long past its Undo window, so the pass refuses every held row, due or not (`paused`), with no Gmail call (r4 sweep).

### `backup_state.safe_database` (M4)
- `held` becomes `refused` and `sending` becomes `uncertain`, both with why `restored_backup`.
- Final bodies are blanked.
- All three freedom switches are turned OFF; the trusted list is kept.

### Dashboard
- GET and POST `/api/freedoms` (`server.py`, `runtime.freedoms`).
  - The view is `freedoms.view` plus `held`: `trusted_send.recent`, with an 80-character preview and no body.
  - The actions take exact shapes: `set_switch`, `set_trusted`, `undo`. `actor = self.ACTOR` and `step_up = self.step_up` (raises need "fresh").
- The route is in POST_ROUTES and GUI_ROUTES.
- `phone_policy.FREE_ACTIONS`: only switch off (`on is False`), remove (`add is False`) and undo are free. Everything else is step-up.
- `control-center.js`: a nested "New freedoms" fold.
  - the three switches, each with its freedoms.WHAT sentence from the server, Turn on / Turn off
  - the trusted list, with Add / Remove
  - held and recent emails, with Undo
  - It uses only `UI.btn`, `UI.field` and `UI.input` and the existing `fold`, `settings-card` and `calls-table` classes. There is no innerHTML.

### Inventory (L11)
- `40_TESTS/test_outbound_inventory.MailSendPaths` (new) lists each Gmail send method and the only modules allowed to call it.
- `test_v1136_autosend.SourceScan` expects the third `send_draft` caller.
- `10_DOCS/OUTBOUND_INVENTORY.md` gets a change-log line.
- `ALLOWED` is unchanged: there is no new network or process site.

`registry.json` was re-pinned (`30_SCRIPTS/repin_services.py --write`).

## Files touched
- **20_SRC/jarvis_engine:** trusted_send.py (new), gmail_workflows.py, permissions.py, autonomy.py, agent_tools.py, agents.py, db.py (GMAIL_OPS and comment only; migration 53 is the base branch's), grants.py, memory_facts.py, task_record.py, claims.py, core.py, backup_state.py, registry.json; r4-r7: control.py, freedoms.py, alerts.py, agent_management.py, gmail_oauth.py, accounts.py, worker_config.py
- **20_SRC/jarvis_gui:** server.py, runtime.py, phone_policy.py, static/control-center.js, static/agent-console.js
- **40_TESTS:** test_v1142_trusted.py (new), test_v1142_withdraw_inventory.py (new, r7 L1), test_outbound_inventory.py, test_v1136_autosend.py
- **10_DOCS:** OUTBOUND_INVENTORY.md
- this handoff

## How to test
From inside `40_TESTS`, in PowerShell (the modules were chosen by grepping `40_TESTS` for every function this branch changed):
`Remove-Item Env:\ANTHROPIC_BASE_URL -ErrorAction SilentlyContinue; python -B -m unittest test_v1142_trusted test_v1142_withdraw_inventory test_v1142_window test_v1142_help test_outbound_inventory test_step2_gates test_autonomy test_v1141_phone test_private_access test_engine_db test_v1142_freedoms test_v1142_migration test_v1142_trash test_v1136_autosend test_agent_gmail test_v1120_s3 test_runtime_registry test_manager_release test_backup test_core_cleanup test_d159_rule_job test_v1134_claims test_v1134 test_v1138_memory_privacy test_v1138_r4fix test_v1138_r5fix test_v1137_mcp test_gui_runtime test_control_center_browser test_v1122_d118_send test_runtime_killswitch test_step4_e2e test_alerts_model test_alerts_policy test_engine_pause test_v1129_alerts test_acceptance test_agent_management test_agents test_alert_commands test_alerts_dispatch_bounds test_cited_research test_d159_chat_research test_d159_rule_runner test_dashboard_service test_digest test_gmail_production test_gui_ui_round test_heartbeat test_job_checkpoints test_job_recovery test_outbound_cap test_outbound_deadlines test_research test_research_desk test_runtime_actionlog test_runtime_core test_runtime_inherited test_runtime_policy test_runtime_scheduler test_runtime_selfcheck test_sphere_controls test_sphere_corrections test_sphere_grants test_step5_e2e test_tasks test_team_manager test_team_runtime test_v1120_r5 test_v1120_r6 test_v1120_s1 test_v1120_s2 test_v1120_s4 test_v1121_fixround test_v1122_d118_plan test_v1122_d118_resume test_v1122_fixround test_v1122_r2 test_v1123 test_v1126 test_v1129_research test_v1129b_runs_cap test_v1129c_private_research test_v1129d_private_fetch test_v1131_claude_brain test_v1135_subagent test_v1138_memory test_v1138_memory_fixes test_v1138_r3fix test_v1142_nocard test_worker_lifecycle test_worker_management test_account_boundaries`

## CONFIRMED (ran, saw)
- The command above, on commit 13a53c7 (after the f4d4554 merge): `Ran 1822 tests in 806.427s` / `OK (skipped=1)` (log `70_LOGS/v1142a_suite10.txt`).
- r4-r6 tests in `test_v1142_trusted`: class `Withdrawals` (switch off then on, address removed then re-added, Sending / Agents / Mail
  area off then on, gmail grant revoked then given, any gmail grant change, agent paused / all agents paused / paused by code / killed /
  archived, each then restored, task cancelled then un-cancelled, engine pause then Start again, single-node pause then resume, Gmail
  disconnect then reconnect: each refused at the withdrawal with its why, still refused after release_at, no Gmail call, body blanked;
  coarse (any withdrawal refuses all held rows); raising never withdraws; a failed change rolls back its withdrawal; the change and the
  withdrawal share one transaction); class `SecondLine` (switch, list and pause written straight to the DB are refused by the sweep before
  release_at and stay refused after restoring; Start again refuses rows a crash left held; release runs as `core`); class `Push`; class
  `PhoneFresh`; `Hold.test_any_needed_area_off`; `AgentOp.test_an_in_flight_run_cannot_hold_with_agents_off`; `CoreTick` (a held row runs
  the pass; a paused core refuses a not-yet-due row at once)
- r4 L2 push: through the real agent op, exactly one `trusted_held` alert (tried `hold=<id>`); the real alerts Dispatcher with fake
  channels sends ONE push, NO email, no address / subject / body in the payload, and the warn alert closes (no repeat: warn alerts never
  escalate); a push not yet sent (for example held back by quiet hours) is closed when the row ends, so it never goes out late.
  Hold checks and INSERT share one transaction (spy), and a refusal is still logged.
- Earlier (r3) coverage of `test_v1142_trusted`:
  - r3: the hold really waits (held at 0, 60, 119, 119.9 s; sent at 120 s); grant revoked, grant narrowed, agent killed, task
    cancelled (each refused with its why and no Gmail call); a grant revoked between the profile read and transaction 1 is caught
    inside transaction 1; a stored row with CR/LF in the subject is refused `bad_row`; folder text refuses the op; the held notice
    is read by no event rule, channel or digest
  - every hold refusal code
  - Undo before release stops the send; the phone may Undo; other actors are refused; an Undo racing the mark wins
  - the release re-checks: list removed, switch off, area off, paused, account address gone or changed, held from another account, late, secret, taint, message build failure, permission refusal, gmail_unavailable (no Gmail, service, profile)
  - two racing releasers make ONE Gmail call, with the process lock removed so the DB guard alone is tested
  - the process lock
  - a kill between commit and call stays `sending` through later passes, ends `uncertain` (`restart`) at the next start, and is never resent
  - `sending` is marked before the Gmail call (spy)
  - a send exception gives `uncertain` and is not resent
  - the triggers: rows start held, `sending` cannot become refused, content is fixed, and the body is blanked only once final
  - `safe_database`: held rows refused, sending rows uncertain, switches off, list kept
  - `ALWAYS_GATED` is unchanged; no cc or bcc
  - the agent op: grant, refusals, mail / web / MCP taint, child or delegated, memory run, per-run 3, the stored account
  - the held notice and its resolution
  - the real Core: release_at respected, pause refuses, start recovery
  - phone classes, plus `/api/freedoms` over the real phone server: Turn off, Remove and Undo are free; Turn on and Add get 403 `step_up_required` without the password and 200 with it
  - source scans: only `jarvis_gui/runtime.py` calls set_switch / set_trusted, and send_to_trusted, hold, release_due and recover each have one caller
  - the strings

## UNVERIFIED
- **No real Gmail send.** Everything runs on the fake transport (D149). It would be settled by one live send to a trusted address after install, which needs CJ's go-ahead because it is a real send.
- **The New freedoms fold has not been seen in a browser.** `test_control_center_browser` only runs the existing page script. The part F design review should look at it.

## Known limits
- A run with no task record is judged for taint at hold time only.
- A run that reads mail AFTER holding loses its held email. This is deliberately conservative.
- P-10 (export `trusted_hold` before a data-restoring rollback, L10) is release work and is not on this branch.
- Withdrawal routes not wrapped, by design: `agent_management` link removal (128) and lifecycle inactive cancel only QUEUED tasks (a hold
  comes from a running task); `agent_work` marks a task cancelled only after `task_cancel` already ran; `backup_state.safe_database`
  refuses held rows itself (M4). `pause.PauseSwitch.pause/kill/resume` have no caller outside tests; they are second line only.
- Quiet hours or live-production mode may hold the warn push back; if the row ends first, the push is closed and never sent.
- Notice wording: the notice tells CJ where Undo is (Settings, Control Center, New freedoms). The notification centre has no Undo button of its own.
