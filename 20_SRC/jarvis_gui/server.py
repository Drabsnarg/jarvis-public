"""HTTP server for the GUI alpha: 127.0.0.1 only, a fixed route table.

GET for everything that reads. Five POSTs, each needing the per-start token, a loopback Host and
(if sent) a loopback Origin: /api/open-terminal, the only route that starts a program;
/api/runtime/pause and /api/runtime/resume (Step 3), which only write CJ's durable request for the
Jarvis core to act on (runtime.py); and /api/alerts/ack and /api/alerts/settings (Step 4), which
only write CJ's acknowledgement or his quiet-hours / live-production choice, logged; and
/api/approvals/decide (Step 5), which only records CJ's approve or reject of one approval-queue item,
logged (approving sends nothing). The GUI itself never starts or stops a service and never sends a
message. A sample page is served only inside a sandbox: its own Content-Security-Policy forbids every
script, plugin, form and outside resource, and the page shows it in an <iframe sandbox>.
The browser never sends a file path. /api/file takes a project ID (checked against the
server-built list) and a document kind; the server picks the file itself and reads it through
the same containment guard as the collector (guard.py).
"""
import datetime as dt
import hmac
import json
import re
import secrets
import socket
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from . import about, collect, guard, plain, runtime, terminal, telemetry

