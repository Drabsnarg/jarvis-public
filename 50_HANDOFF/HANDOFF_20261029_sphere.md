# Handoff: the sphere round (D45-D49): one 3D sphere, control from Jarvis, the agent console, standing grants, Jarvis Chat

Date: 2026-10-29 (daytime run). Builder: Claude Code. Auditor: Codex. Range for the audit: **691be35..HEAD**
(A108-01 + the overnight UI round + this run). No tag created or moved. v1.0.3 stays deployed and running,
untouched (read-only checks only, section 6).

## 0. Plain summary

The dashboard is rebuilt around one 3D sphere, in your site's colours and fonts, with dark glass panels and soft
glows. Jarvis glows in the middle; your projects (AITOOLS), the AI brain, the prospecting manager, Jarvis's core
services and your agents sit around it as five groups. A closed group shows how its parts are doing ("2 failed / 10
paused / 3 idle"). Drag to turn it, scroll to zoom, click a part to fly to it (a group opens or closes), double-click
for its panel. "Edit layout" lets you drag parts in 3D; each drop is saved. Running parts glow and breathe, paused
ones are amber, failed ones red, off ones dim, "not mounted" is a dashed hollow ring, and a line lights only when
Jarvis really does something, with a dot showing which way. Labels never overlap (a hidden one shows when you point
at it), and with "reduce motion" switched on in Windows nothing moves.

On the left are six tabs:
- **Jarvis Chat** answers from Jarvis's own data (health, alerts, approvals, agents). It uses local AI first and
  never the free online services. While AI is off it says so plainly. It can draft an agent or a task that you confirm
  with one click, and its history is kept until you clear it.
- **Notifications** and **Board**: the Board lists everything on the sphere as text.
- **Agents**: make one, or open its console.
- **Settings** has: the AI brain, profiles, backups with "Back up now", alerts and quiet hours with "Send a test
  alert", and the scripts you run yourself, each with a Copy button.
- **Health**.

The top bar's "Jarvis" menu pauses or resumes everything. Risky clicks always ask first.

Each agent opens as a full console with twelve tabs: Overview (with a kill switch), Chat, Tasks (queue, run now,
history), Goals, Instructions, Knowledge, Tools & grants, Model (which AI, temperature, length), Training (examples,
thumbs, versions with roll back), Schedule (on demand, every N minutes, daily at a time), Limits (runs and AI calls a
day, private or public, quiet hours) and Activity. Jarvis's core now runs agents' tasks and schedules itself.

You can pre-approve tools per agent ("grants"):
- reading folders you pick (on the AITOOLS drive only a project's notes, read-only);
- writing its own files inside Jarvis;
- notifying you;
- making to-dos and proposals for you;
- reading public web pages from sites you list;
- using AI.

Each grant has a limit per hour and per day, every use is logged, a revoke works at the very next step, and pause or
the kill switch stops an agent mid-task and keeps nothing. Sending to anyone else, deleting files, spending money,
posting, running code and reading passwords can never be granted.

Nothing on your PC was installed or changed; v1.0.3 runs as before. Everything is in this repo for Codex to audit.

**Screenshots** (made-up demo data, headless Edge on 127.0.0.1, `70_LOGS/sphere_screens/`):
`01_sphere_collapsed`, `02_sphere_expanded`, `03_edit_layout`, `04_agent_overview`, `05_agent_tasks`,
`06_agent_grants`, `07_agent_schedule`, `08_prospecting_manager`, `09_jarvis_chat`, `10_settings`, `11_agents_tab`,
`12_health`, `13_node_overlay_brain`, `14_light_sphere`, `15_light_agent_console`, `16_light_chat`.

**Your move:** send Codex to audit (section 9). On a plain READY, section 8.

## 1. Parts and commits

| Part | Commit | What |
|---|---|---|
| 0 | 049ff0a | D45-D49 in the parity map; `10_DOCS/SPHERE_DESIGN.md` |
| 1 | 45628ab | three.js r170 and the site's OFL fonts vendored (`10_DOCS/THIRD_PARTY.md`, SHA-256 each, `.gitattributes` keeps them byte for byte); glass tokens and the component library (`ui.css`, `ui.js`); `font-src 'self'` |
| 2 | a262c68 | the sphere: `jarvis_gui/sphere.py` (states, groups, homes, layout rules, 2D migration), `/api/sphere/layout`, `sphere-core.js`, `sphere.js`, `sphere.css` |
| 3 | 5f37a21 | six side tabs, `controls.js` (node overlay, Jarvis menu, Board list, Health, Settings), `/api/control` + `jarvis_engine/page_requests.py` (back up now and test alert carried out by the core; team switch) |
| 4 | 2083628 | grants and the agent console: migration 13, `grants.py`, `agent_tools.py`, `public_fetch.py`, `agent_work.py`, `agents.py` (goals, temperature, schedules, quiet hours, AI budget, kill switch, tasks, the tool-using run), `agent-console.js` |
| 5 | 4f25662 | Jarvis Chat: `chat.py`, `/api/chat`, `chat.js` |
| fix | fc843e7, 205d52d | `test_a107_wording` picks migrations by number (see 3.2); 205d52d restores four files fc843e7 removed by mistake |
| 6 | 4df6101 | the old holoscape / holosphere / network list removed; 2D layout migrated |
| 7 | 9f18fe6 (+ the commit that fills in these counts) | verification, screenshots, handoff, RESUME |

## 2. What was built, briefly (design: `10_DOCS/SPHERE_DESIGN.md`)

- **Sphere (D45).** The server builds the display tree (`sphere.build`). It works out each node's legend state, its
  display parent, its home position, and each group's counts and worst state. The browser draws it with three.js.
  Only its instant logic (what a closed group hides, label placement, snap, which line an event lights, motion
  rules) is in `sphere-core.js`, which node.js tests.
  Layout: `{node,x,y,z}` whole units within ±60, `{group,open}`, `{reset:true}`; token, Host, Origin; one log row
  each; damaged stored data dropped. A saved D42 layout is shown migrated and is removed on the first sphere write.
- **Control (D47).** Pause/resume of everything or one part ("Stop/Start" = the engine's per-service pause/resume),
  approvals, back up now, test alert, AI brain, profiles, quiet hours and live-work mode, the team switch, agents.
  Back up now and the test alert are CJ's durable requests (`page_requests.py`); the core carries them out once,
  never while paused. Restore, deploy, rollback and install are shown as commands to copy.
- **Grants (D49).** `grants.use` is the one enforcement point. It checks, in order: the catalog (the six forbidden
  kinds refused by name), the kill switch and every pause, a live grant read fresh from the DB, the hourly and daily
  caps, then the tool's own scope. Each use is one `agent_tool_use` row and one action-log row.
  The DB itself allows only the seven tools and CJ as granter.
  - `read_folders` on the AITOOLS drive (found by its volume label) goes only through `jarvis_gui/guard.py`. It fails
    closed when no label reader is wired. Elsewhere: real-path containment, no link or junction anywhere on the
    path, 256 KB, text.
  - `write_output` writes new files only, in the agent's own output folder, with secrets blanked.
  - `notify_cj` raises one INFO `agent_notice` with a fixed sentence; the agent's text stays in a card.
  - Cards (to-dos, proposals) are decided only by CJ, enforced by a DB trigger.
  - `fetch_public_url`: https GET only, the host on the grant's list (IP literals refused), through `ctx.fetch`.
    The real `public_fetch.transport` checks every resolved address is public before connecting, connects to that
    checked address, follows no redirects, reads at most 512 KB, and runs inside the D31 pool (20 s; DNS 5 s).
  - An agent run needs `use_ai`. It allows at most 6 tool steps, re-checks pause, the kill switch and the grants at
    each step, and drops the answer if stopped while the model answers.
- **Agents (D48).** Tasks are queued from the console or a chat draft and run by the core on its own worker, CJ's
  "run now" first. Schedules (every 15-1440 min, or daily at HH:MM) are queued when due, never while the agent is
  killed or paused or during its quiet hours (quiet hours hold every run but "run now"). A task left running by an
  earlier core is marked interrupted. The prospecting manager opens in the same frame with its workers as
  sub-agents; grants don't apply to it.
- **Chat (D48).** The core gathers Jarvis's facts with read-only internal tools, then makes one wrapper call on the
  private `chat` lane. A drafted agent (name, purpose and instructions only) or task is checked like a real create,
  and confirm is CJ's one click.
- **Shipped config (D48 reading).** The `chat`, `agents` and `agents_public` lanes are ON with a cloud cap of 0, so
  only local AI (still off as shipped) can answer. Every other lane is unchanged.

## 3. Verification

### 3.1 Full suites (`run-test-suite.ps1`)

| Run | At | Result | Log |
|---|---|---|---|
| PART 0 | 049ff0a | Ran 1061, OK (skipped=17) | `70_LOGS/sphere_part0_nonlive.txt` |
| PART 2 (covers 1) | a262c68 | Ran 1088, OK (skipped=17) | `sphere_part2_nonlive.txt` |
| PART 3 | 5f37a21 | Ran 1098, OK (skipped=17) | `sphere_part3_nonlive.txt` |
| PART 4 | 2083628 | Ran 1116, **FAILED (failures=2)**, see 3.2 | `sphere_part4_nonlive.txt` |
| PART 5 + fix | 205d52d | Ran 1126, OK (skipped=17) | `sphere_part5_nonlive.txt` |
| PART 6 | 4df6101 | Ran 1114, OK (skipped=17) | `sphere_part6_nonlive.txt` |
| **Final, non-live** (`-CopyName .staging-v1.0.5`) | 9f18fe6 | Ran 1114, OK (skipped=17), EXIT CODE 0 (second run; the first is 3.2b) | `70_LOGS/sphere_nonlive.txt` |
| **Final, live** (`-Live`) | 9f18fe6 | Ran 1114, OK (skipped=7), EXIT CODE 0 | `70_LOGS/sphere_live.txt` |

The PowerShell test scripts run inside the suite in both powershell.exe and pwsh.exe.

### 3.2 The one failure on the way, and the two commits that carry it

PART 4's full run failed 2 tests in `test_a107_wording.Migration12`. They assumed migration 12 was the last one and
the schema exactly 12; migration 13 (PART 4) broke that assumption. No code was wrong. **2083628 and 4f25662 each
fail those 2 tests**. fc843e7 fixed the test (it picks migrations by number), but it also took in four file
deletions staged for PART 6, so it is broken on its own too. 205d52d restores them. I did not rewrite the history
(CLAUDE.md); every commit from 205d52d on passes its full run (table above). Neither 2083628, 4f25662 nor fc843e7
should be tagged.

### 3.2b One error in the first final non-live run (not hidden)

The first final non-live run at 9f18fe6 (`70_LOGS/sphere_nonlive_run1_failed.txt`) had 1 error in 1114:
`test_dashboard_service.InProcess.test_healthz_and_the_beat_then_a_clean_stop`, where `DataRootRefused: redirected:
jarvis.db-wal resolves elsewhere` was raised while the test opened the database.

- **HYPOTHESIS:** this is the known database-sidecar race (audit R7-1, accepted risk D27). The WAL file appeared or
  went between the guard's two looks while the dashboard service process was using the same database.
- Why I think so:
  - the same test passed in all seven earlier full runs today;
  - it passed 6 of 6 times run on its own right after;
  - the new agent and chat workers open their database connection only when given work.
- Nothing was changed for it. The second final run is the one in the table.
- **Settle:** watch for it in Codex's runs. If it recurs, the test could retry its own database open once.

### 3.3 Found and fixed by the new tests during the run

- "configured" contained "red", so a configured agent showed as failed. The old holoscape had the same pattern.
  Fixed in `sphere.visual_state`.
- An IP literal (`10.0.0.1`) was accepted as a site in a fetch grant; now refused.
- A drafted agent with extra fields (for example `"tools"`) was accepted with the extras dropped; now the whole
  draft is refused.
- The GUI-import gate in `test_step2_gates` looked only at the first line of each file, so it would have missed an
  indented import. It now scans every line and allows exactly one import (section 5, item 4).

## 4. CONFIRMED vs UNVERIFIED

CONFIRMED (ran it, saw it):
- every test named here, the full suites in the table, and node.js parsing every new script;
- the sphere, overlays, consoles, chat and both themes rendering in headless Edge with software WebGL on the demo
  (screenshots);
- three.js and font hashes equal to `THIRD_PARTY.md`, served byte for byte with `font-src 'self'`;
- `fetch_public_url` uses only the injected fake in tests; the real transport was never called;
- no model call left this PC (the demo and the tests use fake local answers);
- v1.0.3 untouched (section 6).

UNVERIFIED (and what settles each):
- **60 fps with 80 nodes on this PC's graphics card.** The stills are software-rendered, so their speed means
  nothing. The page measures its own frame time.
  - Settle: in real Edge, open every group and look at Health, "Sphere: N parts shown, X ms a frame".
  - Under 16 ms means 60 fps.
- **Real local AI answering chat and agents.** Settle: section 8 steps 5-6, then ask Jarvis Chat "How are you?".
- **A real public-page fetch** (the address check, TLS and the 512 KB cap against a real site). Settle: grant
  `fetch_public_url` for one site to a test agent and give it a task naming a page.
- **`notify_cj` reaching your phone** (the alert router path is the tested one). Settle: grant it to a test agent and
  ask it to notify you.
- **The AITOOLS read path with the real drive label** (tested on a fixture with the label reader faked). Settle: grant
  `read_folders` for `T:\010_AITOOLS\JARVIS-ENGINE` and ask for its RESUME.md.
- **Keyboard and screen-reader use** of the dialogs (focus trap, Esc, arrow keys are in code, not tried with a
  reader).
- Everything still open from the UI round (its handoff section 7).

## 5. Known issues and limits

1. Agents run from the command line (`jarvis agent run`) have no fetch or folder-reading tools wired (they fail
   closed as "not wired"); use the console's Run now.
2. Temperature goes to local and free-cloud AI; the Claude command line has no such setting and ignores it.
3. Migration 13 adds tables only, but v1.0.3 refuses a newer database. A rollback to v1.0.3 restores the pre-upgrade
   database backup (as with migration 12).
4. The engine imports one GUI module, `jarvis_gui/guard.py` (from `agent_tools.py`), because D49 says AITOOLS is read
   only through the existing guard. The gate allows exactly that line.
5. Chat answers from facts gathered before the call; it cannot ask for more (no tool loop).
6. Labels can sit under an open side tab; the sphere moves right while one is open.
7. The older modules (app.js, alerts.js...) still use same-origin paths; only the new modules use the configurable
   API base.
8. Project nodes still use the Board's colours (amber "needs a look" shows as paused).
9. Leftover throwaway demo folders (made-up data only) in `%TEMP%`, from demo restarts stopped by force:
   - `jx-demo-4ui_vvkf`, `jx-demo-cpuktiau`, `jx-demo-o641cf0f`, `jx-demo-ox44d0sd`, `jx-demo-w0js9so0`.
   - Claude Code's attempt to remove them was refused by its permission check. You may delete them.

## 6. Read-only checks of the live install (end of session)

Queries only (no write to `C:\Jarvis`, the task, Credential Manager or the certificate stores was made this session):
- `C:\Jarvis\current` -> `C:\Jarvis\releases\v1.0.3`;
- the JarvisEngine task is Running;
- the core is the same pid 40068, running since 2026-10-28 21:45:14 (before this session);
- no `C:\Jarvis\bin`, no `C:\Jarvis\source`, no Jarvis entry on the user PATH;
- releases: `.staging-v1.0.0`, `v1.0.2`, `v1.0.3` (unchanged).

Network this session:
- git;
- one `git ls-remote` of github.com/google/fonts;
- the three.js file and LICENSE from raw.githubusercontent.com (tag r170);
- five font and license files from raw.githubusercontent.com (pinned commit);
- 127.0.0.1 (the demo, Edge headless).

CJ's site was not re-fetched; THEME_FROM_SITE.md already held its values. No model call, no send and no real page
fetch were made.

## 7. Needs CJ decision

1. **Lanes:** `chat`, `agents` and `agents_public` ship ON with a cloud cap of 0 (only local AI can answer). Keep,
   or ship them off?
2. **fetch_public_url** is https only. Allow plain http sites too?
3. **notify_cj** sends a fixed sentence ("one of your agents left you a note"), never the agent's words. Keep, or let
   the agent's text go to your phone?
4. **create_task** makes a to-do card for you, never a task for an agent (no agent can queue work for itself). Keep?
5. **read_folders on AITOOLS** reads only what the guard allows (RESUME, README, handoffs, audits, STATUS). Widen?
6. **Quiet hours** hold every run except your own "Run now". Keep?
7. **A confirmed chat draft** makes the agent with `use_ai` granted (local by default), so it works at once. Keep?
8. **Fonts:** vendored from the Google Fonts repository at a pinned commit (the designers' upstreams are named in
   THIRD_PARTY.md). Acceptable?
9. **The engine's one GUI import** (section 5, item 4): keep, or move `guard.py` to a shared package later?
10. Still open from the UI round: project colours on the sphere (4) and deploy/rollback stopping the database's
    holders (5). Its 1-3 are settled by D46/D48.

## 8. CJ STEPS AFTER READY

1. Tag v1.0.5 with Codex's READY audit and its test count (1114 here; both modes count the same):
   `git -C T:\010_AITOOLS\JARVIS-ENGINE tag -a v1.0.5 -m "Jarvis v1.0.5" -m "Audit: 60_AUDIT/<the READY audit>.md" -m "Tests: <N>"`
   then `git -C T:\010_AITOOLS\JARVIS-ENGINE push origin v1.0.5`.
2. Upgrade dry run:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.5`
   Expect:
   - "Plan (upgrade):";
   - "Upgrade v1.0.3 -> v1.0.5";
   - the shortcut lines;
   - the jarvis command lines;
   - "DRY RUN: nothing was changed."
3. The same with `-Apply`. Expect `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`.
4. In a NEW PowerShell window: `jarvis doctor`. Expect `Result: nothing wrong` and `this code runs from release v1.0.5`.
5. In the dashboard: Settings > AI brain > "Turn local AI on".
6. `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-ai.ps1`, then the same with
   `-Run -Model <one of your models>`. Expect `RUN: OK ...`. Then ask Jarvis Chat "How are you?".
7. Go-live checks (d), (e), (f), then (g) with v1.0.6: `10_DOCS/GOLIVE_CHECKLIST.md`.

## 9. AUDIT SCOPE FOR CODEX

- **Range:** 691be35..HEAD = A108-01 + the overnight UI round (`50_HANDOFF/HANDOFF_20261028_ui.md` section 11) + this
  run. A plain READY clears tag v1.0.5.
- **Logs:** `70_LOGS/sphere_nonlive.txt`, `sphere_live.txt`, `sphere_nonlive_run1_failed.txt` (3.2b), the per-part `sphere_part*_nonlive.txt`;
  screenshots `70_LOGS/sphere_screens/`.
- **Security-sensitive, please probe:**
  1. **Every write API:**
     - POST `/api/sphere/layout`, `/api/control`, `/api/agents` (every action), `/api/chat`, plus the UI round's
       `/api/brain`, `/api/agents`, `/api/layout` (now removed);
     - token, Host and Origin on each, and GET 405 where it applies;
     - the route size limits (`ROUTE_MAX_BYTES`: agents 24 KB, chat 8 KB, every other route 1 KB);
     - validation, and one log row per write.
  2. **Grant enforcement:**
     - `grants.use` is the only path to a tool;
     - the order of checks; a revoke mid-run;
     - the DB CHECKs and the `agent_card` trigger;
     - rate caps; the kill switch and pause mid-run;
     - nothing ungrantable is reachable.
  3. **fetch_public_url:**
     - `agent_tools.fetch_public_url`: scheme, userinfo, port, host allowlist, wildcard handling, GET only;
     - `public_fetch`: `check_addresses` before connecting, the connection to the checked address, TLS host check,
       no proxy, no redirects, the size cap, the D31 pool;
     - its rows in the outbound inventory and the gates.
  4. **Chat tool access:**
     - the internal tools are read-only;
     - the private lane (never free cloud);
     - secret refusal on send; redaction of replies;
     - drafts can't carry tools or settings; confirm is CJ-only and once.
  5. **The agent sandbox:**
     - `read_folders`: the AITOOLS path only through `guard.py`; fails closed without a label reader;
     - containment and link refusal elsewhere; forbidden grant folders (`C:\Jarvis`, backups, Windows, Program Files);
     - `write_output`: new files only, its own folder;
     - the 6-step limit; dropped answers on pause or kill.
  6. **Layout save:** 3D integers within ±60, ID patterns, at most 500 nodes, damaged data dropped, the 2D migration.
  7. **three.js and font provenance:** the hashes in `THIRD_PARTY.md` against the files, the sources, the licenses,
     `.gitattributes`, and no runtime fetch (CSP).
  8. **Carried from the UI round:** the bootstrap and installer gate path; the restore fix.
- **Required runs:**
  - `test_sphere`, `test_sphere_vendor`, `test_sphere_controls`, `test_sphere_grants`, `test_sphere_chat`,
    `test_agents`, `test_outbound_inventory`, `test_step2_gates`, `test_a107_wording`;
  - plus the UI round's required list;
  - the full suite in both modes.
