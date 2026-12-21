"""Send with per-message approval (v1.1.20 s3 item 6; CONNECTION_PLAN slice 8; D61, D81, ADR-044, D98).

Agents may only PROPOSE a send (gmail op propose_send on one of their OWN drafts). The proposal is a
preview card holding the exact account, every recipient (To, Cc, Bcc), the subject, the complete body,
the attachments and the preview digest, with an expiry. It is executed only by CJ's click on the local PC
(the dashboard's token-protected POST /api/send, confirm), which:
- refuses an unknown, expired, already-used (replay) or digest-mismatched card before any provider call;
- moves the card pending -> sending atomically, so one card sends at most once;
- makes the F0 Approval for that exact preview in the click handler and hands it to
  GmailWorkflows.confirm_send, which re-checks preview, digest, expiry, account and draft revision and
  claims the preview once in the account journal before the first effect.
Rules for proposing:
- a run holding mail text (untrusted_mail) may propose only to recipients already in the draft's thread
  (the sender, To and Cc of its messages); a new message, or any new recipient, is refused;
- no auto follow-ups: a run started by a schedule or the event loop, or a nested child run, cannot propose;
- one open card per draft.
Nothing here sends by itself. The first live send is CJ's own, at Checkpoint C.
"""
import json
import time

from . import control

STATES = ("pending", "sending", "sent", "failed", "rejected", "expired")


