"""D159: the mail rule runner. Applies CJ's confirmed mail rules (mail_rules.py) to NEW mail, with no model call.

WIRING (coordinator decision, D159): it runs as its OWN background core job (core._mail_rules, a Worker like the research
watchlists), never inside the inbox-watcher agent run, so the watcher's "never changes mail" promise stays true. The tick thread
only does local checks (switch on, an active rule, interval); with the switch OFF or no rule it makes ZERO Gmail calls.
job() = the gates, then ONE bounded read of recent Inbox ids (read-only service, page of LIST_LIMIT, after: 2 days), then run().

What it does, in order, every call (a refusal at any step changes nothing):
1. CJ's switch "Mail rules move mail" (engine_state key KEY; default OFF; a missing or damaged value is OFF). Only CJ's own
   actors (cj_gui / cj_cli) can turn it on or off. It is read again before EVERY batch, so turning it off, pausing Jarvis,
   killing or pausing the inbox-watcher, or revoking the central "gmail / mail_change" decision stops the very next batch.
2. Gates before every batch: the switch; engine pause / kill and the Agents group and the inbox-watcher's own stop state
   (agents.stopped); permissions.check("gmail", "mail_change"); the connected account must still be the account in use.
3. Gmail: a disconnected account (GmailUnavailable) or any failed call is reported with its reason and is never "done".
4. The caller passes message IDS only. Everything else is read live from Gmail for each id (labels, sender, subject, Gmail's
   own received time); nothing in the caller's rows or in the mail is trusted for who or when.
5. NEW mail only: the message must be in the Inbox, received (Gmail's server time) after the later of the moment CJ turned
   the switch on and the moment CJ confirmed the rule, and not older than MAX_AGE_S. Older mail is never touched.
6. Matching is strict. The sender is parsed from the From header into ONE address (a bare address, or the last <address>
   after a display name); a display name never matches; anything else (two addresses, a cut-off header, odd syntax) does
   not match. A domain rule matches the EXACT domain only: @school.edu matches a@school.edu and not a@mail.school.edu
   (subdomains do NOT match; write a rule for the subdomain), not evil-school.edu, not school.edu.evil.com.
7. Two rules match one message: the LOWEST rule number (the one CJ confirmed first) wins and only its actions run; the
   other is not applied to that message. If the winning rule is skipped (protection), the message is left alone.
8. Skip protection: a category or subject rule never touches mail from CJ's own address or from a sender on CJ's allow /
   never-spam list (all its actions are withheld, not only the archive).
9. Actions are exactly: label JARVIS/<name>, archive, mark read, one message and one action per apply_agent batch (so one
   vanished message cannot abort others), through the existing journaled Triage.apply_agent under the fixed name RUNNER:
   claimed in the triage journal before the first effect, labels_before recorded, undoable in Gmail Review, seen by the
   rescue pass (kind "agent", op label / archive). The journal record carries rule=<id> (no mail text). Never send, draft,
   spam, trash or delete.
10. At most once: the triage journal is the ledger. Any batch RUNNER ever claimed for a message (whatever its status:
   done, uncertain, undone by CJ, rescued, interrupted) blocks the runner from touching that message again. A crash half
   way leaves the message partly done and is never completed by a later run; CJ finishes it by hand.
11. Per-run cap: settings per_run (default 10, at most 25) messages moved per call; the rest wait for the next call and
   are re-checked then (still new, still in the Inbox).
"""
import datetime as dt
import re

from . import control, gmail_triage, mail_rules, permissions

