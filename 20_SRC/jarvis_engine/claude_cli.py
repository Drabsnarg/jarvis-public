"""The Claude lane: `claude -p` on CJ's signed-in Claude subscription (D2, Phase 0 h.1; v1.1.23 item 1a, D121).
This is the engine's only place that may start `claude`. The lane rules shared with the Codex lane (central
permission check, CJ's runtime cap default 0, no mail-tainted content, query privacy by origin, no fallback to
a paid API) are in subscription_lanes and the wrapper; this module is the adapter.

- The wrapper refuses a disabled provider or a full cap before calling attempt(); attempt() also refuses when
  disabled (defence in depth), so nothing starts either way.
- An absolute claude.exe, never a PATH lookup (CJ's runtime path, else the config's). The prompt goes on
  stdin, never on the command line (CONFIRMED with claude 2.1.327, 2026-11-18).
- Subscription only: the child environment never has an Anthropic API key or a third-party provider switch;
  if the engine's own environment has one the attempt is refused (key_present_blocked), and before each call
  `claude auth status --json` must say loggedIn, authMethod "claude.ai", apiProvider "firstParty", else
  not_subscription. Nothing starts the model in either case.
- Every CLI tool is off (ARGV, recorded from `claude --help` in 70_LOGS/v1123_claude_help.txt): no built-in
  tools, no MCP servers, no hooks/plugins/CLAUDE.md (safe mode), no slash commands or skills, no permission
  prompts, no session saved, no Chrome; a fixed short system prompt. It runs in a fresh empty temporary
  folder. CONFIRMED on a real call 2026-11-18: init tools [], mcp_servers [], apiKeySource none; a request to
  run a command and read a file got NO_TOOLS. Residual: the server-side `advisor` review tool stays listed;
  it takes no arguments and cannot run commands or read files.
- One attempt, no retries. The runner MUST be injected (audit S2-5): there is no default, so forgetting it
  raises InjectionRequired. Tests pass a fake and never start a process; only jarvis_engine/production.py
  wires subscription_lanes.run_cli.
- The runner runs inside the shared D31 outbound pool (audit A1-01), like every non-local provider
  operation: outbound.bounded() admits it only while a place is free (full -> network_error, nothing
  started) and the place stays taken until the runner returns. The runner's own timeout ends the child's
  whole job first; the pool's deadline (timeout + CHILD_GRACE_S) is the backstop.
"""
import json
import os
import subprocess
import threading

from . import outbound, subscription_lanes
from .openai_compat import InjectionRequired, ProviderError, Reply

BLOCKED_ENV = ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "CLAUDE_CODE_USE_BEDROCK",
               "CLAUDE_CODE_USE_VERTEX", "CLAUDE_CODE_USE_FOUNDRY")
CHILD_GRACE_S = 10.0  # the runner's own timeout should end the child before the pool gives up waiting
AUTH_TIMEOUT_S = 30.0
SYSTEM = "You are a text-only assistant. You have no tools. Answer in plain text."
ARGV = ("-p", "--output-format", "json", "--tools", "", "--strict-mcp-config", "--mcp-config", '{"mcpServers":{}}',
        "--safe-mode", "--disable-slash-commands", "--permission-prompts", "none", "--permission-mode", "dontAsk",
        "--disallowedTools", "advisor", "--no-session-persistence", "--no-chrome", "--system-prompt", SYSTEM)
AUTH_ARGV = ("auth", "status", "--json")


