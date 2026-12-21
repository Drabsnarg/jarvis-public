# Autonomy Control Center: build plan

Written 2026-12-11 by the builder, before any code, because CJ asked for a careful plan first. Rules: CJ approved building the Control
Center with full phone control (2026-12-11). The looser rules in D166 are a PROPOSAL waiting for CJ; until he says yes,
v1.1.42 is not built and D155 stands. `ACC_POLICY.md` (the draft CJ called too tight) is superseded. Code read for this plan, at `9980654`: `permissions.py`, `grants.py`, `caps.py`,
`pause.py`, `control.py`, `agents.py`, `availability.py`, `self_send.py`, `send_cards.py`, `mail_rule_runner.py`, `chat.py`,
`private_access.py`. Labels: CONFIRMED (read in code), PLAN (to be built).

## 1. What CJ gets
One **Control** page in the dashboard, the same on the PC and the phone:
- **Areas** (mail, research, agents, AI use, sending, background jobs), each **Off / On** ("Ask me" comes later, see 3a), with one plain sentence on what On allows.
- **Stop everything** and **Start again**.
- **Limits**: AI calls a day per lane, agent runs a day, moves per mail pass. Each shows how much is used today.
- **History**: every change and refusal, newest first: who, when, from which device, old and new value.
- **Locked**: the four things that always ask, shown with no switch (spending, posting publicly, passwords and keys, Jarvis raising its own limits).

## 2. What exists already (CONFIRMED)
| Piece | Where | Use |
|---|---|---|
| One permission check that most actions go through (see 3a for the ones that do not) | `permissions.check()` | The area levels are added here |
| Stop switch that survives a restart, fails closed | `pause.py` (`running` / `paused` / `killed`) | Stop and Start again use it as is |
| Per-agent pause and kill | `agents.set_paused`, `set_killed` | Shown under the Agents area |
| Daily AI caps per lane, CJ can change | `caps.lane_cap`, `set_lane_cap` | Limits |
| CJ switches: mail rules, spam move, auto-send to me, morning brief | engine_state keys | Become the Mail and Sending areas |
| Action log with who and when | `actionlog.ActionLog` | History |
| Phone sign-in: one strong password, session cookie, Origin check | `private_access.py` | Today it allows only chat and two small settings (`REMOTE_POSTS`). Phone requests reach the engine as `cj_gui`, the same as the PC (`server.py:665`), so the engine cannot yet tell them apart |
| Hard lines in code | `permissions.ALWAYS_GATED`, `grants.NOT_GRANTABLE` | Never get a switch |

## 3a. Gaps found while planning (each is work in v1.1.40)
1. **Not everything goes through `permissions.check()`.** Callers found (grep, `9980654`): approvals, delegation, agent tools, the
   scheduler, the event loop, chat tools and confirms, Gmail spam moves, MCP, memory writes, pilot, Research Desk, own-address send,
   subscription lanes, GUI routes, the mail rule runner. NOT found for: the morning brief, the mail watch's notices, backups, the
   prospecting team, voice. First task: list every job that acts, map each to an area, and add a completeness test like the existing
   `PATH_ACTIONS` one, so a new job without an area fails the tests.
   **Checked 2026-12-11 (CONFIRMED by reading the code):** the morning brief only writes a dashboard notice (no mail, no
   web); watchlists go through `research_desk.guard` (path `watchlist`); the mail watch is an agent (agent tools); the
   project dispatcher goes through `approval`. Backups, digest, heartbeat and alert dispatch are kept outside the areas on
   purpose: they protect CJ and only tell CJ. The prospecting team has its own on/off switch. `gmail_triage.apply_agent`
   checks the spam move without a connection, but both of its callers (`agent_tools`, `grants`) check it with one first.
2. **Stop.** `pause.py` promises to block model calls. Agent runs (`agents.paused`), core nodes (`control.paused`) and the rule runner
   also read it. The jobs in item 1 without a check must be tested one by one: Stop, then nothing new from that job.
3. **Phone or PC.** The phone's requests must carry their own actor (`cj_phone` exists in the action log already) all the way to the
   engine, or neither "lower only from the phone" nor the History's device column can be true. Built in v1.1.40.
