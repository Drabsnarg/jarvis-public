# Handoff: A1-06 back on track (docs only, D35-D36)

Date: 2026-10-26. Builder: Claude Code (Opus 5.5), machine `CJ`. Work on `main`. Normal roles (Claude Code builds, Codex audits).
Range for the audit: `96ec8b1..HEAD`. No code changed in this round.

## 1. In plain words

A1-06 (Jarvis reading its project descriptions when its folder name starts with a dot) was fixed on 2026-10-24.
Codex started its check that day and was interrupted before it wrote a result. Its logs show everything passed except
one live test, which failed only because the word "staging" was in RESUME.md's PLAIN SUMMARY, and the dashboard's
plain-words rule bans that word.

While Claude Code and Codex were out of usage, CJ checked A1-06 by hand with ChatGPT. The full suite passed (931 tests)
from a copy named `.staging-v1.0.1`. CJ saved that as `60_AUDIT/AUDIT_20261025_a106_manual_verification.md` and pushed tag
`v1.0.1`, whose Audit line names that report. That report is a manual check, not a Codex READY. So `v1.0.1` can never pass
`jarvis_release.py qualify`, and that is correct. A one-time bypass of the deploy check (`JARVIS_MANUAL_V101`) was
proposed and was **never applied**. The release-gate files are byte-for-byte unchanged since `v1.0.0`.

This round only fixes the docs. The PLAIN SUMMARY is rewritten with no banned words. D35 and D36 are recorded. The next steps
now point to a Codex audit and then `v1.0.2`. `v1.0.1` stays as history.

**One new problem found, not fixed (docs-only round):** a plain-text test,
`test_gui_plain.Alerts.test_doc_refused`, started failing today because its sample date is now more than 7 days old. It
is a test problem, not a Jarvis problem. Codex's full run will show it unless CJ lets Claude Code fix it first. This is
the first item in NEEDS FROM CJ.

## 2. Prechecks (all CONFIRMED, 2026-10-26)

| # | Check | Result |
|---|---|---|
| 1 | `(Get-Volume -DriveLetter T).FileSystemLabel` | `AITOOLS` |
| 2 | branch, `git fetch`, `git pull --ff-only` | `main`, "Already up to date."; HEAD = origin/main = `88007400662a06676faf87b8447c1e7889194638` |
| 3 | tags, local `rev-parse <tag>^{commit}` and `git ls-remote --tags origin` | `v1.0.0` -> `96ec8b1fd78b...` (tag object `d81e9e75...`), `v1.0.1` -> `88007400662a...` (tag object `821b028e...`), same locally and on GitHub. Not touched. |
| 4 | `git diff --exit-code 96ec8b1 HEAD -- 30_SCRIPTS/jarvis_release.py 30_SCRIPTS/jarvis-deploy-lib.ps1 30_SCRIPTS/deploy-jarvis.ps1` | exit 0, no output: the bypass was never applied |
| 5 | `git status --short` | only `?? "tatus --short"` (stray diff output; not deleted, not added; listed for CJ) |
| 6 | read-only `Test-Path` / `Get-ScheduledTask` | `C:\Jarvis` exists, holding only `releases\.staging-v1.0.0` and `scratch`; `C:\Jarvis\current` absent; `C:\Jarvis\home` absent; `C:\JarvisBackup` absent; no `JarvisEngine` task. As expected. |

## 3. What changed and why

