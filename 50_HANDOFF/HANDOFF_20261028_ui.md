# Handoff: the UI round (A108-02, the jarvis command, the AI brain, the holoscape, agents, the bootstrap)

Date: 2026-10-28 (overnight). Builder: Claude Code. Auditor: Codex. Range: **691be35..HEAD** (A108-01
and this round, one combined audit per D41). No tag created or moved. v1.0.3 stays deployed and
running, untouched.

## 0. Plain summary

Your dashboard is rebuilt around the holoscape. It fills the screen, in your website's colours and
style: the dark green-black, the mint accent and the numbered "01 /" labels. Jarvis sits in the
middle. Around it are five groups, each closed until you open it, with a count of its parts' states
(for example "2 failed / 10 paused / 3 idle"): AITOOLS (your projects), the prospecting manager,
Agents, Jarvis's core services, and the AI brain. Running, idle, off, paused, failed and "not
mounted" each look different, and a legend says which is which. A line lights up only when Jarvis
really does something, and a dot travels along it the way it went. Click any part and its panel
opens over the holoscape (Overview / Supervise / Stats / Train / Settings); Esc or a click outside
closes it. "Edit layout" lets you drag parts onto a grid; each move is saved in Jarvis's database
and "Reset layout" undoes them. On the left: Notifications (alerts, Needs you, approvals, agent
results, with a red count), the Board (your projects, every section folds and remembers) and
Settings (the AI brain, AI calls, memory, skills, agents, training, profiles, connectors, backups,
alerts, the doctor).

The AI brain is your new switch for which AI answers: Auto (local first, then the free services,
then Claude), Local only, Free cloud only, Claude only, or Off, for all of Jarvis or per lane. A
choice that can't work right now is greyed out with the reason. A forced choice never falls back to
another AI: it shows the failure and sends one warning. Private work never goes to the free
services, even if you pick them. The local model list shows what Ollama really has installed. Local
AI is still switched off as shipped.

You can make your own agents (a name, what it's for, instructions, examples, notes, which AI, how
many runs a day). They can't send, post, buy, browse, run code or change files; their answers wait
for your thumbs up or down. Each edit is a new version you can roll back.

Your first restore failure is fixed (A108-02). The restore now waits for, or stops, every Jarvis
program still holding the database, names a program that won't let go, puts the old database back
if anything fails, and always starts Jarvis again, saying so truthfully. The 1004/1005 test-count
difference was a real problem: the deploy check would have refused a tag made with the live count.
Both runs now count the same.

There's a real `jarvis` command now (the installer adds `C:\Jarvis\bin\jarvis.cmd` to your PATH),
and one downloadable `Install-Jarvis.cmd` that can set Jarvis up on a PC from nothing. It never
skips the audit gate and never stores a password.

Screenshots for you (demo data only, taken with Edge headless on 127.0.0.1): `70_LOGS/ui_screens/`
- `01_holoscape.png`: the start view;
- `02_holoscape_groups_open.png`: every group open;
- `03_notifications.png`, `04_board.png`, `05_settings_ai_brain.png`: the three menus;
- `06_overlay_jarvis.png`, `07_overlay_ai_brain.png`, `10_overlay_agent.png`: panels over the holoscape;
- `08_light_theme_groups.png`: the light theme;
- `09_agents_group_and_settings.png`: two demo agents and the Agents settings.

Your move: send Codex to audit (section 11). On a plain READY, follow section 10.

## 1. PART 0: decisions recorded (c5b1c70)

`10_DOCS/OPENJARVIS_PARITY_MAP.md`: D38 (AI brain), D40 (v1.0.4 is history; next v1.0.5, then
v1.0.6 for check (g)), D41 (one-time gate waiver: this round builds on the unaudited A108-01), D42
(holoscape-first GUI), D43 (bootstrap installer, the relaxed drive check and why), D44 (agents).
`10_DOCS/RELEASES.md`: a correcting line for v1.0.4.

## 2. PART 1: open fixes (9f150c9, c34a3fd)

### 2.1 A108-02: the restore's PermissionError (9f150c9)