RUNNER = "mail-rules"
WATCHER = "inbox-watcher"
KEY = "mailrules:runner"
DEFAULT_PER_RUN = 10
PER_RUN_MAX = 25
MAX_AGE_S = 3 * 86400
FUTURE_SLACK_S = 300
MAX_CANDIDATES = 200
APPLIED = ("labeled", "archived", "marked_read")
_ADDR = re.compile(r"[a-z0-9._%+'-]{1,64}@[a-z0-9-]{1,63}(?:\.[a-z0-9-]{1,63})*\.[a-z]{2,24}")
_NAMED = re.compile(r"^(?:\"[^\"<>]*\"|[^<>\"]*?)\s*<([^<>\s,;]+)>$")
HEADER_LIMIT = 120  # gmail_triage._snapshot cuts a sender at this length: a value this long may be cut, so it never matches
PROTECTED_LABELS = frozenset({"SPAM", "TRASH", "DRAFT", "SENT"})
LAST_KEY = "mailrules:lastrun"
INTERVAL_S = 300          # one pass every 5 minutes (the mail watch's own tick is 30 s; its schedules are hourly)
START_DELAY_S = 60        # first pass a minute after the core starts
BACKOFF_MAX_S = 1800      # after a Gmail failure the gap doubles each time, up to 30 minutes, and resets after a clean pass
LIST_LIMIT = 25           # one page: Gmail's own bounded search page (gmail_workflows.MAX_MESSAGES)
LIST_DAYS = 2
FAIL_STATES = frozenset({"gmail_unavailable", "gmail_error"})


# ---------------------------------------------------------------- CJ's switch
def settings(conn):
    """{"enabled": bool, "per_run": int, "enabled_at": float}. Missing or damaged = OFF (fail closed)."""
    import json
    off = {"enabled": False, "per_run": DEFAULT_PER_RUN, "enabled_at": 0.0}
    try:
        row = conn.execute("SELECT value FROM engine_state WHERE key=?", (KEY,)).fetchone()
        if row is None:
            return off
        value = json.loads(row[0])
        if not isinstance(value, dict):
            return off
        per_run, at = value.get("per_run"), value.get("enabled_at")
        shown = per_run if type(per_run) is int and 1 <= per_run <= PER_RUN_MAX else DEFAULT_PER_RUN
        if value.get("enabled") is not True or shown != per_run or type(at) not in (int, float) or at <= 0:
            return dict(off, per_run=shown)  # OFF; CJ's chosen limit is still shown
        return {"enabled": True, "per_run": per_run, "enabled_at": float(at)}
    except Exception:
        return off


def save_settings(conn, log, values, actor, now=None):
    """CJ only (cj_gui / cj_cli). values = exactly {"enabled": bool, "per_run": 1..25}. Turning it ON stamps the moment:
    mail received before it is never touched."""
    import json
    import time
    if actor not in control.CJ_ACTORS:
        raise PermissionError("not_cj")
    if not isinstance(values, dict) or set(values) != {"enabled", "per_run"}:
        raise ValueError("Mail-rule settings are exactly enabled and per_run")
    enabled, per_run = values["enabled"], values["per_run"]
    if not isinstance(enabled, bool) or type(per_run) is not int or not 1 <= per_run <= PER_RUN_MAX:
        raise ValueError("enabled is on or off; per_run is 1 to %d" % PER_RUN_MAX)
    before = settings(conn)
    when = float(time.time() if now is None else now)
    value = {"enabled": enabled, "per_run": per_run,
             "enabled_at": (before["enabled_at"] if enabled and before["enabled"] else when) if enabled else 0.0}
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, ts=excluded.ts", (KEY, json.dumps(value, sort_keys=True)))
    log.write("setting", "jarvis", actor, code="mail_rules_runner", detail="on=%d,per_run=%d" % (int(enabled), per_run))
    return settings(conn)


# ---------------------------------------------------------------- strict matching
def sender_address(header):
    """The ONE address in a From header, lowercase, or "" when it cannot be read with certainty. A display name is never used."""
    if not isinstance(header, str) or not header.strip() or len(header) >= HEADER_LIMIT:
        return ""
    value = header.strip()
    m = _NAMED.fullmatch(value)
    candidate = m.group(1) if m else value
    candidate = candidate.lower()
    return candidate if _ADDR.fullmatch(candidate) else ""


def rule_matches(rule, row, classification, address):
    """Pure. `row` = live {"subject"}; `address` = sender_address() of the live From header."""
    w = rule["when"]
    if "sender" in w and (not address or address != w["sender"]):
        return False
    if "domain" in w and (not address or address.rsplit("@", 1)[-1] != w["domain"].lstrip("@")):
        return False
    if "subject_contains" in w and w["subject_contains"] not in " ".join((row.get("subject") or "").split()).casefold():
        return False
    if "category" in w and classification != w["category"]:
        return False
    return True


