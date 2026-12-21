# 80_GUARDRAILS

Seat belts for the builder. No Jarvis feature code. They sit here, not in `30_SCRIPTS`, because the recovery tools check that
`30_SCRIPTS` is exactly what a release was audited with.

| File | What it does | On? |
|---|---|---|
| `protected_check.py`, `githooks/commit-msg` | A commit to a safety file (`10_DOCS/PROTECTED_FILES.md`) must name a decision | Yes, on this PC |
| `push_check.py`, `githooks/pre-push` | Refuses a forced push, deleting `main`, moving or deleting a tag | Yes, on this PC |
| `claude_guard.py`, `claude_settings_proposed.json` | Claude Code refuses `git reset --hard`, forced pushes, tag moves, and file edits outside the numbered folders | Yes since 2026-12-11 (CJ's yes), from `T:\010_AITOOLS\.claude\settings.json`, for every session started in T:\010_AITOOLS |
| `pc-preflight.ps1` | Is the PC ready for a Full suite or an Apply? Starts it on the fast CPU cores | Run by hand |
| `make_release.py` | Writes a release's install scripts; order of work in `10_DOCS/INSTALL_RUNBOOK.md` | Run by hand |

Git hooks on: `git config core.hooksPath 80_GUARDRAILS/githooks`. Off: `git config --unset core.hooksPath`. A fresh clone starts with them off.

Claude Code hook: it is `claude_settings_proposed.json` copied to `T:\010_AITOOLS\.claude\settings.json` (outside this project, because sessions start there). Off: remove that file.
Known gap: a shell command that writes a file outside the folders is not checked.
