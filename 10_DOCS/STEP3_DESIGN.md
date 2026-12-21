# Step 3 design: agent runtime, supervision tree, scheduler, kill switch, action log, D21, network view

Written 2026-10-19 before any Step 3 code (HEAD `44fc7e2`). Author: Claude Code (Opus 5.5), builder, machine `CJ`.
**Status: DESIGN.** A behaviour here is CONFIRMED only where the Step 3 handoff says a test ran and passed.
Inputs: parity map D13-D15, D18, D21, D23, D24 (Step 3 list), D25 #7/#9, D27, D28; STEP2_DESIGN; the brief for this session.
Gate: D28's combined Codex audit (R7 leftovers + Step 3), then D24 as normal.

## 1. Runtime model (C3, D25 #9)
- **Services** (long-running work) are **separate OS processes**, started and watched by the core. Nothing long-running runs inside the core.
- **Lanes are calls** (Step 2 `wrapper.call`), not processes.
- **Jobs** are short in-core functions run by the scheduler (from a fixed table, never a dynamic import).
- **The Jarvis core process** hosts the supervisor, the scheduler, the action log and the policy. It keeps one guarded DB connection (`<JARVIS_HOME>\data\jarvis.db`, Step 2 guard, D27 scope) and runs a tick loop (1 s).
- The core, the CLI and the GUI talk **only through the guarded DB** (durable state, no socket, no pipe server): the CLI and GUI write pause/resume requests and read status; the core acts on them at its next tick and writes `runtime_status`.
- New code: `20_SRC/jarvis_engine/` modules `registry.py`, `launcher.py`, `jobobject.py`, `actionlog.py`, `tree.py`, `approvals.py`, `supervisor.py`, `scheduler.py`, `selfcheck.py`, `control.py`, `core.py`, `cli.py`, `__main__.py`; services in a new package `20_SRC/jarvis_services/` (it may import `jarvis_gui.collect`; `jarvis_engine` still imports nothing from the GUI).

