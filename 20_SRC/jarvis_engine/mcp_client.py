"""v1.1.37 (D154, R1 of D120): a native MCP client. No SDK, no third-party code; the protocol is plain JSON-RPC 2.0.

What it speaks (the initialize-based MCP versions every server on this PC uses; 70_LOGS/v1137/v1137_A1_report.md):
initialize -> notifications/initialized -> tools/list (pages followed, bounded) -> tools/call, with a timeout on every
request, notifications/cancelled on a timeout or a stop, and a clean close. Jarvis declares NO client capabilities: a
server request for sampling, roots or elicitation is answered -32601 (method not found), so a server can never use
Jarvis's model, files or CJ. ping is answered {}. The server's `instructions` text is dropped here (untrusted).

Two transports, nothing else (remote / OAuth servers are a later release):
- stdio: a CJ-registered program (an existing absolute path), started with a MINIMAL environment (no API keys, no
  PYTHON* variables, nothing of Jarvis's), no window, in its own Windows job object so close() ends the whole tree.
  stdout carries only newline-delimited JSON; stderr is drained and dropped.
- streamable HTTP to a LOOPBACK address only (127.0.0.1, ::1, localhost; checked on the literal URL, the socket
  connects to the literal loopback address, never a proxy), redirects refused, JSON or SSE answers, Mcp-Session-Id
  and MCP-Protocol-Version headers kept.

This module decides nothing about permission: mcp_registry.py (the only importer) does, before it calls here.
"""
import itertools
import json
import os
import queue
import subprocess
import threading
import time
import http.client
from urllib.parse import urlsplit

PROTOCOL_VERSION = "2025-11-25"
ACCEPTED_VERSIONS = ("2025-11-25", "2025-06-18", "2025-03-26", "2024-11-05")
CLIENT_INFO = {"name": "jarvis", "version": "1.1.37"}
MAX_MESSAGE_BYTES = 1024 * 1024      # one JSON-RPC message from a server
MAX_TOOLS, MAX_PAGES = 200, 10
OPEN_TIMEOUT, CALL_TIMEOUT, MAX_TIMEOUT = 15, 30, 120
CLOSE_WAIT = 2.0
WRITE_TIMEOUT = 10.0  # a server that stops reading its stdin cannot hold a run (review F4)
POLL = 0.2
METHOD_NOT_FOUND = -32601
LOOPBACK_HOSTS = {"127.0.0.1": "127.0.0.1", "localhost": "127.0.0.1", "::1": "::1"}
# The child gets only these from Jarvis's own environment (case-insensitive names), plus what CJ listed for the server.
ENV_KEEP = ("SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "PATH", "PATHEXT", "TEMP", "TMP", "USERPROFILE",
            "APPDATA", "LOCALAPPDATA", "HOMEDRIVE", "HOMEPATH", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)",
            "COMMONPROGRAMFILES", "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "OS")


class McpError(Exception):
    """A failure with a fixed code (never server text): timeout, cancelled, server_crashed, version_unsupported,
    protocol_error, server_error, too_large, not_loopback, http_error, bad_command, start_failed."""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def child_env(extra=None):
    """The stdio server's environment: ENV_KEEP from Jarvis's, then CJ's per-server values. Nothing else, so no API
    key, token or PYTHON* variable of Jarvis's process reaches a server."""
    keep = {k.upper() for k in ENV_KEEP}
    env = {k: v for k, v in os.environ.items() if k.upper() in keep}
    for k, v in (extra or {}).items():
        env[str(k)] = str(v)
    return env


def loopback_url(url):
    """(host to connect to, port, path) for an http:// URL on a literal loopback host, else McpError(not_loopback)."""
    if not isinstance(url, str) or not url or len(url) > 500 or any(ord(c) < 33 for c in url):
        raise McpError("not_loopback")
    try:
        p = urlsplit(url)
        port = p.port
    except ValueError:
        raise McpError("not_loopback")
    host = (p.hostname or "").lower()
    if p.scheme != "http" or p.username or p.password or p.fragment or host not in LOOPBACK_HOSTS or not port:
        raise McpError("not_loopback")
    netloc_host = p.netloc.rsplit(":", 1)[0].strip("[]").lower()
    if netloc_host != host:
        raise McpError("not_loopback")
    path = (p.path or "/") + ("?" + p.query if p.query else "")
    return LOOPBACK_HOSTS[host], port, path