- **Cause (HYPOTHESIS, strongly supported; not reproduced on the live PC):**
  `Stop-JarvisEngineTask` returns as soon as the task leaves "Running", that is, when the core's
  pythonw.exe ends. The core's helpers run in Windows job objects with KILL_ON_JOB_CLOSE, so
  Windows ends them a moment AFTER the core. The running engine has helpers that open the database:
  the dashboard service and the watcher (seen read-only:
  `Get-CimInstance Win32_Process`, parent 40068). The restore then renamed `jarvis.db` straight
  away, and Windows refuses to move a file that another process still holds open. That is the
  `FAILED: PermissionError` in X5. By the second attempt the helpers had ended.
  Other possible holders, equally named by the fix: a stray dashboard or `jarvis` command, or
  antivirus scanning the WAL.
- **Fix:**
  - `jarvis_release.py restore-db`:
    - moves with `os.rename` only. `shutil.move`'s copy-and-delete fallback had left a COPY of a
      held file in the kept folder; a test caught it.
    - on a PermissionError it puts back whatever it already moved and tries the whole move again
      every 0.5 s for `--wait` seconds (30 by default);
    - still held: it changes nothing and names the holders through the Windows Restart Manager
      (`db_holders`, read-only: it only asks);
    - any failure after the move (the copy, the integrity check) deletes only what it made and moves
      the previous set back ("the previous database was put back");
    - a second restore within the same second gets its own kept folder (`-2`).
  - `jarvis-backup-lib.ps1 Invoke-JarvisRestore`:
    - after the task stop, `Stop-JarvisDbHolders` waits up to 15 s for Jarvis's own Python
      programs (command line naming `C:\Jarvis\releases\`, `\current\` or `\home`; never the tray,
      never this script) to end, stops the rest, and waits again;
    - FROM THE STOP ON, any failure starts Jarvis again before the message is shown, and the
      message says whether it reported in, has no logon task, or could NOT be started (with what to
      do). It is never left stopped silently.
- **Deploy and rollback** reuse `restore-db`, so their R3 path gets the wait and the put-back too
  (their own stop does not call `Stop-JarvisDbHolders`; see section 7).
- **Tests:** `40_TESTS/test_a108_restore.py` (7):
  - a held DB waited for, then restored;
  - never released: holder named with this process's pid, nothing changed, no kept folder;
  - a held WAL puts the moved DB back;
  - Restart Manager names this process;
  - a bad backup puts the previous set back;
  - the injected clock and sleep;
  - the `--wait` flag.

  `test_backup_scripts.ps1` (+10 checks, 42, both shells):
  - a held DB starts Jarvis again and says so;
  - an unstoppable holder is named;
  - a failed stop starts Jarvis again;
  - a failed restart is reported, never hidden;
  - no logon task is said plainly;
  - the holder finder on a throwaway root;
  - the wait-then-stop logic with injected list and kill.

### 2.2 1004 non-live vs 1005 live (9f150c9): a defect, fixed

`test_install_real_dryrun` skipped in `setUpClass` on a copy, and unittest does not count a test
whose class skipped in setUpClass. Deploy's D4 runs the release's tests in a copy and requires
`Ran N` to equal the tag's `Tests: N` exactly. So a tag made with the live count (1005) would have
been REFUSED at D4. Now the skip is in `setUp` (counted in both modes), and
`40_TESTS/test_suite_count.py` fails if any setUpClass skips again, except the live-only GUI smoke
class, which the non-live run skips by its decorator. CONFIRMED: both modes now report the same
number (section 7).

### 2.3 The jarvis command (c34a3fd)

- `install-jarvis.ps1` adds `C:\Jarvis\bin\jarvis.cmd`:
  `@echo off` + `"<python.exe>" -I -B "C:\Jarvis\current\20_SRC\jarvis_engine\run_jarvis.py" --home "C:\Jarvis\home" %*`.
- It adds `C:\Jarvis\bin` once to the USER PATH: read and written raw in HKCU\Environment, so
  `%VARS%` in it survive, then announced with WM_SETTINGCHANGE.
- Install and repair write it when missing.
- Uninstall removes it only if it is the installer's own file, and takes only that one PATH entry off.
- Tests: `test_install_scripts.ps1` (+14 checks, 95 total, both shells).
- `R ...` / `jv ...` became `jarvis ...` in every CJ checklist (handoffs s4b, s4br, s4fix-backup,
  a107, a108), with a note in s4br.
- The real dry run now plans the command; CONFIRMED on this PC, read-only:
  `-Repair` lists "Write the missing C:\Jarvis\bin\jarvis.cmd" and "Add C:\Jarvis\bin to your user PATH".

### 2.4 Go-live checklist

`10_DOCS/GOLIVE_CHECKLIST.md`:
- (a), (b) and (c) are PASSED on v1.0.3;
- (d), (e) and (f) are to be done on v1.0.5;
- (g) is to deploy v1.0.6 (docs-only) and roll back to v1.0.5.

Also: the real dry-run test picked the newest tag, which is now the mistaken v1.0.4 (D40), so it
failed in live mode. It now picks the newest QUALIFIED tag.

## 3. PART 2: the AI brain, D38 (ea3d11b; its gate fix in d40069d)

### 3.1 Settings and the wrapper

- `20_SRC/jarvis_engine/brain.py` holds the settings, all in the DB (never in config):
  - modes: global and per lane;
  - the local model;
  - Claude's cap;
  - Ollama's last model list.
- Each change is CJ-only and writes one "setting brain" row in the action log.
- An unknown stored mode counts as Off.
- `wrapper.py` applies the mode right after the class filter:
  - Off refuses before any provider (`refused_brain_off`);
  - a forced kind keeps only that kind, never falls back, and on failure raises one WARN
    (`brain_forced_failed`, deduped like every alert);
  - Free cloud only on a class that free cloud may not serve is refused (`refused_forced_class`)
    with zero attempts.
- A local attempt sends CJ's chosen model; it must be one Ollama listed.
- Claude's provider cap is CJ's runtime value, else the config's. The shipped Claude cap is now 20
  (D38), with Claude still disabled. An explicit 0 in a config is never raised.

### 3.2 The real Ollama wiring, behind the local switch

- `ollama.list_models` / `loopback_get`: GET `127.0.0.1:11434/api/tags`.
- `production.local_model_lister` refuses while the switch is off.
- The core asks once a minute, on its own thread, only while local AI is on
  (`Core.models_lister`, wired in `cli.cmd_core`).
- The local switch stays OFF as shipped.

### 3.3 Surfaces

- `jarvis brain [mode|model|claude-cap]`. The command lives in brain.py: a gate test forbids any
  file that starts a process (cli.py runs `schtasks`) from naming Claude. PART 2's own full run
  failed on exactly that gate (`70_LOGS/ui_part2_nonlive.txt`); it was fixed in d40069d.
- GET `/api/brain/status`; POST `/api/brain` (token, Host, Origin);
- the "AI brain" node between Jarvis and the model services;
- the Settings panel.

### 3.4 `30_SCRIPTS/check-ai.ps1`

- It lists Ollama's models over 127.0.0.1 only, with no proxy.
- `-Run` sends ONE tiny prompt.
- Tests run it against a fake Ollama in both shells (`test_check_ai.py`).

### 3.5 Tests

- `test_brain.py` (18);
- `test_check_ai.py` (2);
- updated: `test_engine_config.py`, `test_engine_claude.py`, `test_gui_runtime.py`.
- `30_SCRIPTS/repin_services.py` is the builder's tool to re-pin `registry.json` after approved
  code changes. The pins moved in ea3d11b, d40069d and 4401ce0.

## 4. PART 3: the holoscape-first dashboard, D42 (d40069d)

### 4.1 The theme

- `10_DOCS/THEME_FROM_SITE.md`: one read-only fetch of the site, its one stylesheet and its favicon
  (curl, saved in the session's scratch folder only).
- It records the exact palette, the type, the spacing, the components, the nav and the "01 /" pattern.
- **Fonts:** system stacks (Segoe UI Variable, Cascadia Mono / Consolas) instead of Manrope and IBM
  Plex Mono. Vendoring them needs the exact OFL text beside the files, and that text could not be
  fetched within the one allowed fetch. Writing a license from memory isn't acceptable. Needs CJ
  decision 3.
- `static/theme.css` holds the tokens (a test checks them against the doc) and the shell layout.

### 4.2 The page

- `static/index.html` keeps every older ID.
- `static/shell.js`:
  - the rail and its three drawers;
  - folds that remember their state (localStorage, try/catch);
  - the overlay's scrim (Esc or a click outside closes it);
  - the badge;
  - `window.JarvisApi`, with the API base from `<meta name="jarvis-api-base">` (empty = same origin).
- `static/holoscape.js`:
  - parents and badges, the six states and the legend;
  - pulses only from NEW `/api/runtime/events` rows, with direction;
  - Edit layout: drag, snap and save per node, plus Reset;
  - fit to screen;
  - requestAnimationFrame only while something moves; nothing moves with reduced motion (an event
    highlights its line for a moment instead);
  - `#open=`, `#node=`, `#drawer=` and `#theme=light` links (used for the screenshots).
- `static/settings.js`: the AI brain panel.
- `network.js`: the overlay tabs Overview / Supervise / Stats / Train / Settings.

### 4.3 The layout API (runtime.py, server.py)

- GET `/api/layout/positions`.
- POST `/api/layout` takes ONE node `{node, x, y}` (whole grid cells within ±200) or
  `{"reset": true}`, because posts stay under the 1 KB limit.
- Token, Host and Origin are checked; one "setting layout" row per write; damaged stored data is
  dropped, never trusted; 500 nodes at most.

### 4.4 Tests and screenshots

- `test_gui_ui_round.py` (11):
  - same-origin only: no CDN, no `@import`, no `@font-face`, no `innerHTML`, `eval` or
    `document.write` in the new JS;
  - the holoscape front and centre;
  - folds and overlay;
  - motion rules;
  - pulses from events only;
  - every write through the token helper;
  - the theme against the doc;
  - rule 11 on all new visible text (it caught "staging" in a new line, fixed);
  - the layout API end to end.
- `test_gui_v02.py`: the script list.
- Screenshots: `30_SCRIPTS/take-ui-screens.ps1`:
  - Edge headless, 127.0.0.1 only;
  - a fresh throwaway profile per shot;
  - background networking, sync, component updates and pings off.

## 5. PART 4: agents, D44 (4401ce0)

### 5.1 Storage

- `20_SRC/jarvis_engine/agents.py`: agents are TEXT, kept in the guarded data root:
  - `agents\<name>\versions\<n>.json` (append-only, "x" mode);
  - `knowledge\`;
  - `output\`.
- Every folder goes through `dataroot.ensure_dir`, and every file through `check_entries`.

### 5.2 Versions and training

- The active version is `agent_active:<name>`.
- Every version is a `training_run` row (node `agent:<name>`): done or rollback.
- Train = edit, knowledge, feedback (thumbs up/down + note). Each is a new version.
- Secrets are refused. A knowledge note can be stored blanked with `--redact`.

### 5.3 A run

- It goes through `wrapper.call` (new `mode=` argument: the agent's model choice forces one mode
  for that call; the global or lane Off still refuses).
- The lane is `agents` (sensitive) or `agents_public` (public); both are new in config, off with cap 0.
- The data class is carried as a Tagged context.
- The system prompt holds the instructions, examples, CJ's feedback notes and the knowledge notes,
  and says it has no tools.
- Limits: its runs-a-day cap, its own pause, the Agents group pause and the global pause.
- A pause DURING the run drops the answer: nothing is written, one "agent_paused" row.
- The result goes only to its own output folder (secrets in the answer blanked).

### 5.4 Surfaces

- `jarvis agent ...`: the run uses the real wrapper engine (the one production point), like bench.
- Dashboard:
  - Settings > Agents: make, edit, versions and rollback, pause, the run command;
  - Notifications > Agent results: thumbs and note;
  - the Agents group on the holoscape;
  - GET `/api/agents/list`;
  - POST `/api/agents` (token; a 24 KB limit on this route only; every other route keeps 1 KB).
- **The page never starts a run**: the dashboard process never calls a model, so it shows the
  command (Needs CJ decision 1).

### 5.5 Tests

`test_agents.py` (12):
- versions and rollback;
- refusals;
- secrets in a note;
- a run's prompt and its output folder;
- Off and the class rule (a private agent with "free" is refused);
- a public agent on free cloud;
- caps and the three pauses;
- **a pause mid-run with a fake provider**;
- the shipped config refuses cleanly;
- a failed answer keeps nothing;
- the module imports no network, process or file-copy library and opens files in only three places;
- CLI and dashboard end to end.

## 6. PART 5: the bootstrap installer, D43 (84455a4)

### 6.1 The file

`30_SCRIPTS/Install-Jarvis.cmd` is a cmd header plus an exact copy of
`30_SCRIPTS/bootstrap-jarvis.ps1`, written by `build_install_cmd.py`; a test checks the copy.

### 6.2 What the bootstrap does

1. Shows what it found and its plan. `-WhatIf` stops there.
2. Asks about PowerShell 7 and Ollama one at a time, only when missing.
3. Asks "Proceed? [y/N]".
4. Installs what is missing with winget, `--scope user`.
5. Clones `https://github.com/Drabsnarg/Jarvis.git` into `C:\Jarvis\source`, or fetches it if it is
   there. A private repo uses GCM's own sign-in; no token is ever stored or passed.
6. Checks the origin.
7. Picks the newest tag that the clone's `jarvis_release.py qualify --remote-check` accepts, or
   `-Tag`, which must qualify too.
8. Checks out that tag and runs ITS `install-jarvis.ps1 -Tag <tag> -Apply`.

`-Mode Repair` and `-Mode Uninstall` hand over to the clone's installer.

### 6.3 The installer's drive check (D43)

- It now also accepts exactly `<Root>\source`: a plain folder, no link, origin Drabsnarg/Jarvis.
- `Test-JarvisVerifiedClone`; Fx `OriginOf`.

### 6.4 Tests

- `test_bootstrap_scripts.ps1`: 31 checks with fakes, both shells.
- `test_bootstrap.py`:
  - the real `-WhatIf` in both shells and through the real .cmd (nothing asked, cloned or left in
    TEMP; `C:\Jarvis\source` not made);
  - the exact copy;
  - ASCII;
  - no secret handling;
  - the only address is the repo's.
- `test_install_scripts.ps1`: +6 clone checks (the clone, other folders, another origin, a
  look-alike origin, a junction).
- `test_ps_commands.py`: `winget` is a known external.

### 6.5 Publishing

Publishing `Install-Jarvis.cmd` as a GitHub release asset is your step (section 10, step 9).

## 7. CONFIRMED vs UNVERIFIED

CONFIRMED (ran it, saw it):
- every focused test named above, in both shells where it applies;
- the full suites (the counts are in section 7.1 below);
- the real installer `-Repair` dry run planning the jarvis command;
- the real bootstrap `-WhatIf` in both shells and via the .cmd;
- the dashboard against the demo data in Edge headless (screenshots).
- The deployed v1.0.3 is untouched, read-only checks at the end of the session:
  - `C:\Jarvis\current` -> `releases\v1.0.3`;
  - the JarvisEngine task is Running;
  - the core process from 21:45 (before this session) is still the same pid 40068;
  - no `C:\Jarvis\bin`, no `C:\Jarvis\source`, no Jarvis entry on the user PATH.
- Nothing changed in scheduled tasks, Credential Manager or certificate stores: no command that
  writes them was run.
- No real send and no model call.
- Network: git (pull, push), the one fetch of drabsnarg-v05.pages.dev (its page, stylesheet and
  favicon), and 127.0.0.1 (the demo, Edge headless, the fake Ollama in tests).
- Ollama is installed on this PC: the read-only `Get-Command` in the bootstrap's dry run found
  `ollama.exe`. Its models were not listed: nothing here called 127.0.0.1:11434.

### 7.1 Full suites (run-test-suite.ps1), both at 3729c74

- `70_LOGS/ui_nonlive.txt` (`-CopyName .staging-v1.0.5`): Ran **1061** tests, OK (skipped=17), EXIT CODE 0.
- `70_LOGS/ui_live.txt` (`-Live`, the checkout): Ran **1061** tests, OK (skipped=7), EXIT CODE 0.
- The two counts now match (section 2.2). The tag's `Tests:` line is **1061**, or Codex's count.
- The PowerShell test scripts run inside the suite in BOTH powershell.exe and pwsh.exe; every one
  says RESULT: PASS in both.
- History:
  - The first live run at fd699a6 failed once: `test_gui_live` still expected the old page title.
    It was fixed in 3729c74 and both suites were rerun.
  - PART 2's own run at ea3d11b failed one static gate; fixed in d40069d.
- No soak was run (as asked).

UNVERIFIED (and what settles each):
- **The restore fix on the live PC.** Settle: go-live check (c) again after v1.0.5: restore with
  `-UseRecoveryKey`; expect RESTORED on the first try.
- **The deploy and rollback stop paths** still do not call `Stop-JarvisDbHolders` (their restore-db
  waits 30 s and puts the set back). Settle: check (g) on v1.0.6.
- **Real Ollama answers.**
  - Settle: `check-ai.ps1`, then `check-ai.ps1 -Run`.
  - Then local AI on in Settings: the model list fills within about a minute.
  - The request and reply shapes are from Ollama's public docs as remembered.
- **The jarvis command and PATH on the real PC.** Settle: section 10 step 4 (`jarvis doctor` in a
  NEW window).
- **Rendering in real Edge app mode with real data and real motion.** The screenshots are headless
  stills on demo data.
- **The bootstrap on a fresh PC:**
  - winget per-user installs (Git and PowerShell 7 may want a machine-wide install);
  - the GCM sign-in;
  - D4 tests on a PC without the AITOOLS drive.
- **Performance at 60+ nodes.** The demo has about 40 visible with every group open; each frame is
  one canvas pass. Not measured with a profiler.

## 8. Known issues and limits

- Agents run only from the command line (`jarvis agent run <name> "<task>"`); the page shows the command.
- Agent schedules: on demand only (nothing runs an agent by itself).
- Knowledge notes are added from the command line (`jarvis agent knowledge`): the page's posts are
  size-limited and never carry files.
- The older modules (app.js, network.js, alerts.js...) still call same-origin `/api/...` paths. Only
  the new modules use the configurable API base.
- Project nodes use the Board's colours: amber means "needs a look", which the legend calls paused.
- The overlay title shows the node's internal kind (for example "user_agent").

## 9. Needs CJ decision

1. Agents' runs from the dashboard: today the dashboard never calls a model. Choose either "the core
   runs a requested agent" (the core would then hold a real wrapper engine) or "command line only".
2. Agent schedules (daily, weekly): not built; say if you want them.
3. Fonts: keep the system fonts, or vendor Manrope and IBM Plex Mono with their OFL license files
   (needs you to download the license text).
4. The project colours on the holoscape: keep the Board's meaning, or a separate legend line.
5. Whether deploy and rollback should also stop the database's holders (like the restore now does).

## 10. CJ STEPS AFTER READY

1. Tag v1.0.5 with Codex's READY audit and its test count (1061 here; the non-live count = the live count now):
   `git -C T:\010_AITOOLS\JARVIS-ENGINE tag -a v1.0.5 -m "Jarvis v1.0.5" -m "Audit: 60_AUDIT/<the READY audit>.md" -m "Tests: <N>"`
   then `git -C T:\010_AITOOLS\JARVIS-ENGINE push origin v1.0.5`.
2. Upgrade dry run:
   `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\install-jarvis.ps1 -Tag v1.0.5`
   Expect:
   - "Plan (upgrade):";
   - "Upgrade v1.0.3 -> v1.0.5";
   - the three shortcut lines;
   - "Write C:\Jarvis\bin\jarvis.cmd (the jarvis command)";
   - "Add C:\Jarvis\bin to your user PATH";
   - "DRY RUN: nothing was changed."
3. The same with `-Apply`. Expect `INSTALLED: YES`, `STARTED: YES`, `HEALTHY: YES`.
4. Open a NEW PowerShell window: `jarvis doctor`. Expect `Result: nothing wrong` and `this code runs
   from release v1.0.5`.
5. In the dashboard (the Jarvis shortcut): Settings > AI brain > "Turn local AI on".
6. `powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\check-ai.ps1`
   (lists your models), then the same with `-Run -Model qwen3:8b` (one tiny prompt). Expect `RUN: OK ...`.
   Within a minute the dashboard's local model list shows the same models; pick one.
7. The go-live checks (d), (e) and (f), then (g) with v1.0.6: `10_DOCS/GOLIVE_CHECKLIST.md`.
8. If you redo check (c), the restore should work on the first try. If it says a program holds the
   database, send that line.
9. When you want the one-file installer online: on GitHub, Releases > v1.0.5 > Edit > attach
   `30_SCRIPTS\Install-Jarvis.cmd`. Nothing else changes.

## 11. AUDIT SCOPE FOR CODEX

- **Range:** 691be35..HEAD = A108-01 (0817764, its handoff 4b94f59 section 7) + this round. One
  combined audit (D41). A plain READY clears tag v1.0.5.
- **Logs:**
  - `70_LOGS/ui_nonlive.txt` (`-CopyName .staging-v1.0.5`);
  - `70_LOGS/ui_live.txt` (`-Live`);
  - per part: `ui_part1b_nonlive.txt`, `ui_part2_nonlive.txt` (the gate failure),
    `ui_part3_nonlive.txt`, `ui_part4_nonlive.txt`;
  - screenshots: `70_LOGS/ui_screens/`.
- **Probe these security-sensitive areas:**
  1. **The new write APIs.** POST `/api/brain`, `/api/layout`, `/api/agents`:
     - token, Host and Origin on each;
     - the 24 KB limit on `/api/agents` only (`ROUTE_MAX_BYTES`) while every other route keeps 1 KB;
     - validation and logging;
     - GET returning 405.
  2. **Layout save.** Only grid integers and ID patterns; damaged stored JSON dropped; at most 500
     nodes.
  3. **The agent sandbox:**
     - agents.py has no network, process or copy imports;
     - writes only via `Home.write_new` ("x" mode, guard-checked) under the agent's folders;
     - knowledge notes are secret-scanned;
     - the `mode=` override can't pass the global or lane Off;
     - the class rule (a private agent can't reach free cloud);
     - a pause mid-run keeps nothing;
     - the page can't start a run.
  4. **The AI brain:**
     - forced modes never fall back;
     - the Claude cap rule (an explicit config 0 stays 0);
     - `local_model_lister` only while the switch is on, 127.0.0.1 only, no proxy;
     - the core's model thread can't hold the tick.
  5. **The bootstrap's gate path:**
     - it can't install an unqualified tag;
     - the clone origin check (look-alikes, an address with a password);
     - the checkout of the tag BEFORE running its installer;
     - the relaxed `Test-JarvisVerifiedClone` (exact path, no junction, origin) cannot let an
       arbitrary repo through;
     - the .cmd's temp copy and its delete;
     - no secret handling.
  6. **The restore fix:**
     - `restore_db`'s rename-only moves and put-back on every path;
     - `Stop-JarvisDbHolders` stops only Jarvis's own python processes;
     - Jarvis restarted on every failure after the stop;
     - Restart Manager use is read-only.
  7. **The jarvis command:** the raw PATH read and write (value type kept, `%VARS%` intact), and that
     uninstall removes only its own file and entry.
- **Required:**
  - run `test_bootstrap`, `test_install_ps`, `test_backup_ps`, `test_a108_restore`, `test_agents`,
    `test_brain`, `test_gui_ui_round`;
  - run the real dry runs in both shells:
    `install-jarvis.ps1 -Repair` and `bootstrap-jarvis.ps1 -WhatIf` (never `-Apply`, never without
    `-WhatIf`).
