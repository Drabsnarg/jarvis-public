"""The local model adapter (D34; D33 part 3B): a local Ollama server on THIS PC only.

OllamaProvider talks to `<base_url>/api/chat` (Ollama's native chat call), where
base_url must be http://127.0.0.1:<port> (config.py refuses anything else). The transport is
injected (audit S2-5): tests use fakes; the real one, loopback_transport, is wired only by
production.py, behind the local switch. The request and reply shapes follow Ollama's public docs as
remembered here and are UNVERIFIED until CJ's first real call. Nothing here installs Ollama or
downloads a model.

A109-01 (CJ's reading on this PC, 2026-10-29: qwen3:8b without "think" spent its whole budget
thinking and answered ""): every call sends "think": false unless thinking was asked for, and then
the thinking budget is added to the answer's. Thinking text is never the answer (an inline
<think>...</think> block is removed too) and is returned only when the request asked to keep it.
An empty answer is a plain reason, never "ok": empty_thinking (it stopped at its limit while
thinking: done_reason "length"), thinking_no_answer (A109D: it thought, then answered nothing,
without a length stop) or empty_reply. keep_alive is sent
as given (Settings: "Keep the local model loaded"). With on_chunk the reply streams (stream:true,
one JSON object per line).
D50 (A109C, P12-05): Ollama has ONE generation limit (num_predict) for thinking and answer
together, so the two budgets are one combined reply budget (answer + thinking); nothing here can
reserve part of it for the answer. A reply that stopped at that limit comes back marked cut_off
(and used_thinking when the model thought), so the caller can say so plainly and offer CJ an
explicit "Answer without thinking" (a new call); nothing is retried here (D3). A109D: nothing here
measures how much of that limit the thinking took, so no caller may claim a share.
A109C (P12-04): a streamed attempt has one wall-clock deadline (the provider's timeout_s, from
before the request is sent). The request and the reading run on a helper thread, so Cancel and the
deadline are checked every POLL_S even while a line is still arriving or nothing arrives at all;
stopping interrupts the read (the socket is shut down), closes the connection and joins the helper.
A109D (A109C-03): a call that does not stream (agents) has the same single wall-clock deadline: it
runs on a helper too (_Once), and at the deadline (or on Cancel) the socket is shut down, the helper
joined and the attempt fails plainly with "timeout". A per-read socket timeout alone let a peer that
trickles bytes hold an agent's worker for as long as it liked.

loopback_transport: plain http to 127.0.0.1 only (any other host, scheme or a proxy is refused
before a socket exists), no proxy handler, the provider's timeout_s as the socket timeout. Local
calls do not go through the D31 outbound pool (CJ: no concurrency limit), so the offline-only
profile allows them (they never leave the PC).
"""
import http.client
import json
import queue
import re
import socket
import threading
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from .openai_compat import MAX_RESPONSE_BYTES, InjectionRequired, ProviderError, Reply

LOOPBACK = "127.0.0.1"
THINK_BLOCK = re.compile(r"<think>.*?</think>", re.S)
MAX_LINE_BYTES = 256 * 1024
POLL_S, JOIN_S = 0.05, 2.0  # A109C: how often a stream checks Cancel and its deadline; helper join limit
KEEP_ALIVE = {"host": None, "off": 0, "30m": "30m", "4h": "4h", "always": -1}  # host (v1.1.23): none sent  # A109-01: Settings value -> Ollama's


LEVELS = ("low", "medium", "high")


def reasoning_level(model, think, level):
    """v1.1.27 (D132): the "think" value to send. gpt-oss always reasons ("think": false is ignored; CONFIRMED on CJ's
    PC 2026-11-24, 70_LOGS/v1127_probe.jsonl) and its reasoning can use up a small num_predict before any answer, so a
    caller that turned thinking off may ask for a LEVEL; only gpt-oss models get it, every other model keeps the
    boolean. Thinking turned on always wins (its own budget applies)."""
    if think:
        return True
    if level in LEVELS and isinstance(model, str) and model.split("/")[-1].startswith("gpt-oss"):
        return level
    return False


