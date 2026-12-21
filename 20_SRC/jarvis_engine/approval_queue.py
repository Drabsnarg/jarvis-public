"""The approval queue (D15, D21 per-action approval; STEP5_DESIGN section 4).

Everything the prospecting team produces lands here and waits for CJ. An item is one outreach
DRAFT for one business: why its site was flagged, the sample page and screenshots Jarvis made, and
the pitch text. Nothing here (or anywhere in this round) sends, posts or emails anything: approving
an item only marks it approved. No code reads approved items to act on them.

States: new -> waiting_for_ai | ready_for_review | held; waiting_for_ai -> waiting_for_ai (another
try) | ready_for_review | held; ready_for_review -> approved | rejected | held; held -> rejected.
approved and rejected are final (a DB trigger refuses any change to them). Only CJ (actor cj_cli or
cj_gui) moves an item to approved or rejected (a DB trigger refuses anyone else); every other move
is made by the team or the core. Every move writes one append-only history row and one action-log
row "approval", in the same transaction; every refused request writes an action-log row too.

Binding (the D21 "still open" item, D24 Step 5 item 3): the item's payload_sha256 is SHA-256 over
the canonical JSON of {action, destination, payload}, and the payload lists every sample file with
its own SHA-256. decide() approves only an item that is ready_for_review, not expired, whose hash
equals the one CJ was shown (the CLI's review code is its first 12 hex digits; the GUI sends the
whole hash), whose stored action, destination and payload still give that hash (D33 H1), and whose
files under the data root still have their listed hashes. No item is ever deleted (D33 H2). A decided item
cannot be decided again (replay refused). An expired or changed item goes to held. There is no
phone approval path: with no CJ action an item expires to held, never forward.

Every draft must carry the CAN-SPAM placeholders and the concept notice (pitch_problems); an item
without them goes to held, never to review.
"""
import datetime as dt
import hashlib
import json
import os
import re

from . import dataroot
from .db import APPROVAL_ACTIONS, APPROVAL_STATES, CJ_ACTORS

STATES = APPROVAL_STATES
FINAL = ("approved", "rejected")
MOVES = {"new": ("waiting_for_ai", "ready_for_review", "held"),
         "waiting_for_ai": ("waiting_for_ai", "ready_for_review", "held"),
         "ready_for_review": ("approved", "rejected", "held"),
         "held": ("rejected",)}
DECISIONS = {"approve": "approved", "reject": "rejected"}
REVIEW_CODE_LEN = 12
REVIEW_DAYS = 7
FOLDER = "prospecting"  # the data-root folder holding the samples (the sample-maker's only fs_write)
FILE_NAME = re.compile(r"^sample-\d{1,9}(-desktop|-mobile|-small)?\.(html|png)$")
MAX_FILE_BYTES = 4 * 1024 * 1024
MAX_PAYLOAD_BYTES = 256 * 1024
_SHA = re.compile(r"^[0-9a-f]{64}$")

# CAN-SPAM (STEP5_DESIGN section 5): fixed text the template places; CJ fills the placeholders in
# by hand before any send, and sending is not built.
CONCEPT_NOTICE = ("This is a concept I built from the public information on your website. It is not affiliated "
                  "with {business} and nothing has been changed on your site.")
CONCEPT_MARK = "This is a concept I built from the public information on your website."
ADDRESS_PLACEHOLDER = "[YOUR PHYSICAL POSTAL ADDRESS - CJ fills this in before sending]"
OPT_OUT_PLACEHOLDER = ('[OPT-OUT LINE - for example: Reply "no thanks" and I will not contact you again - '
                       'CJ fills this in before sending]')
SENDER_PLACEHOLDER = "[YOUR NAME]"
SUBJECT_PREFIX = "A free website concept for "
# D33 part 9: a research idea is a note for CJ, never an action
RESEARCH_NOTICE = ("This is an idea to think about, not advice. Jarvis has not acted on it and never will on its own: "
                   "it does not buy, post or contact anyone.")


