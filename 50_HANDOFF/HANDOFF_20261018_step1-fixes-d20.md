# HANDOFF 2026-10-18: Step 1 (D22) - audit fixes M1-M4 and L1, D20-D22 recorded, D20 built

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop).
Responds to: `60_AUDIT/AUDIT_20261018_combined-phase0-close-gui-parity.md` (commit `8d8a8bc`; verdict NEEDS CORRECTIONS; MEDIUM M1-M4, LOW L1; Phase 0 closed).

Preconditions CONFIRMED:
- `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`.
- pwd `T:\010_AITOOLS\JARVIS-ENGINE`, branch `main`, tree clean.
- `git fetch`, `git pull --ff-only` -> `Already up to date`; `git merge-base --is-ancestor 8d8a8bc HEAD` -> exit 0.

Capabilities this session: file read/write, command execution, network (git fetch/push only).
Start HEAD `8d8a8bc`.

Untouched, as the brief required: `main.py`, `core/`, `skills/`, `scripts/`, `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, `30_SCRIPTS`. Check: `git diff --stat 8d8a8bc HEAD -- <those paths>` -> empty. Python stdlib only; nothing installed; no new launcher.

## Summary

| Finding | Status | Commit | Proving test |
|---|---|---|---|
| M1 (MEDIUM) linked ancestors | FIXED | `07acab3` | `40_TESTS/test_gui_guard.py` (8 run, 1 skipped: see M1) |
| M4 (MEDIUM) "newer" meaning | FIXED | `da03b67` | `40_TESTS/test_gui_turn.py` `TurnByLastChange`, `OwnerParsing`, `DecideTurnPure` |
| M2 (MEDIUM) false "nothing to do" | FIXED | `37432a3` | `40_TESTS/test_gui_turn.py` `MoveReason` |
| M3 (MEDIUM) approval contract | FIXED in the plan (D21) | `015db6f` | Document change; the five D21 acceptance cases are written down for Step 3 |
| L1 (LOW) opening sentence | FIXED | `015db6f`, updated `a5e776d` | Document change |
| D20 decisions | #2, #3 APPROVED; #1 replaced by the M4 rule, APPROVED | `015db6f` | - |
| D21, D22 | Recorded | `015db6f` | - |
| D20 build | Built | `41c7968`, `f53d5e6`, `cf489b3` | `40_TESTS/test_gui_d20.py`, `test_gui_live.py` test_6 |
| Docs | GUI README, map rows N19-N21 | `a5e776d` | - |

Checkpoint commits (RESUME progress line only): `d2e9f9c`, `840b84c`, `bfe617d`, `46c5fce`.

## M1: shared containment guard (`07acab3`)

**What changed.** A new module, `20_SRC/jarvis_gui/guard.py`, is the only way collection (`collect.py`) and serving (`server.py`) read a project document.
- Permitted places: `50_HANDOFF/*.md`, `60_AUDIT/*.md`, the project root for `RESUME.md` and `README.md` only, and `70_LOGS/STATUS.json` (read by the collector, never served).
- The project folder, the permitted folder and the file are each checked with `os.lstat`. Any symlink or reparse point (`FILE_ATTRIBUTE_REPARSE_POINT`, which covers junctions) is refused. Then `realpath` must equal `<realpath(root)>\<project>\<folder>\<name>`.
- **After opening**, `GetFinalPathNameByHandleW` on the open handle must still equal that same path; otherwise the read is refused. Off Windows, the fallback compares `fstat` and `lstat` device/inode plus `realpath`.
- Project discovery (`collect.discover_projects`) now checks the reparse attribute explicitly. `DirEntry.is_dir(follow_symlinks=False)` returns True for a junction; I confirmed this on this machine with a probe (see Experiments).
- `server.resolve_project`, `doc_location`, `resolve_doc` and `/api/file` use the guard, and `/api/file` reads through `guard.read_text` (checked after open). The old `server.safe_child` is gone, and `server.NotAllowed` is now `guard.Refused`.
- Collection records each refusal in `p["refused"]` and `p["errors"]`, and raises an amber `doc_refused` alert with plain text ("Jarvis skipped part of this project's notes: a file or folder is a link, or too big to read.").
- A RESUME over 512 KB used to raise inside `collect_project` and fail the whole project. Now it is refused like any other document, and the rest of the project is still read.

**Tests** (real `mklink /J` junctions in a temp dir; `<tmp>/root` is the observed root and `<tmp>/outside` holds files containing `OUTSIDE-SECRET`):

| Case | Collection | Serving |
|---|---|---|
| `p_handoff/50_HANDOFF` -> outside folder | handoff None, refused, alert, no secret in project JSON | `/api/file?...&doc=handoff` 404, no secret |
| `p_audit/60_AUDIT` -> outside folder | same | same (`doc=audit`) |
| project folder `linked` -> outside repo | not discovered; `guard.project_dir` refuses; `collect_project` errors without the secret | `doc=resume` 404 |
| `RESUME.md` as a reparse point (a directory junction named RESUME.md) | `resume_present` False, refused | `doc=resume` 404 |
| nested (a): `50_HANDOFF` -> a real folder INSIDE the same project | refused (still a link, though contained) | 404 |
| nested (b): `60_AUDIT` -> `<tmp>/hop` (a junction) -> outside | refused | 404 |
| whole snapshot and `/api/workspaces` | no `OUTSIDE-SECRET` anywhere; the normal project `p_ok` still works | `p_ok` handoff 200; `p_handoff`'s real RESUME 200 |
| swap between the check and the open (simulated: `guard._open` patched to open the outside file) | `Refused("...moved outside its folder while it was being opened")` | - |
| `RESUME.md` as a real **file symlink** | **SKIPPED**: `os.symlink` fails with `[WinError 1314] A required privilege is not held by the client`. The account has no symlink privilege (no admin, no Developer Mode). Not faked. | - |

The fixtures remove the junctions with `os.rmdir`, which removes only the link. `tearDownClass` asserts that every outside file still exists. A scan after the runs found no leftover fixture folders in `%TEMP%`.

**TOCTOU: what remains under concurrent local modification (honest note).**
- The file that is actually read is checked on its open handle. If any component is swapped for a link between the check and the open, the handle's final path differs and the read is refused. So the bytes returned always come from a regular file that, at open time, lived at `<real root>\<project>\<folder>\<name>`.
- Remaining: (1) **Hard links.** A hard link is an ordinary directory entry, so an outside file hard-linked into `60_AUDIT` (same volume only) is read like a normal file. The guard does not check `st_nlink`. (2) **Which file is "newest"** can change if the folder changes while it is listed; that is a choice among contained files, not an escape. (3) Between the check and the open, a contained file can be replaced with different contained content. (4) The root itself (`T:\010_AITOOLS`) is operator-configured and only resolved, not checked for links. (5) `.git/config` (has-a-remote) and the `stat`-only loop-card fingerprint do not go through the guard; they are not documents and are never served. (6) The non-Windows fallback (inode compare) is weaker and is not tested here.

## M4: whose turn by last content change (`da03b67`)

**What changed** (`collect.py`):
- Newest handoff/audit: still **chosen** by add time (as before). Their **time** for every comparison is now `git log -1 --format=%ct -- <file>`. The raw fields keep `added`, and the Details line now says "last changed in git".
- RESUME: `resume_owner_claim` reads `git log -51 --format=%H%x1f%ct -- RESUME.md`, then `git cat-file blob <sha>:RESUME.md` for each commit, newest first. It parses `NEXT SINGLE ACTION AND OWNER` (or `NEXT SINGLE ACTION`; any case, bold allowed) and returns the time of the last commit where that field's value changed (whitespace-only edits do not count). It uses committed text only, so **uncommitted edits never count**. If the field is unchanged for more than 50 commits, the time is unknown and file order applies.
- `parse_owner`: an explicit "Owner: X" (or "owner is X") wins. Otherwise it takes the one known name (CJ, Codex, Claude Code/Claude) that starts the value or a top-level bullet. Several different names, or an owner marked but unknown, give None.
- `decide_turn` (pure), in precedence order:
  1. a fresh STATUS.json;
  2. RESUME's owner, if its field changed **strictly** after the newest handoff's and audit's last-change times;
  3. a same-second tie that disagrees -> `unknown` ("Turn unclear"); a tie that agrees keeps the owner;
  4. otherwise file order (an unreadable owner falls here, D20 #2, with the reason in `method`).
- `cat-file` was added to the `_git` read-only allowlist.
- `plain.py`: when the turn comes from RESUME: "The project notes say it's your/Codex's/Claude Code's turn." For a tie: "The project notes and the newest handoff or audit were saved at the same moment and name different people. Jarvis can't tell whose turn it is."

**Deviations from the brief's wording, for CJ to confirm** (also recorded in map D20 Default #1 as builder's notes):
1. **Not `git log -G`.** I probed `-G` first: with `--regexp-ignore-case` it does find the label line case-insensitively and ignores unrelated edits (Experiments, 2). But it only sees lines that match the pattern. Eight of the 14 repos write the owner as bullets under an empty `NEXT SINGLE ACTION AND OWNER:` label (CHESS-COACH, HALLOWELLHOUSE, PILOT-WOL, PRACTICE, REAL ESTATE WHOESALE, RELAY, TECH-RESOURCES, TEST01); one is TECH-RESOURCES, the case D20 was meant to fix. There, `-G` would report the label's age, not the owner's. The commit-by-commit field comparison sees those bullets and still ignores unrelated edits (tested both ways).
2. **An agreeing tie keeps its owner.** Only a disagreeing tie is "Turn unclear".
3. **Uncommitted new handoff/audit files** still use their file time (alpha behaviour, labelled "not committed: file time"). Edits to committed files never count.

**Tests** (`40_TESTS/test_gui_turn.py`, real temp repos with set commit times):
- `test_t1_t2_t3_corrected_audit_wins`: audit added t1, RESUME owner changed t2, audit corrected t3 -> Claude Code (the audit wins). It also asserts that the add time t1 < t2, the case the old rule got wrong.
- `test_unrelated_resume_edit_does_not_elevate`: a STAGE edit plus a prose line naming the field leaves the owner time at t0. A later bullet-only change does count (t3 -> CJ).
- `test_equal_second_tie_is_turn_unclear`: new handoff and RESUME naming CJ in one commit -> `unknown`, label "Turn unclear". `test_equal_second_tie_that_agrees_keeps_the_owner`.
- `test_uncommitted_resume_edit_is_ignored`: the committed owner is used, and the uncommitted-changes alert is present.
- `test_fresh_status_json_wins` (over a newer RESUME owner).
- `test_unreadable_owner_falls_back_to_file_order`, `test_handoff_vs_audit_uses_last_change_too`, `test_resume_owner_newer_wins`.
- `OwnerParsing` (14 cases taken from the real repos' formats) and `DecideTurnPure`.

**Live effect, read-only, 2026-10-18 (all 14 repos):** TECH-RESOURCES no longer reads "Codex's turn". It now reads "Turn unclear", because its handoff and its RESUME owner change were committed together and disagree. CUTROOM and DESKTOP-SORT tie the same way. RELAY now reads "Your turn" from its RESUME. Under the strict rule, ties are common; see Needs CJ decision.

## M2: explicit move reason (`37432a3`)

- `plain.generate` returns a reason with every move: `given`, `idle_confirmed`, `unknown` or `error` (plus a plain `why`). `describe` sets `in_summary` when the PLAIN SUMMARY already contains "your move".
- `plain.move_view(move, reason, why)` (pure) decides the section:
  - `move`: the "Your move:" line;
  - `hidden`: in_summary. The section is not drawn, and the Open in terminal button moves under the summary;
  - `idle`: "Nothing for you to do here right now." Only for owner `none` or the shared project;
  - `unclear`: "Couldn't tell what's next." plus the reason ("This project has no handoff or audit yet.", "The project notes don't say whose turn it is.", or "Reason: <error reason>.").
- `app.js` only renders `move_view`. It falls back to "Couldn't tell what's next." if the field is missing, never to "nothing to do".
- Tests (`MoveReason`): every reason through `move_view`; the **current JARVIS-ENGINE RESUME** (its PLAIN SUMMARY contains "Your move" -> `hidden`; asserted not `idle`); an **unreadable-project fixture** (fake `.git`) -> `unclear` with "Reason: ..."; only confirmed idle says nothing to do; a handoff/audit tie still gives a move.

## M3 + D21, L1, D20 decisions, D22 (`015db6f`; `a5e776d`)

In `10_DOCS/OPENJARVIS_PARITY_MAP.md`:
- **D20 Default:** #2 and #3 marked APPROVED by CJ 2026-10-18. #1 replaced by the M4 rule, marked APPROVED, with the three builder notes above. #3's GUI label says "from the handoff" and notes "Only the newest handoff is read; older handoffs are not." That is the audit's requested disclosure.
- **D21 Standing grants vs per-action approval:** the three grants; the per-action list; inheritance; durable kill switch; healthy-only heartbeat; credentials; constraint 10 unchanged; the five acceptance cases with the builder's wording of each expected result. Under "Still open", the audit's Part 2 details that D21 does not settle (approval binding/expiry/replay, phone fail-closed, resume authority, cap unit/window/reservation, key-entry details, constraint-10 path checks).
  - D13, D14, D15 and D18 each gained a D21 line.
  - D18's line includes a builder's reading, labelled as such: a child's cap counts against the parent's ceiling, quoting the audit.
  - Rows 1, 33, N4, N5, N7, N8, N9, N10, N11 and N14 name D21 in their Decision cell.
- **D22 Build cadence:** the five steps, "audits are never skipped", and the builder's (undecided) notes: which old section 4 items D22 does not name, the key store needed by step 2 (HYPOTHESIS), the first-deploy gap by step 4, and C1 still open for step 2.
  - Section 4 is retitled "replaced by D22 (earlier proposal kept for reference)", with a change note.
  - The section 3 intro says "Step n" is the old order. Rows D22 names also say "D22 step k".
  - 6.17 is updated.
- **L1:** the opening now says that only the GUI alpha (D17) is built, with D19 and (after `a5e776d`) the D20 build, that it satisfies no phase gate, and that everything else is plan. Phase 0 is recorded as closed.
- Unchanged: D1-D12, D16, D17, D19 and the 55-row count (KEEP 2 / ADAPT 24 / DROP 7 / NEW 22).

## D20 build (`41c7968`, `f53d5e6`, `cf489b3`)

- **Parser** `20_SRC/jarvis_gui/plainfields.py`:
  - Reads RESUME's `DECISIONS (plain):` and `NEEDS FROM CJ:`: bullets until the next field (an uppercase label or one of the three D20 labels) or a heading. Unindented plain text also ends the list.
  - A value on the label line is the first item. Wrapped lines and sub-bullets join their item; code blocks are skipped; `**` and backticks are removed. Items are capped at 400 characters, then "…". CRLF, BOM and case are tolerated.
  - "none"/"nothing"/"n/a" give no item. A field that is present but empty means "nothing", so the handoff is not consulted.
  - Fallback for needs only: the `Needs CJ decision` section (heading, any case, singular/plural/"CJ's") of the **newest** handoff, read through the guard and labelled "from the handoff".
  - 20 items per list, with `total`/`more`. `collect_project` sets `fields_ok=False` if a source could not be read (refused, OSError, linked handoff folder).
- **UI** (layout, colours and document links unchanged; new CSS uses the existing tokens):
  - Panel: "What happened" (`<details>`, open); "Decisions made" (closed, only with items; each item has "Open RESUME.md", which uses the existing `/api/file` viewer); "What it needs from you" (open, only with items; the link opens RESUME or the handoff). Then Your move, Alerts, Documents, Recent commits, and raw Details (collapsed, at the bottom).
  - Card: "N need you" badge.
  - Top of page: a collapsible "Needs you" inbox, grouped by project. Each item shows its text, "<project> · <source label>" and an "Open project" link; the project name is also a link. Caps: 100 items, with "+N more" per project and overall.
  - "Nothing needs you right now." appears only when every project was read and none has items. Otherwise: "N project(s) couldn't be read, so their items may be missing." If the drive check fails: "Jarvis couldn't read the projects, so it can't list what needs you."
  - All strings come from `plain.py`. Item text is inserted only with `textContent`; the one `innerHTML` in app.js is still the escaping markdown viewer (asserted by test).
- **What the inbox shows right now (live, CONFIRMED by test_6 output):** 4 items, all JARVIS-ENGINE, "from RESUME.md":
  1. Relaunch the GUI and look at the new Needs-you inbox and the three sections in a project panel. Say whether they read well.
  2. Decide the tie rule: when a handoff and RESUME are saved in the same commit and name different people, should RESUME's owner win instead of "Turn unclear"? Today 3 of 14 projects show this tie.
  3. Confirm how RESUME's owner change is found: by comparing the next-action field commit by commit, so owners written as bullets count (the brief suggested git's label-line search, which misses those).
  4. The old experiment files in %TEMP% may now be deleted, since Phase 0 is closed (one command per folder in 50_HANDOFF/HANDOFF_20261018_phase0-close-and-d20.md, Needs CJ decision 1).

  `unreadable=0`, so no warning line. No other repo has `NEEDS FROM CJ:`, and no other newest handoff has a `Needs CJ decision` heading. Some use other headings: CHESS-COACH "Known issues / decisions for CJ", CUTROOM "Questions waiting for CJ (not blocking)". The spec names only the exact heading, so they are not read (see Needs CJ decision).
- **Tests** `40_TESTS/test_gui_d20.py` (23):
  - parser (fields present, missing, mixed case/markdown labels, CRLF+BOM file, bullets ending at the next field or heading, inline value, numbered items with a code block, present-but-empty);
  - handoff fallback (newest only; an older handoff's items never appear; skipped when RESUME has the field; heading variants);
  - no invention (sections dropped; items are substrings of the file; every generated D20 string and the six JS titles pass the banned-word and leak checks);
  - caps (25 -> 20 + "+5 more"; 6x25 -> 100 shown with every item accounted for; a cut inside a project);
  - escaping (`<script>alert(1)</script><img src=x onerror=alert(2)> & "quotes"` in DECISIONS and NEEDS stays verbatim in the fields, dropdowns and inbox JSON from a real server; CSP has `script-src 'self'` and no `unsafe-inline`; `renderInbox`/`listDropdown` have no innerHTML and use `el()`, which sets `textContent`);
  - the inbox empty-state rule, including a real broken-project fixture.
- **Live** (`test_gui_live.py` test_6): the inbox's JARVIS-ENGINE items equal a fresh guarded parse of its RESUME. 28 new D20/move texts (and JARVIS-ENGINE's own items) pass the banned-word and None/not found/undefined checks.

## Test results (CONFIRMED, machine CJ, Python 3.12.10, PS 7)

Command: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS` with `GIT_OPTIONAL_LOCKS=0`, `PYTHONDONTWRITEBYTECODE=1`. Full outputs: `70_LOGS/step1_suite_nonlive_20261018.txt`, `70_LOGS/step1_suite_live_20261018.txt` (gitignored, local).

| Run | Final lines | `$LASTEXITCODE` |
|---|---|---|
| `JARVIS_GUI_LIVE` unset | `Ran 152 tests in 47.605s` / `OK (skipped=8)` (7 live + the symlink test) | 0 |
| `JARVIS_GUI_LIVE=1` | `Ran 152 tests in 66.537s` / `OK (skipped=1)` (the symlink test) | 0 |

152 = 102 earlier + 50 new: guard 9, turn 15 (11 turn/owner/precedence + 4 move-reason), D20 23, plain 1 (`doc_refused`), collect 1 (root-folder names), live 1.

**Read-only proof: IDENTICAL**, CONFIRMED by the live run. `70_LOGS/gui_alpha_readonly_proof_20261018-183037.txt` covers all 14 repos (HEAD, `git status --porcelain`, `.git/index` LastWriteTime before and after). JARVIS-ENGINE carried this session's uncommitted RESUME.md during the run; its status was the same before and after. No `__pycache__` in the repo.

## Experiments run this session (standing rule)

All in this session's scratchpad, `C:\Users\Drabsnarg\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\f01c091b-12d1-42e3-a90a-f07dfda40225\scratchpad\` (`$SP`), with `python -B`:
1. `$SP\probe_links.py`: made `%TEMP%\jx-probe-<random>` with a file, a file symlink attempt (failed: WinError 1314), a folder and a `mklink /J` junction. It printed lstat attributes and `DirEntry.is_dir(follow_symlinks=False)` -> True for the junction, then removed everything. CONFIRMED gone.
2. `$SP\probe_git_g.py`: a temp git repo `%TEMP%\jx-gitg-<random>` with two commits. `-G` is case-sensitive alone and matches with `--regexp-ignore-case`, and an unrelated edit is not matched. Its own cleanup failed on read-only git objects; I removed the folder with a chmod-on-error `rmtree` (`removed ... True`).
3. `$SP\make_m4_only.py`: wrote M4-only versions of `plain.py`, `app.js` and `test_gui_turn.py` into the repo, so M4 and M2 could be separate commits. The final versions were saved first in `$SP\final\` and copied back after the M4 commit. A first cut also dropped `banned_words()`; I caught it in the diff before committing and regenerated.
4. `$SP\map_rows.py`: changed the Decision/Phase cells of 14 named map rows, asserting each old value.
5. One read-only live run of the collector over `T:\010_AITOOLS` (the GUI's normal reads), to see the new turn result per repo.

Test fixtures live only in `tempfile.TemporaryDirectory()` and are cleaned up. A `%TEMP%` scan after the runs found none left. The `%TEMP%` P1, T-db1 and T-m3 evidence was not touched.

## Files touched

- New: `20_SRC/jarvis_gui/guard.py`, `20_SRC/jarvis_gui/plainfields.py`, `40_TESTS/test_gui_guard.py`, `40_TESTS/test_gui_turn.py`, `40_TESTS/test_gui_d20.py`, this handoff.
- Changed: `20_SRC/jarvis_gui/collect.py`, `server.py`, `plain.py`, `static/app.js`, `static/app.css`, `static/index.html`, `README.md`; `40_TESTS/test_gui_collect.py`, `test_gui_plain.py`, `test_gui_live.py`; `10_DOCS/OPENJARVIS_PARITY_MAP.md`; `RESUME.md`.
- Local only (gitignored): `70_LOGS/step1_suite_nonlive_20261018.txt`, `70_LOGS/step1_suite_live_20261018.txt`, `70_LOGS/gui_alpha_readonly_proof_20261018-183037.txt`.

## CONFIRMED vs UNVERIFIED

- **CONFIRMED (ran it, saw it):**
  - the preconditions;
  - both suite runs and their exit codes;
  - the read-only proof (IDENTICAL);
  - all six real junction cases refused by collection and serving;
  - the simulated post-open swap refused;
  - junction `is_dir(follow_symlinks=False)` = True on this machine;
  - the M4 cases on real repos;
  - the live turn results named above;
  - the live inbox items;
  - `node --check app.js` exit 0 (syntax only);
  - protected paths unchanged;
  - no leftover fixtures or `__pycache__`.
- **UNVERIFIED:**
  - **Browser rendering** of the dropdowns, card badge, inbox and the hidden/unclear move section. No browser was used this session. Settle: CJ relaunches the GUI (`30_SCRIPTS/run-gui-alpha.ps1`), looks at the inbox and opens JARVIS-ENGINE's panel; also check that no console errors appear.
  - **RESUME.md as a real file symlink** (skipped, privilege). Settle: run `python -B -m unittest test_gui_guard.ResumeSymlink` from `40_TESTS` in an elevated shell or with Developer Mode on.
  - The non-Windows fallback in `guard.read_bytes` (not run).
  - D21 and D22 are plan text; nothing enforces D21 yet (Step 3).

## Known issues and limitations

- Same-commit ties are common, so under the approved strict rule several repos read "Turn unclear" (TECH-RESOURCES, CUTROOM, DESKTOP-SORT today). JARVIS-ENGINE will too after this handoff commit: the handoff (file order: Codex) and RESUME's "Owner: CJ to dispatch" land in the same commit.
- The containment-guard limits listed under M1 (hard links, newest-file choice, root not checked, non-Windows fallback).
- The owner parser knows only CJ, Codex and Claude Code/Claude. A RESUME naming two owners falls back to file order (HALLOWELLHOUSE, PILOT-WOL, REAL ESTATE WHOESALE, TEST01 today).
- The RESUME history walk stops after 50 commits without a change (the time is then unknown and file order applies).
- The handoff fallback matches only the "Needs CJ decision" heading named by D20 #3.
- Suite time grew from about 8 s to about 48 s (non-live), mostly because of the git commits in the turn fixtures.

## Needs CJ decision

1. **Tie rule.** Should a same-commit tie let RESUME's owner win (RESUME is written last in a session), instead of "Turn unclear"? Today: 3 of 14 repos, and JARVIS-ENGINE after this commit.
2. **Confirm the three D20 #1 implementation notes** (map D20 Default): field comparison commit by commit instead of `git log -G`; an agreeing tie keeps its owner; the newest file is chosen by add time and compared by last change.
3. **Handoff headings.** Should the needs fallback also read headings like "decisions for CJ" or "Questions waiting for CJ"? Suggestion only, not built.
4. **Leftover `%TEMP%` evidence** (P1, T-db1, T-m3): Phase 0 is closed, so it may be deleted with the three commands in `50_HANDOFF/HANDOFF_20261018_phase0-close-and-d20.md`, Needs CJ decision 1.
5. **Still open from earlier:** READY WITH MINOR FIXES = Claude Code's turn; C1 (Claude spawn site vs D22 step 2); the baseline update in AITOOLS-PROTOCOL; map section 6; Phase 0 Q4, Q5, Q7-Q11.
6. **Dispatch the Codex audit** below.

## AUDIT SCOPE FOR CODEX

Range `8d8a8bc..HEAD` (excludes the audit commit itself): `07acab3`, `d2e9f9c`, `da03b67`, `37432a3`, `840b84c`, `015db6f`, `bfe617d`, `41c7968`, `f53d5e6`, `cf489b3`, `46c5fce`, `a5e776d`, and the handoff commit that adds this file.

1. **M1:** Does `guard.py` keep every collected and served document inside the real project and permitted folder, with linked ancestors refused at each component, in discovery, RESUME, README, handoff, audit and STATUS.json reads and in `/api/file`? Is the post-open handle check sound? Is the remaining-TOCTOU note complete and honest? Re-run `test_gui_guard.py` (it creates junctions only under `%TEMP%`).
2. **M4:** Does `decide_turn` implement the approved precedence? Is the commit-by-commit field comparison an acceptable implementation of "the last commit that changed its next-action/owner line" (builder notes 1-3)? Check the t1/t2/t3, unrelated-edit, tie, uncommitted and STATUS cases in `test_gui_turn.py`.
3. **M2:** Can "Nothing for you to do" appear for anything but a confirmed idle state? Check `plain.generate`, `move_view` and the `app.js` branch.
4. **M3/D21, L1, D20 decisions, D22** in `10_DOCS/OPENJARVIS_PARITY_MAP.md` (diff `8d8a8bc..HEAD -- 10_DOCS/OPENJARVIS_PARITY_MAP.md`): do the D21 rules and acceptance cases resolve M3 without weakening constraint 10 or adding a launcher? Do D13/D14/D15/D18 and the rows reference D21 consistently? Is section 4's replacement by D22 recorded clearly? Is the L1 sentence accurate?
5. **D20 build:** the parser and fallback (`plainfields.py`), the inbox and empty-state rule (`plain.inbox`), the UI (`app.js`, `app.css`, `index.html`), escaping, and the caps. Test command, Codex's call to run: `$env:GIT_OPTIONAL_LOCKS='0'; $env:PYTHONDONTWRITEBYTECODE='1'; python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, then again with `$env:JARVIS_GUI_LIVE='1'` (live, read-only against `T:\010_AITOOLS`, writes its proof to 70_LOGS). Browser rendering is not verified by the builder.
