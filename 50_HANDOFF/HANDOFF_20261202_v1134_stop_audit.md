# HANDOFF 2026-12-02 — v1.1.34 STOPPED before install: audit still NOT READY after the 2 allowed fix rounds (D150)

Builder: Claude Code (Opus 5.5), under **D150**. Build: `HANDOFF_20261202_v1134_build.md` (Phase A, items 1-7, fix
rounds 1-2). Labels: CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS.

## Result in one line
All seven v1.1.34 items are built and tested (one Full suite at `1f3ffad`: Ran 2761 OK), but the fresh Codex audits said
NOT READY three times, each time for ONE gap in the same builder helper (`30_SCRIPTS/ntfy.ps1`'s secret filter: a JWT,
then a `glpat-` token, then a bare 32-character lower-case hex value). D150 allows 2 fix rounds, so the run STOPPED here.
**Nothing was tagged or installed; C:\Jarvis was not changed; v1.1.33 stays live and healthy.**

## Audit rounds (each a fresh Codex run, `--sandbox workspace-write`, gpt-6-sol, medium; each commit pushed UNCHANGED by the builder)
| Round | Audited HEAD | Verdict | Blocking finding | Audit commit (blob) |
|---|---|---|---|---|
| r1 | `1f3ffad` | NOT READY | HIGH: ntfy.ps1 let a JWT through | `8270d35` (`0a08068b`) |
| r2 | `fcbcbaa` | NOT READY | HIGH: ntfy.ps1 let a `glpat-` token through | `1bf06b7` (`ed76ca0e`) |
| r3 | `368ba71` | NOT READY | HIGH: ntfy.ps1 let a bare 32-char lower-case hex value through (my own exemption for commit shas) | `024afd2` (`67c79a32`) |
Each round also lists the same 2 LOWs (logged, not fixed: `claims_that_fit` floor with 1-2 AI calls left; a future-dated
failed row counted in the recent windows). Every round CONFIRMED the product items (task-600 check, search engines and
gap, research sizing and prompt, drawer links, failed-job windows, redaction) and found no other blocker. Codex's own
focused runs were host-limited (no hardware GPU Edge, `pwsh.exe` refused, WinError 1920); the builder's host runs of the
same command: 163 OK at fcbcbaa, 164 OK at 368ba71 (`70_LOGS/v1134_r2_host_focused.txt`, `v1134_r3_host_focused.txt`).

## Why it kept failing (builder's reading)
A list of "bad shapes" will always miss one more shape, and the r2 fix's exemption (lower-case hex 7-64 characters, so
commit shas could be named) is itself a common API-key shape. The fix that ends this is an ALLOW rule, not a longer block
list: a phase message may contain only plain words; any word of 16+ characters is refused unless it is an ISO date /
time; commit ids only as 7-character short shas. (HYPOTHESIS until built and audited.) The alternative is to move the
helper out of `30_SCRIPTS` (it is a builder tool, it is not needed on the installed engine) — CJ named the path, so that
is CJ's call.

## State at the stop (CONFIRMED, read-only, `70_LOGS/v1134_stop_state.txt`)
- Live: `jarvis_release.py current` = v1.1.33; healthz 200; 0 open alerts; failed marks all `cleared`; failed tasks 130
  (128 before 554 and 600, both diagnosed in Phase A); every scheduled run since task 600 done/ok (inbox-watcher 606, 610,
  613, 616; spam-filter 607-617).
- Repo: `main` = origin = `024afd2` (plus this handoff's commit). No tag `v1.1.34`. No release docs for v1.1.34 written
  (the generator `70_LOGS/v1134_make_docs.py` is ready; it allows only the ntfy.ps1 change in 30_SCRIPTS).
- Observation: live `agent_task.ts` values look like `2026-12-02T11:30:01-05:00:00.000317` (not ISO); the new failed-job
  windows read `finished_ts` first, which is ISO on the failed rows checked (3 newest). Worth one test when resuming.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: Phase A findings; every v1.1.34 item by its tests; the Full suite at 1f3ffad; the three audit verdicts.
- UNVERIFIED (needs the install): live claims kept vs task 609's 19/30; Brave suspension with the 3 s gap; the next
  inbox-watcher plans; drawer links on the live dashboard; failed-job windows on the live page.

## Resume point (exactly)
CJ decides one of: (A) approve ONE more fix round for v1.1.34 (the allow-rule above, test-first) + a fresh re-audit
(r4), then Phase D as in D150; or (B) take `30_SCRIPTS/ntfy.ps1` out of the release (move it to a builder-only place,
e.g. `70_LOGS` tooling, and keep sending phase messages with it), then a fresh re-audit (r4) and Phase D. Either way
the code under 20_SRC needs no change; the Full suite result at 1f3ffad stands only if 20_SRC / 40_TESTS product tests
do not change (the install's D4 runs the full suite again at the tag).

## Next prompt (for CJ to paste)
TOOL: Claude Code (fresh session) / MODEL: Opus 5.5 / EFFORT: high
"JARVIS-ENGINE builder. Read RESUME.md (D150) and 50_HANDOFF/HANDOFF_20261202_v1134_stop_audit.md. Record D151
first: CJ approves ONE more fix round for v1.1.34, option <A or B>. Fix the ntfy.ps1 blocker test-first (option A: allow
rule - plain words only, any word of 16+ characters refused unless an ISO date/time, commit ids only as 7-char short
shas; option B: move ntfy.ps1 out of 30_SCRIPTS to a builder-only folder and update its test and the docs generator).
Then a fresh Codex audit (r4, same terms as D150). READY -> Phase D exactly as D150 (tag, backup-now + AUTO
test-restore, STEP10, ONE -Apply with healthz every 30 s during D4, step 11, live checks incl. a public Quick and Deep
research run on Claude with claims kept vs 19/30, per-engine search counts, each side tab by direct link, the next
inbox-watcher run, schedules-and-grants fingerprint). NOT READY -> STOP. Same hard lines, ntfy per phase."

## Files touched in this stop
`60_AUDIT/AUDIT_20261202_v1134_r3.md` (Codex's commit, transported unchanged), `70_LOGS/v1134_stop_state.py` / `.txt`,
`70_LOGS/v1134c_codex_audit_run_r3.txt`, this handoff, `RESUME.md`, `10_DOCS/RELEASES.md`.