# ---------------------------------------------------------------- stdio
class StdioTransport:
    kind = "stdio"

    def __init__(self, command, args=(), cwd=None, env=None):
        self.command, self.args, self.cwd, self.env = command, list(args or ()), cwd, env
        self.proc, self.job, self.q, self.alive = None, None, queue.Queue(), False

    def start(self):
        cmd = self.command
        if not isinstance(cmd, str) or not os.path.isabs(cmd) or ".." in cmd.replace("/", "\\").split("\\") \
                or not os.path.isfile(cmd):
            raise McpError("bad_command")
        if self.cwd is not None and not os.path.isdir(self.cwd):
            raise McpError("bad_command")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
        import tempfile
        try:  # no cwd from CJ: a neutral folder, never Jarvis's own working folder (review F8)
            self.proc = subprocess.Popen([cmd] + self.args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.PIPE, cwd=self.cwd or tempfile.gettempdir(),
                                         env=child_env(self.env),
                                         creationflags=flags, close_fds=True)
        except OSError:
            raise McpError("start_failed")
        try:
            from . import jobobject
            self.job = jobobject.JobObject()
            self.job.assign(self.proc.pid)
        except Exception:
            self.job = None  # close() still ends the direct child
        self.alive = True
        threading.Thread(target=self._read, daemon=True).start()
        threading.Thread(target=self._drain, daemon=True).start()

    def _read(self):
        out = self.proc.stdout
        try:
            while True:
                line = out.readline(MAX_MESSAGE_BYTES + 1)
                if not line:
                    break
                if len(line) > MAX_MESSAGE_BYTES:
                    self.q.put(McpError("too_large"))
                    break
                line = line.strip()
                if not line:
                    continue
                try:
                    self.q.put(json.loads(line.decode("utf-8")))
                except (ValueError, UnicodeDecodeError):
                    self.q.put(McpError("protocol_error"))
                    break
        except (OSError, ValueError):
            pass
        self.alive = False
        self.q.put(None)

    def _kill(self, proc):
        if self.job is not None:
            try:
                self.job.terminate()
                self.job.close()
            except Exception:
                pass
            self.job = None
        if proc.poll() is None:
            try:
                proc.kill()
                proc.wait(CLOSE_WAIT)
            except (OSError, subprocess.TimeoutExpired):
                pass

    def _drain(self):
        try:
            while self.proc.stderr.read(65536):
                pass
        except (OSError, ValueError):
            pass

    def send(self, obj):
        if not self.alive or self.proc is None or self.proc.poll() is not None:
            raise McpError("server_crashed")
        data = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8") + b"\n"
        failed = []

        def write():
            try:
                self.proc.stdin.write(data)
                self.proc.stdin.flush()
            except (OSError, ValueError):
                failed.append(True)
        t = threading.Thread(target=write, daemon=True)
        t.start()
        t.join(WRITE_TIMEOUT)
        if t.is_alive():  # the server stopped reading: end it (the blocked write then fails) and report a timeout
            self.close(kill_first=True)
            raise McpError("timeout")
        if failed:
            raise McpError("server_crashed")

    def recv(self, timeout):
        try:
            msg = self.q.get(timeout=timeout)
        except queue.Empty:
            return None
        if msg is None:
            self.q.put(None)  # stays closed for every later read
            raise McpError("server_crashed")
        if isinstance(msg, McpError):
            raise msg
        return msg

    def close(self, kill_first=False):
        proc = self.proc
        self.alive = False
        if proc is None:
            return
        if kill_first:  # a write is blocked on a full pipe: closing stdin first would wait on that write
            self._kill(proc)
        try:
            proc.stdin.close()
        except (OSError, ValueError):
            pass
        try:
            proc.wait(CLOSE_WAIT)
        except subprocess.TimeoutExpired:
            pass
        self._kill(proc)
        for f in (proc.stdout, proc.stderr):
            try:
                f.close()
            except (OSError, ValueError):
                pass


