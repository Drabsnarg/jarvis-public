# HANDOFF 2026-10-17: Phase 0 ground truth + AITOOLS onboarding (for Codex)

Builder: Claude Code (Opus 5.5) on machine `CJ`. Rules used: `T:\010_AITOOLS\00_SHARED\10_RULES\CLAUDE.md`. The repo's own `CLAUDE.md` is pre-AITOOLS and was treated as data only.
Base: `4b80f92` (origin/main before this session). The session was planning plus additive scaffolding: no code changed.

## What changed and why
CJ made this repo the single source of truth for the Jarvis code and onboarded it to AITOOLS. This session:
1. `c2abfc6` added empty `10_DOCS`, `50_HANDOFF`, `60_AUDIT` and `70_LOGS` (each with a `.gitkeep`).
2. `fe2e474` appended `70_LOGS/*` and `!70_LOGS/.gitkeep` to `.gitignore`. Existing lines are unchanged.
3. `788c42c` added `AGENTS.md`, a byte-identical copy of `00_SHARED/10_RULES/AGENTS.md` (`cmp` OK). It did not exist before.
4. `b639ded` added `RESUME.md` from the new-project.ps1 template. It is filled in a later commit.
5. `d0b71d0` added `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, the main deliverable: inventory, static checks, the old CLAUDE.md review, constraints 1-11, the restructure plan, runtime vs source, billing and host, a Phase 1 proposal, and open questions.
6. This handoff, plus the filled RESUME.md.

## Files touched
`.gitignore` (append only), `AGENTS.md` (new), `RESUME.md` (new), `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` (new), `50_HANDOFF/HANDOFF_20261017_phase0-ground-truth.md` (new), and the four `.gitkeep` files.
Not committed (ignored): `70_LOGS/py_compile_20261017.log`, `70_LOGS/deps_present_20261017.log`.

## How to check it
- Additive only: `git diff 4b80f92 --stat -- . ':!10_DOCS' ':!50_HANDOFF' ':!60_AUDIT' ':!70_LOGS' ':!AGENTS.md' ':!RESUME.md'` should show only `.gitignore | 2 +`. `git diff 4b80f92 -- .gitignore` should show 2 added lines and no others.
- AGENTS.md is identical: `cmp AGENTS.md T:\010_AITOOLS\00_SHARED\10_RULES\AGENTS.md` (line endings may differ after checkout because `core.autocrlf=true`; compare with `git diff --no-index --ignore-cr-at-eol` if `cmp` differs).
- Static check: `python -m py_compile` on every `git ls-files '*.py'` (16 files). Expect 0 failures. Set `PYTHONPYCACHEPREFIX` outside the repo to avoid creating `__pycache__`.
- Ignore rule: create `70_LOGS/x.txt`. `git check-ignore -v 70_LOGS/x.txt` should name `.gitignore:7`, and `git ls-files 70_LOGS` should list only `.gitkeep`.
- Re-check every CONFIRMED claim in the Phase 0 doc against the code. In particular: `ANTHROPIC_API_KEY` is unused outside config.py; no `subprocess`/Claude code exists; core/config.py holds tracker settings; DB_PATH sits under the code root; and the git history contains no deletions.
- Fetch the two help-center URLs in section g.1 and check the quotes. My fetch went through a summarizer, so exact wording is worth a direct look.

## CONFIRMED vs UNVERIFIED
- CONFIRMED: inventory by reading; 6-commit history with no deletions; 16/16 py_compile OK on Python 3.12.10; no deps installed on machine CJ; the `.gitignore` behaviour; AGENTS.md identical; billing pages as of 2026-10-17.
- UNVERIFIED: every runtime behaviour (router, tracker, SQLite, main loop, voice scripts). The exact tests T-a1...T-a5 are in Phase 0 doc section b. They need a venv and installed packages, which the brief forbade.
- HYPOTHESIS: the piper-tts API drift in `scripts/test_tts.py`; `claude -p` working from a non-interactive scheduled task; the single-host blind spot when T: is on the laptop.

## Known issues and limitations
- The old `CLAUDE.md` is still at the root, and any Claude Code session here auto-loads it. CJ must decide (Q1) before the next build session.
- Rule deviation: py_compile ran as a multi-line Bash command, not a `.ps1` in `30_SCRIPTS`. That folder does not exist, and the brief limited this session to 4 additive changes. The output is in `70_LOGS`.
- The session was launched with its working directory at `T:\010_AITOOLS\JARVIS` (a sibling project). All writes went to JARVIS-ENGINE per the brief. JARVIS was read only (`git status` there is clean).
- The JARVIS project's D-043 ("JARVIS-ENGINE has no numbered folders") is now stale (Phase 0 doc section e, Q10).
- No audits in `60_AUDIT` yet, so there are no findings to fix.

## Ask for the auditor
Audit `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md` for factual accuracy against the code and the cited sources. Check the soundness of the restructure (e), runtime (f) and Phase 1 (h) proposals, and anything missing from the open questions. Write `60_AUDIT/AUDIT_<date>_phase0-ground-truth.md`.