## 2. Service registry (D21, D25 #7)
- File `20_SRC/jarvis_engine/registry.json` lists every service and job Jarvis may run: `name`, `kind` (service|job), `module` (service) or `function` (job), `args`, `restart` (always|on-failure|never), `max_restarts`, `window_s`, `parent`, `data_class`, `cap_per_day` (budget), `fs_write`, `autostart`, `description`, and for a service `files` + `sha256`.
- **Approval = commit.** An entry is CJ-approved by being committed (and audited). The pin `sha256` covers the service's code: SHA-256 over the listed `files` (sorted, CRLF normalised to LF). A test checks the pin matches and that `files` covers the module's whole in-repo import closure, so a code change without a re-pinned, committed registry cannot run.
- Load refuses the whole registry on any problem (unknown key, bad name, module outside `jarvis_services.`, unknown parent, cycle, a path outside the code root, a link). Jarvis never writes the registry (D23).
- **Start/restart (D25 #7):** the supervisor may start registered entries on Jarvis start and restart them if the program is unchanged: same registry entry, same pin, same interpreter (`sys.executable`) as when this core first started it.
- **Unregistered or changed** (unknown name, pin mismatch, entry changed since first start): refused, written as a **held approval** item and logged. The Step 5 queue is absent, so it stays HELD; nothing ever runs it and it is not retried.
- **One fixed launcher** (`launcher.launch(entry, home, base)`): `subprocess.Popen` with an argument list only (`[sys.executable, "-B", "-E", "-s", "-m", module, *args, "--home", home, "--allowed-base", base]`), `shell=False`, `cwd` = code root, a minimal environment (SystemRoot, TEMP/TMP, PATH; no keys, no PYTHONPATH), stdin a pipe, stdout to DEVNULL, stderr to a guarded `logs\<name>.err.txt`, `CREATE_NO_WINDOW | CREATE_SUSPENDED`. Arguments come only from the loaded registry and the core's own home/base. It is the second launch site after D17's terminal (CJ's Step 3 brief); the gate test's spawn-site list is updated to exactly these.

## 3. Supervision tree (D18, D21 inheritance)
- Root `jarvis`. Nodes: the engine config's agents (Step 2), registry services and jobs; each has a `parent`.
- Each node's **effective limits** = its declared limits narrowed by every ancestor, using the Step 2 policy core (`lanes.most_restrictive` for data class): data class (most restrictive), budget (min `cap_per_day`), pause (paused if the engine or any ancestor or the node is paused), filesystem (`fs_write` folder names under the data root, intersected with the parent's; root = all of the data root, which is itself guarded).
- A declared or requested widening is **refused, the parent's limit is kept, and a `policy_denial` row is logged** (D21 case 2).
- **Health = process liveness** (the design's pick): the supervisor holds each child's process handle and polls it every tick; exit is detected with its exit code. No heartbeat socket. Limit: a hung-but-alive service is not detected (Step 4 may add a progress stamp).
- **Restart:** per-entry policy; backoff 1 s doubling to 60 s; more than `max_restarts` exits within `window_s` marks the node **failed** (durable, `engine_state` key `failed:<name>`), logs `failed`, and writes an **alert record** (`alert` table). Alert **delivery** is Step 4. A failed node stays down across core restarts until CJ resumes that node.

## 4. Kill switch (D15, D21)
- Durable: the Step 2 `engine_state` `pause` key (running|paused|killed), plus per-node `pause:<name>` keys.
- Pause (all or one service): graceful stop (close the child's stdin; services exit on EOF) for `grace_s`, then forced: `TerminateJobObject` on the service's **Windows Job Object** (whole process tree; `KILL_ON_JOB_CLOSE`, no breakaway). The child is assigned to its job while still suspended, then resumed, so no grandchild can escape.
- While paused: no start, no auto-restart, no scheduled job except the read-only self-check; grant (c) model calls are already refused (Step 2); grant (b) alerts are recorded but `deliverable_alerts()` returns none; the heartbeat payload reports `PAUSED`.
- **Resume comes from CJ only**: `control.resume(..., actor)` accepts only `cj_cli` (CLI) and `cj_gui` (GUI, token-protected). No supervisor, scheduler or service code calls it (checked by a test over the syntax tree). Resume of a service while an ancestor is paused is refused and logged.

## 5. Action log (D15)
- Table `action_log` in the guarded DB (migration 2). **Append-only**: SQLite triggers abort any UPDATE or DELETE.
- Columns: `id, ts, kind, node, actor, code, detail, exit_code, duration_ms, count`. `kind` from a fixed list (`core_start, core_stop, start, stop, exit, restart, refuse, failed, pause, resume, held, policy_denial, job_run, job_skip, health, watch, run, alert`); `actor` from a fixed list; `node` must be a registry/config node, else `unknown`; `code` and `detail` must match `^[A-Za-z0-9_.:,=-]{0,80}$`, else `invalid`. No free text, so no secret can be written.
- Records every start, stop, exit, restart, refusal, pause, resume, held item, policy denial, job run/skip, health check, watcher mount change and run, and alert.
- Model-call refusals stay in the Step 2 `call_log` (D15 keeps the two logs separate).

## 6. Scheduler
- Jobs from the registry: `every_s` (interval) or `daily` (`HH:MM` local). State persisted in `schedule_state` (`last_run`, `next_due`, `runs`, `failures`, `total_ms`).
- Each tick runs due jobs in the core thread, logs `job_run` with duration and outcome.
- **Missed runs:** after downtime a due job runs **once** (coalesced), `job_run` carries `count` = slots missed; missed slots are never replayed.
- **Pause-aware:** a due job while paused is logged once as `job_skip code=paused` and its next slot is set. Only a job declared `runs_while_paused` with `effects: none` (the self-check) runs while paused.

## 7. Two real agents
1. **`aitools-watcher`** (service, process). Every `--interval` seconds (registry: 300) it runs the existing read-only collector (`jarvis_gui.collect.build_snapshot`) over `T:\010_AITOOLS`, and works out the mount state of the AITOOLS volume: `mounted(<letter>)`, `not_mounted_here` or `ambiguous` (by volume enumeration, never the letter). It writes **only** to the guarded data root: `watcher\latest.json` (per-project colour, turn, needs count, alert count, last change; no file text) via `dataroot.ensure_dir` + an atomic replace, and `run`/`watch` rows (state changes only) in the action log. It never writes to T: (constraint 10). Its only child processes are the collector's existing read-only `git` queries.
2. **`self-check`** (job, every 300 s, runs while paused). Checks the core loop (last tick age), the DB (`PRAGMA quick_check`) and alert-path readiness (Step 4: currently `not_built`). Records a `health` row. `heartbeat_payload()` (the Step 4 watchdog source) returns `{"status": "OK"|"PAUSED"}` only when all three pass, else nothing, so today it returns nothing.

## 8. Network view (D23) and GUI controls (O3)
- Toggle **Board | Network** in the top bar; **Board is the default on every load**.
- Vanilla JS, no library: an SVG force-directed graph (repulsion, edge springs, centre pull, Jarvis pinned at the centre).
- Nodes, all from real state (`control.graph`): Jarvis; config agents; registry services and jobs; providers from the engine config, drawn **disabled**; an **AITOOLS** node on a **dotted WATCH** edge from the watcher, lit only when the watcher's last mount state is `mounted(..)`; each AITOOLS project (from the GUI's own read-only project list) on a dotted edge from AITOOLS.
- Click a node: tabs **Use** (what it is, its last result), **Supervise** (status, restarts, pause state, held approvals, pause/resume buttons), **Stats** (runs, durations, failures from the action log; model cost from the call log, shown as $0 / disabled).
- **Pulses only on real action-log rows**: the page polls `GET /api/runtime/events?after=<id>` every 2 s; each new row pulses the edge from `node`'s parent to `node` (watcher `run`/`watch` rows pulse the WATCH edge; `pause`/`resume` of all pulse Jarvis). The first poll only reads the last id, so nothing old replays. Reduced motion: a brief highlight instead of a moving dot.
- All text inserted with `textContent`; no `innerHTML` in the network code.
- Endpoints on the existing GUI server: `GET /api/runtime` (graph + status), `GET /api/runtime/events`, `POST /api/runtime/pause` and `POST /api/runtime/resume` (`{"target": "all" | <service>}`). The POSTs use the same checks as the terminal endpoint (per-start token, loopback Host and Origin, JSON, size). They write the durable request and the action-log row (`actor cj_gui`); the **core** performs the stop or start. The GUI never launches anything itself.
- Without `JARVIS_HOME` the GUI shows the registry tree as "not running" and the controls disabled, with the reason.

## 9. CLI
`python -B -m jarvis_engine status | pause [--service N] | resume [--service N] | doctor | core`. `JARVIS_HOME` required, guarded as in Step 2. `doctor` is read-only (data-root check, DB check, pause state, registry pins, failed/held/alert counts). `core` runs the core loop; **its real first run waits for Step 4** (not run against real C: in this step).

## 10. Testing rules
Disposable fixture services (tiny stdlib scripts in `jx-*` temp folders, their own fixture registry) and temp data roots only; never real `C:\Jarvis`. External kill uses `os.kill` (TerminateProcess, what `taskkill /F` does). Every fixture process is checked dead at the end. The watcher's no-T:-writes proof runs it as a real process with a write-auditing shim, plus the 14-repo capture and a T: project file snapshot (live, opt-in).

## 11. Acceptance tests (D24 Step 3, copied) mapped to tests
| # | D24 Step 3 item | Test |
|---|---|---|
| 1 | Killed-process detection: `taskkill` of the fixture service logs an exit event and it restarts with backoff. Alert email is Step 4. | `test_runtime_supervisor.py` KilledProcess (exit row, restart after backoff, failure + alert after max restarts) |
| 2 | Mount detection: `aitools_watch` states `mounted(<letter>)` / `not_mounted_here` / `ambiguous`, read-only, state changes only | `test_runtime_watcher.py` MountState (injected answers, change-only rows, real read-only call) |
| 3 | Plugging in the drive lights its node in the network view | `test_runtime_graph.py` (AITOOLS node lit/unlit from watcher state); a physical plug-in is UNVERIFIED |
| 4 | D21 cases 1-3: denied action not performed, logged, not retried; a child cannot widen; pause survives restart, blocks auto-restart, stops (b) and (c), heartbeats PAUSED | `test_runtime_policy.py`, `test_runtime_killswitch.py` |
| 5 | Each control (pause, resume) is logged and works from the GUI | `test_gui_runtime.py` (HTTP POSTs with token/Host/Origin, action-log rows, core reacts) |
| 6 | Network view: every node real and clickable with Use / Supervise / Stats; edges pulse only on action-log events; AITOOLS on a dotted WATCH edge | `test_runtime_graph.py`, `test_gui_runtime.py` (data, escaping, static JS checks); visual check in a browser |
| 7 | Self-repair stays inside restart, rollback and "write a proposed fix as a task"; Jarvis writes nothing under its code or config folders | `test_runtime_core.py` (code-tree snapshot before/after a core run; no write path to code). Rollback: NOT BUILT (Step 4) |
| 8 | A T: snapshot over a 30-minute run shows no change made by the engine | 30-minute soak of the core with the watcher on a temp data root, 14-repo capture + T: file snapshot before/after (saved in `70_LOGS`) |

## 12. As built (2026-10-19, same session; details in `50_HANDOFF/HANDOFF_20261019_d27-step3.md`)
- The launcher also passes `--name <entry>`; the registry refuses an entry that sets `--name`, `--home`, `--allowed-base` or `--fs-write` itself.
- A service's `files` must equal its import closure (`registry.closure`, read with `ast` only); a gate test checks it and the pin.
- Graceful stop counts as forced when the service exits but its job still holds a process after 1 s (the hidden console host Windows adds leaves within that time; a left-behind child does not).
- The core writes its tick time (`engine_state` `core_tick`) and each service's state when it changes (`runtime_status`); the CLI and the GUI read them through `control.overview`. The core counts as running if it ticked in the last 10 s.
- The network view's code is `20_SRC/jarvis_gui/runtime.py` (graph and controls) and `static/network.js`. The layout is computed at once (force steps until settled) and then stays still; refreshes update nodes in place. Only pulses animate.
- Who may resume after a pause (a D21 "still open" item) is settled as built: CJ only, through the CLI or the token-protected GUI route.
- `dataroot.ensure_dir` accepts a folder another process created a moment earlier; the re-check after creation still refuses a link.
- Not built in Step 3: rollback to the last qualified release, alert delivery, heartbeat sending (Step 4); a proposed-fix task text (a failing node raises an alert record only).

## 13. CJ's answers (approved 2026-10-19) and the S3 fixes (audit `60_AUDIT/AUDIT_20261019_d27-step3.md`)
**Answers** (also in the parity map under D23; D29 lets Step 4 start before the S3 re-audit):
- The watcher's read-only `git` queries are part of the read-only collector, inside the watcher's Job Object; not a new launcher.
- "Approved by commit" becomes strict in Step 4: only the deployed release folder on C: runs; the dev tree is never the runtime (STEP4_DESIGN).
- Timings: watcher 300 s, self-check 300 s, `max_restarts` 5 per hour (as shipped).
- Network motion: gentle continuous drift that freezes while the pointer is over the graph or a node panel is open; `prefers-reduced-motion` = fully still; event pulses stay (built in Step 4, GUI component).
- Proposed-fix task: a failing helper writes a plain-English, template task to the action log and the Needs-you inbox; no AI (built in Step 4).

**Fixes** (each started as the audit's probe turned into a failing test):
- **S3-1 (section 2 replaced).** Registry format 2: a service approves whole package folders (`packages`, optional top-level `extra_files`). `sha256` = `registry.tree_pin`: SHA-256 over every `.py` file under those folders (recursive; `__pycache__` skipped, links refused), names included, CRLF read as LF. `registry.verify` recomputes it at registry load (`load_problems`, held and logged by the core with detail `at=load`) and right before every start and restart; a new, removed or changed file refuses with `changed`, a standard-library-named module or folder directly in the code root refuses with `shadowed`; both are held and logged. An approved name may not be a stdlib name. The launcher runs `python -I -B -c BOOT <code root> <approved names> <module> ...`: BOOT keeps only the interpreter's standard library on `sys.path` (no site-packages, no code root) and one finder loads the approved names, and only them, from `.py` source compiled at import (no cached, planted or source-less `.pyc`, no `.pyd`). Tests: `test_runtime_pin.py`.
- **S3-2 (section 4).** The core computes each service's effective (inherited) pause every tick; when it clears, a descendant the pause had stopped or kept down is started again; its own pause, failed or held state is kept. Tests: `test_runtime_inherited.py`.
- **S3-3 (section 5).** Migration 4: a `BEFORE INSERT` trigger aborts when `NEW.id` already exists (INSERT OR REPLACE, REPLACE, upsert); every connection sets `recursive_triggers=ON`. The guarantee is **application/SQL-level append-only; a same-user program controlling the DB file is out of scope (D27).**
- **S3-4 (section 7).** Each self-check part is wrapped: an exception is that part's failure (`error`) and a degraded health row is written; a scheduler-level error in the self-check job writes `degraded, error=<type>`; the heartbeat reads only the newest health row.
- **S3-5 (section 7).** `mount.locate` returns the uniquely detected AITOOLS volume; the watched root moves onto its current letter unless the configured root is already on that letter or on that same volume (GUID and serial). Nothing is read with zero or several AITOOLS volumes.
- **CLI flake.** Root cause: `PRAGMA journal_mode=WAL` on a brand-new file fails at once with "database is locked" while another opener is in its first write (no busy wait). `db.Store` retries it for at most 30 s. Stress: 16/200 failures before, 0/200 after (`40_TESTS/stress_first_access.py`).
