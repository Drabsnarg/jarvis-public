# Jarvis dashboard (D17, D37, D45-D49)

## Current reference — 2026-11-02

Start with the [root README](../../README.md) and
[engineering/access guide](../../10_DOCS/ENGINEERING_GUIDE.md). The
[v1.1.6 independent installed audit](../../60_AUDIT/AUDIT_20261102_remote_gui_installed.md)
records healthy private HTTPS on **9443**, through backend `127.0.0.1:8766`;
local administration remains `127.0.0.1:8765`. Source capability is enabled,
persistent private defaults are off, and other deferred integrations remain off.
Earlier "dormant" / "activation blocker" paragraphs below are historical and are
superseded by CJ's recorded same-user trust decision and later release evidence.
No fresh production observation or physical-phone acceptance is claimed here.

Use Python **3.12** for the supported release/test workflow (the standalone GUI
launcher still accepts 3.10+). Use a spare development port and leave JARVIS_HOME
unset to avoid attaching a checkout server to production data. The commands below
show earlier default-port examples; do not launch them over an installed service.
Root requirements/audio dependencies are legacy, not required by the manager GUI.

The following feature descriptions and development notes preserve their dated
scope; consult current source route tables and release gates for authority.

Private activation candidate: local Settings and the central Jarvis workspace's AI & model tab expose private setup through the existing guarded API. A distinct production feature gate leaves other integrations disabled; persistent access defaults off. The supervised dashboard owns listener creation, port changes, disable, conflict diagnostics and shutdown. Every save revokes sessions. The private POST allowlist still refuses configuration, approvals, grants, worker controls, credentials and local administration. CJ's accepted same-user localhost boundary supersedes the earlier deployment impact of proxy provenance, without claiming the headers prove Serve. See [current qualification](../../10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md) and [release evidence](../../60_AUDIT/AUDIT_20261101_activation_release.md).

Private-access stabilization (2026-11-01): the separate dormant listener permits authenticated views, Chat send/cancel and display preferences. All administrative/approval mutations remain local-only. Browser sign-out is independent of disabled configuration. Production startup/configuration gates remain unchanged. Proxy provenance is an unresolved activation blocker; [qualification plan](../../10_DOCS/PRIVATE_ACCESS_QUALIFICATION.md) and [audit evidence](../../60_AUDIT/AUDIT_20261101_private_access.md) record the limits. No Tailscale or installed-service changes occurred.

A loopback dashboard for AITOOLS projects and Jarvis services, with one 3D sphere, a text Board, Chat, Notifications, Agents, Settings and Health. Watched projects remain read-only. Token-protected controls write runtime requests and settings; the core runs agents and model calls. Open in terminal opens an empty shell at a project folder. About Confirm/Edit is a narrow development-checkout-only exception, writing this project's own descriptions file; deployed releases refuse it.

**Current status (2026-10-30):** D37 superseded D17's development-only restriction: the dashboard is a pinned optional supervised service in qualified releases. D45-D49 supply the current UI and controls. [RESUME](../../RESUME.md) is the single current decision/status list; it distinguishes the published release and scoped READY evidence from unverified installed state. The commands below are development launch instructions, not proof of deployment. The older alpha-specific explanations below retain their historical context.

## Run it

```powershell
powershell -ExecutionPolicy Bypass -File T:\010_AITOOLS\JARVIS-ENGINE\30_SCRIPTS\run-gui-alpha.ps1
```