def _epoch(received):
    try:
        text = received.strip()
        if text.endswith(("Z", "z")):
            text = text[:-1] + "+00:00"
        when = dt.datetime.fromisoformat(text)
        if when.tzinfo is None:
            return None  # a time with no zone is not Gmail's server time: never trusted
        return when.timestamp()
    except Exception:
        return None


# ---------------------------------------------------------------- gates
SETTLE_AFTER = 900  # seconds: a younger unsettled batch may still be running (v1.1.39 audit r8)


def gate(conn, log=None):
    """None when a batch may run now, else a short reason. Read fresh; any read error stops the run."""
    try:
        if not settings(conn)["enabled"]:
            return "off"
        if control.engine_state(conn) != "running":
            return "paused"
        from . import agents
        why = agents.stopped(conn, WATCHER)
        if why:
            return "watcher_" + why
        if not permissions.check(conn, "gmail", "mail_change", actor="core", log=log):
            return "permission_refused"
        return None
    except Exception:
        return "gate_error"


REASONS = {
    "off": "Mail rules are switched off, so nothing was moved.",
    "paused": "Jarvis is paused or stopped, so nothing was moved.",
    "watcher_paused": "The inbox-watcher is paused, so nothing was moved.",
    "watcher_killed": "The inbox-watcher is stopped, so nothing was moved.",
    "watcher_inactive": "The inbox-watcher is switched off, so nothing was moved.",
    "permission_refused": "The permission layer refused mail changes, so nothing was moved.",
    "gate_error": "Jarvis could not read its own stop state, so nothing was moved.",
    "no_rules": "You have no confirmed mail rules, so nothing was moved.",
}


def _new_report():
    return {"state": "ok", "reason": "", "moved": [], "already": [], "uncertain": [], "failed": [], "skipped": {},
            "waiting": 0}


def _skip(rep, why):
    rep["skipped"][why] = rep["skipped"].get(why, 0) + 1


def _active(conn):
    """CJ's confirmed rules as saved right now, lowest number first."""
    return sorted(mail_rules.rules(conn), key=lambda r: int(r["id"][1:]) if re.fullmatch(r"r\d+", r["id"]) else 10 ** 9)


def _floor(conn, rule_id):
    """Mail received before this moment is not this rule's: the later of CJ's switch-on and confirm times, read now."""
    return max(settings(conn)["enabled_at"], mail_rules.confirmed_at(conn, rule_id) or 0.0)


def _still_ok(conn, rule, received):
    """v1.1.39 audit r1: the exact rule is still saved and still covers this message (CJ may have removed it, or switched
    off and on again, while the pass was running)."""
    return rule in mail_rules.rules(conn) and received >= _floor(conn, rule["id"])


def _authorized(conn, log, rule, received):
    """v1.1.39 audit r3: every stop read as ONE decision, in a write transaction closed before Gmail is called. CJ's switch-off,
    rule removal or pause commits either before it (seen: no change) or after it (that one change was already authorized)."""
    from . import agents

    @agents.atomic
    def decide(c):
        return gate(c, log) is None and _still_ok(c, rule, received)
    return decide(conn)