class QueueRefused(Exception):
    """A request the queue does not carry out. `code` is a fixed label (also logged)."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _iso(epoch=None):
    d = dt.datetime.now(dt.timezone.utc) if epoch is None else dt.datetime.fromtimestamp(epoch, dt.timezone.utc)
    return d.isoformat(timespec="seconds")


def _parse(ts):
    try:
        d = dt.datetime.fromisoformat(ts)
    except (TypeError, ValueError):
        return None
    return d if d.tzinfo else d.replace(tzinfo=dt.timezone.utc)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def payload_hash(action, destination, payload):
    """What an approval is bound to: the action, the destination and the whole payload."""
    return hashlib.sha256(canonical({"action": action, "destination": destination, "payload": payload})).hexdigest()


def review_code(sha):
    return sha[:REVIEW_CODE_LEN]


# ---------------------------------------------------------------- content checks
def pitch_problems(draft):
    """Fixed labels for what a draft is missing (empty = it may be reviewed)."""
    if not isinstance(draft, dict) or not isinstance(draft.get("subject"), str) or not isinstance(draft.get("body"), str):
        return ["no_draft"]
    body, subject = draft["body"], draft["subject"]
    out = []
    if CONCEPT_MARK not in body:
        out.append("no_concept_notice")
    if ADDRESS_PLACEHOLDER not in body:
        out.append("no_address_placeholder")
    if OPT_OUT_PLACEHOLDER not in body:
        out.append("no_opt_out_placeholder")
    if SENDER_PLACEHOLDER not in body:
        out.append("no_sender_placeholder")
    if not subject.startswith(SUBJECT_PREFIX) or "\n" in subject or len(subject) > 160:
        out.append("bad_subject")
    return out


def research_problems(payload):
    """D33 part 9: what a research idea's payload is missing (empty = fine)."""
    if not isinstance(payload, dict):
        return ["not_an_object"]
    out = []
    if not (isinstance(payload.get("topic"), str) and payload["topic"].strip()):
        out.append("no_topic")
    for k in ("ideas", "sources_needed"):
        v = payload.get(k)
        if not (isinstance(v, list) and v and all(isinstance(x, str) and x.strip() for x in v)):
            out.append("no_" + k)
    for k in ("effort", "risk"):
        if not (isinstance(payload.get(k), str) and payload[k].strip()):
            out.append("no_" + k)
    if payload.get("notice") != RESEARCH_NOTICE:
        out.append("no_notice")
    if len(canonical(payload)) > MAX_PAYLOAD_BYTES:
        out.append("too_big")
    return out


def payload_problems(payload, action="outreach_draft"):
    """Fixed labels for what makes a payload unfit for review (empty = fine)."""
    if action == "research_idea":
        return research_problems(payload)
    if not isinstance(payload, dict):
        return ["not_an_object"]
    out = []
    biz = payload.get("business")
    if not (isinstance(biz, dict) and isinstance(biz.get("name"), str) and biz["name"].strip()
            and isinstance(biz.get("website"), str)):
        out.append("no_business")
    why = payload.get("flagged_because")
    if not (isinstance(why, list) and why and all(isinstance(x, str) for x in why)):
        out.append("no_reasons")
    files = (payload.get("sample") or {}).get("files") if isinstance(payload.get("sample"), dict) else None
    if not (isinstance(files, list) and any(isinstance(f, dict) and str(f.get("name", "")).endswith(".html")
                                            for f in files)):
        out.append("no_sample")
    else:
        for f in files:
            if not (isinstance(f, dict) and isinstance(f.get("name"), str) and FILE_NAME.match(f["name"])
                    and isinstance(f.get("sha256"), str) and _SHA.match(f["sha256"])):
                out.append("bad_sample_file")
                break
    out += pitch_problems(payload.get("draft"))
    if len(canonical(payload)) > MAX_PAYLOAD_BYTES:
        out.append("too_big")
    return out


# ---------------------------------------------------------------- files under the data root
def _folder(home, allowed_base, resolver):
    return os.path.join(dataroot.check(home, allowed_base, resolver), FOLDER)


