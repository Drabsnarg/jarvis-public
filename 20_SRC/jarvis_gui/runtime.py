"""The GUI's view of the Jarvis runtime (D23 network view, O3 GUI controls; STEP3_DESIGN section 8).

Everything here is read from real state only: the committed registry, the engine config, the
supervision tree, the guarded DB (runtime status, schedule, action log, held items, alerts, call
log) and the watcher's own summary in the data root. The project list comes from the GUI's own
read-only discovery. Nothing is invented: a node exists only if one of those sources has it, and an
event is only ever an action-log row.

The GUI never starts or stops anything itself. pause()/resume() write CJ's durable request (actor
"cj_gui") through jarvis_engine.control, exactly as the CLI does; the running core acts on it.
Step 4 adds, read the same way: the alerts (open and recently acknowledged, in the templates' plain
words), the health tile, the suggested-fix tasks for the Needs-you inbox, the quiet-hours and
live-production settings and one plain sentence per node (digest.node_summary). ack() and
set_setting() write CJ's acknowledgement or setting (actor "cj_gui"), logged; nothing is sent from
the GUI.
Without JARVIS_HOME the view is "not connected": the tree is still shown from the registry, every
state says so, and the controls are refused with that reason.
Step 5 (STEP5_DESIGN section 8) adds the approval queue: approvals() gives one plain card per item
(the business, why its site was flagged, the draft, the review hash), approval_file() hands back a
sample page or screenshot only after its listed SHA-256 is checked again, and decide() records CJ's
approve or reject (actor "cj_gui", logged). Approving starts nothing and sends nothing. The team's
nodes get their real numbers in the Use tab, and the Needs-you inbox the count waiting for review.
"""
import datetime as dt
import hashlib
import base64
import json
import os
import re
import secrets
import sqlite3
import threading
import time
from pathlib import Path

from jarvis_engine import (actionlog, agents, alerts, approval_queue as aq, brain, config, control, core, caps, dataroot, db,
                           digest, heartbeat, local, personal_tasks as personal_task_store, profiles, registry, release, report, selfcheck, tasks, team, trace,
                           tree, worker_config)

WATCHER = "aitools-watcher"


_span = selfcheck.span  # D37: the tile's rules live in selfcheck so the tray (CLI tray-status) uses the same
health_status = selfcheck.health_tile


AITOOLS = "aitools"
MAX_SUMMARY_BYTES = 1024 * 1024
# v1.1.32 (D146): the agent page's history pages (newest first; older ones on demand)
AGENT_TASKS_PAGE = 20
AGENT_ACTIVITY_PAGE = 60
# v1.1.32 (D146): the Situation view's Gmail brief (a live Gmail read, 2.3-4.3 s) is reused for this long, then
# answered as it was while one background refresh runs. Each item keeps the time it was fetched (fetched_at).
BRIEF_FRESH_S = 120.0
MODEL_COST_NOTE = "$0 (model calls are switched off)"
NOT_CONNECTED = ("Jarvis's engine isn't connected to this page: JARVIS_HOME is not set. "
                 "The tree below comes from the committed registry; the engine's first real run waits for Step 4.")



HEARTBEAT_TEXT = {"sent_ok": "The outside watchdog was told all is well.",
                  "sent_paused": "The outside watchdog was told Jarvis is paused.",
                  "withheld": "The outside watchdog was not told anything, so it will warn you.",
                  "certificate_error": "The watchdog's certificate could not be checked against this PC's trusted "
                                       "roots, so it was not told anything. Run check-tls.ps1 to see why.",  # A107-02b
                  "auth_error": "The watchdog refused Jarvis's check-in.",
                  None: "No watchdog heartbeat yet."}


def heartbeat_text(code):
    """The health tile's plain line for the last heartbeat's code."""
    return HEARTBEAT_TEXT.get(code, "The watchdog could not be reached.")

COPY_SCRIPTS = ("restore-jarvis.ps1", "install-jarvis.ps1", "deploy-jarvis.ps1", "rollback-jarvis.ps1", "check-ai.ps1")


def script_commands(root=None):
    """Use scripts shipped with this running checkout/release, including bootstrap source.
    Never guess a drive or an unrelated checkout; missing/redirected files give no commands.
    """
    root = Path(root) if root is not None else Path(__file__).absolute().parents[2]
    folder = root / "30_SCRIPTS"
    try:
        for path in (folder,) + tuple(folder / name for name in COPY_SCRIPTS):
            if path.resolve(strict=True) != path.absolute() or path.is_symlink():
                raise OSError("redirected")
        if not folder.is_dir() or not all((folder / name).is_file() for name in COPY_SCRIPTS):
            raise OSError("missing")
    except (OSError, RuntimeError):
        return {"folder": None, "commands": {}, "reason": "The scripts are missing from this Jarvis copy. Open a complete Jarvis checkout to use them."}
    return {"folder": str(folder), "commands": {
        name: "powershell -ExecutionPolicy Bypass -File '" + str(folder / name).replace("'", "''") + "'"
        for name in COPY_SCRIPTS}, "reason": None}


