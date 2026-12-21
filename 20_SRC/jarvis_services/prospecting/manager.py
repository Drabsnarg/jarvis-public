"""The prospecting manager's planning pass (D18 "the manager keeps its workers working";
STEP5_DESIGN sections 3, 4, 7). Rules only, no AI. Each pass:

1. beat, and do nothing while it (or the engine, or an ancestor) is paused;
2. move review items past their expiry to held (approval_queue.expire);
3. plan: one search order per (area, category) every search_every_h hours, never two open at once;
   one build order per flagged business that has no queue item yet; another build for an item
   waiting for AI once ai_retry_min has passed since its last try, doubling after each try, at most
   daily, and none at all while the sample-maker's AI budget is 0 (D33 H3). A business whose build order
   was given up gets no new one (its suggested fix says why);
4. watch: an order claimed for longer than stuck_min is counted as a failed try (tried again while
   tries remain); a worker the core reports running whose beat is older than stuck_min is hung, so
   the manager asks the core to restart it (team.request_restart; at most once per stuck_min);
5. escalate: orders given up after max_attempts -> ONE plain-English suggested-fix task for that
   worker (template, no AI; none while one is open) and one WARN alert "team_work_failed".
A pass that changed something writes one "run" row; a quiet pass writes nothing.
"""
import datetime as dt
import json
import time

from jarvis_engine import alerts, approval_queue as aq, control, tasks, team, worker_config, availability

from . import finder

ESCALATED_PREFIX = "team:escalated:"


def _epoch(ts):
    try:
        d = dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    return (d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)).timestamp()


class Manager:
    def __init__(self, conn, log, settings, ancestors=(), wall=time.time):
        self.conn, self.log, self.s, self.ancestors, self.wall = conn, log, settings, tuple(ancestors), wall
        self.requested = {}
        self.said_no_area = False
        self.said_no_budget = False

    def step(self):
        now = self.wall()
        team.beat(self.conn, team.MANAGER, now)
        if control.paused(self.conn, team.MANAGER, self.ancestors):
            return "paused"
        quiet=availability.quiet(self.conn,now)
        out = {"expired": aq.expire(self.conn, self.log, now), "searches": 0 if quiet else self.plan_searches(now),
               "builds": 0 if quiet else self.plan_builds(now), "unstuck": self.unstick_orders(now), "restarts": self.watch_workers(now),
               "escalated": self.escalate(now)}
        if any(out.values()):
            self.log("run", team.MANAGER, "service", code="ok",
                     detail=",".join("%s=%d" % (k, v) for k, v in out.items() if v))
        return out

    # ------------------------------------------------------------ planning
    def plan_searches(self, now):
        if control.node_lifecycle(self.conn,team.FINDER)!='active':return 0
        settings = worker_config.effective_settings(self.conn, team.MANAGER, self.s)
        if not (settings.areas and settings.categories):
            if not self.said_no_area:
                self.log("run", team.MANAGER, "service", code="no_area")
                self.said_no_area = True
            return 0
        last, open_ = {}, set()
        for args, ts, n_open in self.conn.execute(
                "SELECT args, MAX(ts), SUM(state IN ('queued', 'claimed')) FROM team_work WHERE kind = 'search' "
                "GROUP BY args"):
            a = json.loads(args)
            key = (a.get("area"), a.get("category"))
            last[key] = _epoch(ts) or 0
            if n_open:
                open_.add(key)
        n = 0
        for area in settings.areas:
            for cat in settings.categories:
                key = (area, cat)
                if key in open_ or (key in last and now - last[key] < settings.search_every_h * 3600):
                    continue
                team.add_order(self.conn, "search", {"area": area, "category": cat}, now)
                n += 1
        return n

    def _builds(self):
        """(prospect ids with an open build order, prospect ids whose build was given up)."""
        open_, failed = set(), set()
        for args, state in self.conn.execute("SELECT args, state FROM team_work WHERE kind = 'build' AND "
                                             "state IN ('queued', 'claimed', 'failed')"):
            pid = json.loads(args).get("prospect")
            (failed if state == "failed" else open_).add(pid)
        return open_, failed

    def plan_builds(self, now):
        if control.node_lifecycle(self.conn,team.MAKER)!='active':return 0
        open_, failed = self._builds()
        n = 0
        for pid in finder.flagged_without_item(self.conn):
            if pid not in open_ and pid not in failed:
                team.add_order(self.conn, "build", {"prospect": pid}, now)
                n += 1
        waiting = aq.waiting_for_ai(self.conn)
        if waiting and self.ai_budget_zero():
            if not self.said_no_budget:  # D33 H3: it cannot succeed, so it is not retried (logged once)
                self.log("run", team.MANAGER, "service", code="ai_budget_zero", detail="waiting=%d" % len(waiting))
                self.said_no_budget = True
            return n
        for _item, pid, tries, updated in waiting:
            if pid in open_ or pid in failed:
                continue
            if now - (_epoch(updated) or now) >= self.retry_wait_s(tries):
                team.add_order(self.conn, "build", {"prospect": pid, "retry": tries + 1}, now)
                n += 1
        return n

    def retry_wait_s(self, tries):
        """D33 H3: ai_retry_min after the first try, doubling each try, at most one day."""
        return min(86400, self.s.ai_retry_min * 60 * 2 ** min(tries, 16))

    def ai_budget_zero(self):
        """True while the sample-maker's AI budget (its own cap or any ancestor's, as the core wrote them)
        is 0, or unknown: no try could succeed until CJ changes it (which restarts the team)."""
        lim = team.read_limits(self.conn, team.MAKER)
        return lim is None or any(cap <= 0 for _name, cap in lim["chain"])

    # ------------------------------------------------------------ watching
    def unstick_orders(self, now):
        n = 0
        for o in team.orders(self.conn, states=("claimed",)):
            if control.paused(self.conn,o['worker'],(team.MANAGER,)):continue
            if now - (_epoch(o["claimed_ts"]) or now) > self.s.stuck_min * 60:
                team.finish(self.conn, o["id"], False, "stuck", now, self.s.max_attempts)
                n += 1
        return n

    def watch_workers(self, now):
        if not control.core_alive(self.conn)[0]:
            return 0  # without a running core the status rows are old; nothing to judge
        n = 0
        for w in team.WORKERS:
            if control.paused(self.conn,w,(team.MANAGER,)):continue
            row = self.conn.execute("SELECT state, ts FROM runtime_status WHERE node = ?", (w,)).fetchone()
            if not row or row[0] != "running":
                continue
            since = max(team.last_beat(self.conn, w) or 0, _epoch(row[1]) or 0)
            limit = self.s.stuck_min * 60
            if now - since <= limit or now - self.requested.get(w, -1e18) <= limit:
                continue
            team.request_restart(self.conn, self.log, w, now)
            self.requested[w] = now
            n += 1
        return n

    def escalate(self, now):
        n = 0
        for w in team.WORKERS:
            key = ESCALATED_PREFIX + w
            seen = int(team._get(self.conn, key) or 0)
            rows = [o for o in team.orders(self.conn, states=("failed",)) if o["worker"] == w and o["id"] > seen]
            if not rows:
                continue
            team._put(self.conn, key, str(max(o["id"] for o in rows)))
            if self.conn.execute("SELECT 1 FROM task WHERE node = ? AND state = 'open'", (w,)).fetchone():
                continue  # one suggestion at a time; it already says what to do
            alert_id = alerts.raise_alert(self.conn, self.log, w, "team_work_failed", "warn",
                                          tried="orders=%d,last=%s" % (len(rows), rows[-1]["result"][:30]),
                                          wall=lambda: now)
            write_task(self.conn, self.log, w, rows, alert_id, now)
            n += 1
        return n