def read_file(home, allowed_base, resolver, payload, name):
    """The bytes of one sample file the payload lists, only if it is still exactly what was listed
    (name pattern, guarded plain file in the team's folder, same SHA-256). None otherwise."""
    files = {f.get("name"): f.get("sha256") for f in ((payload or {}).get("sample") or {}).get("files") or []
             if isinstance(f, dict)}
    if name not in files or not isinstance(name, str) or not FILE_NAME.match(name):
        return None
    try:
        folder = _folder(home, allowed_base, resolver)
        dataroot.check_entries(folder, [name], allowed_base, resolver)
        with open(os.path.join(folder, name), "rb") as f:
            data = f.read(MAX_FILE_BYTES + 1)
    except (OSError, dataroot.DataRootRefused):
        return None
    if len(data) > MAX_FILE_BYTES or hashlib.sha256(data).hexdigest() != files[name]:
        return None
    return data


def files_ok(home, allowed_base, resolver, payload):
    """True if every listed sample file is still exactly what the item was built with."""
    names = [f.get("name") for f in ((payload or {}).get("sample") or {}).get("files") or [] if isinstance(f, dict)]
    return bool(names) and all(read_file(home, allowed_base, resolver, payload, n) is not None for n in names)


# ---------------------------------------------------------------- storage
ITEM_KEYS = ("id", "ts", "prospect_id", "node", "action", "destination", "payload", "payload_sha256", "state",
             "hold_reason", "ai_tries", "ready_ts", "expires_ts", "decided_ts", "decided_by", "updated_ts")


def get(conn, item_id):
    r = conn.execute("SELECT %s FROM approval_item WHERE id = ?" % ", ".join(ITEM_KEYS), (int(item_id),)).fetchone()
    if r is None:
        return None
    d = dict(zip(ITEM_KEYS, r))
    try:
        d["payload"] = json.loads(d["payload"])
    except ValueError:
        d["payload"] = None
    return d


def listing(conn, states=None, limit=200):
    sql = "SELECT id FROM approval_item"
    args = []
    if states:
        sql += " WHERE state IN (%s)" % ", ".join("?" * len(states))
        args = list(states)
    ids = [r[0] for r in conn.execute(sql + " ORDER BY id LIMIT ?", args + [max(1, min(int(limit), 1000))])]
    return [get(conn, i) for i in ids]


def counts(conn, action=None):
    """{state: n}, for one action (outreach_draft, research_idea) or all of them."""
    out = {s: 0 for s in STATES}
    sql, args = "SELECT state, COUNT(*) FROM approval_item", ()
    if action:
        sql, args = sql + " WHERE action = ?", (action,)
    for state, n in conn.execute(sql + " GROUP BY state", args):
        out[state] = n
    return out


def history(conn, item_id):
    keys = ("id", "ts", "item_id", "from_state", "to_state", "actor", "code", "payload_sha256")
    return [dict(zip(keys, r)) for r in conn.execute(
        "SELECT %s FROM approval_history WHERE item_id = ? ORDER BY id" % ", ".join(keys), (int(item_id),))]


def _label(code):
    return code if isinstance(code, str) and re.fullmatch(r"[A-Za-z0-9_.:,=-]{1,60}", code) else "invalid"


def _move(conn, log, item, to, actor, code, now_iso, **sets):
    """One state change: the row, one history row and one action-log row (inside the caller's transaction)."""
    frm = item["state"]
    if to not in MOVES.get(frm, ()):
        raise QueueRefused("bad_transition")
    if to in FINAL and actor not in CJ_ACTORS:
        raise QueueRefused("not_cj")
    if to not in FINAL and actor in CJ_ACTORS:
        raise QueueRefused("not_cj_move")
    sets = dict(sets, state=to, updated_ts=now_iso)
    conn.execute("UPDATE approval_item SET %s WHERE id = ?" % ", ".join("%s = ?" % k for k in sets),
                 list(sets.values()) + [item["id"]])
    sha = sets.get("payload_sha256", item["payload_sha256"])
    conn.execute("INSERT INTO approval_history (ts, item_id, from_state, to_state, actor, code, payload_sha256) "
                 "VALUES (?, ?, ?, ?, ?, ?, ?)", (now_iso, item["id"], frm, to, actor, _label(code), sha))
    log("approval", item["node"], actor, code=to, detail="item=%d,from=%s,why=%s" % (item["id"], frm, _label(code)[:30]),
        count=item["id"])
    item.update(sets)
    return to


