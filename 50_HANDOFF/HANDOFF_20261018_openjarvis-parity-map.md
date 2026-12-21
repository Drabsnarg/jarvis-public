# HANDOFF 2026-10-18: OpenJarvis parity map with CJ decisions D1-D16

To: Codex (auditor). From: Claude Code (Opus 5.5), builder, on machine `CJ`.
Preconditions CONFIRMED: `(Get-Volume -DriveLetter T).FileSystemLabel` -> `AITOOLS`; pwd `T:\010_AITOOLS\JARVIS-ENGINE`; branch `main`; `git fetch` then `git pull --ff-only` -> `Already up to date`; `git status -sb` -> `## main...origin/main` (clean). Start HEAD `1fe5b17`.
Capabilities this session: file read/write, command execution (PowerShell), network (web fetch of OpenJarvis pages, git fetch/push).

Planning only. No code changes, no installs, and `main.py`, the skills and the scripts were not run.

## What was written and why
- `10_DOCS/OPENJARVIS_PARITY_MAP.md` (commit `6c52f17`). It records CJ's decisions D1-D16 (approved 2026-10-18) and two framing decisions: OpenJarvis is the outline, not the codebase; reimplement rather than copy, and any copied code keeps Apache 2.0 `LICENSE`/`NOTICE` plus an attribution comment. It then maps every OpenJarvis component onto this engine and proposes a build order.
- Sections: 1 purpose and status (with the sources table), 2 recorded decisions D1-D16 plus the unchanged rules, 3 component map (34 OpenJarvis rows + 13 NEW rows), 4 build order (PROPOSED) with conflicts C1-C8, 5 superseded baseline constraints, 6 open questions (18).
- Why: JARVIS-ENGINE will follow OpenJarvis closely, and the decisions change several locked baseline constraints. They need one written place before any build.

## Sources read (all 2026-10-18)
- In this repo: `RESUME.md`, `50_HANDOFF/HANDOFF_20261017_phase0-reaudit-fixes.md`, `60_AUDIT/AUDIT_20261017_phase0-reaudit2.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, and the code (`main.py`, `core/`, `skills/`, `scripts/` headers, `requirements.txt`, `.env.example`). Read only.
- Baseline (read-only, authorized by CJ): `T:\010_AITOOLS\AITOOLS-PROTOCOL\10_DOCS\Jarvis Unified Architecture.md`. This first path worked. The fallback `T:\010_AITOOLS\JARVIS\10_DOCS\...` does not exist (`Test-Path` -> `False`), although RESUME and the Phase 0 doc still cite that path.
- OpenJarvis, by web fetch only (no clone, no install, nothing written to T:): the README (S1) and 21 docs pages (S2-S22, URLs listed in doc section 1.1). Limits: the fetch tool returns a model-made rendering, not raw HTML, and three long pages (configuration, user-guide/agents, evaluations) were read only to 100k characters.

## CONFIRMED vs UNVERIFIED
Label occurrences in the doc (`-split` count, including the one-line legend): CONFIRMED 38, UNVERIFIED 21, HYPOTHESIS 14. These count occurrences of each label, not distinct claims.
- **CONFIRMED (ran or read):** preconditions; volume label; baseline path; every "ours today" cell (code read at `1fe5b17`, plus `Select-String` for `subprocess|claude|anthropic|ollama|keyring|schedul|http` -> only `core/config.py:9` and `scripts/download_piper_voice.py:10`); every OpenJarvis fact marked with an S-source; the doc's structure (below).
- **UNVERIFIED:** OpenJarvis details absent from the pages read (doc 6.18: what the Rust extension does, the Windows task's definition in `deploy/windows/README.md`, `doctor`'s full checks, whether telemetry leaves the device, voice input, `render.yaml`); FTS5 availability in the host's sqlite3 (exact test in doc row 16); Credential Manager access from Python (6.11); all third-party pricing and terms (6.1-6.3, 6.12).
- **Nothing in the doc is built or tested.**

Verification run on the written file:
- `Select-String -Path 10_DOCS\OPENJARVIS_PARITY_MAP.md -Pattern '^#'` -> sections `## 1.` to `## 6.` present in order; `### D1` to `### D16` present (each checked with its own `-Pattern "^### D$n "` -> True).
- The component-map rows parsed (pipes inside code escaped as `\|`): 47 rows, each with 9 cells, none with an empty decision cell. Verdicts: KEEP 2, ADAPT 24, DROP 7, NEW 14. 5 rows say "no decision applies" or "no new decision".

## Superseded baseline constraints (baseline not edited)
- Constraint 2 ("No LLM in the router, and no local LLM anywhere"): D1 (in part; rules still pick the lane), D2 (local LLMs allowed), limited by D16.
- Constraint 5 (`claude -p` in one swappable function): amended by D2/D3 (Claude is the last fallback inside one multi-provider wrapper).
- Constraint 6 ("API keys come from environment variables only"): D9 (Windows Credential Manager).
- Constraint 11 ("Claude is called only for ambiguous judgment and for digests"): amended by D1/D2.
- Also: the Digest layer row "Calls the Claude API"; the reference-section framing of OpenJarvis; comparison-table rows (next step, models, keys); "Don't borrow: the LLM router, local-model dependence, or keys stored by the GUI"; prospecting "its own keys from the environment".
- In this repo (not edited): Phase 0 doc Q8 default (SMTP password in `jarvis.env`) is superseded by D9. Phase 0 Phase 1 gate item 6 (no `claude` spawn site) is in tension with build step 1 (C1).

## Files touched
- `10_DOCS/OPENJARVIS_PARITY_MAP.md` (new, commit `6c52f17`)
- `RESUME.md` and this handoff (handoff commit)
- Not touched: `CLAUDE.md`, `AGENTS.md`, `10_DOCS/LEGACY_CLAUDE_20260525.md`, `10_DOCS/ENGINE_NOTES.md`, `10_DOCS/PHASE0_GROUND_TRUTH_20261017.md`, all code. Check: `git diff --stat 1fe5b17 HEAD` should list only the three files above.

## How to check
- `git show --stat 6c52f17` -> one added file.
- `Select-String -Path 10_DOCS\OPENJARVIS_PARITY_MAP.md -Pattern '^#'`
- Spot-check OpenJarvis claims against the S-URLs in doc section 1.1 (web only).
- Spot-check "ours today" cells against the code at `1fe5b17`.

## Known issues and limitations
- Reaudit2 findings F1/U4 (MEDIUM) and P1 (LOW) are still open. Phase 0 status is unchanged.
- OpenJarvis was read through a summarizing fetch tool, so quoted fragments may differ slightly from the raw pages. Claims not seen in the pages read are UNVERIFIED, not "absent".
- Verdicts not dictated by a decision, every proposed phase, and the whole build order are proposals.
- `core.autocrlf=true`: git warns that LF will become CRLF in the new files (same open `.gitattributes` question as before).

## Needs CJ decision
1. Approve or change the build order (doc section 4), including how it relates to the JUA phases (conflicts C1-C8, open question 6.17).
2. Update the baseline (`Jarvis Unified Architecture.md`) in the AITOOLS-PROTOCOL chat for D1, D2, D9 and the rows in doc section 5. It was not edited here.
3. Open questions (doc section 6), most urgent first: 6.3 free-tier data-use terms per provider (gates every free-tier lane); 6.4 local models and whether D16 covers local speech models; 6.15 the phone path for ack, kill switch and approvals; plus 6.1 Twilio pricing, 6.2 Pushover vs ntfy, 6.5 memory-import formats, 6.6 N minutes before a call, 6.7 quiet hours, and 6.8-6.17.
