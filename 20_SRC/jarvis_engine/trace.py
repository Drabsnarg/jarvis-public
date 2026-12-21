"""The call log (D10): one row per provider attempt and per refusal, in the guarded SQLite store.

Never stored, for any call: keys, prompt text, response text, provider error bodies, request
headers. For a sensitive call not even the prompt's length or hash. Labels are fixed metadata
(audit O5): `purpose` must be one of the config's purposes, `caller` is derived from the calling
frame (never passed in), `agent` and `lane` are stored only once found in config. Anything else is
stored as "invalid" / "unknown", never as the raw value, so no caller-supplied text reaches a row.
"""
import hashlib
import re
import sys

from . import caps

_CALLER = re.compile(r"^[A-Za-z_][A-Za-z0-9_.]{0,119}$")
_PURPOSE = re.compile(r"^[a-z][a-z0-9_]{0,39}$")
INVALID = "invalid"
UNKNOWN = "unknown"
SUMMARY_KEYS = ("day", "calls", "attempts", "refusals", "by_outcome", "by_provider")


def derive_caller(depth=2):
    """"module.function" of the frame `depth` levels up, or "invalid"."""
    try:
        f = sys._getframe(depth)
    except ValueError:
        return INVALID
    s = "%s.%s" % (f.f_globals.get("__name__", "?"), f.f_code.co_name)
    return s if _CALLER.match(s) else INVALID


def purpose_label(cfg, purpose):
    return purpose if isinstance(purpose, str) and _PURPOSE.match(purpose) and purpose in cfg.purposes else INVALID


def id_label(value, known):
    return value if isinstance(value, str) and value in known else UNKNOWN


def prompt_fields(prompt, data_class):
    """(chars, sha256) for a public call; (None, None) for anything else."""
    if data_class != "public" or not isinstance(prompt, str):
        return None, None
    return len(prompt), hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def base_row(call_id, agent, ancestors, lane, data_class, purpose, caller, prompt, day=None):
    chars, digest = prompt_fields(prompt, data_class)
    return {"call_id": call_id, "attempt_no": 0, "ts_start": caps.utc_now(), "day": day or caps.today(),
            "agent": agent, "ancestors": "/".join(ancestors), "lane": lane,
            "data_class": data_class if data_class in ("public", "sensitive") else "sensitive",
            "purpose": purpose, "caller": caller, "provider": None, "provider_kind": None, "model": None,
            "spawned": 0, "prompt_chars": chars, "prompt_sha256": digest}


# v1.1.35 (D152 item 2): why a call skipped a provider, one fixed code per skip row (call_log.route_reason). Codes only:
# a reason that is not in this list is stored as "other", so no caller-supplied text can reach a row.
PRIVACY_RULES = ("email", "phone", "card", "ssn", "account", "address", "home_address", "contact_name", "personal_name",
                 "personal_context", "not_text")  # query_privacy.classify's reason codes
# not chosen for this call: configuration, the brain mode, the data class, a private or mail route, a lane that is off
NOT_CHOSEN = ("provider_missing", "data_class", "private_route", "mail_not_allowed", "memory_not_allowed", "brain_mode", "brain_off",
              "provider_off", "offline_only", "local_off", "lane_off", "no_paid_fallback", "config")
# left: the call's content or a limit made it leave a provider that was in line (shown as "why it left")
LEFT = (("privacy_" + r for r in PRIVACY_RULES), ("secret", "secret_local", "mail_taint", "origin", "permission",
        "public_web_mismatch", "spend_limit", "no_key", "provider_cap", "local_busy", "paused", "lane_cap", "cap_full"))
ROUTE_REASONS = NOT_CHOSEN + tuple(c for group in LEFT for c in group) + ("other",)
del LEFT


def reason_code(reason):
    """A stored route reason: the code itself when it is a known one, None for none, else "other"."""
    if reason is None:
        return None
    return reason if isinstance(reason, str) and reason in ROUTE_REASONS else "other"


