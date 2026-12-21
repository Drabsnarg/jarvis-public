# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What Jarvis Is

Personal desktop voice assistant in Python 3.14. Not commercial.

**Mental model:** Jarvis is the nervous system + memory. It takes input, routes known commands to local code, escalates hard reasoning to the Claude API, and hands coding tasks to headless Claude Code. Claude is not the brain — it's a faculty Jarvis calls on.

- Jarvis = orchestrator + memory
- Claude API = reasoning cortex (on-demand)
- Claude Code (`claude -p`) = hands for building
- Desktop = body

## Architecture Rules

**Core vs. skills:** Stable core + modular skill plugins with a defined contract and template. Never blur the boundary.

**Routing:** Rule-based first. Known command → handled locally in plain code. Ambiguous input → escalate. No local LLM (revisit only if proven necessary).

**Memory/DB:** SQLite, lives in core. Foundational, not a bolt-on. Powers both functionality and "liveliness" via continuity.

**Token management:** Retrieval, not avoidance. Never send the whole DB to the API. Store locally, retrieve only relevant snippets per call. Per-call cost stays flat as DB grows.

**API key:** `ANTHROPIC_API_KEY` from environment / `.env` (git-ignored). Never hardcoded.

**Headless hand:** Start with `claude -p`. Graduate to Python Agent SDK later.

**I/O interfaces:** STT (input) and TTS (output) are clean swappable interfaces — stubbed with TODOs, not faked. Text-only now; voice drops in later. Voice layer may need to run on the Windows side rather than inside WSL — decide when we get there.

## Phases

**Phase 1 (current):** Text input → rule-based router → one real skill (add a row to a local `.xlsx` project tracker) → response. Proves the full pipeline. API and headless hand are scaffolded but unused by this skill. Always test against a *copy* of the tracker, never the live file.

**Phase 2:** More local skills one at a time (open app, create file, send email, instruct Claude Code); error-handling response pool; greeting.

**Phase 3:** Liveliness — personality prompt, varied response pools, proactive presence, memory continuity.

## Known Gotchas

- **Billing change 2026-06-15:** Agent SDK / `claude -p` usage on subscription plans moves to a separate credit pool. Verify before relying on it heavily.
- **Headless stall bug:** Large one-shot tasks can hang. Mitigation: break work into small, individually-testable steps. This is why build order matters.

## Working Style

Plan before building. Build in small, testable steps. Be honest when an approach is wrong. One clear next step at a time.
