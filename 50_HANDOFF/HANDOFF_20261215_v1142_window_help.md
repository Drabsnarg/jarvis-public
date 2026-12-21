# HANDOFF 2026-12-15: v1.1.42 parts E (10-minute phone password window, D170) and F (Help page, shared words, D169)

Branch `feat/v1142-window` (from `93e6b7c`). Plan: `10_DOCS/ACC_PLAN.md` section 8 parts E and F, as revised by plan
audits r1 M6 / L5 / L12, r2 M2, r3 L4 / L10, r4 L5, r7 L4 (the revisions govern where they differ from the part text).

## What changed and why

### E1: the window (`20_SRC/jarvis_gui/private_access.py`)
- `Sessions` rows gain a 4th field, the window end. A correct FRESH password in `step_up()` sets it to now + 600 s
  (`WINDOW_SECONDS`), fixed from entry; use never extends it; a new fresh password restarts it.
- `window_left(token, cfg)` goes through the same pruning as `authorized()`, so sign out (`/logout` pops the token),
  sign out everywhere (`/logout-all` clears all), a settings revision change and the session's own end all end it.
- `forget(token)` and the new PrivateHandler-only `POST /forget` ("Forget now", free, needs session + app token,
  logged `phone_forget_now`). `GET /private-window` returns `{"seconds_left": n}` (session + app token).
- A new sign-in is never elevated (the window belongs to the session cookie).
- Handler: `step_up` = `None` / `"fresh"` / `"window"`; `stepped_up` kept for compatibility (= `step_up is not None`).
  History rows: `step_up=yes|window|no` (`yes` = fresh, kept for the existing browser test pin).

### E2: what the window admits (`20_SRC/jarvis_gui/phone_policy.py`)
- `classify()` unchanged in shape. New default-deny `window_admits(path, body, card_kind)` with exact per-action rules:
  `/api/approvals/decide` (decision approve/reject), `/api/memory/decide` (memory.DECISIONS), `/api/send` confirm/reject
  only, `/api/gmail` scan_start/cancel_scan, `/api/calendar` undo, `/api/agents` pause(paused true)/kill(on true)/
  task_cancel, `/api/chat` dismiss and confirm whose STORED kind (`chat.draft_kind`, read by the handler from the DB,
  never the body) is in `WINDOW_CHAT_KINDS` = gmail_send, gmail_actions, mail_rescue, calendar_op, task, web_query,
  no_think.
- Everything else that is STEP_UP needs a fresh password, answered `403 {step_up_required: true, fresh: true}`:
  agent / mail_rule / unknown / missing card kinds, `/api/skills/decide`, areas ON, `/api/control`, resume (Start
  again), mail-rules switch, watch rules, auto-send settings, agent create/edit/grant/management/resume, chat clear,
  memory write, automations, calendar confirm, and any route not listed (incl. a future `/api/freedoms`).
- A password sent is always checked, inside a window too (a wrong one refuses, same limits).
- Undo is FREE from the phone (r1 L5): chat `undo`, Gmail `undo`, `undo_messages`, `undo_run` (these Gmail actions were
  added to `PHONE_ACTIONS` too; they were PC-only before), and Gmail `cancel_scan`. `/api/gmail` is therefore now in
  `FREE_ROUTES` / `REMOTE_POSTS`; `test_d159_rule_job` was updated to pin that the rule switch is still neither free
  nor window.
- `server.py`: autonomy gets `step_up=self.step_up`; resume requires `step_up == "fresh"`; chat origin
  `phone_verified` only when `step_up == "fresh"` (the window never mints it, r1 M2).

### E3: engine (`freedoms.py`, `autonomy.py`, `runtime.autonomy`)
- `freedoms._who(actor, step_up)`, `set_switch(..., step_up=None)`, `set_trusted(..., step_up=None)`,
  `autonomy.set_level(..., step_up=None)`, `runtime.autonomy(body, actor, step_up=None)`: the phone raises only with
  `step_up == "fresh"`; CJ PC actors unchanged; taking away stays free. The `verified=` keyword is gone (a caller still
  passing it gets a TypeError: fails closed).

### E4: phone page (`SESSION_SCRIPT`)
- Banner: "Password remembered for N more minutes" (polls `/private-window` every 30 s and after each POST),
  **Forget now** (hidden when no window), **Send my next chat message with my password** (one-shot: the next
  `/api/chat` send asks for the password and sends it with that message, so `phone_verified` is reachable),
  **Help**, **Sign out**, **Sign out everywhere**. Buttons use `window.UI.btn`. The dialog says the 10-minute rule
  and, for fresh-only refusals, "this one always asks". The password is never stored by the page.

### F1/F2
- `static/help.js` + `index.html` fold `set-help` (Settings > Help, settings-card + fold pattern) + `STATIC_ROUTES`.
  Eight guides: Chat; Mail and mail rules; Agents; Research; Control Center and Stop everything; the three new freedoms
  and the trusted list (what stops a held send, and that Auto-send to me does not); Phone access (sign-in, the
  10-minute window and its real risk, Forget now, Sign out everywhere); Backups. Trash Undo for 30 days is stated.
  Static text, textContent only, no fetch.
