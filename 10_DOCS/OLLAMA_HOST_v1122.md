# Jarvis host Ollama settings

The Windows user settings for the Jarvis host are `OLLAMA_KEEP_ALIVE=24h` and `OLLAMA_NUM_PARALLEL=1`. Ollama reads them when its server starts. The normal Jarvis agent queue and chat priority still apply.

**CONFIRMED, November 18.** With qwen3:8b showing 100% GPU and a context of 4,096, the RTX 3060 reported 414–425 MiB free of 12,288 MiB. The model metadata describes 36 layers, eight KV heads and key/value widths of 128. An additional 4,096-token slot at two bytes per element requires 576 MiB for KV alone. Parallelism remains one.

The loopback chat probe recorded first streamed text with the Jarvis stopwatch in a scratch database. The three before-change samples were 4,858, 62 and 30 ms. A preceding attempt returned HTTP 500. These samples exclude the dashboard and its queue.

**UNVERIFIED.** The settings are saved for this Windows user. Automatic command approval blocked the Ollama restart. During an idle period after tests, restart the Ollama tray app, warm qwen3:8b, check residency with `40_TESTS/test_v1122_ollama_host.ps1`, then repeat the same stopwatch probe. The before/after comparison requires a verified server reload.

Jarvis also sets an explicit keep-alive duration on model requests. The wrapper reads the existing Brain setting, whose default is 30 minutes (20_SRC/jarvis_engine/wrapper.py and brain.py). The 24-hour host default applies to requests that omit this override. A host-level probe alone does not prove 24-hour residency after a Jarvis chat.

CONFIRMED after restart at 2026-11-18 10:03 EST: Ollama tray process restarted at 10:02, qwen3:8b reports 24-hour residency and the host check passes. Stopwatch first-token samples were 4,015, 31 and 45 ms. These samples are variable and do not establish a sustained latency improvement.