WHAT = {team.FINDER: "look for business websites", team.MAKER: "build sample sites"}
NEXT = {"no_search_source": "No web search is switched on yet, so the site-finder has nothing to search with. "
                            "Choosing a search source is your decision (see the Step 5 handoff).",
        "stuck": "It stopped answering in the middle of a job; Jarvis restarted it. If this repeats, look at its "
                 "Stats tab and the error file in Jarvis's logs folder."}


def write_task(conn, log, worker, failed, alert_id, now):
    """The suggested fix for a worker whose jobs keep failing (D23: written, never done)."""
    when = dt.datetime.fromtimestamp(now).astimezone().strftime("%a %d %b %Y, %H:%M")
    last = failed[-1]["result"] or "unknown"
    lines = ["What failed: %s could not %s; Jarvis tried %d job(s) %d times each and then set them aside."
             % (worker, WHAT.get(worker, "do its work"), len(failed), failed[-1]["attempts"]),
             "When: %s" % when, "What it said last: %s" % last, "Its last log lines:"]
    lines += ["  - " + x for x in tasks.last_lines(conn, worker)] or ["  - (none)"]
    lines += ["Obvious next step: " + NEXT.get(last.split(",")[0], "if its code or inputs changed recently, ask Claude "
                                                                    "Code to fix it and have Codex check the fix."),
              "Then resume it with: %s" % alerts.cli_command("resume --service %s" % worker),
              "Nothing was sent to anyone, and Jarvis has not changed anything itself."]
    cur = conn.execute("INSERT INTO task (ts, node, kind, title, body, alert_id) VALUES (?, ?, 'proposed_fix', ?, ?, ?)",
                       (alerts.iso(alerts.utc_now(lambda: now)), log.node(worker), "%s keeps failing its work" % worker,
                        "\n".join(lines), alert_id))
    log.write("task", worker, "service", code="proposed_fix", detail="team_work_failed", count=cur.lastrowid)
    return cur.lastrowid
