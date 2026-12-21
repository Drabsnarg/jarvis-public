"""Deterministic, read-only suggestions. Rendering and selection have no effects."""
from datetime import datetime, timezone

ORDER = {"service": 0, "approval": 1, "task": 2}
COOLDOWN_S = 24 * 3600
FREQUENCY_S = 15 * 60
STALE_S = 24 * 3600


def _age(iso, now):
    try:
        parsed = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return max(0, (now - parsed).total_seconds())
    except (TypeError, ValueError, OverflowError):
        return None


def evaluate(evidence, now=None, dismissed=None, last_shown=None, quiet=False):
    now = now or datetime.now(timezone.utc)
    dismissed, last_shown = dismissed or {}, last_shown or {}
    if quiet:
        return []
    out = []
    for row in evidence[:100]:
        if not isinstance(row, dict) or row.get("kind") not in ORDER:
            continue
        kind, item, stamp = row["kind"], str(row.get("item", ""))[:80], row.get("ts")
        if not item or not isinstance(stamp, str) or len(stamp) > 64:
            continue
        age = _age(stamp, now)
        if age is None:
            continue
        key = kind + ":" + item
        if key in {card["key"] for card in out}:
            continue
        if now.timestamp() - dismissed.get(key, 0) < COOLDOWN_S or now.timestamp() - last_shown.get(key, 0) < FREQUENCY_S:
            continue
        why = {"service": "A service reported a failure", "approval": "A review is waiting",
               "task": "A local task is open"}[kind]
        action = {"service": "Inspect Health", "approval": "Open pending reviews",
                  "task": "Open the inbox draft"}[kind]
        out.append({"key": key, "kind": kind, "why": why, "evidence_ts": stamp,
                    "affected_item": item, "stale": age > STALE_S, "next_action": action,
                    "approval_required": kind == "approval", "drawer": "health" if kind == "service" else "notify"})
    return sorted(out, key=lambda c: (ORDER[c["kind"]], c["key"]))[:3]


def local_evidence(conn):
    """Fixed read queries only; no scheduler, model, or file access."""
    rows = []
    rows += [{"kind": "service", "item": str(node), "ts": ts} for node, ts in conn.execute(
        "SELECT failed.node,failed.ts FROM action_log failed WHERE failed.kind='exit' AND failed.code NOT IN ('','ok') "
        "AND NOT EXISTS (SELECT 1 FROM action_log later WHERE later.node=failed.node AND later.id>failed.id "
        "AND later.kind='start') ORDER BY failed.id DESC LIMIT 10")]
    rows += [{"kind": "approval", "item": str(ident), "ts": ts} for ident, ts in conn.execute(
        "SELECT id,ts FROM approval_item WHERE state IN ('ready','held') ORDER BY id LIMIT 10")]
    return rows