def _int(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 0 else None


def loopback_url(base):
    """The checked /api/chat URL for a base_url, or ProviderError."""
    parts = urlsplit(base or "")
    if parts.scheme != "http" or parts.hostname != LOOPBACK or parts.username or parts.password or \
            parts.path not in ("", "/") or parts.query or parts.fragment:
        raise ProviderError("network_error")
    return "http://%s:%d/api/chat" % (LOOPBACK, parts.port or 11434)


class OllamaProvider:
    def __init__(self, cfg, transport=None):
        if not callable(transport):
            raise InjectionRequired("OllamaProvider needs an explicit transport (no default real one)")
        self.cfg = cfg
        self.transport = transport
        self.last_spawned = False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)
    needs_key = property(lambda self: False)

    def attempt(self, req, key):
        messages = ([{"role": "system", "content": req.system}] if req.system else []) +                    [{"role": "user", "content": req.prompt}]
        # A109-01: thinking is OFF unless asked for. D50: when on, num_predict is the combined reply
        # budget (answer + thinking); Ollama has no separate thinking limit, so the answer may get less.
        think = bool(req.think)
        options = {"num_predict": req.max_tokens + (max(0, int(req.think_budget or 0)) if think else 0)}
        if req.temperature is not None:  # D48: an agent's own setting
            options["temperature"] = req.temperature
        if getattr(req, "num_ctx", None):  # v1.1.23 item 3e: the model's measured context that stays on the GPU
            options["num_ctx"] = int(req.num_ctx)
        streaming = callable(req.on_chunk)
        model = req.model or self.cfg.model
        payload = {"model": model, "messages": messages, "stream": streaming,
                   "think": reasoning_level(model, think, getattr(req, "reasoning", None)), "options": options}
        if req.keep_alive is not None:
            payload["keep_alive"] = req.keep_alive
        # v1.1.20: native tool use (Ollama /api/chat "tools", function form), non-streamed calls only
        offered = bool(req.tools) and not streaming
        if offered:
            payload["tools"] = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                                   "parameters": t["input_schema"]}} for t in req.tools]
        url, headers = loopback_url(self.cfg.base_url), {"Content-Type": "application/json"}
        try:
            if streaming:
                return self._stream(url, headers, json.dumps(payload).encode("utf-8"), req)
            status, data = self._once(url, headers, json.dumps(payload).encode("utf-8"), req)
            if offered and status == 400:
                # A model without tool support refuses the request: ask the same model again without
                # tools, so the caller falls back to the text TOOL protocol on this provider.
                del payload["tools"]
                offered = False
                status, data = self._once(url, headers, json.dumps(payload).encode("utf-8"), req)
        except ProviderError:
            raise
        except (socket.timeout, TimeoutError):
            raise ProviderError("timeout") from None
        except Exception:
            raise ProviderError("network_error") from None
        if status != 200:
            raise ProviderError("http_error", status)
        try:
            if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_RESPONSE_BYTES:
                raise ValueError
            obj = json.loads(data.decode("utf-8"))
            msg = obj["message"]
            text, thought = msg.get("content") or "", msg.get("thinking") or ""
            if not isinstance(text, str) or not isinstance(thought, str):
                raise ValueError
            tool_call = _tool_call(msg) if offered else None
        except Exception:
            raise ProviderError("bad_response", status) from None
        if not offered and getattr(req, "native_plan", False) and msg.get("tool_calls") and \
                "PLAN" not in strip_think_tags(text):
            from .task_record import plan_from_tool_calls
            plan = plan_from_tool_calls(msg.get("tool_calls"))  # text only; the planner's parse_plan checks it
            if plan:
                text = plan
        elif not offered and getattr(req, "native_plan", False) and strip_think_tags(text).startswith('{"steps"'):
            text = "PLAN " + strip_think_tags(text)  # gpt-oss's own form: the PLAN object without the word PLAN
        if tool_call is not None:
            return Reply(text=strip_think_tags(text), tokens_in=_int(obj.get("prompt_eval_count")),
                         tokens_out=_int(obj.get("eval_count")), cost_usd=0.0, stats=speed(obj),
                         used_thinking=bool(thought.strip()) or "<think>" in text, tool_call=tool_call)
        return _finish(text, thought, obj, req)

    def _once(self, url, headers, body, req):
        """A109D: one non-streamed request on a helper (_Once) with one wall-clock deadline."""
        once = _Once(self.transport, (url, headers, body, req.timeout_s), time.monotonic() + req.timeout_s)
        try:
            return once.result(req.cancelled)
        finally:
            once.stop()

    def _stream(self, url, headers, body, req):
        """stream:true: Ollama sends one JSON object per line. The answer so far goes to on_chunk
        (the thinking never does). A109C: the request and the reading run on a helper (_Feed);
        cancelled() and the wall-clock deadline are checked here every POLL_S, on this thread."""
        feed = _Feed(self.transport, (url, headers, body, req.timeout_s), time.monotonic() + req.timeout_s)
        try:
            status = feed.status(req.cancelled)
            if status != 200:
                raise ProviderError("http_error", status)
            text, thought, last, total = [], [], {}, 0
            for line in feed.lines(req.cancelled):
                total += len(line)
                if total > MAX_RESPONSE_BYTES:
                    raise ProviderError("bad_response", status)
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line.decode("utf-8") if isinstance(line, (bytes, bytearray)) else line)
                    msg = obj.get("message") or {}
                    part, tpart = msg.get("content") or "", msg.get("thinking") or ""
                    if not isinstance(obj, dict) or not isinstance(part, str) or not isinstance(tpart, str):
                        raise ValueError
                except ProviderError:
                    raise
                except Exception:
                    raise ProviderError("bad_response", status) from None
                thought.append(tpart)
                if part:
                    text.append(part)
                    shown = strip_think_tags("".join(text))
                    if shown:
                        req.on_chunk(shown)
                if obj.get("done"):
                    last = obj
                    break
            if not last:
                raise ProviderError("bad_response", status)
        finally:
            feed.stop()
        return _finish("".join(text), "".join(thought), last, req)


