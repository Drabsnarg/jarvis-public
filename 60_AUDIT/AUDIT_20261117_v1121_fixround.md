Audited HEAD: 2284f08f0fcde620a08e23167adff996f84c0f35

## Verdict

**READY.** The fix-round changes pass the focused tests and preserve the checked grant, Gmail, send, release, and installer boundaries. The remaining findings are LOW and NON-BLOCKING under CJ's 2026-11-17 severity policy; the installed-account acceptance checks remain for step 11.

Audit run in CJ's Codex app session with filesystem sandboxing disabled, accepted by CJ 2026-11-17.

## Findings

### LOW — NON-BLOCKING — A non-string tool name can escape plan refusal

- **File and lines:** `20_SRC/jarvis_engine/task_record.py:128-130`; caller `20_SRC/jarvis_engine/planner.py:196-201`; worker `20_SRC/jarvis_engine/agent_work.py:99-107`.
- **What happens:** A PLAN step with a JSON object or list as `tool` raises `TypeError: unhashable type` at `tool not in granted`. The planner catches only `PlanRefused`, so the worker marks the task `failed` with `error_TypeError` instead of giving the model its normal one-reprompt refusal. No tool runs. A valid but ungranted string is refused normally and its name is sanitized by `_name`.
- **What should happen:** Refuse any non-string tool name through `PlanRefused`, with a code-written, safe detail.
- **Evidence and reproduction:** In the detached worktree, passed `PLAN {"steps":[{"tool":{"evil":"value"},"args":null,"expect":"x","check":{"kind":"tool_ok"}}]}` to `parse_plan(..., {"gmail"}, 5)`; it raised `TypeError`. The same result occurred for `"tool":["gmail"]`. Reading the caller and worker confirms the task outcome. **Confidence: CONFIRMED.** This malformed-model-output edge does not execute an ungranted tool or break valid planning. Fix in v1.1.22.

### LOW — NON-BLOCKING — Fix 3 harness uses system temporary storage

- **File and lines:** `30_SCRIPTS/v1121_fix3_harness.py:39-42,110-112,166-187`.
- **What happens:** The harness creates its live-like home and load churn under `tempfile.mkdtemp()` without `dir=`, so its scratch files are outside `70_LOGS`. The live DB is opened `mode=ro`; its final summaries go to `70_LOGS`.
- **What should happen:** Keep all harness scratch files under `70_LOGS`, consistent with this project's audit scratch rule.
- **Evidence and reproduction:** Exact code path read; on Windows, `tempfile.mkdtemp()` uses the configured temporary directory. Run with a temporary-directory probe to identify the resolved location on this host. **Confidence: STRONGLY INDICATED.** The harness was not rerun because it deliberately loads the live host; this does not change installed code. Fix in v1.1.22.

## What works

- **Commit and scope — CONFIRMED:** `origin/main` and detached-worktree HEAD are `2284f08f0fcde620a08e23167adff996f84c0f35`; `git diff 982e6f9b30458b61872a91617a616895a9998ab4 HEAD -- 20_SRC 30_SCRIPTS 40_TESTS` is empty. The diff from tag commit `103d5e8` was reviewed. The main checkout's unrelated changes were untouched.
- **Fix 1 — CONFIRMED:** `task_record.py:49-75,78-160` repairs bare placeholders only outside JSON strings, accepts `expect` as text, defers placeholder args and post-search Gmail IDs/web URLs, and retains check/step/grant validation. Direct escaped-quote/backslash/nested/Unicode-ellipsis probe preserved string values and repaired bare placeholders. `planner.py:57-97,100-116,183-203,287-324` uses a concrete PLAN example, excludes the TOOL-line paragraph from planning, keeps the TOOL-line instruction at step time, and sends each tool call through `grants.use`. `_op_as_tool` only applies at Gmail steps and refuses conflicting `op`; ungranted operations remain subject to `agent_tools.py:458-476`. `send` and `delete` are absent from `db.GMAIL_OPS`; `propose_send`, `trash`, and `mark_spam` retain their proposal-only workflows. The captured spam-filter/inbox-watcher PLAN lines parse. Focused `test_v1121_fixround.py`: 34/34 OK; its red-on-103d5e8 log records 6 failures and 6 errors among 27 tests. The development capture reports first-attempt plans 5/5 spam-filter, 5/5 inbox-watcher, 5/5 send-card, and 3/5 research (5/5 within two). Fake-Gmail E2E replay records label and archive effects in 3/3 spam runs and three code-generated notices per inbox run.
- **Deferred steps and safety — CONFIRMED:** `agent_tools.py:430-437,466-476` records IDs from this run's Gmail reads and rejects changes to unknown IDs; `grants.py:314-421` applies effective grants, permissions, caps, kill/pause, and mail/web taint. `agent_tools.py:317-375` sends web search through `research_desk`/query privacy and limits fetch to approved domains/URLs or exact search results, including redirect checks. These gates were unchanged from `103d5e8`. The focused and adjacent tests passed: `test_v1120_s3.py` 81/81, `test_agent_gmail.py` 7/7.
- **Fix 2 — CONFIRMED with a limit:** `agents.py:922-934` refunds a same-day `no_valid_plan` run; `use_ai` calls remain counted in `grants.use`. `agent_work.py:152-195` stores code-written reasons, stops after adjacent identical refusals, retains normal retries for different reasons, and checks cancel/pause before that stop. A direct maximum-detail probe measured the final reason at 199 characters. `runs_today` keys by date (`agents.py:625-628`). One production worker runs planned tasks (`agent_work.py:28,99-149`); midnight can leave yesterday's count unrefunded but cannot subtract today's count unless another same-agent run increments it concurrently during the crossing. That concurrent case was not reproduced.
- **Fix 3 and unchanged gates — CONFIRMED:** `v1121_fix3_harness.json` records live beat age 83.35 seconds under load, 2/31 missed live-like self-checks, and clean recovery. The cause is unproven; `dashboard.py:15` still has `STALE_S = 90`. No release-tool, installer/deploy-library, claims-gate, permissions, or grants files changed. No assignment to `_gmail_mutations_enabled` or `_calendar_mutations_enabled` appears in `20_SRC`.
- **Registry and full suite — CONFIRMED:** `registry.json` changed only SHA-256 fields; `python -I -B 30_SCRIPTS/repin_services.py` printed `every service pin is current`. `v1121_full_clean2.txt` records `Ran 2244 tests`, `OK (skipped=18)`, `EXIT CODE: 0`. The earlier full run's three failures are documented: the focused runner's bare `python` defect, subsequently moved from `30_SCRIPTS`, and a separately rerun intermittent browser navigation failure.
- **Claims gate — CONFIRMED:** Calling `claims.gate` with `I labelled and archived 2 messages as spam.` and no completed label/archive items returned both `Not done` notes; completed label and archive items for the same IDs returned none (`claims.py:221-264`).

## What could not be checked

- The fixed planner's real Gmail account behavior, send-card click path, production research fetch, and install/rollback await the qualified install and step-11 live checks under D116. The model capture and E2E replay use live specs or a real local model but fake Gmail; they do not prove installed-account behavior. **Confidence: UNVERIFIED;** run the specified step-11 live checks and inspect the task record, Gmail journal, claims-gated answer, health, and release verification.
- The dashboard beat stall's cause remains unknown. **Confidence: UNVERIFIED;** instrument self-check and SQLite beat-write latency separately under the bounded load before changing the timeout.
- The 24-spinner Fix 3 harness was read, not rerun, to avoid extra load on the live service. The full 2244-test suite was read from its clean-run log, not rerun, as requested.

VERDICT: READY
