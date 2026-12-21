"""The shared HTTP client for OpenAI-compatible chat APIs (Groq, Cerebras, OpenRouter), stdlib only.

One POST {base_url}/chat/completions per attempt, never retried here. The transport MUST be injected
(audit S2-5): there is no default, so forgetting it raises InjectionRequired instead of reaching the
network. Tests pass a fake and no socket is ever opened; only jarvis_engine/production.py wires
urllib_transport (urllib with certificate checks).
A failure leaves the adapter only as a ProviderError(category, http_status): never a response
body, an exception message or a header, because those can echo the request and its key.
"""
import json
import socket
import urllib.error
import urllib.request
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import outbound

MAX_RESPONSE_BYTES = 2 * 1024 * 1024
CATEGORIES = ("timeout", "network_error", "auth_error", "rate_limited", "http_error", "bad_response",
              "spawn_error", "nonzero_exit", "refused_disabled", "key_present_blocked",
              "empty_thinking", "thinking_no_answer", "empty_reply",  # A109-01/A109D: the local adapter's
              "cancelled",  # plain reasons
              "not_subscription")  # v1.1.23 (D121): a CLI lane signed in with an API key, not the subscription
# A109-01: the call log keeps its fixed outcomes (no migration); these are recorded there as
# the nearest existing one, while the caller still gets the plain reason.
LOGGED_AS = {"empty_thinking": "bad_response", "thinking_no_answer": "bad_response", "empty_reply": "bad_response",
             "cancelled": "abandoned", "not_subscription": "key_present_blocked"}


class InjectionRequired(TypeError):
    """A transport or runner was not given explicitly. There is no default real one (audit S2-5)."""


class ProviderError(Exception):
    """A failed attempt: a fixed category and maybe an HTTP status. Its text is the category only."""

    def __init__(self, category, http_status=None):
        if category not in CATEGORIES:
            category = "bad_response"
        super().__init__(category)
        self.category = category
        self.http_status = http_status

    def __str__(self):
        return self.category

    def __repr__(self):
        return "ProviderError(%r, %r)" % (self.category, self.http_status)


@dataclass(frozen=True)
class AttemptRequest:
    prompt: str
    system: str | None = None
    max_tokens: int = 1024
    timeout_s: float = 60.0
    model: str | None = None  # D38: CJ's chosen local model (the local adapter only); None = the config's
    temperature: float | None = None  # D48: an agent's own setting (0-1); None = the provider's default
    # A109-01, the local adapter only: thinking is off unless asked for; D50: then think_budget is added
    # to max_tokens as ONE combined reply budget (Ollama's single limit); keep_alive is Ollama's "keep the model loaded" value; on_chunk(text so far)
    # streams the answer (never the thinking); cancelled() -> True stops a stream between chunks.
    think: bool = False
    think_budget: int = 0
    # v1.1.27 (D132): a reasoning LEVEL ("low"/"medium"/"high") a caller asks for while thinking is off. Only models that
    # cannot switch reasoning off (gpt-oss: "think": false is ignored, CONFIRMED 2026-11-24) get it; None = unchanged.
    reasoning: str | None = None
    keep_alive: str | int | None = None
    keep_thinking: bool = False
    on_chunk: object = None
    cancelled: object = None
    # v1.1.20 slice 1: native tool use. A tuple of {"name", "description", "input_schema"} dicts the
    # model may call; adapters that support tools pass them on, the others ignore them (the caller
    # then reads the text TOOL protocol from the answer instead).
    tools: tuple | None = None
    # v1.1.23 (D121): a subscription CLI lane's program, CJ's runtime path (subscription_lanes.exe); None = config's
    executable: str | None = None
    # v1.1.23 item 3e (D122): the local model's measured context (local_models.context); None = Ollama's default
    num_ctx: int | None = None
    # v1.1.25 item 2 (D126): the planner's planning call only. The local adapter turns a reply that holds native
    # tool calls but no PLAN line (gpt-oss:20b) into the PLAN line text (task_record.plan_from_tool_calls), which the
    # planner then checks with parse_plan as always. Every other call: False, unchanged.
    native_plan: bool = False

    def __repr__(self):  # never print the prompt
        return "AttemptRequest(prompt=<%d chars>, max_tokens=%d)" % (len(self.prompt or ""), self.max_tokens)