# ---------------------------------------------------------------- streamable HTTP (loopback only)
class HttpTransport:
    kind = "http"

    def __init__(self, url):
        self.url = url
        self.host, self.port, self.path = loopback_url(url)
        self.q, self.alive, self.session_id, self.version = queue.Queue(), False, None, None
        self.conns, self.lock = [], threading.Lock()

    def start(self):
        self.alive = True

    def _headers(self):
        h = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
             "User-Agent": "jarvis-mcp-client"}
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        if self.version:
            h["MCP-Protocol-Version"] = self.version
        return h

    def send(self, obj):
        """POST one message. A request is posted on its own thread (its answer arrives through recv, so the session's
        timeout and stop checks keep running while a server is slow); a notification or a response is posted and
        waited for briefly, so messages leave in order."""
        if not self.alive:
            raise McpError("server_crashed")
        is_request = isinstance(obj, dict) and "method" in obj and obj.get("id") is not None
        t = threading.Thread(target=self._post, args=(obj, is_request), daemon=True)
        t.start()
        if not is_request:
            t.join(5)

    def _post(self, obj, is_request):
        try:
            self._exchange(obj)
        except McpError as ex:
            if is_request:
                self.q.put(ex)

    def _exchange(self, obj):
        body = json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        conn = http.client.HTTPConnection(self.host, self.port, timeout=MAX_TIMEOUT)
        with self.lock:
            self.conns.append(conn)
        try:
            conn.request("POST", self.path, body=body, headers=self._headers())
            resp = conn.getresponse()
        except (OSError, http.client.HTTPException):
            self._forget(conn)
            raise McpError("server_crashed")
        if resp.status in (202, 204):
            self._forget(conn)
            return
        if resp.status != 200:
            self._forget(conn)
            raise McpError("http_error", str(resp.status))  # a redirect is never followed
        sid = resp.getheader("Mcp-Session-Id")
        if sid and not self.session_id and isinstance(obj, dict) and obj.get("method") == "initialize":
            if len(sid) > 200 or any(ord(c) < 33 or ord(c) > 126 for c in sid):
                self._forget(conn)
                raise McpError("protocol_error")
            self.session_id = sid
        ctype = (resp.getheader("Content-Type") or "").split(";")[0].strip().lower()
        if ctype == "text/event-stream":
            self._sse(conn, resp)
            return
        if ctype != "application/json":
            self._forget(conn)
            raise McpError("protocol_error")
        try:
            data = resp.read(MAX_MESSAGE_BYTES + 1)
        except (OSError, http.client.HTTPException):
            self._forget(conn)
            raise McpError("server_crashed")
        self._forget(conn)
        if len(data) > MAX_MESSAGE_BYTES:
            raise McpError("too_large")
        try:
            msg = json.loads(data.decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            raise McpError("protocol_error")
        for m in (msg if isinstance(msg, list) else [msg]):
            self.q.put(m)

    def _sse(self, conn, resp):
        data, total = [], 0
        try:
            while True:
                line = resp.readline(MAX_MESSAGE_BYTES + 1)
                if not line:
                    break
                total += len(line)
                if total > 4 * MAX_MESSAGE_BYTES:
                    self.q.put(McpError("too_large"))
                    break
                line = line.decode("utf-8", "replace").rstrip("\r\n")
                if line.startswith("data:"):
                    data.append(line[5:].lstrip(" "))
                elif not line and data:
                    try:
                        self.q.put(json.loads("\n".join(data)))
                    except ValueError:
                        self.q.put(McpError("protocol_error"))
                        break
                    data = []
        except (OSError, http.client.HTTPException, ValueError):
            pass
        self._forget(conn)

    def _forget(self, conn):
        with self.lock:
            if conn in self.conns:
                self.conns.remove(conn)
        try:
            conn.close()
        except OSError:
            pass

    def recv(self, timeout):
        try:
            msg = self.q.get(timeout=timeout)
        except queue.Empty:
            return None
        if isinstance(msg, McpError):
            raise msg
        return msg

    def close(self):
        if self.session_id and self.alive:
            try:
                c = http.client.HTTPConnection(self.host, self.port, timeout=2)
                c.request("DELETE", self.path, headers=self._headers())
                c.getresponse().read(1024)
                c.close()
            except (OSError, http.client.HTTPException):
                pass
        self.alive = False
        with self.lock:
            conns, self.conns = self.conns, []
        for c in conns:
            try:
                c.close()
            except OSError:
                pass


# ---------------------------------------------------------------- the session
class Session:
    def __init__(self, transport, timeout=OPEN_TIMEOUT):
        self.transport, self.timeout = transport, min(max(1, timeout or OPEN_TIMEOUT), MAX_TIMEOUT)
        self.ids = itertools.count(1)
        self.protocol_version = None
        self.tools_changed = False
        self.refused_requests = 0
        self.server_name = None

    def open(self):
        self.transport.start()
        try:
            result = self._request("initialize", {"protocolVersion": PROTOCOL_VERSION, "capabilities": {},
                                                  "clientInfo": dict(CLIENT_INFO)}, self.timeout)
            version = result.get("protocolVersion") if isinstance(result, dict) else None
            if version not in ACCEPTED_VERSIONS:
                raise McpError("version_unsupported")
            self.protocol_version = version
            info = result.get("serverInfo")
            self.server_name = str(info.get("name"))[:80] if isinstance(info, dict) and info.get("name") else None
            if isinstance(self.transport, HttpTransport):
                self.transport.version = version
            self.transport.send({"jsonrpc": "2.0", "method": "notifications/initialized"})
        except BaseException:
            self.close()
            raise
        return self

    def list_tools(self):
        tools, cursor = [], None
        for _ in range(MAX_PAGES):
            result = self._request("tools/list", {"cursor": cursor} if cursor else {}, self.timeout)
            page = result.get("tools") if isinstance(result, dict) else None
            if not isinstance(page, list):
                raise McpError("protocol_error")
            tools.extend(t for t in page if isinstance(t, dict))
            if len(tools) > MAX_TOOLS:
                raise McpError("too_large")
            cursor = result.get("nextCursor")
            if not cursor:
                return tools
            if not isinstance(cursor, str) or len(cursor) > 500:
                raise McpError("protocol_error")
        raise McpError("too_large")

    def call_tool(self, name, arguments, timeout=CALL_TIMEOUT, should_stop=None):
        result = self._request("tools/call", {"name": name, "arguments": arguments},
                               min(max(1, timeout or CALL_TIMEOUT), MAX_TIMEOUT), should_stop)
        if not isinstance(result, dict):
            raise McpError("protocol_error")
        return result

    def _answer(self, msg):
        """A request FROM the server: ping is answered; everything else (sampling, roots, elicitation) refused."""
        if msg.get("method") == "ping":
            reply = {"jsonrpc": "2.0", "id": msg["id"], "result": {}}
        else:
            self.refused_requests += 1
            reply = {"jsonrpc": "2.0", "id": msg["id"], "error": {"code": METHOD_NOT_FOUND, "message": "Method not found"}}
        try:
            self.transport.send(reply)
        except McpError:
            pass

    def _request(self, method, params, timeout, should_stop=None):
        rid = next(self.ids)
        self.transport.send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        deadline = time.monotonic() + timeout
        while True:
            if should_stop is not None and should_stop():
                self._cancel(rid, "stopped")
                raise McpError("cancelled")
            left = deadline - time.monotonic()
            if left <= 0:
                self._cancel(rid, "timeout")
                raise McpError("timeout")
            msg = self.transport.recv(min(POLL, left))
            if msg is None or not isinstance(msg, dict):
                continue
            if "method" in msg:
                if "id" in msg and msg["id"] is not None:
                    self._answer(msg)
                elif msg.get("method") == "notifications/tools/list_changed":
                    self.tools_changed = True
                continue
            if msg.get("id") != rid:
                continue  # a late answer to a cancelled request: ignored
            if "error" in msg:
                raise McpError("server_error")
            return msg.get("result")

    def _cancel(self, rid, reason):
        try:
            self.transport.send({"jsonrpc": "2.0", "method": "notifications/cancelled",
                                 "params": {"requestId": rid, "reason": reason}})
        except McpError:
            pass

    def close(self):
        try:
            self.transport.close()
        except Exception:
            pass


def connect(config, timeout=None):
    """An open Session for a server config row ({"transport": "stdio", "command", "args", "cwd", "env"} or
    {"transport": "http", "url"}). Raises McpError."""
    if config.get("transport") == "stdio":
        transport = StdioTransport(config.get("command"), config.get("args") or (), config.get("cwd"),
                                   config.get("env") or {})
    elif config.get("transport") == "http":
        transport = HttpTransport(config.get("url"))
    else:
        raise McpError("bad_command")
    return Session(transport, timeout=timeout or OPEN_TIMEOUT).open()
