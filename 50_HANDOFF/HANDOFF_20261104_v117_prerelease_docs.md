# Handoff: v1.1.7 pre-release docs pass — 2026-11-04

Builder: Claude Code (Opus), docs-only. Scope was `10_DOCS/`, `50_HANDOFF/` and `RESUME.md`. No tag, install, code, script, test or config change, and no `C:\Jarvis` access.

## What changed and why

- **L3 fixed.** The release plan now has a governing sequence based on D68/D69 and Session B §10.2 as amended. The older production sequence is marked superseded and kept as history.
- **RESUME status block.** Records both Claude audits, the READY verdict, test counts, CJ's 2026-11-04 rulings and the remaining steps with owners.
- **Playbook P-03 drafted.** Roll back v1.1.7 to v1.1.6. Marked DRAFT until CJ signs.
- **1-6 checks drafted.** Exact read-only installed-state checks with expected results. Not run.

## Files touched

| File | Change |
|---|---|
| `10_DOCS/RELEASE_PLAN_20261102_maintenance.md` | Updated |
| `RESUME.md` | Updated |
| `10_DOCS/RECOVERY_PLAYBOOK_P03_ROLLBACK_v116.md` | New, DRAFT |
| `10_DOCS/INSTALLED_STATE_CHECKS_1-6.md` | New, DRAFT, not run |
| `50_HANDOFF/HANDOFF_20261104_v117_prerelease_docs.md` | New |

## How to check it

- `git diff 2b4f0a8 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` must be empty.
- `git diff --name-only 2b4f0a8 HEAD` must list only allowlisted paths.
- Read section 1 of the playbook first. It holds the decisions for CJ.

## CONFIRMED

- Release trees are unchanged since `2b4f0a8`.
- All P-03 line citations and script behaviour were read from the code. That covers conditional data restore, target selection, the skipped data step when no backup is found, and the forward switch on a second run.
- The expected v1.1.6 `MANIFEST.json` hash was computed from git with a method that reproduced two known manifests exactly (2b4f0a8 and 0262384).
- Tool blob pins match `git hash-object` on the checkout.
- The 1-6 script compiles, and the names it relies on exist in the source. Its release and DB calls follow the retained `70_LOGS/independent_v116_installed_probe.py`.

## UNVERIFIED

- **The 1-6 script has never been run.** Only its syntax was checked.
- **Everything about the installed PC**, including whether the installed v1.1.6 manifest matches the expected hash. The 1-6 read settles this.
- **P-03 itself has never been run or drilled** (K11, roadmap 1-2). Settling test: the 1-2 drill on an isolated copy.
- **P-03's commands.** The rollback script is fixture-tested, but this exact step sequence has not been executed.

## Known issues and limits

1. **Data restore differs from the brief.** Rollback restores the DB and manager files only if the integrity-and-schema result differs or the DB is missing. v1.1.7 keeps schema 22, so a normal rollback changes code only and keeps live data. No forced restore exists in the script. CJ decides in playbook section 1.
2. **v1.1.6 never had a different-model audit** (K9, 1-4). The Claude audit covered `v1.1.6..2b4f0a8` only, so that backlog stays open. It also stays a D80 gate. Signing P-03 means accepting v1.1.6 on that basis.
3. **`previous` can fall through to v1.1.5** if v1.1.6 fails its manifest. P-03 stops on that.
4. **A second run of the rollback script switches forward to v1.1.7**, because manual rollback does not mark v1.1.7 failed. P-03 forbids a second run.
5. **No D67 wording was found in the plan.** The real problem was that its sequence predated D68/D69, so that sequence is what was superseded.
6. **The repository pins no model digest**, so 1-6 records a first baseline and cannot compare one.
7. **The §10.4 journal and P-04 do not exist.** P-03 uses a dated handoff as the interim record and has no pre-approved next step after a failed rollback.
8. **Session B line 453 expects an installed `config.json`.** The code reads the shipped `default_config.json`, so 1-6 reads that plus `engine_state`.
9. **Commit `eb20ba3` wrote two control bytes, including a NUL, into `RESUME.md`** through a string-escaping mistake in the K21 path. Commit `38aa376` repaired it and the repair was checked: no control bytes remain, and the diff shows only intended lines. The bad bytes remain in the history of that one commit. History was not rewritten.

## Remaining steps, in order

| # | Step | Owner |
|---|---|---|
| 1 | Run the 1-6 read and record results | CJ authorizes; builder runs |
| 2 | Fill in P-03 section 2, CJ decides section 1, different-model review, CJ signs | CJ, auditor |
| 3 | Immutable v1.1.7 tag: `Audit: 60_AUDIT/AUDIT_20261104_claude_v117_confirm.md`, `Tests: 1448`, on a commit containing that audit | CJ authorizes; release owner |
| 4 | `qualify --remote-check` | Release owner |
| 5 | Record tagged-commit hashes and seven pins | Release owner |
| 6 | Host dry run, no Apply | CJ authorizes; builder runs |
| 7 | Verify target, rollback target, backup and recovery key | Builder |
| 8 | Record material state, risk statement and evidence bundle hash | Builder |
| 9 | Exact CJ approval, immediately before install | CJ |
| 10 | Installer Apply | CJ |
| 11 | Post-release verification | Builder |

Not in this list: L1 and L2 go in the next candidate, K3 after v1.1.7, and the K9 backlog and 1-2 drill remain open under D80.

**Next single action:** CJ authorizes the 1-6 read.
