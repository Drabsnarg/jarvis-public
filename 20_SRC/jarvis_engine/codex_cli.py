"""The Codex lane: `codex exec` on CJ's ChatGPT sign-in (v1.1.23 item 1b, D121). This is the engine's only
place that may start `codex`. The lane rules shared with the Claude lane (central permission check, CJ's
runtime cap default 0, no mail-tainted content, query privacy by origin, no fallback to a paid API) are in
subscription_lanes and the wrapper; this module is the adapter.

- An absolute codex.exe (the native program, never the npm .cmd shim and never a PATH lookup).
- ChatGPT sign-in only: the engine's environment must not hold an OpenAI/Codex API key (key_present_blocked),
  and before each call `codex login status` must say "Logged in using ChatGPT", else not_subscription.
- No tools beyond a text answer (ARGV, recorded from `codex exec --help` / `codex features list` in
  70_LOGS/v1123_cli_help.txt): read-only sandbox, no user config (so no MCP servers or providers), no rules,
  nothing saved, the shell / exec / code-mode host / apps / plugins / hooks / browser / computer use / images /
  sub-agents / memories features off and web search disabled, in a fresh empty temporary folder; the prompt
  goes on stdin. CONFIRMED on a real call 2026-11-18 (codex-cli 0.169.0): asked to write a file, run a
  command and search the web, every call failed closed ("code-mode host is disabled"), no file was written.
  Tripwire: an output event showing a command, file change, MCP call or web search rejects the answer.
- One attempt, no retries; the runner must be injected (audit S2-5); D31 outbound pool as for Claude.
"""
import json
import os
import subprocess
import threading

from . import outbound, subscription_lanes
from .openai_compat import InjectionRequired, ProviderError, Reply

BLOCKED_ENV = ("OPENAI_API_KEY", "CODEX_API_KEY", "OPENAI_BASE_URL")
CHILD_GRACE_S = 10.0
AUTH_TIMEOUT_S = 30.0
FEATURES_OFF = ("shell_tool", "unified_exec", "code_mode_host", "apps", "plugins", "hooks", "browser_use",
                "computer_use", "in_app_browser", "image_generation", "view_image", "multi_agent", "goals",
                "skill_search", "tool_suggest", "sleep_tool", "memories")
FIXED = ("exec", "--sandbox", "read-only", "--skip-git-repo-check", "--ephemeral", "--ignore-user-config",
         "--ignore-rules", "--color", "never", "--json")
AUTH_ARGV = ("login", "status")
TOOL_ITEMS = ("command_execution", "file_change", "mcp_tool_call", "web_search", "collab_tool_call")


def argv(exe, cwd):
    out = [exe, *FIXED, "-C", cwd]
    for name in FEATURES_OFF:
        out += ["--disable", name]
    return out + ["-c", 'web_search="disabled"', "-"]


def subscription_auth(text):
    return "logged in using chatgpt" in (text or "").lower() and "api key" not in (text or "").lower()


def parse_events(text):
    """The last agent message of a completed turn from `--json`, or a ProviderError."""
    answer, done, failure = None, False, None
    for line in (text or "").splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        kind = ev.get("type") if isinstance(ev, dict) else None
        item = ev.get("item") if isinstance(ev, dict) and isinstance(ev.get("item"), dict) else {}
        if item.get("type") in TOOL_ITEMS:
            raise ProviderError("bad_response")  # tripwire: a tool ran or was started
        if kind == "item.completed" and item.get("type") == "agent_message" and isinstance(item.get("text"), str):
            answer = item["text"]
        elif kind == "turn.completed":
            done = True
        elif kind in ("turn.failed", "error"):
            msg = ev.get("message") or (ev.get("error") or {}).get("message") if isinstance(ev, dict) else ""
            failure = str(msg or "").lower()
    if failure is not None and not done:
        if "limit" in failure or "429" in failure:
            raise ProviderError("rate_limited")
        if "401" in failure or "unauthorized" in failure or "log in" in failure:
            raise ProviderError("auth_error")
        raise ProviderError("bad_response")
    if not done:
        raise ProviderError("bad_response")
    if not answer or not answer.strip():
        raise ProviderError("empty_reply")
    return answer.strip()


class CodexCli:
    def __init__(self, cfg, runner=None, environ=None):
        if not callable(runner):
            raise InjectionRequired("CodexCli needs an explicit runner (no default real one)")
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
        exe = getattr(req, "executable", None) or self.cfg.executable
        if not exe or not os.path.isabs(exe) or os.path.basename(exe).lower() != "codex.exe":
            raise ProviderError("spawn_error")
        stdin_text = (req.system + "\n\n" if req.system else "") + req.prompt
        cancelled = getattr(req, "cancelled", None)
        # v1.1.33 (D147): the caller's cancel check reads the caller's own SQLite connection, so it is asked on the
        # caller's thread (outbound.bounded watches it while it waits); the worker and run_cli read only this flag.
        stop = threading.Event()
        worker_cancelled = stop.is_set if callable(cancelled) else None

        def run():
            with subscription_lanes.empty_workdir() as cwd:
                code, out = self.runner([exe, *AUTH_ARGV], "", env, min(AUTH_TIMEOUT_S, self.cfg.timeout_s),
                                        cwd=cwd, cancelled=worker_cancelled, merge_stderr=True)
                if code != 0 or not subscription_auth(out):
                    return "not_subscription", None
                self.last_spawned = True
                return self.runner(argv(exe, cwd), stdin_text, env, self.cfg.timeout_s, cwd=cwd, cancelled=worker_cancelled)
        try:
            code, out = outbound.bounded(run, deadline_s=self.cfg.timeout_s + AUTH_TIMEOUT_S + CHILD_GRACE_S,
                                         cancelled=cancelled, on_cancel=stop.set)
        except outbound.OutboundBusy:
            raise ProviderError("network_error") from None
        except InterruptedError:
            raise ProviderError("cancelled") from None
        except (subprocess.TimeoutExpired, TimeoutError):
            raise ProviderError("timeout") from None
        except (OSError, ValueError):
            raise ProviderError("spawn_error") from None
        if code == "not_subscription":
            raise ProviderError("not_subscription")
        if code != 0:
            try:
                parse_events(out)
            except ProviderError as ex:
                if ex.category in ("rate_limited", "auth_error"):
                    raise
            raise ProviderError("nonzero_exit")
        return Reply(text=parse_events(out), tokens_in=None, tokens_out=None, cost_usd=0.0)
