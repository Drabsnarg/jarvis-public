# Overnight audit: Step 1 fix pass and Step 2 prep

Date: 2026-10-19. Auditor: Codex. Range: `7ae93a9..be4194c` (HEAD `be4194ce8c32951464fa22969f0775f8d05ba038`).

## Verdict

**Part 1: NEEDS CORRECTIONS. Step 1 is not DONE.** CONFIRMED: S1, S2, S3 and the commit-identity tie rule pass independent checks. The intended curly-apostrophe rule is absent, and D24's claim that every JUA gate is carried forward is incomplete.

**Part 2: NEEDS CORRECTIONS. Step 2 should not start building from this design yet.** CONFIRMED: legacy characterization is useful, isolated and passing; legacy runtime files are unchanged. The wrapper design omits inherited data restrictions and an enforced constraint-10 storage boundary. These are design omissions, not observed production leaks or writes.

## Preconditions and scope

CONFIRMED: file reading and command execution available; network restricted, with approved escalation used for fetch and the volume check. Initial sandbox checks returned access denied; the approved checks succeeded. Working directory was `T:\010_AITOOLS\JARVIS-ENGINE`; volume label exactly `AITOOLS`. Fetch succeeded; initial `git status -sb` was `## main...origin/main`, porcelain empty, HEAD equal to origin/main, and `git merge-base --is-ancestor be4194c HEAD` exited 0. Every auditor-issued Git command used `GIT_OPTIONAL_LOCKS=0`.

CONFIRMED: read RESUME first, both named handoffs and their AUDIT SCOPE lists, the previous Step 1 audit, changed implementation/tests/design, legacy modules and the JUA gate text. No direct legacy/script runtime launch, live terminal POST, install, credential-store operation or TEMP-evidence deletion was performed. Only this report is a deliverable; scratch captures and test output are in ignored `70_LOGS`.

CONFIRMED history in `7ae93a9..HEAD`, newest first:

```text
be4194c Handoff: Step 2 prep
acde993 RESUME: overnight checkpoint after B2
1611085 Step 2 prep: design doc
298c965 RESUME: overnight checkpoint after B1
a81cf02 Step 2 prep: legacy characterization tests (isolated)
01b18fe Handoff: Step 1 fix pass
d3f742d RESUME: overnight checkpoint after A3
71c24e9 Plan: D20 tie and heading rules, D23, D24
3f72929 RESUME: overnight checkpoint after A2
bca1b58 Docs: GUI README for the Step 1 fix pass
3cdf898 GUI: exact heading list for CJ-questions fallback
e4aca14 RESUME: overnight checkpoint after A1
a744066 GUI: tests for S1, S2 and tie rule
6ae17f8 GUI: same-commit tie rule
08c972d GUI: S2 keep indentation for owner parsing
2c25a49 GUI: S1 audit verdict from committed blob
```

## Findings

### O1 — MEDIUM — Parent data restrictions are absent from wrapper checks

**CONFIRMED (design omission).** `10_DOCS/STEP2_DESIGN.md:102`, `:133`, `:282`; governing requirement `10_DOCS/OPENJARVIS_PARITY_MAP.md:233`.

The design checks the selected lane's class and inherits ancestors' budget ceilings, but does not intersect the lane's class with the caller agent's and ancestors' data restrictions. Its acceptance case checks a sensitive lane, not a sensitive parent using a child/public lane. A builder can implement every listed check while allowing a sensitive parent's call through a `free_tier_safe` lane. This is not evidence that such an implementation exists.

Expected/fix: resolve trusted agent ancestry and enforce its effective data class before provider selection. A child cannot widen it. Add a fake-provider test with a sensitive parent, a public child/lane and a free-cloud provider: refuse, log the denial and make zero provider attempts. Include sensitive retrieval/delegation crossing into a public lane. Keep AITOOLS, work and memory calls Claude-only while D16 prohibits local models.

### O2 — MEDIUM — Configurable log path lacks the actual-volume write refusal