def run(conn, log, gmail, message_ids, *, account_id=None, now=None, cancelled=None):
    """Apply CJ's confirmed rules to these message ids (the new mail the watcher saw). Returns a report:
    state ok | off | paused | watcher_* | permission_refused | gate_error | no_rules | gmail_unavailable | gmail_error;
    moved = [{"id", "rule", "ops"}] (only changes Gmail confirmed), already, uncertain, failed, skipped {reason: n},
    waiting (over the per-run cap). A message is counted in `moved` only after Gmail accepted every action it was given."""
    import time
    from .gmail_workflows import GmailUnavailable
    rep = _new_report()
    when = float(time.time() if now is None else now)
    why = gate(conn, log)
    if why:
        return dict(rep, state=why, reason=REASONS.get(why, why))
    cfg = settings(conn)
    if not _active(conn):
        return dict(rep, state="no_rules", reason=REASONS["no_rules"])
    ids, seen = [], set()
    for ident in message_ids or ():
        if isinstance(ident, str) and ident not in seen and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", ident):
            seen.add(ident)
            ids.append(ident)
    ids = ids[:MAX_CANDIDATES]
    svc = None
    try:
        try:
            svc = gmail.service(account_id)
        except GmailUnavailable as ex:
            return dict(rep, state="gmail_unavailable", reason="Gmail is not connected, so nothing was moved: %s" % ex.reason)
        except Exception:
            return dict(rep, state="gmail_error", reason="Gmail could not be opened, so nothing was moved.")
        triage = getattr(svc, "triage", None)
        if triage is None:
            return dict(rep, state="gmail_unavailable", reason="Mail changes are not available on this connection.")
        try:
            account = svc.identity()
            triage.reconcile_pending(min_age=SETTLE_AFTER)  # settle a batch an interrupted run left behind (reads Gmail, journals; never retries)
        except Exception as ex:
            return dict(rep, state="gmail_error", reason="Gmail did not answer (%s), so nothing was moved." % type(ex).__name__)
        ledger = {i for rec in triage.operations.values()
                  if rec.get("kind") == "agent" and rec.get("agent") == RUNNER and rec.get("account") == account
                  for i in rec.get("ids") or ()}
        protected = set()
        sender_rules = svc.sender_rules if isinstance(getattr(svc, "sender_rules", None), dict) else {}
        for key in ("allowlist", "never_spam"):
            protected |= {a.lower() for a in sender_rules.get(key, []) if isinstance(a, str)}
        errors = 0
        for index, ident in enumerate(ids):
            if len(rep["moved"]) + len(rep["already"]) + len(rep["uncertain"]) >= cfg["per_run"]:
                rep["waiting"] = len(ids) - index
                break
            if ident in ledger:
                _skip(rep, "already_handled")
                continue
            if cancelled is not None and cancelled():
                rep.update(state="stopping", reason="Jarvis is shutting down, so the pass stopped before the next message.")
                rep["waiting"] = len(ids) - index
                break
            why = gate(conn, log)
            if why:
                rep.update(state=why, reason=REASONS.get(why, why) + " It stopped before the next message.")
                rep["waiting"] = len(ids) - index
                break
            try:
                live = gmail_triage._snapshot(svc.transport.get(ident))
            except gmail_triage.MessageGone:
                _skip(rep, "gone")
                continue
            except Exception as ex:
                errors += 1
                rep["failed"].append({"id": ident, "why": "read_failed:" + type(ex).__name__})
                if errors >= 3:
                    rep.update(state="gmail_error", reason="Gmail failed three times in a row; stopped. Nothing further was moved.")
                    break
                continue
            labels = set(live["labels"])
            if "INBOX" not in labels:
                _skip(rep, "not_in_inbox")
                continue
            if labels & PROTECTED_LABELS:
                _skip(rep, "spam_trash_draft_or_sent")
                continue
            received = _epoch(live["received"])
            if received is None or received > when + FUTURE_SLACK_S:
                _skip(rep, "time_unreadable")
                continue
            if received < when - MAX_AGE_S:
                _skip(rep, "too_old")
                continue
            address = sender_address(live["sender"])
            classification = gmail_triage.classify(live, sender_rules)["classification"]
            rule = None
            for candidate in _active(conn):  # read for every message: CJ may remove a rule while this pass runs
                if received < _floor(conn, candidate["id"]):
                    continue
                if rule_matches(candidate, live, classification, address):
                    rule = candidate  # lowest rule number first: the first match wins
                    break
            if rule is None:
                _skip(rep, "no_rule" if received >= settings(conn)["enabled_at"] else "older_than_switch")
                continue
            if ("category" in rule["when"] or "subject_contains" in rule["when"]) and (
                    (address and address == account.lower()) or (address and address in protected)):
                _skip(rep, "protected_sender")
                continue
            done, stopped_at = [], None
            for step in rule["do"]:
                why = gate(conn, log)
                if why:
                    rep.update(state=why, reason=REASONS.get(why, why) + " It stopped before the next change.")
                    stopped_at = "gate"
                    break
                if not _still_ok(conn, rule, received):
                    _skip(rep, "rule_withdrawn")
                    stopped_at = "withdrawn"
                    break

                def allowed():  # v1.1.39 audit r2: asked again by apply_agent right before Gmail is called
                    return _authorized(conn, log, rule, received) and not triage.undone(RUNNER, account, ident)
                try:
                    if triage.undone(RUNNER, account, ident):  # CJ undid or rescued an earlier change of this pass
                        _skip(rep, "undone_by_you")
                        stopped_at = "undone"
                        break
                    record = triage.apply_agent(account, RUNNER, step["op"], [ident], step.get("label"), rule=rule["id"],
                                                allowed=allowed)
                except ValueError as ex:
                    rep["failed"].append({"id": ident, "rule": rule["id"], "why": str(ex)[:120]})
                    stopped_at = "failed"
                    break
                except Exception as ex:
                    rep["failed"].append({"id": ident, "rule": rule["id"], "why": type(ex).__name__})
                    stopped_at = "failed"
                    break
                ledger.add(ident)
                status = record["results"][0]["status"]
                if status in APPLIED:
                    done.append(step["op"])
                    log.write("run", "jarvis", "core", code="mail_rule_move", detail="rule=%s,op=%s" % (rule["id"], step["op"]))
                elif status == "already":
                    done.append(step["op"] + "(already)")
                elif status == "not_started":  # the last check said no: Gmail was not called
                    why = gate(conn, log)
                    if why:
                        rep.update(state=why, reason=REASONS.get(why, why) + " It stopped before the next change.")
                        stopped_at = "gate"
                    elif triage.undone(RUNNER, account, ident):
                        _skip(rep, "undone_by_you")
                        stopped_at = "undone"
                    else:
                        _skip(rep, "rule_withdrawn")
                        stopped_at = "withdrawn"
                    break
                else:
                    rep["uncertain"].append({"id": ident, "rule": rule["id"], "op": step["op"], "status": status})
                    stopped_at = "uncertain"
                    break
            if stopped_at is None:
                if done and all(d.endswith("(already)") for d in done):
                    rep["already"].append({"id": ident, "rule": rule["id"]})
                else:
                    rep["moved"].append({"id": ident, "rule": rule["id"], "ops": done})
            elif done and stopped_at != "undone":
                rep["moved"].append({"id": ident, "rule": rule["id"], "ops": done, "partial": True})
            if stopped_at == "gate":
                break
        return rep
    finally:
        if svc is not None:
            try:
                svc.close()
            except Exception:
                pass