class RuntimeRefused(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def _iso(epoch):
    return dt.datetime.fromtimestamp(epoch).astimezone().isoformat(timespec="seconds") if epoch else None


class RuntimeView:
    def __init__(self, home=None, allowed_base=dataroot.ALLOWED_BASE, resolver=None, reg=None, cfg=None):
        self.home, self.allowed_base, self.resolver = home or None, allowed_base, resolver
        self.cfg = cfg if cfg is not None else config.load()
        self.reg = reg if reg is not None else registry.load(agents=tuple(self.cfg.agents),
                                                             job_functions=tuple(core.JOB_FUNCTIONS))
        self.tree = tree.Tree(self.cfg, self.reg)
        self._gmail_scan_lock=threading.RLock()
        self._gmail_scan_jobs={}
        self._calendar_provider=None
        self._calendar_service=None
        self._drive_provider=None
        self._drive_service=None
        self._backup_verifications={}
        self._brief_lock = threading.Lock()  # v1.1.32 (D146): the cached Gmail brief
        self._brief = None  # (time.monotonic() when fetched, brief)
        self._brief_refreshing = False

    @property
    def connected(self):
        return bool(self.home)

    def _store(self):
        return db.Store(self.home, self.allowed_base, self.resolver)

    # ------------------------------------------------------------ reads
    def watcher_summary(self):
        """The watcher's latest.json from the data root, read through the guard, or None."""
        from jarvis_engine import watcher_state
        return watcher_state.summary(self.home, self.allowed_base, self.resolver,
                                     enabled=WATCHER in self.reg.entries)

    def events(self, after, limit=200):
        if not self.connected:
            return {"connected": False, "last_id": 0, "events": []}
        with self._store().connect() as conn:
            last = actionlog.last_id(conn)
            rows = [] if after < 0 else actionlog.rows(conn, after=after, limit=limit)
        for r in rows:
            r["edge"] = self.edge_for(r)
        return {"connected": True, "last_id": last, "events": rows}

    def edge_for(self, row):
        """Which edge a real action-log row lights: the node's own edge from its parent; the
        watcher's watch and run rows light its WATCH edge to AITOOLS; rows on Jarvis itself none."""
        node = row["node"]
        if node == WATCHER and row["kind"] in ("watch", "run"):
            return [WATCHER, AITOOLS]
        if node in self.reg.entries or (node in self.cfg.agents and self.cfg.agents[node].parent):
            return [self.tree.parent(node), node]
        return None

    # ------------------------------------------------------------ the graph
    def graph(self, projects=()):
        """Nodes and edges with their Use / Supervise / Stats tabs."""
        ov, stats, recent, calls, watch_rows, step4 = None, {}, {}, None, [], self._step4(None)
        team_st = None
        call_stats = []
        local_on = False
        brain_st = None
        user_agents = []
        agent_links = []
        train = {}
        summary = self.watcher_summary()
        if self.connected:
            with self._store().connect() as conn:
                ov = control.overview(conn, self.reg, self.tree)
                step4 = self._step4(conn, summary)
                for name in list(self.reg.entries) + ["jarvis"]:
                    stats[name] = actionlog.stats(conn, name)
                    recent[name] = actionlog.recent(conn, name, 5)
                calls = trace.summary(conn)
                call_stats = trace.stats(conn)
                watch_rows = [r for r in actionlog.recent(conn, WATCHER, 200) if r["kind"] == "watch"]
                last_id = actionlog.last_id(conn)
                team_st = team.status(conn)
                local_on = local.on(conn)
                brain_st = brain.status(self.cfg, conn, local_on, lambda pid: False)  # D38 (key presence not read here)
                try:
                    user_agents = agents.listing(conn, self._agents_home())
                    from jarvis_engine import agent_management
                    agent_links = agent_management.links(conn)
                    for ua in user_agents:
                        ua['lifecycle']=agent_management.lifecycle(conn,ua['name'])
                except (dataroot.DataRootRefused, OSError):
                    user_agents = []
                from jarvis_engine import training as tr_mod
                train = {n: tr_mod.state(conn, n) for n in tr_mod.nodes(self.reg, self.cfg)}
        else:
            last_id = 0
        nodes, edges = [], []

        def add(node, parent=None, edge="control"):
            nodes.append(node)
            if parent:
                edges.append({"from": parent, "to": node["id"], "kind": edge})

        engine = ov["engine"] if ov else "unknown"
        core_info = ov["core"] if ov else {"alive": False, "last_tick": None, "age_s": None}
        root = self.cfg.root_agent
        add({"id": root, "label": "Jarvis", "kind": "root",
             "state": ("paused" if engine != "running" else "running") if core_info["alive"] else "not running",
             "tabs": {"use": {"what": "Jarvis, the brain: it starts, watches and restarts every service and job below "
                                      "it, and keeps a record of everything it does."},
                      "supervise": {"engine": engine, "core_running": core_info["alive"],
                                    "training": self._train_tab(train.get(root)),
                                    "last_tick": core_info["last_tick"], "held": ov["held_total"] if ov else 0,
                                    "alerts_waiting": ov["alerts_waiting"] if ov else 0, "controls": "all"},
                      "stats": self._stats(stats.get(root), recent.get(root))}})
        for aid, a in self.cfg.agents.items():
            if aid == root:
                continue
            lim = self.tree.effective(aid)
            add({"id": aid, "label": aid, "kind": "agent", "state": "configured",
                 "tabs": {"use": {"what": "An agent from the engine settings."},
                          "supervise": {"limits": {"data_class": lim.data_class, "cap_per_day": lim.cap_per_day}},
                          "stats": {"model_cost": MODEL_COST_NOTE}}}, a.parent)
        for name, e in self.reg.entries.items():
            n = ov["nodes"][name] if ov else None
            lim = self.tree.effective(name)
            state = (n["state"] if n else "not running") if core_info["alive"] else "not running"
            if n and n["paused"]:
                state = "paused"
            if n and n["failed"]:
                state = "failed"
            sup = {"state": state, "restarts": n["restarts"] if n else 0, "last_exit": n["last_exit"] if n else None,
                   "paused": bool(n and n["paused"]), "failed": bool(n and n["failed"]), "held": n["held"] if n else 0,
                   "limits": {"data_class": lim.data_class, "cap_per_day": lim.cap_per_day,
                              "folders": sorted(lim.fs_write)}, "controls": "node",
                   "training": self._train_tab(train.get(name))}
            use = {"what": e.description or name, "last_result": self._last_result(name, e, summary, recent.get(name)),
                   "summary": step4["summaries"].get(name) or ("Not connected to Jarvis's engine." if not self.connected
                                                               else "")}
            st = self._stats(stats.get(name), recent.get(name))
            if name in team.MEMBERS:
                use["team"] = self._team_use(name, team_st)
            if e.kind == "job":
                sched = n["schedule"] if n else None
                sup["every"] = ("%d min" % (e.every_s // 60)) if e.every_s and e.every_s % 60 == 0 else (
                    "%d s" % e.every_s if e.every_s else "daily at " + e.daily)
                sup["next_due"] = _iso(sched["next_due"]) if sched else None
                st.update(runs=sched["runs"] if sched else 0, failures=sched["failures"] if sched else 0,
                          skipped=sched["skipped"] if sched else 0)
            add({"id": name, "label": name, "kind": e.kind, "state": state,
                 "tabs": {"use": use, "supervise": sup, "stats": st}}, e.parent)
        for ua in (user_agents or []):  # D44: CJ's own agents (the holoscape groups them under Agents)
            if ua.get("broken") or ua.get('lifecycle')!='active':
                continue
            add({"id": "agent:" + ua["name"], "label": ua["name"], "kind": "user_agent",
                 "state": "paused" if ua["paused"] else "idle",
                 "tabs": {"use": {"what": ua["purpose"] or "One of your own agents.",
                                  "model": ua["model"], "data_class": ua["data_class"], "schedule": "on demand"},
                          "supervise": {"paused": ua["paused"], "runs_per_day": ua["caps"]["runs_per_day"],
                                        "controls": "agent", "name": ua["name"]},
                          "stats": {"version": ua["version"], "runs_today": ua["runs_today"],
                                    "feedback": ua["feedback"], "knowledge_notes": len(ua["knowledge"])}}}, root)
        # D38: the AI brain node, between Jarvis and the model services; its Settings panel changes the mode
        bstate = (brain_st or {}).get("state") or "unknown"
        add({"id": "brain", "label": "AI brain", "kind": "brain",
             "state": {"ready": "on", "blocked": "blocked", "off": "off"}.get(bstate, "unknown"),
             "disabled": bstate != "ready",
             "tabs": {"use": {"what": "Which AI answers Jarvis's work: %s. %s" % (
                 (brain_st or {}).get("label", "unknown"), (brain_st or {}).get("why") or
                 "Every call still needs its lane switched on and a daily limit above 0.")},
                      "supervise": {"mode": (brain_st or {}).get("mode"), "controls": "brain",
                                    "local_model": (brain_st or {}).get("local_model"),
                                    "claude_cap": (brain_st or {}).get("claude_cap")},
                      "stats": {"model_cost": MODEL_COST_NOTE}}}, root, "provider")
        for pid, p in self.cfg.providers.items():
            used = (calls or {}).get("by_provider", {}).get(pid, {}).get("attempts", 0)
            mine = [s for s in call_stats if s["provider"] == pid]  # D33 part 3: real rows, all time
            on = p.enabled and (p.kind != "local" or local_on)  # D34: a local service runs only while switched on
            sup_tab = {"enabled": on, "cap_per_day": p.cap_per_day}
            if p.kind in ("claude", "codex"):  # v1.1.23 (D121): a subscription lane's switch is CJ's runtime cap
                sub_cap = (brain_st or {}).get(p.kind + "_cap") or 0
                on = p.enabled and sub_cap > 0
                sup_tab = {"enabled": on, "cap_per_day": sub_cap}
            if p.kind == "local":
                sup_tab = {"enabled": on, "cap_per_day": "none (local)", "controls": "local", "place": "this PC only"}
            add({"id": "provider:" + pid, "label": pid, "kind": "provider",
                 "state": "on" if on else "off", "disabled": not on, "local": p.kind == "local",
                 "tabs": {"use": {"what": "%s model service (%s), %s." % (pid, p.kind.replace("_", " "),
                                                                         "switched on" if on else "switched off")},
                          "supervise": sup_tab,
                          "stats": {"attempts_today": used, "attempts": sum(s["attempts"] or 0 for s in mine),
                                    "ok": sum(s["ok"] or 0 for s in mine), "failed": sum(s["failed"] or 0 for s in mine),
                                    "refusals": sum(s["refusals"] or 0 for s in mine),
                                    "tokens": sum(s["tokens_in"] + s["tokens_out"] for s in mine),
                                    "cost_usd": round(sum(s["cost_usd"] for s in mine), 6),
                                    "model_cost": MODEL_COST_NOTE}}}, "brain", "provider")
        if WATCHER in self.reg.entries:
            mount = (summary or {}).get("mount") or {}
            last_watch = watch_rows[0] if watch_rows else None
            state = last_watch["code"] if last_watch else (mount.get("state") or "unknown")
            letter = (last_watch["detail"].replace("letter=", "") if last_watch and last_watch["code"] == "mounted"
                      else mount.get("detail") if mount.get("state") == "mounted" else None)
            add({"id": AITOOLS, "label": "AITOOLS", "kind": "aitools", "state": state, "lit": state == "mounted",
                 "tabs": {"use": {"what": "The AITOOLS drive with CJ's projects. Jarvis only watches it and never "
                                          "changes it."},
                          "supervise": {"mount": state, "letter": letter, "watched_by": WATCHER, "controls": "none"},
                          "stats": {"mount_changes": len(watch_rows)}}}, WATCHER, "watch")
            by_id = {p.get("id"): p for p in (summary or {}).get("projects", []) if isinstance(p, dict)}
            for pid in projects:
                s = by_id.get(pid, {})
                add({"id": "project:" + pid, "label": pid, "kind": "project", "state": s.get("color") or "seen",
                     "tabs": {"use": {"what": "An AITOOLS project, watched only. Open it on the Board for details."},
                              "supervise": {"controls": "none", "turn": s.get("turn"),
                                            "note": "Jarvis never controls this project."},
                              "stats": {"alerts": s.get("alerts"), "last_change": _iso(s.get("last_change"))}}},
                    AITOOLS, "watch")
        from . import sphere
        display=sphere.build(nodes,edges)
        present={n['id'] for n in nodes}
        display['extra_edges']=[['agent:'+x['parent'],'agent:'+x['child']] for x in agent_links
                                if 'agent:'+x['parent'] in present and 'agent:'+x['child'] in present]
        return {"connected": self.connected, "reason": None if self.connected else NOT_CONNECTED,
                "sphere": display,
                "engine": engine, "core": core_info, "nodes": nodes, "edges": edges, "last_event_id": last_id,
                "alerts": step4["alerts"], "health": step4["health"], "tasks": step4["tasks"],
                "settings": step4["settings"], "scripts": script_commands(),
                "approvals": {"ready": (team_st or {}).get("queue", {}).get("ready_for_review", 0),
                              "team_enabled": bool(team_st and team_st["enabled"])},
                "generated_at": dt.datetime.now().astimezone().isoformat(timespec="seconds")}

    # ------------------------------------------------------------ Step 5: the team and the approval queue
    @staticmethod
    def _team_use(name, st):
        """One plain sentence of the team's real numbers for a team node's Use tab."""
        if st is None:
            return {"text": "Not connected to Jarvis's engine."}
        p, q = st["prospects"], st["queue"]
        if name == team.FINDER:
            text = "Checked %d business websites so far; %d looked weak." % (p["flagged"] + p["not_weak"], p["flagged"])
        elif name == team.MAKER:
            text = "%d samples are waiting for your review; %d are waiting for an AI service that is switched off." % (
                q["ready_for_review"], q["waiting_for_ai"])
        else:
            text = ("The team is switched %s. %d samples are waiting for your review, %d approved, %d rejected, %d set "
                    "aside." % ("on" if st["enabled"] else "off", q["ready_for_review"], q["approved"], q["rejected"],
                                q["held"]))
        return {"text": text + " Nothing is ever sent to anyone.", "enabled": st["enabled"]}

    STATE_TEXT = {"new": "Just made.", "waiting_for_ai": "Waiting for an AI service that is switched off.",
                  "ready_for_review": "Waiting for your review.", "approved": "You approved it. Nothing was sent.",
                  "rejected": "You rejected it.", "held": "Set aside: %s."}
    HOLD_TEXT = {"expired": "nobody decided in time", "files_changed": "its sample changed after it was made",
                 "no_concept_notice": "the draft lacked the concept notice",
                 "no_address_placeholder": "the draft lacked the postal-address placeholder",
                 "no_opt_out_placeholder": "the draft lacked the opt-out line"}

    def approvals(self, limit=100):
        """The approval cards: everything waiting for review first, then the most recent others."""
        if not self.connected:
            return {"connected": False, "reason": NOT_CONNECTED, "items": [], "counts": {}}
        with self._store().connect() as conn:
            ready = aq.listing(conn, ("ready_for_review",), limit)
            rest = [i for i in reversed(aq.listing(conn, ("waiting_for_ai", "approved", "rejected", "held"), 1000))][:30]
            counts = aq.counts(conn)
        return {"connected": True, "items": [self._card(i) for i in ready + rest], "counts": counts,
                "note": "Approving only marks an item approved. Jarvis never sends, posts or emails anything to a "
                        "business; you would send it yourself after filling in the placeholders."}

    def _card(self, it):
        pl = it["payload"] if isinstance(it["payload"], dict) else {}
        if it["action"] == "research_idea":  # D33 part 9: an idea card
            return self._idea_card(it, pl)
        biz = pl.get("business") or {}
        files = (pl.get("sample") or {}).get("files") or []
        state = self.STATE_TEXT.get(it["state"], it["state"])
        if it["state"] == "held":
            state = state % self.HOLD_TEXT.get(it["hold_reason"], "it was incomplete")
        return {"id": it["id"], "state": it["state"], "state_text": state, "name": biz.get("name", ""),
                "website": biz.get("website", ""), "area": biz.get("area", ""), "category": biz.get("category", ""),
                "why": list(pl.get("flagged_because") or []), "score": pl.get("score"),
                "draft_subject": (pl.get("draft") or {}).get("subject", ""),
                "draft_body": (pl.get("draft") or {}).get("body", ""),
                "intro_from": (pl.get("sample") or {}).get("intro_from"),
                "page": any(f.get("kind") == "page" for f in files if isinstance(f, dict)),
                "shots": sum(1 for f in files if isinstance(f, dict) and f.get("kind") == "screenshot"),
                "sha256": it["payload_sha256"], "review_code": aq.review_code(it["payload_sha256"]),
                "expires": it["expires_ts"], "decided_by": it["decided_by"], "decided_at": it["decided_ts"],
                "can_decide": it["state"] == "ready_for_review", "can_reject": it["state"] in ("ready_for_review", "held")}

    def _idea_card(self, it, pl):
        state = self.STATE_TEXT.get(it["state"], it["state"])
        if it["state"] == "held":
            state = state % self.HOLD_TEXT.get(it["hold_reason"], "it was incomplete")
        if it["state"] == "approved":
            state = "You approved it. Nothing was done: it is a note for you."
        body = "\n".join(["Ideas:"] + ["- " + x for x in pl.get("ideas") or []] + ["", "Sources needed:"] +
                         ["- " + x for x in pl.get("sources_needed") or []] +
                         ["", "Effort: " + str(pl.get("effort", "")), "Risk: " + str(pl.get("risk", "")), "",
                          str(pl.get("notice", ""))])
        return {"id": it["id"], "kind": "idea", "state": it["state"], "state_text": state,
                "name": "Research idea: " + str(pl.get("topic", "")), "website": "", "area": "", "category": "",
                "why": [], "score": None, "draft_subject": str(pl.get("topic", "")), "draft_body": body,
                "intro_from": pl.get("brief_from"), "page": False, "shots": 0, "sha256": it["payload_sha256"],
                "review_code": aq.review_code(it["payload_sha256"]), "expires": it["expires_ts"],
                "decided_by": it["decided_by"], "decided_at": it["decided_ts"],
                "can_decide": it["state"] == "ready_for_review", "can_reject": it["state"] in ("ready_for_review", "held")}

    def approval_file(self, item_id, kind, n=0):
        """(bytes, content type) of an item's sample page ("page") or its n-th screenshot ("shot"),
        only if the file is still exactly what the item lists; None otherwise."""
        if not self.connected or not isinstance(item_id, int) or kind not in ("page", "shot"):
            return None
        with self._store().connect() as conn:
            it = aq.get(conn, item_id)
        if it is None or not isinstance(it["payload"], dict):
            return None
        files = [f for f in (it["payload"].get("sample") or {}).get("files") or []
                 if isinstance(f, dict) and f.get("kind") == ("page" if kind == "page" else "screenshot")]
        if not 0 <= n < len(files):
            return None
        data = aq.read_file(self.home, self.allowed_base, self.resolver, it["payload"], files[n].get("name"))
        if data is None:
            return None
        return data, ("text/html; charset=utf-8" if kind == "page" else "image/png")

    # ------------------------------------------------------------ D33 part 3: AI call stats
    def calls(self):
        """The call log grouped by lane and provider, today and all time (real rows only)."""
        if not self.connected:
            return {"connected": False, "reason": NOT_CONNECTED, "today": [], "all": [], "recent": []}
        with self._store().connect() as conn:
            today, every = trace.stats(conn, trace.caps.today()), trace.stats(conn)
            recent = trace.timing(conn, 25)  # v1.1.31 (D144): per call: lane, who answered, wait, model time, fallbacks
        return {"connected": True, "today": today, "all": every, "recent": recent,
                "empty_text": None if every else "No AI calls yet. Every AI service is switched off."}

    # ------------------------------------------------------------ D33 part 2: the Doctor tile and profiles
    def doctor(self):
        """The doctor report's lines and the profiles, for the Doctor tile (read-only)."""
        if not self.connected:
            return {"connected": False, "reason": NOT_CONNECTED, "lines": [], "profiles": []}
        try:
            where = "release " + release.runtime_check(registry.CODE_ROOT, self.allowed_base)
        except Exception:
            where = None
        with self._store().connect() as conn:
            lines = report.build(conn, self.reg, self.tree, self.cfg, where=where)
            rows = profiles.listing(conn)
        return {"connected": True, "lines": [{"section": s, "text": x} for s, x in lines], "profiles": rows}

    # ------------------------------------------------------------ D33 part 7: About confirmation log
    def log_about(self, pid, action):
        """One action-log row for CJ's About confirm or edit (when the engine is connected)."""
        if not self.connected:
            return False
        import re as _re
        with self._store().connect() as conn:
            actionlog.ActionLog(conn, self.tree.nodes()).write(
                "setting", "jarvis", "cj_gui", code="about_" + ("confirmed" if action == "confirm" else "edited"),
                detail="project=" + _re.sub(r"[^A-Za-z0-9_.-]", "_", pid)[:60])
        return True

    # ------------------------------------------------------------ D33 part 6: training
    @staticmethod
    def _train_tab(st):
        if not st:
            return {"on": False, "budget": 0, "text": "Training is off."}
        return {"on": st["on"], "budget": st["budget"], "active_version": st["active_version"],
                "text": "Training is %s; budget %d run(s) a day; it may use only free online services or local AI, "
                        "never Claude." % ("on" if st["on"] else "off", st["budget"])}

    def set_training(self, node, on):
        from jarvis_engine import training as tr
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(node, str) or not isinstance(on, bool):
            raise RuntimeRefused(400, "The request didn't say which node and on or off.")
        try:
            with self._store().connect() as conn:
                tr.switch(conn, actionlog.ActionLog(conn, self.tree.nodes()), node, on, "cj_gui",
                          tr.nodes(self.reg, self.cfg))
        except tr.TrainingRefused as ex:
            raise RuntimeRefused(404 if ex.code == "unknown_node" else 400, "There's no node by that name."
                                 if ex.code == "unknown_node" else "That isn't allowed.")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"node": node, "on": on}

    # ------------------------------------------------------------ D33 part 5: skills
    def skills(self, name=None):
        from jarvis_engine import skills as sk
        if not self.connected:
            return {"connected": False, "reason": NOT_CONNECTED, "skills": [], "text": None}
        with self._store().connect() as conn:
            rows = sk.listing(conn, actionlog.ActionLog(conn, self.tree.nodes()))
            text = sk.skill_md(conn, name) if name else None
        keep = ("name", "description", "source", "state", "findings", "tree_sha256", "check_code", "files", "bytes",
                "decided_by", "decided_ts", "imported_ts")
        return {"connected": True, "skills": [{k: r[k] for k in keep} for r in rows], "text": text,
                "note": "Skills are stored and checked only. Jarvis never runs a skill's files."}

    def skills_decide(self, name, action, sha):
        from jarvis_engine import skills as sk
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(name, str) or action not in ("enable", "disable") or (action == "enable" and (
                not isinstance(sha, str) or len(sha) != 64)):
            raise RuntimeRefused(400, "The request didn't say which skill, what to do and its check code.")
        try:
            with self._store().connect() as conn:
                state = sk.decide(conn, actionlog.ActionLog(conn, self.tree.nodes()), name, action, sha, "cj_gui")
        except sk.SkillRefused as ex:
            raise RuntimeRefused(404 if ex.code == "not_found" else 409, {
                "not_found": "There's no skill by that name.",
                "changed": "That skill changed since this page showed it. Reload and review it again."}.get(
                ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"name": name, "state": state}

    # ------------------------------------------------------------ D33 part 4: memory
    def memory(self, query=""):
        """Counts, the staging list (redacted previews only) and, with a query, CJ's search results."""
        from jarvis_engine import memory as mem
        if not self.connected:
            return {"connected": False, "reason": NOT_CONNECTED, "staging": [], "results": []}
        with self._store().connect() as conn:
            rows = [{"id": r["id"], "title": r["title"], "source": r["source"], "data_class": r["data_class"],
                       "text": r["item"].text,'edit_sha256':hashlib.sha256(json.dumps([r['title'],r['item'].text],ensure_ascii=False).encode()).hexdigest()} for r in mem.search(conn, query or "", "sensitive", k=20)] \
                if query else []
            return {"connected": True, "counts": mem.counts(conn), "staging": mem.staging(conn), "results": rows,
                    "backend": mem.ensure_index(conn)}

    def memory_write(self,body):
        from jarvis_engine import memory as mem
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            if not isinstance(body,dict):raise ValueError()
            with self._store().connect() as conn:
                log=actionlog.ActionLog(conn,self.tree.nodes())
                if set(body)=={'action','name','base64','source'} and body['action']=='import':
                    if not isinstance(body['base64'],str) or len(body['base64'])>7*1024*1024:raise ValueError()
                    mem.stage_bytes(conn,log,body['name'],base64.b64decode(body['base64'],validate=True),body['source'],'sensitive','cj_gui')
                elif set(body)=={'action','id','title','text','sha256'} and body['action']=='edit':
                    mem.edit(conn,log,body['id'],body['title'],body['text'],body['sha256'],'cj_gui')
                else:raise ValueError()
            return {'message':'Saved locally. Original imports stay unchanged; imported text grants no authority.'}
        except (ValueError,TypeError,mem.MemoryRefused,OSError,dataroot.DataRootRefused,db.DbRefused):raise RuntimeRefused(409,'Memory change refused. Use a supported text export under 5 MB, or reload before editing. Rich content and Copilot formats are unconfigured.')

    def skill_create(self,body):
        from jarvis_engine import skills
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            if not isinstance(body,dict) or set(body)!={'name','description','instructions','license'}:raise ValueError()
            with self._store().connect() as conn:
                skills.create_text(conn,actionlog.ActionLog(conn,self.tree.nodes()),body['name'],body['description'],body['instructions'],body['license'],'cj_gui')
            return {'message':'Skill kept in quarantine. Review its exact text before enabling; no code runs.'}
        except (ValueError,TypeError,skills.SkillRefused,OSError,dataroot.DataRootRefused,db.DbRefused):raise RuntimeRefused(409,'Skill draft refused. Use a new lowercase hyphenated name and plain text description/instructions.')

    def memory_decide(self, item_id, decision):
        from jarvis_engine import memory as mem
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(item_id, int) or isinstance(item_id, bool) or decision not in mem.DECISIONS:
            raise RuntimeRefused(400, "The request didn't say which item or what to do.")
        try:
            with self._store().connect() as conn:
                state = mem.decide(conn, actionlog.ActionLog(conn, self.tree.nodes()), item_id, decision, "cj_gui")
        except mem.MemoryRefused as ex:
            raise RuntimeRefused(404 if ex.code == "not_found" else 409, {
                "not_found": "There's no staging item with that number.",
                "already_decided": "That item was already decided.",
                "flagged_needs_choice": "That item looks like it holds a secret. Choose \"merge with secrets hidden\" "
                                        "or \"merge as it is\"."}.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"id": item_id, "state": state}

    def set_local(self, on):
        """D34: CJ's local switch from the page (actor cj_gui), logged."""
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(on, bool):
            raise RuntimeRefused(400, "The request didn't say on or off.")
        try:
            with self._store().connect() as conn:
                local.switch(conn, actionlog.ActionLog(conn, self.tree.nodes()), on, "cj_gui")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"on": on}

    # ------------------------------------------------------------ D38: the AI brain
    BRAIN_REFUSED = {"unknown_lane": "There's no lane by that name.",
                     "bad_mode": "That isn't one of the brain choices.",
                     "bad_model": "That isn't a model name.",
                     "not_installed": "Ollama didn't list that model as installed. Wait a minute and reload.",
                     "bad_cap": "Claude's daily limit must be a whole number from 0 to 500.",
                     "bad_value": "That value isn't allowed.",
                     "bad_think_budget": "The thinking budget must be a whole number from 256 to 16384.",
                     "bad_chat_turns": "Chat turns must be a whole number from 2 to 50."}

    def brain(self, key_present=None):
        """The AI brain node's and Settings panel's data (labels and numbers only)."""
        if not self.connected:
            return {"connected": False}
        if key_present is None:
            from jarvis_engine import keystore
            key_present = keystore.KeyStore().present
        try:
            with self._store().connect() as conn:
                st = brain.status(self.cfg, conn, local.on(conn), key_present)
                st["jobs"] = self._brain_jobs(conn)
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False}
        st["connected"] = True
        return st

    def _brain_jobs(self, conn):
        """v1.1.31 (D144 / D145): the effective provider order per job (brain.effective_chains). An agent holding a
        Gmail grant reads mail, so its planner's chain is the mail one (Claude subscription or local). Never raises."""
        try:
            info = {}
            for a in agents.listing(conn, self._agents_home()):
                if a.get("broken"):
                    continue
                info[a["name"]] = {"model": a.get("model"), "data_class": a.get("data_class"),
                                   "mail": "gmail" in (a.get("grants") or [])}
            return brain.effective_chains(self.cfg, conn, info)
        except Exception:
            return []

    def set_brain(self, body):
        """CJ's change from the page (actor cj_gui), each one logged: {"mode", "lane"?} or
        {"local_model"} or {"claude_cap"} or (A109-01) {"local_option", "value", "model"?}."""
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if "local_option" in body:
            return self._set_local_option(body)
        if "local_model_op" in body:  # v1.1.23 item 3 (D122): CJ's local model manager
            return self._local_model_op(body)
        if set(body)=={'preset','model'}:
            try:
                with self._store().connect() as conn:brain.set_preset(conn,actionlog.ActionLog(conn,self.tree.nodes()),body['preset'],body['model'],'cj_gui')
            except brain.BrainRefused:raise RuntimeRefused(400,'Choose Fast or Thorough for a valid local model.')
            except (dataroot.DataRootRefused,db.DbRefused):raise RuntimeRefused(409,'Local settings could not be saved.')
            return self.brain()
        keys = set(body) - {"lane"}
        if len(keys) != 1 or not keys <= {"mode", "local_model", "claude_cap", "codex_cap"}:
            raise RuntimeRefused(400, "The request didn't say what to change.")
        lane = body.get("lane")
        if lane is not None and not isinstance(lane, str):
            raise RuntimeRefused(400, "That isn't a lane name.")
        try:
            with self._store().connect() as conn:
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if "mode" in body:
                    brain.set_mode(conn, log, body["mode"], "cj_gui", lane=lane, lanes=tuple(self.cfg.lanes))
                elif "local_model" in body:
                    brain.set_local_model(conn, log, body["local_model"], "cj_gui")
                elif "codex_cap" in body:  # v1.1.23 (D121): the Codex subscription lane's cap
                    brain.set_claude_cap(conn, log, body["codex_cap"], "cj_gui", lane="codex")
                else:
                    brain.set_claude_cap(conn, log, body["claude_cap"], "cj_gui")
        except brain.BrainRefused as ex:
            raise RuntimeRefused(400, self.BRAIN_REFUSED.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return self.brain()

    LOCAL_MODEL_OPS = ("add", "remove", "reapprove", "switch", "test", "fit")

    def _local_model_op(self, body):
        """v1.1.23 item 3 (D122): {"local_model_op": add|remove|reapprove|switch|test|fit, "name", "delete_files"?},
        actor cj_gui only (this route is CJ's dashboard). An add (ollama pull) runs on its own thread and reports
        through the listing's "pull" row, so the page never waits for a download."""
        import threading
        from jarvis_engine import local_models, ollama
        op, name = body.get("local_model_op"), body.get("name")
        if op not in self.LOCAL_MODEL_OPS or not isinstance(name, str) or set(body) - {"local_model_op", "name",
                                                                                       "delete_files"}:
            raise RuntimeRefused(400, "The request didn't say which model change to make.")
        base = next((p.base_url for p in self.cfg.providers.values() if p.kind == "local"), None)
        api = ollama.LocalApi(base or "http://127.0.0.1:11434")

        def run(conn, log):
            try:
                have = api.tags()
            except Exception:
                have = brain.installed(conn)
            if op == "add":
                return local_models.add(conn, log, name, "cj_gui", api)
            if op == "remove":
                return local_models.remove(conn, log, name, "cj_gui", api, delete_files=body.get("delete_files") is True)
            if op == "reapprove":
                return local_models.reapprove(conn, log, name, "cj_gui", have)
            if op == "switch":
                return local_models.switch(conn, log, name, "cj_gui", api, have)
            if op == "test":
                return local_models.test(conn, log, name, "cj_gui", api)
            return local_models.recheck_fit(conn, log, name, "cj_gui", api)

        def guarded():
            try:
                with self._store().connect() as conn:
                    run(conn, actionlog.ActionLog(conn, self.tree.nodes()))
            except Exception:
                pass  # the listing's "pull" row carries an add's outcome
        try:
            if op in ("add", "test", "fit"):  # downloads and model loads never hold the page's request
                with self._store().connect() as conn:
                    local_models._cj("cj_gui")
                    if op != "add" and local_models.entry(conn, name) is None:
                        raise local_models.ModelRefused("unknown_model", "That model is not on the list.")
                threading.Thread(target=guarded, daemon=True, name="jarvis-model-" + op).start()
            else:
                with self._store().connect() as conn:
                    run(conn, actionlog.ActionLog(conn, self.tree.nodes()))
        except local_models.ModelRefused as ex:
            raise RuntimeRefused(400, ex.detail or "That model change isn't allowed.")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return self.brain()

    def _set_local_option(self, body):
        if set(body) - {"local_option", "value", "model"} or "value" not in body or not isinstance(body["local_option"], str) \
                or ("model" in body) != (body["local_option"] == "think"):
            raise RuntimeRefused(400, "The request didn't say what to change.")
        try:
            with self._store().connect() as conn:
                brain.set_local_option(conn, actionlog.ActionLog(conn, self.tree.nodes()), body["local_option"],
                                       body["value"], "cj_gui", model=body.get("model"))
        except brain.BrainRefused as ex:
            raise RuntimeRefused(400, self.BRAIN_REFUSED.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return self.brain()

    # ------------------------------------------------------------ D44: CJ's own agents
    AGENT_REFUSED = {"not_cj": "Only you may do that.", "bad_name": "A name is 2-32 small letters, digits or dashes, "
                     "starting with a letter.", "exists": "An agent with that name already exists.",
                     "unknown": "There's no agent by that name.", "bad_model": "Pick Auto, Local, Free cloud or Claude.",
                     "bad_class": "Pick private (sensitive) or public.", "bad_caps": "Runs a day 0-50; longest answer 64-4096, or up to 8192 for Local AI on this PC; "
                     "tool steps per run 1-50 (each sub-agent uses its own); whole-run step ceiling 1-200, or leave "
                     "it empty for automatic.",
                     "bad_think": "Let the model think is on or off.", "bad_think_budget": "The thinking budget is 256 to 16384 tokens.",
                     "rename": "An agent keeps its name.", "no_change": "Nothing changed.",
                     "secret": "That text looks like it holds a password or key, so it wasn't saved.",
                     "no_such_version": "There's no such version.", "bad_instructions": "Instructions are at most 8000 characters.",
                     "bad_purpose": "The purpose is at most 300 characters.", "bad_examples": "At most 20 examples, 2000 characters each.",
                     "bad_feedback": "Say thumbs up or down, with a short note.", "bad_value": "That isn't allowed.",
                     "bad_schedule": "A schedule is on demand, every 15 to 1440 minutes, or daily at a time, with what to do.",
                     "bad_fields": "That isn't something an agent has.", "bad_goals": "At most 10 goals, 200 characters each.",
                     "bad_temperature": "Temperature is a number from 0 to 1.", "bad_quiet": "Quiet hours need a start and an end time.",
                     "bad_task": "Say what it should do (at most 4000 characters).", "no_such_task": "That task isn't waiting any more.",
                     "no_such_card": "That card was already handled.", "bad_file": "A note's name ends in .md or .txt.",
                     "too_big": "That note is too long (64 KB at most).", "too_many": "An agent holds at most 20 notes.",
                     "not_grantable": "That can never be granted: sending to anyone but you, deleting files, spending money, "
                                      "posting publicly, running code and reading passwords stay off.",
                     "unknown_tool": "That isn't one of the tools.", "unknown_agent": "There's no agent by that name.",
                     "bad_scope": "That setting for the tool isn't allowed.", "bad_caps_grant": "Uses an hour 0-120, a day 0-1000.",
                     "no_grant": "That tool isn't granted.",
                     "stale_version": "This agent changed since you opened it. Reload before saving.",
                     "versions_full": "Too many retained version files; review the agent's history before saving."}
    AGENT_REFUSED.update({
        'inactive':'This agent is archived or in trash. Recover it first; it stays paused.',
        'cycle':'That link would create a cycle.', 'creation_limit':'The configured child/depth limit would be exceeded.',
        'delegation_denied':'Management policy or its tool grant is off, revoked, or this job was cancelled.',
        'delegation_limit':'The configured job, queue or AI-call limit has been reached.',
        'unknown_link':'That parent does not own a live link to this child.',
        'shared_child_needs_cj':'CJ must link an existing shared child; an agent cannot grant itself access.',
        'bad_management_policy':'Use the bounded management settings shown in Relationships.'})

    def _agents_home(self):
        return agents.Home(self.home, self.allowed_base, self.resolver)

    def agents(self):
        """Every agent with its newest results and its version history (labels, numbers and its own text)."""
        if not self.connected:
            return {"connected": False, "agents": []}
        ah = self._agents_home()
        try:
            with self._store().connect() as conn:
                rows = agents.listing(conn, ah)
                from jarvis_engine import agent_management,job_checkpoint
                for r in rows:
                    r['lifecycle']=agent_management.lifecycle(conn,r['name'])
                    if r.get("broken"):
                        continue
                    r["history"] = agents.history(conn, r["name"])[-20:]
                    try:
                        r["results"] = agents.results(ah, r["name"], 5)
                    except (agents.AgentRefused, OSError, ValueError, dataroot.DataRootRefused):
                        r["results"] = []
                    r["run_command"] = 'jarvis agent run %s "<what it should do>"' % r["name"]
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "agents": []}
        return {"connected": True, "agents": rows}

    def agent_action(self, body):
        """CJ's change from the page (actor cj_gui), each logged: create, edit, feedback, rollback, pause.
        Runs are not started from the page (the page never calls a model): it shows the command."""
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        from jarvis_engine import grants
        action = body.get("action")
        allowed = {"create": {"spec",'allow_ai'}, "edit": {"name", "spec", "version"}, "feedback": {"name", "good", "note", "result"},
                   "rollback": {"name", "version"}, "pause": {"name", "paused"},
                   # D48/D49: the console
                   "kill": {"name", "on"}, "grant": {"name", "tool", "scope", "per_hour", "per_day"}, "revoke": {"name", "tool"},
                   "task_create": {"name", "text", "run_now"}, "task_run": {"id"}, "task_retry": {'id'}, "task_cancel": {"id"},
                   "knowledge": {"name", "file", "text", "redact"}, "card": {"id", "decision"},
                   "management": {"name","op","args"},
                   # v1.1.22 item 3 (D117): the maximums and the agents lanes' runtime daily cap, CJ only
                   "limit_max": {"values"}, "lane_cap": {"lane", "cap"}}
        if not isinstance(action,str) or action not in allowed or set(body) - {"action"} - allowed[action]:
            raise RuntimeRefused(400, "The request didn't say what to do.")
        ah = self._agents_home()
        try:
            with self._store().connect() as conn:
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if action == 'management':
                    from jarvis_engine import agent_management as m
                    name,op,args=body.get('name'),body.get('op'),body.get('args')
                    schemas={'policy':set(m.DEFAULTS),'link':{'child'},'unlink':{'child'},'create':{'spec'},
                             'delegate':{'child','text'},'lifecycle':{'state'},'duplicate':{'name'}}
                    if not isinstance(op,str) or op not in schemas or not isinstance(args,dict) or set(args)!=schemas[op]:
                        raise RuntimeRefused(400,'Supply the exact management action and fields.')
                    if op=='policy': m.set_policy(conn,log,name,args,'cj_gui')
                    elif op=='link': m.link(conn,log,name,args['child'],'cj_gui')
                    elif op=='unlink': m.remove_link(conn,log,name,args['child'],'cj_gui')
                    elif op=='create': m.create_child(conn,log,ah,name,args['spec'],'cj_gui')
                    elif op=='delegate': m.delegate(conn,log,ah,name,args['child'],args['text'],'cj_gui')
                    elif op=='lifecycle': m.change_lifecycle(conn,log,name,args['state'],'cj_gui')
                    else: m.duplicate(conn,log,ah,name,args['name'],'cj_gui')
                elif action == "limit_max":
                    agents.set_limit_maxima(conn, log, body.get("values"), "cj_gui")
                elif action == "lane_cap":
                    try:
                        caps.set_lane_cap(conn, log, body.get("lane"), body.get("cap"), "cj_gui")
                    except ValueError as ex:
                        raise RuntimeRefused(400, str(ex))
                elif action == "create":
                    agents.create_with_ai(conn, log, ah, body.get("spec"),body.get('allow_ai',False), "cj_gui")
                elif action == "edit":
                    agents.edit(conn, log, ah, body.get("name"), body.get("spec"), "cj_gui",
                                expected_version=body.get("version"))
                elif action == "feedback":
                    agents.feedback(conn, log, ah, body.get("name"), body.get("good"), body.get("note", ""), "cj_gui",
                                    result=body.get("result"))
                elif action == "rollback":
                    agents.rollback(conn, log, ah, body.get("name"), body.get("version"), "cj_gui")
                elif action == "pause":
                    name = body.get("name")
                    agents.set_paused(conn, log, "*" if name == "*" else name, body.get("paused"), "cj_gui")
                elif action == "kill":
                    agents.set_killed(conn, log, body.get("name"), body.get("on"), "cj_gui")
                elif action == "grant":
                    grants.give(conn, log, body.get("name"), body.get("tool"), body.get("scope"), "cj_gui",
                                per_hour=body.get("per_hour"), per_day=body.get("per_day"))
                elif action == "revoke":
                    grants.revoke(conn, log, body.get("name"), body.get("tool"), "cj_gui")
                elif action == "task_create":
                    agents.task_create(conn, log, body.get("name"), body.get("text"), "cj_gui", "cj_gui",
                                       priority=body.get("run_now") is True)
                elif action == "task_run":
                    agents.task_run_now(conn, log, body.get("id"), "cj_gui")
                elif action == 'task_retry':
                    agents.task_retry(conn,log,body.get('id'),'cj_gui')
                elif action == "task_cancel":
                    agents.task_cancel(conn, log, body.get("id"), "cj_gui")
                elif action == "knowledge":
                    agents.add_knowledge(conn, log, ah, body.get("name"), body.get("file"), body.get("text"), "cj_gui",
                                         redact=body.get("redact") is True)
                else:
                    agents.card_decide(conn, log, body.get("id"), body.get("decision"), "cj_gui")
        except grants.GrantRefused as ex:
            raise RuntimeRefused(400 if ex.code != "unknown_agent" else 409, self.AGENT_REFUSED.get(
                "bad_caps_grant" if ex.code == "bad_caps" else ex.code, "That isn't allowed.") + (
                " (%s)" % ex.detail if ex.detail and ex.code == "bad_scope" else ""))
        except agents.AgentRefused as ex:
            raise RuntimeRefused(400 if ex.code not in ("exists", "unknown") else 409,
                                 self.AGENT_REFUSED.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused, OSError):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return self.agents()

    def busy_now(self):
        """v1.1.22 item 4 (D117): what runs right now (model calls, agent tasks, a chat answer) with the existing
        cancel path for each, plus the stopwatch summary. Read-only."""
        from jarvis_engine import stopwatch
        if not self.connected:
            return {"connected": False, "model_calls": [], "tasks": [], "chat": None, "perf": {}}
        with self._store().connect() as conn:
            return dict(stopwatch.busy(conn), perf=stopwatch.summary(conn), connected=True)

    def _task_page(self, conn, ah, name, results, before=None):
        """v1.1.32 (D146): one page of an agent's tasks, newest first, and whether older ones exist. Page one
        (`before` None) also holds every queued or running task (the Waiting list stays complete); an older page
        holds finished tasks only. A task whose result file is in `results` says so (result_in_results) instead of
        carrying the same text again; at most 5 older result files are read per request (v1.1.20 s3 item 1)."""
        from jarvis_engine import job_checkpoint
        cols = ", ".join(agents.TASK_KEYS)
        where, args = "agent = ?", [name]
        if before is not None:
            where += " AND id < ? AND state NOT IN ('queued', 'running')"
            args.append(int(before))
        rows = [dict(zip(agents.TASK_KEYS, r)) for r in conn.execute(
            "SELECT %s FROM agent_task WHERE %s ORDER BY id DESC LIMIT ?" % (cols, where), args + [AGENT_TASKS_PAGE + 1])]
        more = len(rows) > AGENT_TASKS_PAGE
        rows = rows[:AGENT_TASKS_PAGE]
        if before is None:
            have = {t["id"] for t in rows}
            rows += [t for t in (dict(zip(agents.TASK_KEYS, r)) for r in conn.execute(
                "SELECT %s FROM agent_task WHERE agent = ? AND state IN ('queued', 'running') ORDER BY id DESC" % cols,
                (name,))) if t["id"] not in have]
        known = {r["file"] for r in results}
        older_reads = 0
        from jarvis_engine import chat_report
        for task in rows:
            try:
                task["waiting_on_cj"] = chat_report.waiting_on_cj(conn, task)  # D156 (B7): code-written, read-only
            except Exception:
                task["waiting_on_cj"] = None
            retry=conn.execute('SELECT attempts,not_before FROM agent_job_retry WHERE task_id=?',(task['id'],)).fetchone()
            task.update(retry_safe=job_checkpoint.safe(conn,task['id']),execution_failures=retry[0] if retry else 0,recheck_at=retry[1] if retry else 0,
                        attempts=[dict(ts=r[0],reason=r[1],steps=r[2]) for r in conn.execute('SELECT ts,reason,steps FROM agent_job_attempt WHERE task_id=? ORDER BY id',(task['id'],))])
            if task.get('result') and re.match(r'^\d{8}-\d{6}(-\d)?\.md$', str(task['result'])):
                if task['result'] in known:
                    task.update(result_file=task['result'], result_in_results=True)
                elif older_reads < 5:
                    older_reads += 1
                    try:
                        task.update(result_file=task['result'],
                                    result_text=ah.read(ah.folder(name, 'output'), task['result'], 256 * 1024)[:20000])
                    except (agents.AgentRefused, OSError, ValueError, dataroot.DataRootRefused):
                        task.update(result_file=task['result'], result_text=None)
                else:
                    task.update(result_file=task['result'], result_text=None)
        return rows, more

    def _activity_page(self, conn, name, before=None):
        rows = agents.activity(conn, name, AGENT_ACTIVITY_PAGE + 1, before=before)
        return rows[:AGENT_ACTIVITY_PAGE], len(rows) > AGENT_ACTIVITY_PAGE

    def agent_detail(self, name, tasks_before=None, activity_before=None):
        """One agent for its console: spec, tasks, results, versions, grants (live and past), uses in the
        last day, cards and its own activity rows. v1.1.32 (D146): tasks and activity are paged, newest first;
        `tasks_before` / `activity_before` (an id) answer only the next older page of that list."""
        from jarvis_engine import grants
        if not self.connected:
            return {"connected": False}
        ah = self._agents_home()
        try:
            with self._store().connect() as conn:
                spec = agents.get(conn, ah, name)
                try:
                    results = agents.results(ah, name, 10)
                except (agents.AgentRefused, OSError, ValueError, dataroot.DataRootRefused):
                    results = []
                if tasks_before is not None:
                    rows, more = self._task_page(conn, ah, name, results, before=tasks_before)
                    return {"connected": True, "tasks": rows, "tasks_more": more}
                if activity_before is not None:
                    rows, more = self._activity_page(conn, name, before=activity_before)
                    return {"connected": True, "activity": rows, "activity_more": more}
                from jarvis_engine import agent_management
                task_rows, tasks_more = self._task_page(conn, ah, name, results)
                activity_rows, activity_more = self._activity_page(conn, name)
                return {"connected": True, "spec": spec, "killed": agents.killed(conn, name),
                        'management':agent_management.view(conn,name),
                        "effective_instructions": agents.system_prompt(ah, spec, grants.live(conn, name)),
                        "knowledge_text": {fname: ah.read(ah.folder(name, "knowledge"), fname,
                                                         agents.LIMITS["knowledge_bytes"])
                                           for fname in spec.get("knowledge", [])},
                        "stopped": agents.stopped(conn, name), "runs_today": agents.runs_today(conn, name),
                        "tasks": task_rows, "tasks_more": tasks_more, "results": results,
                        "history": agents.history(conn, name)[-30:], "grants": grants.live(conn, name),
                        "grant_history": grants.history(conn, name)[-30:], "uses_today": grants.uses_today(conn, name),
                        "catalog": list(grants.CATALOG), "not_grantable": grants.NOT_GRANTABLE,
                        "default_caps": grants.DEFAULT_CAPS,
                        # v1.1.22 item 3 (D117): the Limits box shows use against limit, with the maximums from settings
                        "limit_maxima": agents.limit_maxima(conn),
                        "lane_caps": {ln: caps.lane_cap(conn, ln, self.cfg.lanes[ln].cap_per_day)
                                      for ln in caps.AGENT_LANES if ln in self.cfg.lanes},
                        "cards": agents.cards(conn, name, ("open", "done", "accepted", "declined"), 30),
                        "activity": activity_rows, "activity_more": activity_more}
        except agents.AgentRefused:
            return {"connected": True, "missing": True}
        except (dataroot.DataRootRefused, db.DbRefused, OSError, ValueError):
            return {"connected": False}

    # ------------------------------------------------------------ CJ's fixed-workflow worker consoles
    def availability(self,body=None):
        from jarvis_engine import availability as av
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            with self._store().connect() as conn:
                if body is not None:
                    log=actionlog.ActionLog(conn,self.tree.nodes())
                    if not isinstance(body,dict):raise ValueError()
                    if set(body)=={'action','values'} and body['action']=='configure':av.configure(conn,log,body['values'],'cj_gui')
                    elif set(body)=={'action','choice','include_critical'} and body['action']=='mute':av.mute(conn,log,body['choice'],body['include_critical'],'cj_gui')
                    elif set(body)=={'action','node','on'} and body['action']=='wake' and body['node'] in self.tree.nodes():av.set_wake(conn,log,body['node'],body['on'],'cj_gui')
                    else:raise ValueError()
                return dict(av.settings(conn),mute=av.mute_state(conn),critical_wake=[n for n in self.tree.nodes() if av.critical_wake(conn,n)],message='Availability saved. Monitoring continues; ordinary work observes quiet hours.')
        except (ValueError,TypeError,agents.AgentRefused,dataroot.DataRootRefused,db.DbRefused,OSError):
            raise RuntimeRefused(409,'Availability settings could not be applied safely.')

    def project_dispatch(self,root,pid,label_reader):
        from jarvis_engine import project_dispatch as pd
        if not self.connected:return {'connected':False}
        try:
            if pid:pd.project(root,pid,label_reader)
            with self._store().connect() as conn:return dict(pd.view(conn,pid),connected=True,project_id=pid)
        except (agents.AgentRefused,OSError,ValueError,dataroot.DataRootRefused,db.DbRefused):
            raise RuntimeRefused(409,'Project dispatch is unavailable or not configured.')

    def pilot(self,body=None):
        from jarvis_engine import pilot
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            with self._store().connect() as conn:
                if body is not None:pilot.configure(conn,actionlog.ActionLog(conn,self.tree.nodes()),body,'cj_gui')
                return dict(pilot.view(conn),message='Pilot source configuration saved; no search was run by saving.')
        except (ValueError,OSError,dataroot.DataRootRefused,db.DbRefused):raise RuntimeRefused(409,'Pilot settings were refused. Use a reviewed HTTPS JSON endpoint and a daily cap of 1–20.')

    def private_access(self,body=None):
        from . import private_access as access
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            with self._store().connect() as conn:
                if body is not None:
                    if not isinstance(body,dict) or set(body)!={'action','values'} or body['action']!='save':raise ValueError('Exact private settings action required')
                    access.configure(conn,actionlog.ActionLog(conn,self.tree.nodes()),body['values'],'cj_gui')
                result = access.view(conn)
            owner = getattr(self, 'private_listener_owner', None)
            if owner is not None:
                if body is not None:owner.reconcile()
                result['listener'] = owner.status()
            return result
        except (ValueError,TypeError,OSError,dataroot.DataRootRefused,db.DbRefused):
            raise RuntimeRefused(409,'Phone access was not saved. Check your Tailscale address (https, ending in .ts.net), the port, and a Jarvis password of 16 to 128 characters; if this page is old, reload it. Nothing else changed.')

    def connections(self,body=None):
        from jarvis_engine import accounts, gmail_oauth, keystore
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            with self._store().connect() as conn:
                if body is not None:
                    if not isinstance(body,dict) or set(body)!={'action','values'}:raise ValueError()
                    log=actionlog.ActionLog(conn,self.tree.nodes())
                    if body['action']=='account':accounts.save(conn,log,body['values'],'cj_gui',
                        vault=gmail_oauth.GmailVault(keystore.WinCredBackend()))
                    elif body['action']=='backup':accounts.configure_backup(conn,log,body['values'],'cj_gui')
                    else:raise ValueError()
                return {'accounts':accounts.listing(conn),'backup':accounts.backup_connection(conn),
                    'message':'Setup saved. Sign-in, mail/calendar adapters and Drive upload remain unconfigured; no account was accessed.'}
        except (ValueError,TypeError,OSError,dataroot.DataRootRefused,db.DbRefused):raise RuntimeRefused(409,'Connection setup was refused. Reload and use separate account permissions; upload remains off.')

    def gmail_connections(self):
        from jarvis_engine import accounts, availability, gmail_oauth, keystore
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        try:
            calendar_states = {}
            with self._store().connect() as conn:
                rows = [row for row in accounts.listing(conn)
                        if isinstance(row.get('permissions'),dict) and row['permissions'].get('read') and not any(
                            row['permissions'].get(k) for k in ('send', 'drive_backup'))]
                for row in rows:
                    rules_raw = availability._get(conn, 'gmail_sender_rules:' + row['id'])
                    row['sender_rules'] = json.loads(rules_raw) if rules_raw else {'allowlist': [], 'blocklist': [], 'never_spam': []}
                raw = availability._get(conn, 'gmail_preferences')
                email_map_raw = availability._get(conn, 'gmail_account_emails')
                from jarvis_engine import gmail_auth
                auth_states = gmail_auth.status(conn)
                try:  # the account's separate Calendar connection, shown beside Gmail's
                    for state in self._calendar_access().account_states(conn):
                        calendar_states[state['id']] = state
                except Exception:
                    calendar_states = {}
            email_map = json.loads(email_map_raw) if email_map_raw else {}
            manager = getattr(self, '_gmail_connector', None)
            if manager is None:
                manager = gmail_oauth.GmailConnector(self, vault=gmail_oauth.GmailVault(keystore.WinCredBackend()))
                self._gmail_connector = manager
            for row in rows:
                try:
                    state = manager.status(row['id'])
                    row['status'] = state['status']
                    row['auth'] = auth_states.get(row['id']) or {'state': 'unknown'}  # v1.1.25 item 1
                    if row['status'] == 'connected' and row['auth'].get('state') == 'failed':
                        row['status'] = 'expired'  # the card says "Reconnect your account"
                    row['client_configured'] = state['client_configured']
                    row['permissions'] = state['permissions']
                    row['email'] = email_map.get(row['id'])
                    cal = calendar_states.get(row['id'])
                    if cal:
                        row['calendar'] = {'state': cal['state'], 'reason': cal['reason'],
                                           'permission_on': cal.get('permission_on', False), 'email': cal['email']}
                    if row['id'] in manager.connect_state:
                        row['connection'] = manager.connect_state[row['id']]
                except keystore.KeyStoreUnavailable:
                    row['status'] = 'unavailable'
                    row['client_configured'] = False
                    row['permissions'] = []
                    row['credential_error'] = True
            prefs = json.loads(raw) if raw else {'scan_limit': 10, 'confidence_threshold': 0.9,
                                                 'confirm_before_trash': True, 'undo_enabled': True}
            return {'connected': True, 'accounts': rows, 'preferences': prefs, 'mail_rules': self.mail_rules_status(rows),
                    'permissions': ['https://www.googleapis.com/auth/gmail.modify']}
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Gmail settings could not be read.')

    def mail_rules_status(self, rows):
        """D159: the mail-rule runner's switch, why nothing is moving, and the last pass (ids and rule numbers only: no senders
        or subjects). Local reads; never calls Gmail."""
        from jarvis_engine import mail_rule_runner
        states = [r.get('status') for r in rows if isinstance(r, dict)]
        gmail_state = 'connected' if 'connected' in states else (states[0] if states else 'no_account')
        with self._store().connect() as conn:
            return mail_rule_runner.status(conn, gmail_state)

    def mail_rules_switch(self, body):
        """D159: CJ's click on the "Mail rules move mail" switch (actor cj_gui, exactly {action, enabled, per_run}). Local dashboard
        only, or the phone with a fresh password (phone_policy: STEP_UP, never the 10-minute window). No chat, agent or model route reaches this."""
        from jarvis_engine import actionlog, mail_rule_runner
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        if not isinstance(body, dict) or set(body) != {'action', 'enabled', 'per_run'}:
            raise RuntimeRefused(400, 'The mail-rules request was not understood.')
        try:
            with self._store().connect() as conn:
                log = actionlog.ActionLog(conn, self.tree.nodes())
                mail_rule_runner.save_settings(conn, log, {'enabled': body['enabled'], 'per_run': body['per_run']}, 'cj_gui')
                status = mail_rule_runner.status(conn, None)
        except (ValueError, PermissionError, sqlite3.Error):
            raise RuntimeRefused(400, 'Not saved; nothing changed.')
        return {'ok': True, 'mail_rules': status,
                'message': 'Mail rules will now move new mail.' if status['enabled'] else 'Mail rules are off. Nothing will be moved.'}

    def gmail_action(self, body):
        from jarvis_engine import accounts, actionlog, availability, gmail_oauth, keystore
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        if not isinstance(body, dict) or not isinstance(body.get('action'), str):
            raise RuntimeRefused(400, 'The Gmail request was not understood.')
        try:
            backend = keystore.WinCredBackend()
            vault = gmail_oauth.GmailVault(backend)
            manager = getattr(self, '_gmail_connector', None)
            if manager is None:
                manager = gmail_oauth.GmailConnector(self, vault=vault)
                self._gmail_connector = manager
            action = body['action']
            # v1.1.20 (D99 row 7): CJ's own click on an exact, unexpired preview (or on Undo) runs it. The
            # permanent off switch is gone; the preview digest, expiry, account and once-only journal stay.
            ident = body.get('account_id')
            if action == 'mail_rules_switch':  # D159: CJ's switch for the confirmed mail rules (cj_gui only)
                return self.mail_rules_switch(body)
            if action == 'watch_rules':  # the inbox-watcher's rules: CJ edits them here, nobody else
                if set(body) != {'action', 'values'} or not isinstance(body['values'], dict): raise ValueError()
                from jarvis_engine import mail_watch
                try:
                    with self._store().connect() as conn:
                        saved = mail_watch.save_rules(conn, actionlog.ActionLog(conn, self.tree.nodes()), body['values'], 'cj_gui')
                except ValueError as ex:
                    raise RuntimeRefused(400, str(ex)[:200] or 'Those rules were not saved.')
                return {'ok': True, 'rules': saved, 'message': 'Inbox-watcher rules saved.'}
            if action == 'scan_start':
                if set(body) != {'action','account_id'} or not isinstance(ident,str) or not re.fullmatch(r'[a-f0-9]{32}',ident): raise ValueError()
                with self._gmail_scan_lock:
                    prior=self._gmail_scan_jobs.get(ident)
                    if prior and prior.get('status') in ('queued','scanning'):
                        return {'ok':True,'scan_id':prior['scan_id'],'status':prior['status'],'message':'A Gmail scan is already running for this account.'}
                    scan_id=secrets.token_hex(12);cancel=threading.Event()
                    with self._store().connect() as conn:
                        raw=availability._get(conn,'gmail_preferences')
                    prefs=json.loads(raw) if raw else {'scan_limit':10}
                    job={'scan_id':scan_id,'account_id':ident,'status':'queued','stage':'queued','scanned':0,
                         'total':prefs['scan_limit'],'candidates':[],'cancel':cancel,'thread':None}
                    self._gmail_scan_jobs[ident]=job
                def progress(snapshot):
                    with self._gmail_scan_lock:
                        if self._gmail_scan_jobs.get(ident) is job: job.update(snapshot)
                def work():
                    triage=None
                    try:
                        with self._gmail_scan_lock: job.update(status='scanning',stage='connecting')
                        triage=manager.triage(ident,cancel=cancel,progress_callback=progress)
                        rows=triage.list_candidates(prefs['scan_limit'])
                        with self._gmail_scan_lock: job.update(status='complete',stage='complete',scanned=len(rows),total=len(rows),candidates=rows)
                    except Exception:
                        if triage:
                            try: snapshot=triage.finish_scan('cancelled' if cancel.is_set() else 'error','Scan cancelled; no messages changed.' if cancel.is_set() else 'Scan failed. Retry; no messages changed.')
                            except Exception: snapshot={}
                        else: snapshot={}
                        with self._gmail_scan_lock: job.update(snapshot,status='cancelled' if cancel.is_set() else 'error',stage='cancelled' if cancel.is_set() else 'error',explanation='Scan cancelled; no messages changed.' if cancel.is_set() else 'Scan failed. Retry; no messages changed.')
                    finally:
                        if triage: triage.close()
                thread=threading.Thread(target=work,name='jarvis-gmail-scan',daemon=True);job['thread']=thread;thread.start()
                return {'ok':True,'scan_id':scan_id,'status':'queued','message':'Bounded Gmail scan started; no messages will be changed.'}
            if action == 'cancel_scan':
                if set(body) != {'action','account_id','scan_id'} or not isinstance(ident,str): raise ValueError()
                with self._gmail_scan_lock:
                    job=self._gmail_scan_jobs.get(ident)
                    if not job or job.get('scan_id')!=body['scan_id']: raise ValueError('That scan is no longer active.')
                    if job.get('status') in ('queued','scanning'): job['cancel'].set()
                    return {'ok':True,'status':'cancelling' if job['cancel'].is_set() else job['status'],'message':'Cancellation requested; no message changes are part of scanning.'}
            if action == 'sender_rules':
                if set(body) != {'action', 'account_id', 'values'} or not isinstance(body['values'], dict): raise ValueError()
                if not isinstance(ident, str) or not re.fullmatch(r'[a-f0-9]{32}', ident): raise ValueError()
                manager._account(ident)
                vals = body['values']
                groups = ('allowlist', 'blocklist', 'never_spam')
                if set(vals) != set(groups): raise ValueError()
                normalized = {}
                for group in groups:
                    entries = vals[group]
                    if not isinstance(entries, list) or len(entries) > 100: raise ValueError()
                    clean = []
                    for address in entries:
                        if not isinstance(address, str) or len(address) > 254 or not re.fullmatch(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", address): raise ValueError()
                        clean.append(address.lower())
                    normalized[group] = sorted(set(clean))
                with self._store().connect() as conn:
                    availability._put(conn, 'gmail_sender_rules:' + ident, json.dumps(normalized, sort_keys=True))
                    actionlog.ActionLog(conn, self.tree.nodes()).write('setting', 'jarvis', 'cj_gui',
                        code='gmail_sender_rules_saved', detail='local sender categories')
                return {'ok': True, 'sender_rules': normalized, 'message': 'Local Gmail sender rules saved.'}
            if action == 'save_client':
                if set(body) != {'action', 'account_id', 'label', 'client_id', 'revision', 'client_secret'}:
                    raise ValueError('Exact Gmail configuration fields required')
                values = {'id': ident, 'label': body['label'], 'client_id': body['client_id'],
                          'permissions': {k: k == 'read' for k in accounts.SCOPES}, 'revision': body['revision']}
                if not body['client_secret'] and (not ident or not vault.read(ident, 'client')):
                    raise ValueError('Add the Google Desktop client secret before saving')
                pending_states = []
                with self._store().connect() as conn:
                    log = actionlog.ActionLog(conn, self.tree.nodes())
                    if ident:
                        pending_states = [row[0] for row in conn.execute(
                            "SELECT state_hash FROM google_connection WHERE account_id=? AND used=0", (ident,))]
                    ident = accounts.save(conn, log, values, 'cj_gui')
                    if body['account_id']:
                        vault.remove(ident, 'tokens')
                    email_map = json.loads(availability._get(conn, 'gmail_account_emails') or '{}')
                    email_map.pop(ident, None)
                    availability._put(conn, 'gmail_account_emails', json.dumps(email_map))
                for state_hash in pending_states:
                    vault.remove_verifier(state_hash)
                if body['client_secret']:
                    vault.set_client_secret(ident, body['client_secret'])
                elif not vault.read(ident, 'client'):
                    raise ValueError('Add the Google Desktop client secret before connecting')
                return {'ok': True, 'account_id': ident, 'message': 'Gmail client configuration stored in Windows Credential Manager.'}
            if action == 'preferences':
                if set(body) != {'action', 'values'} or not isinstance(body['values'], dict): raise ValueError()
                vals = body['values']
                if set(vals) != {'scan_limit', 'confidence_threshold', 'confirm_before_trash', 'undo_enabled'}:
                    raise ValueError()
                if type(vals['scan_limit']) is not int or not 1 <= vals['scan_limit'] <= 25:
                    raise ValueError('Scan limit must be 1 to 25')
                if type(vals['confidence_threshold']) not in (int, float) or not 0 <= vals['confidence_threshold'] <= 1:
                    raise ValueError('Confidence threshold must be between 0 and 1')
                if vals['confirm_before_trash'] is not True or type(vals['undo_enabled']) is not bool:
                    raise ValueError('Confirmation before moving messages to Trash is always required')
                with self._store().connect() as conn:
                    availability._put(conn, 'gmail_preferences', json.dumps(vals))
                    actionlog.ActionLog(conn, self.tree.nodes()).write('setting', 'jarvis', 'cj_gui',
                        code='gmail_preferences', detail='bounded scan and confirmation')
                return {'ok': True, 'preferences': vals, 'message': 'Gmail preferences saved.'}
            if action in ('connect', 'reconnect'):
                if set(body) != {'action', 'account_id'}: raise ValueError()
                if action == 'reconnect':
                    old = manager.disconnect(ident)
                    with self._store().connect() as conn:
                        actionlog.ActionLog(conn, self.tree.nodes()).write('setting', 'jarvis', 'cj_gui',
                            code='gmail_disconnected_for_reconnect', detail='revoked' if old['revoked'] else 'revocation_unconfirmed')
                    result = manager.connect(ident, reconnect=True)
                    result['previous_authorization_revoked'] = old['revoked']
                    if not old['revoked']:
                        result['message'] += ' Google did not confirm revocation of the previous grant.'
                    return result
                return manager.connect(ident)
            if action == 'disconnect':
                if set(body) != {'action', 'account_id'}: raise ValueError()
                result = manager.disconnect(ident)
                with self._store().connect() as conn:
                    actionlog.ActionLog(conn, self.tree.nodes()).write('setting', 'jarvis', 'cj_gui',
                        code='gmail_disconnected', detail='revoked' if result['revoked'] else 'revocation_unconfirmed')
                return result
            if action in ('connect_calendar', 'reconnect_calendar'):
                # Calendar's own incremental consent; the Gmail connection is untouched either way.
                if set(body) != {'action', 'account_id'}: raise ValueError()
                with self._store().connect() as conn:
                    accounts.set_calendar_permission(conn, actionlog.ActionLog(conn, self.tree.nodes()),
                                                     ident, True, 'cj_gui', vault=vault)
                self._calendar_session = None  # a fresh connection gets a fresh service
                result = manager.connect(ident, purpose='calendar')
                result['message'] = ("Finish Google's browser consent for Calendar, then return to Jarvis. "
                                     "This consent is separate from Gmail's and asks only for calendar events.")
                return result
            if action == 'disconnect_calendar':
                if set(body) != {'action', 'account_id'}: raise ValueError()
                result = manager.disconnect_calendar(ident)
                self._calendar_session = None
                with self._store().connect() as conn:
                    actionlog.ActionLog(conn, self.tree.nodes()).write('setting', 'jarvis', 'cj_gui',
                        code='calendar_disconnected', detail='revoked' if result['revoked'] else 'revocation_unconfirmed')
                return result
            if action == 'test':
                if set(body) != {'action', 'account_id'}: raise ValueError()
                triage = manager.triage(ident)
                try:
                    address = triage.identity()
                    with self._store().connect() as conn:
                        email_map = json.loads(availability._get(conn, 'gmail_account_emails') or '{}')
                        email_map[ident] = address
                        availability._put(conn, 'gmail_account_emails', json.dumps(email_map))
                    return {'ok': True, 'account': address, 'message': 'Gmail connection test passed.'}
                finally: triage.close()
            if action == 'scan':
                if set(body) != {'action', 'account_id'}: raise ValueError()
                with self._store().connect() as conn:
                    raw = availability._get(conn, 'gmail_preferences')
                prefs = json.loads(raw) if raw else {'scan_limit': 10, 'confidence_threshold': 0.9}
                triage = manager.triage(ident)
                try:
                    rows = triage.list_candidates(prefs['scan_limit'])
                    return {'ok': True, 'candidates': rows, 'account': triage.identity(),
                            'message': 'Preview candidates and select messages before any Trash action.'}
                finally: triage.close()
            if action == 'preview':
                if set(body) not in ({'action', 'account_id', 'ordered_ids'},{'action','account_id','ordered_ids','actions'}): raise ValueError()
                triage = manager.triage(ident)
                try: return {'ok': True, 'proposal': triage.get_preview(body['ordered_ids'],body.get('actions'))}
                finally: triage.close()
            if action == 'confirm':
                if set(body) != {'action', 'account_id', 'proposal_id', 'digest', 'ordered_ids', 'account'}: raise ValueError()
                triage = manager.triage(ident)
                try:
                    return {'ok': True, 'operation': triage.trash_confirmed(body['account'], body['proposal_id'], body['digest'], body['ordered_ids'])}
                finally: triage.close()
            if action == 'undo':
                if set(body) != {'action', 'account_id', 'operation_id', 'proposal_digest'}: raise ValueError()
                triage = manager.triage(ident)
                try: return {'ok': True, 'operation': triage.untrash_operation(triage.identity(), body['operation_id'], body['proposal_digest'])}
                finally: triage.close()
            if action == 'undo_messages':  # v1.1.20 slice 6: undo some messages of one batch
                if set(body) != {'action', 'account_id', 'operation_id', 'proposal_digest', 'message_ids'}: raise ValueError()
                if not isinstance(body['message_ids'], list) or not 1 <= len(body['message_ids']) <= 25: raise ValueError()
                triage = manager.triage(ident)
                try: return {'ok': True, 'operation': triage.untrash_operation(triage.identity(), body['operation_id'], body['proposal_digest'], only_ids=body['message_ids'])}
                finally: triage.close()
            if action == 'undo_run':  # v1.1.26 (D128): CJ undoes every batch one agent run made (exact label restore)
                if set(body) != {'action', 'account_id', 'agent', 'task_id'}: raise ValueError()
                if type(body['task_id']) is not int or not isinstance(body['agent'], str) or not 1 <= len(body['agent']) <= 64: raise ValueError()
                triage = manager.triage(ident)
                try: return {'ok': True, 'operations': triage.undo_task(triage.identity(), body['agent'], body['task_id'])}
                finally: triage.close()
            raise ValueError('Unsupported Gmail action')
        except gmail_oauth.OAuthRefused as ex:
            raise RuntimeRefused(409, str(ex))
        except keystore.KeyStoreUnavailable:
            raise RuntimeRefused(409, 'Windows Credential Manager is unavailable; no credential was read or changed.')
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Gmail request was refused or could not be completed. Review the connection and try again.')

    def provider_credentials(self, body=None):
        from jarvis_engine import actionlog, keystore, provider_credentials
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        vault = provider_credentials.ProviderVault(keystore.WinCredBackend())
        try:
            with self._store().connect() as conn:
                if body is None:
                    return {'credentials': provider_credentials.listing(conn, vault)}
                if not isinstance(body, dict): raise ValueError()
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if body.get('action') == 'save':
                    ident = provider_credentials.save(conn, log, body.get('values'), 'cj_gui', vault)
                    return {'ok': True, 'id': ident, 'message': 'Credential saved in Windows Credential Manager.'}
                if body.get('action') == 'test' and set(body) == {'action', 'id'}:
                    return {'ok': provider_credentials.test(conn, body['id'], vault), 'message': 'Credential lookup succeeded.'}
                if body.get('action') == 'remove' and set(body) == {'action', 'id'}:
                    provider_credentials.remove(conn, log, body['id'], 'cj_gui', vault)
                    return {'ok': True, 'message': 'Credential removed.'}
                raise ValueError()
        except keystore.KeyStoreUnavailable:
            raise RuntimeRefused(409, 'Windows Credential Manager is unavailable; no credential was read or changed.')
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Credential request was refused or could not be completed.')

    def send_cards(self, body=None):
        """v1.1.20 s3 item 6: the agents' send proposals. GET lists them (exact recipients, subject, body,
        attachments, digest, expiry); POST {"action": "confirm", "id", "digest"} is CJ's click that sends that
        one card once; {"action": "reject", "id"} closes it. v1.1.36 (D153): GET also lists the emails Jarvis sent
        to CJ's own address on its own (time, agent, task, subject; never the body) and CJ's "Auto-send to me"
        setting; POST {"action": "auto_send_settings", "enabled", "per_run"} is CJ's click that changes it."""
        from jarvis_engine import actionlog, self_send, send_cards
        from jarvis_engine.gmail_workflows import GmailAccess
        if not self.connected:
            raise RuntimeRefused(409, 'Engine not connected.')
        try:
            with self._store().connect() as conn:
                if body is None:
                    return {'connected': True, 'cards': send_cards.listing(conn), 'auto_send': self_send.settings(conn),
                            'auto_sends': [{k: r[k] for k in ('ts', 'agent', 'task_id', 'kind', 'subject', 'size', 'status')}
                                           for r in self_send.journal(conn)]}
                if not isinstance(body, dict):
                    raise ValueError()
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if body.get('action') == 'auto_send_settings' and set(body) == {'action', 'enabled', 'per_run'}:
                    values = self_send.save_settings(conn, log, {'enabled': body['enabled'], 'per_run': body['per_run']},
                                                     'cj_gui')
                    return {'ok': True, 'auto_send': values,
                            'message': 'Auto-send to me is %s.' % ('on' if values['enabled'] else 'off')}
                if body.get('action') == 'confirm' and set(body) == {'action', 'id', 'digest'}:
                    access = getattr(self, '_send_gmail_access', None) or GmailAccess(self.home, self.allowed_base, self.resolver)
                    return {'ok': True, 'card': send_cards.confirm(conn, log, access, body['id'], body['digest'], 'cj_gui'),
                            'message': 'Sent.'}
                if body.get('action') == 'reject' and set(body) == {'action', 'id'}:
                    return {'ok': True, 'card': send_cards.reject(conn, log, body['id'], 'cj_gui'), 'message': 'Closed; nothing was sent.'}
                raise ValueError()
        except send_cards.SendRefused as ex:
            raise RuntimeRefused(409, str(ex))
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Send request was refused or could not be completed; nothing was sent.')

    def mcp(self, body=None):
        """v1.1.37 (D154): the MCP servers page. GET lists servers, tools, MCP grants and recent calls (no env values,
        no arguments or results). POST is CJ's own click (actor cj_gui), one action per exact key set: add_server,
        remove_server, private_ok, timeout, refresh, approve, grant, revoke."""
        from jarvis_engine import actionlog, grants, mcp_registry
        if not self.connected:
            raise RuntimeRefused(409, 'Engine not connected.')
        keysets = {'add_server': {'action', 'spec'}, 'remove_server': {'action', 'name'},
                   'private_ok': {'action', 'name', 'value'}, 'timeout': {'action', 'name', 'seconds'},
                   'refresh': {'action', 'name'}, 'approve': {'action', 'name', 'tools', 'digests'},
                   'grant': {'action', 'agent', 'server', 'tool', 'per_hour', 'per_day'},
                   'revoke': {'action', 'agent', 'server', 'tool'}}
        try:
            with self._store().connect() as conn:
                if body is None:
                    return {'connected': True, **mcp_registry.overview(conn)}
                if not isinstance(body, dict) or keysets.get(body.get('action')) != set(body):
                    raise ValueError()
                log = actionlog.ActionLog(conn, self.tree.nodes())
                act, who = body['action'], 'cj_gui'
                if act == 'add_server':
                    if not isinstance(body['spec'], dict):
                        raise ValueError()
                    mcp_registry.add_server(conn, log, body['spec'], who)
                    message = 'Server added. Use Check tools to list its tools.'
                elif act == 'remove_server':
                    mcp_registry.remove_server(conn, log, body['name'], who)
                    message = 'Server removed (kept in the list as removed).'
                elif act == 'private_ok':
                    mcp_registry.set_private_ok(conn, log, body['name'], body['value'], who)
                    message = 'Private-OK is now %s.' % ('on' if body['value'] else 'off')
                elif act == 'timeout':
                    mcp_registry.set_timeout(conn, log, body['name'], body['seconds'], who)
                    message = 'Timeout saved.'
                elif act == 'refresh':
                    res = mcp_registry.refresh(conn, log, body['name'], who)
                    message = 'Checked tools: %d new, %d changed, %d gone.' % tuple(
                        len((res or {}).get(k) or []) for k in ('new', 'changed', 'gone'))
                elif act == 'approve':
                    done = mcp_registry.approve(conn, log, body['name'], body['tools'], who, digests=body['digests'])
                    message = 'Approved %d tool(s) as they are listed now.' % len(done)
                elif act == 'grant':
                    mcp_registry.grant_tool(conn, log, body['agent'], body['server'], body['tool'], who,
                                            per_hour=body['per_hour'], per_day=body['per_day'])
                    message = 'Granted %s/%s to %s.' % (body['server'], body['tool'], body['agent'])
                else:
                    mcp_registry.revoke_tool(conn, log, body['agent'], body['server'], body['tool'], who)
                    message = 'Grant revoked.'
                return {'ok': True, 'message': message, **mcp_registry.overview(conn)}
        except mcp_registry.McpRefused as ex:
            raise RuntimeRefused(409, 'MCP request refused (%s); nothing was changed.' % ex.code)
        except grants.GrantRefused as ex:
            raise RuntimeRefused(409, 'MCP grant refused (%s): %s' % (ex.code, getattr(ex, 'detail', '') or ''))
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'MCP request was refused or could not be completed.')

    def memory_facts(self, body=None, view="current", q="", card_id=None):
        """v1.1.38 (F2): the Memory facts page. GET lists facts of one view (current, pending, history; `q` filters by text,
        a search when given) with the pending count; `card_id` returns one card. POST is CJ's own click (actor cj_gui),
        one action per exact key set: approve, approve_edit, reject, close, edit, add_anyway, add."""
        from jarvis_engine import actionlog, memory_facts as mf, permissions
        if not self.connected:
            raise RuntimeRefused(409, 'Engine not connected.')
        keysets = {'approve': {'action', 'id', 'digest'}, 'approve_edit': {'action', 'id', 'digest', 'text'},
                   'reject': {'action', 'id', 'digest'}, 'close': {'action', 'id', 'digest'},
                   'edit': {'action', 'id', 'digest', 'text'}, 'add_anyway': {'action', 'id', 'digest'},
                   'add': {'action', 'text'}}
        try:
            with self._store().connect() as conn:
                def pending():
                    return conn.execute("SELECT COUNT(*) FROM memory_fact WHERE status = 'proposed'").fetchone()[0]
                if body is None:
                    if card_id is not None:
                        c = mf.card(conn, card_id)
                        if c is None:
                            raise mf.MemoryRefused('unknown')
                        return {'connected': True, 'card': c}
                    if view not in mf.VIEWS or not isinstance(q, str) or len(q) > 200:
                        raise mf.MemoryRefused('bad_view')
                    if q.strip():
                        scope = {'current': 'current', 'pending': 'pending', 'history': 'all'}[view]
                        rows = mf.search(conn, q, scope=scope, limit=50)
                        if view == 'history':
                            rows = [r for r in rows if r['status'] != 'proposed' and not (r['status'] == 'accepted' and r['valid_to'] is None)]
                    else:
                        rows = mf.list_facts(conn, view, '', 100)
                    return {'connected': True, 'view': view, 'facts': [mf.card(conn, r['id']) for r in rows],
                            'pending_count': pending()}
                if not isinstance(body, dict) or keysets.get(body.get('action')) != set(body):
                    raise ValueError()
                log = actionlog.ActionLog(conn, self.tree.nodes())
                act, who = body['action'], 'cj_gui'
                if act == 'add':
                    if not isinstance(body['text'], str):
                        raise ValueError()
                    mf.add_cj(conn, log, body['text'], permissions.Approval('memory_write', who, 'new', mf.text_digest(body['text'])))
                    message = 'Fact added.'
                else:
                    fid, digest = body['id'], body['digest']
                    if type(fid) is not int or not isinstance(digest, str):
                        raise ValueError()
                    ap = permissions.Approval('memory_write', who, str(fid), digest)
                    if act == 'approve':
                        mf.approve(conn, log, fid, digest, ap)
                        message = 'Approved.'
                    elif act == 'approve_edit':
                        mf.approve(conn, log, fid, digest, ap, edited_text=body['text'])
                        message = 'Approved with your wording.'
                    elif act == 'reject':
                        mf.reject(conn, log, fid, digest, ap)
                        message = 'Rejected.'
                    elif act == 'close':
                        mf.close(conn, log, fid, digest, ap)
                        message = 'Closed; it stays in History.'
                    elif act == 'edit':
                        mf.edit(conn, log, fid, digest, ap, body['text'])
                        message = 'Saved as a new fact; the old one is in History.'
                    else:
                        mf.add_anyway(conn, log, fid, digest, ap)
                        message = 'Added as a new card for you to approve.'
                return {'ok': True, 'message': message, 'pending_count': pending()}
        except mf.MemoryRefused as ex:
            raise RuntimeRefused(409, 'Memory request refused (%s); nothing was changed.' % ex.code)
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Memory request was refused or could not be completed.')

    def providers(self, body=None):
        """Settings → AI Brains & Providers: the runtime provider registry, keys (vault only) and
        brain-role routing. Every change is CJ's own click on this local page; keys go straight to
        Windows Credential Manager and are never returned."""
        from jarvis_engine import actionlog, brain_providers, keystore
        if not self.connected:
            raise RuntimeRefused(409, 'Engine not connected.')
        backend = getattr(self, '_providers_backend', None) or keystore.WinCredBackend()
        try:
            with self._store().connect() as conn:
                if body is None:
                    return dict(brain_providers.listing(conn, backend), connected=True)
                if not isinstance(body, dict) or not isinstance(body.get('action'), str):
                    raise ValueError()
                log = actionlog.ActionLog(conn, self.tree.nodes())
                action = body['action']
                if action == 'save':
                    ident = brain_providers.save(conn, log, body.get('values'), 'cj_gui')
                    return {'ok': True, 'id': ident, 'message': 'Provider saved.'}
                if action == 'set_key' and set(body) == {'action', 'id', 'secret'}:
                    brain_providers.set_secret(conn, log, body['id'], body['secret'], 'cj_gui', backend)
                    return {'ok': True, 'message': 'The key is stored in Windows Credential Manager. '
                                                   'It is never shown again; use Replace key to rotate it.'}
                if action == 'enable' and set(body) == {'action', 'id', 'on'}:
                    brain_providers.set_enabled(conn, log, body['id'], body['on'], 'cj_gui')
                    return {'ok': True, 'message': 'Provider %s.' % ('enabled' if body['on'] else 'disabled')}
                if action == 'remove' and set(body) == {'action', 'id'}:
                    brain_providers.remove(conn, log, body['id'], 'cj_gui', backend)
                    return {'ok': True, 'message': 'Provider and its saved key were removed.'}
                if action == 'test' and set(body) == {'action', 'id'}:
                    transport = getattr(self, '_providers_transport', None)
                    if transport is None:
                        from jarvis_engine import production
                        transport = production.hosted_transport()
                    out = brain_providers.test_connection(conn, log, body['id'], transport, backend, 'cj_gui')
                    return {'ok': out['ok'], 'models': out['models'],
                            'message': 'Connection test passed.' if out['ok'] else
                                       brain_providers.FAILURE_WORDS.get(out['why'], 'Connection test failed.')}
                if action == 'set_role' and set(body) == {'action', 'role', 'values'}:
                    brain_providers.set_role(conn, log, body['role'], body['values'], 'cj_gui')
                    return {'ok': True, 'message': 'Role routing saved.'}
                if action == 'local_only' and set(body) == {'action', 'on'}:
                    brain_providers.set_local_only(conn, log, bool(body['on']), 'cj_gui')
                    return {'ok': True, 'message': 'Local-only mode %s.' % ('on' if body['on'] else 'off')}
                if action == 'hosted_enabled' and set(body) == {'action', 'on'}:
                    brain_providers.set_hosted_enabled(conn, log, bool(body['on']), 'cj_gui')
                    return {'ok': True, 'message': 'Hosted providers %s.' % ('enabled' if body['on'] else 'disabled')}
                raise ValueError()
        except brain_providers.ProvidersRefused as ex:
            raise RuntimeRefused(409, ex.detail or {'not_cj': 'Only you may do that.',
                                                     'unknown_provider': 'That provider was not found.',
                                                     'no_key': 'Save the provider API key first.',
                                                     'bad_secret': 'Enter the provider API key.',
                                                     'vault_error': 'The saved key could not be removed; nothing was deleted.',
                                                     'acknowledge_remote': 'Confirm you trust this internet endpoint first.',
                                                     'bad_endpoint': 'That base URL is not allowed.',
                                                     }.get(ex.code, 'That provider change is not allowed.'))
        except keystore.KeyStoreUnavailable:
            raise RuntimeRefused(409, 'Windows Credential Manager is unavailable; no key was read or changed.')
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, 'Provider request was refused or could not be completed.')

    def gmail_history(self, account_id):
        from jarvis_engine import gmail_oauth, keystore
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        try:
            manager = getattr(self, '_gmail_connector', None)
            if manager is None:
                manager = gmail_oauth.GmailConnector(self)
                self._gmail_connector = manager
            triage = manager.triage(account_id)
            try:
                triage.reconcile_pending()  # an agent batch an interrupted run left behind is settled from Gmail first
                # v1.1.26 r2 (audit finding 1): sender/subject read live from Gmail for display, never journaled
                return {'operations': triage.display_details(triage.operation_history(100))}
            finally: triage.close()
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused, gmail_oauth.OAuthRefused, keystore.KeyStoreUnavailable):
            raise RuntimeRefused(409, 'Gmail operation history is unavailable.')

    def gmail_proposals(self, account_id):
        """v1.1.20: previews still waiting for CJ's click (made in Gmail Review or proposed by an agent),
        newest first; expired and already-confirmed ones are left out."""
        from jarvis_engine import gmail_oauth, keystore
        import time as _time
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        try:
            manager = getattr(self, '_gmail_connector', None)
            if manager is None:
                manager = gmail_oauth.GmailConnector(self)
                self._gmail_connector = manager
            triage = manager.triage(account_id)
            try:
                now = _time.time()
                rows = [p for key, p in triage.proposals.items() if key not in triage.operations and p['expires'] > now]
                return {'proposals': sorted(rows, key=lambda p: p['created'], reverse=True)[:20]}
            finally: triage.close()
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused, gmail_oauth.OAuthRefused, keystore.KeyStoreUnavailable):
            raise RuntimeRefused(409, 'Waiting Gmail proposals are unavailable.')

    def gmail_watch_rules(self):
        from jarvis_engine import mail_watch
        if not self.connected: raise RuntimeRefused(409, 'Engine not connected.')
        with self._store().connect() as conn:
            return {'rules': mail_watch.rules(conn), 'labels': mail_watch.LABELS}

    def gmail_scan_status(self,account_id,scan_id=None):
        from jarvis_engine import gmail_oauth,keystore
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        if not re.fullmatch(r'[a-f0-9]{32}',account_id or '') or scan_id and not re.fullmatch(r'[a-f0-9]{24}',scan_id):raise RuntimeRefused(404,'Gmail scan was not found.')
        with self._gmail_scan_lock:
            job=self._gmail_scan_jobs.get(account_id)
            if job and (not scan_id or job.get('scan_id')==scan_id):
                return {k:job.get(k) for k in ('scan_id','status','stage','scanned','total','candidates','explanation')}
        manager=getattr(self,'_gmail_connector',None)
        try:
            if manager is None:manager=gmail_oauth.GmailConnector(self);self._gmail_connector=manager
            triage=manager.triage(account_id)
            try:
                result=triage.scan_status()
                if scan_id and result.get('scan_id')!=scan_id:raise RuntimeRefused(404,'Gmail scan was not found.')
                return result
            finally:triage.close()
        except RuntimeRefused:raise
        except Exception:raise RuntimeRefused(409,'Gmail scan status is unavailable.')

    def close(self):
        from jarvis_engine import voice
        voice.shutdown()  # D159: the local voice worker never outlives the page server
        with self._gmail_scan_lock:
            jobs=list(self._gmail_scan_jobs.values())
            for job in jobs:
                if job.get('status') in ('queued','scanning'):job['cancel'].set()
        for job in jobs:
            thread=job.get('thread')
            if thread and thread.is_alive():thread.join(47)
        manager = getattr(self, '_gmail_connector', None)
        if manager is not None:
            manager.close()

    def useful_now(self, read_only=False):
        from jarvis_engine import availability as av, local_context_mcp, useful_now
        from . import telemetry
        stamp = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        if not self.connected:return {'cards': [], 'connected': False, 'state':'offline', 'sources':{}, 'generated_at':stamp}
        try:
            with self._store().connect() as conn:
                now = dt.datetime.now().astimezone()
                cards = useful_now.evaluate(useful_now.local_evidence(conn), now=now,
                                             quiet=av.quiet(conn, now.timestamp()))
                for card in cards:
                    card.update(source="JARVIS local activity", timestamp=card["evidence_ts"],
                                state="stale" if card["stale"] else "current")
                    if card.get("kind") == "service":
                        card["next_action"], card["drawer"] = "Inspect Health", "health"
                    elif card.get("kind") == "approval":
                        card["next_action"], card["drawer"] = "Review pending item", "notify"
                personal = personal_task_store.list_tasks(conn, "all", maintain=not read_only)
                candidates = [t for t in personal if t["status"] in ("open", "snoozed")]
                candidates.sort(key=lambda t: (not t.get("overdue", False), t.get("due_utc") or "9999", t["created_at"]))
                if candidates:
                    task = candidates[0]
                    overdue = task.get("overdue", False)
                    cards.insert(0,{"key":"personal_task:"+task["id"],"kind":"personal_task",
                        "why":"Overdue task" if overdue else "Today's task" if task.get("due_utc") and
                            dt.datetime.fromisoformat(task["due_utc"].replace("Z","+00:00")).astimezone().date()==now.date()
                            else "Next reminder" if task.get("due_utc") else "Personal task",
                        "evidence_ts":task["updated_at"],"timestamp":task["updated_at"],"source":"Personal tasks",
                        "affected_item":task["title"],"state":"overdue" if overdue else task["status"],
                        "stale":False,"next_action":"Open task","approval_required":False,"drawer":"board","task_id":task["id"]})
                health=self.monitor_health()
                provider=getattr(self,"telemetry_provider",None)
                snapshot=provider.snapshot(self.monitor_settings()) if provider is not None else {"state":"unavailable","sampled_at":None}
                warnings=telemetry.actionable_warnings(snapshot,health)
                if health.get("state") == "unhealthy" and not any(w.get("key")=="jarvis_unhealthy" for w in warnings):
                    failed=[c["name"] for c in health.get("components",[]) if c.get("state")=="unhealthy"]
                    cards.append({"key":"health_unhealthy","kind":"warning","why":"JARVIS components need attention: %s."%", ".join(failed[:4]),
                        "evidence_ts":health.get("timestamp") or stamp,"timestamp":health.get("timestamp") or stamp,
                        "source":"JARVIS health","affected_item":", ".join(failed[:4]),"state":"critical","stale":False,
                        "next_action":"Open Health","approval_required":False,"drawer":"health"})
                elif health.get("state") == "unavailable":
                    cards.append({"key":"health_unavailable","kind":"source_state","why":"JARVIS component health is unavailable.",
                        "evidence_ts":health.get("timestamp") or stamp,"timestamp":health.get("timestamp") or stamp,
                        "source":"JARVIS health","affected_item":"Component status","state":"unavailable","stale":False,
                        "next_action":"Open Health","approval_required":False,"drawer":"health"})
                for warning in warnings:
                    cards.append({"key":"warning:"+warning["key"],"kind":"warning","why":warning["message"],
                        "evidence_ts":warning["timestamp"],"timestamp":warning["timestamp"],"source":"System Monitor",
                        "affected_item":warning["key"],"state":warning["severity"],"stale":snapshot.get("state")=="stale",
                        "next_action":"Open System Monitor" if warning["action"]=="monitor" else "Open Health",
                        "approval_required":False,"drawer":"monitor" if warning["action"]=="monitor" else "health"})
                sources={"monitor":snapshot.get("state","unavailable"),"health":health.get("state","unavailable"),
                         "tasks":"current","local_context":"disabled","connectors":"unavailable","storage":"empty"}
                if snapshot.get("state") in ("unavailable","degraded","stale"):
                    cards.append({"key":"monitor_state:"+snapshot["state"],"kind":"source_state",
                        "why":"System telemetry is %s."%snapshot["state"],"evidence_ts":snapshot.get("sampled_at") or stamp,
                        "timestamp":snapshot.get("sampled_at") or stamp,"source":"System Monitor","affected_item":"Host telemetry",
                        "state":snapshot["state"],"stale":snapshot["state"]=="stale","next_action":"Open System Monitor",
                        "approval_required":False,"drawer":"monitor"})
                context=local_context_mcp.Context(conn,watcher=self.watcher_summary())
                conn_settings=local_context_mcp.load_settings(conn)
                if conn_settings["sources"].get("storage"):
                    storage=context.call("storage_warnings",{})
                    sources["storage"]=storage["state"]
                    for row in storage["data"][:1]:
                        cards.append({"key":"context_storage:"+str(row.get("folder","local")),"kind":"storage_warning",
                            "why":"Storage space is low for a configured Local Context folder.","evidence_ts":storage["timestamp"],
                            "timestamp":storage["timestamp"],"source":row.get("source","Local Context"),
                            "affected_item":row.get("folder","Configured folder"),"state":"warning","stale":False,
                            "next_action":"Review System Monitor storage","approval_required":False,"drawer":"monitor"})
                    if storage["state"] in ("unavailable","degraded","denied"):
                        cards.append({"key":"storage_source:"+storage["state"],"kind":"source_state","why":"Configured storage status is %s."%storage["state"],
                            "evidence_ts":storage["timestamp"],"timestamp":storage["timestamp"],"source":"Local Context storage",
                            "affected_item":"Storage diagnostics","state":storage["state"],"stale":storage["state"]=="stale",
                            "next_action":"Review Local Context settings","approval_required":False,"drawer":"settings"})
                if conn_settings["sources"].get("recent_files"):
                    local=context.call("recent_files",{})
                    sources["local_context"]=local["state"]
                    for row in local["data"][:1]:
                        cards.append({"key":"context_file:"+row["source"]+":"+row["name"],"kind":"local_context",
                            "why":"Recent local file","evidence_ts":row["modified_at"],"timestamp":row["modified_at"],
                            "source":row["source"],"affected_item":row["name"],"state":local["state"],"stale":local["state"]=="stale",
                            "next_action":"Review Local Context","approval_required":False,"drawer":"settings"})
                    if local["state"] in ("unavailable","degraded","denied","stale"):
                        cards.append({"key":"local_context_state:"+local["state"],"kind":"source_state","why":"Local Context is %s."%local["state"],
                            "evidence_ts":local["timestamp"],"timestamp":local["timestamp"],"source":"Local Context",
                            "affected_item":"Configured folders","state":local["state"],"stale":local["state"]=="stale",
                            "next_action":"Review Local Context settings","approval_required":False,"drawer":"settings"})
                if conn_settings["sources"].get("connectors"):
                    connector=context.call("connector_status",{})
                    sources["connectors"]=connector["state"]
                    statuses=[x.get("state") for x in connector["data"]]
                    if not statuses or any(x not in ("connected","ready","active") for x in statuses):
                        cards.append({"key":"connector_status","kind":"connector","why":"No connected account is ready, or a connector needs attention.",
                            "evidence_ts":connector["timestamp"],"timestamp":connector["timestamp"],"source":"Accounts & Connectors",
                            "affected_item":"Connector status","state":"empty" if not statuses else "attention","stale":False,
                            "next_action":"Review connector settings","approval_required":False,"drawer":"settings"})
                unique=[]; seen=set()
                for card in cards:
                    if card["key"] in seen: continue
                    seen.add(card["key"]); unique.append(card)
                # Preserve risk priority while limiting the dashboard to three actionable cards.
                order={"warning":0,"storage_warning":1,"personal_task":2,"service":3,"source_state":4,
                       "connector":5,"local_context":6,"approval":7,"task":8}
                unique.sort(key=lambda card:(0 if card.get("state")=="critical" else 1 if card.get("state")=="warning" else 2,
                                             order.get(card.get("kind"),9),card["key"]))
                wait_counts=aq.counts(conn)
                situation={"tasks":personal[:100],"waiting":{"review":int(wait_counts.get("ready_for_review",0)),
                    "service":int(wait_counts.get("waiting_for_ai",0))},"cards":unique[:30],
                    "next_move":({"title":unique[0].get("affected_item") or unique[0].get("next_action"),
                        "reason":unique[0].get("why"),"source":unique[0].get("source"),"timestamp":unique[0].get("timestamp"),
                        "state":unique[0].get("state"),"action":unique[0].get("next_action"),"drawer":unique[0].get("drawer")} if unique else None)}
                return {'cards':unique[:3],'situation':situation,'connected':True,'state':'current' if unique else 'empty',
                        'sources':sources,'generated_at':stamp}
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            return {'cards': [], 'connected': False,'state':'unavailable','sources':{},'generated_at':stamp}

    def personal_tasks(self, body=None, view="all", read_only=False):
        if not self.connected:
            raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    return {"tasks": personal_task_store.list_tasks(conn, view, maintain=not read_only), "settings": personal_task_store.settings(conn), "connected": True}
                if not isinstance(body, dict):
                    raise ValueError("Task request must be an object.")
                result = personal_task_store.act(conn, body)
                return {"result": result, "tasks": personal_task_store.list_tasks(conn, "all"), "settings": personal_task_store.settings(conn)}
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Personal tasks are unavailable.")

    def capture_items(self, body=None, status=None):
        from jarvis_engine import capture
        if not self.connected: raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    return {"connected": True, "state": "current", "items": capture.list_items(conn, status=status)}
                if not isinstance(body, dict): raise ValueError("Capture request is invalid.")
                if body.get("action") == "create" and set(body) in ({"action", "content", "category", "source", "project", "contact"},{"action", "content", "category", "source", "project", "contact", "contact_id"}):
                    item = capture.add(conn, {k: body[k] for k in ("content", "category", "source", "project", "contact")} | ({"contact_id":body["contact_id"]} if "contact_id" in body else {}))
                    return {"ok": True, "item": item}
                if body.get("action") == "update" and set(body) == {"action", "id", "values"}:
                    return {"ok": True, "item": capture.update(conn, body["id"], body["values"])}
                raise ValueError("Capture request is invalid.")
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Capture is temporarily unavailable.")

    def commitments_view(self, body=None, view="all"):
        from jarvis_engine import commitments
        if not self.connected: raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None: return {"connected":True,"state":"current","items":commitments.list_items(conn,view)}
                if not isinstance(body,dict): raise ValueError("Commitment request is invalid.")
                if body.get("action")=="create" and set(body)=={"action","values"}:
                    return {"ok":True,"item":commitments.add(conn,body["values"])}
                if body.get("action")=="update" and set(body)=={"action","id","values"}:
                    return {"ok":True,"item":commitments.update(conn,body["id"],body["values"])}
                raise ValueError("Commitment request is invalid.")
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,
                str(ex) if isinstance(ex,ValueError) else "Commitments are temporarily unavailable.")

    def contacts_view(self,body=None):
        from jarvis_engine import contacts
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    rows=contacts.list_items(conn)
                    for row in rows:row["recent_interactions"]=contacts.history(conn,row["id"],10)
                    return {"connected":True,"state":"current","items":rows}
                if not isinstance(body,dict):raise ValueError("Contact request is invalid.")
                if body.get("action")=="create" and set(body)=={"action","values","allow_duplicate"}:
                    return {"ok":True,"result":contacts.add(conn,body["values"],body["allow_duplicate"])}
                if body.get("action")=="update" and set(body)=={"action","id","values"}:
                    return {"ok":True,"contact":contacts.update(conn,body["id"],body["values"])}
                if body.get("action")=="interaction" and set(body)=={"action","id","values"}:
                    item=contacts.add_interaction(conn,body["id"],body["values"])
                    return {"ok":True,"interaction":item}
                raise ValueError("Contact request is invalid.")
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Contacts are temporarily unavailable.")

    def reply_drafts_view(self,body=None):
        from jarvis_engine import reply_drafts
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:return {"connected":True,"state":"fixture_only","provider":"fake","fixtures":reply_drafts.fixtures(),"drafts":reply_drafts.list_items(conn)}
                if not isinstance(body,dict):raise ValueError("Reply draft request is invalid.")
                if body.get("action")=="create" and set(body)=={"action","fixture_id","tone"}:
                    return {"ok":True,"draft":reply_drafts.create(conn,body["fixture_id"],body["tone"])}
                if body.get("action")=="update" and set(body)=={"action","id","values"}:
                    return {"ok":True,"draft":reply_drafts.update(conn,body["id"],body["values"])}
                if body.get("action")=="mark_ready" and set(body)=={"action","id","digest"}:
                    return {"ok":True,"draft":reply_drafts.mark_ready(conn,body["id"],body["digest"])}
                if body.get("action")=="discard" and set(body)=={"action","id","digest"}:
                    return {"ok":True,"draft":reply_drafts.discard(conn,body["id"],body["digest"])}
                if body.get("action")=="approve_local" and set(body)=={"action","id","digest"}:
                    return {"ok":True,"draft":reply_drafts.approve(conn,body["id"],body["digest"])}
                raise ValueError("Reply draft request is invalid.")
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Reply drafts are temporarily unavailable.")

    def idea_execution_view(self,body=None):
        from jarvis_engine import idea_execution
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    rows=idea_execution.list_with_history(conn)
                    return {"connected":True,"state":"current","stages":list(idea_execution.STAGES),"items":rows}
                if not isinstance(body,dict):raise ValueError("Idea request is invalid.")
                if body.get("action")=="create" and set(body)=={"action","values"}:
                    return {"ok":True,"result":idea_execution.create(conn,body["values"])}
                if body.get("action")=="update" and set(body)=={"action","id","values"}:
                    return {"ok":True,"item":idea_execution.update(conn,body["id"],body["values"])}
                if body.get("action")=="link_evidence" and set(body)=={"action","id","result"}:
                    hit=body["result"]
                    if not isinstance(hit,dict):raise ValueError("Choose a local Search result.")
                    evidence={"source":hit.get("source"),"source_id":hit.get("id"),"title":hit.get("title"),"timestamp":hit.get("timestamp") or "","snippet":hit.get("snippet"),"original":hit.get("original") or ""}
                    return {"ok":True,"result":idea_execution.link_search_evidence(conn,body["id"],evidence)}
                raise ValueError("Idea request is invalid.")
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Idea-to-Execution is temporarily unavailable.")

    def _brief_gmail(self, stamp):
        """v1.1.32 (D146): the newest Gmail brief, fetched now only when there is none yet; one older than
        BRIEF_FRESH_S is answered as it is while ONE background refresh runs (opening the Situation view no
        longer waits for Gmail)."""
        with self._brief_lock:
            have = self._brief
            if have is not None:
                if time.monotonic() - have[0] >= BRIEF_FRESH_S and not self._brief_refreshing:
                    self._brief_refreshing = True
                    threading.Thread(target=self._brief_refresh, name="jarvis-gmail-brief", daemon=True).start()
                return have[1]
        result = self._brief_gmail_now(stamp)
        with self._brief_lock:
            self._brief = (time.monotonic(), result)
        return result

    def _brief_refresh(self):
        try:
            result = self._brief_gmail_now(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
            with self._brief_lock:
                self._brief = (time.monotonic(), result)
        except Exception:  # the previous brief stays; the next open starts another refresh
            pass
        finally:
            with self._brief_lock:
                self._brief_refreshing = False

    def _brief_gmail_now(self, stamp):
        """Bounded, account-pinned Gmail facts; no workflow journal or mailbox writes."""
        from jarvis_engine.gmail_workflows import GmailAccess, GmailUnavailable
        access = getattr(self, "_brief_gmail_access", None) or GmailAccess(self.home, self.allowed_base, self.resolver)
        try:
            with self._store().connect() as conn:
                overview = access.overview(conn)
        except Exception:
            return {"state": "unavailable", "fetched_at": stamp, "accounts": [], "important_unread": [], "needs_reply": []}
        available_accounts = overview.get("accounts") or []
        ordered_accounts = ([a for a in available_accounts if a.get("state") == "connected"] +
                            [a for a in available_accounts if a.get("state") != "connected"])
        result = {"state": overview.get("state", "unavailable"), "fetched_at": stamp,
                  "accounts": [], "account_count": len(available_accounts),
                  "omitted_accounts": max(0, len(available_accounts)-2),
                  "important_unread": [], "needs_reply": []}
        for account_index, account in enumerate(ordered_accounts[:2], 1):
            ident = account.get("id")
            account_label = "Gmail account %d" % account_index
            status = {"id": ident, "label": account_label, "state": account.get("state"),
                      "reason": "Gmail connected." if account.get("state") == "connected" else account.get("reason"),
                      "fetched_at": stamp}
            result["accounts"].append(status)
            if account.get("state") != "connected":
                continue
            service = None
            try:
                service = access.service(ident, read_only=True)
                for key, method in (("important_unread", service.important_unread),
                                    ("needs_reply", service.needs_reply)):
                    for message in method(limit=5).get("messages", [])[:5]:
                        result[key].append({"id": message.get("id"), "thread_id": message.get("thread_id"),
                            "subject": message.get("subject"), "sender": message.get("sender"),
                            "received": message.get("received"), "reason": message.get("reason") if key == "needs_reply" else None,
                            "account_id": ident, "account": account_label, "source": "Gmail",
                            "fetched_at": stamp, "kind": "suggestion" if key == "needs_reply" else "fact"})
            except GmailUnavailable as ex:
                status.update(state=ex.state, reason=ex.reason)
            except Exception:
                status.update(state="unavailable", reason="Gmail could not be read for this account.")
            finally:
                if service is not None:
                    service.close()
        if any(a["state"] != "connected" for a in result["accounts"]):
            result["state"] = "degraded" if any(a["state"] == "connected" for a in result["accounts"]) else result["accounts"][0]["state"]
        if result["omitted_accounts"] and result["state"] == "connected":
            result["state"] = "degraded"
        return result

    def _brief_chat_text(self):
        """The chat's Daily Operations Brief: the Situation facts as deterministic local text.
        No model or provider receives them (private mailbox subjects never enter a prompt)."""
        from jarvis_engine import chat, daily_brief
        try:
            return daily_brief.chat_text(self.situation())
        except Exception:
            return chat.BRIEF_UNAVAILABLE

    MORNING_USAGE = "Use /morning to see the brief, /morning on 07:30 or /morning time 07:30 to set when it arrives, /morning off to stop it."

    def _morning_chat_reply(self, conn, log, text):
        """D159: (reply, carries_mail). /morning shows the code-written brief (no model, no write); /morning on|off|time is
        CJ's own setting (this is the dashboard chat: actor cj_gui)."""
        from jarvis_engine import chat, morning_brief
        cmd = chat.morning_command(text)
        if cmd == "bad":
            return self.MORNING_USAGE, False
        if cmd:
            s = morning_brief.save_settings(conn, log, cmd, "cj_gui")
            return ("The morning brief is on: it arrives once a day at %s as a notification (quiet hours respected). "
                    "Nothing is sent off this PC." % s["time"] if s["enabled"] else
                    "The morning brief is off. /morning still shows it on demand."), False
        try:
            return morning_brief.text(self.situation(), conn), True
        except Exception:
            return "Morning brief unavailable: a local source could not be read. No action was taken.", False

    def _brief_fresh(self):
        """A scheduled brief reads Gmail now, not the cache the Situation view may still hold from hours ago."""
        result = self._brief_gmail_now(dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"))
        with self._brief_lock:
            self._brief = (time.monotonic(), result)

    def morning_brief(self, action="status"):
        """D159: "status", or "scheduled" (the dashboard's 30-second pass): delivers today's brief notification once."""
        from jarvis_engine import morning_brief
        if not self.connected:
            return {"connected": False, "result": "offline"}
        try:
            with self._store().connect() as conn:
                if action != "scheduled":
                    return {"connected": True, **morning_brief.status(conn)}
                if not morning_brief.due(conn):
                    return {"connected": True, "result": "not_due"}
                if time.monotonic() < getattr(self, "_morning_next", 0):
                    return {"connected": True, "result": "waiting"}
                try:
                    self._brief_fresh()
                    result = morning_brief.deliver_if_due(conn, self.situation)
                except Exception:
                    result = "error"
                if result in ("deferred", "error"):
                    self._morning_next = time.monotonic() + 600  # not every 30 s: it reads Gmail and Calendar
                return {"connected": True, "result": result}
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "result": "error"}

    def situation(self):
        """A bounded, metadata-only daily view composed from the dashboard's existing local sources."""
        stamp=dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
        if not self.connected:return {"connected":False,"state":"offline","generated_at":stamp,"sources":{}}
        base=self.useful_now(read_only=True);sources=dict(base.get("sources") or {});cards=list((base.get("situation") or {}).get("cards") or [])
        try:
            task_rows=self.personal_tasks(view="all", read_only=True).get("tasks",[])[:100]
            tasks=[{k:t.get(k) for k in ("id","title","status","priority","due_utc","timezone","updated_at","created_at","reminder_utc","overdue")} for t in task_rows]
            sources["tasks"]="current"
        except RuntimeRefused:
            tasks=[];sources["tasks"]="unavailable"
        try:
            feed=self.notification_feed(sync=False);notes=feed.get("items",[])[:100];sources["notifications"]=feed.get("state","unavailable")
        except Exception:
            notes=[];sources["notifications"]="error"
        important=[]
        for n in notes:
            if n.get("unread") and n.get("priority") in ("high","critical"):
                item={"key":"notification:"+str(n.get("id","")),"kind":"notification","title":n.get("title","Important notification"),
                    "explanation":n.get("explanation","Review this notification."),"source":n.get("source","JARVIS"),
                    "timestamp":n.get("created_at") or stamp,"state":n.get("source_state","current"),"priority":n.get("priority"),
                    "action":"Open notifications","drawer":"notify"}
                important.append(item)
        try:
            gmail=self.gmail_connections();accounts=gmail.get("accounts",[])
            gmail_state="connected" if any(a.get("status")=="connected" for a in accounts) else ("unavailable" if not gmail.get("connected") else "disconnected")
            sources["gmail"]=gmail_state
            scan_summary={"state":"not_scanned","scanned":0,"total":0,"timestamp":stamp}
            with self._gmail_scan_lock:
                recent=max(self._gmail_scan_jobs.values(),key=lambda j:(j.get("updated") or 0),default=None)
                if recent:
                    scan_summary={"state":recent.get("status","unavailable"),"scanned":int(recent.get("scanned") or 0),
                                  "total":int(recent.get("total") or 0),"timestamp":stamp}
            gmail_view={"connected":gmail_state=="connected","state":gmail_state,"accounts":len(accounts),
                        "review_state":scan_summary["state"] if gmail_state=="connected" else "connection_needed",
                        "review_scanned":scan_summary["scanned"],"review_total":scan_summary["total"],
                        "review_timestamp":scan_summary["timestamp"],"timestamp":stamp}
        except RuntimeRefused:
            sources["gmail"]="error";gmail_view={"connected":False,"state":"error","accounts":0,"review_state":"unavailable","review_scanned":0,"review_total":0,"review_timestamp":stamp,"timestamp":stamp}
        gmail_brief=self._brief_gmail(stamp)
        sources["gmail_brief"]=gmail_brief["state"]
        from jarvis_engine import home_time
        cal_zone=self._calendar_zone()
        local_date=home_time.local_time(dt.datetime.now(dt.timezone.utc).timestamp(),cal_zone).date()
        start_epoch=home_time.local_epoch(dt.datetime.combine(local_date,dt.time.min),cal_zone)
        end_epoch=home_time.local_epoch(dt.datetime.combine(local_date+dt.timedelta(days=1),dt.time.min),cal_zone)
        calendar=self.calendar_agenda(dt.datetime.fromtimestamp(start_epoch,dt.timezone.utc).isoformat(),
                                      dt.datetime.fromtimestamp(end_epoch,dt.timezone.utc).isoformat(),cal_zone)
        cal_state=calendar.get("state","unavailable");sources["calendar"]=cal_state
        try:
            with self._store().connect() as conn: counts=aq.counts(conn)
            waiting={"review":int(counts.get("ready_for_review",0)),"service":int(counts.get("waiting_for_ai",0)),"timestamp":stamp,"source":"JARVIS approvals"}
            sources["waiting"]="current"
        except (OSError,sqlite3.Error,db.DbRefused,dataroot.DataRootRefused):
            waiting={"review":0,"service":0,"timestamp":stamp,"source":"JARVIS approvals"};sources["waiting"]="unavailable"
        local_files=[{"title":c.get("affected_item"),"source":c.get("source"),"timestamp":c.get("timestamp"),"state":c.get("state"),"action":c.get("next_action")}
                     for c in cards if c.get("kind")=="local_context"][:10]
        backups=[{"title":n.get("title"),"explanation":n.get("explanation"),"timestamp":n.get("created_at"),"state":n.get("source_state"),"source":"Backup"}
                 for n in notes if n.get("source")=="backup"][:10]
        commitment_limit=dt.datetime.now().astimezone()+dt.timedelta(days=7);task_deadlines=[]
        for task in tasks:
            if task.get("status") not in ("open","snoozed") or not task.get("due_utc"):continue
            try: due=dt.datetime.fromisoformat(task["due_utc"].replace("Z","+00:00"))
            except (TypeError,ValueError):continue
            if due.astimezone()<=commitment_limit:task_deadlines.append(task)
            if len(task_deadlines)>=20:break
        try:
            from jarvis_engine import commitments as commitment_store
            with self._store().connect() as conn: commitment_rows=commitment_store.list_items(conn,"all",40)
            waiting["owed_count"]=sum(1 for x in commitment_rows if x["status"]=="open" and x["direction"]=="owed")
            waiting["waiting_count"]=sum(1 for x in commitment_rows if x["status"]=="open" and x["direction"]=="waiting")
            sources["commitments"]="current"
        except (OSError,sqlite3.Error,db.DbRefused,dataroot.DataRootRefused,ValueError):
            commitment_rows=[];sources["commitments"]="unavailable"
        suggestions=[]
        for task in tasks:
            if task.get("overdue") and task.get("status") in ("open","snoozed"):
                suggestions.append({"kind":"suggestion","title":"Review overdue task: "+str(task.get("title") or "task"),
                                    "source":"Personal tasks","fetched_at":stamp,"drawer":"board"})
        for item in gmail_brief["needs_reply"]:
            suggestions.append({"kind":"suggestion","title":"Consider replying: "+str(item.get("subject") or "message"),
                                "source":"Gmail","account":item["account"],"fetched_at":stamp,"drawer":"gmail"})
        try:
            from jarvis_engine import research_desk as rd
            with self._store().connect() as conn:
                research_state=rd.settings(conn)["state"]
                recent_research=rd.reports(conn, limit=1)
            sources["research"]={"ready":"Search available", "setup_required":"Search needs setup"}.get(research_state, "Unavailable")
        except Exception:
            research_state="unavailable";recent_research=[];sources["research"]="Unavailable"
        suggestions.append({"kind":"suggestion","title":"Explore a public question in Research Desk",
                            "source":"Research Desk","fetched_at":stamp,"drawer":"research"})
        try:
            from jarvis_engine import morning_brief
            with self._store().connect() as conn: brief_status=morning_brief.status(conn)
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused):
            brief_status={"enabled":False,"time":"08:00","last_day":None}
        return {"connected":True,"state":base.get("state","current"),"generated_at":stamp,"sources":sources,"morning_brief":brief_status,
            "tasks":tasks,"cards":cards[:30],"important_notifications":important[:20],"gmail":gmail_view,
            "gmail_brief":gmail_brief,"suggestions":suggestions[:10],"research":{"state":research_state,
                "latest_report":recent_research[0]["question"] if recent_research else None},"waiting":waiting,
            "local_files":local_files,"backup":backups,"commitments":commitment_rows,"task_deadlines":task_deadlines,
            "calendar":{"state":cal_state,"source":"Google Calendar","timestamp":stamp,"items":calendar.get("events",[])[:20],"account":calendar.get("account")},
            "completed":[t for t in tasks if t.get("status")=="completed"][:30],
            "unfinished":[t for t in tasks if t.get("status") in ("open","snoozed")][:30]}

    def weekly_reality_snapshot(self):
        stamp=dt.datetime.now(dt.timezone.utc);iso=stamp.isoformat(timespec="seconds").replace("+00:00","Z")
        if not self.connected:return {"connected":False,"state":"offline","generated_at":iso,"sources":{}}
        since=(stamp-dt.timedelta(days=7)).isoformat(timespec="seconds").replace("+00:00","Z")
        until=(stamp+dt.timedelta(days=7)).isoformat(timespec="seconds").replace("+00:00","Z")
        try:
            with self._store().connect() as conn:
                completed=[{"title":r[0],"source":"Personal tasks","timestamp":r[1],"state":"completed"} for r in conn.execute("SELECT title,updated_at FROM personal_task WHERE status='completed' AND updated_at>=? ORDER BY updated_at DESC LIMIT 30",(since,))]
                completed += [{"title":r[0],"source":"Commitments","timestamp":r[1],"state":"fulfilled"} for r in conn.execute("SELECT text,updated_at FROM commitment WHERE status='fulfilled' AND updated_at>=? ORDER BY updated_at DESC LIMIT 20",(since,))]
                completed += [{"title":r[0],"source":"Captures","timestamp":r[1],"state":"done"} for r in conn.execute("SELECT content,updated_at FROM capture_item WHERE status='done' AND updated_at>=? ORDER BY updated_at DESC LIMIT 20",(since,))]
                overdue=[dict(zip(("id","text","owner","contact","due_at","last_activity","next_followup","source"),r)) for r in conn.execute("SELECT id,text,owner,contact,due_at,last_activity,next_followup,source FROM commitment WHERE status='open' AND due_at IS NOT NULL AND due_at<? ORDER BY due_at LIMIT 30",(iso,))]
                unanswered=[dict(zip(("id","text","owner","contact","due_at","last_activity","next_followup","source"),r)) for r in conn.execute("SELECT id,text,owner,contact,due_at,last_activity,next_followup,source FROM commitment WHERE status='open' AND direction='waiting' ORDER BY COALESCE(next_followup,due_at,'9999'),created_at LIMIT 30")]
                deadlines=[{"title":r[0],"source":"Personal tasks","timestamp":r[1],"state":"scheduled"} for r in conn.execute("SELECT title,due_utc FROM personal_task WHERE status IN ('open','snoozed') AND due_utc>=? AND due_utc<=? ORDER BY due_utc LIMIT 30",(iso,until))]
                deadlines += [{"title":r[0],"source":"Commitments","timestamp":r[1],"state":"scheduled"} for r in conn.execute("SELECT text,due_at FROM commitment WHERE status='open' AND due_at>=? AND due_at<=? ORDER BY due_at LIMIT 30",(iso,until))]
                problems=[dict(zip(("title","source","timestamp","state","explanation"),r)) for r in conn.execute("SELECT title,source,created_at,source_state,explanation FROM notification WHERE dismissed_at IS NULL AND (source_state IN ('stale','unavailable','error') OR (priority IN ('high','critical') AND read_at IS NULL)) ORDER BY CASE priority WHEN 'critical' THEN 0 WHEN 'high' THEN 1 ELSE 2 END,created_at DESC LIMIT 30")]
                from jarvis_engine import backup
                good,attempt=backup.last(conn)
            sources={"tasks":"current","commitments":"current","notifications":"current","backup":"current"}
            if good:
                age=(stamp-dt.datetime.fromisoformat(good[0].replace("Z","+00:00"))).total_seconds()
                backup_state="current" if age<=36*3600 else "stale"
                backup_problem=None if backup_state=="current" else {"title":"Latest successful backup is overdue","source":"Backup Center","timestamp":good[0],"state":"stale","explanation":"No successful backup was recorded within 36 hours."}
            else:
                backup_state="unavailable" if not attempt else "error"
                backup_problem={"title":"No successful backup is recorded","source":"Backup Center","timestamp":attempt[0] if attempt else iso,"state":backup_state,"explanation":"Verify Backup in the Backup Center before relying on a restore point."}
            if backup_problem:problems.insert(0,backup_problem)
            # Use an explicitly injected provider only; production without one remains permission-required.
            calendar_items=[];calendar_state="consent_required"
            if getattr(self,"_calendar_provider",None) is not None:
                agenda=self.calendar_agenda(iso,until);calendar_state=agenda.get("state","error");calendar_items=agenda.get("events",[])[:30]
                deadlines += [{"title":e.get("title","Calendar event"),"source":"Fake Calendar","timestamp":e.get("start"),"state":e.get("state","current")} for e in calendar_items]
                sources["calendar"]=calendar_state
            contacts_due=[];reply_items=[];idea_activity=[];findings=[]
            with self._store().connect() as conn:
                contacts_due=[dict(zip(("id","name","organization","follow_up"),r)) for r in conn.execute("SELECT id,name,organization,follow_up FROM contact WHERE follow_up IS NOT NULL AND follow_up<=? ORDER BY follow_up LIMIT 30",(until,))]
                reply_items=[dict(zip(("id","subject","state","updated_at","contact_id"),r)) for r in conn.execute("SELECT id,subject,state,updated_at,contact_id FROM reply_draft WHERE state IN ('proposed','edited','ready_for_review') ORDER BY updated_at DESC LIMIT 30")]
                idea_activity=[dict(zip(("idea_id","title","stage","changed_at"),r)) for r in conn.execute("SELECT j.idea_id,p.title,j.to_stage,j.changed_at FROM idea_stage_journal j JOIN idea_path p ON p.id=j.idea_id WHERE j.changed_at>=? ORDER BY j.changed_at DESC LIMIT 30",(since,))]
                findings=[dict(zip(("id","content","status","updated_at"),r)) for r in conn.execute("SELECT id,content,status,updated_at FROM capture_item WHERE category='problem' AND status NOT IN ('done','dismissed') ORDER BY updated_at DESC LIMIT 30")]
            sources.update({"contacts":"current","reply_drafts":"fake_provider_only","ideas":"current","findings":"current"})
            return {"connected":True,"state":"current","generated_at":iso,"period_start":since,"period_end":until,
                "sources":sources,"completed_work":completed[:50],"overdue_commitments":overdue,
                "unanswered_items":unanswered,"upcoming_deadlines":deadlines[:50],"system_backup_problems":problems[:30],
                "contact_followups":contacts_due,"reply_needed":reply_items,"idea_activity":idea_activity,"unresolved_findings":findings,
                "backup_state":backup_state,"calendar_state":calendar_state,
                "next_actions":[{"title":"Review overdue commitment: "+x["text"],"source":"Commitments","timestamp":x["due_at"],"state":"overdue","explanation":"This commitment’s due time has passed."} for x in overdue[:5]]+
                    [{"title":"Follow up with "+x["owner"],"source":"Commitments","timestamp":x["next_followup"] or x["last_activity"],"state":"waiting","explanation":x["text"]} for x in unanswered[:5]]}
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused):
            return {"connected":False,"state":"error","generated_at":iso,"sources":{"local_database":"error"}}

    def weekly_reality(self, action=None, body=None):
        if not self.connected:return {"connected":False,"state":"offline","sources":{}}
        scheduled_day=None
        try:
            with self._store().connect() as conn:
                settings=json.loads(conn.execute("SELECT payload FROM weekly_reality_settings WHERE id=1").fetchone()[0])
            if action=="settings":
                value=body if isinstance(body,dict) else {}
                enabled=value.get("enabled");weekday=value.get("weekday");clock=value.get("time")
                if type(enabled) is not bool or type(weekday) is not int or not 0<=weekday<=6 or not isinstance(clock,str) or not re.fullmatch(r"(?:[01]\d|2[0-3]):[0-5]\d",clock):raise RuntimeRefused(400,"Choose a weekday and local time for the optional weekly review.")
                settings.update({"enabled":enabled,"weekday":weekday,"time":clock})
                with self._store().connect() as conn:conn.execute("UPDATE weekly_reality_settings SET payload=?,updated_at=? WHERE id=1",(json.dumps(settings,separators=(",",":")),dt.datetime.now(dt.timezone.utc).isoformat()))
                return {"connected":True,"settings":settings}
            if action=="scheduled":
                now=dt.datetime.now().astimezone();today=now.date().isoformat()
                if not settings.get("enabled") or now.weekday()!=settings.get("weekday") or now.strftime("%H:%M")<settings.get("time", "09:00") or settings.get("last_date")==today:return {"connected":True,"scheduled":False}
                action="generate";scheduled_day=today
            report=self.weekly_reality_snapshot()
            if action=="generate" and report.get("connected"):
                import uuid
                with self._store().connect() as conn:
                    conn.execute("INSERT INTO weekly_reality_review(id,generated_at,payload) VALUES(?,?,?)",(uuid.uuid4().hex,report["generated_at"],json.dumps(report,separators=(",",":"),ensure_ascii=False)))
                    conn.execute("DELETE FROM weekly_reality_review WHERE id NOT IN (SELECT id FROM weekly_reality_review ORDER BY generated_at DESC LIMIT 12)")
                    if scheduled_day:
                        settings["last_date"]=scheduled_day
                        conn.execute("UPDATE weekly_reality_settings SET payload=?,updated_at=? WHERE id=1",(json.dumps(settings,separators=(",",":")),dt.datetime.now(dt.timezone.utc).isoformat()))
            with self._store().connect() as conn:
                report["history"]=[{"id":r[0],"generated_at":r[1]} for r in conn.execute("SELECT id,generated_at FROM weekly_reality_review ORDER BY generated_at DESC LIMIT 12")]
                report["settings"]=settings
            return report
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused):
            return {"connected":False,"state":"error","sources":{"local_database":"error"}}

    def _calendar_access(self):
        from jarvis_engine import google_calendar
        access = getattr(self, "_calendar_access_obj", None)
        if access is None:
            access = google_calendar.CalendarAccess(self.home, self.allowed_base, self.resolver,
                                                    vault=getattr(self, "_calendar_vault", None),
                                                    transport_factory=getattr(self, "_calendar_transport_factory", None))
            self._calendar_access_obj = access
        return access

    def _calendar_workflows(self, zone):
        """One live CalendarService: an injected fake provider (tests) or the production one for
        the connected account. Proposals live on the instance, so it is kept until disconnect."""
        from jarvis_engine import calendar_connector
        provider = getattr(self, "_calendar_provider", None)
        if provider is not None:
            service = getattr(self, "_calendar_service", None)
            if service is None:
                service = calendar_connector.CalendarService(provider)
                self._calendar_service = service
            return service
        session = getattr(self, "_calendar_session", None)
        if session is None:
            session = self._calendar_access().service(zone=zone)
            self._calendar_session = session
        return session

    def _calendar_zone(self, timezone=None):
        if timezone is None:
            try:
                from jarvis_engine import availability
                with self._store().connect() as conn:
                    timezone = availability.settings(conn).get("home_timezone")
            except Exception:
                timezone = None
        return timezone or "UTC"

    def calendar_agenda(self,start=None,end=None,timezone=None):
        from jarvis_engine import google_calendar
        now=dt.datetime.now().astimezone()
        zone=self._calendar_zone(timezone)
        start=start or now.isoformat();end=end or (now+dt.timedelta(days=7)).isoformat()
        stamp=dt.datetime.now(dt.timezone.utc).isoformat()
        if getattr(self,"_calendar_provider",None) is None:
            try:
                with self._store().connect() as conn:
                    overview=self._calendar_access().overview(conn)
            except Exception:
                return {"connected":True,"state":"unavailable","events":[],"source":"Google Calendar","timestamp":stamp}
            if overview["state"]!="connected":
                return {"connected":True,"state":overview["state"],"reason":overview["reason"],"events":[],
                        "source":"Google Calendar","timestamp":stamp}
        try:
            service=self._calendar_workflows(zone)
            result=service.agenda(start,end,zone);result.update(connected=True,timestamp=stamp)
            return result
        except google_calendar.CalendarUnavailable as ex:
            self._calendar_session=None
            return {"connected":True,"state":ex.state,"reason":ex.reason,"events":[],"source":"Google Calendar","timestamp":stamp}
        except (ValueError,TypeError,OSError):return {"connected":False,"state":"error","events":[],"source":"Google Calendar","timestamp":stamp}

    def calendar_action(self,body):
        from jarvis_engine import calendar_connector, google_calendar
        try:
            if not isinstance(body,dict) or not isinstance(body.get("action"),str):raise ValueError()
            action=body["action"]
            real=getattr(self,"_calendar_provider",None) is None
            # Real-provider mutations are intentionally held behind CJ's exact-preview review,
            # exactly like Gmail's. The flag is injected only by isolated fake-provider tests.
            if real and action in ("confirm","undo") and not getattr(self,"_calendar_mutations_enabled",False):
                raise RuntimeRefused(409,"Calendar changes are disabled until CJ reviews and accepts an exact "
                                         "proposed event in person. Nothing was created or changed.")
            service=self._calendar_workflows(self._calendar_zone())
            if action=="search" and real:
                provider=service.provider
                rows=provider.search(str(body.get("text") or "")[:200],body.get("start"),body.get("end"))
                return {"ok":True,"events":rows,"source":"Google Calendar"}
            if action=="preview":
                operation=body.get("operation")
                if operation=="cancel" and real:
                    service.provider.fetch_event(body.get("event_id"))  # exact current values for the preview
                return {"ok":True,"proposal":service.preview(operation,body.get("event"),body.get("event_id"))}
            if action=="confirm":
                outcome=service.confirm(body.get("proposal_id"),body.get("digest"),approver="cj_gui")
                self._calendar_oplog(outcome)
                return {"ok":True,"result":outcome}
            if action=="undo":
                return {"ok":True,"result":service.undo()}
            raise ValueError()
        except RuntimeRefused:raise
        except google_calendar.CalendarUnavailable as ex:
            self._calendar_session=None
            raise RuntimeRefused(409,ex.reason)
        except calendar_connector.CalendarRefused as ex:
            raise RuntimeRefused(400,str(ex) or "Calendar request was refused. Refresh the agenda and create a fresh exact preview.")
        except (ValueError,TypeError):raise RuntimeRefused(400,"Calendar request was refused. Refresh the agenda and create a fresh exact preview.")

    def _calendar_oplog(self, outcome):
        """A bounded durable note of each confirmed Calendar operation (ids and labels only)."""
        try:
            from jarvis_engine import availability
            op = outcome.get("operation") if isinstance(outcome, dict) else None
            if not isinstance(op, dict):
                return
            with self._store().connect() as conn:
                raw = availability._get(conn, "calendar:oplog")
                rows = json.loads(raw) if raw else []
                rows.append({"action": op.get("action"), "event_id": op.get("event_id"),
                             "result": op.get("result"), "ts": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")})
                availability._put(conn, "calendar:oplog", json.dumps(rows[-50:]))
        except Exception:
            pass

    def claim_task_reminders(self):
        if not self.connected:
            return []
        try:
            with self._store().connect() as conn:
                return personal_task_store.claim_notifications(conn)
        except (OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            return []

    def notification_feed(self, monitor_warnings=(), sync=True):
        from jarvis_engine import notifications
        stamp = dt.datetime.now(dt.timezone.utc).isoformat()
        if not self.connected:
            return {"connected": False, "items": [], "unread": 0, "state": "unavailable", "generated_at": stamp}
        try:
            with self._store().connect() as conn:
                if sync:
                    notifications.sync_monitor(conn, monitor_warnings)
                    self._sync_gmail_notification_status(conn, notifications)
                    self._sync_backup_notification_status(conn, notifications)
                    self._sync_calendar_notifications(conn,notifications)
                return notifications.list_items(conn, maintain=sync)
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "items": [], "unread": 0, "state": "error", "generated_at": stamp}

    def _sync_calendar_notifications(self,conn,notifications):
        provider=getattr(self,"_calendar_provider",None)
        if provider is None:return
        now=dt.datetime.now().astimezone();end=now+dt.timedelta(hours=24)
        agenda=self.calendar_agenda(now.isoformat(),end.isoformat())
        for event in agenda.get("events",[])[:20]:
            key=str(event.get("id") or hashlib.sha256((event.get("title","")+event.get("start","")).encode()).hexdigest()[:32])
            notifications.emit(conn,priority="normal",category="calendar",source="calendar",source_key=key,
                title=str(event.get("title") or "Upcoming meeting")[:240],
                explanation="Upcoming Calendar event at %s. Open Calendar to review."%event.get("start","unknown time"),state="current")

    def _sync_gmail_notification_status(self, conn, notifications):
        """Reflect credential presence only; no Google request and no account address is returned."""
        import hashlib
        from jarvis_engine import accounts, gmail_oauth, keystore
        rows = [row for row in accounts.listing(conn) if isinstance(row.get("permissions"),dict) and row["permissions"].get("read") and not any(
            row["permissions"].get(k) for k in ("calendar", "send", "drive_backup"))]
        if not rows:
            return
        try:
            vault = gmail_oauth.GmailVault(keystore.WinCredBackend())
        except keystore.KeyStoreUnavailable:
            for row in rows:
                key = hashlib.sha256(row["id"].encode("ascii")).hexdigest()[:24]
                notifications.emit(conn, priority="high", category="connector", source="gmail", source_key=key,
                    title="Gmail connection needs attention", explanation="Gmail metadata access is currently unavailable. Review the Gmail connection settings.", state="unavailable")
            return
        try:
            for row in rows:
                source_key = hashlib.sha256(row["id"].encode("ascii")).hexdigest()[:24]
                try:
                    saved = vault.read(row["id"], "tokens")
                    client = vault.read(row["id"], "client")
                    connected = row["status"] == "connected" and bool(row["client_id"] and client) and bool(saved and saved.get("refresh_token"))
                except keystore.KeyStoreUnavailable:
                    connected = None
                if connected is True:
                    notifications.resolve_source(conn, "gmail", source_key)
                else:
                    notifications.emit(conn, priority="high", category="connector", source="gmail",
                        source_key=source_key, title="Gmail connection needs attention",
                        explanation="Gmail metadata access is currently unavailable. Review the Gmail connection settings.",
                        state="unavailable" if connected is None else "error")
        except (OSError, ValueError, TypeError, sqlite3.Error):
            notifications.emit(conn, priority="high", category="connector", source="gmail", source_key="connector_status",
                title="Gmail connection status unavailable", explanation="Jarvis could not check saved Gmail connection status.", state="error")

    @staticmethod
    def _sync_backup_notification_status(conn, notifications):
        from jarvis_engine import backup
        good, attempt = backup.last(conn)
        key = "backup_health"
        if attempt and attempt[1] in ("failed", "partial"):
            notifications.emit(conn, priority="high", category="backup", source="backup", source_key=key,
                title="Backup needs attention", explanation="The most recent local backup attempt did not complete. Review Backup status.", state="error")
            return
        try:
            age = (dt.datetime.now(dt.timezone.utc) - dt.datetime.fromisoformat(good[0].replace("Z", "+00:00")).astimezone(dt.timezone.utc)).total_seconds() if good else float("inf")
        except (ValueError, TypeError):
            age = float("inf")
        if age > 36 * 3600:
            notifications.emit(conn, priority="normal", category="backup", source="backup", source_key=key,
                title="Backup is overdue", explanation="No successful local backup has been recorded within the last 36 hours.", state="stale")
        else:
            notifications.resolve_source(conn, "backup", key)

    def _notify_local_context_failure(self, source_key):
        try:
            from jarvis_engine import notifications
            from jarvis_engine.local_context_mcp import TOOL_NAMES
            if not isinstance(source_key, str) or source_key not in TOOL_NAMES:
                source_key = "request"
            with self._store().connect() as conn:
                notifications.emit(conn, priority="high", category="connector", source="local_context",
                    source_key=source_key, title="Local Context source unavailable",
                    explanation="A permitted Local Context request failed. Review the configured source and its access status.",
                    state="error")
        except (OSError, ValueError, TypeError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            pass

    def notification_action(self, body):
        from jarvis_engine import alerts as engine_alerts, notifications
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        try:
            with self._store().connect() as conn:
                # Dismissal of a migrated core alert also acknowledges it, preserving its
                # existing stop-repeat contract. Other notification actions never invoke sources.
                legacy = []
                if isinstance(body, dict) and body.get("action") == "dismiss" and isinstance(body.get("id"), str):
                    row = conn.execute("SELECT source_key FROM notification WHERE id=? AND source='system_monitor'", (body["id"],)).fetchone()
                    if row:
                        legacy = [row[0]]
                elif isinstance(body, dict) and body.get("action") == "dismiss_all_read":
                    legacy = [row[0] for row in conn.execute("SELECT source_key FROM notification WHERE source='system_monitor' AND read_at IS NOT NULL AND dismissed_at IS NULL")]
                log = actionlog.ActionLog(conn, self.tree.nodes())
                for source_key in legacy:
                    if source_key.startswith("legacy-alert-") and source_key[13:].isdigit():
                        alert_id = int(source_key[13:])
                        alert = engine_alerts.get(conn, alert_id)
                        if alert and alert["state"] == "open":
                            engine_alerts.ack(conn, log, alert_id, "cj_gui")
                return notifications.act(conn, body)
        except (ValueError, TypeError):
            raise RuntimeRefused(400, "Notification action was refused. Reload the notification center and try again.")
        except (OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Notification storage is unavailable; nothing was changed.")

    def local_context(self, body=None):
        from jarvis_engine import local_context_mcp
        if not self.connected:
            raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    import sys
                    entry = os.path.join(self.reg.code_root, "jarvis_engine", "run_jarvis.py")
                    return {"settings": local_context_mcp.load_settings(conn), "connected": True,
                            "launcher": {"command": sys.executable, "args": ["-I", "-B", entry, "--home", self.home, "local-context-mcp"],
                                         "transport": "stdio", "read_only": True}}
                if not isinstance(body, dict) or set(body) != {"action", "settings"} or body["action"] != "settings":
                    raise ValueError("Local Context settings request is invalid.")
                return {"settings": local_context_mcp.save_settings(conn, body["settings"]), "connected": True}
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Local Context settings are unavailable.")

    def local_context_result(self, name):
        from jarvis_engine import local_context_mcp
        if not self.connected:
            raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                result = local_context_mcp.Context(conn, watcher=self.watcher_summary()).call(name, {})
                from jarvis_engine import notifications
                if result.get("state") in ("denied", "unavailable", "error"):
                    notifications.emit(conn, priority="high", category="connector", source="local_context",
                        source_key=name, title="Local Context source needs attention",
                        explanation="A permitted Local Context source is %s. Review its configured access." % result["state"],
                        state="unavailable" if result["state"] in ("denied", "unavailable") else "error")
                else:
                    notifications.resolve_source(conn, "local_context", name)
                return result
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            self._notify_local_context_failure(name if isinstance(name, str) else "request")
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Local Context source is unavailable.")

    def universal_search(self, query=None, body=None, start=None, end=None):
        from jarvis_engine import universal_search
        if not self.connected: raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    cfg=universal_search.settings(conn)
                    external={}
                    cal=self.calendar_agenda()
                    external["calendar"]={"state":cal.get("state","unavailable"),"items":[{"id":x.get("id"),"title":x.get("title"),"snippet":x.get("location", ""),"timestamp":x.get("start"),"state":"current"} for x in cal.get("events",[])[:100]]}
                    drive=self.drive_search_selected(conn,query or "")
                    if drive is not None:external["drive"]=drive
                    return universal_search.search(conn,query or "",cfg["enabled"],start=start,end=end,external=external) | {"settings":cfg,"connected":True}
                if not isinstance(body,dict): raise ValueError("Search request is invalid.")
                if set(body)=={"action","settings"} and body["action"]=="save":
                    return {"settings":universal_search.save_settings(conn,body["settings"]),"connected":True}
                raise ValueError("Search request is invalid.")
        except (ValueError,TypeError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Search is unavailable.")

    def research_desk(self, body=None):
        """Public-web research only; a read of this panel never starts a network request."""
        from jarvis_engine import research_desk as rd
        if not self.connected:
            raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                from jarvis_engine import cited_research
                if body is None:
                    from jarvis_engine import searxng_builtin  # v1.1.20 A1: files only, no request
                    return {"connected": True, "settings": rd.settings(conn), "reports": rd.reports(conn),
                            "watchlists": rd.watchlists(conn), "runs": rd.watch_history(conn),
                            "builtin": searxng_builtin.status(self.home),
                            "cited": cited_research.runs(conn), "modes": cited_research.MODES}  # v1.1.29 (D140)
                if not isinstance(body, dict) or set(body) != {"action", "values"} or not isinstance(body["values"], dict):
                    raise ValueError("Research request is invalid.")
                action, values = body["action"], body["values"]
                if action == "configure" and set(values) == {"endpoint"}:
                    return {"settings": rd.configure(conn, values["endpoint"])}
                if action == "use_builtin" and not values:  # v1.1.20 A1: CJ switches to Jarvis's own SearXNG
                    from jarvis_engine import searxng_builtin
                    state = searxng_builtin.status(self.home, full=True)
                    if not state["installed"]:
                        raise RuntimeRefused(409, state.get("reason") or "Jarvis's built-in search is not installed.")
                    return {"settings": rd.configure(conn, searxng_builtin.endpoint()), "builtin": state}
                # D100r1: the Desk fields are text CJ typed himself on his own authenticated page, so the
                # origin is fixed here as cj_typed: sent as typed, only an accidental secret is refused.
                # No request field can choose the origin or carry an approval.
                if action == "search" and {"question"} <= set(values) <= {"question", "count"}:
                    return rd.web_search(conn, values["question"], origin="cj_typed", count=values.get("count", 8))
                if action == "fetch" and set(values) == {"url"}:
                    return rd.web_fetch(values["url"])
                if action == "report" and set(values) == {"question"}:
                    return {"report": rd.create_report(conn, values["question"], origin="cj_typed")}
                if action == "add_watchlist" and set(values) == {"topic", "query", "cadence"}:
                    return {"id": rd.add_watchlist(conn, values["topic"], values["query"], values["cadence"]), "enabled": False}
                if action == "set_watchlist" and set(values) == {"id", "enabled"}:
                    rd.set_watchlist(conn, values["id"], values["enabled"])
                    return {"watchlists": rd.watchlists(conn)}
                # v1.1.29 (D140): Quick / Deep cited research runs as a research-helper task (CJ's "run now"); the
                # question is checked here by the rules its searches will meet (origin "agent", unattended).
                if action == "start" and set(values) == {"question", "mode"}:
                    log = actionlog.ActionLog(conn, self.tree.nodes())
                    tid = cited_research.start(conn, log, self._agents_home(), values["question"], values["mode"], "cj_gui")
                    return {"task_id": tid, "cited": cited_research.runs(conn)}
                if action == "cancel" and set(values) == {"task_id"} and type(values["task_id"]) is int:
                    cited_research.cancel(conn, actionlog.ActionLog(conn, self.tree.nodes()), values["task_id"], "cj_gui")
                    return {"cited": cited_research.runs(conn)}
                raise ValueError("Research request is invalid.")
        except rd.ResearchUnavailable as ex:
            raise RuntimeRefused(400 if ex.code.startswith("bad_") else 409, str(ex)) from ex
        except (ValueError, TypeError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Research Desk is unavailable.") from ex

    def knowledge_library(self, body=None):
        from jarvis_engine import knowledge_library, local_context_mcp
        if not self.connected: raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    roots=knowledge_library.roots(conn)
                    try: allowed=local_context_mcp.load_settings(conn)["allowed_folders"]
                    except Exception: allowed=[]
                    return {"connected":True,"roots":roots,"allowed_folders":allowed,"state":"current" if roots else "empty"}
                if not isinstance(body,dict): raise ValueError("Library request is invalid.")
                action=body.get("action")
                if action=="add" and set(body)=={"action","path"}: result={"id":knowledge_library.add_root(conn,body["path"])}
                elif action=="rebuild" and set(body)=={"action","id"}: result=knowledge_library.rebuild(conn,body["id"])
                elif action=="remove" and set(body)=={"action","id"}: knowledge_library.remove(conn,body["id"]); result={"state":"removed"}
                elif action=="exclude" and set(body)=={"action","path","kind"}: knowledge_library.exclude(conn,body["path"],body["kind"]); result={"state":"excluded"}
                elif action=="ask" and set(body)=={"action","question"}: result=knowledge_library.ask(conn,body["question"])
                else: raise ValueError("Library request is invalid.")
                return {"connected":True,"result":result,"roots":knowledge_library.roots(conn)}
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Library operation failed; source files were not changed.")

    def drive_service(self):
        from jarvis_engine.drive_connector import DriveService
        service=getattr(self,"_drive_service",None)
        if service is None:service=DriveService(getattr(self,"_drive_provider",None));self._drive_service=service
        return service

    def drive_view(self):
        view=self.drive_service().view()
        if self.connected and view.get("connected"):
            try:
                with self._store().connect() as conn:
                    row=conn.execute("SELECT value FROM engine_state WHERE key='drive_selected_folders'").fetchone()
                    view["selection"]=json.loads(row[0]) if row else None
            except Exception:view["selection"]=None
        return view

    def drive_folders(self,account_id):
        from jarvis_engine.drive_connector import DriveRefused
        try:return self.drive_service().folders(account_id)
        except DriveRefused as ex:raise RuntimeRefused(409,str(ex))

    def drive_select(self,body):
        from jarvis_engine.drive_connector import DriveRefused
        if not isinstance(body,dict) or set(body)!={"action","account_id","folder_ids"} or body["action"]!="select" or not isinstance(body["folder_ids"],list):raise RuntimeRefused(400,"Drive folder selection is invalid.")
        try:
            service=self.drive_service();allowed={x["id"] for x in service.folders(body["account_id"])["folders"]}
            ids=list(dict.fromkeys(body["folder_ids"]))
            if len(ids)>20 or any(x not in allowed for x in ids):raise DriveRefused("Select only folders returned by the connected Drive account.")
            with self._store().connect() as conn:
                conn.execute("INSERT INTO engine_state(key,value,ts) VALUES('drive_selected_folders',?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,ts=excluded.ts",(json.dumps({"account_id":body["account_id"],"folder_ids":ids}),dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")))
            return {"state":"saved","account_id":body["account_id"],"folder_count":len(ids)}
        except DriveRefused as ex:raise RuntimeRefused(409,str(ex))

    def drive_search_selected(self,conn,query):
        import json
        from jarvis_engine.drive_connector import DriveRefused
        if self.drive_service().view().get("connected") is not True:return {"state":"consent_required","items":[]}
        row=conn.execute("SELECT value FROM engine_state WHERE key='drive_selected_folders'").fetchone()
        if not row:return {"state":"folder_selection_required","items":[]}
        try:
            selected=json.loads(row[0])
            if not selected.get("folder_ids"):return {"state":"folder_selection_required","items":[]}
            return self.drive_service().search(selected["account_id"],selected["folder_ids"],query)
        except (DriveRefused,ValueError,TypeError,KeyError):return {"state":"unavailable","items":[]}

    def file_inbox(self, body=None):
        from jarvis_engine import file_inbox, local_context_mcp
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:
                    try:allowed=local_context_mcp.load_settings(conn)["allowed_folders"]
                    except Exception:allowed=[]
                    return {"connected":True,"state":"current" if file_inbox.roots(conn) else "empty","roots":file_inbox.roots(conn),"allowed_folders":allowed,"history":file_inbox.history(conn)}
                if not isinstance(body,dict):raise ValueError("File Inbox request is invalid.")
                action=body.get("action")
                if action=="add" and set(body)=={"action","path"}:result={"id":file_inbox.add_root(conn,body["path"])}
                elif action=="scan" and set(body)=={"action","id"}:result=file_inbox.scan(conn,body["id"])
                elif action=="preview" and set(body)=={"action","id","source","destination","operation"}:result=file_inbox.preview(conn,body["id"],body["source"],body["destination"],body["operation"])
                elif action=="confirm" and set(body)=={"action","preview_id","digest"}:result=file_inbox.confirm(conn,body["preview_id"],body["digest"])
                elif action=="undo" and set(body)=={"action","operation_id"}:result=file_inbox.undo(conn,body["operation_id"])
                elif action=="exclude" and set(body)=={"action","id","path","kind"}:file_inbox.exclude(conn,body["id"],body["path"],body["kind"]);result={"state":"excluded"}
                else:raise ValueError("File Inbox request is invalid.")
                return {"connected":True,"result":result,"roots":file_inbox.roots(conn),"history":file_inbox.history(conn)}
        except (ValueError,TypeError,OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "File Inbox action failed; no permanent deletion was attempted.")

    def automation_action(self,body=None):
        from jarvis_engine import automations
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None:return automations.list_recipes(conn)
                if not isinstance(body,dict):raise ValueError("Automation request is invalid.")
                a=body.get("action")
                if a=="add" and set(body)=={"action","name","trigger","suggested_action"}:result={"id":automations.add(conn,body["name"],body["trigger"],body["suggested_action"])}
                elif a=="enable" and set(body)=={"action","id","enabled"}:result=automations.set_enabled(conn,body["id"],body["enabled"])
                elif a=="dry_run" and set(body) in ({"action","id"},{"action","id","fixture"}):result=automations.dry_run(conn,body["id"],body.get("fixture"))
                else:raise ValueError("Automation request is invalid.")
                return {"result":result,**automations.list_recipes(conn)}
        except (ValueError,TypeError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex,ValueError) else 409,str(ex) if isinstance(ex,ValueError) else "Automation status is unavailable.")

    def backup_center(self,body=None):
        from jarvis_engine import backup, dataroot
        if not self.connected:raise RuntimeRefused(409,"Engine not connected.")
        folder=os.path.abspath(self.cfg.backup.local_dir);items=[];state="unavailable"
        try:
            dataroot.check(folder,folder,self.resolver)
            for name in sorted(os.listdir(folder),reverse=True)[:100]:
                if not backup.NAME.fullmatch(name):continue
                dataroot.check_entries(folder,[name],folder,self.resolver)
                info=os.stat(os.path.join(folder,name),follow_symlinks=False)
                if not os.path.isfile(os.path.join(folder,name)) or getattr(info,"st_file_attributes",0)&0x400:continue
                items.append({"name":name,"size_bytes":info.st_size,"modified_at":dt.datetime.fromtimestamp(info.st_mtime,dt.timezone.utc).isoformat(timespec="seconds"),"state":"unverified"})
            state="current" if items else "empty"
        except (OSError,ValueError,dataroot.DataRootRefused):state="unavailable"
        try:
            with self._store().connect() as conn:
                good,attempt=backup.last(conn);restored=backup.last_restore(conn)
        except (OSError,sqlite3.Error,dataroot.DataRootRefused,db.DbRefused):good=attempt=restored=None
        summary={"connected":True,"state":state,"destination":folder,"schedule":"Daily at 02:00 local time","last_success":{"timestamp":good[0],"file":good[1][5:].split(",")[0]} if good else None,
                 "last_attempt":{"timestamp":attempt[0],"state":attempt[1],"detail":"redacted"} if attempt else None,
                 "last_restore":{"timestamp":restored[0],"file":restored[1]} if restored else None,"restore_points":items,"verification":None}
        if body is None:return summary
        if not isinstance(body,dict):raise RuntimeRefused(400,"Backup request is invalid.")
        if set(body)=={"action","name"} and body["action"]=="verify":
            name=body["name"]
            if not isinstance(name,str) or not backup.NAME.fullmatch(name) or name not in {x["name"] for x in items}:raise RuntimeRefused(400,"Choose a listed backup and refresh the preview.")
            try:
                result=backup.verify_file(os.path.join(folder,name),self.home,self.allowed_base,self.resolver,self.reg,
                    key_reader=getattr(self,"_backup_key_reader",None),crypt=getattr(self,"_backup_crypt",None))
                self._backup_verifications[name]=result
                return dict(summary,verification={"file":name,**result})
            except backup.BackupFailed as ex:return dict(summary,verification={"file":name,"state":"failed","reason":ex.category})
        if set(body)=={"action","name"} and body["action"]=="restore_command":
            name=body["name"]
            if not isinstance(name,str) or not backup.NAME.fullmatch(name) or name not in {x["name"] for x in items}:raise RuntimeRefused(400,"Choose a listed restore point.")
            scripts=script_commands()
            script=scripts["commands"].get("restore-jarvis.ps1")
            if not script:raise RuntimeRefused(409,"The recovery script is unavailable in this installation.")
            quoted=lambda x:"'"+str(x).replace("'","''")+"'"
            return dict(summary,restore_preview={"file":name,"contents":self._backup_verifications.get(name,{}).get("contents","Verify backup to inspect contents"),"schema":self._backup_verifications.get(name,{}).get("schema"),"affected":"Live JARVIS data and configured manager state will be replaced; the existing database is saved by the recovery script.","command":"powershell.exe -NoProfile -ExecutionPolicy Bypass -File "+quoted(script)+" -File "+quoted(os.path.join(folder,name)),"executed":False})
        raise RuntimeRefused(400,"Backup request is invalid.")

    def command_palette(self, body=None):
        from jarvis_engine import command_palette
        if not self.connected: raise RuntimeRefused(409, "Engine not connected.")
        try:
            with self._store().connect() as conn:
                if body is None: return {"settings": command_palette.load(conn), "connected": True}
                if not isinstance(body, dict): raise ValueError("Palette request is invalid.")
                if set(body) == {"action", "settings"} and body["action"] == "save":
                    return {"settings": command_palette.save(conn, {"settings": body["settings"]}), "connected": True}
                if set(body) == {"action", "action_id"} and body["action"] == "record":
                    return {"settings": command_palette.record(conn, body["action_id"]), "connected": True}
                if set(body) == {"action", "state"} and body["action"] == "shortcut_state":
                    return {"settings": command_palette.shortcut_state(conn, body["state"]), "connected": True}
                raise ValueError("Palette request is invalid.")
        except (ValueError, TypeError, OSError, sqlite3.Error, dataroot.DataRootRefused, db.DbRefused) as ex:
            raise RuntimeRefused(400 if isinstance(ex, ValueError) else 409,
                                 str(ex) if isinstance(ex, ValueError) else "Palette settings are unavailable.")

    def voice(self,body=None):
        from jarvis_engine import voice
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        try:
            with self._store().connect() as conn:
                from jarvis_engine import control
                if control.engine_state(conn)!='running' or control.node_paused(conn,'dashboard'):
                    voice.shutdown()  # engine or this page's service is paused: no speech worker runs
                    if isinstance(body,dict) and body.get('action') in ('transcribe','speak'):raise voice.SpeechUnavailable('Jarvis is paused, so the local voice worker is stopped. Resume Jarvis first.')
                if body is None:return voice.view(conn)
                if not isinstance(body,dict):raise ValueError()
                if set(body)=={'action','values'} and body['action']=='configure':
                    voice.configure(conn,actionlog.ActionLog(conn,self.tree.nodes()),body['values'],'cj_gui')
                    return dict(voice.view(conn),message='Local voice settings saved. No speech model was downloaded or called by saving.')
                if set(body)=={'action','base64'} and body['action']=='transcribe':
                    if not isinstance(body['base64'],str) or len(body['base64'])>1400000:raise ValueError()
                    return {'text':voice.transcribe(conn,base64.b64decode(body['base64'],validate=True))}
                if set(body)=={'action','text'} and body['action']=='speak':
                    return {'base64':base64.b64encode(voice.speak(conn,body['text'])).decode()}
                raise ValueError()
        except voice.SpeechUnavailable as ex:raise RuntimeRefused(409,str(ex))  # fixed plain text: what is missing, off or busy
        except (ValueError,TypeError,OSError,ImportError,EOFError,RuntimeError,dataroot.DataRootRefused,db.DbRefused):
            raise RuntimeRefused(409,'Local speech is off, busy or unconfigured. Install nothing from this page; configure existing local packages/models. Microphone and spoken-output settings are independent.')

    def project_dispatch_action(self,root,body,label_reader):
        from jarvis_engine import project_dispatch as pd, action_approvals as aa
        if not self.connected:raise RuntimeRefused(409,'Engine not connected.')
        action=body.get('action')
        fields={'configure':{'project','values'},'draft':{'project'},'propose':{'project','prompt'},
                'waiver':{'project','prompt','seconds','count'},'revoke':{'project'},
                'decide':{'id','sha256','decision'},'stop':{'id'},'configure_drafter':{'values'},
                'file_work':{'project','path','prompt'},'review_write':{'id'},'apply_write':{'id','sha256'}}
        if not isinstance(action,str) or action not in fields or set(body)!={'action'}|fields[action]:
            raise RuntimeRefused(400,'Supply the exact project action and fields.')
        try:
            with self._store().connect() as conn:
                log=actionlog.ActionLog(conn,self.tree.nodes());pid=body.get('project')
                if action in ('file_work','review_write','apply_write'):
                    import time
                    from jarvis_engine import project_changes as changes
                    if action=='file_work':changes.propose_work(conn,log,root,pid,body['path'],body['prompt'],'cj_gui',label_reader,time.time)
                    elif action=='review_write':changes.propose_write(conn,log,root,body['id'],'cj_gui',label_reader,time.time)
                    else:changes.apply(conn,log,root,body['id'],body['sha256'],'cj_gui',label_reader,time.time)
                    return dict(pd.view(conn,pid),connected=True,project_id=pid)
                if action=='draft':return {'prompt':pd.draft_prompt(root,pid,label_reader)}
                if action=='configure_drafter':pd.configure_drafter(conn,log,body['values'],'cj_gui')
                elif action=='configure':pd.configure(conn,log,root,pid,body['values'],'cj_gui',label_reader)
                elif action=='propose':pd.propose(conn,log,root,pid,body['prompt'],'cj_gui',label_reader)
                elif action=='waiver':pd.set_waiver(conn,log,root,pid,body['prompt'],body['seconds'],body['count'],'cj_gui',label_reader)
                elif action=='revoke':pd.revoke_waiver(conn,log,pid,'cj_gui')
                elif action=='decide':aa.decide(conn,log,body['id'],body['sha256'],body['decision'],'cj_gui')
                else:pd.stop(conn,body['id'],'cj_gui')
                return dict(pd.view(conn,pid),connected=True,project_id=pid)
        except agents.AgentRefused as ex:
            raise RuntimeRefused(409,{
                'dispatch_unconfigured':'Configure and verify an existing CLI account, permission profile and data-sharing permission first. No provider was called.',
                'approval_changed':'The exact action changed. Review a new request.',
                'approval_used':'This request has already been handled.',
                'approval_expired':'This approval expired. Request a new one.',
                'secret':'The prompt appears to contain a password or key; it was refused.',
            }.get(ex.code,'The project action was refused: '+ex.code))
        except (OSError,ValueError,TypeError,dataroot.DataRootRefused,db.DbRefused):
            raise RuntimeRefused(409,'Project configuration or files could not be checked safely.')

    def worker_detail(self, node):
        if node not in worker_config.CATALOG:
            raise RuntimeRefused(404, "That prospecting worker does not exist.")
        if not self.connected:
            return {"connected": False}
        try:
            with self._store().connect() as conn:
                cur = worker_config.current(conn, node, self.cfg.prospecting)
                lim = self.tree.effective(node)
                # Active orders first, then recent history; a large old queue must not hide today's work.
                orders = [team._order(row) for row in conn.execute(
                    "SELECT " + ", ".join(team.ORDER_KEYS) + " FROM team_work WHERE team=? AND (?=? OR worker=?) "
                    "ORDER BY CASE state WHEN 'claimed' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END, id DESC LIMIT 100",
                    (team.TEAM, node, team.MANAGER, node))]
                return dict(cur, connected=True, node=node, metadata=worker_config.CATALOG[node],
                            history=worker_config.history(conn, node), lifecycle=control.node_lifecycle(conn,node),
                            lifecycle_effects=worker_config.LIFECYCLE_EFFECTS,presets=worker_config.presets(conn,node),paused=control.paused(
                                conn, node, self.tree.ancestors(node)), team_enabled=team.enabled(conn),
                            orders=orders,
                            core_alive=control.core_alive(conn)[0],
                            runtime_status=conn.execute("SELECT state FROM runtime_status WHERE node=?", (node,)).fetchone(),
                            schedule={"mode": "continuous fixed workflow", "quiet_start": self.cfg.alerts.quiet_start,
                                      "quiet_end": self.cfg.alerts.quiet_end,
                                      "note": "Ordinary work observes home quiet hours; monitoring continues. Configure home time in Settings."},
                            activity=actionlog.recent(conn, node, 30),
                            limits={"data_class": lim.data_class, "ai_calls_per_day": lim.cap_per_day,
                                    "write_folders": sorted(lim.fs_write)},
                            model={"lane": "prospecting", "chain": list(self.cfg.lanes["prospecting"].chain),
                                   "enabled": self.cfg.lanes["prospecting"].enabled}
                            if node == team.MAKER else None)
        except (dataroot.DataRootRefused, db.DbRefused, OSError, ValueError, TypeError):
            raise RuntimeRefused(409, "Worker configuration is unavailable; no changes were made.")

    def worker_action(self, body):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected; nothing was changed.")
        action = body.get("action")
        fields={'save':{'values'},'restore':{'restore_version'},'archive':{'expected_state'},
                'trash':{'expected_state'},'recover':{'expected_state'},'duplicate':{'label'},
                'export':set(),'apply_copy':{'preset_id'}}
        if action not in fields or set(body)!={'action','node','version'}|fields[action]:
            raise RuntimeRefused(400,'Supply the reviewed worker version and exact action fields.')
        try:
            with self._store().connect() as conn:
                log=actionlog.ActionLog(conn,self.tree.nodes())
                if action in ('save','restore','apply_copy'):
                    values=body.get('values')
                    if action=='apply_copy':values=worker_config.preset(conn,body['node'],body['preset_id'])['configuration']['values']
                    worker_config.save(conn,log,body['node'],self.cfg.prospecting,values,body['version'],'cj_gui',
                        restore_version=body.get('restore_version') if action=='restore' else None)
                elif action in ('archive','trash','recover'):
                    worker_config.lifecycle_action(conn,log,body['node'],action,body['version'],body['expected_state'],self.cfg.prospecting,'cj_gui')
                elif action=='duplicate':
                    worker_config.duplicate_config(conn,log,body['node'],body['version'],body['label'],self.cfg.prospecting,'cj_gui')
                else:
                    if type(body['version'])is not int or worker_config.current(conn,body['node'],self.cfg.prospecting)['version']!=body['version']:raise worker_config.Refused('Worker changed; reload.')
                    return {'export':worker_config.export_config(conn,body['node'],self.cfg.prospecting)}
        except worker_config.Refused as ex:
            raise RuntimeRefused(409, str(ex))
        except (dataroot.DataRootRefused, db.DbRefused, OSError, ValueError, TypeError):
            raise RuntimeRefused(409, "Worker configuration is unavailable; nothing was saved.")
        return self.worker_detail(body["node"])

    # ------------------------------------------------------------ D48: Jarvis Chat
    CHAT_REFUSED = {"private_text_in_conversation": "Mail or calendar text is in this chat now, so web search is off. Clear the chat first. Nothing was sent.",
                    "private_query": "This search holds a private detail, so it can't be sent. Nothing was sent.",
                    "not_cj": "Only you may do that.", "bad_text": "Write a message of at most 2000 characters.",
                    "secret": "That looks like it holds a password, key, card or account number, so it wasn't sent anywhere.",
                    "research_refused": "Research could not start.",
                    "no_draft": "That draft was already handled.", "bad_action": "The request didn't say what to do.",
                    "not_waiting": "That message isn't waiting for an answer any more.",
                    "gmail_unwired": "Gmail access isn't wired into this build, so nothing was changed.",
                    "gmail_mutations_disabled": "Sending email is not switched on in this build (it comes with "
                                                "per-message approval in a later session). Nothing was sent.",
                    "gmail_refused": "Gmail refused that confirmation. Nothing was changed or sent.",
                    "mail_rule_refused": "That rule could not be saved. Nothing was saved.",
                    "no_undo": "There is nothing to undo on that reply.",
                    "undo_refused": "That could not be undone. Nothing was changed.",
                    "bad_origin": "That message could not be sent.",
                    "calendar_unwired": "Calendar access isn't wired into this build, so nothing was changed.",
                    "calendar_mutations_disabled": "Real Calendar changes are disabled until you review and accept "
                                                   "an exact proposed event in person. Nothing was created or changed.",
                    "calendar_refused": "Calendar refused that confirmation. Nothing was created or changed."}

    def chat(self, after=0):
        """The chat's messages after `after`, whether one is waiting for an answer, and a plain note
        when AI can't answer right now (so the page says so before CJ even asks)."""
        from jarvis_engine import chat
        if not self.connected:
            return {"connected": False, "messages": []}
        try:
            with self._store().connect() as conn:
                rows = chat.history(conn, after)
                waiting = conn.execute("SELECT COUNT(*) FROM chat_message WHERE state = 'pending'").fetchone()[0]
                mode, on = brain.mode(conn, chat.LANE), local.on(conn)
                live, thought = chat.streaming(conn), chat.thinking_of(conn)
                attribution = chat.attribution(conn)
                memory_used = self._memory_used(conn, rows)
                research = self._chat_research(conn, rows)
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "messages": []}
        note = None
        if mode == "off":
            note = chat.AI_OFF["refused_brain_off"]
        elif not on and mode in ("auto", "local"):
            note = chat.AI_OFF["refused_disabled"]
        return {"connected": True, "messages": rows, "waiting": waiting, "ai_note": note, "streaming": live,
                "thinking": thought, "attribution": attribution, "memory_used": memory_used,
                "research": research}

    @staticmethod
    def _chat_research(conn, rows):
        """D159: {message id (str): saved cited report} for the page only; the chat's own text never holds it."""
        from jarvis_engine import chat_report
        try:
            return chat_report.research_for(conn, rows)
        except (sqlite3.Error, ValueError):
            return {}

    @staticmethod
    def _memory_used(conn, rows):
        """{reply id (str): [fact ids]} for replies that used approved memory (ids only, never the text)."""
        from jarvis_engine import memory_facts
        out = {}
        try:
            for m in rows:
                if m.get("role") == "jarvis" and m.get("reply_to"):
                    ids = memory_facts.used_for(conn, "chat", str(m["reply_to"]))
                    if ids:
                        out[str(m["id"])] = ids
        except sqlite3.Error:
            return {}
        return out

    def chat_action(self, body, origin=None):
        """origin (v1.1.42, D169): where the message came from, given by the server handler only ('pc', 'phone',
        'phone_verified'); never read from the body. None = unknown (the confirm card always stays)."""
        from jarvis_engine import chat
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        action = body.get("action")
        allowed = {"send": {"text"}, "clear": set(), "confirm": {"id"}, "dismiss": {"id"}, "cancel": {"id"},
                   "undo": {"id"}}
        if action not in allowed or set(body) - {"action"} != allowed[action]:
            raise RuntimeRefused(400, self.CHAT_REFUSED["bad_action"])
        try:
            with self._store().connect() as conn:
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if action == "send":
                    chat.check(body["text"], "cj_gui")
                    if chat.morning_wanted(conn, body["text"]):  # D159: the morning brief or its settings, answered now
                        reply, mail = self._morning_chat_reply(conn, log, body["text"])
                        return {"id": chat.record_answered(conn, log, body["text"], reply, "cj_gui", mail=mail,
                                                           origin=origin), "message": "Sent."}
                    if chat.brief_wanted(conn, body["text"]):  # answered now, from the Situation facts
                        return {"id": chat.record_answered(conn, log, body["text"], self._brief_chat_text(), "cj_gui",
                                                           origin=origin), "message": "Sent."}
                    sent = chat.send(conn, log, body["text"], "cj_gui", origin=origin, ah=self._agents_home())
                    return {"id": sent, "message": "Done. You can undo it below." if chat.made_without_card(conn, sent)
                            else "Sent."}
                if action == "clear":
                    return {"cleared": chat.clear(conn, log, "cj_gui"), "message": "The chat history was cleared."}
                if action == "cancel":  # A109-01
                    chat.cancel(conn, log, body["id"], "cj_gui")
                    return {"message": "Stopping the answer."}
                if action == "dismiss":
                    chat.dismiss(conn, log, body["id"], "cj_gui")
                    return {"message": "Dismissed. Nothing was made."}
                if action == "undo":  # v1.1.42 (D169): only a reply made without a card
                    return {"message": chat.undo(conn, log, body["id"], "cj_gui")}
                card = chat.draft_kind(conn, body["id"])
                gmail_access = calendar_access = None
                if card in ("gmail_send", "gmail_actions", "mail_rescue"):
                    from jarvis_engine.gmail_workflows import GmailAccess
                    gmail_access = GmailAccess(self.home, self.allowed_base, self.resolver)
                if card == "calendar_op":
                    calendar_access = self._calendar_access()
                made = chat.confirm(conn, log, self._agents_home(), body["id"], "cj_gui", gmail=gmail_access,
                                    mutations_enabled=getattr(self, "_gmail_mutations_enabled", False),
                                    calendar=calendar_access,
                                    calendar_mutations_enabled=getattr(self, "_calendar_mutations_enabled", False))
                if card == "no_think":  # D50
                    return {"made": made, "message": "Asking again, without thinking."}
                if card == "web_query":  # D100
                    return {"made": made, "message": "Sent for search, once. The results appear in this chat."}
                if card == "gmail_send":
                    status = made.get("status") if isinstance(made, dict) else ""
                    text = {"sent": "Sent. The message is in Gmail's Sent folder.",
                            "draft_created": "A Gmail draft was created, but the send outcome is unknown. Check Gmail.",
                            }.get(status, "The send outcome is uncertain. Check Gmail's Sent and Drafts folders "
                                           "before trying again.")
                    return {"made": made, "message": text}
                if card == "gmail_actions":
                    results = made.get("results", []) if isinstance(made, dict) else []
                    done = sum(1 for r in results if not str(r.get("status", "")).startswith(("not_", "uncertain")))
                    return {"made": made, "message": "Applied %d of %d previewed Gmail changes. Undo is available "
                                                     "in Gmail Review." % (done, len(results))}
                if card == "mail_rule":  # D159
                    return {"made": made, "message": "Saved as rule %s. No mail was changed." % made.get("id")}
                if card == "mail_rescue":  # D159
                    results = made.get("results", []) if isinstance(made, dict) else []
                    done = sum(1 for r in results if r.get("status") == "reverted")
                    return {"made": made, "message": "Put back %d of %d listed messages. Nothing was deleted." % (done, len(results))}
                if card == "calendar_op":
                    op = made.get("operation", {}) if isinstance(made, dict) else {}
                    word = {"create": "created", "edit": "changed", "cancel": "cancelled"}.get(op.get("action"), "applied")
                    return {"made": made, "message": "The previewed Calendar event was %s." % word}
                return {"made": made, "message": "Done: %s." % ("agent %s was made" % made if isinstance(made, str)
                                                                   else "the task is in the agent's queue")}
        except chat.ChatRefused as ex:
            detail = getattr(ex, "detail", "")
            message = self.CHAT_REFUSED.get(ex.code, "That isn't allowed.")
            if ex.code == "undo_refused" and detail:
                message = detail + " Nothing was changed."
            elif ex.code in ("gmail_refused", "calendar_refused", "mail_rule_refused", "research_refused", "draft_refused") and detail:
                message = detail if ex.code == "research_refused" else detail + (" Nothing was changed or sent." if ex.code in ("gmail_refused", "mail_rule_refused")
                                    else " Nothing was created or changed.")
            raise RuntimeRefused(409 if ex.code in ("no_draft", "not_waiting", "no_undo", "undo_refused", "gmail_refused", "mail_rule_refused", "private_query", "research_refused", "draft_refused",
                                                     "private_text_in_conversation",
                                                     "gmail_mutations_disabled", "gmail_unwired",
                                                     "calendar_refused", "calendar_mutations_disabled",
                                                     "calendar_unwired") else 400, message)
        except agents.AgentRefused as ex:
            raise RuntimeRefused(409, self.AGENT_REFUSED.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")

    # ------------------------------------------------------------ D45: the sphere's layout
    def monitor_activity(self):
        """Read existing internal queues only; never enumerate host processes."""
        if not self.connected:
            return {"connected": False, "jobs": [], "counts": {}}
        try:
            with self._store().connect() as conn:
                counts = {"running": 0, "queued": 0, "failed": 0, "failed_24h": 0, "failed_7d": 0}
                running_agents = set()
                jobs = []
                now = dt.datetime.now(dt.timezone.utc)
                for table, owner, text, started, finished, kind in (
                    ("agent_task", "agent", "text", "started_ts", "finished_ts", "agent task"),
                    ("team_work", "worker", "kind", "claimed_ts", "finished_ts", "worker order")):
                    for state, count in conn.execute("SELECT state,count(*) FROM " + table + " GROUP BY state"):
                        key = "running" if state == "claimed" else state
                        if key in counts:
                            counts[key] += count
                    # v1.1.34 (D150 item 7): failed jobs in the last 24 h and 7 days, next to the lifetime total; a row
                    # counts by its finish time, else its created time (both formats the store writes are read)
                    for (when,) in conn.execute("SELECT COALESCE(" + finished + ",ts) FROM " + table + " WHERE state='failed'"):
                        try:
                            at = dt.datetime.fromisoformat(str(when).replace("Z", "+00:00"))
                        except (ValueError, TypeError):
                            continue
                        if at.tzinfo is None:
                            at = at.replace(tzinfo=dt.timezone.utc)
                        age = now - at
                        if age <= dt.timedelta(days=7):
                            counts["failed_7d"] += 1
                            if age <= dt.timedelta(hours=24):
                                counts["failed_24h"] += 1
                    if table == "agent_task":
                        running_agents.update(r[0] for r in conn.execute("SELECT DISTINCT agent FROM agent_task WHERE state='running'"))
                    rows = conn.execute("SELECT id," + owner + "," + text + ",state," + started + "," + finished +
                                        " FROM " + table + " ORDER BY CASE WHEN state IN ('running','claimed') THEN 0 "
                                        "WHEN state='queued' THEN 1 ELSE 2 END,id DESC LIMIT 100")
                    for row in rows:
                        duration = None
                        if row[4]:
                            try:
                                begin = dt.datetime.fromisoformat(row[4])
                                end = dt.datetime.fromisoformat(row[5]) if row[5] else now
                                if begin.tzinfo and end.tzinfo:
                                    duration = max(0, (end - begin).total_seconds())
                            except (ValueError, TypeError):
                                pass
                        jobs.append({"id": row[0], "owner": row[1], "description": row[2][:500],
                                     "state": row[3], "kind": kind, "duration_s": duration,
                                     "node": "agent:" + row[1] if table == "agent_task" else row[1]})
                return {"connected": True, "counts": counts, "running_agents": len(running_agents), "jobs": jobs,
                        "note": "Recorded queue states; running records alone do not prove a live executor. Stalled detection and owned-process resource attribution are unavailable. Project dispatch remains disabled."}
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "jobs": [], "counts": {}, "note": "Internal queues are unavailable."}

    def monitor_health(self):
        """Current core and supervised-service state from the engine's runtime records."""
        if not self.connected:
            return {"state": "unavailable", "timestamp": None, "components": [],
                    "reason": "The engine is not connected to this dashboard."}
        try:
            with self._store().connect() as conn:
                overview = control.overview(conn, self.reg, self.tree)
            components = [{"name": "Jarvis core", "kind": "core",
                           "state": "healthy" if overview["core"]["alive"] else "unhealthy",
                           "detail": "Core heartbeat is current." if overview["core"]["alive"] else "Core heartbeat is unavailable."}]
            for name, entry in sorted(self.reg.entries.items()):
                if entry.kind != "service":
                    continue
                node = overview["nodes"].get(name, {})
                if node.get("failed"):
                    state, detail = "unhealthy", "Service is marked failed."
                elif node.get("paused") or not entry.autostart and node.get("state") != "running":
                    state, detail = "disabled", "Service is paused or configured for on-demand use."
                elif node.get("state") == "running":
                    state, detail = "healthy", "Service is running."
                else:
                    state, detail = "unhealthy", "Expected service is not running."
                components.append({"name": name, "kind": "service", "state": state, "detail": detail})
            unhealthy = any(c["state"] == "unhealthy" for c in components)
            return {"state": "unhealthy" if unhealthy else "healthy", "timestamp":
                    dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
                    "components": components, "reason": "Current engine runtime records."}
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"state": "unavailable", "timestamp": None, "components": [],
                    "reason": "Engine service health records are unavailable."}

    def monitor_settings(self, body=None):
        """Monitor preferences use the existing engine_state DB; no telemetry is persisted."""
        from . import telemetry
        if not self.connected:
            if body is None:
                return telemetry.settings()
            raise RuntimeRefused(409, "Engine not connected; monitor settings were not saved.")
        try:
            with self._store().connect() as conn:
                row = conn.execute("SELECT value FROM engine_state WHERE key=?", (telemetry.KEY,)).fetchone()
                try:
                    current = telemetry.settings(json.loads(row[0])) if row else telemetry.settings()
                except (ValueError, TypeError):
                    current = telemetry.settings()
                if body is None:
                    return current
                if not isinstance(body, dict):
                    raise ValueError("Monitor settings must be an object.")
                new = telemetry.settings(dict(current, **body))
                conn.execute("INSERT INTO engine_state (key,value,ts) VALUES (?,?,datetime('now')) "
                             "ON CONFLICT(key) DO UPDATE SET value=excluded.value,ts=excluded.ts",
                             (telemetry.KEY, json.dumps(new)))
                actionlog.ActionLog(conn, self.tree.nodes()).write("setting", "jarvis", "cj_gui",
                                                                 code="system_monitor", detail="Monitor preferences saved")
                return new
        except (ValueError, TypeError) as ex:
            raise RuntimeRefused(400, str(ex))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis data is unavailable; monitor settings were not saved.")

    def sphere_layout(self):
        """{"connected", "positions": {id: [x, y, z]}, "open": [groups]}. Before the first sphere
        write, a saved D42 2D layout is shown migrated (sphere.migrate_2d); damaged data = empty."""
        from . import sphere
        if not self.connected:
            return {"connected": False, "positions": {}, "open": []}
        try:
            with self._store().connect() as conn:
                return dict(self._read_sphere(conn), connected=True)
        except (dataroot.DataRootRefused, db.DbRefused):
            return {"connected": False, "positions": {}, "open": []}

    @staticmethod
    def _read_sphere(conn):
        from . import sphere
        row = conn.execute("SELECT value FROM engine_state WHERE key = ?", (sphere.KEY,)).fetchone()
        if row is not None:
            return sphere.clean_layout(row[0])
        old = conn.execute("SELECT value FROM engine_state WHERE key = ?", (sphere.OLD_KEY,)).fetchone()
        return {"positions": sphere.migrate_2d(old[0] if old else None), "open": []}

    def set_sphere_layout(self, body):
        """CJ moves one node in 3D, opens or closes a group, or resets the layout; one logged
        "setting layout" row each (actor cj_gui)."""
        from . import sphere
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        try:
            with self._store().connect() as conn:
                new, what = sphere.change(self._read_sphere(conn), body)
                conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) "
                             "DO UPDATE SET value = excluded.value, ts = excluded.ts", (sphere.KEY, json.dumps(new)))
                conn.execute("DELETE FROM engine_state WHERE key = ?", (sphere.OLD_KEY,))  # the D42 layout is migrated now
                actionlog.ActionLog(conn, self.tree.nodes()).write("setting", "jarvis", "cj_gui", code="layout",
                                                                   detail=what[:120])
        except sphere.LayoutRefused as ex:
            raise RuntimeRefused(ex.code, ex.message)
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return dict(new, connected=True)

    # ------------------------------------------------------------ D47: one-off requests and the team switch
    def autonomy(self, body=None, actor="cj_gui", step_up=None):
        """v1.1.40 (D166): the Control Center areas. No body = the view; {"area", "level"} = CJ sets one area."""
        from jarvis_engine import autonomy
        if not self.connected:
            if body is None:
                return {"connected": False}
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        try:
            with self._store().connect() as conn:
                if body is not None:
                    if not isinstance(body, dict) or set(body) != {"area", "level"}:
                        raise RuntimeRefused(400, "Say which area and on or off.")
                    log = actionlog.ActionLog(conn, self.tree.nodes())
                    try:
                        autonomy.set_level(conn, log, body["area"], body["level"], actor, step_up=step_up)
                    except PermissionError as ex:
                        raise RuntimeRefused(403, str(ex))
                    except ValueError as ex:
                        raise RuntimeRefused(400, str(ex))
                return {"connected": True, **autonomy.view(conn)}
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")

    def freedoms(self, body=None, actor="cj_gui", step_up=None):
        """v1.1.42 (D167/D169): the three freedom switches, the trusted list and the held trusted-list emails. No body =
        the view (held / recent rows with a short preview, never a whole body). Actions, exactly one of:
        {"action": "set_switch", "switch", "on"}, {"action": "set_trusted", "address", "add"}, {"action": "undo", "id"}.
        `actor` and `step_up` come from the handler (None, "fresh" = the password on this request, "window"; plan audit
        r4 L5: the phone raises only with "fresh"), never from the body."""
        from jarvis_engine import freedoms, trusted_send
        if not self.connected:
            if body is None:
                return {"connected": False}
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        shapes = {"set_switch": {"action", "switch", "on"}, "set_trusted": {"action", "address", "add"},
                  "undo": {"action", "id"}}
        try:
            with self._store().connect() as conn:
                if body is not None:
                    if not isinstance(body, dict) or body.get("action") not in shapes or set(body) != shapes[body["action"]]:
                        raise RuntimeRefused(400, "Say which switch, address or held email.")
                    log = actionlog.ActionLog(conn, self.tree.nodes())
                    try:
                        if body["action"] == "set_switch":
                            freedoms.set_switch(conn, log, body["switch"], body["on"], actor, step_up=step_up)
                        elif body["action"] == "set_trusted":
                            freedoms.set_trusted(conn, log, body["address"], body["add"], actor, step_up=step_up)
                        else:
                            trusted_send.undo(conn, log, body["id"], actor)
                    except PermissionError as ex:
                        raise RuntimeRefused(403, str(ex))
                    except ValueError as ex:
                        raise RuntimeRefused(400, str(ex))
                held = trusted_send.recent(conn)
                return {"connected": True, **freedoms.view(conn), "held": held}
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")

    def control_request(self, body):
        """{"action": "backup_now" | "test_alert"} (the core carries it out on its next tick) or
        {"action": "team", "on": bool}; CJ's, logged."""
        from jarvis_engine import page_requests
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        action = body.get("action")
        if action == "team":
            if set(body) != {"action", "on"} or not isinstance(body["on"], bool):
                raise RuntimeRefused(400, "Say on or off.")
        elif action not in page_requests.WHATS or set(body) != {"action"}:
            raise RuntimeRefused(400, "That isn't something this page can ask for.")
        try:
            with self._store().connect() as conn:
                log = actionlog.ActionLog(conn, self.tree.nodes())
                if action == "team":
                    team.set_enabled(conn, log.write, body["on"], "cj_gui")
                    return {"action": "team", "on": body["on"],
                            "message": "The prospecting team is switched %s. Nothing is ever sent to anyone." % (
                                "on" if body["on"] else "off")}
                page_requests.ask(conn, log, action, "cj_gui")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"action": action, "message": {
            "backup_now": "Asked for a backup now. Jarvis makes it within a few seconds; Health shows the result.",
            "test_alert": "Asked for a test alert. It goes to your own email and phone within a minute."}[action]}

    def set_profile(self, name):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(name, str) or name not in profiles.PROFILES:
            raise RuntimeRefused(400, "That isn't one of Jarvis's profiles.")
        try:
            with self._store().connect() as conn:
                profiles.use(conn, actionlog.ActionLog(conn, self.tree.nodes()), name, "cj_gui")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"name": name, "text": profiles.PROFILES[name]["text"]}

    def decide(self, item_id, decision, sha):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(item_id, int) or isinstance(item_id, bool) or item_id < 1 or decision not in ("approve", "reject"):
            raise RuntimeRefused(400, "The request didn't say which item or what to do.")
        if not isinstance(sha, str) or len(sha) != 64:
            raise RuntimeRefused(400, "The request didn't carry the item's check code. Reload the page.")
        check = lambda payload: aq.files_ok(self.home, self.allowed_base, self.resolver, payload)  # noqa: E731
        try:
            with self._store().connect() as conn:
                return {"id": item_id, "state": aq.decide(conn, actionlog.ActionLog(conn, self.tree.nodes()), item_id,
                                                          decision, sha, "cj_gui", files_check=check)}
        except aq.QueueRefused as ex:
            raise RuntimeRefused(404 if ex.code == "not_found" else 409, {
                "not_found": "There's no item with that number.",
                "already_decided": "That item was already decided.",
                "changed": "That item changed since this page showed it, so nothing was decided. Reload and look again.",
                "expired": "That item waited too long and was set aside, so it wasn't approved.",
                "not_ready": "That item isn't waiting for your review."}.get(ex.code, "That isn't allowed."))
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")

    # ------------------------------------------------------------ Step 4: alerts, health, tasks, settings
    def _step4(self, conn, summary=None):
        """Plain, label-only data for the alerts panel, the health tile and the inbox."""
        if conn is None:
            return {"alerts": [], "health": None, "tasks": [], "settings": None, "summaries": {}}
        shown = alerts.listing(conn, ("open",), limit=50) + [a for a in alerts.listing(conn, ("acked",), limit=10)]
        out_alerts = []
        for a in shown:
            m = alerts.render(a, self.cfg.alerts.gui_url)
            out_alerts.append({"id": a["id"], "level": a["level"], "state": a["state"], "node": a["node"],
                               "title": m.push_title.split(": ", 1)[-1], "body": m.body, "when": a["ts"],
                               "count": a["count"], "acked_by": a["acked_by"], "acked_at": a["acked_ts"]})
        h = conn.execute("SELECT code, detail, ts FROM action_log WHERE kind = 'health' ORDER BY id DESC LIMIT 1").fetchone()
        last_ok = conn.execute("SELECT ts FROM action_log WHERE kind = 'health' AND code = 'ok' ORDER BY id DESC LIMIT 1").fetchone()
        hb_code, hb_ts = heartbeat.last(conn)
        alive, tick, _age = control.core_alive(conn)
        status, text = health_status(alive, h[0] if h else None, h[2] if h else None)
        stuck = alerts.network_stuck(conn) if alive else None  # D31: shown at once; the WARN itself waits to be sent
        if stuck:
            status = "red" if status == "red" else "amber"
            text += (" Jarvis can't send anything right now: its connections out are stuck and %d %s waiting. "
                     "They go out once it clears." % (stuck["waiting"], "message is" if stuck["waiting"] == 1
                                                     else "messages are"))
        health = {"status": status, "ok": status == "green", "checked_at": h[2] if h else None, "text": text,
                  "last_ok_at": last_ok[0] if last_ok else None,
                  "parts": dict(p.split("=", 1) for p in h[1].split(",") if "=" in p) if h else {},
                  "heartbeat": hb_code, "heartbeat_at": hb_ts,
                  "heartbeat_text": heartbeat_text(hb_code),
                  "core_running": alive, "last_tick": tick,
                  "network": {"stuck": bool(stuck), "waiting": stuck["waiting"] if stuck else 0,
                              "since": stuck["since"] if stuck else None}}
        f = digest.facts(conn, self.reg, self.tree, summary)
        from jarvis_engine import availability as av
        avstate=dict(av.settings(conn),mute=av.mute_state(conn),critical_wake=[n for n in self.tree.nodes() if av.critical_wake(conn,n)])
        return {"alerts": out_alerts, "health": health,
                "tasks": [{"id": t["id"], "node": t["node"], "title": t["title"], "body": t["body"], "when": t["ts"]}
                          for t in tasks.open_tasks(conn)],
                "settings": {"quiet_hours": alerts.setting(conn, "quiet_hours"),
                             "live_production": alerts.setting(conn, "live_production"),
                             "quiet_from": avstate['quiet_from'], "quiet_to": avstate['quiet_to'],'availability':avstate},
                "summaries": {n: digest.node_summary(n, f) for n in self.reg.entries}}

    def ack(self, alert_id):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if not isinstance(alert_id, int) or isinstance(alert_id, bool) or alert_id < 1:
            raise RuntimeRefused(400, "The request didn't say which alert.")
        try:
            with self._store().connect() as conn:
                done = alerts.ack(conn, actionlog.ActionLog(conn, self.tree.nodes()), alert_id, "cj_gui")
                a = alerts.get(conn, alert_id)
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        if a is None:
            raise RuntimeRefused(404, "There's no alert with that number.")
        if not done:
            raise RuntimeRefused(409, "That alert was already %s." % ("acknowledged" if a["state"] == "acked" else "closed"))
        return {"id": alert_id, "state": "acked"}

    def set_setting(self, name, on):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if name not in alerts.SETTINGS or not isinstance(on, bool):
            raise RuntimeRefused(400, "That isn't a setting this page can change.")
        try:
            with self._store().connect() as conn:
                alerts.set_setting(conn, actionlog.ActionLog(conn, self.tree.nodes()), name, on, "cj_gui")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")
        return {"name": name, "on": on}

    @staticmethod
    def _stats(s, rows):
        s = s or {}
        return {"starts": s.get("starts", 0), "restarts": s.get("restarts", 0), "exits": s.get("exits", 0),
                "runs": s.get("runs", 0), "avg_ms": s.get("avg_ms"), "max_ms": s.get("max_ms"),
                "failures": s.get("failures", 0), "model_cost": MODEL_COST_NOTE,
                "recent": [{"ts": r["ts"], "kind": r["kind"], "code": r["code"]} for r in (rows or [])]}

    @staticmethod
    def _last_result(name, e, summary, rows):
        if name == WATCHER and summary:
            return {"when": summary.get("generated_at"), "projects": len(summary.get("projects") or []),
                    "mount": (summary.get("mount") or {}).get("state"), "error": summary.get("error"),
                    "duration_ms": summary.get("duration_ms")}
        for r in rows or []:
            if r["kind"] in ("job_run", "health", "run"):
                return {"when": r["ts"], "code": r["code"], "detail": r["detail"]}
        return None

    # ------------------------------------------------------------ controls (token-protected in the server)
    def _control(self, fn, target, **kw):
        if not self.connected:
            raise RuntimeRefused(409, "Jarvis's engine isn't connected to this page, so nothing was changed.")
        if target != control.ALL and target not in self.reg.entries:
            raise RuntimeRefused(404, "There's no service or job by that name.")
        try:
            with self._store().connect() as conn:
                return fn(conn, target, "cj_gui", list(self.reg.entries),
                          log=actionlog.ActionLog(conn, self.tree.nodes()), **kw)
        except control.ControlRefused as ex:
            if ex.code == "parent_paused":
                raise RuntimeRefused(409, "Its parent (or all of Jarvis) is still paused. Resume that first.")
            raise RuntimeRefused(409, "That isn't allowed.")
        except (dataroot.DataRootRefused, db.DbRefused):
            raise RuntimeRefused(409, "Jarvis's data folder isn't usable, so nothing was changed.")

    def pause(self, target):
        return self._control(control.pause, target)

    def resume(self, target):
        anc = lambda n: [a for a in self.tree.ancestors(n) if a in self.reg.entries]
        return self._control(control.resume, target, ancestors_of=anc)