4. **"Ask me" is not designed.** `check()` decides; it makes no card, and runs that read mail are not allowed to make cards
   (`grants.MAIL_TAINT_ALLOWED`). So v1.1.40 ships **Off / On** only; "Ask me" gets its own design after.
5. **A trusted-list send must not be a setting that opens the "send" hard line.** It is built like the own-address send (D153): a
   narrow action of its own with its own checks, and `ALWAYS_GATED` stays as it is.

## 3. Releases (each: tests, a full audit of at most two rounds (D166), then install)
**v1.1.40: the Control page, turn-down only.** No new power for Jarvis.
- New `autonomy.py`: the area levels in ONE engine_state key; missing or damaged = today's behaviour (no area loosens by a bad read).
- `permissions.check()` asks `autonomy.level(area)` first: Off refuses. The jobs from 3a item 1 get the same call. Every
  existing switch keeps working; an area can only take away.
- Stop and Start again from the page (Start again only for CJ). Limits can only be lowered here in this release.
- `/api/autonomy`: from the phone, a change that LOWERS something is allowed (added to `REMOTE_POSTS`, the server checks it only lowers).
- Tests: every path in `PATH_ACTIONS` is refused when its area is Off; flipping an area mid-run stops the next step;
  Stop during each kind of job; damaged settings; an agent, chat tool, MCP tool or mail text cannot reach `/api/autonomy` or the key;
  no area touches `ALWAYS_GATED` / `NOT_GRANTABLE`; the history row is written for every change and refusal.

**v1.1.41: full control from the phone.**
- Every dashboard action works through the phone sign-in. Giving Jarvis MORE freedom (an area up, a limit up, Start again,
  a new grant) asks for the password again on that request ("step-up"); turning down never does.
