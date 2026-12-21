"""Provider adapters from config (D25 #2): Groq, Cerebras and OpenRouter are the shared HTTP client
with their own base URL and model; Claude is the `claude -p` module. Base URLs and model names come
from config and are UNVERIFIED until checked against each provider's docs (no network was used).
The transport and runner must be passed explicitly (audit S2-5); omitting the one a provider needs
raises InjectionRequired. build_all needs both, whatever the config holds."""
from . import claude_cli, codex_cli, ollama, openai_compat

HTTP_PROVIDERS = ("groq", "cerebras", "openrouter")


def build(pcfg, transport=None, runner=None, environ=None, local_transport=None):
    """The adapter object for one ProviderConfig. Raises InjectionRequired without the needed part."""
    if pcfg.kind == "local":  # D34: a local Ollama server on 127.0.0.1 only
        return ollama.OllamaProvider(pcfg, transport=local_transport)
    if pcfg.kind == "claude":
        return claude_cli.ClaudeCli(pcfg, runner=runner, environ=environ)
    if pcfg.kind == "codex":  # v1.1.23 (D121)
        return codex_cli.CodexCli(pcfg, runner=runner, environ=environ)
    if pcfg.kind == "free_cloud":
        return openai_compat.HttpProvider(pcfg, transport=transport)
    raise ValueError("no adapter for provider kind %r" % pcfg.kind)  # paid (D25 #4)


def build_all(cfg, transport=None, runner=None, environ=None, local_transport=None):
    """Every adapter. A config with a local provider also needs an explicit local_transport (D34)."""
    if not callable(transport) or not callable(runner):
        raise openai_compat.InjectionRequired("build_all needs an explicit transport and runner (no default real ones)")
    if any(p.kind == "local" for p in cfg.providers.values()) and not callable(local_transport):
        raise openai_compat.InjectionRequired("build_all needs an explicit local transport for a local provider")
    out = {}
    for pid, pcfg in cfg.providers.items():
        if pcfg.kind in ("claude", "codex", "free_cloud", "local"):
            out[pid] = build(pcfg, transport=transport, runner=runner, environ=environ, local_transport=local_transport)
    return out