class _Helper:
    """A109C/A109D: one request on a helper thread, with one wall-clock deadline. The caller's
    thread waits on a queue at most POLL_S at a time, so Cancel and the deadline never wait for the
    network. stop() interrupts a read in progress (abort(): the real transport shuts its socket
    down) and joins the helper."""
    NAME, KWARGS = "ollama-call", {}

    def __init__(self, transport, args, deadline):
        self.deadline, self.q, self.stopped = deadline, queue.Queue(), threading.Event()
        self.want, self.handle, self.lock = threading.Semaphore(0), None, threading.Lock()
        kwargs = dict(self.KWARGS)
        if getattr(transport, "interruptible", False):
            kwargs["opened"] = self._attach
        self.thread = threading.Thread(target=self._run, args=(transport, args, kwargs), name=self.NAME, daemon=True)
        self.thread.start()

    def _attach(self, handle):
        with self.lock:
            self.handle = handle
            late = self.stopped.is_set()
        if late:
            _call(handle, "abort")

    def _next(self, cancelled):
        while True:
            if callable(cancelled) and cancelled():
                raise ProviderError("cancelled")
            left = self.deadline - time.monotonic()
            if left <= 0:
                raise ProviderError("timeout")
            try:
                kind, value = self.q.get(timeout=min(POLL_S, left))
            except queue.Empty:
                continue
            if kind == "error":
                raise value
            return kind, value

    def stop(self):
        self.stopped.set()
        with self.lock:
            handle = self.handle
        if handle is not None:
            _call(handle, "abort")
        self.thread.join(JOIN_S)

    def alive(self):
        return self.thread.is_alive()


class _Once(_Helper):
    """A109D (A109C-03): one non-streamed request: (status, bytes) or the transport's error, by the
    deadline at the latest."""

    def _run(self, transport, args, kwargs):
        try:
            self.q.put(("done", transport(*args, **kwargs)))
        except BaseException as ex:  # handed to the caller's thread, which maps it
            self.q.put(("error", ex))

    def result(self, cancelled):
        return self._next(cancelled)[1]