Only `RESUME.md` and this handoff. `60_AUDIT/AUDIT_20261025_a106_manual_verification.md` is unchanged (CJ's history),
as are CLAUDE.md, AGENTS.md and all code, tests and scripts.

- **PLAIN SUMMARY** rewritten: A1-06 is fixed; CJ's manual check passed but is not an audit; `v1.0.1` is history and
  not deployable; next is a Codex audit, then tag `v1.0.2`, then deploy. The old A1-06 summary is kept as
  "EARLIER SUMMARY (A1-06, 2026-10-24)", reworded without "staging". That line is not read by the dashboard.
- **DECISIONS:** D35 (usage-outage role swap with a role-swap header; not used this time) and D36 (`v1.0.1` is history,
  never moved or deployed; ship `v1.0.2` after a Codex READY; the deploy check is never bypassed).
- **STAGE / NEEDS FROM CJ / NEXT SINGLE ACTION:**
  - Codex audit
  - tag `v1.0.2` ("Tests: <Codex's count>")
  - `deploy-jarvis.ps1 -Tag v1.0.2`
  - `install-jarvis-task.ps1`, start the task, doctor
  - checks (a)-(g)
  - then the next build: a unified `install-jarvis.ps1` (dry run first, reuses the deploy and task libraries, never
    bypasses the audit gate)
  - NEEDS FROM CJ adds: delete `"tatus --short"`; leave the `C:\Jarvis` leftovers alone until `v1.0.2` is deployed.
  - The old "deploy v1.0.1" go-live item is replaced.
- **CURRENT VERSION, WHAT WORKS, UNTESTED, OPEN ISSUES:**
  - the two tags
  - CJ's and Codex's runs, read from their logs
  - `v1.0.1` cannot qualify
  - the stray file and the `C:\Jarvis` leftovers

## 4. Tests (CJ's decision for this run: no full suite, no soak, no CLI stress)

Log: `70_LOGS/a106_docs_fix.txt` (git-ignored, on this PC). This run's helper scripts live in the session scratchpad on C:,
not in the repo. They run `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p <module> -v` from the checkout, the
same way `run-test-suite.ps1` runs the suite.

| # | Run | Result | Exit |
|---|---|---|---|
| 1 | `test_gui_live.py`, `JARVIS_GUI_LIVE=1`, real `T:\010_AITOOLS` | `Ran 8 tests`, `OK`. It checked 440 v0.2 texts (About, stage, 244 timeline events, feed, topics) with no jargon, 85 plain texts and 56 D20/move texts with no banned words, and inbox 15 items. **Codex's Oct 24 failure (`test_7_v02_text_has_no_jargon`, "staging") is gone.** | 0 |
| 2 | `test_gui_plain.py` (plain-text tests) | `Ran 37 tests`, `FAILED (failures=1)`: `Alerts.test_doc_refused`, `['doc_refused', 'notes_old'] != ['doc_refused']` | 1 |
| 3 | Scratchpad checker: RESUME.md PLAIN SUMMARY (1), DECISIONS (20) and NEEDS FROM CJ (15) through `plain.banned_words`; topics of the two newest file names | `RESULT: PASS`; topics `a106 ontrack`, `a106 manual verification` | 0 |
| 4 | Cause of run 2: the same fixture with the date pinned | `today=2026-10-25` gives `['doc_refused']`; `today=2026-10-26` gives `['doc_refused', 'notes_old']` | 0 |

**Run 2 failure, CONFIRMED cause: a date-dependent test, not this docs change, not product code.**
- `40_TESTS/test_gui_plain.py:28` `proj()` hard-codes `resume.updated = "2026-10-18"`.
- `test_doc_refused` (line 247) calls `collect.compute_alerts(...)` without `today=`, so it uses the real date.
- `collect.STALE_DAYS = 7`. From 2026-10-26 on (8 days later), the fixture also raises `notes_old`.
- The test reads no files, so the RESUME.md edit cannot affect it. It passed in CJ's 2026-10-25 run.
- `test_gui_collect` already pins `TODAY = dt.date(2026, 10, 18)`, so it is safe.

I did **not** fix it, because this round was docs only (CJ: "No code changes are expected"). **Codex's full suite will
show this 1 failure** until the test pins a date, for example by passing `today=dt.date(2026, 10, 18)` as
`test_gui_collect` does. This needs a decision from CJ (RESUME NEEDS FROM CJ, first item).

## 5. CONFIRMED vs UNVERIFIED

**CONFIRMED:**
- All six prechecks (section 2).
- Release-gate files unchanged since `96ec8b1`.
- The live GUI test passes on the reworded RESUME.md.
- The RESUME plain fields pass the banned-word check.
- `test_gui_plain.Alerts.test_doc_refused` fails from 2026-10-26 because of its hard-coded fixture date (run 4).
- RESUME.md and this handoff read back after editing.

**Read from logs, not re-run here:**
- CJ's 2026-10-25 run (`70_LOGS/v101_staging_tests.txt`): `Ran 931 tests`, `OK (skipped=16)`, `EXIT CODE: 0`, clone
  `.staging-v1.0.1` of `dd87c3a`, removed.
- Codex's Oct 24 live run (`70_LOGS/codex_a106_live.txt`): `Ran 931 tests`, `FAILED (failures=1, skipped=7)`, the
  jargon test only.

**UNVERIFIED:**
- The full suite on this HEAD, in either mode. Not run, by CJ's decision. Codex runs it.
  Settle: the two `run-test-suite.ps1` commands in section 7. Expect 931, with the 1 date failure above until it is fixed.
- Whether any other test in the full suite depends on the date. Only `test_gui_plain` and `test_gui_live` ran here.
- `qualify` refusing `v1.0.1`. Known from the gate's rules (an audit that is not READY is refused) and the manual
  report's own wording. Not run here. Codex confirms it.

## 6. Known issues and limitations

- **Date-dependent test** `test_gui_plain.Alerts.test_doc_refused` fails from 2026-10-26 (section 4). It is not fixed in
  this docs-only round and needs CJ's go-ahead for a test-only fix. If it is fixed first, Codex's scope gains that commit.
- `v1.0.1` points at `8800740`, whose Audit line names a non-READY manual report. `qualify` refuses it by design (D36).
  Do not move or delete it.
- The untracked `"tatus --short"` file is still at the repo root, for CJ to delete.
- `C:\Jarvis\releases\.staging-v1.0.0` and `C:\Jarvis\scratch` are leftovers of the failed v1.0.0 deploy. They are CJ's,
  and they stay until `v1.0.2` is deployed.
- The manual report's evidence (931 OK at `dd87c3a`, `.staging-v1.0.1` clone) was read from its log. It was not re-run here.

## 7. AUDIT SCOPE FOR CODEX

Range **`96ec8b1..HEAD`**, normal roles. A plain **READY** clears tag `v1.0.2`.

1. **A1-06 code:**
   - `8add809`: `20_SRC/jarvis_gui/guard.py`, `20_SRC/jarvis_gui/about.py`, the `aitools-watcher` pin in
     `20_SRC/jarvis_engine/registry.json`.
   - `d9d45bd`: `30_SCRIPTS/run-test-suite.ps1`, `40_TESTS/test_a106_release_names.py`.
   - Details are in `50_HANDOFF/HANDOFF_20261024_a106.md`, section 8.
2. **CJ's manual report `8800740`:** `60_AUDIT/AUDIT_20261025_a106_manual_verification.md`. Check that it makes no false
   claims, for example its test counts against `70_LOGS/v101_staging_tests.txt`, its tree-pin figure, and its
   statements about the gate.
3. **This docs fix:** RESUME.md and this handoff.

**Evidence:** you may reuse your own Oct 24 evidence in `70_LOGS/codex_a106_*`:
- go-live simulation PASS
- PowerShell parse PASS in 5.1 and 7
- the 14 repos IDENTICAL before and after
- the live run with the one jargon failure, now addressed

**Re-run only these (CJ's decision):**
- The full suite non-live from a disposable clone named like deploy's:
  `powershell -ExecutionPolicy Bypass -File 30_SCRIPTS\run-test-suite.ps1 -Log 70_LOGS\<name>.txt -CopyName .staging-v1.0.2`
  (expect `Ran 931 tests`, `OK (skipped=16)`).
- The full suite once with `JARVIS_GUI_LIVE=1`: `... run-test-suite.ps1 -Log 70_LOGS\<name>.txt -Live` (expect `Ran 931 tests`,
  `OK (skipped=7)`).
- Both runs will show 1 failure, `test_gui_plain.Alerts.test_doc_refused` (date-dependent, section 4), unless CJ has had it
  fixed before you start. Please judge it as such.
- No soak, no CLI stress, no legacy triple run.

**Please also confirm:**
- The release-gate files are unchanged:
  `git diff --exit-code 96ec8b1 HEAD -- 30_SCRIPTS/jarvis_release.py 30_SCRIPTS/jarvis-deploy-lib.ps1 30_SCRIPTS/deploy-jarvis.ps1`.
  There is no `JARVIS_MANUAL_V101` (or any other) bypass anywhere.
- `jarvis_release.py qualify` refuses `v1.0.1`, by reading the gate or by running qualify read-only. Do not run any deploy
  for real.

Put the test count you measure in the report, because CJ's `v1.0.2` tag message will carry it ("Tests: <N>"). The Audit
line will name your report, and the audited commit must be this handoff's commit or later.

## 8. Session record

- All work on this PC from `T:\010_AITOOLS\JARVIS-ENGINE` (volume label `AITOOLS` checked).
- Network: git fetch, pull and push only.
- `C:\Jarvis`, `C:\JarvisBackup` and the task scheduler were read only (section 2).
- Not touched: tags, Credential Manager, scheduled tasks, any `30_SCRIPTS` script, CLAUDE.md, AGENTS.md, the manual
  report, `"tatus --short"`.
- One throwaway checker script lives in the session scratchpad on C: (outside the repo). It reads RESUME.md's
  PLAIN SUMMARY, DECISIONS and NEEDS FROM CJ items and runs them through `plain.banned_words`.

## 9. Date fix (2026-10-26, test-only, CJ approved NEEDS FROM CJ item 1)

**Commit:** `Tests: pin dates in date-dependent tests (A1-06 audit prep)`. This section is part of that commit, so it can't
contain its own SHA. Find it with `git log --grep "pin dates"`. It comes right after `cc6b563`.

**What changed:** `40_TESTS/test_gui_plain.py` only: `import datetime as dt`, and `Alerts.test_doc_refused` now calls
`collect.compute_alerts(..., today=dt.date(2026, 10, 18))`, the same date `test_gui_collect` pins. No product code changed
(`git diff` touches only this test file, RESUME.md and this handoff).

**Search of all of `40_TESTS` for other tests that depend on the date:**

| Looked for | Found | Verdict |
|---|---|---|
| `compute_alerts` without `today=` | `test_gui_plain` lines 248 (`test_doc_refused`), 259, 328 (numbered before the fix; now 249, 260, 329) | 248 **pinned**. 259 and 328 use `updated: "2020-01-01"`, which is always stale, and assert no day count, so they are safe |
| `collect_project` / `build_snapshot` without `today=` | `test_gui_d20`, `test_gui_guard`, `test_gui_turn`, `test_gui_v02`, `test_a106_release_names` | Safe. The fixtures write no RESUME date, or write `2026-10-17`, which was already stale in CJ's passing 2026-10-25 run. The assertions are membership checks (`assertIn("dirty"/"doc_refused", ...)`), never exact alert lists or day counts |
| `date.today()`, `datetime.now()`, `time.time()` | legacy characterization, soaks, `test_deploy_ps`, `test_engine_caps`, `test_gui_health_tile`, `test_restore_note`, `test_runtime_selfcheck`, `test_step5_e2e`, `test_team_manager`, `test_gui_live` | Safe. Each is either a log timestamp or "now ± offset", compared with the same clock |
| product defaults (`team.py` day, `finder.py` year, `caps.py` day) | `test_site_finder`, `test_sample_maker`, `test_gui_approvals` pass `year=2026`. Team tests | Safe (see the probe) |

**Probe (scratchpad script, outside the repo):** it replaces `datetime.date` with a subclass whose `today()` is fixed, then
runs the 16 modules above that use the date or collect without `today=` (272 tests).
- Before the fix: 2026-10-25 OK. 2027-12-31 gave 1 failure, `test_doc_refused` only.
- After the fix: 2030-01-01 gave `Ran 272`, `OK (skipped=1)`, exit 0.

So `test_doc_refused` was the only date-dependent test. Only that one test was pinned.

**Tests (log `70_LOGS/a106_datefix.txt`, git-ignored):**

| Run | Result | Exit |
|---|---|---|
| `python -B -m unittest discover -s 40_TESTS -t 40_TESTS -p test_gui_plain.py -v`, real date | `Ran 37 tests`, `OK` | 0 |
| `test_gui_plain`, today faked to 2026-10-18 / 2026-10-26 / 2030-01-01 | 37 OK each | 0 / 0 / 0 |
| 16-module probe, today faked to 2030-01-01 | `Ran 272 tests`, `OK (skipped=1)` | 0 |
| `test_gui_live.py` with `JARVIS_GUI_LIVE=1` (RESUME.md was edited) | `Ran 8 tests`, `OK`; 440 v0.2 texts and 55 D20/move texts, no banned words; read-only proof IDENTICAL | 0 |

**CONFIRMED:**
- The test fix.
- The results above.
- No product code touched.

**UNVERIFIED:** the full suite on this commit. It was not run, by CJ's decision, and CJ runs it next. Expect `Ran 931 tests`,
`OK (skipped=16)` non-live with no date failure.

**For Codex:**
- The audit range `96ec8b1..HEAD` now includes this commit.
- The note in section 7 that both runs will show the `test_doc_refused` failure no longer applies.
