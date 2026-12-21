# HANDOFF 2026-11-12 — v1.1.19 tagged and qualified; install stopped at the tools preflight

Builder: Claude Code (Opus 5.5). Auditor: Codex. No sub-agent checks were delegated (all checks ran in the
lead session).

## Outcome

v1.1.19 is tagged, pushed and passes `qualify --remote-check`. It is NOT installed. The runbook's step 7
tools preflight stops on a tracked native module, and making it pass needs a looser check, which CJ sent
to Codex for review. Nothing under `C:\Jarvis` or `C:\JarvisBackup` was written. No dry run was started.

## What changed and why

| Commit | Change |
|---|---|
| 1ada998 | Codex audit `60_AUDIT/AUDIT_20261112_v1119_brief_boundary.md` committed (READY, Audited HEAD ddf602f). |
| 691fa74 | `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119.ps1`: the v1.1.8 preflight with only header comments and pins changed (blob 99b7b21c). |
| (this commit) | `10_DOCS/RECOVERY_TOOLS_PREFLIGHT_v1119_PROPOSED.ps1` DRAFT (blob d3acd65a), this handoff, RESUME.md, logs. |
| tag v1.1.19 | Annotated, object 4c95682cfd54d967db2e0d736bd73a77f784349d, commit 1ada998f1b0db0b969c877681ff0d4b28a1d36ac, lines `Audit: 60_AUDIT/AUDIT_20261112_v1119_brief_boundary.md` and `Tests: 1767`. |

No change to 20_SRC, 30_SCRIPTS or 40_TESTS.

## CJ gate G1 (AskUserQuestion, 2026-11-12)

(a) tag and push: yes. (b) rollback restores data from the pre-install backup and Jarvis returns paused:
accepted. (c) preflight: proceed with builder check only (deferred independent review). (d) clear T:
caches: authorized, but NOT run, because the stop below makes it moot.
Blocker decision: "Stop; draft for Codex".

## Evidence (CONFIRMED unless marked)

- Release-record oddity explained: `RELEASE.json` `"current"` is the release installed when the plan
  was made (`jarvis_release.py:204-249`), i.e. the rollback target. v1.1.18 was staged 21:05:49 local,
  after the 21:01 rollback to v1.1.17 (`C:\Jarvis\releases\history.json`); its `rollback_commit` c6114b7
  is v1.1.17. Live: `current` v1.1.18, `previous` v1.1.17, `verify` VERIFIED, DB `ok 41`.
  Rollback target for v1.1.19: v1.1.18.
- Pre-tag clean-copy suite at 1ada998 (copy HEAD read back): `Ran 1767 tests`, `OK (skipped=18)`,
  `EXIT CODE: 0`; skip set identical to the 3a3b01b run. Log `70_LOGS/v1119_pretag_clean.txt`, SHA-256
  C79EF3FF030A7213926D58F6D0C5D8DB4F12CA747C70B4E6045B516339DA81B6.
- Pre-tag checks: audited ddf602f is an ancestor of 1ada998; only the audit file differs; no code diff.
- `qualify` local and `--remote-check`: exit 0, JSON with tests 1767 (`70_LOGS/v1119_qualify_remote.txt`).
- Identity (runbook step 6): STAGED, VERIFIED, manifest SHA-256
  C2682A3652AE6D7517E067C3313B1F023BAD72E7C5E1D49BCD49EF71B1A7B4D8, 2854 files, 0 reparse points,
  registry.json SHA-256 06829A2B...0CCFD (`70_LOGS/v1119_identity.txt`). TEMP staging folder removed.

## The stop

`RECOVERY_TOOLS_PREFLIGHT_v1119.ps1 -Mode Clone -Commit 1ada998...` exit 1:
`PREFLIGHT STOP: 1 import candidates ... candidate: 20_SRC\psutil\_psutil_windows.pyd`.
The file is tracked (blob 6c73e366, added b775feb 2026-11-09). The v1.1.8 script refuses every `.pyd`.
It is the only tracked .pyd/.pyc/.pyo/.pth. `-Mode ScanT` on T: would stop on it too. v1.1.17/v1.1.18
used expedited install paths that did not run this preflight (HYPOTHESIS from the runbooks; not traced).

Proposed fix (DRAFT, unreviewed): `RECOVERY_TOOLS_PREFLIGHT_v1119_PROPOSED.ps1` exempts only that path at
that blob. Builder tests: Clone exit 0, Check exit 0; changed blob, untracked `.pyd` and a `.pyc` beside
it are each still reported. Review prompt:
`C:\Users\cdreh\_investigations\V1119_INSTALL_20261112\CODEX_REVIEW_PREFLIGHT_v1119.md`.

Leftover scratch (mine, TEMP, harmless): `jx-recovery-tools-069154416e3e` (failed clone) and
`jx-recovery-tools-98b5d43c4442` (draft-tested clone). The suite copy `jarvis-suite-copy\v1119-pretag`.

## UNVERIFIED

- Dry run, install, post-install checks: not started.
- Whether `INSTALLED_STATE_CHECK_1-6.py` and `P03_POST_CHECKS.py` fit schema 42 (runbook item).
- Restorability of any `.jvbk`; recovery key presence (CJ only).

## Known issues

- Intermittent `test_private_access_browser` (UNRESOLVED; passed in this run).
- Audit LOW 1: `40_TESTS/test_gui_server_backlog.py` leaves an OS temp dir (next release).
- Audit LOW 2: "every pending chat row uses chat.send" wording too broad (doc wording; corrected here:
  ordinary dashboard sends use `chat.send`; the existing `no_think` retry can enqueue a copied question).
- `pilot.py:80,104,126` import `jarvis_services` (upward import, recorded only).

## How to continue

1. Codex reviews the two preflight files with the prompt above.
2. If READY and CJ approves: replace `RECOVERY_TOOLS_PREFLIGHT_v1119.ps1` with the reviewed content (new
   blob), commit, then runbook step 7 (Clone), clear caches + ScanT, step 8 dry run, G2, Apply.
   The tag v1.1.19 does not move; the preflight lives in 10_DOCS and is not part of the tag check.