def report_text(rep):
    """Plain words for CJ, from the report only. Never says a move happened that Gmail did not confirm."""
    lines = []
    if rep["state"] != "ok":
        lines.append(rep["reason"] or rep["state"])
    moved = rep["moved"]
    lines.append("Mail rules moved %d message%s." % (len(moved), "" if len(moved) == 1 else "s") if moved
                 else "Mail rules moved nothing.")
    for m in moved:
        lines.append("- %s by rule %s: %s%s" % (m["id"], m["rule"], ", ".join(m["ops"]), " (only part was done)" if m.get("partial") else ""))
    if rep["uncertain"]:
        lines.append("NOT confirmed (may or may not have changed; never retried): " + ", ".join(
            "%s (%s)" % (u["id"], u["op"]) for u in rep["uncertain"]))
    if rep["failed"]:
        lines.append("Failed, not done: " + ", ".join(f["id"] for f in rep["failed"]))
    if rep["waiting"]:
        lines.append("%d message%s waiting for the next pass (per-run limit)." % (rep["waiting"], "" if rep["waiting"] == 1 else "s"))
    lines.append("Every move can be undone in Gmail Review. Nothing was sent, deleted, trashed or marked as spam.")
    return "\n".join(lines)


# ---------------------------------------------------------------- the core job (D159 wiring)
def due(conn):
    """Local checks only, no Gmail: the switch is on and CJ has at least one active confirmed rule. The core calls this on its
    tick thread before it starts anything; False means the job never starts and Gmail is never touched."""
    try:
        return bool(settings(conn)["enabled"] and mail_rules.rules(conn))
    except Exception:
        return False


def _record(conn, rep, when):
    import json
    value = {"at": float(when), "state": rep["state"], "moved": len(rep["moved"]), "text": report_text(rep)[:1500]}
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES (?,?,datetime('now')) ON CONFLICT(key) DO UPDATE SET "
                 "value=excluded.value, ts=excluded.ts", (LAST_KEY, json.dumps(value, sort_keys=True)))


