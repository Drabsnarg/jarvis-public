# Sphere round design (D45-D49)

**2026-10-30 clarification:** Current decisions and open defaults are maintained only in [RESUME](../RESUME.md). This design predates A109: current labels/palette/streaming/thinking/deadlines are described in the [A109 handoff](../50_HANDOFF/HANDOFF_20261029_a109.md). Its A109E fix has a scoped READY; that does not approve every Sphere section 7 default. The notify tool stores agent words in a card; external notifications use a fixed sentence, not those words.

Builder: Claude Code, 2026-10-29. Short and concrete; the decisions are in `OPENJARVIS_PARITY_MAP.md` D45-D49.

## 1. Views

One page, two layers:

- **The sphere** (`static/sphere.js`, three.js): fills the window behind everything. Jarvis at the centre. Five groups on a shell around it: AITOOLS (the projects), AI brain (and its model services), Prospecting manager (its workers), Core services (registry services and jobs), Agents (CJ's agents). A collapsed group is one node with its counts ("2 running / 1 paused"). Orbit (drag), zoom (wheel), click = focus (the camera eases to it), double-click = its overlay. Edit layout: drag a node on the camera-facing plane through its position, snapped to a 1-unit grid; each drop is saved; Reset layout.
- **The side tabs** (left rail): Jarvis Chat, Notifications, Board, Agents, Settings, Health. A tab opens a glass drawer over the sphere's left side; the sphere stays live beside it. The Board is the accessible fallback: every node and project as text.
- **Overlays**: one glass dialog in the middle (node overlay, agent console, confirm dialog), Esc or a click on the scrim closes it, focus is trapped while it is open and returned on close.

## 2. Components (`static/ui.css` + `static/ui.js`)

Theme tokens from the site (`theme.css`; only the two font tokens changed, to the vendored fonts in `fonts.css`) plus glass tokens (in `ui.css`: `--glass`, `--glass-border`, `--glow`, `--blur`). Components, each one CSS class and one small JS helper (no markup from strings anywhere):

| Component | Class | Helper |
|---|---|---|
| Glass panel | `.g-panel` | - |
| Tabs | `.g-tabs`, `.g-tab[aria-selected]` | `UI.tabs(container, items, onPick, selected)` (arrow keys) |
| Dropdown menu | `.g-menu` | `UI.menu(label, items)` (arrows, Esc) |
| Overlay dialog | `.g-dialog` | `UI.dialog({title, build})` (focus trap, Esc, scrim) |
| Confirm dialog | `.g-dialog.g-small` | `UI.confirm({title, text, ok, danger})` -> Promise |
| Toast | `.g-toast` | `UI.toast(text, isError)` |
| Chip | `.g-chip` | `UI.chip(text, kind)` |
| Status badge | `.g-badge.gs-<state>` | `UI.badge(state)` |
| Button | `.g-btn`, `.g-btn-primary`, `.g-btn-danger`, `.g-btn-ghost` | `UI.btn(label, cls, onClick)` |
| Field | `.g-field`, `.g-input`, `.g-select`, `.g-textarea` | `UI.field(label, input, hint)` |
| Copy-command box | `.g-cmd` | `UI.command(text)` (a Copy button) |

The `g-` prefix keeps them apart from the older `app.css` classes the Board and Notifications modules still use.

## 3. State mapping (one function each side)

`jarvis_gui/sphere.py visual_state(node)` and `static/sphere-core.js visualState(node)` (the same table, tested against each other with node.js):

| Visual | From |
|---|---|
| running | state running, on, mounted, ready |
| idle | idle, configured, scheduled, seen, green, backoff |
| off | stopped, off, not running, disabled, blocked, unknown |
| paused | paused, amber |
| failed | failed, red |
| unmounted | not_mounted, unmounted, missing |

A group's counts are the sum over its members' visual states. A collapsed group shows the worst state as its ring colour (failed > paused > running > idle > off > unmounted).

## 4. Labels and motion

- Labels are DOM chips projected each frame. `sphere-core.js placeLabels(boxes)` is greedy: highest priority first (focused, hovered, groups, failed, then the rest), a label that would overlap one already placed is hidden; a hidden label shows on hover or focus. Tested with node.
- Motion: one `requestAnimationFrame` loop that runs only while something moves (camera easing, a pulse, a glow) or while the page is visible and a node is running (the glow breathes). With `prefers-reduced-motion: reduce`: no breathing, no camera easing (it jumps), and an event highlights its edge for 1.2 s instead of a travelling dot.
- Edges pulse only from NEW `/api/runtime/events` rows (as D23), a dot travelling parent -> child or child -> parent per the row's edge.
- Budget: 80 nodes = 80 meshes sharing 6 materials and one geometry; edges are one `LineSegments`; the pixel ratio is capped at 2.

## 5. The agent console (overlay tabs)

| Tab | Shows | Writes (POST /api/agents action) |
|---|---|---|
| Overview | state, kill switch, current task, last 5 runs | `pause`, `kill`, `unkill` |
| Chat | a one-off question to this agent (queued as a task with `chat: true`) | `task_create` |
| Tasks | queue, history, create, run now, cancel | `task_create`, `task_run`, `task_cancel` |
| Goals | up to 10 goals, one line each | `edit {goals}` |
| Instructions | system prompt / persona | `edit {instructions, purpose}` |
| Knowledge | notes (name, size), add a note (pasted text, 24 KB), secret-scanned | `knowledge` |
| Tools & grants | the six grants with scope, rate cap, uses today, Give / Revoke | `grant`, `revoke` |
| Model | Auto/Local/Free/Claude, temperature 0-1, max tokens | `edit {model, temperature, caps.max_tokens}` |
| Training | examples, thumbs with notes, versions, rollback | `edit {examples}`, `feedback`, `rollback` |
| Schedule | on demand / every N minutes (15-1440) / daily at HH:MM | `edit {schedule}` |
| Limits | runs a day, AI budget (calls a day), data class, quiet hours (no runs) | `edit {caps, data_class, quiet}` |
| Activity | the agent's action-log rows | - |

The prospecting manager's overlay has the same frame with Overview, Tasks (its team work), Limits and Activity; its two workers are listed as sub-agents with their own state and pause.

## 6. Grants (D49): model and threat notes

- **Store**: table `agent_grant` (agent, tool, scope JSON, per_hour, per_day, given_by, given_ts, revoked_ts). One live grant per (agent, tool); a revoke sets `revoked_ts` (kept for history); re-giving is a new row.
- **Enforcement in one place**: `grants.use(ctx, agent, tool, args)` is the only way a tool runs. It checks, in order, and logs one action-log row either way (`run`, code `tool_ok` / `tool_refused`, detail `agent=..,tool=..,why=..`):
  1. the tool is in the catalog (else `not_grantable`; the six forbidden kinds have their own names so the refusal says which);
  2. the kill switch and every pause (global, Agents group, the agent);
  3. a live grant exists (read fresh from the DB at each use, so a revoke is immediate);
  4. the scope (folder, domain, recipient kind);
  5. the rate cap (uses in the last hour / day from `agent_tool_use`);
  6. then the tool itself, with its own caps.
- **Tools** (`agent_tools.py`, imported only by `grants.py`):
  - `read_folders`: list or read a file inside a granted folder. The real path is resolved and must stay inside the folder; links and junctions are refused; 256 KB per read; text only. On the AITOOLS drive the read goes through `jarvis_gui.guard` (label check, project containment, no links). Nothing writes.
  - `write_output`: one new file (`x` mode) in `agents\<name>\output\` through `dataroot`; secrets blanked.
  - `notify_cj`: one `agent_notice` alert to CJ's own channels (the alert router's recipients are fixed in config; the agent passes text only, 300 characters, secret-scanned); plus the grant's own cap (default 3 a day).
  - `create_task`: one to-do card for CJ; `create_approval`: one proposal card CJ accepts or declines (table `agent_card`, its own, so the Step 5 approval queue is untouched; only CJ can decide one, a DB trigger enforces it; deciding does nothing else).
  - `fetch_public_url`: GET, https only, host in the grant's allowlist (exact host or a `*.domain` entry), resolved once, every address must be public (`ipaddress.is_global`), connect to that address with SNI and certificate checks, no redirects followed (a redirect is returned as text), 512 KB and 20 s caps, inside `outbound.bounded` (D31). The transport is injected; the real one is wired only in `production.py`. Tests never fetch.
  - `use_ai`: the agent's model calls; without it a run is refused (`no_ai_grant`).
- **Threats considered**: prompt injection in fetched or read text (the model can only ask for granted tools, every request is checked again, and nothing ungranted can follow); DNS rebinding and SSRF (address checked after the lookup, the connection goes to that checked address); a revoke during a run (checked at every use); a runaway loop (at most 6 tool steps per run, rate caps per grant); secrets in output (scan and blank); path tricks (real-path containment, link refusal, name rules).
- **Kill switch**: `agent_kill:<name>` in engine_state. On: every run stops at its next check, the current answer is dropped, scheduled runs are skipped, and it stays on until CJ clears it.

## 7. Jarvis Chat

- Table `chat_message` (id, ts, role user|jarvis, text, state pending|done|refused, draft JSON, draft_state none|waiting|done|dismissed). CJ's message is written by the dashboard (`/api/chat send`); the core answers it on its own worker thread.
- The answer: the core runs every read-only internal tool first (`chat.TOOLS`: status, health, open alerts, approvals waiting, agents and their states; nothing writes) and gives their output to the model as facts (no tool loop: the chat cannot ask for anything else), then one `wrapper.call` on lane `chat` (sensitive: local first, then Claude, never free cloud), purpose `chat`. The model may end with one `DRAFT_AGENT {...}` or `DRAFT_TASK {...}` line; it is parsed, checked with the same rules as a real create, and shown as a card with one Confirm button. Confirm runs the real create as `cj_gui`.
- AI off (brain Off, local switch off with nothing else available, lane refused): the reply says so in one plain sentence and names the switch.
- Clear: deletes every chat row (logged).

## 8. API (all on 127.0.0.1; every POST needs the token, a loopback Host and Origin; every write is one action-log row)

| Method | Route | What |
|---|---|---|
| GET | `/api/runtime` | the graph, now with `sphere` (groups, visual states, counts, home positions) |
| GET | `/api/sphere/layout` | saved positions `{id: [x, y, z]}` and open groups |
| POST | `/api/sphere/layout` | `{node, x, y, z}`, `{group, open}`, `{reset: true}` |
| GET | `/api/agents/list` | agents with grants, tasks, schedule, kill state |
| GET | `/api/agents/detail?name=` | one agent: spec, tasks, history, activity, results, grants |
| POST | `/api/agents` | create, edit, knowledge, feedback, rollback, pause, kill, unkill, grant, revoke, task_create, task_run, task_cancel |
| GET | `/api/chat?after=` | chat rows |
| POST | `/api/chat` | `send`, `clear`, `confirm`, `dismiss` |
| POST | `/api/control` | `backup_now`, `test_alert`, `team` (on/off) |
| existing | `/api/runtime/pause`, `/resume`, `/api/alerts/*`, `/api/approvals/decide`, `/api/profile`, `/api/local`, `/api/brain`, `/api/memory/decide`, `/api/skills/decide`, `/api/training`, `/api/about` | unchanged |

Removed in PART 6: `/api/layout`, `/api/layout/positions` (replaced; their stored layout is migrated), `/holoscape.js`, `/holo.js`, `/network.js`'s view.

## 9. Test plan

- **Sphere logic** (node.js, skipped in setUp when node is absent so both modes count it): visual state table equals Python's; group counts; the worst-state ring; label placement never overlaps and keeps priority; snap; reduced motion turns breathing and easing off.
- **Layout API** through the real server: token, Host, Origin; 3D validation; group open/close; reset; damaged stored data dropped; migration of a 2D layout.
- **Grants**: every non-grantable action refused and logged; scopes (a folder outside, a `..` path, a link, a domain outside the list, a private address after lookup, a POST); rate caps; revoke takes effect on the next use within the same run; pause and kill switch stop a run mid-way (fake provider that flips them between steps); fetch is GET-only through `outbound.bounded`, injected transport only.
- **Agents**: tasks queue, run now, schedule due times (interval, daily, quiet hours), cancel; the core runs a queued task through a fake engine; the dashboard never calls a model.
- **Chat**: fake provider answers from facts; AI off message; drafts parsed, refused when invalid, confirmed once; clear; history.
- **Control**: backup_now and test_alert requests carried out by the core with fakes; team on/off; confirm wording present for the risky ones.
- **Static page checks**: same-origin only, no `innerHTML`/`eval`, the vendored files' SHA-256 equal `THIRD_PARTY.md`, rule 11 on visible text, tabs and overlays present, every write through `JarvisApi`.
- **Inventory gate**: the new fetch transport listed.
- **Full suite** in both modes; Edge headless screenshots of the demo.