class SendRefused(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(detail or code)
        self.code = code


def _addresses(svc, thread_id):
    from .gmail_workflows import _address_of, _addresses_of
    out = set()
    for row in svc.transport.get_thread(thread_id) or []:
        for a in [_address_of(row.get("sender"))] + _addresses_of(row.get("to")) + _addresses_of(row.get("cc")):
            if a:
                out.add(a.lower())
    return out


def propose(ctx, agent, scope, args):
    from . import agents, agent_tools
    from .gmail_workflows import GmailUnavailable
    conn = ctx.conn
    if ctx.parent_ctx is not None:
        raise agent_tools.ToolRefused("child_cannot_propose_send")
    if ctx.task_id is not None:
        t = agents.get_task(conn, ctx.task_id)
        if t and t.get("source") in ("schedule", "event_loop"):
            raise agent_tools.ToolRefused("no_auto_follow_up")
    draft_id = args.get("draft_id")
    if not isinstance(draft_id, str) or not draft_id:
        raise agent_tools.ToolRefused("bad_args")
    if draft_id not in ctx.mail_drafts:
        # v1.1.22 fix round 2 (audit finding 1): only a draft THIS run created, never an older open draft of the agent
        raise agent_tools.ToolRefused("draft_not_from_this_run")
    if conn.execute("SELECT 1 FROM send_proposal WHERE draft_id = ? AND state IN ('pending','sending')", (draft_id,)).fetchone():
        raise agent_tools.ToolRefused("already_proposed")
    svc = None
    try:
        try:
            svc = ctx.gmail.service(scope.get("account"))
        except GmailUnavailable as ex:
            return {"gmail_unavailable": True, "state": ex.state, "reason": ex.reason}
        try:
            draft = svc._owned(draft_id, "agent:" + agent)
            # mail text cannot pick a new recipient: the proposing run's taint OR the draft's own (made or changed
            # by a run holding mail text, whichever run proposes it later)
            if ctx.untrusted_mail or draft.get("mail_tainted"):
                if not draft.get("thread_id"):
                    raise agent_tools.ToolRefused("new_recipient_after_mail")
                known = _addresses(svc, draft["thread_id"])
                wanted = {a.lower() for a in draft["to"] + draft["cc"] + draft["bcc"]}
                if not wanted <= known:
                    raise agent_tools.ToolRefused("new_recipient_after_mail")
            preview = svc.send_preview(draft_id)
        except ValueError as ex:
            return {"error": str(ex)[:200]}
    finally:
        if svc is not None:
            svc.close()
    card = agent_tools._card(ctx, agent, "approval", {
        "title": "Send proposed by " + agent,
        "body": "Review send card %s in Send cards: to %s, subject \"%s\". Nothing is sent until you click Send there; "
                "it expires about 10 minutes after it was made." % (preview["preview_id"][:12], ", ".join(preview["to"])[:300],
                                                                    preview["subject"][:120])})
    conn.execute("INSERT INTO send_proposal (id, agent, task_id, account_id, draft_id, preview, digest, expires, state, card, "
                 "created) VALUES (?,?,?,?,?,?,?,?, 'pending', ?, ?)",
                 (preview["preview_id"], agent, ctx.task_id, scope.get("account"), draft_id, json.dumps(preview, sort_keys=True),
                  preview["digest"], float(preview["expires"]), card["card"], time.time()))
    ctx.log.write("run", "jarvis", ctx.actor, code="send_proposed", detail="agent=%s" % agent)
    return {"proposal_id": preview["preview_id"], "digest": preview["digest"], "expires": preview["expires"],
            "to": preview["to"], "cc": preview["cc"], "bcc": preview["bcc"], "subject": preview["subject"], "card": card["card"],
            "note": "Proposed only. CJ must click Send on the card on his PC; nothing was sent."}


def _row(r):
    keys = ("id", "agent", "task_id", "account_id", "draft_id", "preview", "digest", "expires", "state", "card", "created",
            "decided_by", "outcome")
    d = dict(zip(keys, r))
    d["preview"] = json.loads(d["preview"])
    d["outcome"] = json.loads(d["outcome"]) if d["outcome"] else None
    return d


def get(conn, ident):
    r = conn.execute("SELECT id, agent, task_id, account_id, draft_id, preview, digest, expires, state, card, created, "
                     "decided_by, outcome FROM send_proposal WHERE id = ?", (ident,)).fetchone()
    return _row(r) if r else None


def listing(conn, clock=time.time, limit=30):
    conn.execute("UPDATE send_proposal SET state = 'expired' WHERE state = 'pending' AND expires <= ?", (clock(),))
    return [_row(r) for r in conn.execute(
        "SELECT id, agent, task_id, account_id, draft_id, preview, digest, expires, state, card, created, decided_by, outcome "
        "FROM send_proposal ORDER BY created DESC LIMIT ?", (limit,))]


def reject(conn, log, ident, actor):
    if actor not in control.CJ_ACTORS:
        raise SendRefused("not_cj")
    n = conn.execute("UPDATE send_proposal SET state = 'rejected', decided_by = ? WHERE id = ? AND state = 'pending'",
                     (actor, ident)).rowcount
    if not n:
        raise SendRefused("not_pending")
    log.write("approval", "jarvis", actor, code="send_rejected", detail="metadata_only")
    return get(conn, ident)


def confirm(conn, log, access, ident, digest, actor, clock=time.time):
    """CJ's click: send exactly this previewed message, once."""
    from . import permissions
    if actor not in control.CJ_ACTORS:
        raise SendRefused("not_cj")
    row = get(conn, ident) if isinstance(ident, str) else None
    if not row:
        raise SendRefused("unknown", "That send card was not found.")
    if row["state"] != "pending":
        raise SendRefused("already_used", "That send card was already used or closed; it cannot send again.")
    if clock() >= row["expires"]:
        conn.execute("UPDATE send_proposal SET state = 'expired' WHERE id = ? AND state = 'pending'", (ident,))
        raise SendRefused("expired", "That send card expired. Ask the agent for a fresh one.")
    if not isinstance(digest, str) or digest != row["digest"]:
        raise SendRefused("digest_mismatch", "The card you clicked does not match the stored preview.")
    if not conn.execute("UPDATE send_proposal SET state = 'sending', decided_by = ? WHERE id = ? AND state = 'pending'",
                        (actor, ident)).rowcount:
        raise SendRefused("already_used", "That send card was already used.")
    approval = permissions.Approval("send", actor, ident, digest)  # made here, in CJ's click handler only
    svc = None
    try:
        svc = access.service(row["account_id"])
        outcome = svc.confirm_send(row["preview"]["account"], ident, digest, approval=approval)
    except Exception as ex:
        # never retried: a failed or uncertain send stays closed (the journal claim already holds it)
        conn.execute("UPDATE send_proposal SET state = 'failed', outcome = ? WHERE id = ?",
                     (json.dumps({"error": type(ex).__name__}), ident))
        log.write("approval", "jarvis", actor, code="send_failed", detail=type(ex).__name__[:60])
        raise SendRefused("send_failed", str(ex)[:200] if isinstance(ex, ValueError) else "The send did not complete.")
    finally:
        if svc is not None:
            svc.close()
    conn.execute("UPDATE send_proposal SET state = 'sent', outcome = ? WHERE id = ?",
                 (json.dumps({k: outcome.get(k) for k in ("status", "sent_message_id", "thread_id", "operation_id")}), ident))
    log.write("approval", "jarvis", actor, code="send_confirmed", detail="metadata_only")
    return get(conn, ident)
