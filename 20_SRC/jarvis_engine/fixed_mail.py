"""Queued, root-only Gmail workflows. Tool selections and effect arguments belong to code."""
import datetime as dt
import json
import re

from . import agents, agent_tools, availability, grants, lanes, task_record as record


class StepFailed(Exception):
    pass


class Run:
    def __init__(self, ctx, name, task, spec):
        self.ctx, self.name = ctx, name
        self.spec = spec
        self.conn, self.tid = ctx.conn, ctx.task_id
        self.steps = 0
        if not record.exists(self.conn, self.tid):
            record.create(self.conn, self.tid, name, task, [], mode="incremental")
        record.set_state(self.conn, self.tid, "running")

    def gmail(self, **args):
        ctx = self.ctx
        if ctx.observes_quiet and ctx.work_clock and availability.quiet(self.conn, ctx.work_clock(), self.spec):
            raise StepFailed("waiting_quiet")
        self.steps += 1
        row = record.add_step(self.conn, self.tid, self.name, "gmail", args["op"], args)
        record.start_step(self.conn, self.tid, row, args)
        out = grants.use(ctx, self.name, "gmail", args)
        ev = record.evidence("gmail", args, out)
        passed, why = record.run_check("tool_ok", None, out, ev)
        uncertain = why == "uncertain_effect" or out.get("why") == "io_error"
        record.finish_step(self.conn, self.tid, row, passed, dict(ev, check=why),
                           state="uncertain" if uncertain else None)
        if not passed:
            raise StepFailed("uncertain_tool_completion" if uncertain else out.get("why") if not out["ok"] else why)
        return out["result"]


def sweep(run):
    ctx, name = run.ctx, run.name
    current = grants.effective(ctx, name, "gmail")
    if not current:
        raise StepFailed("no_grant")
    scope = current[0]["scope"]
    if not {"search", "classify", "label"}.issubset(scope["ops"]) or "JARVIS/Spam" not in scope.get("labels", []):
        raise StepFailed("missing_spam_sweep_grant")
    found = run.gmail(op="search", filters={"in_folder": "inbox"}, limit=scope.get("scan_limit", 25))
    ids = [m["id"] for m in found["messages"]]
    prior = list(ctx.mail_changes)
    if any(r.get("status") not in agent_tools.APPLIED for op in prior for r in op["results"]):
        raise StepFailed("uncertain_tool_completion")
    if ids:
        run.gmail(op="classify", ids=ids)
    flagged = [i for i in ids if i in ctx.mail_flagged]
    # v1.1.27 (D132): messages the judge could not answer were left unchanged (unsure); the report says how many
    unjudged = sum(1 for i in ids if i in ctx.mail_unjudged)
    note = (" %d message%s could not be judged and %s left unchanged (unsure)." % (
        unjudged, "" if unjudged == 1 else "s", "was" if unjudged == 1 else "were")) if unjudged else ""
    if ctx.spam_breaker:
        if ctx.sweep_preview:
            return "Would label no messages. The spam breaker tripped." + note
        raise StepFailed("spam_breaker:%d of %d flagged" % (len(flagged), len(ids)))
    claimed = {i for op in prior for i in op["ids"]}
    if len(claimed.union(flagged)) > min(20, scope.get("max_changes_per_run", 20)):
        raise StepFailed("change_cap_reached")
    # v1.1.26 (D128): with the move-to-Spam grant (move_spam), the flagged (high-confidence) spam is labelled, then
    # moved to Gmail Spam (add SPAM, remove INBOX); the move replaces archive. Without it: label (and archive) as before.
    moving = "move_spam" in scope["ops"]
    if ctx.sweep_preview:
        return ("Would label " + (", ".join(flagged) or "no messages") +
                (" and move to Gmail Spam" if moving and flagged else "") + "." + note)
    for op in (("label", "move_spam") if moving else ("label", "archive")):
        if op not in scope["ops"]:
            continue
        previous = {i for batch in prior if batch["op"] == op for i in batch["ids"]}
        pending = [i for i in flagged if i not in previous]
        if pending:
            if grants.effective(ctx, name, "gmail") != current:
                raise StepFailed("gmail_grant_changed")
            run.gmail(op=op, ids=pending, **({"label": "JARVIS/Spam"} if op == "label" else {}))
    return ("" if ctx.mail_changes else "No changes recorded.") + note