**CONFIRMED (design omission).** `10_DOCS/STEP2_DESIGN.md:184`, `:279`, `:287`; map `:246` explicitly leaves actual-volume checks open.

The DB is described as on C:, but its operational location comes from arbitrary `JARVIS_HOME`. The planned test checks one safe temp value and unchanged snapshots; neither establishes that an unsafe configured home is rejected before mkdir/SQLite opens it. `JARVIS_HOME=T:\...` or another mount of the AITOOLS volume can satisfy the path formula. Step 2 introduces writes before the Step 3 path-check work mentioned in the map.

Expected/fix: specify and test the permitted runtime data root and reject the AITOOLS volume regardless of drive letter or redirected path before creating anything. Use injected volume/path resolution and disposable fixtures; do not write to real AITOOLS to test rejection. Add unavailable/ambiguous volume and redirected-home refusals. Approval must never override constraint 10. A passing snapshot proves the exercised safe configuration only.

### O3 — MEDIUM — D24 does not preserve the full GUI-control gate

**CONFIRMED.** `10_DOCS/OPENJARVIS_PARITY_MAP.md:288`, `:312`, `:326`, `:332`, `:454`.

D24 says no JUA gate item is dropped, and C5 says each GUI control will be tested in the step that builds it. The Step 3 list tests pause/resume and Step 5 tests pitch approval/rejection. JUA Phase 5 also names launching a terminal agent, editing settings and training a node, followed by “each control is logged and works from the GUI.” Those explicit acceptance obligations are absent; optimization/training is deferred without carrying its GUI logging gate into the deferred round. Step 2's non-GUI key entry does not satisfy a future GUI-control gate either.

Expected/fix: enumerate the remaining controls and attach the original functional/logging gate to each actual delivery step or explicitly gated deferred round. Keep the safe empty-terminal D17 exception distinct from any future agent launch. Do not imply current GUI terminal tests prove a logged agent launch. Reconcile the “none is dropped” statement and C5 with this mapping.

### O4 — LOW — Curly apostrophe is rejected

**CONFIRMED.** `20_SRC/jarvis_gui/plainfields.py:39-51`.

Heading normalization removes emphasis, spacing/case and a trailing colon, but does not normalize U+2019. Independent call `is_cj_heading("## Needs CJ" + chr(8217) + "s decision")` returned False. CJ intends to accept that spelling. The eight canonical headings, generic rejection and suffix rejection otherwise work.

Expected/fix: normalize the curly apostrophe to ASCII before whole-heading comparison and test both singular/plural possessive forms. Retain eight semantic headings and all generic/suffix exclusions; update the documented limitation.

### O5 — LOW — Proposed Step 2 configuration differs from CJ's intended approvals

**CONFIRMED (document discrepancy).** `10_DOCS/STEP2_DESIGN.md:103`, `:150`, `:247`, `:261`, `:293-297`.

The proposed max chain is 3, the adapter list contains Groq/Cerebras only, entry is a Python getpass command, and the credential probe uses `Jarvis/test/<random>`. CJ's intended choices are a four-entry Groq → Cerebras → OpenRouter free → Claude chain, no-echo PowerShell entry and a `JarvisTest:` dummy credential. A literal four-entry configuration is rejected at load even when Claude is disabled. The design proposes pinned packages but does not record `C:\JarvisDev\venv` or a $0-until-v1 policy; attempt-count caps alone do not express a dollar ceiling.

Expected/fix: record these choices, add the OpenRouter fake-transport acceptance case, define maximum length/counting for the four-entry chain, keep Claude disabled/cap 0 and sensitive lanes Claude-only, and explicitly prevent paid routing/spending until v1. Record the exact pinned venv requirements and approved entry/probe names. Do not perform account/key/probe operations as part of this audit. These differences are correctable planning details, not unauthorized operations already performed.

## Step 1 checklist