def last_run(conn):
    """{"at", "state", "moved", "text"} of the last pass, or None. The text is written by code from ids and rule numbers only."""
    import json
    try:
        row = conn.execute("SELECT value FROM engine_state WHERE key=?", (LAST_KEY,)).fetchone()
        value = json.loads(row[0]) if row else None
        if isinstance(value, dict) and type(value.get("at")) in (int, float) and isinstance(value.get("text"), str):
            return {"at": value["at"], "state": str(value.get("state")), "moved": int(value.get("moved") or 0),
                    "text": value["text"]}
    except Exception:
        pass
    return None


def job(conn, log, gmail, *, now=None, cancelled=None, account_id=None):
    """One background pass (runs on the core's mail-rules worker thread with its own connection). Order: gates (switch, pause,
    kill, inbox-watcher stop, permission), the rules check, ONE bounded read of recent Inbox ids, then run(), which re-checks
    every gate before each batch. Returns the report; every non-trivial outcome is saved as the "last run" CJ sees."""
    import time
    from .gmail_workflows import GmailUnavailable, build_query
    when = float(time.time() if now is None else now)
    rep = _new_report()
    why = gate(conn, log)
    if why:
        rep = dict(rep, state=why, reason=REASONS.get(why, why))
        if why != "off":
            _record(conn, rep, when)
        return rep
    if not mail_rules.rules(conn):
        return dict(rep, state="no_rules", reason=REASONS["no_rules"])
    svc, ids = None, []
    try:
        try:
            svc = gmail.service(account_id, read_only=True)
            query = build_query({"in_folder": "inbox", "after": dt.datetime.fromtimestamp(
                when - LIST_DAYS * 86400, dt.timezone.utc).strftime("%Y-%m-%d")})
            svc._start()
            found = svc.transport.search_ids(query, LIST_LIMIT)
            ids = [i for i in (found.get("ids") or []) if isinstance(i, str)][:LIST_LIMIT]
        except GmailUnavailable as ex:
            rep = dict(rep, state="gmail_unavailable", reason="Gmail is not connected, so nothing was moved: %s" % ex.reason)
            _record(conn, rep, when)
            return rep
        except Exception as ex:
            rep = dict(rep, state="gmail_error",
                       reason="Gmail did not answer the Inbox listing (%s), so nothing was moved." % type(ex).__name__)
            _record(conn, rep, when)
            return rep
    finally:
        if svc is not None:
            try:
                svc.close()
            except Exception:
                pass
    if cancelled is not None and cancelled():
        return dict(rep, state="stopping", reason="Jarvis is shutting down, so nothing was moved.")
    rep = run(conn, log, gmail, ids, account_id=account_id, now=when, cancelled=cancelled)
    if rep["state"] not in ("off", "no_rules"):
        _record(conn, rep, when)
    return rep


def status(conn, gmail_state=None):
    """What the dashboard shows: the switch, whether mail is moving now, and plain reasons why not. `gmail_state` is
    GmailAccess.overview()["state"] ("connected" or the reason state) or None when unknown. Local reads only."""
    cfg = settings(conn)
    why = []
    if not cfg["enabled"]:
        why.append("The switch is off.")
    if not mail_rules.rules(conn):
        why.append("You have no confirmed mail rules.")
    try:
        if control.engine_state(conn) != "running":
            why.append("Jarvis is paused or stopped.")
        else:
            from . import agents
            stopped = agents.stopped(conn, WATCHER)
            if stopped:
                why.append({"paused": "Agents are paused (the Agents group or the inbox-watcher).",
                            "killed": "The inbox-watcher is stopped (kill switch).",
                            "inactive": "The inbox-watcher is switched off."}.get(stopped, "The inbox-watcher is stopped."))
        if not permissions.check(conn, "gmail", "mail_change", actor="core"):
            why.append("The permission layer does not allow mail changes.")
    except Exception:
        why.append("Jarvis could not read its own stop state.")
    if gmail_state is not None and gmail_state != "connected":
        why.append("Gmail is not connected (%s)." % str(gmail_state).replace("_", " "))
    return {"enabled": cfg["enabled"], "per_run": cfg["per_run"], "rules": len(mail_rules.rules(conn)),
            "moving": not why, "why_not": why, "last": last_run(conn), "interval_s": INTERVAL_S}