HOST = "127.0.0.1"
STATIC_DIR = Path(__file__).resolve().parent / "static"
# v1.1.32 (D146): a workspace snapshot younger than this is answered as is; an older one is answered and rebuilt
# in the background (the Board polls every 30 s). A caller waiting for a first build waits at most WORKSPACES_WAIT_S.
WORKSPACES_FRESH_S = 25.0
WORKSPACES_WAIT_S = 60.0
STATIC_ROUTES = {
    "/system-monitor.js": ("system-monitor.js", "text/javascript; charset=utf-8"),
    "/personal-tasks.js": ("personal-tasks.js", "text/javascript; charset=utf-8"),
    "/notifications.js": ("notifications.js", "text/javascript; charset=utf-8"),
    "/search.js": ("search.js", "text/javascript; charset=utf-8"),
    "/research-desk.js": ("research-desk.js", "text/javascript; charset=utf-8"),
    "/file-inbox.js": ("file-inbox.js", "text/javascript; charset=utf-8"),
    "/automations.js": ("automations.js", "text/javascript; charset=utf-8"),
    "/backup-center.js": ("backup-center.js", "text/javascript; charset=utf-8"),
    "/local-context.js": ("local-context.js", "text/javascript; charset=utf-8"),
    "/help.js": ("help.js", "text/javascript; charset=utf-8"),  # v1.1.42 part F: Settings > Help (static text)
    "/system-monitor.css": ("system-monitor.css", "text/css; charset=utf-8"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/app.js": ("app.js", "text/javascript; charset=utf-8"),
    "/filters.js": ("filters.js", "text/javascript; charset=utf-8"),
    "/alerts.js": ("alerts.js", "text/javascript; charset=utf-8"),
    "/approvals.js": ("approvals.js", "text/javascript; charset=utf-8"),
    "/doctor.js": ("doctor.js", "text/javascript; charset=utf-8"),
    "/calls.js": ("calls.js", "text/javascript; charset=utf-8"),
    "/memory.js": ("memory.js", "text/javascript; charset=utf-8"),
    "/skills.js": ("skills.js", "text/javascript; charset=utf-8"),
    "/about.js": ("about.js", "text/javascript; charset=utf-8"),
    "/app.css": ("app.css", "text/css; charset=utf-8"),
    "/theme.css": ("theme.css", "text/css; charset=utf-8"),  # D42: the site's tokens and the shell layout
    "/shell.js": ("shell.js", "text/javascript; charset=utf-8"),
    "/settings.js": ("settings.js", "text/javascript; charset=utf-8"),
    "/providers.js": ("providers.js", "text/javascript; charset=utf-8"),
    "/agents.js": ("agents.js", "text/javascript; charset=utf-8"),  # D44: CJ's own agents
    # D45/D46: the glass components, the site's fonts and three.js, all vendored (10_DOCS/THIRD_PARTY.md)
    "/ui.css": ("ui.css", "text/css; charset=utf-8"),
    "/ui.js": ("ui.js", "text/javascript; charset=utf-8"),
    "/fonts.css": ("fonts.css", "text/css; charset=utf-8"),
    # v1.1.28 (D137): CJ's Drabsnarg marks, copied unchanged from the brand pack into static/brand/ (THIRD_PARTY.md)
    "/icon.svg": ("brand/drabsnarg-app-icon.svg", "image/svg+xml"),  # the app icon (jarvis.ico is drawn from it)
    "/favicon.ico": ("brand/favicon.ico", "image/x-icon"),
    "/favicon.svg": ("brand/favicon.svg", "image/svg+xml"),
    "/brand/mark-color.svg": ("brand/drabsnarg-mark-color.svg", "image/svg+xml"),  # the header mark on dark
    "/brand/mark-light.svg": ("brand/drabsnarg-mark-light.svg", "image/svg+xml"),  # the header mark on light
    "/jarvis.ico": ("jarvis.ico", "image/x-icon"),
    "/brand.css": ("brand.css", "text/css; charset=utf-8"),  # v1.1.28: type, readability, close-out and layout
    "/sphere.css": ("sphere.css", "text/css; charset=utf-8"),
    "/sphere.js": ("sphere.js", "text/javascript; charset=utf-8"),
    "/sphere-core.js": ("sphere-core.js", "text/javascript; charset=utf-8"),
    "/shell.css": ("shell.css", "text/css; charset=utf-8"),
    "/controls.js": ("controls.js", "text/javascript; charset=utf-8"),  # D47: overlays, menus, Board list, Health
    "/agent-console.js": ("agent-console.js", "text/javascript; charset=utf-8"),  # D48/D49: the agent console
    "/worker-console.js": ("worker-console.js", "text/javascript; charset=utf-8"),
    "/project-dispatch.js": ("project-dispatch.js", "text/javascript; charset=utf-8"),
    '/voice.js':('voice.js','text/javascript; charset=utf-8'),
    "/chat.js": ("chat.js", "text/javascript; charset=utf-8"),  # D48: Jarvis Chat
    "/holosphere-workspaces.js": ("holosphere-workspaces.js", "text/javascript; charset=utf-8"),
    "/palette.js": ("palette.js", "text/javascript; charset=utf-8"),  # A109: the command palette
    "/useful-now.js": ("useful-now.js", "text/javascript; charset=utf-8"),
    "/capture.js": ("capture.js", "text/javascript; charset=utf-8"),
    "/commitments.js": ("commitments.js", "text/javascript; charset=utf-8"),
    "/contacts.js": ("contacts.js", "text/javascript; charset=utf-8"),
    "/reply-drafts.js": ("reply-drafts.js", "text/javascript; charset=utf-8"),
    "/mcp.js": ("mcp.js", "text/javascript; charset=utf-8"),
    "/control-center.js": ("control-center.js", "text/javascript; charset=utf-8"),  # v1.1.40 (D166)
    "/memory-facts.js": ("memory-facts.js", "text/javascript; charset=utf-8"),  # v1.1.38 (F2): the Memory facts page
    "/idea-execution.js": ("idea-execution.js", "text/javascript; charset=utf-8"),
    "/camera.js": ("camera.js", "text/javascript; charset=utf-8"),
    "/busy.js": ("busy.js", "text/javascript; charset=utf-8"),  # v1.1.22 item 4: Busy with X - Cancel
    "/vendor/three.module.min.js": ("vendor/three.module.min.js", "text/javascript; charset=utf-8"),
    "/vendor/three.LICENSE.txt": ("vendor/three.LICENSE.txt", "text/plain; charset=utf-8"),
    "/fonts/Manrope-wght.ttf": ("fonts/Manrope-wght.ttf", "font/ttf"),
    "/fonts/IBMPlexMono-Regular.ttf": ("fonts/IBMPlexMono-Regular.ttf", "font/ttf"),
    "/fonts/IBMPlexMono-Medium.ttf": ("fonts/IBMPlexMono-Medium.ttf", "font/ttf"),
    "/fonts/Manrope-OFL.txt": ("fonts/Manrope-OFL.txt", "text/plain; charset=utf-8"),
    "/fonts/IBMPlexMono-OFL.txt": ("fonts/IBMPlexMono-OFL.txt", "text/plain; charset=utf-8"),
    "/fonts/Inter-wght.ttf": ("fonts/Inter-wght.ttf", "font/ttf"),  # v1.1.28 (D137): the brand's type
    "/fonts/BigShouldersDisplay-wght.ttf": ("fonts/BigShouldersDisplay-wght.ttf", "font/ttf"),
    "/fonts/BigShouldersStencilDisplay-wght.ttf": ("fonts/BigShouldersStencilDisplay-wght.ttf", "font/ttf"),
    "/fonts/Inter-OFL.txt": ("fonts/Inter-OFL.txt", "text/plain; charset=utf-8"),
    "/fonts/BigShouldersDisplay-OFL.txt": ("fonts/BigShouldersDisplay-OFL.txt", "text/plain; charset=utf-8"),
    "/fonts/BigShouldersStencilDisplay-OFL.txt": ("fonts/BigShouldersStencilDisplay-OFL.txt", "text/plain; charset=utf-8"),
}
DOC_KINDS = ("resume", "readme", "handoff", "audit")
TOKEN_PLACEHOLDER = b"__JARVIS_TOKEN__"
TOKEN_HEADER = "X-Jarvis-Token"
MAX_POST_BYTES = 1024
ROUTE_MAX_BYTES = {'/api/voice':2*1024*1024,'/api/memory/write':8*1024*1024,'/api/skills/create':32*1024,'/api/pilot':16*1024,"/api/projects/dispatch":64*1024,"/api/workers": 64 * 1024, "/api/agents": 24 * 1024,  # D44: an agent's instructions run to 8000 characters
                   "/api/chat": 8 * 1024, "/api/gmail": 8 * 1024, "/api/provider-credentials": 8 * 1024, "/api/providers": 8 * 1024,
                   "/api/personal-tasks": 32 * 1024, "/api/capture": 8 * 1024, "/api/commitments": 8 * 1024, "/api/contacts": 12 * 1024, "/api/reply-drafts": 16 * 1024, "/api/mcp": 16 * 1024, "/api/memory/facts": 8 * 1024, "/api/idea-path": 16 * 1024, "/api/local-context": 8 * 1024, "/api/notifications": 8 * 1024,
                   "/api/command-palette": 8 * 1024, "/api/calendar": 16 * 1024, "/api/search": 8 * 1024, "/api/research": 8 * 1024, "/api/library": 8 * 1024, "/api/file-inbox": 16 * 1024, "/api/automations": 8 * 1024, "/api/backup-center": 8 * 1024, "/api/drive": 8 * 1024}  # Local roots/settings are bounded.
POST_ROUTES = ("/api/system-monitor/settings", "/api/open-terminal", "/api/runtime/pause", "/api/runtime/resume", "/api/alerts/ack",
               "/api/alerts/settings", "/api/approvals/decide", "/api/profile", "/api/local", "/api/brain",
               "/api/agents",'/api/voice','/api/private-access','/api/connections', '/api/pilot', "/api/availability", "/api/projects/dispatch", "/api/workers", "/api/sphere/layout", "/api/control", "/api/chat",
               "/api/memory/decide", '/api/memory/write','/api/skills/create', "/api/skills/decide", "/api/training", "/api/about",
               "/api/gmail", "/api/provider-credentials", "/api/providers", "/api/personal-tasks", "/api/capture", "/api/commitments", "/api/contacts", "/api/reply-drafts", "/api/autonomy", "/api/idea-path", "/api/weekly-reality", "/api/local-context", "/api/notifications", "/api/command-palette", "/api/calendar", "/api/search", "/api/research", "/api/library", "/api/file-inbox", "/api/automations", "/api/backup-center", "/api/drive", "/api/send", "/api/mcp", "/api/memory/facts", "/api/freedoms")
MAX_DRAIN_BYTES = 64 * 1024  # a refused body up to this size is read and dropped, so the reply arrives
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self' data:; "
       "connect-src 'self'; frame-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
# Step 5: a sample site is shown only like this. "sandbox" with no allow-* tokens: no script, no form,
# no plugin, no navigation of the page, its own opaque origin; nothing may load from anywhere.
SAMPLE_CSP = ("sandbox; default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; "
              "form-action 'none'; frame-ancestors 'self'")


class PortBusy(Exception):
    pass


NotAllowed = guard.Refused


# ---------------------------------------------------------------- path guards

def resolve_project(root, pid):
    """Project directory for an ID from the server-built list; anything else is NotAllowed."""
    if not guard.plain_name(pid) or pid not in collect.discover_projects(root):
        raise NotAllowed("unknown project")
    return guard.project_dir(root, pid)


def doc_location(root, pid, kind, name=None):
    """(folder, name) of the document the server serves for a kind. Raises NotAllowed.

    `name` (handoff and audit only, D26) picks one file from the guard's own list of that folder;
    any name not in that list is refused, so the browser still cannot name a path.
    """
    pdir = resolve_project(root, pid)
    if name is not None and kind not in ("handoff", "audit"):
        raise NotAllowed("a name is only allowed for a handoff or an audit")
    if kind == "resume":
        return "", "RESUME.md"
    if kind == "readme":
        return "", "README.md"
    if kind in ("handoff", "audit"):
        folder = "50_HANDOFF" if kind == "handoff" else "60_AUDIT"
        if name is not None:
            if not guard.plain_name(name) or name not in {n for n, _, _ in guard.list_md(root, pid, folder)}:
                raise NotAllowed("no such %s file" % kind)
            return folder, name
        try:
            add_times = collect.git_add_times(pdir)
        except collect.GitError:
            add_times = {}
        newest = collect.newest_loop_file(root, pid, folder, add_times)
        if not newest:
            raise NotAllowed("no %s file" % kind)
        return folder, newest["name"]
    raise NotAllowed("unknown document kind")


def resolve_doc(root, pid, kind):
    """Checked path of the document for a kind (containment, links and size). Raises NotAllowed."""
    folder, name = doc_location(root, pid, kind)
    return guard.doc_path(root, pid, folder, name)


# ---------------------------------------------------------------- server

class GuiServer(ThreadingHTTPServer):
    allow_reuse_address = False  # on Windows SO_REUSEADDR would let us share a busy port
    daemon_threads = True
    request_queue_size = 64  # the private-access proxy's backlog; the default 5 reset bursts

    def __init__(self, port, root, label_reader=collect.volume_label, launcher=None, about_path=about.DRAFTS_PATH,
                 runtime_view=None, key_present=None, integration_preview=False, telemetry_provider=None):
        self.telemetry = (telemetry_provider or getattr(runtime_view, "telemetry_provider", None)
                          or telemetry.TelemetryProvider())
        self.integration_preview = integration_preview
        self._notification_stop = threading.Event()
        self._notification_thread = None
        self.root = str(root)
        # D38: says whether a free-cloud key is stored (presence only; read only when a free provider is
        # enabled in the config). None = Credential Manager's presence check (keystore.KeyStore.present).
        self.key_present = key_present
        self.runtime = runtime_view  # runtime.RuntimeView, or None (the network view then says why)
        self.about_path = about_path
        self.label_reader = label_reader
        self.launcher = launcher or terminal.Launcher(label_reader=label_reader)
        self.token = secrets.token_urlsafe(32)  # new on every start; injected into the page
        self.started_at = dt.datetime.now().astimezone().isoformat(timespec="seconds")
        # v1.1.32 (D146): the Board's workspace snapshot (git across every project) is kept and rebuilt in the
        # background instead of on every page load and every 30 s poll (it took 2.5-11.6 s per call live).
        self._ws_cond = threading.Condition()
        self._ws = None  # (time.monotonic() when built, annotated snapshot)
        self._ws_building = False
        self._ws_gen = 0
        try:
            super().__init__((HOST, port), Handler)
        except OSError as ex:
            raise PortBusy("Port %d on %s is not available (%s)." % (port, HOST, ex.strerror or ex))

    def workspaces_snapshot(self, fresh=False):
        """v1.1.32 (D146): the newest workspace snapshot at once; one older than WORKSPACES_FRESH_S is still
        answered at once while ONE background rebuild starts. With no snapshot yet (or `fresh`, the Board's
        Refresh button) it is built now, once for every caller waiting at the same moment."""
        with self._ws_cond:
            have = self._ws
            if have is not None and not fresh:
                if time.monotonic() - have[0] >= WORKSPACES_FRESH_S and not self._ws_building:
                    self._ws_building = True
                    threading.Thread(target=self._ws_build_quietly, name="jarvis-workspaces", daemon=True).start()
                return have[1]
            if self._ws_building:  # another caller is building: share its result
                gen = self._ws_gen
                self._ws_cond.wait_for(lambda: self._ws_gen != gen, timeout=WORKSPACES_WAIT_S)
                if self._ws is not None:
                    return self._ws[1]
            self._ws_building = True
        return self._ws_build()

    def _ws_build(self):
        snap = None
        try:
            snap = plain.annotate(collect.build_snapshot(self.root, self.started_at, self.label_reader,
                                                         about_path=self.about_path))
            return snap
        finally:
            with self._ws_cond:
                if snap is not None:
                    self._ws = (time.monotonic(), snap)
                self._ws_building = False
                self._ws_gen += 1
                self._ws_cond.notify_all()

    def _ws_build_quietly(self):
        try:
            self._ws_build()
        except Exception:  # the previous snapshot stays; the next read starts another rebuild
            pass

    def serve_forever(self, poll_interval=0.5):
        """Refresh local source notifications while this dashboard service is running."""
        self._notification_stop.clear()
        def refresh():
            while not self._notification_stop.is_set():
                view = self.runtime
                if isinstance(view, runtime.RuntimeView):
                    try:
                        snapshot = self.telemetry.snapshot(view.monitor_settings())
                        view.notification_feed(telemetry.actionable_warnings(snapshot))
                    except Exception:
                        # A source failure must not terminate the dashboard service.
                        pass
                    try:
                        view.weekly_reality("scheduled")
                    except Exception:
                        # An optional local brief must not stop notification refresh or the server.
                        pass
                    try:
                        view.morning_brief("scheduled")  # D159: today's morning brief, once, when CJ turned it on
                    except Exception:
                        pass
                self._notification_stop.wait(30)
        self._notification_thread = threading.Thread(target=refresh, name="jarvis-notification-sync", daemon=True)
        self._notification_thread.start()
        try:
            return super().serve_forever(poll_interval=poll_interval)
        finally:
            self._notification_stop.set()
            self._notification_thread.join(timeout=5)
            self._notification_thread = None

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        socketserver.TCPServer.server_bind(self)  # skips HTTPServer's slow getfqdn()
        self.server_name, self.server_port = self.server_address[:2]


class Handler(BaseHTTPRequestHandler):
    ACTOR = "cj_gui"  # v1.1.40 (D166): who a request is from; the private (phone) handler says cj_phone
    server_version = "JarvisGuiAlpha"
    sys_version = ""

    def log_message(self, fmt, *args):
        print("%s %s" % (self.log_date_time_string(), fmt % args), flush=True)

    def _send(self, code, body, ctype, csp=CSP):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", getattr(self, 'referrer_policy', 'no-referrer'))
        self.send_header("Content-Security-Policy", csp)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False), "application/json; charset=utf-8")

    def _not_found(self):
        self._json(404, {"error": "not found"})

    def _host_ok(self):
        host = (self.headers.get("Host") or "").lower()
        port = self.server.server_port
        return host in ("127.0.0.1:%d" % port, "localhost:%d" % port)

    def _origin_ok(self):
        origin = self.headers.get("Origin")
        if origin is None:
            return True
        port = self.server.server_port
        return origin.lower() in ("http://127.0.0.1:%d" % port, "http://localhost:%d" % port)

    def _token_ok(self):
        sent = self.headers.get(TOKEN_HEADER)
        if not sent:
            return False
        return hmac.compare_digest(sent.encode("utf-8", "replace"), self.server.token.encode("ascii"))

    def do_GET(self):
        if not self._host_ok():  # DNS-rebinding guard
            return self._not_found()
        url = urlsplit(self.path)
        if url.path == "/api/system-monitor":
            if not self._origin_ok() or not self._token_ok():
                return self._json(403, {"error": "Reload the local Jarvis page to access the monitor."})
            if url.query:
                return self._not_found()
            try:
                config = self.server.runtime.monitor_settings() if self.server.runtime else telemetry.settings()
                data = self.server.telemetry.snapshot(config)
                data["activity"] = self.server.runtime.monitor_activity() if self.server.runtime else {"connected": False}
                data["health"] = self.server.runtime.monitor_health() if self.server.runtime else {"state": "unavailable", "components": []}
                data["warnings"] = telemetry.actionable_warnings(data, data["health"])
                return self._json(200, data)
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        from jarvis_engine import release_policy
        if not self.server.integration_preview and (url.path in release_policy.DEFERRED_ROUTES or
                (url.path == '/api/private-access' and not release_policy.PRIVATE_ACCESS)):
            return self._json(200, {'release_disabled':True,'connected':False,'error':release_policy.DEFERRED_MESSAGE})
        if url.path in STATIC_ROUTES:
            fname, ctype = STATIC_ROUTES[url.path]
            try:
                with open(STATIC_DIR / fname, "rb") as f:
                    data = f.read()
            except OSError:
                return self._not_found()
            if fname == "index.html":
                data = data.replace(TOKEN_PLACEHOLDER, self.server.token.encode("ascii"))
            if not self.server.integration_preview and fname == 'project-dispatch.js':
                # Exclude the integration entry points rather than offer buttons whose
                # only possible result in this candidate is a disabled dialog.
                data=b'window.JarvisProjectDispatch = null;\n'
            return self._send(200, data, ctype)
        if url.path == "/healthz":  # D37: the dashboard service's own loopback self-check (reads nothing)
            return self._json(200, {"ok": True})
        if url.path == "/api/open-terminal":
            return self._json(405, {"error": "Use POST to open PowerShell."})
        if url.path in ("/api/runtime/pause", "/api/runtime/resume", "/api/alerts/ack", "/api/alerts/settings",
                        "/api/approvals/decide", "/api/profile", "/api/local", "/api/brain", "/api/agents", "/api/control",
                        "/api/memory/decide",
                        "/api/skills/decide", "/api/training", "/api/about"):
            return self._json(405, {"error": "Use POST for that."})
        if url.path == "/api/approvals":
            return self._approvals()
        if url.path == "/api/skills":
            q = parse_qs(url.query, keep_blank_values=True)
            name = (q.get("name") or [None])[0]
            if set(q) - {"name"} or len(q.get("name", [""])) != 1 or (name is not None and not re.fullmatch(
                    r"[a-z0-9][a-z0-9-]{0,63}", name)):
                return self._not_found()
            return self._view_json(lambda v: v.skills(name), {"skills": [], "text": None})
        if url.path == "/api/memory":
            q = parse_qs(url.query, keep_blank_values=True)
            if set(q) - {"q"} or len(q.get("q", [""])) != 1 or len((q.get("q") or [""])[0]) > 200:
                return self._not_found()
            return self._view_json(lambda v: v.memory((q.get("q") or [""])[0]), {"staging": [], "results": []})
        if url.path == "/api/chat":  # D48: GET reads the chat (after an id); POST (token) sends, clears, confirms
            q = parse_qs(url.query, keep_blank_values=True)
            raw = (q.get("after") or ["0"])[0]
            if set(q) - {"after"} or len(q.get("after", [""])) != 1 or not raw.isdigit() or len(raw) > 12:
                return self._not_found()
            view = self.server.runtime
            return self._json(200, view.chat(int(raw)) if view is not None else {"connected": False, "messages": []})
        if url.path=='/api/private-access':return self._view_json(lambda v:v.private_access(),{})
        if url.path=='/api/voice':return self._view_json(lambda v:v.voice(),{})
        if url.path=='/api/connections':return self._view_json(lambda v:v.connections(),{})
        if url.path == '/api/gmail':return self._view_json(lambda v:v.gmail_connections(), {'connected':False,'accounts':[]})
        if url.path == '/api/command-palette':
            return self._view_json(lambda v:v.command_palette(), {"settings": {}, "connected": False})
        if url.path == '/api/notifications':
            view = self.server.runtime
            if view is None:
                return self._json(200, {"connected": False, "items": [], "unread": 0, "state": "unavailable"})
            try:
                snapshot = self.server.telemetry.snapshot(view.monitor_settings())
                return self._json(200, view.notification_feed(telemetry.actionable_warnings(snapshot)))
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"connected": False, "items": [], "unread": 0, "state": "error", "error": ex.message})
        if url.path == '/api/gmail/history':
            q = parse_qs(url.query, keep_blank_values=True)
            account_id = (q.get('account_id') or [''])[0]
            if set(q) != {'account_id'} or len(q['account_id']) != 1 or not re.fullmatch(r'[a-f0-9]{32}', account_id):
                return self._not_found()
            try: return self._json(200, self.server.runtime.gmail_history(account_id)) if self.server.runtime else self._json(409, {'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex: return self._json(ex.code, {'error':ex.message})
        if url.path == '/api/gmail/proposals':
            q = parse_qs(url.query, keep_blank_values=True)
            account_id = (q.get('account_id') or [''])[0]
            if set(q) != {'account_id'} or len(q['account_id']) != 1 or not re.fullmatch(r'[a-f0-9]{32}', account_id):
                return self._not_found()
            try: return self._json(200, self.server.runtime.gmail_proposals(account_id)) if self.server.runtime else self._json(409, {'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex: return self._json(ex.code, {'error':ex.message})
        if url.path == '/api/gmail/watch-rules':
            if url.query: return self._not_found()
            return self._view_json(lambda v: v.gmail_watch_rules(), {'rules': None})
        if url.path == '/api/gmail/scan':
            q=parse_qs(url.query,keep_blank_values=True);account_id=(q.get('account_id') or [''])[0];scan_id=(q.get('scan_id') or [''])[0]
            if set(q)-{'account_id','scan_id'} or len(q.get('account_id',[]))!=1 or len(q.get('scan_id',[]))>1:return self._not_found()
            scan_id=(q.get('scan_id') or [None])[0]
            try:return self._json(200,self.server.runtime.gmail_scan_status(account_id,scan_id)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if url.path == '/api/provider-credentials':return self._view_json(lambda v:v.provider_credentials(), {'credentials':[]})
        if url.path == '/api/providers':return self._view_json(lambda v:v.providers(), {'connected': False, 'providers': []})
        if url.path == '/api/memory/facts':  # v1.1.38 (F2): exact query keys only
            q = parse_qs(url.query, keep_blank_values=True)
            if set(q) - {'view', 'q'} or any(len(v) != 1 for v in q.values()) or len((q.get('q') or [''])[0]) > 200:
                return self._not_found()
            view = (q.get('view') or ['current'])[0]
            if view not in ('current', 'pending', 'history'):
                return self._not_found()
            return self._view_json(lambda v: v.memory_facts(None, view, (q.get('q') or [''])[0]), {'facts': [], 'pending_count': 0})
        if url.path == '/api/memory/facts/card':
            q = parse_qs(url.query, keep_blank_values=True)
            raw = (q.get('id') or [''])[0]
            if set(q) != {'id'} or len(q['id']) != 1 or not raw.isdigit() or len(raw) > 9:
                return self._not_found()
            return self._view_json(lambda v: v.memory_facts(None, card_id=int(raw)), {'card': None})
        if url.path == '/api/mcp':return self._view_json(lambda v:v.mcp(), {'connected': False, 'servers': [], 'tools': [], 'grants': [], 'calls': []})
        if url.path == '/api/send':return self._view_json(lambda v:v.send_cards(), {'connected': False, 'cards': []})
        if url.path=='/api/pilot':return self._view_json(lambda v:v.pilot(),{})
        if url.path=='/api/availability':
            return self._view_json(lambda v:v.availability(),{})
        if url.path=='/api/autonomy':return self._view_json(lambda v:v.autonomy(),{'connected':False})
        if url.path=='/api/freedoms':return self._view_json(lambda v:v.freedoms(),{'connected':False})  # v1.1.42 (D169)
        if url.path=='/api/projects/dispatch':
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)-{'project'} or len(q.get('project',['']))!=1:return self._not_found()
            view=self.server.runtime
            try:return self._json(200,view.project_dispatch(self.server.root,(q.get('project')or[None])[0],self.server.label_reader) if view else {'connected':False})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if url.path == "/api/workers/detail":
            q = parse_qs(url.query, keep_blank_values=True)
            node = (q.get("node") or [""])[0]
            if set(q) != {"node"} or len(q["node"]) != 1:
                return self._not_found()
            try:
                view = self.server.runtime
                return self._json(200, view.worker_detail(node) if view else {"connected": False})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if url.path == '/api/agents/export':
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)!={'name'} or len(q['name'])!=1 or not re.fullmatch(r'[a-z][a-z0-9-]{1,31}',q['name'][0]):
                return self._not_found()
            view=self.server.runtime
            if view is None or not view.connected: return self._json(409,{'error':'Engine not connected.'})
            from jarvis_engine import agent_management, agents
            try:
                with view._store().connect() as conn:
                    return self._json(200,agent_management.export(conn,view._agents_home(),q['name'][0]))
            except (agents.AgentRefused,OSError,ValueError):
                return self._json(409,{'error':'This archive is unavailable.'})
        if url.path == "/api/agents/detail":  # D48: read-only; one agent for its console
            q = parse_qs(url.query, keep_blank_values=True)
            name = (q.get("name") or [""])[0]
            # v1.1.32 (D146): plus at most one paging id (a whole number): the next older page of tasks or activity
            paging = set(q) - {"name"}
            if ("name" not in q or len(q["name"]) != 1 or not re.fullmatch(r"[a-z][a-z0-9-]{1,31}", name)
                    or len(paging) > 1 or not paging <= {"tasks_before", "activity_before"}
                    or any(len(q[k]) != 1 or not re.fullmatch(r"[0-9]{1,12}", q[k][0]) for k in paging)):
                return self._not_found()
            page = {k: int(q[k][0]) for k in paging}
            view = self.server.runtime
            return self._json(200, view.agent_detail(name, **page) if view is not None else {"connected": False})
        if url.path == "/api/agents/list":  # D44: read-only; CJ's agents, their results and versions
            view = self.server.runtime
            return self._json(200, view.agents() if view is not None else {"connected": False, "agents": []})
        if url.path == "/api/sphere/layout":  # D45: GET reads the saved layout; POST (token) changes it
            view = self.server.runtime
            return self._json(200, view.sphere_layout() if view is not None else {"connected": False, "positions": {},
                                                                                   "open": []})
        if url.path == "/api/brain/status":  # D38: read-only; the AI brain node and its Settings panel
            view = self.server.runtime
            return self._json(200, view.brain(self.server.key_present) if view is not None else {"connected": False})
        if url.path == "/api/calls":
            return self._view_json(lambda v: v.calls(), {"today": [], "all": [], "recent": []})
        if url.path == "/api/busy":  # v1.1.22 item 4 (D117): what runs now, with its Cancel, and the stopwatch
            return self._view_json(lambda v: v.busy_now(), {"model_calls": [], "tasks": [], "chat": None, "perf": {}})
        if url.path == "/api/doctor":
            return self._view_json(lambda v: v.doctor(), {"lines": [], "profiles": []})
        if url.path == "/api/useful-now":
            return self._view_json(lambda v: v.useful_now(), {"cards": [], "connected": False})
        if url.path == "/api/situation":
            return self._view_json(lambda v: v.situation(), {"connected": False, "state":"unavailable", "sources":{}})
        if url.path == "/api/weekly-reality":
            if url.query:return self._not_found()
            return self._view_json(lambda v:v.weekly_reality(),{"connected":False,"state":"unavailable","sources":{}})
        if url.path == "/api/calendar":
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)-{'start','end','timezone'} or any(len(v)!=1 for v in q.values()):return self._not_found()
            return self._view_json(lambda v:v.calendar_agenda((q.get('start')or[None])[0],(q.get('end')or[None])[0],(q.get('timezone')or[None])[0]),{"connected":False,"state":"unavailable","events":[]})
        if url.path == "/api/search":
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)-{'q','start','end'} or any(len(v)!=1 for v in q.values()): return self._not_found()
            return self._view_json(lambda v:v.universal_search((q.get('q')or[''])[0],start=(q.get('start')or[None])[0],end=(q.get('end')or[None])[0]),{"connected":False,"state":"unavailable","results":[]})
        if url.path == "/api/research":
            if url.query: return self._not_found()
            return self._view_json(lambda v: v.research_desk(), {"connected": False, "settings": {"state": "unavailable"}, "reports": [], "watchlists": []})
        if url.path == "/api/library":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.knowledge_library() if self.server.runtime else {"connected":False,"roots":[],"state":"unavailable"})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/file-inbox":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.file_inbox() if self.server.runtime else {"connected":False,"roots":[],"state":"unavailable"})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/automations":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.automation_action() if self.server.runtime else {"connected":False,"recipes":[],"state":"unavailable"})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/backup-center":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.backup_center() if self.server.runtime else {"connected":False,"state":"unavailable"})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/drive":
            if not url.query:return self._view_json(lambda v:v.drive_view(),{"state":"unavailable","connected":False,"accounts":[]})
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)!={"account_id"} or len(q["account_id"])!=1:return self._not_found()
            try:return self._json(200,self.server.runtime.drive_folders(q["account_id"][0])) if self.server.runtime else self._json(409,{"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/personal-tasks":
            q = parse_qs(url.query, keep_blank_values=True)
            view = (q.get("view") or ["all"])[0]
            if set(q) - {"view"} or len(q.get("view", [""])) != 1:
                return self._not_found()
            try:
                return self._json(200, self.server.runtime.personal_tasks(view=view) if self.server.runtime else {"tasks": [], "connected": False})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if url.path == "/api/capture":
            q = parse_qs(url.query, keep_blank_values=True)
            if set(q) - {"status"} or any(len(v) != 1 for v in q.values()): return self._not_found()
            try: return self._json(200, self.server.runtime.capture_items(status=(q.get("status") or [None])[0]) if self.server.runtime else {"connected":False,"state":"unavailable","items":[]})
            except runtime.RuntimeRefused as ex: return self._json(ex.code, {"error":ex.message})
        if url.path == "/api/commitments":
            q=parse_qs(url.query,keep_blank_values=True)
            if set(q)-{"view"} or any(len(v)!=1 for v in q.values()):return self._not_found()
            try:return self._json(200,self.server.runtime.commitments_view(view=(q.get("view") or ["all"])[0]) if self.server.runtime else {"connected":False,"state":"unavailable","items":[]})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/contacts":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.contacts_view() if self.server.runtime else {"connected":False,"state":"unavailable","items":[]})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/reply-drafts":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.reply_drafts_view() if self.server.runtime else {"connected":False,"state":"unavailable","fixtures":{},"drafts":[]})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/idea-path":
            if url.query:return self._not_found()
            try:return self._json(200,self.server.runtime.idea_execution_view() if self.server.runtime else {"connected":False,"state":"unavailable","items":[]})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if url.path == "/api/local-context":
            if url.query:
                return self._not_found()
            try:
                return self._json(200, self.server.runtime.local_context() if self.server.runtime else {"connected": False})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if url.path == "/api/local-context/results":
            q = parse_qs(url.query, keep_blank_values=True)
            source = (q.get("source") or [""])[0]
            if set(q) != {"source"} or len(q["source"]) != 1:
                return self._not_found()
            try:
                return self._json(200, self.server.runtime.local_context_result(source) if self.server.runtime else {"state":"unavailable","data":None})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if url.path in ("/api/approvals/sample", "/api/approvals/shot"):
            return self._approval_file(url.path, parse_qs(url.query, keep_blank_values=True))
        if url.path == "/api/runtime":
            return self._runtime_graph()
        if url.path == "/api/runtime/events":
            return self._runtime_events(parse_qs(url.query, keep_blank_values=True))
        if url.path == "/api/workspaces":  # v1.1.32 (D146): served from the background-refreshed snapshot
            q = parse_qs(url.query, keep_blank_values=True)
            return self._json(200, self.server.workspaces_snapshot(fresh=q.get("fresh") == ["1"]))
        if url.path == "/api/file":
            return self._file(parse_qs(url.query, keep_blank_values=True))
        return self._not_found()

    def _file(self, q):
        pid = (q.get("project") or [""])[0]
        kind = (q.get("doc") or [""])[0]
        if len(q.get("project", [])) != 1 or len(q.get("doc", [])) != 1 or kind not in DOC_KINDS:
            return self._not_found()
        if set(q) - {"project", "doc", "name"} or len(q.get("name", [None])) != 1:
            return self._not_found()
        name = q["name"][0] if "name" in q else None
        label = collect.label_check(self.server.root, self.server.label_reader)
        if not label["ok"]:
            return self._json(404, {"error": "drive label check failed; nothing read"})
        try:
            folder, name = doc_location(self.server.root, pid, kind, name)
            text = guard.read_text(self.server.root, pid, folder, name)  # re-checked after opening
        except (NotAllowed, OSError, ValueError):
            return self._not_found()
        rel = folder + "/" + name if folder else name
        copy = collect.copy_state(Path(self.server.root) / pid, rel, text)  # audit S1: label a working copy
        return self._json(200, {"project": pid, "doc": kind, "name": rel, "text": text,
                                "copy": copy, "copy_note": plain.copy_note(copy)})

    stepped_up = False  # v1.1.41: kept for compatibility = (step_up is not None)
    step_up = None  # v1.1.42 (D170): None, "fresh" (the password on THIS request) or "window" (the 10-minute window)

    def _admit_body(self, path, body):
        """The PC (loopback, per-start token) admits every parsed body unchanged. The phone handler overrides this."""
        return True, body

    def do_POST(self):
        self.stepped_up = False
        self.step_up = None
        try:
            length = int(self.headers.get("Content-Length") or "0")
        except ValueError:
            length = -1
        # Read a small body before any refusal: closing with unread data makes Windows reset the
        # connection, and the page would see a network error instead of the reason.
        raw = self.rfile.read(length) if 0 < length <= MAX_DRAIN_BYTES else b""
        if length > MAX_DRAIN_BYTES or length < 0:
            self.close_connection = True
        path = urlsplit(self.path).path
        if path not in POST_ROUTES:
            return self._not_found()
        if not self._host_ok():
            return self._json(403, {"error": "This request didn't come from this computer's Jarvis page."})
        if not self._origin_ok():
            return self._json(403, {"error": "This request came from another web page, so it was refused."})
        if not self._token_ok():
            return self._json(403, {"error": "This page is out of date. Reload it and try again."})
        from jarvis_engine import permissions  # F0 (D107): every dashboard action passes the one layer
        if not permissions.check(None, "gui", "route:" + path, actor="cj_gui"):
            return self._json(403, {"error": "That action is not allowed by Jarvis's permission settings."})
        from jarvis_engine import release_policy
        if not self.server.integration_preview and (path in release_policy.DEFERRED_ROUTES or
                (path == '/api/private-access' and not release_policy.PRIVATE_ACCESS)):
            return self._json(409, {'release_disabled':True,'error':release_policy.DEFERRED_MESSAGE})
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            return self._json(415, {"error": "The request wasn't JSON."})
        if length <= 0 or length > ROUTE_MAX_BYTES.get(path, MAX_POST_BYTES):
            return self._json(400, {"error": "The request was empty or too large."})
        if length>MAX_DRAIN_BYTES:
            # Large local imports are read only AFTER Host, Origin, token and route-size checks.
            self.connection.settimeout(5.0)
            try:raw=self.rfile.read(length)
            except OSError:return self._json(400,{'error':'The local import did not arrive in time.'})
        # Private sessions/configuration may be revoked while either body branch waits.
        # Recheck all routing authority after the final read and before any mutation.
        if not self._host_ok() or not self._origin_ok() or not self._token_ok():
            return self._json(403,{'error':'Authorization changed while the request arrived. Reload and sign in again.'})
        try:
            body = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError):
            return self._json(400, {"error": "The request wasn't valid JSON."})
        ok, body = self._admit_body(path, body)  # v1.1.41 (D168): the phone's per-request rules; the PC admits as is
        if not ok:
            return None
        if path == "/api/system-monitor/settings":
            if self.server.runtime is None:
                return self._json(409, {"error": "Engine not connected; settings were not saved."})
            try:
                return self._json(200, {"settings": self.server.runtime.monitor_settings(body)})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if path == "/api/command-palette":
            try: return self._json(200, self.server.runtime.command_palette(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex: return self._json(ex.code, {"error":ex.message})
        if path == "/api/personal-tasks":
            try:
                return self._json(200, self.server.runtime.personal_tasks(body) if self.server.runtime else {"error": "Engine not connected."})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if path == "/api/capture":
            try: return self._json(200, self.server.runtime.capture_items(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex: return self._json(ex.code, {"error":ex.message})
        if path == "/api/commitments":
            try:return self._json(200,self.server.runtime.commitments_view(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if path == "/api/contacts":
            try:return self._json(200,self.server.runtime.contacts_view(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if path == "/api/reply-drafts":
            try:return self._json(200,self.server.runtime.reply_drafts_view(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if path == "/api/idea-path":
            try:return self._json(200,self.server.runtime.idea_execution_view(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if path == "/api/weekly-reality":
            try:return self._json(200,self.server.runtime.weekly_reality(body.get("action"),body.get("values")) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{"error":ex.message})
        if path == "/api/local-context":
            try:
                return self._json(200, self.server.runtime.local_context(body) if self.server.runtime else {"error":"Engine not connected."})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if path=='/api/private-access':
            try:return self._json(200,self.server.runtime.private_access(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/voice':
            try:return self._json(200,self.server.runtime.voice(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/connections':
            try:return self._json(200,self.server.runtime.connections(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/gmail':
            try:return self._json(200,self.server.runtime.gmail_action(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/calendar':
            try:return self._json(200,self.server.runtime.calendar_action(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/search':
            try:return self._json(200,self.server.runtime.universal_search(body=body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/research':
            try:return self._json(200,self.server.runtime.research_desk(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/library':
            try:return self._json(200,self.server.runtime.knowledge_library(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/file-inbox':
            try:return self._json(200,self.server.runtime.file_inbox(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/automations':
            try:return self._json(200,self.server.runtime.automation_action(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/backup-center':
            try:return self._json(200,self.server.runtime.backup_center(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/drive':
            try:return self._json(200,self.server.runtime.drive_select(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/notifications':
            try:return self._json(200,self.server.runtime.notification_action(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/provider-credentials':
            try:return self._json(200,self.server.runtime.provider_credentials(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/providers':
            try:return self._json(200,self.server.runtime.providers(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/mcp':  # v1.1.37 (D154): CJ's own click on the MCP servers page
            try:return self._json(200,self.server.runtime.mcp(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/memory/facts':  # v1.1.38 (F2): CJ's own click on the Memory facts page
            try:return self._json(200,self.server.runtime.memory_facts(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == '/api/send':  # v1.1.20 s3 item 6: CJ's own click on this PC sends one previewed card
            try:return self._json(200,self.server.runtime.send_cards(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/pilot':
            try:return self._json(200,self.server.runtime.pilot(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path in ('/api/memory/write','/api/skills/create'):
            if self.server.runtime is None:return self._json(409,{'error':'Engine not connected.'})
            try:return self._json(200,self.server.runtime.memory_write(body) if path=='/api/memory/write' else self.server.runtime.skill_create(body))
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/autonomy':  # v1.1.40 (D166): CJ's area switches; the phone may only turn areas off
            try:return self._json(200,self.server.runtime.autonomy(body,self.ACTOR,step_up=self.step_up)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/freedoms':  # v1.1.42 (D169): switches, trusted list, Undo; the phone raises only with the password
            # D170: switch ON and trusted-list ADD take only a FRESH password (step_up "fresh"); the 10-minute window never
            # admits /api/freedoms (phone_policy.WINDOW_ACTIONS has no entry), and freedoms._who refuses "window" anyway
            try:return self._json(200,self.server.runtime.freedoms(body,self.ACTOR,step_up=self.step_up)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path=='/api/availability':
            try:return self._json(200,self.server.runtime.availability(body)) if self.server.runtime else self._json(409,{'error':'Engine not connected.'})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path.startswith("/api/alerts/"):
            return self._alerts_control(path, body)
        if path == "/api/approvals/decide":
            return self._approvals_decide(body)
        if path == "/api/profile":
            return self._profile(body)
        if path == "/api/local":
            return self._local(body)
        if path == "/api/brain":
            return self._brain(body)
        if path == "/api/sphere/layout":
            return self._sphere_layout(body)
        if path == "/api/control":
            return self._control_request(body)
        if path == "/api/chat":
            return self._chat(body)
        if path=='/api/projects/dispatch':
            if not isinstance(body,dict):return self._json(400,{'error':'Request must be an object.'})
            view=self.server.runtime
            if view is None:return self._json(409,{'error':'Engine not connected.'})
            try:return self._json(200,{'ok':True,'state':view.project_dispatch_action(self.server.root,body,self.server.label_reader)})
            except runtime.RuntimeRefused as ex:return self._json(ex.code,{'error':ex.message})
        if path == "/api/workers":
            if not isinstance(body, dict):
                return self._json(400, {"error": "The request wasn't understood."})
            view = self.server.runtime
            if view is None:
                return self._json(409, {"error": "Jarvis's engine isn't connected."})
            try:
                return self._json(200, {"ok": True, "state": view.worker_action(body)})
            except runtime.RuntimeRefused as ex:
                return self._json(ex.code, {"error": ex.message})
        if path == "/api/agents":
            return self._agents(body)
        if path == "/api/memory/decide":
            return self._memory_decide(body)
        if path == "/api/skills/decide":
            return self._skills_decide(body)
        if path == "/api/training":
            return self._training(body)
        if path == "/api/about":
            return self._about(body)
        if path != "/api/open-terminal":
            return self._runtime_control(path, body)
        pid = body.get("project_id") if isinstance(body, dict) else None
        label = collect.label_check(self.server.root, self.server.label_reader)
        if not label["ok"]:  # checked before the project list is even read
            return self._json(409, {"error": "Drive %s isn't the AITOOLS drive, so nothing was opened." % label["drive"]})
        if not isinstance(pid, str) or not known_project(self.server.root, pid):
            return self._json(404, {"error": "There's no project by that name."})
        try:
            name = self.server.launcher.open(self.server.root, pid)
        except terminal.LaunchRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "project": pid, "launcher": name,
                                "message": "PowerShell opened for %s" % pid})

    # ---------------------------------------------------------------- runtime (Step 3)
    def _runtime_graph(self):
        view = self.server.runtime
        if view is None:
            return self._json(200, {"connected": False, "reason": "The Jarvis runtime view is not available.",
                                    "nodes": [], "edges": [], "last_event_id": 0})
        label = collect.label_check(self.server.root, self.server.label_reader)
        try:
            projects = collect.discover_projects(self.server.root) if label["ok"] else []
        except OSError:
            projects = []
        try:
            return self._json(200, view.graph(projects))
        except Exception as ex:  # an unusable data root or DB: say so, never guess
            return self._json(200, {"connected": False, "reason": "Jarvis's data could not be read (%s)."
                                    % type(ex).__name__, "nodes": [], "edges": [], "last_event_id": 0})

    def _runtime_events(self, q):
        view = self.server.runtime
        raw = (q.get("after") or ["-1"])[0]
        if set(q) - {"after"} or len(q.get("after", [""])) != 1 or not raw.lstrip("-").isdigit():
            return self._not_found()
        if view is None:
            return self._json(200, {"connected": False, "last_id": 0, "events": []})
        try:
            return self._json(200, view.events(int(raw)))
        except Exception as ex:
            return self._json(200, {"connected": False, "last_id": 0, "events": [], "reason": type(ex).__name__})

    def _runtime_control(self, path, body):
        view = self.server.runtime
        target = body.get("target") if isinstance(body, dict) else None
        if not isinstance(target, str) or not target or len(target) > 64:
            return self._json(400, {"error": "The request didn't say what to pause or resume."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        action = "pause" if path.endswith("/pause") else "resume"
        if self.ACTOR != "cj_gui" and action == "resume" and self.step_up != "fresh":  # v1.1.41/D170: a fresh password
            return self._json(403, {"error": "To start Jarvis again from the phone, enter your Jarvis password.",
                                    "step_up_required": True, "fresh": True})
        try:
            st = view.pause(target) if action == "pause" else view.resume(target)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        what = "everything" if target == "all" else target
        msg = ("Paused %s. Jarvis stops it within a second, and nothing restarts until you resume." if action == "pause"
               else "Resumed %s. Jarvis starts what this covers within a second.") % what
        return self._json(200, {"ok": True, "action": action, "target": target, "state": st, "message": msg})

    def _alerts_control(self, path, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            if path.endswith("/ack"):
                st = view.ack(body.get("id"))
                msg = "Acknowledged alert %d. Jarvis stops repeating it." % st["id"]
            else:
                st = view.set_setting(body.get("name"), body.get("on"))
                msg = "%s is now %s." % ({"quiet_hours": "Quiet hours", "live_production": "Live-production mode"}[st["name"]],
                                         "on" if st["on"] else "off")
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": msg})

    # ---------------------------------------------------------------- D33: read-only views and settings
    def _view_json(self, fn, empty):
        view = self.server.runtime
        if view is None:
            return self._json(200, dict(empty, connected=False, reason="The Jarvis runtime view is not available."))
        try:
            return self._json(200, fn(view))
        except Exception as ex:  # an unusable data root or DB: say so, never guess
            return self._json(200, dict(empty, connected=False,
                                        reason="Jarvis's data could not be read (%s)." % type(ex).__name__))

    def _about(self, body):
        """D33 part 7: CJ confirms or edits one project's drafted About line (JARVIS-ENGINE's own file)."""
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        pid, action = body.get("project"), body.get("action")
        if not isinstance(pid, str) or not known_project(self.server.root, pid):
            return self._json(404, {"error": "There's no project by that name."})
        try:
            about.save(pid, action, body.get("text"), path=self.server.about_path)
        except about.AboutRefused as ex:
            return self._json(409 if ex.code in ("not_writable", "unknown_project", "unreadable") else 400, {"error": {
                "not_writable": "Descriptions can be confirmed only from the development dashboard, never from a "
                                "deployed Jarvis.",
                "unknown_project": "That project has no drafted description to confirm.",
                "unreadable": "The descriptions file could not be read, so nothing was changed.",
                "bad_text": "The description must be 1-400 characters of plain text.",
                "bad_action": "The request didn't say confirm or edit."}.get(ex.code, "That isn't allowed.")})
        if self.server.runtime is not None:
            try:
                self.server.runtime.log_about(pid, action)
            except Exception:
                pass  # the file change itself carries who and when
        return self._json(200, {"ok": True, "message": "The description of %s is %s." % (
            pid, "confirmed" if action == "confirm" else "saved and confirmed")})

    def _training(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.set_training(body.get("node"), body.get("on"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Training for %s is now %s." % (
            st["node"], "on" if st["on"] else "off")})

    def _skills_decide(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.skills_decide(body.get("name"), body.get("action"), body.get("sha256"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Skill %s is now %s. Jarvis never runs skill "
                                                                    "files." % (st["name"], st["state"])})

    def _memory_decide(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.memory_decide(body.get("id"), body.get("decision"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Item %d %s." % (
            st["id"], "is now in Jarvis's memory" if st["state"] == "merged" else "was rejected")})

    def _local(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.set_local(body.get("on"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Local AI is now switched %s." % (
            "on" if st["on"] else "off")})

    def _agents(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.agent_action(body)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Saved."})

    def _chat(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        # v1.1.42 (D169): where CJ's message came from, from THIS handler only (never the body): the PC, the phone, or the
        # phone with the password checked on this very request. Unknown handlers store nothing (the card always stays).
        # v1.1.42 (D170, plan audit r1 M2): 'phone_verified' = a FRESH password on this very request; the 10-minute
        # window never counts.
        origin = {"cj_gui": "pc", "cj_phone": "phone_verified" if self.step_up == "fresh" else "phone"}.get(self.ACTOR)
        try:
            st = view.chat_action(body, origin=origin)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": st["message"]})

    def _control_request(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.control_request(body)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": st["message"]})

    def _sphere_layout(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.set_sphere_layout(body)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "The layout was saved."})

    def _brain(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.set_brain(body)
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "The AI brain setting was changed."})

    def _profile(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.set_profile(body.get("name"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        return self._json(200, {"ok": True, "state": st, "message": "Switched to the \"%s\" profile. Jarvis applies it "
                                "within a second." % st["name"]})

    # ---------------------------------------------------------------- approvals (Step 5)
    def _approvals(self):
        view = self.server.runtime
        if view is None:
            return self._json(200, {"connected": False, "reason": "The Jarvis runtime view is not available.", "items": []})
        try:
            return self._json(200, view.approvals())
        except Exception as ex:
            return self._json(200, {"connected": False, "items": [],
                                    "reason": "Jarvis's data could not be read (%s)." % type(ex).__name__})

    def _approval_file(self, path, q):
        view = self.server.runtime
        allowed = {"id", "n"} if path.endswith("/shot") else {"id"}
        raw_id, raw_n = (q.get("id") or [""])[0], (q.get("n") or ["0"])[0]
        if (set(q) - allowed or len(q.get("id", [])) != 1 or len(q.get("n", ["0"])) != 1 or not raw_id.isdigit()
                or not raw_n.isdigit() or len(raw_id) > 9 or len(raw_n) > 2 or view is None):
            return self._not_found()
        try:
            got = view.approval_file(int(raw_id), "page" if path.endswith("/sample") else "shot", int(raw_n))
        except Exception:
            got = None
        if got is None:
            return self._not_found()
        data, ctype = got
        return self._send(200, data, ctype, csp=SAMPLE_CSP if ctype.startswith("text/html") else CSP)

    def _approvals_decide(self, body):
        view = self.server.runtime
        if not isinstance(body, dict):
            return self._json(400, {"error": "The request wasn't understood."})
        if view is None:
            return self._json(409, {"error": "Jarvis's engine isn't connected to this page, so nothing was changed."})
        try:
            st = view.decide(body.get("id"), body.get("decision"), body.get("sha256"))
        except runtime.RuntimeRefused as ex:
            return self._json(ex.code, {"error": ex.message})
        msg = ("Approved item %d. Nothing was sent: it is only marked approved for you to send yourself later."
               if st["state"] == "approved" else "Rejected item %d.") % st["id"]
        return self._json(200, {"ok": True, "state": st, "message": msg})

    def do_HEAD(self):
        self._not_found()

    def _reject(self):
        self._not_found()

    do_PUT = do_DELETE = do_PATCH = do_OPTIONS = _reject


def known_project(root, pid):
    """True if pid is a project ID from the server-built list."""
    try:
        resolve_project(root, pid)
        return True
    except (NotAllowed, OSError):
        return False