def subprocess_runner(argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
    """The one real process start for both subscription lanes (subscription_lanes.run_cli)."""
    return subscription_lanes.run_cli(argv, stdin_text, env, timeout, cwd=cwd, cancelled=cancelled,
                                      merge_stderr=merge_stderr)


def subscription_auth(text):
    """True when `claude auth status --json` shows the claude.ai subscription sign-in (no API key)."""
    try:
        d = json.loads(text or "")
    except ValueError:
        return False
    return (isinstance(d, dict) and d.get("loggedIn") is True and d.get("authMethod") == "claude.ai"
            and d.get("apiProvider") == "firstParty")


def parse_result(text):
    """The answer text from `--output-format json`, or a ProviderError."""
    try:
        d = json.loads(text or "")
    except ValueError:
        raise ProviderError("bad_response") from None
    if not isinstance(d, dict) or d.get("type") != "result":
        raise ProviderError("bad_response")
    if d.get("is_error") or d.get("subtype") != "success":
        status = d.get("api_error_status")
        words = str(d.get("result") or "").lower()
        if status == 429 or "limit" in words:
            raise ProviderError("rate_limited", status if isinstance(status, int) else None)
        if status in (401, 403):
            raise ProviderError("auth_error", status)
        raise ProviderError("bad_response")
    if d.get("permission_denials") or (isinstance(d.get("num_turns"), int) and d["num_turns"] > 1):
        raise ProviderError("bad_response")  # tripwire: the model tried a tool; its answer is not used
    out = d.get("result")
    if not isinstance(out, str) or not out.strip():
        raise ProviderError("empty_reply")
    return out.strip()


class ClaudeCli:
    def __init__(self, cfg, runner=None, environ=None):
        if not callable(runner):
            raise InjectionRequired("ClaudeCli needs an explicit runner (no default real one)")
        self.cfg = cfg
        self.runner = runner
        self.environ = environ
        self.last_spawned = False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)
    needs_key = property(lambda self: False)

    def attempt(self, req, key=None):
        self.last_spawned = False
        if not self.cfg.enabled:
            raise ProviderError("refused_disabled")
        env = dict(os.environ if self.environ is None else self.environ)
        if any(name in env for name in BLOCKED_ENV):
            raise ProviderError("key_present_blocked")
        exe = getattr(req, "executable", None) or self.cfg.executable  # CJ's runtime path (wrapper), else config
        if not exe or not os.path.isabs(exe):
            raise ProviderError("spawn_error")
        stdin_text = (req.system + "\n\n" if req.system else "") + req.prompt
        cancelled = getattr(req, "cancelled", None)
        # v1.1.33 (D147): the caller's cancel check reads the caller's own SQLite connection, so it is asked on the
        # caller's thread (outbound.bounded watches it while it waits); the worker and run_cli read only this flag.
        stop = threading.Event()
        worker_cancelled = stop.is_set if callable(cancelled) else None

        def run():  # on the bounded worker: counted from the start until the child has ended
            with subscription_lanes.empty_workdir() as cwd:
                code, out = self.runner([exe, *AUTH_ARGV], "", env, min(AUTH_TIMEOUT_S, self.cfg.timeout_s),
                                        cwd=cwd, cancelled=worker_cancelled)
                if code != 0 or not subscription_auth(out):
                    return "not_subscription", None
                self.last_spawned = True
                return self.runner([exe, *ARGV], stdin_text, env, self.cfg.timeout_s, cwd=cwd, cancelled=worker_cancelled)
        try:
            code, out = outbound.bounded(run, deadline_s=self.cfg.timeout_s + AUTH_TIMEOUT_S + CHILD_GRACE_S,
                                         cancelled=cancelled, on_cancel=stop.set)
        except outbound.OutboundBusy:  # D31: the pool is full (or offline-only); nothing was started
            raise ProviderError("network_error") from None
        except InterruptedError:
            raise ProviderError("cancelled") from None
        except (subprocess.TimeoutExpired, TimeoutError):  # TimeoutError includes outbound.OperationTimeout
            raise ProviderError("timeout") from None
        except (OSError, ValueError):
            raise ProviderError("spawn_error") from None
        if code == "not_subscription":
            raise ProviderError("not_subscription")
        if code != 0:
            try:
                parse_result(out)  # a limit or auth failure still comes back as a JSON result
            except ProviderError as ex:
                if ex.category in ("rate_limited", "auth_error"):
                    raise
            raise ProviderError("nonzero_exit")
        return Reply(text=parse_result(out), tokens_in=None, tokens_out=None, cost_usd=0.0)