- One sign-in per phone session; sessions end after a set time and on "sign out everywhere".
- Live check needs CJ: Tailscale on the phone and the private address turned on (CJ's one action, when this release is ready).
- Tests: a stolen session cookie without the password cannot raise anything; wrong password limits; Origin and token
  checks on every route; the PC-only actions (backup key, passwords) stay PC-only.

**v1.1.42: the new freedoms in D166, only if CJ approves them.**
- **Trusted list** (a narrow action of its own, see 3a item 5): CJ names people; Jarvis may email them without a click, with an undo delay (default 2 minutes, held,
  then sent). Anyone else still gets a send card. Never in a run that has just read outside mail or web text.
- **Trash alone:** Jarvis may move mail and its own output files to trash; emptying trash or deleting forever still asks.
- **No second card** for a mail rule or a new agent CJ asked for in chat; the card is replaced by a short "done, undo?" note.
  A rule or agent that came from mail or web text still needs CJ's click.
- Tests: off-list, cc and bcc refused; the undo really stops the send; tainted runs refused; trash is undoable; nothing reaches delete-forever.

**Later, its own plan:** running code in a throwaway copy of a project (the Project Execution Engine), and limits per project.

## 4. Threats and the proof each release must show
| Threat | Proof |
|---|---|
| An email or web page talks Jarvis into more freedom | No model, agent, MCP tool or mail text can reach the settings key or `/api/autonomy` (test every path) |
| The page says Off but something still runs | Every action reads the level when it acts; a test flips it mid-run |
| Stop misses a job, sub-agent or timer | Stop during each job kind: nothing new starts, no mail changes after it |
| A lost phone or a stolen cookie | Raising needs the password again; v1.1.40 refuses every remote raise |
| Damaged settings | Read as today's behaviour, never looser |
| An update or rollback loosens things | Upgrade keeps CJ's values; a rollback comes back paused (as now) |
| A hard line gets a switch | Test: no setting changes `ALWAYS_GATED` or `NOT_GRANTABLE` |
| The history lies | Every change writes a row: who, when, device, old, new. Refusals because an area is off are not logged per action (they would flood the log every tick); the page shows the area as Off |

## 5. Decisions the builder made (CJ can change any)
- Areas start at today's behaviour, so installing changes nothing.
- Undo delay for trusted sends: 2 minutes. Phone session: 12 hours.
- Each release is protected-file work, so each gets the full audit (D166).

## 6. Order of work for v1.1.40
0. The job list and completeness test (3a items 1 and 2), and the phone actor (item 3).
1. `autonomy.py` + tests (levels, storage, fail-safe). 2. Wire into `permissions.check()` + the path tests. 3. `/api/autonomy` + runtime +
the remote lower-only rule. 4. The page (Control tab) + browser test. 5. History view. 6. Full suite through `pc-preflight.ps1`, audit,
install with `10_DOCS/INSTALL_RUNBOOK.md`.

## 7. v1.1.41 detailed plan (written 2026-12-14 before code; builder's calls recorded as D168)
Code read at `bb3633a`: `private_access.py`, `server.py` (`POST_ROUTES`, `do_POST`), `autonomy.py`, `control.CJ_ACTORS`, `release_policy.PRIVATE_ACCESS` (True; the listener setting still ships OFF, so installing changes nothing until CJ turns it on at the PC).

**Gaps (CONFIRMED in code):** the phone may POST only five routes (`REMOTE_POSTS`); sessions last 1 hour; no "sign out everywhere"; `server.do_POST` checks `actor="cj_gui"` for every route, so the engine cannot tell phone from PC except on `/api/autonomy`.

**Design.**
1. **One table, three classes, per route and action** (new `jarvis_gui/phone_policy.py`): `free` (only lowers or is a display preference), `step_up` (everything that acts or gives Jarvis more), `pc_only`. The class is worked out by the server from the parsed, validated body, never from a client field. Unknown route, unknown action or malformed body = refused. A completeness test over `server.POST_ROUTES` fails when a route has no class.
   - `free`: chat send/cancel, sphere layout, system-monitor display settings, an autonomy area set to off, pause (Stop), alert acknowledge.
   - `pc_only`: `/api/private-access` (phone sign-in settings), `/api/provider-credentials` (keys), `/api/providers`, `/api/backup-center` (backup key), `/api/open-terminal`, `/api/connections` (account grants), `/api/mcp`, `/api/voice`, `/api/file-inbox`, and every `/api/gmail` action except `mail_rules_switch`, `watch_rules`, `scan_start`, `cancel_scan`. The code (`phone_policy.py`) is the list.
   - `step_up`: every other route, and inside the free routes every other action (chat confirms, autonomy on, resume).
2. **Step-up = the password on that request.** The phone page sends `step_up_password` in the JSON body; `server.do_POST` takes it out right after parsing and after the post-read recheck, before any runtime call or log, so no runtime function sees it. It is checked against the CURRENT settings revision. Wrong step-ups share the login limit (5 a minute) and 3 wrong ones end that session. No time window: each raise asks again.
3. **The engine is told it was the phone.** Admitted phone POSTs write an action-log row `phone_action` (actor `cj_phone`, route, action, step-up yes/no; never the body). `autonomy.set_level` takes `verified=`; the phone may turn an area on only with a verified step-up. `cj_phone` is NOT added to `control.CJ_ACTORS`.
4. **Sessions:** 12 hours (cookie Max-Age the same); at most 4 at once (unchanged); `/logout-all` ends every phone session (needs the app token, no step-up: it only takes away); saving private-access settings at the PC already ends them all (revision).
5. **Page:** the phone banner says what works; a small password dialog appears when the server answers `step_up_required`, then the request is sent once more. No password is stored.

**Tests (written first):** completeness over `POST_ROUTES`; each class with and without a password; a stolen cookie without the password raises nothing; wrong password limit and session end; password removed before the runtime; revision change voids the step-up; PC-only routes refused even with the password; logout-all; 12-hour expiry; the PC handler unchanged (no step-up asked at the PC); `set_level` refuses phone "on" without `verified`.

**Not in v1.1.41:** live phone proof needs CJ's Tailscale (one action for CJ after install; UNVERIFIED until then). For v1.1.42: "no second card for chat-asked rules or agents" must NOT apply to chat typed from the phone without a step-up.

## 8. v1.1.42 plan: the Jarvis-side looser rules CJ approved (D167), written 2026-12-14 before code; builder's calls = D169
Code read at `b6ed039`: `self_send.py` (the D153 pattern), `permissions.py` (`ALWAYS_GATED` stays `send`, `permanent_delete`, `spend_money`),
`agent_tools.py` (trash today = preview + card), `chat.py` (`_confirm_configuration`, agent/task drafts). Labels: CONFIRMED (read), PLAN.

**Every new freedom ships OFF** (installing changes nothing). Each has its own switch on the Control Center, CJ-only; from the phone, turning one
ON needs the password (v1.1.41 step-up). The `autonomy.view()` locked line "Sending to anyone but you without your click", the Sending area sentence
and the Control Center text are updated to say exactly what each switch allows.

### A. Trusted-list sends with undo (`trusted_send.py`, a narrow action like D153's `self_send`, NOT a hole in `ALWAYS_GATED "send"`)
- CJ's list: up to 25 exact addresses, CJ actors only (PC, or phone with the password); never from chat without a card, never from an agent, MCP or mail text.
  Editing the list is a raise: each change is logged (who, device, old, new).
- An agent op `send_to_trusted` (a grant CJ gives) may email ONE address on the list, To only (no cc, bcc, reply-to, display names, headers), plain text,
  size limits as `self_send`. Refused: in a run that read mail or web text (D105a taint, same rule as `self_send`), in child/delegated runs, when the
  Sending area is Off, when paused, when the switch is off, over a per-run limit (default 3), and through `memory_facts.outbound_refusal`.
- **Held, then sent:** the message is stored in a new table `trusted_hold` (migration 53: id, created, release_at, agent, task, to, subject, body,
  state held/undone/sending/sent/uncertain/refused) and shown on the dashboard with **Undo** for 2 minutes. A core job releases due rows: it
  re-checks the list, switch, area, pause, account and taint record at release time, marks `sending` in the same transaction before the Gmail call,
  and a crash after that mark is `uncertain`: reported, never retried (as D153). A restored database marks every `held`/`sending` row
  `refused` (`backup_state.safe_database`), so a restore never replays a send. Added to the outbound inventory tests.
### B. Trash alone (switch "Jarvis may move mail to Trash")
- With the switch on, an agent's `trash` op on ids read in this run (1-25 per call, existing caps) moves mail to Gmail Trash directly instead of
  making a card, journaled with Undo (untrash) like the other mail changes. Gmail deletes Trash after 30 days (Google's documented behaviour), so
  Undo is good for 30 days; the dashboard says so. Emptying Trash and delete-forever stay `ALWAYS_GATED` and unreachable. Mail Off or pause refuses.
- Jarvis's own output files: deferred (no file-trash path exists today; BACKLOG).
### C. No second card for a rule or agent CJ asks for in chat (switch "Skip the confirm card for what I ask in chat")
- Applies only when ALL hold: the message was typed by CJ at the PC, or on the phone WITH the password (the origin is stored on the chat message
  row server-side: `pc`, `phone`, `phone_verified`); the conversation has had NO mail, web or fetched text in it (judged per conversation, not per
  turn); and the agent gets no grant CJ did not type himself. Otherwise the card stays exactly as today.
- The cardless path runs THROUGH `chat._confirm_configuration` (no parallel path) and answers "Done. Undo?" (Undo removes the rule or archives
  the agent).
### D. Two v1.1.41 audit LOWs pulled in
- Only WRONG step-ups and sign-ins count toward the 5-a-minute limit (so CJ cannot lock himself out by using the phone).
- `/api/library` and `/api/local-context` become PC-only.

**Tests first**, per part: list edits only by CJ; every refusal code; the hold really waits and Undo really stops it; release-time re-checks;
crash mid-send = uncertain, not resent; restore never replays; no path reaches `ALWAYS_GATED`; trash is undoable and capped; phone chat without the
password and any conversation with fetched text keep the card; switches default off; the strings.
**Release:** full audit by a fresh Claude auditor (send, delete and permissions); migration 53, so P-10 is the data-restoring path again (write it
fresh, not from the v1.1.41 no-migration edits).
### E. Phone step-up lasts 10 minutes (CJ, project chat 2026-12-14 17:13 EST: "maybe the login last 10 mins for a risky action? I dont want to be repeatedly having to enter my log secure password"); builder's call = D170
- After a correct step-up password, THAT phone session (its session token, server-side) is elevated for 10 minutes from the password entry
  (fixed, not extended by use). Other sessions and a new sign-in are not elevated (WITHDRAWN by plan audit r2 L1: the window belongs to the session cookie; see the r1 revision M6).
- The window ends early on Sign out, Sign out everywhere, a change of the phone sign-in settings at the PC (revision), and the session's end.
- Still asks EVERY time, inside the window too (they give Jarvis itself more freedom, D166 "Jarvis raising its own limits" spirit): turning
  a Control Center area ON, turning any of the three new freedoms ON, and adding an address to the trusted list.
- The page shows "Password remembered for N more minutes" with a "Forget now" button (ends the window; takes away, so free).
- Wrong passwords keep the same limits (5 a minute shared; 3 wrong end the session). History rows say `step_up=window` when the window,
  not a fresh password, admitted the action.
- Tests: window admits a step-up action without the password for 10 minutes and not after; per-session only; ends on sign-out, sign-out-all,
  revision change, Forget now; the three "every time" actions still ask inside the window; rows say window.
### F. Cohesive menus and buttons, and a way to learn Jarvis (CJ, project chat 2026-12-14 17:15 EST: "Make sure we are keeping the design and functionality of menus and Buttons cohesive and not too confusing, also I'm going to need to learn how to use it somehow")
- **Consistency rule for every new control in this release:** reuse the existing UI helpers and classes (`UI.btn`, `UI.field`, the
  settings-card and fold patterns); one verb per action, the same word everywhere (Undo, Turn on, Turn off, Stop everything, Start again,
  Sign out, Sign out everywhere, Forget now); risky buttons look the same as other risky buttons; no new colours or button shapes.
- **Design review before the code audit:** a fresh reviewer walks the Control Center, Settings, the Gmail page's Undo and the phone page at
  PC and phone widths (screenshots from the existing Edge browser tests) and lists anything inconsistent or confusing; fixes go in this release.
- **Help page** (`Settings > Help`, also reachable from the phone): short plain-language guides, one per area, each "what it does, how to
  use it, how to undo it": Chat, Mail and mail rules, Agents, Research, the Control Center and Stop everything, the three new freedoms and the
  trusted list, phone access (sign-in, the 10-minute password, Sign out everywhere), backups. Static text shipped with the release, no AI
  call, no data. A test checks every guide names only controls that exist on the page.

### Plan revision after plan audit r1 (`60_AUDIT/AUDIT_20261214_v1142_plan_r1.md`, NOT READY, 6 MEDIUM): every finding adopted
- **M1 (C beyond D167):** cardless ONLY for `kind=="agent"` drafts and CJ's typed mail rules. Tasks and /research always keep the card.
  The agent's grants must be a subset of `agents.propose_setup`'s fixed outputs plus `use_ai`; anything else keeps the card.
- **M2 (phone origin):** cardless only when EVERY user message in the current chat conversation is `pc` or `phone_verified`; any `phone`
  or NULL row keeps the card. `phone_verified` = a FRESH password sent with that message (the 10-minute window never counts). `origin` is
  set only by the handler and cannot change after insert (migration 53 trigger).
- **M3 (account):** `trusted_hold.account` (fixed) stores the sending account; release requires stored == connected == the Gmail profile.
  Action `permissions.check("gmail", "trusted_send", recipients=<parsed back>, ...)` requires recipients == [to_addr] with to_addr on the list
  read at release; autonomy maps (`gmail`, `trusted_send`) to Sending.
- **M4 (restore):** `safe_database` turns all three freedom switches OFF (list kept), marks restored `held` rows `refused` and `sending` rows
  `uncertain` (migration 53's state rule: sending can only end sent or uncertain).
- **M5:** `/api/library` and `/api/local-context` now really PC-only (c15afcf, with a test).
- **M6 (window):** the 10-minute window admits only actions on items CJ is SHOWN: approving/declining cards and approvals (`/api/approvals/decide`,
  `/api/send` previewed cards, `/api/memory/decide`, `/api/skills/decide`, chat card confirms), Undo, Gmail scans, pausing and stopping.
  EVERYTHING else that is step-up asks a fresh password every time, including: areas or freedoms ON, trusted list add, agent creation and grants,
  Resume / Start again, `/api/control`, the mail-rules switch, auto-send, providers. The runtime gets `step_up = "fresh" | "window"`;
  `freedoms` and `autonomy` accept only "fresh". A fresh password restarts the 10 minutes. Stated plainly (Help page too): the window belongs to
  the session cookie, so whoever holds that phone's cookie in those 10 minutes can approve shown cards, including a previewed send card.
- **LOWs adopted:** L1 insert guard (migration 53: rows start `held`); L2 body blanked once final (trigger allows only that); L3 origin trigger;
  L4 a held row released more than 1 hour after `release_at` is refused (`late`); L5 undo free on the phone, exact-action classes for
  `/api/freedoms`; L6 a stored list over 25 fails closed, the address check rejects leading/trailing/double dots; L7 trash alone counts toward
  the change cap, skips Starred/Important, not in the spam sweep or child runs, refused in runs holding web or MCP text; L8 the touch list
  (`memory_facts.outbound_refusal`, `task_record`, `GMAIL_OPS`/`clean_scope`, the agent prompt, `claims.py`, Sending text, per-run count from the
  DB) goes to the builders; L9 the trusted-send taint check uses `memory_propose`'s fuller test; `read_folders` text is not outside text;
  L10 P-10 exports `trusted_hold` before a data-restoring rollback; L11 the inventory test is `40_TESTS/test_outbound_inventory.py`;
  L12 the design review (part F) is a fresh subagent, its HIGH/MEDIUM block the code audit; the Help page states the window and 30-day Trash limits.

### Plan revision after plan audit r2 (`60_AUDIT/AUDIT_20261214_v1142_plan_r2.md`, NOT READY, 3 MEDIUM): every finding adopted
- **R2-M1 (release steps):** transaction 1 = re-checks + `UPDATE trusted_hold SET state='sending' WHERE id=? AND state='held' AND release_at<=now`,
  rowcount must be 1, COMMIT before the Gmail call; transaction 2 records `sent` (with gmail_id) or `uncertain`. At core start every `sending` row
  becomes `uncertain` (why `restart`) and is never resent. One release job at a time (core job lock). Migration 53 now fixes `id`, lets `gmail_id`
  be set only on the move sending->sent, and checks at insert: release_at is a real time, to_addr is one plain address, account is one address.
  Tests: two racing releasers make one Gmail call; kill between commit and call ends `uncertain`; Undo racing a release.
- **R2-M2 (window vs chat confirm):** the phone class of `/api/chat` confirm comes from the STORED card kind (`chat.draft_kind`), never the body.
  Window may confirm: gmail_send, gmail_actions, mail_rescue, calendar_op, task, web_query, no_think. `agent`, `mail_rule` and unknown kinds need a
  fresh password. `/api/skills/decide` (enabling a skill) also needs a fresh password. Test: inside a window, agent and mail-rule confirms answer
  `step_up_required`.
- **R2-M3 (agent-written purposes):** while chat_no_card is on, a model-drafted agent keeps its card whenever any live agent was created by an agent
  (`agent_lifecycle.created_by` not a CJ actor). Test for it.
- **LOWs adopted:** stale "stolen cookie" sentence in part E withdrawn (the revision r1 M6 text governs); ONE function `chat.confirm_cardless(...)`
  re-checks every part C condition in the same transaction (reading taint directly, not via `_draft_refusal`), creates as actor `cj_gui` and logs
  `cardless=1` plus the origin; mail rules go through `_confirm_mail_rule`, agents through `_confirm_configuration`'s agent branch only;
  `send_to_trusted` refused outright in memory-marked runs like `send_to_me`; secret check on a trusted send's subject/body at hold and at release;
  insert bounds (done in migration 53); no `INSERT OR REPLACE` on chat_message (grep test); cardless grant set pinned by a named test and
  `send_to_trusted`, `trash` and Gmail change ops are never cardless; the "Done. Undo?" reply lists the tools given; engine-side fresh/window is
  enforced for freedoms and autonomy, the server list governs the rest (stated); trash alone also skips the spam path's protected classes
  (receipt, reply_needed, keep); a Jarvis notice ("Held for 2 minutes: email to <address>, Undo") appears when a send is held; P-10 and any
  restore export trusted_hold first; a `phone_verified` chat message needs the password with that message, and a wrong one counts toward the
  same limits.

### Plan revision after plan audit r3 (`60_AUDIT/AUDIT_20261214_v1142_plan_r3.md`, NOT READY, 1 MEDIUM): every finding adopted
- **R3-M1 (withdrawn authority):** release transaction 1 also requires a live `gmail` grant on that agent whose ops include `send_to_trusted`,
  the agent not stopped, killed or archived (`agents.stopped`), and, when `task_id` is set, the task not cancelled. Failure: row `refused`, why
  `grant_revoked` / `agent_stopped` / `task_cancelled`, no Gmail call. One test per case.
- **LOWs:** L1 a "hold really waits" test pins the 2 minutes, and at release the stored row's address, account and subject/body are re-checked
  (plain address, account matches, no CR/LF in subject, secret check); L2 `why` and `state_ts` fixed once final (migration 53 trigger, done);
  L3 the Gmail profile is read BEFORE the `BEGIN IMMEDIATE` release transaction; L4 a wrong password on a phone chat send is refused with nothing
  stored; L5 the held-send notice is a dashboard notice only, never an ntfy push (the third party's address stays off the push); L6 `chat.send`
  takes a required `origin` from the handler and writes it in the INSERT; L7 stated limit: taint is per run, so text saved to a folder by an
  earlier run is not outside text; `send_to_trusted` is refused in a run that read Jarvis output folders; L8 Undo of a cardless mail rule removes
  the rule only, the reply says what it already did and points to Gmail Review's Undo; L9 list edits log add/remove and the count (not old/new);
  L10 part E's and D170's three-item "every time" list is superseded by the r1 M6 / r2 M2 lists.

### Plan revision after plan audit r4 (`60_AUDIT/AUDIT_20261214_v1142_plan_r4.md`, NOT READY, 1 MEDIUM): every finding adopted
- **R4-M1 (a failed re-check is final):** EVERY failed release re-check moves the row to final `refused` with its own `why`: `paused`,
  `area_off`, `switch_off`, `not_on_list`, `account_changed`, `tainted`, `late`, `secret`, `grant_revoked`, `agent_stopped`, `task_cancelled`.
  A row is never left `held` for a later tick. While Jarvis is paused or stopped, the release job still runs a refusal-only pass (no Gmail call),
  and Start again refuses every due-or-held row before any release. Tests: pause then Start again; switch off then on; address removed then
  re-added: each ends `refused` with no Gmail call.
- **LOWs:** L1 the release runs as actor `core` (like `self_send`), so the Sending-area check applies; L2 the held notice also goes out as an ntfy
  push WITHOUT the address ("Jarvis is holding an email for 2 minutes; open Jarvis to Undo"), superseding r3 L5's dashboard-only; L3 migration 53
  requires a non-empty agent and an integer task_id (done); L4 stated limit: a forward clock jump shortens the Undo window (a large jump ends
  `late`); L5 `freedoms._who` accepts only `step_up="fresh"` from the phone, with a test that a window-admitted request cannot turn a switch on or
  add an address.

### Plan revision after plan audit r5 (`60_AUDIT/AUDIT_20261214_v1142_plan_r5.md`, NOT READY, 1 MEDIUM): every finding adopted
- **R5-M1 (a withdrawal reversed inside the hold):** builder's call, the simple coarse form: ONE function `trusted_send.withdraw(conn, why)` moves
  EVERY `held` row to `refused` with that why, and is called in the SAME transaction as each withdrawal: switch OFF (`switch_off`), address
  removed (`not_on_list`), Sending area set to anything but On (`area_off`), any change to that agent's gmail grant (`grant_revoked`), agent paused,
  killed or archived (`agent_stopped`), task cancelled (`task_cancelled`), engine pause / Stop everything (`paused`). Coarse on purpose: a hold
  lasts 2 minutes, so refusing all held rows on any withdrawal costs little and leaves nothing to reason about. Release-time re-checks stay as the
  second line. Tests: one per withdrawal, withdrawn AND restored before `release_at`, each ends `refused` with the right why and no Gmail call.
- **LOWs:** L1 the at-withdrawal refusal is the primary path; the refusal-only pass while paused and the Start-again sweep are backups (a crash
  between pause and Start again leaves nothing held); L2 each withdrawal route wraps the setting change and `withdraw` in one `BEGIN IMMEDIATE`.

### Plan revision after plan audit r6 (`60_AUDIT/AUDIT_20261214_v1142_plan_r6.md`, NOT READY, 1 MEDIUM): every finding adopted
- **R6-M1 (Agents area):** the hold AND the release require the Agents, Mail and Sending areas all On (why `area_off`); builder's call: Mail counts
  too, so any of the three areas turned off stops a held send. `autonomy.set_level` calls `withdraw('area_off')` in the same transaction whenever
  Agents, Mail or Sending is set to anything but On. A run already in flight cannot create a hold while any of the three is off. Tests: Agents
  Off while held ends refused, no Gmail call; Off then On before `release_at` still refused; an in-flight run cannot hold with Agents Off.
- **LOWs:** L1 `withdraw` is called INSIDE `control.pause`'s own `BEGIN IMMEDIATE`, for an engine pause and for a single-node pause alike;
  L2 routes that call `withdraw('agent_stopped')`: `agents.set_paused` (including the all-agents `"*"`), `pause_by_code` (spam breaker, runaway
  alarm), `set_killed`, and archive (once per archive); each opens a transaction around the change and the call; L3 disconnecting Gmail calls
  `withdraw('account_changed')`, so a reconnect inside the hold cannot let a held send pass.

### Plan audit r7: READY (`60_AUDIT/AUDIT_20261214_v1142_plan_r7.md`, 0 HIGH, 0 MEDIUM, full sweep of every withdrawal writer). LOWs adopted:
- L1 a writer-inventory test (`40_TESTS/test_v1142_withdraw_inventory.py`) fails when any writer of withdrawal state is neither a `withdraw`
  caller nor on a named exempt list (restore, migrations); L2 routes named by function: `agent_management.change_lifecycle` for any state but
  active (covers trash), and `worker_config.lifecycle_action`'s `pause:<node>` write is a trigger; L3 a failed Gmail profile read before release
  ends the row `refused` (`gmail_unavailable`), and `accounts.save` calls `withdraw('account_changed')`; L4 the Help page and Control Center say
  what stops a held send (switch, list, Agents/Mail/Sending, Stop everything, the agent's pause/kill/grant) and that "Auto-send to me" does not;
  L5 trash alone also requires the Agents area On per trash op.

## 9. v1.1.43: important-mail emails as a digest (CJ, project chat 2026-12-15 09:56 EST: "getting a single important mail email is kinda redundant. Maybe make it so it sends 8 or 10 important mails at once or something"); builder's calls = D171
- Today `self_send.notice_email` emails CJ's own address once per new inbox-watcher notice. Change: notices are queued and sent as ONE digest
  email to CJ's own address listing up to 10 (sender, subject, the rule label), code-written exactly as today, no mail text beyond those fields.
- Flush when 10 are queued, OR 60 minutes after the oldest queued notice (so nothing important waits longer than an hour), whichever comes first.
  Quiet hours hold the flush until they end, as notices do today.
- The tray / dashboard notice for each message stays immediate and unchanged; only the email is batched.
- Same switch ("Auto-send to me"), same own-address-only rule, same per-run and daily send limits (a digest counts as one send). Pause, Stop
  everything, the Sending area off, or the switch off drops the queued email (the dashboard notices remain); nothing is sent later "in a burst".
- The queue lives in the DB (survives a restart), never holds a recipient, and an item is dropped if the queue holds it more than 24 hours.
- Settings > Gmail gains "Important-mail email: Every message / Digest (up to 10, at most an hour)", default Digest. Help page line added.
- Tests: 10 notices make one email; 3 notices flush after 60 minutes; quiet hours hold; pause/switch off drops; restart keeps the queue; the
  digest goes only to CJ's own address; one send counted.
- Sequencing: v1.1.42's plan is already audited READY and mid-build, so this is the next release, v1.1.43, with its own plan audit then code audit.
