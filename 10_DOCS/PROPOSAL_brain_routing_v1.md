# PROPOSAL — Brain routing v1 (free cloud APIs for heavy work, local gpt-oss:20b for quick decisions)

**Status: PROPOSED, NOT APPROVED (D133, CJ via chat 2026-11-24 11:25 EST). Design only: no code until CJ approves.**
Written 2026-11-24 by the builder (Claude Code) during v1.1.27. Every provider fact carries a label:
CONFIRMED-OFFICIAL (read on the provider's own page), UNVERIFIED (third-party, from memory, or not found).
The provider research was done by a research subagent whose web tool summarizes pages; numbers must be re-read on
the provider's page before anything is built on them.

## 1. Where things stand today (CONFIRMED from the live install, read-only, 2026-11-24)
- Local model: `brain:local_model = gpt-oss:20b`; no separate routine model; num_ctx 32768; swap list gpt-oss:20b,
  qwen3:14b, qwen3:8b (`local_models:list`). Model swap already exists and stays.
- Runtime provider roles (`providers:roles`): only the **agents** role has a chain: the hosted Groq provider
  (`openai/gpt-oss-120b`, Jarvis's own `budget_day` 1000, timeout 60 s) first, then local Ollama; `hosted_allowed`
  true. Every other role (drafting, email_classification, general_chat, planning, calendar_tasks, ...) is empty.
- Config lanes: chat and general are local-first and never free cloud (D48); agents cloud cap 0 (D101), but the
  runtime Groq provider joins the agents role chain (D106).
- **Mail already leaves the PC today:** the spam judge sends each message's sender, subject, a 200-character snippet
  and its Gmail category labels to Groq whenever Groq is not capped (`agent_tools._spam_judge`, `MAIL_SNIPPET_CHARS`
  = 200, role chain above). CJ should know this before choosing a privacy rule below.
- Since 2026-11-23 15:00 UTC every Groq attempt answered `refused_cap`: the hourly spam sweep makes up to 25 judge calls
  per run and Jarvis's own 1000/day Groq budget runs out. Everything then fell to local gpt-oss:20b, whose blank
  answers were the v1.1.27 bug (fixed: low reasoning for the judge, D132).

## 2. Proposed task-by-task routing
"Free API" = the rotation in section 4. "Local" = gpt-oss:20b (CJ's main local brain), with qwen3:14b / qwen3:8b as
CJ's swap choices. Every row ends in a safe outcome, never a failed run (section 4).

| Job | Proposed primary | Fallback | Why |
|---|---|---|---|
| Spam judge (one message, spam / not_spam / unsure) | **Local** (low reasoning) | free API only if CJ's privacy rule allows; else **unsure** (no change) | Short, decision-level, high volume (up to 25 per hourly run): exactly what burned the Groq budget. Local is free, private, and with low reasoning answers within ~100 tokens (v1.1.27 probe). |
| Inbox triage / categories / "needs reply" | **Local** | unsure / show to CJ | Same shape as the judge: short metadata decisions, private by default. |
| Agent planning (planner PLAN call) | **Free API** (large model, e.g. gpt-oss-120b class) | local gpt-oss:20b, then **defer** the run | Plans need the stronger model; the local planner hit the same empty-answer limit (alert 18, inbox-watcher `empty_thinking`). Planning prompts hold task text, not mail, unless the task read mail (then the privacy rule decides). |
| Research helper (public web topics) | **Free API** | local, then defer | Public data, long context, benefits most from the large model; no private data by design (query privacy, D121). |
| Long summaries of public pages / documents CJ supplies | **Free API** | local | Heavy, long context. Documents CJ marks private stay local. |
| Jarvis chat (CJ talking to Jarvis) | **Local** (today) or free API by CJ's choice per conversation | local | Chat holds CJ's own private data (D48: local first, never free cloud). Changing that is CJ's call. |
| Drafting replies to mail | **Local** | CJ edits | Holds mail content; sending still needs CJ's click (hard line). |
| Calendar / tasks / quick commands | **Local** | rules only | Short, private, decision-level. |
| Model tests, self-checks | **Local** | none | Never spend a free quota on a test. |

## 3. Free providers usable at $0 (research 2026-11-24; re-read before use)
| Provider | Free limits (as published) | Trains on free-tier data? | Card needed? | OpenAI-compatible base URL | Label |
|---|---|---|---|---|---|
| Groq | Developer-plan base table: gpt-oss-120b / gpt-oss-20b 30 RPM, 1K RPD, 8K TPM, 200K TPD. The separate Free-plan numbers did not render; treat these as upper bounds | Not stated on the pages read (customer data under its Services Agreement / DPA) | Not found | `https://api.groq.com/openai/v1` | limits CONFIRMED-OFFICIAL (plan mapping unclear); data UNVERIFIED; URL UNVERIFIED (already in Jarvis's shipped config) |
| Cerebras | Free **trial**: $5 credits that expire after 30 days; gpt-oss-120b 5 RPM, 1M tokens/day | Not found (privacy page 404) | Not stated | `https://api.cerebras.ai/v1` | limits CONFIRMED-OFFICIAL; not a permanent free tier |
| OpenRouter `:free` models | 20 RPM; 50 requests/day (1,000/day after a one-time $10 credit purchase, which CJ's $0 rule excludes) | OpenRouter itself does not store or train (off by default); **"Some Model Providers may use your Inputs and Outputs for model training"** | No card for `:free` | `https://openrouter.ai/api/v1` | CONFIRMED-OFFICIAL |
| Google Gemini API (AI Studio free tier) | Per-model numbers not readable in the fetched page (console is authoritative) | **Yes:** Google uses unpaid-service content "to provide, improve, and develop" products; "human reviewers may read ... your API input and output"; "Do not submit sensitive, confidential, or personal information to the Unpaid Services" | Not found | `https://generativelanguage.googleapis.com/v1beta/openai/` | terms CONFIRMED-OFFICIAL; limits UNVERIFIED |
| Mistral (Experiment plan) | ~1 request/s, 500K tokens/min (third-party) | **Yes by default** on Experiment, opt-out toggle (help-center summary) | Phone verification, no card (third-party) | `https://api.mistral.ai/v1` | UNVERIFIED |
| Cloudflare Workers AI | 10,000 Neurons/day free (reset 00:00 UTC); text generation 300 RPM; over the cap requests fail | **No:** "Cloudflare does not use Customer Content processed by Workers AI to train AI models." | Not stated | `https://api.cloudflare.com/client/v4/accounts/{ACCOUNT_ID}/ai/v1` | CONFIRMED-OFFICIAL (URL and card UNVERIFIED) |
| SambaNova Cloud | Free tier while no payment method is linked: gpt-oss-120b 20 RPM, **20 requests/day**, 200K tokens/day | Not stated | No (free tier = no payment method) | `https://api.sambanova.ai/v1` | limits CONFIRMED-OFFICIAL; data UNVERIFIED |
| NVIDIA build.nvidia.com | ~40 RPM, credits-based (forum posts only) | Not found | No card (NVIDIA account) | `https://integrate.api.nvidia.com/v1` | UNVERIFIED |
| GitHub Models | **Retired** as of 2026-07-30 per GitHub's docs | n/a | n/a | n/a | CONFIRMED-OFFICIAL: unavailable |
| Hugging Face Inference Providers | Free users get **no** included credits for the router | provider-dependent | credit purchase needed | `https://router.huggingface.co/v1` | CONFIRMED-OFFICIAL: not $0 |
| Together AI | No free trial; $15 minimum first purchase | n/a | yes | n/a | not $0 (official support/billing docs, via search) |

Sources: console.groq.com/docs/rate-limits; groq.com/privacy-policy; inference-docs.cerebras.ai/support/rate-limits;
openrouter.ai/docs/api-reference/limits; openrouter.ai/privacy; openrouter.ai/docs/guides/privacy/data-collection;
aistudio.google.com/docs/rate-limits; aistudio.google.com/docs/terms; help.mistral.ai (articles 450104, 225174,
455207, 347617); developers.cloudflare.com/workers-ai/platform/pricing/, /limits/, /data-usage/;
docs.sambanova.ai/docs/en/models/rate-limits; docs.api.nvidia.com/nim/docs/api-quickstart;
docs.github.com/en/github-models/prototyping-with-ai-models; huggingface.co/docs/inference-providers/pricing;
support.together.ai (free-tier change, July 2025); docs.together.ai/docs/billing-credits-payments.
Not verified: Groq's exact Free-plan numbers, retention and card rules; Gemini per-model limits; Mistral's official
text; card rules for Cloudflare; data terms for Cerebras, SambaNova, NVIDIA. Not researched: Cohere trial keys, other
EU trials, Ollama's own cloud tier.

**Builder's read (HYPOTHESIS until re-read):** the strongest $0 candidates for heavy work are Groq (gpt-oss-120b,
~1K requests/day), Cloudflare Workers AI (explicit no-training statement, daily neuron cap) and OpenRouter `:free`
(50/day, upstream training risk). SambaNova (20/day) and the Cerebras trial (30 days) are small extras. Gemini's and
Mistral's free tiers allow training / human review and should never receive mail or CJ's private data.

## 4. Cap handling (never a failed run)
1. **Rotation:** each role gets an ordered list of providers CJ enabled. A provider at its own daily budget, or one
   answering 429 (Groq sends `retry-after` in seconds with x-ratelimit-* headers, CONFIRMED-OFFICIAL; OpenRouter sends
   X-RateLimit-* when it limits), is skipped until its reset time; the next one is tried. This is the existing role
   chain plus a per-provider "cooling until" time, which the wrapper partly has already (`brain_providers.note_result`).
2. **Then local:** gpt-oss:20b (or CJ's swap model) with the low-reasoning setting for decision jobs.
3. **Then a safe outcome, by job type:** decision jobs (spam judge, triage) -> **unsure**, no change (as v1.1.27 does
   for the judge); heavy jobs (planning, research) -> **deferred**: the run waits and retries at the next provider
   reset or when local is free, and CJ sees "waiting for a free model" instead of "failed".
4. **Budgets that match the work:** count judge calls separately from heavy calls so the hourly spam sweep can never use
   up the heavy-work quota (today one 1000/day budget is shared, and the sweep alone used it up).
5. **Visibility:** the dashboard shows, per provider, calls today / its limit / its reset time, and how many jobs went
   unsure or deferred.

## 5. Mail privacy rule (CJ decides; options ranked from most to least private)
| Rank | Option | What may leave the PC | Effect |
|---|---|---|---|
| 1 | **Nothing mail-related leaves** | No mail data at all; only public / non-mail work goes to free APIs | Strongest privacy. The spam judge and triage run local only. **Today's live setting does NOT match this** (section 1). |
| 2 | **Metadata to no-training providers only** | Sender address/domain, Gmail category labels, sizes, header flags (no subject, no snippet, no body), and only to a provider whose own terms say no training (e.g. Cloudflare, CONFIRMED-OFFICIAL) | Some cloud help for spam, little content exposure; judge quality drops without subject/snippet. |
| 3 | **Metadata + subject to no-training providers** | As 2 plus the subject line | Better spam judgement; subjects can be personal. |
| 4 | **Today's judge input to approved providers** | Sender, subject, 200-character snippet, category labels | What Groq receives today when not capped. Groq's training/retention terms were NOT found (UNVERIFIED). |
| 5 | Full content | Bodies too | Not recommended; never to a provider that trains or uses human review (Gemini and Mistral free tiers). |

Builder's recommendation: **rank 1 or 2.** With the v1.1.27 fix, local gpt-oss handles the judge's volume at $0, so
mail does not need to leave the PC for spam. CJ's choice, not the builder's.

## 6. Keys and settings
- API keys only in Windows Credential Manager through Jarvis's existing key store (`keystore`, as the Groq key is
  today); never in files, logs, the database or chat. No ANTHROPIC_API_KEY; no paid API; $0 rule unchanged.
- Each new provider is added by CJ (key entry is CJ's step), shipped OFF, with its data-use line shown next to its
  switch.
- Model swap stays as is: gpt-oss:20b, qwen3:14b, qwen3:8b, CJ's choice per role.

## 7. Questions for CJ before any build
1. Which mail privacy rank (section 5)? Should today's Groq judge path change now (it is live)?
2. Which providers to enable first (suggest Groq + Cloudflare), and the per-provider daily budgets.
3. May chat use a free API (changes D48), or stay local?
4. Deferred heavy jobs: how long may a run wait before CJ is told?
