# Ollama HTTP 500 on gpt-oss plan calls: version check and recommendation (v1.1.29, D140 fix C)

Builder: Claude Code (Opus 5.5), 2026-11-26. **Report only: nothing was installed, updated or reconfigured.**
Labels: CONFIRMED (seen), UNVERIFIED, HYPOTHESIS.

## Installed vs current
| | Version | Date | Evidence |
|---|---|---|---|
| Installed on this PC | **0.40.16** | released 2026-11-09 | `ollama --version` and `GET 127.0.0.1:11434/api/version` -> `0.40.16` (CONFIRMED, read-only) |
| Latest stable | **0.40.18** | 2026-11-24 ("Latest" on the releases page, no newer pre-release listed) | https://github.com/ollama/ollama/releases (read 2026-11-26) |
| In between | 0.40.17 | 2026-11-10 | https://github.com/ollama/ollama/releases/tag/v0.40.17 |

## What the 500s are (from Ollama's own log, `%LOCALAPPDATA%\Ollama\server.log`, read-only)
- Each failure is the same pair of lines: `level=WARN source=harmonyparser.go:513 msg="harmony parser: no reverse
  mapping found for function name" harmonyFunctionName=<name>`, then `[GIN] ... | 500 | ... | POST "/api/chat"`
  (CONFIRMED; task 275: 07:30:11 and 07:35:19 EST, name `assistant`).
- Since 2026-11-20 the current log holds 98 of these warnings; 26 were followed by a 500 on `/api/chat`; by day (warning
  followed by a 500): 11-21 7, 11-22 1, 11-23 1, 11-24 5, 11-25 10, 11-26 2 (CONFIRMED, counted from the log; the
  11-25 count includes the v1.1.28 build's planning eval, not only live inbox-watcher runs).
- The names gpt-oss tried to call were never offered as tools: `assistant` (22), `web_search` (33), `developer` (4),
  `repo_browser.*`, `tool.gmail`, `TOOL`, ... (CONFIRMED from the log).
- Jarvis's planner sends **no native tool list** on the plan call: the tools are described in the prompt text and the
  plan is a `PLAN {...}` line (`planner.py:255-294`; `native_plan=True` only lets the adapter turn a native call into
  PLAN text) (CONFIRMED by code).

## Do the newer releases fix it?
**No release note says so.** The v0.40.17 and v0.40.18 notes were read in full: no line mentions gpt-oss, harmony, the
harmony parser, tool-call parsing errors, an unmapped / undeclared function name, or HTTP 500 (CONFIRMED,
https://github.com/ollama/ollama/releases/tag/v0.40.17 and .../v0.40.18). The only tool line in 0.40.17 is "Tool
definitions passed through the API keep JSON schema keywords Ollama doesn't model instead of dropping them", which is
about declared tools, not this case. Ollama issue #12187 ("GPT-OSS not completing tool calls",
https://github.com/ollama/ollama/issues/12187) is still open; #11991 (https://github.com/ollama/ollama/issues/11991)
reports the same warning with tool calls from a client.

## Cause (HYPOTHESIS, not proven)
gpt-oss is trained on the harmony format with built-in tool habits (a browser `web_search`, a channel-addressed
`assistant`). When it emits a harmony tool call to a name the request never declared, Ollama 0.40.16's harmony parser
logs "no reverse mapping" and, in these cases, the request ends as a 500. A third-party write-up describes the same
trigger (tools described in prompt text rather than passed in the request's `tools` array):
https://www.bigiron.cc/guides/gpt-oss-harmony-format-errors-across-ollama-vllm-and-llama-cpp (not an official
source). Settle by: replaying the same plan prompts with and without a native `tools` array and counting 500s
(no mail text; public prompts only).

## Recommendation (CJ decides; nothing done)
1. **Do not expect an Ollama update to fix this.** Updating 0.40.16 -> 0.40.18 is low-risk housekeeping (two small
   releases), but neither note claims a fix; if CJ updates anyway, count the warning/500 pairs for a day before and
   after (the counts above are the "before").
2. The retry already absorbs it: task 275 succeeded on attempt 3. With v1.1.29 fix B, these retried attempts no longer
   email CJ; only a task that fails all six attempts alerts.
3. A real fix would be on Jarvis's side (a later build, test-first): offer the plan call's tools natively to gpt-oss,
   or add one in-run retry on a 500 for the plan call. Not built here (D140 scope: report only).
4. v1.1.29's research workflow tells the model it has no tools and retries a failed AI call once within its per-run AI
   cap, because research prompts invite exactly the `web_search` habit seen above.