Options: `-Port 8765` (default), `-Root T:\010_AITOOLS` (default), `-NoBrowser` (don't open a browser). Stop it with Ctrl+C.

The script checks that the drive is labelled exactly `AITOOLS` and that Python is 3.10 or newer. It sets `PYTHONDONTWRITEBYTECODE=1` and `GIT_OPTIONAL_LOCKS=0`, runs `python -B -m jarvis_gui` with `20_SRC` on `PYTHONPATH`, and opens `http://127.0.0.1:<port>/` once the port answers. If the port is busy, the server prints a message and exits with code 2.

Without the script:

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; $env:GIT_OPTIONAL_LOCKS='0'; $env:PYTHONPATH='T:\010_AITOOLS\JARVIS-ENGINE\20_SRC'
python -B -m jarvis_gui --port 8765 --root T:\010_AITOOLS
```

Requirements: Windows, Python 3.10+ (standard library only), and `git` on PATH. Nothing to install.

## What it shows

- **Host node:** computer name, Python version, free and total space on C: and on the root's drive, the label check, and the server start time.
- **Engine nodes (honest empty states):** "Supervised services: see the sphere" and "Model calls: none yet (built, and switched off until you turn them on)" (Step 2 built the engine side; the Board does not read the call log).
- **The sphere (D45, 2026-10-29; replaces the Step 3 network view, the D33 holosphere and the D42 holoscape).** One 3D view (three.js, vendored: 10_DOCS/THIRD_PARTY.md) fills the page. Jarvis is at the centre and five groups sit round it: AITOOLS, AI brain, Prospecting manager, Core services, Agents. A closed group shows its members' state counts. Drag to orbit, scroll to zoom, click to focus (a group also opens or closes), double-click for the part's overlay. Edit layout drags parts in 3D onto the grid; each drop is saved (POST /api/sphere/layout). Lines light only for new action-log rows from /api/runtime/events. The data comes from /api/runtime (runtime.py; the display tree in sphere.py). The six side tabs (Jarvis Chat, Notifications, Board, Agents, Settings, Health) open beside it; the Board lists every part as text. Design: 10_DOCS/SPHERE_DESIGN.md. Try it with `python -B 40_TESTS\demo_fullrun.py` (made-up data in a disposable folder).
- **One node per workspace:** every direct subfolder of the root that contains `.git`. `00_SHARED` is shown as `shared`. Each node has a status colour, a plain whose-turn badge ("Codex's turn", "Claude Code's turn", "Your turn", "Idle", or "Turn unclear" for a tie) and the first sentence of the plain-English summary (cut at about 110 characters).
- **Needs-you inbox (D20)** at the top of the page, collapsible: every "needs from CJ" item across all projects, grouped by project, each with its source label ("from RESUME.md" or "from the handoff") and a link that opens that project's panel. At most 100 items, then "+N more". It says "Nothing needs you right now" only when every project was read and none has items; otherwise it says how many projects couldn't be read. A card with items shows a small "N need you" badge.
- **Side panel, plain-English first (D19, D20).** Click a node. In order:
  1. **What happened** (expandable, open): 2-3 sentences. If `RESUME.md` has a `PLAIN SUMMARY:` field, it is shown verbatim. Otherwise the sentences come from templates in `plain.py` (no model calls), built only from the data below; a missing field drops its clause.
  2. **Decisions made** (expandable, closed; only if there are items): the bullets of RESUME's `DECISIONS (plain):`, each with a link that opens RESUME.md in the viewer.
  3. **What it needs from you** (expandable, open; only if there are items): the bullets of RESUME's `NEEDS FROM CJ:`; if RESUME has no such field, the CJ-questions section of the newest handoff only, labelled "from the handoff". That section's heading must be exactly one of (case, emphasis and a trailing colon ignored; a curly apostrophe, as in "CJ’s", counts as a straight one, CJ 2026-10-19): "Needs CJ decision", "Needs CJ decisions", "Needs CJ's decision", "Needs CJ's decisions", "Decisions for CJ", "Known issues / decisions for CJ", "Questions waiting for CJ", "Questions waiting for CJ (not blocking)" (CJ, 2026-10-18; `plainfields.HANDOFF_HEADINGS`). Generic headings and suffix variants are never read. Each list shows at most 20 items, then "+N more". Items are copied from the file, never made up (`plainfields.py`).
  4. **Your move** (`plain.move_view`): one "Your move:" line when there is a move; hidden when the PLAIN SUMMARY already says "your move" (the **Open in terminal** button then sits under the summary); "Nothing for you to do here right now." only for a confirmed idle state (owner "none", or `00_SHARED`); otherwise "Couldn't tell what's next." with the plain reason.
  5. **Alerts** in plain words, each with one fix.
  6. **Documents:** RESUME, newest handoff, newest audit (with their topics) and README, shown as rendered text.
  7. **Recent commits.**
  8. **Details (raw data)**, collapsed: every raw field below. Nothing was removed; the jargon just lives here.
- **Raw fields (under Details):**
  - `RESUME.md` fields: Updated, STAGE, LAST COMPLETED STEP, NEXT SINGLE ACTION AND OWNER, PLAIN SUMMARY. A missing field shows `not found`. A label with no value and no following lines shows `(empty)`.
  - The newest file in `50_HANDOFF` and in `60_AUDIT`, chosen by the commit time of the commit that added it. Its time for every comparison is the commit time of the last commit that **changed** it (`git log -1 -- <file>`; audit M4). A file that was never committed uses its file time and is marked as such.
  - The audit verdict from the "Verdict" line: `READY`, `READY WITH MINOR FIXES`, `NEEDS CORRECTIONS`, `NOT READY`, or `unparsed`. For a committed audit it is read from the **committed** version (the blob of the commit that last changed it, `git cat-file`; audit S1), the same policy as RESUME, so an uncommitted verdict edit never changes whose turn it is (it only raises the uncommitted-changes alert). A never-committed audit is read from the file. The document viewer always shows the file as it is now, with a "Working copy" note when it differs from the committed version.
  - Whose turn (`collect.decide_turn`, D20 Default #1), and which method was used:
    1. If `70_LOGS/STATUS.json` (`aitools-status/1`) exists and its recorded HEAD, branch, index and loop-file fingerprints still match, its `turn.owner` is used.
    2. Otherwise, RESUME's owner, if its next-action field changed in a commit **strictly** newer than the newest handoff's and audit's last-change commits. The owner is read from the **committed** RESUME (`git cat-file`), so uncommitted edits never count: an explicit "Owner: X" on a top-level item, else the one name that starts the value or its top-level bullets. Only top-level items count; relative indentation is kept, so a nested sub-bullet naming someone else is a subordinate task (audit S2). Several top-level owners, or an owner Jarvis does not know, fall back to file order with the reason in the method. The change commit is found by comparing that field commit by commit (up to 50 commits back), as (nesting level, words) per item: re-wrapping is not a change, moving an item between levels is.
    3. Equal time (CJ, 2026-10-18): RESUME's owner wins only when its owner-change commit **is** the newest handoff's last-change commit (one session snapshot); an audit tied at that time must be in that same commit too. Different commits at the same second keep the shared owner if they agree, otherwise "unknown" ("Turn unclear"). An equal time never implies the same commit, and a commit that edits only other RESUME fields never moves the owner-change commit.
    4. Otherwise file order: handoff newer than audit = Codex; audit newer with `NEEDS CORRECTIONS`, `NOT READY` or `READY WITH MINOR FIXES` = Claude Code; `READY` = CJ; unparsed verdict = CJ; neither file = unknown.
  - Git: branch, uncommitted file count, ahead/behind the local tracking ref ("as of the last fetch"), and the last 10 commits.
  - Alerts, each with one fix:
    - RED: drive label mismatch; newest audit `NEEDS CORRECTIONS` / `NOT READY`; project unreadable.
    - AMBER: uncommitted changes; unpushed commits; RESUME "Updated" older than 7 days; no remote; a document or folder skipped by the containment guard (a link, or over 512 KB).
  - The document viewer escapes HTML before formatting.
- **Top bar:** plain counts in the overall colour (for example "2 need fixing · 3 need a look · 9 all good"), last refresh time, a Refresh button, a 30-second auto-refresh, and a light/dark toggle.

## v0.2 additions (D26, 2026-10-19)

- **About** (`about.py`): one or two sentences on what each project is for. Source priority: a RESUME `ABOUT:` field (upper case, start of a line); then JARVIS-ENGINE's own `10_DOCS/PROJECT_ABOUT.json` (drafted by Claude Code, shown with a "draft" tag until CJ sets `"confirmed": true`; read-only, plain file only, 64 KB cap); then "No description yet." Shortened on cards, in full on the project page.
- **Stage bar** (`plain.stage`): Plan -> Build -> Audit -> Fix -> Ready. Newest handoff newer than the newest audit = Audit; newest audit asked for fixes = Fix; approved = Ready; otherwise the first word of RESUME's `STAGE:`; otherwise "stage unknown", greyed. Never guessed.
- **Filters, search, sort** (`static/filters.js`, pure functions also run by a Node test): chips "Needs me" (your turn, or it lists something for you), "Codex's turn", "Claude Code's turn", "Idle", "Turn unclear" (any selected chip matches); search over name and About (every word must match); sort by last activity, name or needs-me count. The choice is kept in the browser's localStorage (inside try/catch).
- **Project page:** About, stage and whose turn, Open in terminal and **Copy path** (clipboard only), What happened (with the move), What it needs from you, Decisions made, alerts, the **Activity** timeline, and every handoff and audit.
- **Timeline** (`timeline.py`): every handoff and audit the guard lists (at the time of the commit that added it) plus the last 30 commits (`git log -30 --name-only`), newest first, at most 40; a commit that added a handoff or audit is folded into it. Only real records; only the newest audit's result is stated. Items that point at an allowed document open it in the safe viewer, as it is now.
- **Recent activity:** the newest 20 events across all projects, in a collapsible strip under the inbox.
- **Named documents:** `/api/file?project=<id>&doc=handoff|audit&name=<file>` serves one file only if that exact name is in the guard's own list of that folder; any other name, any name for `resume`/`readme`, or an extra parameter is a 404.
- **Writing rule 11 (D25 #11):** generated text says what happened and what it means, outcome first, never how Jarvis works inside. `plain.banned_words()` now also refuses rule 11's jargon (`plain.RULE11_WORDS`: commit, blob, parsing, SHA, schema and similar).
- Polish: hover states, a sliding panel, status accents; all motion is switched off under `prefers-reduced-motion`. No CDN, no new launcher ("Open folder in Explorer" is not approved).

## Plain-English rules (`plain.py`)

- Lead with what happened and a relative time ("about 2 hours ago"), then what it waits on and who, then one "Your move:" line.
- File names become topics: `HANDOFF_20261018_phase1-write-status.md` -> "phase 1 write status".
- Never in generated text: STATUS.json, stale, derived, staging, porcelain, HEAD, ref, tracking, verdict, parse, unparsed (whole words, any case; `plain.banned_words()`). A topic that would contain one becomes "its latest work".
- Templates: handoff newer than audit (Codex's turn); audit NEEDS CORRECTIONS / NOT READY; READY WITH MINOR FIXES; READY; an audit whose result can't be read; no activity; `00_SHARED`; a tie; read errors.
- A `PLAIN SUMMARY:` written by the agents wins. If it already contains "Your move", no second move line is added. Jarvis's own reading is still shown under Details.

## Open in terminal (the one launcher)

- `POST /api/open-terminal` with `{"project_id": "..."}`. It opens a NEW terminal window at that project's folder. Jarvis types nothing and runs nothing in it (constraint 10's "empty terminal on your click").
- Launcher: `wt.exe -d "<folder>"` if `wt.exe` is on PATH; otherwise `powershell.exe -NoExit -NoLogo` with the folder as its working directory and `CREATE_NEW_CONSOLE`. A folder name containing `;` always uses PowerShell (Windows Terminal treats `;` as a command separator). Started with `subprocess.Popen` and an argument list, never a shell. The GUI's own `PYTHONPATH`, `PYTHONDONTWRITEBYTECODE`, `GIT_OPTIONAL_LOCKS` and `GIT_TERMINAL_PROMPT` are not passed on.
- Guards, in order: `Host` must be `127.0.0.1:<port>` or `localhost:<port>` (else 403); an `Origin`, if sent, must be `http://127.0.0.1:<port>` or `http://localhost:<port>` (else 403); header `X-Jarvis-Token` must equal the per-start token (`secrets.token_urlsafe(32)`, put into the page as a meta tag, compared with `hmac.compare_digest`; else 403); `Content-Type: application/json` (else 415); a body of 1 KB or less (else 400); the drive label (else 409, before the project list is read); a project ID from the server's own list (else 404); right before the launch, the label again and that the folder is a real folder directly inside the root, not a link (else 409); 1 launch per project per 2 seconds (else 429). `GET /api/open-terminal` returns 405.
- Each launch is logged to the console only.

## What it reads

Under the root, read-only: `RESUME.md`, `README.md`, `.md` files directly inside `50_HANDOFF` and `60_AUDIT`, `70_LOGS/STATUS.json`, and `.git/config` (for "has a remote"). It also takes a `stat` of `.git/index` and of the loop files (STATUS.json freshness).

**Containment guard (`guard.py`, audit M1).** Collection and serving read every document above (not `.git/config`) through the same guard: the project folder, the permitted folder (`50_HANDOFF`, `60_AUDIT`, the project root for `RESUME.md`/`README.md`, `70_LOGS` for `STATUS.json`, which is never served) and the file must each be a real entry, not a reparse point (`lstat` plus `FILE_ATTRIBUTE_REPARSE_POINT`, so junctions too). Project discovery skips linked folders. After opening, the path Windows reports for the open handle (`GetFinalPathNameByHandleW`) must still equal `<real root>\<project>\<folder>\<name>`, or the read is refused.

It runs these git commands, always with `GIT_OPTIONAL_LOCKS=0`: `status --porcelain=v2 --branch`, `rev-list --left-right --count HEAD...<upstream>`, `log -10`, `log --diff-filter=A --name-only -- 50_HANDOFF 60_AUDIT`, `log -1 --format=%ct -- <newest handoff/audit>`, `log -51 --format=%H%x1f%ct -- RESUME.md`, and `cat-file blob <sha>:RESUME.md` (usually 2). The wrapper `collect._git()` refuses any subcommand outside `status`, `rev-parse`, `log`, `for-each-ref`, `rev-list` and `cat-file`.

## What it never does

- Never opens a file under the root for writing. No database, no state files, no logs on disk (console only).
- Never runs `git fetch`, `pull`, `commit` or anything that needs the network or changes a repository.
- Never binds anything but `127.0.0.1`. It rejects requests whose `Host` header is not `127.0.0.1:<port>` or `localhost:<port>`.
- Never accepts a file path from the browser. `/api/file` takes a project ID from the server-built list and a document kind (`resume`, `readme`, `handoff`, `audit`). The server picks the file, allows only `.md`, and refuses anything over 512 KB, outside its folder, a reparse point, or reached through a linked project or folder (the containment guard above). Everything else is a 404.
- If the root's drive label is not exactly `AITOOLS`, it shows a red banner and reads nothing under the root. This is checked on startup and on every refresh.
- It does not drive any workspace (constraint 10). The only button that acts is Open in terminal, which opens an empty shell and runs nothing in it.

## Tests

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; $env:GIT_OPTIONAL_LOCKS='0'; $env:JARVIS_GUI_LIVE='1'
python -B -m unittest discover -s 40_TESTS -t 40_TESTS -v
```

- `40_TESTS/test_gui_collect.py`: parsers, whose-turn, alert rules, path guards, fixture git repos in temp dirs, server rejections, busy port.
- `40_TESTS/test_gui_terminal.py`: the open-in-terminal guards (token, Host, Origin, GET, unknown project, rate limit, label), the argument list and launcher choice, with a fake `Popen` (no real terminal is opened).
- `40_TESTS/test_gui_plain.py`: every template, PLAIN SUMMARY priority, topics, relative times, missing fields, and the banned-word check.
- `40_TESTS/test_gui_guard.py`: the containment guard with real `mklink /J` junctions in a temp dir (linked 50_HANDOFF, 60_AUDIT, project folder, RESUME.md, two nested cases), each refused by collection and serving, plus a simulated swap between the check and the open. A RESUME.md file-symlink test skips when the account lacks the symlink privilege.
- `40_TESTS/test_gui_turn.py`: the turn rule on real temp repos with set commit times (corrected audit, unrelated RESUME edit, same-second tie, uncommitted RESUME edit, fresh STATUS.json, unreadable owner), owner parsing, and the move reason.
- `40_TESTS/test_gui_fixpass.py`: the Step 1 fix pass on real temp repos: committed audit verdict vs an uncommitted edit (S1) and the viewer's working-copy note, nested owners and nesting-only changes (S2), and the same-commit tie rule (same SHA, same SHA with the audit, different SHAs at one second, unrelated RESUME edits, owner fallbacks).
- `40_TESTS/test_gui_d20.py`: the D20 parser, the exact CJ-questions heading list (accepted, generic and suffix variants), newest-handoff fallback, no invention, caps, escaping of an HTML/script payload, and the inbox empty-state rule.
- `40_TESTS/test_gui_v02.py` (D26): About priority and the draft tag, the stage bar (including unknown), filter chips, `filters.js` run under Node (skipped without `node`), the timeline on a real fixture repo (no invented events), the all-documents list and named-document refusals behind the guard (with junctions), the feed, escaping and the no-CDN/no-new-launcher checks.
- `40_TESTS/test_gui_live.py`: a smoke test against the real root, the banned-word check on the real summaries and on all D20 text, the real inbox against JARVIS-ENGINE's `NEEDS FROM CJ:`, the rule-11 jargon check over every v0.2 text (About drafts, stage, timeline, feed, document topics), plus the read-only proof. It compares, for every repo, `git status --porcelain`, the `.git/index` LastWriteTime and HEAD before and after, and writes the comparison to `70_LOGS/gui_alpha_readonly_proof_<ts>.txt`. It runs only with `JARVIS_GUI_LIVE=1`, so a plain `unittest discover` (for example a future deploy check on C:) never reaches into T:.

## Known limits

- Windows only (the label check uses `GetVolumeInformationW`).
- Each refresh runs about 9 git calls per repo, in parallel.
- STATUS.json freshness checks HEAD, branch, index and loop files, but not the full worktree digest.
- "Newer" is commit time, not git ancestry, so two documents changed in the same second count as a tie. A handoff and a RESUME owner change committed together are common (3 of 14 repos on 2026-10-18); under the same-commit rule RESUME's owner wins those. Squash, amend, rebase or import can merge or re-time commits, which changes what counts as "the same commit".
- Containment: a file with more than one hard link is refused and left out of document lists. The link count is checked before opening, and again on the open file before and after reading. Which file counts as "newest" can change if a folder changes while it is listed; the file actually read is still checked after it is opened.
- RESUME history: if the next-action field is unchanged for more than 50 commits, its change time is treated as unknown and the turn uses file order.
- The "Verdict" parser takes the first line that starts with "Verdict" (or the line after it) and needs the verdict words in capitals.
- Ahead/behind is only as fresh as the last `git fetch` in that repo; the GUI never fetches.
- The markdown renderer is minimal: headings, lists, tables, code, bold, quotes. Links show as text.
- There is no authentication for reading. Anyone who can reach `127.0.0.1` on this machine can read the same summaries. A local program that can read the page can also read the token and open a terminal; it cannot choose what runs in it.
- A `PLAIN SUMMARY:` is only as current as the last RESUME update; if an audit lands later, the summary can lag until the next session updates RESUME (Jarvis's own reading under Details is always current).
- Templates cover the handoff/audit loop, plus RESUME's owner when it is the newest (D20). A project whose RESUME names several owners at once (for example "- CJ: ..." and "- Codex: ...") falls back to the loop's turn.

## Documentation source contract (verified 2026-10-30)

`about.resolve` reads RESUME `ABOUT:` first (case-sensitive label), then this release/checkout's fixed `10_DOCS/PROJECT_ABOUT.json`, then "No description yet." README text is not a fallback. About text is capped at 400 characters. JSON requires a `projects` object and each accepted entry's string `text`, string `source`, and boolean `confirmed`; the file limit is 64 KiB. A RESUME About is labelled "from RESUME.md" without a draft badge regardless of JSON approval; that display is not CJ confirmation. JARVIS-ENGINE's JSON entry remains `confirmed: false`, with draft provenance.

`collect.parse_resume` takes the first PLAIN SUMMARY and caps it at 800 characters. `plainfields.project_fields` takes the first `DECISIONS (plain):` and `NEEDS FROM CJ:` fields. Bullets end at the next heading, uppercase field or unindented prose; wrapped lines must be indented. Each item is capped at 400 characters, each list at 20 items with overflow counted. Only when NEEDS is absent does it read the newest handoff's first exact recognized CJ heading; an explicit empty/none field suppresses fallback. Arbitrary decision files, tables and README links are not automatically followed.

The single decision register is [RESUME](../../RESUME.md); its dashboard fields are concise projections of the same register. Detailed tables and deferred choices remain available to a human reader. The dashboard source links lead to RESUME, not automatically to every underlying historical source. The watcher reuses the read-only collector and saves summaries capped at 300 characters and only the first five needs at 200 characters each, with a total count, to its runtime snapshot; no model invents missing decisions. Turn ownership uses committed document timing and any fresh STATUS.json, not just current working text. A new handoff and owner field committed together allow the existing same-commit tie rule to apply. Installed dashboards use their own release's JSON fallback, so changing the development fallback alone does not refresh an installed copy.
# System Monitor and complete node routing

The left navigation, dashboard tab and central sphere workspace share `system-monitor.js` and the server's `TelemetryProvider`. Preferences use existing `engine_state`; host sampling is disabled. Generic runtime nodes expose identity and recent event history; synthetic groups and fixed services do not offer AI training. [Complete node/control inventory, architecture, supported metrics, permissions and test limits](../../10_DOCS/HOLOSPHERE_SYSTEM_MONITOR.md).
