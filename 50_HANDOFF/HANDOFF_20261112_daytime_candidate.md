# November 12 daytime build — candidate handoff

## Baseline and scope

T: was verified as the `AITOOLS` volume. Work began from `main` at
`91c6ce08b7679b4ce761d078906dd52b48ee098e`, matching `origin/main`.
The installed baseline was v1.1.18 from `fe30a54a2d889548516da664d222f6cddcab1e96`,
schema 41, integrity `ok`, with v1.1.17 rollback material. The installed
release was healthy but explicitly unqualified under D93's one-time Full-suite
deferral. Unrelated `.aider*`, `da`, and historical handoffs were preserved.

CJ changed the run to a **November 12 daytime build** and directed continuous
implementation, D92 Full qualification, and installation of the exact passing
candidate. D86 resident-model digest enforcement remains deferred and open by
CJ's latest instruction. The general MCP client, camera/microphone hardware,
and real Gmail/Calendar mutations were outside this build.

## Implemented source

- Settings use plain-language AI, provider, account, automation, and connection
  labels; advanced controls are disclosed separately. Secrets continue to be
  blank on read and stored through the existing credential boundary.
- Comfortable, Compact, and Large text Appearance modes use shared type/control
  variables and local preference persistence. The rail, drawer, control heights,
  and dark-mode contrast were increased without changing the orbital view.
- Research Desk uses a configured public HTTPS SearXNG JSON endpoint and the
  existing public-IP-pinned TLS transport. Search and fetch have bounded inputs,
  response sizes, deadlines, redirects, and transient retries. Web text is
  read-only, labeled untrusted, and inserted into the UI as text.
- Saved local reports cite search results, explicitly identify unverified
  excerpts and lack of model inference/conflict assessment, and are discoverable
  through Universal Search. Watchlists begin off, preview exact queries,
  respect quiet/offline state, record runs, and back off after failure.
- Chat `/research` and `/fetch`, explicit agent `web_search` and `web_fetch`
  grants, navigation and palette entries, and suggestion-only Situation and
  Daily Brief links are connected. Agent grants are rechecked after redirects;
  web content cannot authorize later action tools.

Operational instructions: `10_DOCS/RESEARCH_DESK.md`. The updated outbound
inventory is `10_DOCS/OUTBOUND_INVENTORY.md`.

## Online patterns consulted

| Primary source | Pattern used | JARVIS integration | Tradeoff |
|---|---|---|---|
| [SearXNG Search API](https://docs.searxng.org/dev/search_api.html) | `q` and `format=json` at `/search` | `research_desk.web_search` | JSON must be enabled by the chosen instance; default stays unconfigured. |
| [SearXNG implementation](https://github.com/searxng/searxng/blob/master/searx/webapp.py) | Bounded search request/result handling | Existing SearXNG adapter and new Research Desk | JARVIS owns its adapter and does not copy upstream code. |
| [OWASP SSRF guidance](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) | Revalidate destinations and block private addresses | `pilot.checked_url`, `public_fetch.transport`, `research_desk.web_fetch` | Public HTTPS DNS/TLS is required, so local SearXNG instances are not eligible. |
| [OWASP prompt-injection guidance](https://cheatsheetseries.owasp.org/cheatsheets/LLM_Prompt_Injection_Prevention_Cheat_Sheet.html) | Keep external data from authorizing tool actions | `grants.use`, report/UI text rendering | Read-only research after web input may restrict an otherwise benign agent action. |
| [MCP tool specification](https://modelcontextprotocol.io/specification/2026-07-28/server/tools) | Named tools with bounded arguments and explicit results | Native `web_search`/`web_fetch` grant contracts only | No MCP client or server was built here. |
| [Google OAuth guidance](https://developers.google.com/identity/protocols/oauth2/) | Incremental permission and no credential reuse for public search | Existing account connector remains separate from Research Desk | Public search has no account sign-in. |
| [WCAG 2.2](https://www.w3.org/TR/WCAG22/) | Readable contrast, focus, and larger targets | Shared CSS variables and browser checks | Modest scaling keeps desktop space available. |

## Qualification status

Development evidence at the source checkpoint: the combined affected-area
gate passed 84 tests with one existing skip; a security-correction gate passed
67 tests; the bounded Luna security follow-up passed 35 tests. A standalone
rerun of a private-access browser test passed after a transient synthetic
`Failed to fetch` in a larger protected-area run (86 of 87 passed there).
The complete failure log is retained as
`70_LOGS/daytime_20261112_protected_affected_gate.txt`; the focused pass is
`70_LOGS/daytime_20261112_private_browser_repro.txt`.

The independent Luna security reviewer confirmed and then verified correction
of one high checkpoint-retry prompt-injection gap and one medium quadratic HTML
extraction path. `job_checkpoint.py` now persists web provenance; `agents.py`
restores it; `grants.use` refuses action tools whenever public-web provenance
is present. A dedicated checkpoint regression passed. HTML extraction tracks
emitted length in constant time per fragment; a 512 KiB adversarial fixture
parsed in about 0.2 seconds in the reviewer run. The independent Luna
correctness reviewer found no remaining medium/high issue; it noted possible
long-term report/history growth as a low operational concern.

Before/after Settings screenshots from the source baseline and candidate are
`70_LOGS/daytime_20261112_before_settings_1280.png`,
`70_LOGS/daytime_20261112_before_settings_1600.png`,
`70_LOGS/daytime_20261112_settings_1280.png`, and
`70_LOGS/daytime_20261112_settings_1600.png`. A 150% scale screenshot is
`70_LOGS/daytime_20261112_scale150_settings_1280.png`. Screenshots use a
disposable C: fixture, so its expected “wrong drive” banner is not a live
installation warning.

This file is a candidate-stage record. The exact candidate SHA, clean Full
suite, installer dry run, backup/rollback verification, installation, and
installed workflow results belong in the final daytime installation handoff.
No such later gate is claimed by this file.