class _Feed(_Helper):
    """A109C (P12-04): one streamed request. The helper reads one line only when the caller asks for
    the next (no reading ahead), and closes the reply on its way out."""
    NAME, KWARGS = "ollama-stream", {"stream": True}

    def _asked(self):
        while not self.stopped.is_set():
            if self.want.acquire(timeout=POLL_S):
                return True
        return False

    def _run(self, transport, args, kwargs):
        lines = None
        try:
            status, lines = transport(*args, **kwargs)
            if self.handle is None:
                self._attach(lines)
            self.q.put(("status", status))
            it = iter(lines)
            while self._asked():
                try:
                    line = next(it)
                except StopIteration:
                    self.q.put(("end", None))
                    return
                self.q.put(("line", line))
        except BaseException as ex:  # handed to the caller's thread, which maps it
            self.q.put(("error", ex))
        finally:
            if lines is not None:
                _call(lines, "close")

    def status(self, cancelled):
        kind, value = self._next(cancelled)
        if kind != "status":
            raise ProviderError("bad_response")
        return value

    def lines(self, cancelled):
        while True:
            self.want.release()
            kind, value = self._next(cancelled)
            if kind == "end":
                return
            if callable(cancelled) and cancelled():  # a Cancel that came while this line did
                raise ProviderError("cancelled")
            yield value


def _call(obj, name):
    fn = getattr(obj, name, None)
    if callable(fn):
        try:
            fn()
        except Exception:  # a generator still running on the helper, or a socket already gone
            pass


def _tool_call(msg):
    """v1.1.20: the first native tool call in an Ollama chat message as (name, args), or None.
    Ollama gives arguments as an object; a JSON string is accepted too. A malformed call raises."""
    calls = msg.get("tool_calls")
    if not calls:
        return None
    if not isinstance(calls, list) or not isinstance(calls[0], dict):
        raise ValueError
    fn = calls[0].get("function")
    if not isinstance(fn, dict) or not isinstance(fn.get("name"), str):
        raise ValueError
    args = fn.get("arguments", {})
    if isinstance(args, str):
        args = json.loads(args) if args.strip() else {}
    if not isinstance(args, dict):
        raise ValueError
    return fn["name"], args


def strip_think_tags(text):
    """A model that writes its thinking inline as <think>...</think> never has it shown as the answer
    (an unfinished block is dropped to the end)."""
    out = THINK_BLOCK.sub("", text)
    cut = out.find("<think>")
    return (out[:cut] if cut >= 0 else out).strip()


def _finish(text, thought, obj, req):
    """The Reply, or a plain empty-reply reason (A109-01): never an empty answer passed on as one."""
    inline = THINK_BLOCK.findall(text)
    answer = strip_think_tags(text)
    used_thinking = bool(thought.strip()) or bool(inline) or "<think>" in text
    if not answer:  # A109D: "it used its whole budget thinking" only on a confirmed length stop
        cut = obj.get("done_reason") == "length"
        raise ProviderError(("empty_thinking" if cut else "thinking_no_answer") if used_thinking else "empty_reply", 200)
    kept = None
    if req.keep_thinking:
        kept = (thought + "".join(inline)).strip() or None
    # D50: Ollama's done_reason "length" = it stopped at the combined reply budget: the answer is cut off
    return Reply(text=answer, tokens_in=_int(obj.get("prompt_eval_count")), tokens_out=_int(obj.get("eval_count")),
                 cost_usd=0.0, thinking=kept, stats=speed(obj), cut_off=obj.get("done_reason") == "length",
                 used_thinking=used_thinking)


def speed(obj):
    """{"tokens_per_s", "load_ms", "tokens"} from Ollama's own counters (nanoseconds), or None."""
    n, ns, load = _int(obj.get("eval_count")), _int(obj.get("eval_duration")), _int(obj.get("load_duration"))
    if n is None or not ns:
        return None
    return {"tokens_per_s": round(n / (ns / 1e9), 1), "load_ms": None if load is None else int(load / 1e6), "tokens": n}