def write_refusal(conn, base, outcome, provider=None, reason=None):
    """One row for a refusal or a skipped provider (attempt_no 0: never counted against a cap). `reason` (v1.1.35) is
    the fixed route-reason code of the skip (reason_code)."""
    row = dict(base, attempt_no=0, ts_start=caps.utc_now())
    if provider is not None:
        row.update(provider=provider.id, provider_kind=provider.kind, model=provider.model)
    cols = caps.ROW_FIELDS + ("outcome", "ts_end", "route_reason")
    vals = [row.get(c) for c in caps.ROW_FIELDS] + [outcome, row["ts_start"], reason_code(reason)]
    cur = conn.execute("INSERT INTO call_log (%s) VALUES (%s)" % (", ".join(cols), ", ".join("?" * len(cols))), vals)
    return cur.lastrowid


def rows_for_call(conn, call_id):
    cur = conn.execute("SELECT * FROM call_log WHERE call_id = ? ORDER BY id", (call_id,))
    names = [d[0] for d in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def summary(conn, day=None):
    """What the GUI will show (D10): counts by outcome and provider for a day. Labels and numbers only."""
    day = day or caps.today()
    out = {"day": day, "calls": 0, "attempts": 0, "refusals": 0, "by_outcome": {}, "by_provider": {}}
    out["calls"] = conn.execute("SELECT COUNT(DISTINCT call_id) FROM call_log WHERE day = ?", (day,)).fetchone()[0]
    for outcome, attempt, n in conn.execute(
            "SELECT outcome, attempt_no > 0, COUNT(*) FROM call_log WHERE day = ? GROUP BY outcome, attempt_no > 0", (day,)):
        out["by_outcome"][outcome] = out["by_outcome"].get(outcome, 0) + n
        out["attempts" if attempt else "refusals"] += n
    for provider, n, ms in conn.execute(
            "SELECT provider, COUNT(*), AVG(latency_ms) FROM call_log WHERE day = ? AND attempt_no > 0 "
            "GROUP BY provider", (day,)):
        out["by_provider"][provider] = {"attempts": n, "avg_latency_ms": None if ms is None else round(ms)}
    return out


def queue_wait(conn, day=None):
    """v1.1.28 (D137): min / median / max of the local calls' own queue wait (call_log.queue_wait_ms). Numbers only."""
    where, args = ("AND day = ?", (day,)) if day else ("", ())
    vals = sorted(r[0] for r in conn.execute(
        "SELECT queue_wait_ms FROM call_log WHERE provider_kind = 'local' AND attempt_no > 0 AND queue_wait_ms IS NOT NULL "
        "%s" % where, args))
    if not vals:
        return {"n": 0, "min_ms": None, "median_ms": None, "max_ms": None}
    mid = len(vals) // 2
    median = vals[mid] if len(vals) % 2 else (vals[mid - 1] + vals[mid]) / 2
    return {"n": len(vals), "min_ms": vals[0], "median_ms": median, "max_ms": vals[-1]}


NOT_IN_LINE = ("refused_disabled", "refused_class")  # a provider this call's chain left out (timing "skipped")


def _not_in_line(r):
    """A skip row of a provider this call never chose (v1.1.35: by its route-reason code; an older row without one: by its
    outcome, as before)."""
    if r[0] != 0:
        return False
    return r[9] in NOT_CHOSEN if r[9] is not None else r[3] in NOT_IN_LINE


def timing(conn, limit=25):
    """v1.1.31 (D144 / D145): the newest calls, one item each: when, lane, the code path that asked (caller), who
    answered (provider, model) or the outcome, the queue wait and the model time of the answering attempt, the
    attempt count, the fallbacks (providers in line before the answer that failed or could not take it: a failed
    attempt, a cap, spend, a missing key, a permission or config refusal) and how many providers were skipped as not
    in this call's chain (the brain mode, the data class, mail, a lane that is off). v1.1.35 (D152 item 2): each
    fallback carries its route-reason code (an attempt's: its outcome) and `left` names the first provider in line the
    call left and why (None when its first choice answered). Labels and codes only (never a prompt or a reply)."""
    limit = max(1, min(int(limit), 200))
    ids = [r[0] for r in conn.execute(
        "SELECT call_id FROM call_log GROUP BY call_id ORDER BY MAX(id) DESC LIMIT ?", (limit,))]
    out = []
    for cid in ids:
        rows = conn.execute("SELECT attempt_no, provider, model, outcome, lane, caller, latency_ms, queue_wait_ms, "
                            "ts_start, route_reason FROM call_log WHERE call_id = ? ORDER BY id", (cid,)).fetchall()
        ok = next((r for r in rows if r[0] > 0 and r[3] == "ok"), None)
        last = ok or (rows[-1] if rows else None)
        stop = rows.index(ok) if ok else len(rows)
        fallbacks = [{"provider": r[1], "outcome": r[3], "reason": r[9] if r[0] == 0 else r[3]} for r in rows[:stop]
                     if r[1] is not None and not _not_in_line(r)]
        first = next((f for f in fallbacks if f["reason"] is not None), None)
        out.append({"at": rows[0][8], "lane": rows[0][4], "caller": rows[0][5],
                    "answered_by": ok[1] if ok else None, "model": ok[2] if ok else None,
                    "outcome": "ok" if ok else (last[3] if last else None),
                    "wait_ms": (ok[7] or 0) if ok else None, "model_ms": ok[6] if ok else None,
                    "attempts": sum(1 for r in rows if r[0] > 0),
                    "fallbacks": fallbacks,
                    "left": {"provider": first["provider"], "reason": first["reason"]} if first else None,
                    "skipped": sum(1 for r in rows[:stop] if _not_in_line(r))})
    return out


def route_reasons(conn, since=None):
    """v1.1.35: how many skip rows carried each route-reason code (since an ISO time, or ever). Codes and counts only."""
    where, args = ("AND ts_start >= ?", (since,)) if since else ("", ())
    return dict(conn.execute("SELECT route_reason, COUNT(*) FROM call_log WHERE attempt_no = 0 AND route_reason IS NOT "
                             "NULL %s GROUP BY route_reason ORDER BY route_reason" % where, args).fetchall())


STATS_KEYS = ("lane","provider", "attempts", "ok", "failed", "refusals", "avg_latency_ms", "max_latency_ms",
              "tokens_in", "tokens_out", "cost_usd")


def stats(conn, day=None):
    """D33 part 3: the call log grouped by lane and provider (refusals with no provider are grouped
    under provider None). Real rows only; labels and numbers; `day` limits it to one local day."""
    where, args = ("WHERE day = ?", (day,)) if day else ("", ())
    rows = conn.execute(
        "SELECT lane, provider, SUM(attempt_no > 0), SUM(attempt_no > 0 AND outcome = 'ok'), "
        "SUM(attempt_no > 0 AND outcome NOT IN ('ok', 'in_flight')), SUM(attempt_no = 0), "
        "AVG(CASE WHEN attempt_no > 0 THEN latency_ms END), MAX(CASE WHEN attempt_no > 0 THEN latency_ms END), "
        "COALESCE(SUM(tokens_in), 0), COALESCE(SUM(tokens_out), 0), COALESCE(SUM(cost_usd), 0) "
        "FROM call_log %s GROUP BY lane, provider ORDER BY lane, provider" % where, args).fetchall()
    out = []
    for r in rows:
        d = dict(zip(STATS_KEYS, r))
        d["avg_latency_ms"] = None if d["avg_latency_ms"] is None else round(d["avg_latency_ms"])
        reasons = conn.execute("SELECT outcome, COUNT(*) FROM call_log WHERE lane = ? AND provider IS ? AND attempt_no = 0 "
                               "%s GROUP BY outcome ORDER BY outcome" % ("AND day = ?" if day else ""),
                               (d["lane"], d["provider"]) + args).fetchall()
        d["refused_by"] = dict(reasons)
        out.append(d)
    return out
