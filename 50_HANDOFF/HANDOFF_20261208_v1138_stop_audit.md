# HANDOFF 2026-12-08 — v1.1.38 (F2 memory) STOPPED before install: audit r3 NOT READY after the 2 allowed fix rounds

Builder: Claude Code (Opus 5.5), unattended under **D155** (Part A of CJ's 2026-12-08 prompt) with **D156** recorded (Part B).
Labels: CONFIRMED (ran and saw) / UNVERIFIED / HYPOTHESIS. No password / hash / token / key column selected. Nothing sent.
Live system untouched: **v1.1.37 (ACCEPTED) stays live**, healthz 200 (read 2026-12-08). No tag, no install, no grant or setting change.

## Why the run stopped
D155: "max 2 fix rounds"; "any STOP ends the run". Audit rounds on v1.1.38:

| Round | Audited HEAD | Verdict | Blocking finding | Fix |
|---|---|---|---|---|
| r1 | `bef3324` | NOT READY | one-word approved fact passed the search guard | round 1 `842b338` |
| r2 | `994075a` | NOT READY | a CLOSED fact, and a current fact older than the guard's 2,000-row window, passed the search guard | round 2 `96de84b` + re-pin `5d7ab10` |
| r3 | `6a01e2c` | **NOT READY** | **HIGH:** a memory-marked AGENT run can fetch an exact-granted URL that holds a fact: `agent_tools.py` `web_fetch` / `fetch_public_url` (288-319, 364-390) never call `memory_facts.leaks()` (chat's fetch does). Needs CJ to have granted that exact URL; the model cannot pick a new URL in a sensitive run. LOW: prompt retrieval still uses the newest-2,000 current facts window (a large-database edge, not a leak). | **none: no third round allowed** |

Audit files: `60_AUDIT/AUDIT_20261207_v1138_r1.md`, `..._20261208_v1138_r2.md`, `..._20261208_v1138_r3.md`. Codex commits
`8e60c1b`, `9dd97a1`, `2f5782d` each checked (parent = the audited HEAD, one file, blob = the untracked copy) and fast-forwarded
unchanged, pushed (CONFIRMED). r3 says the round-2 search fixes close both r2 leaks and the focused suite (671) passes.

## What was done this session (all CONFIRMED unless marked)
- Codex audit r2 (fresh run) at the pause-record HEAD `994075a`, then fix round 2 (see `HANDOFF_20261207_d155_run.md`
  "2026-12-08"): test-first (RED 4, then 16 + 1 error; GREEN 21), focused 25 modules Ran 684 OK, **Full suite on a clean clone
  of `5d7ab10`: Ran 3100, OK (skipped=17), exit 0, 0/190 healthz missed** (`70_LOGS/v1138_full_clean_r3.txt`).
- Sub-agents (CJ asked for them where appropriate): (1) review of the unreviewed install docs tooling: USABLE, LOWs fixed in
  `v1138_playbook_edit.py` (dates, the P-10 "no migration either way" sentence, the fix-handoff name); (2) derivation of the
  v1.1.38 step scripts + live checks (`70_LOGS/v1138_{tag,identity,prep,backup,apply,step11,acceptance}.ps1`,
  `v1138_fill_step9.py`, `v1138/v1138_memory_check.py` (repo dry run PASS 8/8 on the r2-fix working tree),
  `v1138/v1138_live_reads.py` (not run)); the builder diffed each against its v1.1.37 source; (3) a security review of fix
  round 2 that found the gaps folded into round 2. It did NOT look at the agent fetch tools' exact-grant path (its table
  covered agent fetch only for the "sensitive tag refuses" case), which is the r3 finding.
- D156 recorded (`4daa7ef`). Not started: gated on the last D155 release ACCEPTED.

## Deviation (reported)
A leftover `printf` wrote one stray file `T:\010_AITOOLS\s.txt` (a commit-message copy, 236 bytes) OUTSIDE the project folder at
13:09. Moved (not deleted) to the session scratchpad the same minute; nothing else was written outside the project.

## For CJ: options (pick one)
- **A (recommended): approve ONE more fix round (r3 fix) for v1.1.38**, scope = the r3 HIGH only (+ the r3 LOW if CJ wants):
  `leaks()` on the requested URL and every redirect target in both agent fetch tools whenever the run has held facts,
  test-first with a recording transport; Full suite; fresh Codex audit r4; READY -> install as v1.1.37's, live proof, ACCEPTED;
  then D155 items 3, 4, 5, 7, 8(b), 9 and D156 as planned. NOT READY at r4 -> STOP again.
- **B: drop F2 memory from this plan** (v1.1.38 stays unreleased on main) and continue D155 item 3 on top of it — NOT
  possible without a revert or a branch (main already holds F2); would need CJ's decision on how (no history rewrite).
- **C: stop the plan here.** v1.1.37 stays live.

Next prompt for A (CJ to paste): "D157: approve ONE more v1.1.38 fix round for audit r3's HIGH (agent fetch URLs checked by
memory_facts.leaks incl. redirects; also fix the r3 LOW), then fresh Codex audit r4; READY -> continue D155 from the v1.1.38
install and then D156 as already approved, unattended. NOT READY -> STOP."

## Open / UNVERIFIED
- The install tooling has only been dry-run (no real `10_DOCS` v1138 docs written; `v1138_fill_step9.py` dry fill on a
  snapshot only; `v1138_memory_check.py` must be re-run on the final code; `v1138_live_reads.py` never run).
- HYPOTHESIS: a text-matching guard keeps finding new channel gaps round after round; a next round should first list EVERY
  outbound channel a memory-marked run can reach (search, both agent fetch tools incl. exact grants and redirects, chat fetch,
  MCP, watchlist / pilot, research children) and test each with a recording transport before the audit.