def tags_url(base):
    """D38: the checked /api/tags URL (the installed-model list) for a base_url, or ProviderError."""
    return loopback_url(base)[:-len("/api/chat")] + "/api/tags"


def list_models(base, get):
    """D38: the names of the models Ollama has installed, from GET <base>/api/tags through the
    injected `get(url, timeout)` -> (status, bytes). Raises ProviderError (never returns a guess)."""
    try:
        status, data = get(tags_url(base), 5.0)
    except ProviderError:
        raise
    except (socket.timeout, TimeoutError):
        raise ProviderError("timeout") from None
    except Exception:
        raise ProviderError("network_error") from None
    if status != 200:
        raise ProviderError("http_error", status)
    try:
        if not isinstance(data, (bytes, bytearray)) or len(data) > MAX_RESPONSE_BYTES:
            raise ValueError
        obj = json.loads(data.decode("utf-8"))
        names = [m["name"] for m in obj["models"]]
        if not all(isinstance(n, str) for n in names):
            raise ValueError
    except Exception:
        raise ProviderError("bad_response", status) from None
    return names


def list_models_with_digests(base, get):
    """v1.1.23 item 3 (D122): {name: digest} of the installed models, from the same GET /api/tags."""
    try:
        status, data = get(tags_url(base), 5.0)
    except ProviderError:
        raise
    except (socket.timeout, TimeoutError):
        raise ProviderError("timeout") from None
    except Exception:
        raise ProviderError("network_error") from None
    if status != 200:
        raise ProviderError("http_error", status)
    try:
        obj = json.loads(bytes(data).decode("utf-8"))
        out = {m["name"]: m.get("digest") or "" for m in obj["models"]}
        if not all(isinstance(k, str) and isinstance(v, str) for k, v in out.items()):
            raise ValueError
    except Exception:
        raise ProviderError("bad_response", status) from None
    return out


class LocalApi:
    """v1.1.23 item 3 (D122): the local model manager's Ollama calls, loopback only (127.0.0.1, no proxy), used only
    by local_models (CJ-only actions). Every method raises ProviderError on failure, never returns a guess."""
    PULL_TIMEOUT_S = 6 * 3600.0

    def __init__(self, base="http://127.0.0.1:11434"):
        root = loopback_url(base)[:-len("/api/chat")]
        self.port = urlsplit(root).port or 11434

    def _call(self, method, path, body=None, timeout=60.0):
        conn = http.client.HTTPConnection(LOOPBACK, self.port, timeout=timeout)
        try:
            data = None if body is None else json.dumps(body).encode("utf-8")
            conn.request(method, path, body=data, headers={"User-Agent": "jarvis-engine",
                                                            "Content-Type": "application/json"})
            r = conn.getresponse()
            raw = r.read(MAX_RESPONSE_BYTES + 1)
        except (socket.timeout, TimeoutError):
            raise ProviderError("timeout") from None
        except OSError:
            raise ProviderError("network_error") from None
        finally:
            conn.close()
        if r.status != 200:
            raise ProviderError("http_error", r.status)
        try:
            return json.loads(raw.decode("utf-8")) if raw.strip() else {}
        except ValueError:
            raise ProviderError("bad_response") from None

    def tags(self):
        return {m["name"]: m.get("digest") or "" for m in self._call("GET", "/api/tags").get("models", [])}

    def ps(self):
        return {m["name"]: {"size": int(m.get("size") or 0), "size_vram": int(m.get("size_vram") or 0),
                            "context": m.get("context_length")} for m in self._call("GET", "/api/ps").get("models", [])}

    def pull(self, name):
        out = self._call("POST", "/api/pull", {"model": name, "stream": False}, timeout=self.PULL_TIMEOUT_S)
        if out.get("status") != "success":
            raise ProviderError("bad_response")
        return True

    def delete(self, name):
        self._call("DELETE", "/api/delete", {"model": name}, timeout=120.0)
        return True

    def capabilities(self, name):
        """The capability list Ollama reports for a model (/api/show), e.g. ["completion", "embedding"]; [] when none."""
        caps = self._call("POST", "/api/show", {"model": name}, timeout=30.0).get("capabilities")
        return [c for c in caps if isinstance(c, str)] if isinstance(caps, list) else []

    def embed(self, name, texts, timeout=60.0):
        """v1.1.38 (D155): one vector per text from /api/embed on this PC (an embedding-capable model only; the caller checks
        capabilities first). keep_alive 0 so the embedding model does not stay loaded. Raises ProviderError on any problem."""
        out = self._call("POST", "/api/embed", {"model": name, "input": list(texts), "keep_alive": 0}, timeout=timeout)
        vecs = out.get("embeddings")
        if not isinstance(vecs, list) or len(vecs) != len(texts):
            raise ProviderError("bad_response")
        try:
            return [[float(x) for x in v] for v in vecs]
        except (TypeError, ValueError):
            raise ProviderError("bad_response") from None

    def generate(self, name, prompt="", system=None, num_ctx=None, keep_alive=None, num_predict=64, timeout=600.0):
        body = {"model": name, "prompt": prompt, "stream": False, "think": False,
                "options": {"num_predict": num_predict, "temperature": 0}}
        if system:
            body["system"] = system
        if num_ctx:
            body["options"]["num_ctx"] = int(num_ctx)
        if keep_alive is not None:
            body["keep_alive"] = keep_alive
        out = self._call("POST", "/api/generate", body, timeout=timeout)
        return strip_think_tags(out.get("response") or "")