def _txn(conn, fn):
    """Run fn in one IMMEDIATE transaction. A QueueRefused is raised only before any data change (or
    after an intended move to held), so its action-log row is kept: commit, then re-raise."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        out = fn()
    except QueueRefused:
        conn.execute("COMMIT")
        raise
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")
    return out


def _target(payload, ready, review_days, now_epoch, action="outreach_draft"):
    """(state, code, extra sets) for an item with this payload."""
    problems = payload_problems(payload, action)
    if problems:
        return "held", problems[0], {"hold_reason": problems[0]}
    if not ready:
        return "waiting_for_ai", "waiting_for_ai", {}
    return "ready_for_review", "ready", {"ready_ts": _iso(now_epoch),
                                         "expires_ts": _iso(now_epoch + review_days * 86400), "hold_reason": ""}


def submit(conn, log, node, prospect_id, destination, payload, ready, actor="service", now=None,
           review_days=REVIEW_DAYS, action="outreach_draft"):
    """Put one item in the queue: born `new`, then at once ready_for_review (ready and complete),
    waiting_for_ai (complete, but its AI step was refused or failed) or held (something missing).
    Returns (item id, state). One item per prospect: a second one is refused ("duplicate")."""
    if actor in CJ_ACTORS:
        raise QueueRefused("not_cj_move")
    if action not in APPROVAL_ACTIONS:
        raise QueueRefused("bad_action")
    now_epoch = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    now_iso = _iso(now_epoch)
    sha = payload_hash(action, destination, payload)

    def run():
        if prospect_id is not None and conn.execute("SELECT 1 FROM approval_item WHERE prospect_id = ?",
                                                    (prospect_id,)).fetchone():
            log("approval", node, actor, code="refused_duplicate", detail="prospect=%d" % prospect_id)
            raise QueueRefused("duplicate")
        cur = conn.execute("INSERT INTO approval_item (ts, prospect_id, node, action, destination, payload, payload_sha256, "
                           "state, updated_ts) VALUES (?, ?, ?, ?, ?, ?, ?, 'new', ?)",
                           (now_iso, prospect_id, node, action, destination, canonical(payload).decode("utf-8"), sha,
                            now_iso))
        item = {"id": cur.lastrowid, "node": node, "state": "new", "payload_sha256": sha}
        conn.execute("INSERT INTO approval_history (ts, item_id, from_state, to_state, actor, code, payload_sha256) "
                     "VALUES (?, ?, '', 'new', ?, 'new', ?)", (now_iso, item["id"], actor, sha))
        log("approval", node, actor, code="new", detail="item=%d" % item["id"], count=item["id"])
        to, code, sets = _target(payload, ready, review_days, now_epoch, action)
        return item["id"], _move(conn, log, item, to, actor, code, now_iso, **sets)
    return _txn(conn, run)


def resubmit(conn, log, item_id, payload, ready, actor="service", now=None, review_days=REVIEW_DAYS):
    """A waiting_for_ai item after another try: its new payload (and hash) and its next state.
    Returns the state."""
    if actor in CJ_ACTORS:
        raise QueueRefused("not_cj_move")
    now_epoch = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    now_iso = _iso(now_epoch)

    def run():
        item = get(conn, item_id)
        if item is None:
            raise QueueRefused("not_found")
        if item["state"] != "waiting_for_ai":
            log("approval", item["node"], actor, code="refused_not_waiting", detail="item=%d" % item["id"])
            raise QueueRefused("not_waiting")
        to, code, sets = _target(payload, ready, review_days, now_epoch, item["action"])
        sha = payload_hash(item["action"], item["destination"], payload)
        sets.update(payload=canonical(payload).decode("utf-8"), payload_sha256=sha, ai_tries=item["ai_tries"] + 1)
        return _move(conn, log, item, to, actor, code if to != "waiting_for_ai" else "ai_try", now_iso, **sets)
    return _txn(conn, run)


def decide(conn, log, item_id, decision, presented_sha, actor, now=None, files_check=None):
    """CJ's approve or reject. Returns the new state; raises QueueRefused(code) after logging the
    refusal. files_check(payload) -> bool re-checks the sample files and is required to approve
    (without it nothing is approved); an item whose files changed, or that expired, is moved to
    held. Rejecting is allowed for a ready or held item, expired or not. Approving triggers nothing."""
    now_epoch = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    now_iso = _iso(now_epoch)

    def refuse(item, code, node="jarvis"):
        log("approval", item["node"] if item else node, actor, code="refused_" + code,
            detail="item=%s,decision=%s" % (item["id"] if item else "none", decision if decision in DECISIONS else "invalid"))
        return QueueRefused(code)

    def run():
        item = get(conn, item_id) if isinstance(item_id, int) and not isinstance(item_id, bool) else None
        err = None
        if actor not in CJ_ACTORS:
            err = refuse(item, "not_cj")
        elif decision not in DECISIONS:
            err = refuse(item, "bad_decision")
        elif item is None:
            err = refuse(None, "not_found")
        elif item["state"] in FINAL:
            err = refuse(item, "already_decided")  # a replay changes nothing
        elif not (isinstance(presented_sha, str) and len(presented_sha) >= REVIEW_CODE_LEN
                  and item["payload_sha256"].startswith(presented_sha.lower())
                  and (len(presented_sha) == REVIEW_CODE_LEN or len(presented_sha) == 64)):
            err = refuse(item, "changed")  # CJ was shown something else
        elif decision == "approve" and item["state"] != "ready_for_review":
            err = refuse(item, "not_ready")
        elif decision == "reject" and item["state"] not in ("ready_for_review", "held"):
            err = refuse(item, "not_ready")
        elif decision == "approve" and _expired(item, now_epoch):  # rejecting is always allowed
            err = refuse(item, "expired")
            _move(conn, log, item, "held", "core", "expired", now_iso, hold_reason="expired")
        elif decision == "approve" and not _intact(item):  # H1: the stored payload no longer matches its own hash
            err = refuse(item, "changed")
            _move(conn, log, item, "held", "core", "payload_changed", now_iso, hold_reason="payload_changed")
        elif decision == "approve" and item["action"] == "outreach_draft" and files_check is None:
            err = refuse(item, "no_file_check")  # fail closed: no draft is approved with its files unchecked
        elif decision == "approve" and item["action"] == "outreach_draft" and not files_check(item["payload"]):
            err = refuse(item, "changed")
            _move(conn, log, item, "held", "core", "files_changed", now_iso, hold_reason="files_changed")
        if err is not None:
            raise err
        return _move(conn, log, item, DECISIONS[decision], actor, decision, now_iso, decided_ts=now_iso, decided_by=actor)
    return _txn(conn, run)


def _intact(item):
    """Does the stored action, destination and payload still give the stored hash? (D33 H1)"""
    return payload_hash(item["action"], item["destination"], item["payload"]) == item["payload_sha256"]


def _expired(item, now_epoch):
    exp = _parse(item.get("expires_ts"))
    return exp is None or now_epoch >= exp.timestamp()


def expire(conn, log, now=None, actor="service"):
    """Move every ready_for_review item past its expiry to held ("expired"). Returns how many."""
    now_epoch = now if now is not None else dt.datetime.now(dt.timezone.utc).timestamp()
    now_iso = _iso(now_epoch)

    def run():
        n = 0
        for (i,) in conn.execute("SELECT id FROM approval_item WHERE state = 'ready_for_review' ORDER BY id").fetchall():
            item = get(conn, i)
            if _expired(item, now_epoch):
                _move(conn, log, item, "held", actor, "expired", now_iso, hold_reason="expired")
                n += 1
        return n
    return _txn(conn, run)


def waiting_for_ai(conn):
    """(item id, prospect id, ai_tries, updated_ts) of every item waiting for its AI step."""
    return conn.execute("SELECT id, prospect_id, ai_tries, updated_ts FROM approval_item WHERE state = 'waiting_for_ai' "
                        "ORDER BY id").fetchall()