def send_check_requested(task):
    return bool(re.search(r"\bsend[- ]card check\b", task, re.I) and
                re.search(r"\bpropose\b", task, re.I) and re.search(r"\bdraft\b", task, re.I))


def send_check(run, task):
    ctx = run.ctx
    grant = grants.effective(ctx, run.name, "gmail")
    if not grant or not {"draft", "propose_send"}.issubset(grant[0]["scope"]["ops"]):
        raise StepFailed("missing_send_card_grant")
    rows = record.steps(run.conn, run.tid)
    if any(r["state"] != "pass" for r in rows):
        raise StepFailed("uncertain_tool_completion")
    if not rows:
        spec = run.spec
        if grants.uses(run.conn, run.name, "use_ai", ctx.clock() - dt.timedelta(days=1),
                       own_only=True) >= spec["caps"]["ai_calls_per_day"]:
            raise StepFailed("ai_budget")
        if not grants.use(ctx, run.name, "use_ai", {})["ok"]:
            raise StepFailed("ai_budget")
        reply = ctx.call(agents.LANE[spec["data_class"]], task, agent=ctx.engine.cfg.root_agent,
                         engine=ctx.engine, purpose=agents.PURPOSE, role=agents.AGENT_ROLE,
                         context=[lanes.Tagged("draft requested by CJ", spec["data_class"])],
                         system='Extract the requested draft. Return JSON only with "to" (array of email addresses), '
                                '"subject" and "body". Copy the supplied values exactly. No tools or extra fields.',
                         max_tokens=spec["caps"]["max_tokens"], think=False, routine=True,
                         cancelled=ctx.should_stop, mode=None if spec["model"] == "auto" else spec["model"])
        if not reply.ok:
            raise StepFailed(reply.reason)
        try:
            draft = json.loads(reply.text.strip())
        except (ValueError, AttributeError):
            raise StepFailed("invalid_draft_fields")
        addresses = re.findall(r"[\w.+%-]+@[\w.-]+\.[\w-]+", task.casefold())
        if (not isinstance(draft, dict) or set(draft) != {"to", "subject", "body"} or
                not isinstance(draft["to"], list) or not draft["to"] or
                not all(isinstance(a, str) and a.casefold() in addresses for a in draft["to"])):
            raise StepFailed("invalid_draft_fields")
        for field in ("subject", "body"):
            explicit = re.search(r'\b' + field + r'\s+"([^"]*)"', task, re.I)
            if explicit:
                draft[field] = explicit.group(1)
        run.gmail(op="draft", action="create", mode="new", **draft)
        rows = record.steps(run.conn, run.tid)
    from . import planner
    made = planner.drafts_made(rows, run.name)
    if len(made) != 1 or [r["op"] for r in rows] not in (["draft"], ["draft", "propose_send"]):
        raise StepFailed("unknown_draft_producer")
    if len(rows) == 1:
        ctx.mail_drafts.add(made[0])
        run.gmail(op="propose_send", draft_id=made[0])
    return "The send card is ready for review."


def execute(ctx, ah, name, spec, task, granted, actor, now):
    run = Run(ctx, name, task, spec)
    marks = record.record(ctx.conn, ctx.task_id)["taint"]
    ctx.mail_protected.update(m.removeprefix("sweep_protected:") for m in marks if m.startswith("sweep_protected:"))
    ctx.fixed_sweep = name == "spam-filter"
    ctx.sweep_preview = task.strip().casefold() == "test without acting"
    reason = None
    try:
        answer = sweep(run) if ctx.fixed_sweep else send_check(run, task)
    except StepFailed as ex:
        reason = str(ex)
        answer = "Workflow stopped. " + reason
    # The change report lists only journal rows. v1.1.26 r2: the journal holds no mail text, so the sender/subject of
    # the messages it names come from this run's own headers (in memory, never saved).
    changed = {r.get("id") for rec in ctx.mail_changes for r in rec.get("results") or []}
    ctx.mail_names = {i: {k: ctx.mail_seen[i].get(k) for k in ("sender", "subject")}
                      for i in changed if i in ctx.mail_seen}
    ctx.mail_seen.clear()
    report = agents.write_report(ctx.conn, ctx.log, ah, name, spec, task, ctx, granted, run.steps,
                                 answer, "fixed workflow", "spam sweep" if ctx.fixed_sweep else "send-card check",
                                 actor, now=now)
    if reason:
        report.update(ok=False, reason=reason)
    record.set_state(ctx.conn, ctx.task_id, "failed" if reason else "done")
    return report
