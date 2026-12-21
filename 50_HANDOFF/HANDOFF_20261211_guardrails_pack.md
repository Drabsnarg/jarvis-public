# HANDOFF 2026-12-11: guardrails pack (D164)

Builder-only, no Jarvis feature code; the live v1.1.39 is untouched. Branch `feat/guardrails`, fast-forwarded into `main`. For the auditor: the plan says
tests plus a batched review, so please look at this with the next release (Codex is out of usage until 2027-01-08; D162 covers a fresh Claude).

## What changed
New folder `80_GUARDRAILS` (why not `30_SCRIPTS`: the recovery tools pin that tree). See its `README.md`.
- `10_DOCS/PROTECTED_FILES.md` + git `commit-msg` hook: a commit to a safety file must name a decision with a row in RESUME.
- git `pre-push` hook: no forced push, no deleting `main`, no moving or deleting a tag.
- `claude_guard.py`: the same for Claude Code, plus file edits outside the numbered folders. **OFF until CJ has seen it.**
- `pc-preflight.ps1`: PC idle and healthy check; `-Run` starts a job on the fast CPU cores.
- `10_DOCS/INSTALL_RUNBOOK.md` + `make_release.py`: one runbook; a release's scripts are generated from the proven v1.1.39 set.
- Stray root files (`da`, Aider's files, the empty `scripts` folder) moved to `_to_delete`, which git ignores. Nothing deleted; CJ empties it.
- Flaky tests: `fix/flaky-tests` was already in `main`; the page-speed cause (slow CPU cores) is what `pc-preflight.ps1 -Run` fixes.

## CONFIRMED
- `40_TESTS/test_guardrails.py`, 13 tests OK; 48 OK with the neighbouring suites. The commit hook refused a real commit here, then passed it with D164.
- `pc-preflight.ps1`: READY; `-Run` passed options, mask 65535, Normal priority and the exit code through; NOT READY started nothing.
- `make_release.py` with the real v1.1.39 facts gives back the real v1.1.39 files, except two known lines (the tag message and one comment).
  With example v1.1.40 facts: 13 files, all scripts parse, no old value left.

## UNVERIFIED
- The generated scripts on a real release; the Claude Code hook inside a live session; a Full suite with these tests in it (next release).

## Limits
Seat belts, not locks: any decision number gets a commit through, `--no-verify` skips the git hooks, and shell commands that write files are not checked.
