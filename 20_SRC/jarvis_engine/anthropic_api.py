"""The Anthropic Messages API adapter: Claude as a real JARVIS brain over CJ's own API key.

One POST {base_url}/v1/messages per attempt, never retried here. The transport MUST be injected
(audit S2-5): production wires openai_compat.urllib_transport (HTTPS, certificate checks, the D31
pool and its wall-clock deadline); tests pass fakes and no socket is ever opened. This module
itself imports no network module. The key arrives for one attempt from the wrapper (Credential
Manager, read only there) and is dropped; a failure carries only a fixed category and HTTP
status, never a response body, header or exception text.
"""
import json
from urllib.parse import urlsplit

from .openai_compat import MAX_RESPONSE_BYTES, InjectionRequired, ProviderError, Reply, _int

API_VERSION = "2023-06-01"  # the stable Messages API version header


class AnthropicProvider:
    """One Anthropic provider. `cfg` fields are checked again by the wrapper before every attempt."""

    def __init__(self, cfg, transport=None):
        if not callable(transport):
            raise InjectionRequired("AnthropicProvider needs an explicit transport (no default real one)")
        self.cfg = cfg
        self.transport = transport
        self.last_spawned = False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)
    needs_key = property(lambda self: True)

    def url(self):
        base = self.cfg.base_url or ""
        if urlsplit(base).scheme != "https":
            raise ProviderError("network_error")
        return base.rstrip("/") + "/v1/messages"

    def attempt(self, req, key):
        if not key:
            raise ProviderError("auth_error")
        body = {"model": self.cfg.model, "max_tokens": max(1, int(req.max_tokens)),
                "messages": [{"role": "user", "content": req.prompt}]}
        if req.system:
            body["system"] = req.system
        if req.temperature is not None:
            body["temperature"] = req.temperature
        if req.tools:  # v1.1.20: native tool use; the model may answer with one tool_use block
            body["tools"] = [{"name": t["name"], "description": t["description"], "input_schema": t["input_schema"]}
                             for t in req.tools]
        headers = {"x-api-key": key, "anthropic-version": API_VERSION,
                   "Content-Type": "application/json", "User-Agent": "jarvis-engine"}
        try:
            status, data = self.transport(self.url(), headers, json.dumps(body).encode("utf-8"), req.timeout_s)
        except ProviderError:
            raise
        except TimeoutError:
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
            blocks = obj.get("content")
            if not isinstance(blocks, list):
                raise ValueError
            text = "".join(b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text")
            if not isinstance(text, str):
                raise ValueError
            tool_call = None
            if req.tools:
                uses = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_use"]
                if uses:  # the first call only: the agent loop runs one tool per step
                    name, args = uses[0].get("name"), uses[0].get("input")
                    if not isinstance(name, str) or not isinstance(args, dict):
                        raise ValueError
                    tool_call = (name, args)
            usage = obj.get("usage") or {}
            stop = obj.get("stop_reason")
        except Exception:
            raise ProviderError("bad_response", status) from None
        tin, tout = _int(usage.get("input_tokens")), _int(usage.get("output_tokens"))
        price_in, price_out = self.cfg.price_in_per_mtok or 0, self.cfg.price_out_per_mtok or 0
        cost = ((tin or 0) * price_in + (tout or 0) * price_out) / 1e6
        return Reply(text=text, tokens_in=tin, tokens_out=tout, cost_usd=cost, cut_off=(stop == "max_tokens"),
                     tool_call=tool_call)
