# HANDOFF 2026-12-02 — privacy scan done; D148 / D149 recorded; Deep proof STOPPED (cap not saved in the engine)

Builder: Claude Code (Opus 5.5). Continues `HANDOFF_20261201_v1133_install.md`. Labels: CONFIRMED, UNVERIFIED, HYPOTHESIS.

## What changed and why
CJ (chat, 2026-12-02): the research-helper cap was raised to 200 at about 07:50 EST; before the Deep proof, scan the
v1.1.32 / v1.1.33 scratch folders, logs and handoffs for mail text, subjects, senders or tokens from the profiling
helper's Gmail reads (move hits to `_to_delete`, never delete); record both as CJ decisions.
- **Scan** (`70_LOGS/v1133_privacy_scan.py`, report `70_LOGS/v1133_privacy_scan_report.md`): 36,653 files. Hits =
  two full copies of `C:\Jarvis\home` made for the v1.1.32 scratch server / profiling helper (`live_copy`,
  `server_profile/data`). **Moved** to `70_LOGS/_to_delete/20261202_gmail_scan/` with their relative paths. The
  profiling helper's own outputs, the scorecard JSONs (redacted fixtures), the logs and the 12-01 handoffs are clean.
  No token in any file outside source / test fixtures.
- **Outside the scope, for CJ**: `50_HANDOFF/HANDOFF_20261115_v1120_s3.md` (tracked, on GitHub since `7878e64`)
  lines 197-208 hold about 5 real senders + subjects. Not moved: it is tracked and already pushed; removing it from
  GitHub needs a history rewrite (CJ's call).
- **RESUME**: D148 (cap 200, CJ-only) and D149 (scratch / profiling / test runs never use live sign-ins or live
  services; fake Gmail, network off) in the decisions table; new top section.
- **Deep proof not run**: at 08:04 EST the engine's research-helper spec is still version 6 with `ai_calls_per_day`
  60 (saved 2026-12-01 13:22 UTC). No version 7 file, no `training_run` row, no `agent_changed` action today. Accepted
  `use_ai` rows in the last 24 h: 60 (15:04-19:28 UTC 12-01), so `cited_research.py:607` would stop the run at once.
  The cap is CJ-only, so the builder stopped.

## Files touched
`70_LOGS/v1133_privacy_scan.py`, `70_LOGS/v1133_privacy_scan_report.md` (force-added), `RESUME.md`, this handoff.
Moved (untracked, gitignored): the two trees above.

## How to check
- `Get-ChildItem C:\Jarvis\home\agents\research-helper\versions` shows `7.json` after CJ saves; read-only
  `select version,ts from training_run where node='agent:research-helper' order by id desc limit 1` shows 7.
- Rescan: `python -B -I 70_LOGS/v1133_privacy_scan.py <out.json> 70_LOGS/v1132_scratch`: non-clone hits are only the
  5 clean items (report rows 3-4).

## CONFIRMED vs UNVERIFIED
CONFIRMED: scan results; the move (454 / 453 files, byte totals equal, old paths gone, `git status` unchanged); the
cap reads above. UNVERIFIED: the Deep proof and v1.1.33 acceptance. HYPOTHESIS: CJ's change was typed but not saved,
or the save was refused (a stale page gives `stale_version`). Compressed browser stores in the two scratch Edge
profiles cannot be read by a byte scan. Credential Manager was not read.

## Known issues
- inbox-watcher task 600 (11:30 UTC) refused `step_check_failed`; not looked into in this session.
- `_to_delete` waits for CJ to delete it.

## Resume point (exactly)
After CJ saves the cap: confirm version 7 has `ai_calls_per_day` 200 and count accepted `use_ai` rows in the last 24 h,
then continue from the install handoff's resume point (ONE Research Desk Deep public question through the dashboard
path, `70_LOGS/v1133_live_calls.py <start UTC>`, `v1133_step11.ps1 -Out ...v1133_postinstall_state_after_live.txt`,
`v1133_acceptance.ps1`, RESUME / RELEASES, push, ntfy).