@dataclass(frozen=True)
class Reply:
    text: str
    tokens_in: int | None = None
    tokens_out: int | None = None
    cost_usd: float | None = None
    thinking: str | None = None  # A109-01: only when the request asked to keep it
    stats: dict | None = None  # A109-01: the local model's speed numbers (tokens/s, load time)
    cut_off: bool = False  # D50: the reply stopped at its (combined) budget, so the answer is cut off
    used_thinking: bool = False  # D50: the model thought (the thinking text itself is never here unless kept)
    tool_call: tuple | None = None  # v1.1.20: (name, args dict) when the model made a native tool call


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    """A provider redirect is refused: urllib would re-send the request (with its key header) to
    whatever host the redirect names. The 3xx comes back as a plain http_error instead."""

    def redirect_request(self, *_args, **_kwargs):
        return None


def _post_once(url, headers, body, timeout, method=None):
    req = urllib.request.Request(url, data=body, headers=headers,
                                 method=method or ("POST" if body is not None else "GET"))
    opener = urllib.request.build_opener(_RejectRedirects(),
                                         urllib.request.HTTPSHandler(context=outbound.client_context()))
    try:
        r = opener.open(req, timeout=timeout)
    except urllib.error.HTTPError as ex:
        code = ex.code
        ex.close()
        return code, b""
    with r:
        sock = outbound.response_socket(r)
        if sock is not None:
            outbound.on_abort(lambda: outbound.shut(sock))
        return r.status, r.read(MAX_RESPONSE_BYTES + 1)


def urllib_transport(url, headers, body, timeout, method=None):
    """(status, body bytes) over HTTPS with certificate checks and no redirect ever followed. An
    HTTP error status is returned with an EMPTY body (it is never read). Network failures become
    ProviderError. `timeout` is the whole call's wall-clock deadline (audit S4B-03,
    outbound.bounded), not only the socket's inactivity limit: a response that keeps trickling in
    is cut off at it ("timeout"). `method` defaults to POST with a body, GET without one."""
    if urlsplit(url).scheme != "https":
        raise ProviderError("network_error")
    try:
        return outbound.bounded(_post_once, url, headers, body, timeout, method, deadline_s=timeout)
    except (socket.timeout, TimeoutError):
        raise ProviderError("timeout") from None
    except (urllib.error.URLError, OSError, ValueError, outbound.OutboundBusy):  # busy: D31, nothing was sent
        raise ProviderError("network_error") from None


def _int(x):
    return x if isinstance(x, int) and not isinstance(x, bool) and x >= 0 else None


class HttpProvider:
    """One OpenAI-compatible provider. `cfg` is its ProviderConfig (checked again by the wrapper
    before every attempt, so a changed config cannot route to a paid model)."""

    def __init__(self, cfg, transport=None):
        if not callable(transport):
            raise InjectionRequired("HttpProvider needs an explicit transport (no default real one)")
        self.cfg = cfg
        self.transport = transport
        self.last_spawned = False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)
    needs_key = property(lambda self: self.cfg.needs_key)

    def url(self):
        base = self.cfg.base_url or ""
        if urlsplit(base).scheme != "https":
            raise ProviderError("network_error")
        return base.rstrip("/") + "/chat/completions"

    def attempt(self, req, key):
        if not key:
            raise ProviderError("auth_error")
        messages = ([{"role": "system", "content": req.system}] if req.system else []) + \
                   [{"role": "user", "content": req.prompt}]
        body = {"model": self.cfg.model, "messages": messages, "max_tokens": req.max_tokens}
        if req.temperature is not None:
            body["temperature"] = req.temperature
        body = json.dumps(body).encode("utf-8")
        headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "jarvis-engine"}
        try:
            status, data = self.transport(self.url(), headers, body, req.timeout_s)
        except ProviderError:
            raise
        except (socket.timeout, TimeoutError):
            raise ProviderError("timeout") from None
        except Exception:
            raise ProviderError("network_error") from None
        finally:
            headers = None  # drop the reference to the key
        if status in (401, 403):
            raise ProviderError("auth_error", status)
        if status == 429:
            raise ProviderError("rate_limited", status)
        if status != 200:
            raise ProviderError("http_error", status)
        try:
            if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_RESPONSE_BYTES:
                raise ValueError
            obj = json.loads(data.decode("utf-8"))
            text = obj["choices"][0]["message"]["content"]
            if not isinstance(text, str):
                raise ValueError
            usage = obj.get("usage") or {}
        except Exception:
            raise ProviderError("bad_response", status) from None
        tin, tout = _int(usage.get("prompt_tokens")), _int(usage.get("completion_tokens"))
        price_in, price_out = self.cfg.price_in_per_mtok or 0, self.cfg.price_out_per_mtok or 0
        cost = ((tin or 0) * price_in + (tout or 0) * price_out) / 1e6
        return Reply(text=text, tokens_in=tin, tokens_out=tout, cost_usd=cost)