- `settings.js`: "Sign out private session" renamed "Sign out" (one word per action).

## Files touched
- `20_SRC/jarvis_gui/private_access.py`, `phone_policy.py`, `server.py`, `runtime.py` (autonomy signature, one
  docstring), `static/help.js` (new), `static/index.html`, `static/settings.js`
- `20_SRC/jarvis_engine/freedoms.py`, `autonomy.py`, `registry.json` (repin)
- `40_TESTS/test_v1142_window.py` (new), `test_v1142_help.py` (new), `test_v1141_phone.py`, `test_v1142_freedoms.py`,
  `test_v1142_nocard.py`, `test_d159_rule_job.py`

## How to test
From inside `40_TESTS`, with `ANTHROPIC_BASE_URL` removed in the same command:
1. `env -u ANTHROPIC_BASE_URL python -m unittest test_v1142_window test_v1142_help test_v1141_phone test_private_access test_private_activation test_private_access_read_budget test_v1142_nocard test_v1142_freedoms test_autonomy`
   -> Ran 158 tests, OK (2026-12-15, at the final commit's code).
2. Tests that pin what changed (script list, folds, /api/gmail, Edge pages):
   `env -u ANTHROPIC_BASE_URL python -m unittest test_d159_rule_job test_gui_v02 test_gui_ui_round test_control_center_browser test_research_desk_browser test_v1128_centerpiece_browser test_v1138_memory_gui test_gmail_review_browser test_v1128_overlays_browser test_v1134_drawer_link_browser test_private_access_browser`
   -> Ran 117 tests, OK.
`python -I -B 30_SCRIPTS/repin_services.py` (from the clone root) -> "every service pin is current".

## CONFIRMED (ran and saw)
- Both commands above: 158 + 117 tests OK, including the Edge browser tests of the phone page (sign-in, step-up,
  logout) and the Control Center.
- Window: admits shown items for 600 s and not at 600 s; fixed, not extended by use; fresh restarts; per session; ends
  on Forget now, sign out, sign out everywhere, revision change, session end; wrong password inside the window refused.
- Every listed fresh-only action answers `step_up_required` + `fresh: true` inside the window and logs nothing.
- Stored kind governs chat confirms (a body `kind` is ignored; a string id reads no kind -> fresh).
- A window-admitted `/api/autonomy` (simulated server-list mistake) is still refused by the engine.
- Chat send inside the window stores origin `phone`; with the password `phone_verified`.
- Help: every [bracketed] control in the guides exists as a quoted label in another shipped file or the phone banner;
  `node --check` parses help.js and the session script.

## UNVERIFIED
- In a real browser: Forget now, the "Send my next chat message with my password" one-shot, the remembered-minutes
  line and Help opening from the phone banner (the Edge tests that ran do not click these). Settle: extend
  `test_private_access_browser`'s probe to click them, or open the phone page and Settings > Help at phone width.
- The freedoms guide describes the three Control Center switches and the trusted list, whose UI is built by the
  concurrent trusted-send builder and is NOT on this branch; it only brackets controls that exist here ([Turn on],
  [Turn off], [Stop everything], [Save auto-send]). Re-run `test_v1142_help` after the merge and re-read that guide
  against the real switch labels. The Backups line "a restore never sends a held email again" is plan r1 M4 (other
  builder's code).
- Live Tailscale phone use (as for v1.1.41).

## Decisions (builder's calls under D170/D169)
- Window rules are exact per action, default deny; agent pause/kill only in the taking-away direction; chat dismiss,
  calendar undo and agent task_cancel are window (declining / stopping shown items), not free.
- Gmail cancel_scan made free (only stops); scan_start is window.
- WIDENS D168: Gmail `undo`, `undo_messages`, `undo_run` were PC-only from the phone; they are now FREE (no password).
  They undo ANY journaled Gmail change (labels, archive, Trash), not only Trash; each only puts mail back as it was.
- `/api/freedoms` has no phone_policy entry on this branch (the route does not exist here; FREE_ROUTES must be a
  subset of POST_ROUTES). After the merge it is fresh-only by default deny; the merger must add exact FREE entries for
  switch OFF, address remove and held-send Undo (r1 L5), and must NOT add it to WINDOW_ACTIONS.
- A wrong password inside an open window does not end the window (only the session-ending third wrong one does).

## Known issues / limits
- Stated limit (r1 M6, on the Help page too): whoever holds the phone's session cookie during the 10 minutes can
  approve shown cards, including a previewed send card.
- The chat card kind is read in the handler and the engine re-reads the draft at confirm; a kind cannot change on an
  existing row in practice, but the two reads are separate transactions.
- Design review subagent (r1 L12) was not part of this build; still to do before the code audit. For it:
  `controls.js` and `palette.js` say "Pause everything" / "Resume everything" for the same action as the Control
  Center's "Stop everything" / "Start again" (two words for one action; not renamed here).
- Merge: `freedoms.set_switch/set_trusted` and `autonomy.set_level` signatures changed (`verified` -> `step_up`); the
  trusted-send builder's callers and the `withdraw` additions in `set_level` will need a small merge.
