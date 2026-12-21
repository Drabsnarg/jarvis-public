"""v1.1.20 Checkpoint B: a DEV instance of Jarvis on a stable SCRATCH data root, for the live Gmail runs.

Never C:\\Jarvis, never the live database, never ports 8765/8766/8888/9443/11434. The installed Jarvis keeps
running untouched. What runs here, in one process:
- the dashboard (jarvis_gui.GuiServer) on 127.0.0.1:<port>, wired to the scratch home (RuntimeView);
- a minimal core tick: agent_work (CJ's "Run now" tasks) and chat (chat answers / template cards) only.
  No supervisor, no scheduler, no backup, no alert channels, no project dispatcher, no services started.
The Gmail connector is the production one (production.gmail_access); its tokens go to Windows Credential
Manager under Jarvis/gmail/<random account id>/..., so they cannot collide with the installed Jarvis.
The local model is qwen3:8b (D101). Stop: Ctrl+C, or create <scratch>\\STOP.

  python -B 30_SCRIPTS/v1120_checkpoint_b_dev.py --scratch C:/Users/cdreh/_investigations/V1120_CPB/scratch --port 8791
"""
import argparse
import json
import os
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "20_SRC"))
from jarvis_engine import actionlog, agent_work, chat, config, dataroot, db, local, pause, production  # noqa: E402
from jarvis_gui import runtime  # noqa: E402
from jarvis_gui.server import GuiServer  # noqa: E402

RESERVED = {8765, 8766, 8888, 9443, 11434}


class NoKeys:
    """No cloud API keys: every agent here runs on the local model."""
    def read(self, target):
        return None

    def present(self, provider_id):
        return False


class ScratchRuntimeKeys:
    """v1.1.20 s3: keys ONLY for the runtime providers CJ saved in THIS scratch DB's registry (AI providers
    form, e.g. Groq), read from Credential Manager under Jarvis/provider/<that random id>. Every other id
    (the static config providers such as groq/claude, which the installed Jarvis may hold keys for) answers
    "no key", so the dev instance can never pick up the installed Jarvis's keys. Keys are never printed."""
    def __init__(self, store):
        from jarvis_engine import keystore
        self.store, self.inner = store, keystore.KeyStore()

    def _allowed(self, provider_id):
        from jarvis_engine import brain_providers
        try:
            with self.store.connect() as conn:
                return provider_id in {r["id"] for r in brain_providers.registry(conn)}
        except Exception:
            return False

    def present(self, provider_id):
        return self._allowed(provider_id) and self.inner.present(provider_id)

    def read(self, provider_id):
        return self.inner.read(provider_id) if self._allowed(provider_id) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scratch", required=True)
    ap.add_argument("--port", type=int, default=8791)
    ap.add_argument("--root", default=r"T:\010_AITOOLS")
    ap.add_argument("--agents-cap", type=int, default=0,
                    help="dev only: the agents lane's daily cloud cap (shipped 0); a runtime provider such as "
                         "Groq also needs its own daily budget, set in the AI providers form")
    a = ap.parse_args()
    if a.port in RESERVED or not 1024 < a.port < 65535:
        sys.exit("refused: port %d is reserved" % a.port)
    base = os.path.abspath(a.scratch)
    if base.lower().startswith(dataroot.ALLOWED_BASE.lower()) or base[:2].upper() == "T:":
        sys.exit("refused: the scratch root must be off C:\\Jarvis and off T:")
    os.makedirs(base, exist_ok=True)
    home = os.path.join(base, "home")
    stopfile = os.path.join(base, "STOP")
    if os.path.exists(stopfile):
        os.remove(stopfile)
    resolver = dataroot.WindowsVolumes()  # the real volume answers; scratch is on C:, never AITOOLS
    raw = json.loads((REPO / "20_SRC" / "jarvis_engine" / "default_config.json").read_text(encoding="utf-8"))
    raw["providers"]["ollama"].update(model="qwen3:8b", timeout_s=300)
    if not 0 <= a.agents_cap <= 1000:
        sys.exit("refused: --agents-cap must be 0..1000 (Groq free tier is about 1000 requests/day)")
    raw["lanes"]["agents"]["cap_per_day"] = a.agents_cap
    cfg = config.load(raw)
    store = db.Store(home, base, resolver)
    conn = store.open()
    log = actionlog.ActionLog(conn, ["jarvis"])
    local.switch(conn, log, True, "cj_cli")  # the local AI switch on (the plan's precondition)
    core = SimpleNamespace(
        home=home, allowed_base=base, resolver=resolver, cfg=cfg, store=store, conn=conn, wall=time.time,
        tree=SimpleNamespace(nodes=lambda: ["jarvis"]),
        log=lambda *args, **kw: log.write(*args, **kw),
        models_engine=production.real_engine(cfg, store, pause.PauseSwitch(store), ScratchRuntimeKeys(store)),
        agent_fetch=None, label_of=None,
        gmail=production.gmail_access(home, base, resolver),
        agent_worker=None, chat_worker=None, agent_active_task=None)
    agent_work.setup(core)
    chat.setup(core)
    view = runtime.RuntimeView(home, base, resolver, cfg=cfg)
    server = GuiServer(a.port, a.root, runtime_view=view)
    print("DEV Jarvis (Checkpoint B) on http://127.0.0.1:%d/  home=%s  pid=%d" % (server.server_port, home, os.getpid()),
          flush=True)
    t = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": 0.5}, daemon=True)
    t.start()
    try:
        while not os.path.exists(stopfile):
            try:
                agent_work.apply(core)
                chat.apply(core)
            except Exception as ex:  # keep the dev tick alive; type only, never text that may carry mail
                print("tick error: %s" % type(ex).__name__, flush=True)
            time.sleep(1.0)
    except KeyboardInterrupt:
        pass
    print("Stopping.", flush=True)
    server.shutdown()
    server.server_close()
    for w in (core.agent_worker, core.chat_worker):
        stop = getattr(w, "stop", None)
        if stop:
            try:
                stop()
            except Exception:
                pass
    view.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