| Item | Status and evidence |
|---|---|
| S1 | CONFIRMED fixed. `_audit_verdict` reads the selected audit's last-change blob; guard reads the working file first. Fixture READY→NOT READY edit retains committed READY and CJ turn, raises dirty, and changes authority only after commit. Viewer GET tests prove same copy has no note, changed copy has a note, never-committed copy is labeled. Frontend note uses textContent through `el()`. |
| S2 | CONFIRMED fixed for scoped cases. `_continuation` retains relative indentation; `_items` joins wraps; only indent-zero owners count; `_shape` compares nesting as well as words. Real Git fixtures test nested/flat/nested transitions and ignore equivalent reindent/wrap. |
| S3 | CONFIRMED corrected. Independent newest-only scan of all 14 repos finds only JARVIS-ENGINE's newest handoff with a recognized heading. PILOT-WOL, REAL ESTATE WHOESALE and TEST01 committed next-action values parse as `(empty)`, not two owners. |
| Tie rule | CONFIRMED. Real fixtures cover same SHA; audit in same SHA; competing audit at same second/different SHA; different-SHA disagreement and agreement; unrelated RESUME edit; unreadable/multiple owners; STATUS priority. |
| Headings | CONFIRMED eight canonical entries, whole-heading tests, generic/suffix rejection; O4 remains. |
| D23 | CONFIRMED coherent at document level: real event edges, WATCH edge, restricted restart/rollback/proposed-fix actions, no self-edit. Restart approval interpretation remains explicitly undecided rather than silently granted. |
| D24 | CONFIRMED C1 resolves the sequencing conflict as ruled: no Claude spawn site at the move commit; only the wrapper's Claude module afterward; disabled/cap 0 and no real Claude spawn in tests. Gate coverage needs O3. |

CONFIRMED live owner spot-checks, saved in `70_LOGS/codex_overnight_spotchecks.txt`: TECH-RESOURCES owner-change/handoff SHA `4a0072f`, CUTROOM `97f4ec2`, DESKTOP-SORT `3bc1e56`; each returns CJ from RESUME because the full SHAs match. Audit provenance is committed where present. The first scan attempt used a nonexistent `collect_all` helper and stopped after these successful checks; the corrected scan iterated `collect_project` and completed in `codex_overnight_scan.txt`.

CONFIRMED: D23/D24 retain D1-D22's relevant routing, credential, narrow-grant, pause and budget principles and explicitly restate constraint 10. O1/O2 concern the subsequent design's enforcement, not removal of that principle. C3's services-as-separate-supervised-processes and lanes-as-calls reading is consistent with constraint 8 and CJ's stated intent. It does not exempt a continuous service from supervision or pause. Rollback must use a qualified release and respect pause; a restart interpretation cannot silently authorize arbitrary program launches.

## Legacy isolation and characterization

CONFIRMED by code and executed tests: each executing legacy scenario runs in a fresh child with cwd/HOME/USERPROFILE/TEMP/TMP in its own temp directory. The minimal child environment excludes real keys. `-I -B` isolates imports and bytecode. Dotenv is a non-reading stub before config import; DB/tracker paths are patched before memory/skills import copied values. Openpyxl is an import-only stand-in or an explicit five-operation in-memory double. Current missing-dependency tests deliberately omit a stub only when that dependency is absent. No real repo workbook/SQLite file is opened by these paths.

CONFIRMED: the child audit hook rejects outside writes, SQLite connects, socket operations and subprocess/OS spawn operations. Its negative test actually refuses write/mkdir/outside SQLite/socket and an attempted `claude --version` subprocess before launch. Parent subprocesses are documented Git reads and isolated Python children; GUI fixture tests have their own documented fixture processes. There is no legacy Claude spawn site. Scripts with network/audio behavior are not imported/executed. Import-time config dotenv/environment reading and tracker registration are neutralized as above; DB creation happens on `_connect`, not import.

