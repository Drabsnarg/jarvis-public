"""The site-finder's work (STEP5_DESIGN section 3): one search for one area and category.

For each result (at most `max_results`): its site's key (the host, lower case, without "www." and a
port) is checked against every business already seen, so nothing is looked at twice; a new site is
fetched once through the injected source and scored (scoring.py); the business is saved as
`flagged` (weak: score >= weak_score), `not_weak` or `unreachable`. Only flagged businesses go on
to the sample-maker. The source is injected; nothing here opens a connection itself.
"""
import datetime as dt
import ipaddress
import json
from urllib.parse import urlsplit

from jarvis_engine import team, worker_config

from . import scoring
from .sources import SourceError


def host_key(url):
    """The dedupe key for a website address, or None if it is not a plain http(s) address."""
    try:
        parts = urlsplit(url.strip())
        host = (parts.hostname or "").lower().rstrip(".")
    except (AttributeError, ValueError):
        return None
    if parts.scheme.lower() not in ("http", "https") or not host or parts.username or parts.password:
        return None
    try:
        ipaddress.ip_address(host)
        return None  # a bare address is not a business website
    except ValueError:
        pass
    if host.startswith("www."):
        host = host[4:]
    if "." not in host or len(host) > 200:
        return None
    return host


def known(conn, key):
    return conn.execute("SELECT 1 FROM prospect WHERE key = ?", (key,)).fetchone() is not None


def _save(conn, key, name, url, area, category, state, analysis, work_id, now_iso):
    try:
        cur = conn.execute(
            "INSERT INTO prospect (ts, key, name, url, area, category, score, reasons, facts, state, work_id) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (now_iso, key, name, url, area, category, analysis["score"] if analysis else 0,
             json.dumps(analysis["reasons"] if analysis else [], ensure_ascii=False),
             json.dumps(analysis["facts"] if analysis else {}, ensure_ascii=False), state, work_id))
        return cur.lastrowid
    except Exception as ex:  # the UNIQUE key: another pass saved it first
        if "UNIQUE" in str(ex):
            return None
        raise


def run_search(conn, area, category, source, settings, year=None, work_id=None, should_stop=None, now_iso=None):
    """Search once and record every new business. Returns the counts (labels and numbers only)."""
    settings = worker_config.effective_settings(conn, team.FINDER, settings)
    year = year or dt.date.today().year
    now_iso = now_iso or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")
    counts = {"results": 0, "checked": 0, "flagged": 0, "not_weak": 0, "unreachable": 0, "known": 0, "bad_url": 0,
              "stopped": 0}
    results = source.search(area, category)[:settings.max_results]  # SourceError propagates to the caller
    counts["results"] = len(results)
    seen = set()
    for r in results:
        if should_stop is not None and should_stop():
            counts["stopped"] = 1
            break
        key = host_key(r["url"])
        if key is None:
            counts["bad_url"] += 1
            continue
        if key in seen or known(conn, key):
            counts["known"] += 1
            continue
        seen.add(key)
        name = scoring.clean(r["name"], 120) or key
        try:
            page = source.fetch(r["url"])
            if page.status >= 400:
                raise SourceError("http_%d" % page.status)
        except SourceError as ex:
            if ex.code=='pilot_daily_cap':break  # unfinished candidates stay eligible tomorrow, not unreachable
            if _save(conn, key, name, r["url"], area, category, "unreachable", None, work_id, now_iso):
                counts["unreachable"] += 1
            continue
        counts["checked"] += 1
        a = scoring.analyze(page, year, settings.slow_ms, settings.old_years)
        a["facts"]["website"] = r["url"]
        state = "flagged" if a["score"] >= settings.weak_score else "not_weak"
        if _save(conn, key, name, r["url"], area, category, state, a, work_id, now_iso):
            counts[state] += 1
        else:
            counts["known"] += 1
    return counts


def prospect(conn, prospect_id):
    keys = ("id", "ts", "key", "name", "url", "area", "category", "score", "reasons", "facts", "state", "work_id")
    r = conn.execute("SELECT %s FROM prospect WHERE id = ?" % ", ".join(keys), (int(prospect_id),)).fetchone()
    if r is None:
        return None
    d = dict(zip(keys, r))
    d["reasons"], d["facts"] = json.loads(d["reasons"]), json.loads(d["facts"])
    return d


def flagged_without_item(conn):
    """Ids of flagged businesses that have no approval item yet (the manager's build list)."""
    return [r[0] for r in conn.execute(
        "SELECT p.id FROM prospect p WHERE p.state = 'flagged' AND NOT EXISTS "
        "(SELECT 1 FROM approval_item a WHERE a.prospect_id = p.id) ORDER BY p.id")]
