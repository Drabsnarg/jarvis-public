# ENGINE_NOTES - JARVIS-ENGINE project notes

Created: 2026-10-17 (Q1). Author: Claude Code (builder).
Purpose: the project-specific notes that do not belong in the shared builder rules. The root `CLAUDE.md` is a verbatim copy of `00_SHARED/10_RULES/CLAUDE.md` and must stay that way; anything specific to this repo goes here.
Source of the legacy items: `10_DOCS/LEGACY_CLAUDE_20260525.md` (the pre-AITOOLS `CLAUDE.md`, 47 lines, moved unchanged with `git mv`). Line refs below point into that file. Corrected per audit F10 (`60_AUDIT/AUDIT_20261017_phase0-ground-truth.md`): only rules that are actually written in the legacy file are listed as kept.

## 1. Legacy rules kept (not stated anywhere else in AITOOLS)

| # | Rule | Legacy line |
|---|---|---|
| K1 | Mental model: Jarvis is the orchestrator plus memory. Claude is a faculty Jarvis calls on, not the brain. (The legacy wording "escalates hard reasoning to the Claude API" is superseded by Q6 below: no API key, `claude -p` only.) | L9, L11 |
| K2 | Input (STT) and output (TTS) are clean swappable interfaces, stubbed with TODOs, never faked. | L30 |
| K3 | A skill that touches user data is tested against a copy, never the live file. | L34 |
| K4 | Headless stall: large one-shot `claude -p` tasks can hang. Break work into small, individually testable steps. | L43 |

## 2. Legacy rules already covered elsewhere (no copy needed)

| Legacy rule | Legacy line | Now covered by |
|---|---|---|
| Core vs skills, never blur the boundary | L18 | JUA constraint 1 |
| Rule-based routing, no local LLM | L20 | JUA constraint 2 |
| SQLite memory in core | L22 | JUA constraint 3 |
| Retrieval, not sending the whole DB | L24 | JUA constraint 4 |
| Keys from env, never hardcoded | L26 | JUA constraint 6, narrowed by Q6 (no Anthropic key at all) |
| Plan first, small tested steps, honesty, one next step | L47 | `00_SHARED/10_RULES/CLAUDE.md` |

JUA = `T:\010_AITOOLS\JARVIS\10_DOCS\Jarvis Unified Architecture.md`, section "Architecture constraints" (constraints 1-11, referenced, not copied).

## 3. Legacy items NOT carried forward

| Item | Legacy line | Status |
|---|---|---|
| "Graduate to Python Agent SDK later" | L28 | **Parked.** A future option, not a locked rule. Revisit only with an evaluation that is compatible with Q6 (subscription login, no API key). |
| Python 3.14 | L7 | An environment statement, not a rule. Open choice Q5 (3.12 is what is installed on machine CJ). |
| Voice may run on Windows rather than WSL | L30 | An open placement question in the legacy file, not a WSL mandate. AITOOLS runs native Windows (SYS section 8). |
| Phase 1/2/3 plan, incl. the "instruct Claude Code" skill | L32-L38 | Stale. Replaced by the JUA phase plan 0-6. "Instruct Claude Code" is dropped where it would target AITOOLS projects (JUA constraint 10); the other old skills are parked (Q11). |
| Billing gotcha "separate credit pool from 2026-06-15" | L42 | Stale. The change was paused (Phase 0 doc g.1). |
| `ANTHROPIC_API_KEY` from env | L26 | Superseded by Q6. |

Not a legacy rule: the tracker sheet name and its 10 columns live in `skills/tracker/skill.py:9-21`, not in the legacy file. The flat layout (`core/`, `skills/`, `scripts/`) is the observed code organization, not a legacy rule.

## 4. Settled decisions (CJ, 2026-10-17)

- **Q1 (applied):** legacy `CLAUDE.md` moved to `10_DOCS/LEGACY_CLAUDE_20260525.md`; root `CLAUDE.md` = the shared builder rules, verbatim; this file holds the project notes.
- **Q2/Q3 (host):** DRABSNARGS-PC is the hub. Operation eases into 24/7, starting with while-home hours. The mini PC and an iMac Pro VM are possible future hosts, subject to native mount visibility; not current work. Cloud hosting is rejected. Host name and data paths go in configuration, never baked into code.
- **Q6:** no `ANTHROPIC_API_KEY`. All Claude use is `claude -p` on CJ's subscription login, through one wrapper (Phase 0 doc h, `claude_call()`).
