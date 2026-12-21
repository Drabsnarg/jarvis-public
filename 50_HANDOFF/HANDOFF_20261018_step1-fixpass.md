# HANDOFF 2026-10-18: Step 1 fix pass (S1, S2, S3), tie rule, heading list, D23, D24

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ` (the laptop). Unattended overnight run.
Responds to: `60_AUDIT/AUDIT_20261018_step1.md` (commit `7ae93a9`; verdict NEEDS CORRECTIONS; MEDIUM S1, S2; LOW S3).

Preconditions CONFIRMED:
- `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`.
- pwd `T:\010_AITOOLS\JARVIS-ENGINE`, branch `main`, tree clean.
- `git fetch`, `git pull --ff-only` -> `Already up to date`. `git merge-base --is-ancestor 7ae93a9 HEAD` -> exit 0.

Capabilities this session: file read/write, command execution (PowerShell 7 and Git Bash), network used only for git fetch/push.
Start HEAD `7ae93a9`.

Untouched, as the brief required: `main.py`, `core/`, `skills/`, `scripts/`, `30_SCRIPTS`, `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`. Check: `git diff --stat 7ae93a9 HEAD -- <those paths>` -> empty (CONFIRMED). Python stdlib only; nothing installed; no new launcher; no provider code, keys or `claude` spawn.

## Summary

| Item | Status | Commit | Proving tests |
|---|---|---|---|
| S1 (MEDIUM) uncommitted audit verdict changed the turn | FIXED | `2c25a49` | `test_gui_fixpass.S1CommittedAuditVerdict` (4) |
| S2 (MEDIUM) indentation lost before owner parsing | FIXED | `08c972d` | `test_gui_fixpass.S2Indentation` (5) |
| Tie rule (CJ, 2026-10-18) | BUILT | `6ae17f8` | `test_gui_fixpass.TieRule` (8); `test_gui_turn` same-commit cases (2, updated) |
| Tests for S1, S2, tie rule | Added | `a744066` | 17 tests, real temp git repos |
| Heading list (CJ, 2026-10-18) | BUILT | `3cdf898` | `test_gui_d20.HandoffFallback`: `test_every_accepted_heading`, `test_generic_headings_are_rejected`, `test_suffix_and_prefix_variants_are_rejected`, `test_heading_variants` (updated) |
| S3 (LOW) heading examples not in the newest handoffs | FIXED (in this handoff, see S3) | this commit | read-only scan `70_LOGS/overnight_A2_heading_scan.txt` |
| GUI README | Updated | `bca1b58` | document change |
| Map: D20 approvals, D23, D24 | Recorded | `71c24e9` | document change |

Checkpoint commits (RESUME `OVERNIGHT PROGRESS` line only): `e4aca14`, `3f72929`, `d3f742d`.

## S1: audit verdict from the committed blob (`2c25a49`)

**What changed** (`20_SRC/jarvis_gui/collect.py`):
- `git_last_change(dir, rel)` returns `(sha, %ct)` of the last commit that changed a file (`git log -1 --format=%H%x1f%ct -- <rel>`). The newest handoff and audit now carry `sha` as well as `time`. `git_change_time` remains as a wrapper.
- `committed_text(dir, rev, rel)`: `git cat-file blob <rev>:<rel>` (already on the read-only allowlist), size-capped at 512 KB, BOM and CRLF normalized. `_committed_next_action` now uses it too.
- `_audit_verdict(...)`:
  1. reads the working file through `guard.read_text` first, so a linked or oversized file is refused exactly as before (verdict `unparsed`, `doc_refused` alert);
  2. for a **committed** audit, parses the verdict from the blob at its last-change SHA. It sets `verdict_from = "committed (<sha7>)"` and `working_differs`, which compares the committed and working text after normalization, so a CRLF checkout is not a difference;
  3. for a **never-committed** audit, keeps the labelled file-time policy: verdict from the file, `verdict_from = "file (not committed)"`.
- An uncommitted verdict edit therefore changes nothing in the turn decision or the `audit_problems` alert. The existing `dirty` alert is raised.
- **Viewer** (`server.py`, `plain.py`, `app.js`, `app.css`): `/api/file` still returns the current file. It adds `copy` (`same` / `differs` / `uncommitted` / `unknown`, from `collect.copy_state` against `HEAD:<rel>`) and `copy_note`. The viewer shows the note above the document in amber: "Working copy: this file has changes that are not committed yet. Whose turn it is comes from the committed version." or "Working copy: this file is not committed yet." The note is inserted with `textContent` (`el()`); the only `innerHTML` is still the escaping markdown renderer. Details gains a "Verdict read from" row.

**Tests** (`S1CommittedAuditVerdict`, real temp repos):
- `test_uncommitted_verdict_edit_does_not_change_the_turn`: committed READY gives CJ. Writing NOT READY to the working file, uncommitted, still gives verdict READY, turn CJ, the same audit time, `working_differs` True, a `dirty` alert and no `audit_problems` alert. Committing the edit then gives NOT READY and Claude Code.
- `test_crlf_working_copy_is_not_a_difference`.
- `test_never_committed_audit_keeps_the_file_policy`.
- `test_viewer_shows_the_working_copy_with_a_label`: a real server. `copy` goes `same` -> `differs` (with the current NOT READY text served) -> `uncommitted` for a newer never-committed audit. RESUME reads `same`. The note passes the banned-word check.

## S2: relative indentation kept (`08c972d`)

**What changed** (`collect.py`):
- `_continuation` keeps each line (tabs expanded, right-stripped) and `textwrap.dedent`s the block, instead of `line.strip()`. The audit's example now parses as `'- CJ: decide the plan.\n  - Codex: supporting review after the decision.'`.
- `_items` / `top_level_items`: an item is a bullet line or an unindented line. An indented non-bullet line is a wrapped line and joins the item above.
- `owner_and_reason(text) -> (owner, why)`; `parse_owner` is a wrapper. Only **top-level** items count, for both the explicit "Owner: X" mark and the leading name. An "owner: Codex" inside a nested sub-bullet is ignored; one on a wrapped line of a top-level item counts. Fallback reasons:
  - "it has no next action";
  - "its next action marks several owners (A, B)";
  - "its next action marks an owner Jarvis does not know";
  - "its next action names several top-level owners (A, B)";
  - "its next action names no owner Jarvis knows".

  `resume_owner_claim` passes the reason on, and `decide_turn` shows it in the method ("RESUME.md's owner not used (...)").
- `_same_value` compares `_shape(value)`, a list of (nesting level, words) per item. The level is the rank of the item's indent among the indents used. Re-wrapping or re-spacing is not a change, 2- vs 4-space sub-bullets are the same level, and top-level <-> nested is a change.

**Tests** (`S2Indentation`):
- `test_continuation_keeps_relative_indentation`: also covers a block indented as a whole.
- `test_nested_owner_through_the_full_pipeline`: `parse_resume -> parse_owner` gives CJ. The same text, flat, gives None. A committed temp repo gives `resume_owner` CJ at T2, and the turn is CJ from RESUME.
- `test_owner_mark_in_a_nested_line_does_not_count` (plus the wrapped-line case).
- `test_nesting_only_change_is_detected`:
  - T0 nested: owner CJ at T0.
  - T2 flat (nesting only): no owner, reason "several top-level owners (CJ, Codex)".
  - T3 nested again: CJ, with time T3 and the SHA of HEAD.
  - T4 deeper indent plus a re-wrap: still T3 and the T3 SHA.
- `test_shape`.

## Tie rule (`6ae17f8`)

**What changed:**
- `resume_owner_claim` returns `sha`, the commit that last changed the next-action field. It never moves forward for a commit that changes only other fields.
- `decide_turn`, after a fresh STATUS.json and the strictly-newer rule, at an equal time:
  - RESUME wins (`source: resume`, method "same commit <sha7> as the newest handoff[ and audit]") only when `resume.sha == handoff.sha` (and the handoff's time is that time). An audit tied at that second must have that same SHA.
  - Otherwise, the tie keeps the shared owner if RESUME and file order agree, and is "unknown" (Turn unclear) if they disagree.
  - Equal `%ct` never implies the same commit, and a missing SHA never elevates.
- The two existing `test_gui_turn` cases were updated to the approved rule. `test_equal_second_tie_is_turn_unclear` became `test_same_commit_tie_resume_wins`: one commit holds the handoff and RESUME naming CJ, so CJ wins, labelled "Your turn". `test_equal_second_tie_that_agrees_keeps_the_owner` became `test_same_commit_tie_that_agrees_keeps_the_owner`: owner Codex, source `resume`.

**Tests** (`TieRule`):
- `test_same_sha_resume_wins`.
- `test_same_sha_with_the_audit_in_that_commit_resume_wins`: handoff, audit and RESUME in one commit -> RESUME's owner, method "and audit".
- `test_same_sha_but_an_audit_in_another_commit_at_that_second_is_unclear` (the audit's "do not sweep a same-time audit into the exception").
- `test_different_shas_equal_time_disagree_is_unclear` -> `unknown` / `tie`, label "Turn unclear".
- `test_different_shas_equal_time_agree_keeps_the_shared_owner`.
- `test_unrelated_resume_field_commit_never_elevates`: a handoff plus a STAGE-only RESUME edit in one commit. The owner SHA stays the root commit, and the turn is Codex from file order.
- `test_unreadable_and_multiple_owners_fall_back_with_a_reason`: four cases. Each falls back to file order with its reason in `why` and in the method.
- `test_pure_rule_needs_the_sha_not_just_the_time`: also checks that STATUS still wins first.

**Mutation check** (CONFIRMED, scratchpad script `mutation_check.py`). Each old behaviour was put back with `unittest.mock` and the named test was run:

| Old behaviour put back | Test that caught it |
|---|---|
| working-file verdict | S1 uncommitted test |
| `line.strip()` continuation | nested pipeline test |
| `split()`-only comparison | nesting-only test |
| SHA ignored | same-SHA test |

All four were CAUGHT. No source was changed by this check.

**Live effect, read-only, 2026-10-18** (`70_LOGS/overnight_A_live_turns.txt`, the GUI's normal reads):
- TECH-RESOURCES, CUTROOM and DESKTOP-SORT now read "Your turn" (same commit as their newest handoff). AITOOLS-PROTOCOL reads "Codex's turn" (same commit).
- RELAY reads "Your turn" (strictly newer).
- JARVIS-ENGINE reads "Claude Code's turn" (the audit `7ae93a9` is newest). After this handoff commit it reads "Codex's turn": the handoff is newer than the audit, and this commit does not change RESUME's next-action field (only the progress line), so RESUME is not elevated.
- HALLOWELLHOUSE: "several top-level owners (CJ, Codex)".
- Every committed audit's verdict is read from its blob, and none differs from its working copy.

**Correction to the previous handoff:** it said PILOT-WOL, REAL ESTATE WHOESALE and TEST01 "name two owners". They do not. In each, `NEXT SINGLE ACTION AND OWNER:` is the last line of the committed RESUME, with nothing after it. The value was `(empty)` before and after this pass (checked read-only by parsing their `HEAD:RESUME.md` with the old and the new `_continuation`). The new reason text says "it has no next action". Only HALLOWELLHOUSE names two top-level owners.

## Heading list (`3cdf898`) and S3

**What changed** (`plainfields.py`): the prefix regex (`needs\s+CJ(?:'s)?\s+decisions?\b`, which also matched "Needs CJ decision (2)" and "Needs CJ decision on X") is replaced by `HANDOFF_HEADINGS`. These are exactly the eight whole headings CJ approved: "Needs CJ decision", "Needs CJ decisions", "Needs CJ's decision", "Needs CJ's decisions", "Decisions for CJ", "Known issues / decisions for CJ", "Questions waiting for CJ", "Questions waiting for CJ (not blocking)".
- `is_cj_heading` matches an ATX heading whose whole text, ignoring case, `**`/`__`/`*`/`_` emphasis and a trailing colon, is one of them. A trailing closing `#` run is also ignored, because it is markdown syntax, not heading text.
- Generic headings are never accepted. A curly apostrophe is **not** normalized (the safest reading of "exactly"; see Needs CJ decision).

**Tests:**
- `test_every_accepted_heading`: all 8 headings, each in 7 forms (levels, upper/lower case, bold, italic with a colon, underscores with a colon, closing hashes).
- `test_generic_headings_are_rejected`: 9 headings, including "Known issues", "Questions", "Decisions made", "Recommendations".
- `test_suffix_and_prefix_variants_are_rejected`: 9 headings, including "Needs CJ decision (2)", "Questions waiting for CJ (blocking)", "Decisions for CJ and Codex", "5. Needs CJ decision", plus a non-heading line and a bullet.
- The earlier `test_heading_variants` no longer expects "NEEDS CJ DECISION (2)" to match.

**S3, the real scan result** (read-only: newest handoff by the add-time policy for each of the 14 repos, read through the guard, run with the new list; `70_LOGS/overnight_A2_heading_scan.txt`):
- **Only JARVIS-ENGINE's newest handoff** (`HANDOFF_20261018_step1-fixes-d20.md`, heading `## Needs CJ decision`, 6 items) has a CJ-questions section.
- The other repos' selections match Codex's table: AITOOLS-PROTOCOL, CHESS-COACH, CUTROOM, DESKTOP-SORT, HALLOWELLHOUSE, PRACTICE, TECH-RESOURCES and WIN-BASELINE have none. 00_SHARED, PILOT-WOL, REAL ESTATE WHOESALE, RELAY and TEST01 have no handoff.
- The previous handoff's examples (CHESS-COACH "Known issues / decisions for CJ", CUTROOM "Questions waiting for CJ (not blocking)") are **not** in those repos' newest handoffs. The four extra variants are **prospective**: they match nothing today.
- The durable fix is a `NEEDS FROM CJ:` field in each RESUME. That is a template change owned by **AITOOLS-PROTOCOL**. Widening headings never searches older handoffs.

## Docs (`bca1b58`, `71c24e9`)

- `20_SRC/jarvis_gui/README.md`: committed audit verdict and working-copy note; top-level owners and nesting-aware history; turn precedence renumbered with the tie rule as step 3; the heading list; `test_gui_fixpass.py`; the tie limit (squash, amend, rebase or import can merge or re-time commits).
- `10_DOCS/OPENJARVIS_PARITY_MAP.md`:
  - **D20 Default:**
    - #1 now names the tie rule as step (3);
    - the **tie rule** is recorded as APPROVED by CJ, 2026-10-18, with every clause of the brief, plus the S1 rule (committed audit blob) and the S2 owner-reading note;
    - #3 records the **heading list** as APPROVED by CJ, 2026-10-18, with the scan result and the AITOOLS-PROTOCOL template note.
  - **D23 "Network view style and self-repair limits"** (CJ, 2026-10-18; AJ's build is a reference, not a spec):
    - the force-directed vanilla-JS graph, with no library and Jarvis at the center;
    - real clickable nodes with Use / Supervise / Stats (D10) tabs;
    - edges that pulse only on D15 action-log events;
    - the dotted AITOOLS WATCH edge;
    - the holosphere later, with its own library decision;
    - the self-repair limits (restart, roll back to the last qualified release, write a proposed fix as a task; never edit or upgrade its own code or config; code changes only via Claude Code -> Codex audit -> CJ's OK; an unfixable error alerts CJ, D13);
    - the money research agent: on demand only, outputs to the approval queue (D21).

    It refines D18's Network view line. Builder's notes (a)-(d) are labelled as undecided.
  - **D24 "C1-C8 ruling"** (CJ, 2026-10-18):
    - D22 replaces JUA numbering;
    - each gate is a READY Codex audit plus the step's acceptance tests;
    - C1 as ruled;
    - acceptance-test lists for Steps 2-5 (13 / 8 / 7 / 4 items), each naming its source (JUA gate, Phase 0 item, decision). The JUA gate items are mapped: mount detection to Step 3 (T-m1/T-m2) and Step 4 (T-m3, the full gate on the host); killed-process detection to Step 3, and its alert email to Step 4; "drive lights its node" to Step 3; the digest summary to Step 4; the pitch in the queue to Step 5; "each control logged" to the step that builds each control;
    - a "Not placed" list.
  - Section 4.1 now ends each of C1-C8 with how D24 settles it. C3 carries a builder's reading for CJ.
  - Section 5 records gate item 6 as narrowed, plus the JUA numbering replacement. The baseline update stays a Needs CJ item, owner AITOOLS-PROTOCOL.
  - 6.17 is marked Decided. Status and intro now say D1-D24.

## Test results (CONFIRMED, machine CJ, Python 3.12.10, PowerShell 7)

Commands, exactly as briefed, with `GIT_OPTIONAL_LOCKS=0` and `PYTHONDONTWRITEBYTECODE=1`:
- `python -B -m unittest discover -s 40_TESTS -t 40_TESTS *> 70_LOGS\overnight_A_nonlive.txt; "exit=$LASTEXITCODE" | Add-Content 70_LOGS\overnight_A_nonlive.txt`
- the same with `JARVIS_GUI_LIVE=1`, to `70_LOGS\overnight_A_live.txt`.

| Run | Final lines | Exit |
|---|---|---|
| non-live | `Ran 172 tests in 31.743s` / `OK (skipped=8)` (7 live tests + the file-symlink test) | `exit=0` |
| `JARVIS_GUI_LIVE=1` | `Ran 172 tests in 44.374s` / `OK (skipped=1)` (the file-symlink test, no privilege) | `exit=0` |

172 = 152 before + 17 (`test_gui_fixpass.py`) + 3 (new heading tests in `test_gui_d20.py`).

**Read-only proof: IDENTICAL**, CONFIRMED by the live run. `70_LOGS/gui_alpha_readonly_proof_20261018-223211.txt` shows `RESULT: IDENTICAL` and 14 `SAME` lines (HEAD, `git status --porcelain` and `.git/index` LastWriteTime before and after, for every repo).
- `node --check 20_SRC/jarvis_gui/static/app.js` -> exit 0 (syntax only).
- No `__pycache__` in the repo.
- 70_LOGS is gitignored, so the logs named here are local evidence on machine CJ.

## Experiments run this session (standing rule)

All with `python -B`, in this session's scratchpad `C:\Users\DRABSN~1\AppData\Local\Temp\claude\T--010-AITOOLS-JARVIS-ENGINE\17b5c82c-855a-479a-b69f-0d4d306e3b48\scratchpad\` (`$SP`):
1. `$SP\claude_s1.py`: a one-off edit script for the S1 change. I first wrote it to `%TEMP%\claude_s1.py` by mistake, then moved it into `$SP`; nothing else was left in `%TEMP%`. Git Bash's heredoc turned its `\x1f`/`\r\n` escapes into raw control characters in `collect.py`. I found them with `grep -P '[\x00-\x08\x0b-\x1f]'` (git had flagged the file `-text`) and fixed them with `$SP\fix_ctrl.py`. The re-check printed `control-char lines: []` and `git ls-files --eol` showed `i/lf w/lf`, all before the S1 commit. Later edits used the Edit tool.
2. `$SP\mutation_check.py`: the mutation check above, in memory, with mocks only.
3. `$SP\heading_scan.py`: the read-only S3 scan (guard reads, read-only git); output in `70_LOGS/overnight_A2_heading_scan.txt`.
4. `$SP\live_turns.py`: one read-only `build_snapshot` over `T:\010_AITOOLS`; output in `70_LOGS/overnight_A_live_turns.txt`.
5. `$SP\owner_compare.py`: read-only comparison of the old and new parse of `HEAD:RESUME.md` for PILOT-WOL, REAL ESTATE WHOESALE, TEST01 and HALLOWELLHOUSE (via `git cat-file`), plus a `git show HEAD:RESUME.md | grep` in those three repos with `GIT_OPTIONAL_LOCKS=0`.

Test fixtures live only in `tempfile.TemporaryDirectory()` and are cleaned up. A `%TEMP%` listing after the runs showed no new folders except Claude Code's own `claude` folder. The `%TEMP%` P1, T-db1 and T-m3 evidence was not touched.

## Files touched

- New: `40_TESTS/test_gui_fixpass.py`, this handoff.
- Changed: `20_SRC/jarvis_gui/collect.py`, `plainfields.py`, `plain.py`, `server.py`, `static/app.js`, `static/app.css`, `README.md`; `40_TESTS/test_gui_turn.py`, `test_gui_d20.py`; `10_DOCS/OPENJARVIS_PARITY_MAP.md`; `RESUME.md`.
- Local only (gitignored): `70_LOGS/overnight_A_nonlive.txt`, `overnight_A_live.txt`, `overnight_A2_heading_scan.txt`, `overnight_A_live_turns.txt`, `gui_alpha_readonly_proof_20261018-223211.txt`.

## CONFIRMED vs UNVERIFIED

- **CONFIRMED:**
  - the preconditions;
  - both suite runs and their exit codes;
  - the read-only proof (IDENTICAL, 14 repos);
  - the 17 + 3 new tests and the 4/4 mutation catches;
  - the S3 scan;
  - the live turn results above;
  - the PILOT-WOL / REAL ESTATE WHOESALE / TEST01 correction;
  - protected paths unchanged;
  - `node --check` exit 0;
  - no leftover fixtures or `__pycache__`.
- **UNVERIFIED:**
  - **Browser rendering** of the new working-copy note, the "Verdict read from" row, and everything listed as unverified in the Step 1 handoff (dropdowns, badge, inbox, hidden/unclear move section). No browser was used. Settle: `powershell -NoProfile -ExecutionPolicy Bypass -File .\30_SCRIPTS\run-gui-alpha.ps1`. Open a project's newest audit after an uncommitted edit, look for the amber note, and check the console for errors.
  - **RESUME.md as a real file symlink** (still skips: no symlink privilege). Settle: `python -B -m unittest test_gui_guard.ResumeSymlink -v` from `40_TESTS`, elevated or with Developer Mode on.
  - `copy_state` when `git` is missing from PATH: it returns `unknown` by code reading; not run.
  - D23 and D24 are plan text; nothing enforces them yet.

## Known issues and limitations

- **Same commit is git identity, not authorship order.** Squash, amend, rebase or import can merge or re-time commits (recorded in D20 and the README).
- **A blank line after an empty `NEXT SINGLE ACTION AND OWNER:` label ends the value** (the existing `_continuation` stop rule, unchanged). A RESUME written as label, blank line, bullets reads `(empty)`. No repo has that form today; the three empty ones have nothing after the label.
- `copy_state` compares with `HEAD:<rel>`. The turn uses the blob at the file's last-change SHA, which has the same content unless the file was deleted at HEAD and re-created; then the viewer says "not committed yet".
- The S2 shape treats any change of an item's nesting rank as a change, even when the owner is the same. This can move RESUME's change time later, never earlier; the owner itself comes from the current committed text.
- The heading list does not normalize a curly apostrophe (CJ’s). Needs CJ decision 3.
- The containment-guard limits from the Step 1 handoff and audit (hard links, newest-file choice under concurrent change, root not reparse-checked, weaker non-Windows fallback) are unchanged.

## Needs CJ decision

1. **Look at the GUI in a browser** (all Step 1 surfaces plus the new working-copy note). This is the remaining Step 1 audit item that only a person can close.
2. **D23 builder's notes:** does a supervisor restart of an already-configured service count as a D21 "launches a program" (builder's reading: no)? Where does the money research agent go (builder's reading: a small round after Step 5)?
3. **Curly apostrophe** in headings ("Needs CJ’s decision"): accept it as the same heading? Not accepted tonight (the safest reading of "exactly").
4. **C3 builder's reading** (map 4.1): long-running services stay separate supervised processes (constraint 8); in-engine lanes are calls, not services. Confirm or correct.
5. **Baseline update** (JUA): reflect D1, D2, D9, D22-D24, owned by AITOOLS-PROTOCOL. Also the `NEEDS FROM CJ:` / `DECISIONS (plain):` / `PLAIN SUMMARY:` template fields (D19, D20, S3), owned by AITOOLS-PROTOCOL.
6. **Still open from earlier:** the three D20 #1 builder notes (field-by-field comparison; newest chosen by add time); READY WITH MINOR FIXES = Claude Code's turn; the leftover `%TEMP%` evidence (P1, T-db1, T-m3); map section 6; Phase 0 Q4, Q5, Q7-Q11.
7. **Dispatch the Codex audit** below.

## AUDIT SCOPE FOR CODEX

Range: `7ae93a9..<the commit that adds this file>`, which is `2c25a49`, `08c972d`, `6ae17f8`, `a744066`, `e4aca14`, `3cdf898`, `bca1b58`, `3f72929`, `71c24e9`, `d3f742d` and the handoff commit. Scoped to:
1. **S1:** is a committed audit's verdict always read from its last-change blob, so an uncommitted edit changes neither the turn nor the verdict alert while still raising `dirty`? Is the never-committed path still labelled? Does the viewer show the current file with a correct working-copy note (`collect.copy_state`, `/api/file`, `openDoc`)? Is the note text-only?
2. **S2:** do `_continuation`, `top_level_items` / `owner_and_reason` and `_shape` / `_same_value` keep and use relative indentation through the whole committed-RESUME path? Is a nesting-only change detected, and are re-wraps ignored? Are the fallback reasons accurate?
3. **S3:** are this handoff's scan claims and the corrected examples accurate (re-run the newest-only scan)?
4. **Tie rule:** does `decide_turn` implement every clause (same SHA wins; audit in the same commit still wins; an audit at that second in another commit is a real tie; different SHAs at an equal `%ct` -> agree keeps, disagree unclear; an unrelated RESUME-field commit never elevates; STATUS first)?
5. **Heading list:** exactly the eight headings, whole-heading match, only case, emphasis and a trailing colon ignored; generic and suffix variants rejected (`plainfields.HANDOFF_HEADINGS`, `is_cj_heading`).
6. **D23 and D24** in `10_DOCS/OPENJARVIS_PARITY_MAP.md` (`git diff 7ae93a9..HEAD -- 10_DOCS/OPENJARVIS_PARITY_MAP.md`): do they record CJ's wording faithfully? Is every JUA gate item mapped to a step? Is C1 narrowed exactly as ruled? Are C2-C8 settled consistently with D22? Are the builder's readings labelled?

Test command, Codex's call to run: `$env:GIT_OPTIONAL_LOCKS='0'; $env:PYTHONDONTWRITEBYTECODE='1'; python -B -m unittest discover -s 40_TESTS -t 40_TESTS`, then again with `$env:JARVIS_GUI_LIVE='1'` (live, read-only against `T:\010_AITOOLS`, writes its proof to 70_LOGS).