CONFIRMED: snapshot teardown raises on changed HEAD/status/files, including ignored files outside logs. It excludes `.git` and `70_LOGS`; it records directory presence rather than directory mtimes. This is an adequate exercised-path backstop, not a general sandbox against arbitrary native code or an immutable proof against change-then-restore. Hook limitations are disclosed. Existing TEMP experiment evidence was left alone; tests manage their own newly created disposable directories.

CONFIRMED: 21 legacy tests, 16 executed and five skipped, exceeding the required eight. Router punctuation/order/fallback, tracker row/default/error/title logic, temp SQLite rows/timestamps/journal mode, piped console stop/EOF/error handling and skill contracts have meaningful expected-value assertions. `TRACKER add`, `add tracker!` and uncaught sheet KeyError follow the actual string/exception paths; the double is a fair logic characterization, not proof of openpyxl file semantics. `git diff 7ae93a9..HEAD -- main.py core skills scripts` is empty.

CONFIRMED: `overnight_B1_legacy_x3.txt` contains three runs, each 21 tests, skipped=5, exit=0, isolation IDENTICAL (1.179s, 1.175s, 1.269s). Independent extra subset: 21 tests in 1.792s, skipped=5, exit=0, isolation IDENTICAL. This supports consistency across these runs, not every platform/date/dependency combination.

CONFIRMED honest skips: real workbook and tracker generator lack openpyxl; voice download requires network; STT/TTS require absent packages/hardware/models. `Scripts.test_make_test_tracker` intentionally fails once openpyxl is installed until implemented: it is honestly disclosed, but must be completed before the approved venv can yield a passing suite. Credential Manager is unbuilt design work, not a hidden sixth legacy skip. Full-suite extra skip is file-symlink creation privilege; non-live additionally skips seven live checks.

## Design review

CONFIRMED: the move list accounts for all 16 legacy Python files. Top-level `core`/`skills` imports remain valid under `20_SRC`; the config root, generator sys.path, test harness sys.path and usage-message edits are appropriate. Downloader/TTS resource paths still resolve to root data. `git revert --no-edit <move commit>` is the correct tracked-file rollback when applied in the stated one-commit context; later dependent changes may require conflict handling. Before/after full-suite and characterization evidence is explicitly required. The temporary preservation of old root-data behavior is not deployment authorization.

