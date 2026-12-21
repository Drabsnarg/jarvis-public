"""F2 skeleton (D108): CJ's local personal memory: people, projects, preferences, routines.

Memory is sensitive personal data. This store is apart from the document memory (memory.py and the
/api/memory/* routes). Design for v1.1.20 (skeleton) and v1.1.21 (full build):
- READ: agents query it only through the grantable `memory_query` tool (grants.use, so F0, the caps, the
  kill switch). The grant's scope lists the kinds it may read. A query tags the run sensitive, and the tool
  is in neither taint allowlist, so a run holding mail or web text cannot read memory.
- WRITE: ONE function writes rows (approve), and only from an approval card: an exact proposal (kind, key,
  value), its digest, an expiry, used once, approved by CJ in a click handler that makes the F0 Approval of
  kind "memory_write". No profile relaxes it. A proposal from a run holding mail or web text is refused (D105).
Not built yet (v1.1.21): the dashboard card UI and an agent tool for proposing.
"""
import hashlib
import json
import secrets
import time

from . import control

KINDS = ("person", "project", "preference", "routine")
TTL_S = 24 * 3600
MAX_VALUE = 4000


class MemoryRefused(ValueError):
    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _digest(d):
    return hashlib.sha256(json.dumps(d, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def query(conn, kinds, kind=None, key=None, text=None, limit=20):
    """Read-only. Rows of the allowed kinds, filtered by kind, exact key or a text match."""
    allowed = [k for k in KINDS if k in (kinds or ())]
    if kind is not None:
        if kind not in allowed:
            raise MemoryRefused("kind_not_granted")
        allowed = [kind]
    if not allowed:
        return []
    q = "SELECT kind, key, value, updated FROM personal_memory WHERE kind IN (%s)" % ",".join("?" * len(allowed))
    params = list(allowed)
    if isinstance(key, str) and key:
        q += " AND key = ?"
        params.append(key[:200])
    if isinstance(text, str) and text:
        q += " AND (key LIKE ? OR value LIKE ?)"
        params += ["%" + text[:100] + "%"] * 2
    q += " ORDER BY updated DESC LIMIT ?"
    params.append(max(1, min(int(limit) if type(limit) is int else 20, 50)))
    return [{"kind": r[0], "key": r[1], "value": json.loads(r[2]), "updated": r[3]} for r in conn.execute(q, params)]


def propose(conn, log, kind, key, value, proposed_by, tainted=False, clock=time.time):
    """A proposed write: an exact card for CJ. Never writes memory."""
    if tainted:
        raise MemoryRefused("untrusted_text_cannot_propose")
    if kind not in KINDS or not isinstance(key, str) or not 1 <= len(key) <= 200:
        raise MemoryRefused("bad_proposal")
    raw = json.dumps(value, sort_keys=True, ensure_ascii=False)
    if len(raw) > MAX_VALUE:
        raise MemoryRefused("too_big")
    ident = secrets.token_hex(12)
    body = {"id": ident, "kind": kind, "key": key, "value": raw, "proposed_by": str(proposed_by)[:60],
            "created": clock(), "expires": clock() + TTL_S}
    body["digest"] = _digest(body)
    conn.execute("INSERT INTO personal_memory_proposal (id, kind, key, value, proposed_by, created, expires, digest, state) "
                 "VALUES (?,?,?,?,?,?,?,?, 'pending')", (ident, kind, key, raw, body["proposed_by"], body["created"],
                                                          body["expires"], body["digest"]))
    log.write("approval", "jarvis", "core", code="memory_proposed", detail="kind=%s" % kind)
    return body


def approve(conn, log, ident, digest, approval, clock=time.time):
    """The ONLY writer. `approval` is the F0 Approval made in CJ's click handler for this exact proposal."""
    from . import permissions
    r = conn.execute("SELECT id, kind, key, value, proposed_by, created, expires, digest, state FROM personal_memory_proposal "
                     "WHERE id = ?", (ident,)).fetchone() if isinstance(ident, str) else None
    if not r:
        raise MemoryRefused("unknown")
    row = dict(zip(("id", "kind", "key", "value", "proposed_by", "created", "expires", "digest", "state"), r))
    if not isinstance(approval, permissions.Approval) or approval.kind != "memory_write" or \
            approval.actor not in control.CJ_ACTORS or approval.ref != ident or approval.digest != digest:
        raise MemoryRefused("needs_cj_approval")
    if not permissions.check(conn, "memory", "memory_write", actor=approval.actor, approval=approval, log=log):
        raise MemoryRefused("permission_refused")
    if row["state"] != "pending":
        raise MemoryRefused("already_used")
    if clock() >= row["expires"]:
        conn.execute("UPDATE personal_memory_proposal SET state = 'expired' WHERE id = ?", (ident,))
        raise MemoryRefused("expired")
    if digest != row["digest"] or _digest({k: row[k] for k in ("id", "kind", "key", "value", "proposed_by", "created",
                                                                "expires")}) != digest:
        raise MemoryRefused("digest_mismatch")
    if not conn.execute("UPDATE personal_memory_proposal SET state = 'written', decided_by = ? WHERE id = ? AND state = 'pending'",
                        (approval.actor, ident)).rowcount:
        raise MemoryRefused("already_used")
    now = clock()
    conn.execute("INSERT INTO personal_memory (kind, key, value, source, created, updated) VALUES (?,?,?,?,?,?) "
                 "ON CONFLICT(kind, key) DO UPDATE SET value = excluded.value, source = excluded.source, updated = excluded.updated",
                 (row["kind"], row["key"], row["value"], row["proposed_by"], now, now))
    log.write("approval", "jarvis", approval.actor, code="memory_written", detail="kind=%s" % row["kind"])
    return {"kind": row["kind"], "key": row["key"]}