def loopback_get(url, timeout):
    """The real GET for list_models (wired only by production.py): http to 127.0.0.1, never a proxy."""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname != LOOPBACK:
        raise ProviderError("network_error")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, headers={"User-Agent": "jarvis-engine"}, method="GET")
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.status, r.read(MAX_RESPONSE_BYTES + 1)
    except urllib.error.HTTPError as ex:
        return ex.code, b""


def loopback_transport(url, headers, body, timeout, stream=False, opened=None):
    """The real transport (wired only by production.py): http POST to 127.0.0.1, never a proxy.
    stream=True (A109-01): (status, a _Lines of reply lines); closing it closes the connection.
    Otherwise (status, the reply's bytes; none for a status other than 200).
    A109C/A109D: `opened(handle)` gets the handle as soon as the socket exists, so a Cancel or the
    deadline can abort() even a request still waiting for its first byte, streamed or not."""
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.hostname != LOOPBACK:
        raise ProviderError("network_error")
    # plain http.client: no proxy is ever consulted
    handle = _Lines(http.client.HTTPConnection(LOOPBACK, parts.port or 80, timeout=timeout))
    try:
        handle.conn.connect()
        handle.sock = handle.conn.sock
        if callable(opened):
            opened(handle)
        handle.conn.request("POST", parts.path or "/", body=body, headers=dict(headers, **{"User-Agent": "jarvis-engine"}))
        handle.resp = handle.conn.getresponse()
        if stream:
            return handle.resp.status, handle
        return handle.resp.status, handle.resp.read(MAX_RESPONSE_BYTES + 1) if handle.resp.status == 200 else b""
    except BaseException:
        handle.close()
        raise
    finally:
        if not stream:
            handle.close()


loopback_transport.interruptible = True


class _Lines:
    """A109C: the reply lines of one streamed request. abort() may be called from another thread
    and makes a blocked read return at once (the socket is shut down); close() closes it."""

    def __init__(self, conn):
        self.conn, self.resp, self.sock = conn, None, None

    def __iter__(self):
        try:
            while self.resp is not None:
                line = self.resp.readline(MAX_LINE_BYTES)
                if not line:
                    return
                yield line
        finally:
            self.close()

    def abort(self):
        if self.sock is not None:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def close(self):
        if self.resp is not None:
            self.resp.close()
        self.conn.close()