CONFIRMED at design level: one-attempt/no-retry chain, overlong-config refusal (rather than literal truncation; document this safe deviation from D24's wording), fake providers, stdlib urllib transport injection, disabled Claude/cap 0, atomic ancestor cap reservations and in-flight accounting are specified. SQLite WAL/FULL/integrity/schema/migration and connection-close requirements are carried forward. Trace schema omits raw keys/prompts/responses/error bodies and omits sensitive prompt hashes/lengths. O1/O2 and O5 must be integrated before treating the acceptance list as sufficient for D8/D21/constraint 10.

STRONGLY INDICATED: the listed ctypes Credential Manager APIs/structure provide a plausible stdlib-only Windows implementation. No backend is built; signatures, allocation/free/zeroing, Unicode/blob handling and account behavior remain UNVERIFIED. The design correctly labels these uncertainties and keeps write-only external entry, presence booleans, wrapper-only reads and fail-closed/no-env-fallback policy. A grep is a useful architectural check, not a security boundary. A marker scan of DB/WAL alone does not prove absence from error responses, console/file logs or GUI JSON: the planned key tests must exercise those sinks as D24 item 11 says. Purpose/caller labels must be validated fixed metadata so secrets cannot enter trace fields through them.

## Test results

CONFIRMED: full suite invoked once per mode, with `GIT_OPTIONAL_LOCKS=0`, `PYTHONDONTWRITEBYTECODE=1`, Python `-B`, and discover `-s 40_TESTS -t 40_TESTS`. Live additionally set `JARVIS_GUI_LIVE=1`. PowerShell's NativeCommandError wrapping of unittest stderr is present; the saved Python exit codes and unittest summaries are successful.

Exact final result lines, `70_LOGS/codex_overnight_nonlive.txt`:

```text
Ran 193 tests in 69.447s

OK (skipped=13)

  JARVIS-ENGINE RESUME -> move section hidden
exit=0
```

Exact final result lines, `70_LOGS/codex_overnight_live.txt`:

```text
Ran 193 tests in 80.890s

OK (skipped=6)

  JARVIS-ENGINE RESUME -> move section hidden
exit=0
```

CONFIRMED: 180 non-skipped non-live and 187 non-skipped live. Tests prove exercised behavior, not browser rendering, unbuilt provider/credential enforcement or skipped workbook/audio behavior. The live test class uses GET only; terminal POST tests elsewhere use disposable fixtures, not the AITOOLS live server.

## Independent read-only proof

**YES — CONFIRMED for observed state.** Independent captures before and after the live full-suite invocation: `70_LOGS/codex_overnight_before.json`, `codex_overnight_after.json`; JARVIS file captures `codex_overnight_files_before.json`, `codex_overnight_files_after.json`. Compared all fields myself:

| Repository | HEAD | porcelain status | index LastWriteTimeUtc |
|---|---|---|---|
| 00_SHARED | SAME | SAME | SAME |
| AITOOLS-PROTOCOL | SAME | SAME | SAME |
| CHESS-COACH | SAME | SAME | SAME |
| CUTROOM | SAME | SAME | SAME |
| DESKTOP-SORT | SAME | SAME | SAME |
| HALLOWELLHOUSE | SAME | SAME | SAME |
| JARVIS-ENGINE | SAME | SAME | SAME |
| PILOT-WOL | SAME | SAME | SAME |
| PRACTICE | SAME | SAME | SAME |
| REAL ESTATE WHOESALE | SAME | SAME | SAME |
| RELAY | SAME | SAME | SAME |
| TECH-RESOURCES | SAME | SAME | SAME |
| TEST01 | SAME | SAME | SAME |
| WIN-BASELINE | SAME | SAME | SAME |

CONFIRMED: all 14 porcelain statuses empty at both captures. JARVIS file list (including hidden files, excluding `70_LOGS` and Git internals): 69 before, 69 after, zero differences in path/size/mtime. Git internals are covered by the separate HEAD/status/index captures, not a recursive `.git` mtime claim. The report is created after this comparison and its later commit intentionally changes HEAD/index. No claim is made that snapshots detect every transient or restored write.

## What could not be checked

- **UNVERIFIED:** real openpyxl I/O. After the approved pinned venv and generator characterization are ready, settling command: `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS/legacy -t 40_TESTS -v`; require real workbook test execution and no placeholder failure, before and after the move.
- **UNVERIFIED:** privileged file-symlink case. Settling command from a Developer Mode/elevated shell: `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_gui_guard.py -v`; require ResumeSymlink execution rather than a skip.
- **UNVERIFIED:** browser appearance and interactions. This session forbids the existing launcher. After a separately authorized launch, CJ must inspect the working-copy note, dropdowns and inbox; today's HTTP/static-sink checks do not certify rendering.
- **UNVERIFIED:** actual provider, cap-concurrency and Credential Manager behavior, since no implementation exists. There is no truthful runnable command today that can settle absent code. Once built per the corrected design, exact settling command: `C:\JarvisDev\venv\Scripts\python.exe -B -m unittest discover -s 40_TESTS -t 40_TESTS -v`, with all section-6 modules implemented (including O1/O2 cases). Real credential dummy write/read/delete needs its own explicitly approved probe command supplied by the builder; none was executed here. Provider endpoints/terms and CLI stdin behavior must be checked before activation, not inferred from this design audit.

CONFIRMED severity count: 0 CRITICAL, 0 HIGH, 3 MEDIUM, 2 LOW.

Next action for CJ: give Claude Code this report for one correction pass addressing O1-O5, with a revised design/gate mapping and targeted regression evidence for re-audit.
