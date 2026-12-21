"""F1 (D108): the persistent task record of a multi-step agent run.

The record, not the model's context, is the source of truth. A planned run writes its whole plan (numbered
steps, each with an expected output and a code check) before any tool runs; each step then records
pass/fail with structured evidence (ok/why, op, ids, counts, header rows, operation id) and the provider
and model that served it. A run resumes from the first step that is not `pass`, after a crash, a quota
cap, a 429 or a D106 auto fallback to the local model. Session 4's claims gate reads the same rows.

Checks are code only (CHECKS); a model never grades its own step.
"""
import datetime as dt
import json
import re

from . import db

CHECKS = ("tool_ok", "min_items", "has_field", "answer_written")
READ_ONLY_TOOLS = frozenset({"use_ai", "web_search", "web_fetch", "fetch_public_url", "read_folders"})
MAX_EVIDENCE = 6000          # bytes of JSON evidence kept per step
VIEW_CHARS = 1500            # the bounded, redacted copy of a result shown to the model later
MAX_RENDER = 6000            # characters of record shown to the model per call (fits qwen's 4096-token context)
LIST_KEYS = ("messages", "candidates", "results", "items", "entries")


class PlanRefused(ValueError):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


FIXED_MAIL_ONLY = "Use the fixed spam sweep for Gmail changes."


def planned_mail_change(tool, args):
    return tool == "gmail" and isinstance(args, dict) and args.get("op") in (
        *db.GMAIL_CHANGE_OPS, "propose", "mark_spam", "trash")


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def read_only(tool, op=None):
    return tool in READ_ONLY_TOOLS or (tool == "gmail" and op in db.GMAIL_READ_OPS)


# ---------------------------------------------------------------- plan parsing (code validates every row)
NOT_JSON = "the PLAN line is not JSON"
NO_STEPS = "a plan lists 1 or more steps"
# v1.1.21 Fix 1: qwen3:8b copies placeholder style into its plan ("expect": {"messages": [...]}), which is not
# JSON. Outside JSON strings, a bare [...] / {...} / ... (or the one-character ellipsis) means "unknown": null.
_BARE = re.compile(r"\[\s*(?:\.\.\.|…)\s*\]|\{\s*(?:\.\.\.|…)\s*\}|\.\.\.|…")
_ANGLE = re.compile(r"<[^<>]{1,120}>")
_SAFE_NAME = re.compile(r"[A-Za-z0-9_.-]{1,40}")


def _unplaceholder(raw):
    """`raw` with every bare placeholder OUTSIDE a JSON string replaced by null (strings are never touched)."""
    out, i, n, in_str = [], 0, len(raw), False
    while i < n:
        ch = raw[i]
        if in_str:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(raw[i + 1])
                i += 2
                continue
            in_str = ch != '"'
            i += 1
            continue
        if ch == '"':
            in_str = True
            out.append(ch)
            i += 1
            continue
        m = _BARE.match(raw, i)
        if m:
            out.append("null")
            i = m.end()
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _placeholder(v):
    """True when an args value is a stand-in for something the model does not know yet: null, "...", an
    "<angle placeholder>", an empty list, or (nested) a list/object holding one. Such a step gets its args at
    run time."""
    if v is None:
        return True
    if isinstance(v, str):
        s = v.strip()
        # v1.1.22 item 1 (D117): an empty or whitespace-only string is not known yet either (live task 15:
        # "draft_id": "" ran as a value and was refused bad_args)
        return not s or s in ("...", "…") or bool(_ANGLE.fullmatch(s))
    if isinstance(v, list):  # an empty list ("ids": []) is not known yet either (e2e replay, qwen3:8b)
        return not v or any(_placeholder(x) for x in v)
    if isinstance(v, dict):
        return any(_placeholder(x) for x in v.values())
    return False


CODE_IDS_OPS = ("classify", "label", "archive", "mark_spam")
TOOL_CHECKED_OPS = ("draft", "propose_send", "propose", "label", "unlabel", "archive", "mark_read", "mark_spam", "trash",
                    "send_to_me", "send_to_trusted")
SINGLE_MESSAGE_OPS = ("read", "thread")  # v1.1.34: the gmail ops whose result is one message (fields such as subject)


def step_check(tool, planned_op, args, kind, arg):
    """v1.1.34 (D150 item 1, live inbox-watcher task 600): the check a step runs with, once its op is known.

    A has_field check planned for a gmail step describes one message ("subject" is the planning prompt's own example).
    It keeps its meaning for the op the plan named and for a single-message op (read, thread). When the op chosen at
    the step is a list or status op the plan did not name (search, scan, status, classify), that field can never be a
    top-level key of the result, so the step is judged tool_ok instead of failing a call that succeeded. Every other
    check and tool is unchanged."""
    op = args.get("op") if isinstance(args, dict) else None
    if tool == "gmail" and kind == "has_field" and op != planned_op and op not in SINGLE_MESSAGE_OPS:
        return "tool_ok", None
    return kind, arg


def _code_ids(args):
    """v1.1.22 item 2 (D117): for classify / label / archive / mark_spam the ids are code's job (classify: the
    messages this run read; label / archive / mark_spam: exactly the ids this run's classify step flagged). The
    planned op (and its label) is kept and "ids" becomes [] for code to fill at the step; anything else unknown
    in the step (a placeholder label) still defers the whole step. None when this does not apply."""
    if not isinstance(args, dict) or args.get("op") not in CODE_IDS_OPS:
        return None
    rest = {k: v for k, v in args.items() if k != "ids"}
    if _placeholder(rest):
        return None
    return dict(rest, ids=[])


def _draft_consumer(args):
    """A Gmail step that needs the id of a draft made earlier in the same plan: propose_send, or a draft
    update/delete."""
    op = args.get("op")
    return op == "propose_send" or (op == "draft" and args.get("action") in ("update", "delete"))


def _name(v):
    """A model-supplied tool name, safe to put in a refusal (and so in a re-prompt and a task reason)."""
    return v if isinstance(v, str) and _SAFE_NAME.fullmatch(v) else "that tool"


def plan_from_tool_calls(calls):
    """v1.1.25 item 2 (D126): a model's native tool calls (Ollama message.tool_calls, as gpt-oss:20b answers the
    planning prompt) as the PLAN line text it was asked for, or "" (no plan). Only the TEXT is built here: the line
    then goes through parse_plan unchanged, so every grant, tool allowlist, step limit and refusal still applies and
    nothing runs from the calls themselves. A call named PLAN whose arguments hold "steps" is that plan; otherwise
    each call is one step (tool, its arguments, check tool_ok), in order. A "functions." prefix is dropped."""
    if not isinstance(calls, list) or not calls:
        return ""
    found = []
    for c in calls:
        fn = c.get("function") if isinstance(c, dict) else None
        name = fn.get("name") if isinstance(fn, dict) else None
        if not isinstance(name, str) or not name:
            return ""
        args = fn.get("arguments", {})
        if isinstance(args, str):
            try:
                args = json.loads(args) if args.strip() else {}
            except ValueError:
                return ""
        if args is not None and not isinstance(args, dict):
            return ""
        found.append((name[len("functions."):] if name.startswith("functions.") else name, args))
    if len(found) == 1 and found[0][0].lower() == "plan" and isinstance(found[0][1], dict) and "steps" in found[0][1]:
        return "PLAN " + json.dumps({"steps": found[0][1]["steps"]}, ensure_ascii=False)
    steps = [{"tool": name, "args": args or None, "expect": "", "check": {"kind": "tool_ok"}} for name, args in found]
    return "PLAN " + json.dumps({"steps": steps}, ensure_ascii=False)


def gmail_op_ok(op):
    """v1.1.30 (D145): a gmail step names a real Gmail op (whether it is GRANTED is checked where the ops are known)."""
    return isinstance(op, str) and op in db.GMAIL_OPS


def op_fault(step_no, gmail_ops=None):
    """The code-written fault for a gmail step without a valid op (re-prompt and task reason; never model text)."""
    ops = sorted(gmail_ops) if gmail_ops else sorted(set(db.GMAIL_OPS))
    return 'step %d: a gmail step needs "op" in its args, one of: %s' % (step_no, ", ".join(ops))


def parse_plan(text, granted, max_steps, gmail_ops=None):
    """The model's PLAN line -> validated step dicts, or PlanRefused. Each step names a granted tool
    (never use_ai, which is the run's own thinking), optional concrete args, an expected output and a
    check from CHECKS. The final answer step is added by code, never by the model.
    v1.1.21 Fix 1: a bare placeholder ([...], {...}, ...) is read as null; `expect` of any JSON type is kept
    as text; args holding a placeholder become null (the step asks for its args when it runs, from the
    record). Every other refusal is unchanged; the tool, check and grant rules apply to the repaired plan."""
    if not isinstance(text, str):
        raise PlanRefused("no_plan")
    at = text.find("PLAN")
    if at < 0:
        raise PlanRefused("no_plan")
    raw = text[at + 4:].strip()
    try:
        obj, _ = json.JSONDecoder().raw_decode(raw)
    except ValueError:
        try:
            obj, _ = json.JSONDecoder().raw_decode(_unplaceholder(raw))
        except ValueError:
            raise PlanRefused("bad_plan", NOT_JSON)
    steps = obj.get("steps") if isinstance(obj, dict) else None
    if not isinstance(steps, list) or not steps:
        raise PlanRefused("bad_plan", NO_STEPS)
    if len(steps) > max_steps:
        raise PlanRefused("bad_plan", "at most %d steps" % max_steps)
    out = []
    for i, st in enumerate(steps, 1):
        if not isinstance(st, dict) or set(st) - {"tool", "args", "expect", "check"}:
            raise PlanRefused("bad_plan", "step %d: tool, args, expect, check" % i)
        tool = st.get("tool")
        if not isinstance(tool, str) or tool == "use_ai" or tool not in granted:  # audit LOW 1: never a TypeError
            raise PlanRefused("bad_plan", "step %d: %s is not one of your granted tools" % (i, _name(tool)))
        args = st.get("args")
        if planned_mail_change(tool, args):
            raise PlanRefused("fixed_gmail_workflow", FIXED_MAIL_ONLY)
        if args is not None and not isinstance(args, dict):
            raise PlanRefused("bad_plan", "step %d: args is an object or null" % i)
        code_ids = _code_ids(args) if tool == "gmail" else None
        planned_op = args.get("op") if isinstance(args, dict) else None
        if tool == "gmail" and isinstance(args, dict) and not gmail_op_ok(planned_op):
            # v1.1.30 (D145): live inbox-watcher tasks 325/346/396 planned a gmail step with args but no op ({"id": ...});
            # the tool refused it (bad_op) after the search had run. Refused here, with the fault, before anything runs;
            # "args": null stays valid (the planning prompt asks for it when args depend on an earlier step)
            raise PlanRefused("bad_plan", op_fault(i, gmail_ops))
        if gmail_ops is not None and tool == "gmail" and isinstance(planned_op, str) and planned_op not in gmail_ops:
            # v1.1.22 (live precision run): a label-only spam-filter planned "archive"; refuse the plan with the exact
            # fault (the re-prompt names it) instead of failing the run at that step after the labels were made
            raise PlanRefused("bad_plan", "step %d: the gmail op %s is not granted to you; your gmail ops are: %s"
                              % (i, _name(planned_op), ", ".join(sorted(gmail_ops))))
        if isinstance(args, dict) and _placeholder(args):
            args = None  # decided when the step runs (STEP_ASK, from the record); never run as a value
        if tool == "web_fetch" and any(o["tool"] == "web_search" for o in out):
            args = None  # a URL planned before the search ran is a guess: picked from the results at the step
        if tool == "gmail" and isinstance(args, dict) and args.get("op") not in ("search", "scan", "status") and \
                any(o["tool"] == "gmail" and o["op"] in ("search", "scan") for o in out):
            args = None  # message ids planned before the search ran are guesses: taken from its results at the step
        if tool == "gmail" and isinstance(args, dict) and _draft_consumer(args) and                 any(o["tool"] == "gmail" and o["op"] == "draft" for o in out):
            args = None  # v1.1.22 item 1: a draft id planned before the draft exists is a guess (filled at the step)
        if code_ids is not None:
            args = code_ids  # v1.1.22 item 2 (D117): the op is kept; its ids are filled by code from the run, never guessed
        check = st.get("check") or {"kind": "tool_ok"}
        if not isinstance(check, dict) or check.get("kind") not in CHECKS or check.get("kind") == "answer_written":
            raise PlanRefused("bad_plan", "step %d: check kind is one of tool_ok, min_items, has_field" % i)
        if tool == "gmail" and planned_op in TOOL_CHECKED_OPS and check.get("kind") == "has_field":
            # v1.1.22 (real-model send-card replay): a change, draft or proposal either did its journaled work or was
            # refused; a field name the model guessed ("send_card") must not fail a step whose tool succeeded
            check = {"kind": "tool_ok"}
        arg = None
        if check["kind"] == "min_items":
            n = check.get("n", 1)
            if type(n) is not int or not 0 <= n <= 500 or check.get("field") not in LIST_KEYS + (None,):
                raise PlanRefused("bad_plan", "step %d: min_items takes field and n" % i)
            arg = json.dumps({"field": check.get("field"), "n": n})
        elif check["kind"] == "has_field":
            f = check.get("field")
            if not isinstance(f, str) or not 1 <= len(f) <= 40:
                raise PlanRefused("bad_plan", "step %d: has_field takes a field name" % i)
            arg = json.dumps({"field": f})
        expect = st.get("expect")
        if not isinstance(expect, str):  # Fix 1: an object, list or number the model wrote is kept as text
            expect = "" if expect is None else json.dumps(expect, ensure_ascii=False)
        op = args.get("op") if isinstance(args, dict) and isinstance(args.get("op"), str) else None
        if tool == "gmail" and op is None and gmail_op_ok(planned_op):
            op = planned_op  # v1.1.30 (D145): deferred args (guessed ids) keep the planned op; the step asks only the rest
        out.append({"tool": tool, "op": op, "args": args, "expect": expect[:300], "check_kind": check["kind"],
                    "check_arg": arg})
    return out


# ---------------------------------------------------------------- the store
def create(conn, task_id, agent, goal, steps, mode="planned"):
    """Write the record and EVERY step row (pending) before anything runs; the answer is the last row."""
    now = _now()
    conn.execute("INSERT INTO task_record (task_id, agent, mode, goal, state, created, updated) VALUES (?,?,?,?,?,?,?)",
                 (task_id, agent, mode, goal[:4000], "planned", now, now))
    rows = list(steps) + ([{"tool": "answer", "op": None, "args": None, "expect": "the final answer for CJ",
                            "check_kind": "answer_written", "check_arg": None, "origin": "answer"}] if mode == "planned" else [])
    for n, st in enumerate(rows, 1):
        conn.execute("INSERT INTO task_step (task_id, step_no, agent, parent_step, origin, tool, op, args, expect, check_kind, "
                     "check_arg, state) VALUES (?,?,?,?,?,?,?,?,?,?,?, 'pending')",
                     (task_id, n, st.get("agent") or agent, st.get("parent_step"), st.get("origin", "plan"), st["tool"],
                      st.get("op"), json.dumps(st["args"]) if st.get("args") is not None else None, st.get("expect", ""),
                      st["check_kind"], st.get("check_arg")))


def add_step(conn, task_id, agent, tool, op, args, origin="added", parent_step=None, check_kind="tool_ok"):
    """Append one step (written before it runs), keeping a pending answer row last. Returns its number."""
    ans = conn.execute("SELECT step_no FROM task_step WHERE task_id = ? AND origin = 'answer' AND state = 'pending'",
                       (task_id,)).fetchone()
    top = conn.execute("SELECT COALESCE(MAX(step_no), 0) FROM task_step WHERE task_id = ?", (task_id,)).fetchone()[0]
    if ans:  # the new row takes the answer's place; the answer moves to the end
        conn.execute("UPDATE task_step SET step_no = ? WHERE task_id = ? AND step_no = ?", (top + 1, task_id, ans[0]))
        n = ans[0]
    else:
        n = top + 1
    conn.execute("INSERT INTO task_step (task_id, step_no, agent, parent_step, origin, tool, op, args, expect, check_kind, "
                 "state) VALUES (?,?,?,?,?,?,?,?,?,?, 'pending')",
                 (task_id, n, agent, parent_step, origin, tool, op, json.dumps(args) if args is not None else None, "",
                  check_kind))
    return n


def exists(conn, task_id):
    return task_id is not None and bool(conn.execute("SELECT 1 FROM task_record WHERE task_id = ?", (task_id,)).fetchone())


def record(conn, task_id):
    r = conn.execute("SELECT task_id, agent, mode, goal, state, taint, created, updated FROM task_record WHERE task_id = ?",
                     (task_id,)).fetchone()
    if not r:
        return None
    d = dict(zip(("task_id", "agent", "mode", "goal", "state", "taint", "created", "updated"), r))
    d["taint"] = json.loads(d["taint"] or "[]")
    from . import memory_facts  # v1.1.38: the ids (never the text) of the memory facts this task used
    d["memory_used"] = memory_facts.task_used(conn, task_id)
    return d


def steps(conn, task_id):
    keys = ("step_no", "agent", "parent_step", "origin", "tool", "op", "args", "expect", "check_kind", "check_arg", "state",
            "evidence", "provider", "model", "ts_start", "ts_end")
    out = []
    for r in conn.execute("SELECT %s FROM task_step WHERE task_id = ? ORDER BY step_no" % ", ".join(keys), (task_id,)):
        d = dict(zip(keys, r))
        for k in ("args", "evidence", "check_arg"):
            d[k] = json.loads(d[k]) if d[k] else None
        out.append(d)
    return out


def set_state(conn, task_id, state, taint=None):
    if taint is None:
        conn.execute("UPDATE task_record SET state = ?, updated = ? WHERE task_id = ?", (state, _now(), task_id))
    else:
        conn.execute("UPDATE task_record SET state = ?, taint = ?, updated = ? WHERE task_id = ?",
                     (state, json.dumps(sorted(set(taint))), _now(), task_id))


def start_step(conn, task_id, step_no, args=None):
    conn.execute("UPDATE task_step SET state = 'running', ts_start = ?, args = COALESCE(?, args), "
                 "op = COALESCE(?, op) WHERE task_id = ? AND step_no = ?",
                 (_now(), json.dumps(args) if args is not None else None,
                  args.get("op") if isinstance(args, dict) and isinstance(args.get("op"), str) else None, task_id, step_no))


def set_args(conn, task_id, step_no, args):
    """Store the args of a PENDING step decided ahead of its turn (fix round 2: a step after a spam change step is
    asked before that change runs, so no classification can come after a change). The step still runs in order."""
    conn.execute("UPDATE task_step SET args = ?, op = COALESCE(?, op) WHERE task_id = ? AND step_no = ? AND state = 'pending'",
                 (json.dumps(args), args.get("op") if isinstance(args.get("op"), str) else None, task_id, step_no))


def finish_step(conn, task_id, step_no, ok, evidence, provider=None, model=None, state=None):
    ev = json.dumps(evidence, ensure_ascii=False, default=str)
    if len(ev) > MAX_EVIDENCE:
        ev = json.dumps(dict({k: evidence.get(k) for k in ("ok", "why", "op", "count", "operation_id", "draft_id", "check")}, cut=True,
                             ids=(evidence.get("ids") or [])[:50], headers=(evidence.get("headers") or [])[:15],
                             view=(evidence.get("view") or "")[:VIEW_CHARS]), ensure_ascii=False, default=str)
    conn.execute("UPDATE task_step SET state = ?, evidence = ?, provider = COALESCE(?, provider), model = COALESCE(?, model), "
                 "ts_end = ? WHERE task_id = ? AND step_no = ?",
                 (state or ("pass" if ok else "fail"), ev, provider, model, _now(), task_id, step_no))


def first_unfinished(rows):
    return next((r for r in rows if r["state"] != "pass"), None)


def complete(rows):
    return bool(rows) and all(r["state"] == "pass" for r in rows)


# ---------------------------------------------------------------- evidence and checks (code only)
def _list_of(result):
    if isinstance(result, dict):
        for k in LIST_KEYS:
            if isinstance(result.get(k), list):
                return k, result[k]
    return None, None


def evidence(tool, args, out):
    """Structured evidence of one tool use, for the record and for session 4's claims gate. Mail header rows
    (id, received, sender, subject) are kept; mail body text never is."""
    res = out.get("result") if isinstance(out, dict) else None
    ev = {"ok": bool(out.get("ok")) if isinstance(out, dict) else False,
          "why": str(out.get("why")) if isinstance(out, dict) else "bad_result",
          "op": args.get("op") if isinstance(args, dict) and isinstance(args.get("op"), str) else None}
    key, items = _list_of(res)
    if items is not None:
        ev["list"] = key
        ev["count"] = len(items)
        ev["ids"] = [r.get("id") for r in items if isinstance(r, dict) and isinstance(r.get("id"), str)][:100]
    if tool == "gmail" and isinstance(res, dict):
        if ev["op"] == "draft" and isinstance(res.get("draft_id"), str):
            ev["draft_id"] = res["draft_id"]
        rows = items if items is not None else ([res] if isinstance(res.get("id"), str) else [])
        ev["headers"] = [dict({k: r.get(k) for k in ("id", "received", "sender", "subject")},
                              **({"rules_matched": r["rules_matched"]} if r.get("rules_matched") else {}))
                         for r in rows if isinstance(r, dict)][:100]
        if isinstance(res.get("operation_id"), str):
            ev["operation_id"] = res["operation_id"]
        if isinstance(res.get("flagged_ids"), list):  # v1.1.22 item 2: what this run's classify step flagged
            ev["flagged_ids"] = [i for i in res["flagged_ids"] if isinstance(i, str)][:25]
            ev["judge"] = str(res.get("judge") or "")[:20]
        if res.get("error"):
            ev["error"] = str(res["error"])[:200]
        if isinstance(res.get("uncertain_ids"), list):  # fix round 2: changes not confirmed (journaled uncertain)
            ev["uncertain_ids"] = [i for i in res["uncertain_ids"] if isinstance(i, str)][:25]
    if tool == "manage_agents" and isinstance(res, dict) and isinstance(res.get("child"), str):
        # D112: the child's own step budget and what it used, on the parent's step
        ev.update(child=res["child"], child_budget=res.get("budget"), child_steps=res.get("steps"))
    if isinstance(res, dict) and res.get("error") and "error" not in ev:
        ev["error"] = str(res["error"])[:200]
    if tool == "gmail" and isinstance(res, dict) and "excerpt" in res:
        ev["excerpt"] = res["excerpt"][:300]  # already a labelled, clipped excerpt (item 1)
    if res is not None:  # a bounded, redacted copy of the result, so a later prompt can work from the record
        from . import secretscan
        ev["view"] = secretscan.redact(json.dumps(res, ensure_ascii=False, default=str))[:VIEW_CHARS]
    return ev


def run_check(kind, arg, out, ev):
    """(passed, why) for one step's code check."""
    res = out.get("result") if isinstance(out, dict) else None
    if not ev.get("ok"):
        return False, "tool_refused:" + ev.get("why", "")
    if isinstance(res, dict) and res.get("error"):
        return False, "tool_error"
    if isinstance(res, dict) and res.get("gmail_unavailable"):
        return False, "gmail_unavailable"
    if isinstance(res, dict) and res.get("uncertain_ids"):
        return False, "uncertain_effect"  # v1.1.22 fix round 2 (audit finding 6): never a success, whatever the check
    if isinstance(res, dict) and "child" in res and res.get("ok") is False:
        if res.get("reason") == "uncertain_tool_completion":
            return False, "uncertain_effect"
        return False, "child_failed:" + str(res.get("reason"))[:60]
    if kind == "tool_ok":
        return True, "ok"
    if kind == "min_items":
        need = (arg or {}).get("n", 1)
        return (ev.get("count", 0) >= need, "count=%d need=%d" % (ev.get("count", 0), need))
    if kind == "has_field":
        f = (arg or {}).get("field")
        return (isinstance(res, dict) and res.get(f) not in (None, "", [], {}), "field=%s" % f)
    return False, "unknown_check"


# ---------------------------------------------------------------- what the model sees, rendered from the rows
def render(rec, rows, current=None):
    """The record as text for the model: the goal, each finished step's short evidence, then the current
    step LAST. Bounded to MAX_RENDER characters (older evidence is cut first)."""
    head = "Task record (the source of truth; earlier conversation is not kept):\nGoal: %s\n" % rec["goal"][:800]
    lines = []
    for r in rows:
        ev = r["evidence"] or {}
        short = {k: ev.get(k) for k in ("ok", "why", "op", "count", "ids", "operation_id", "error") if ev.get(k) not in (None, [], "")}
        if ev.get("headers"):
            short["headers"] = [{k: h.get(k) for k in ("id", "sender", "subject", "received", "rules_matched") if h.get(k)}
                                for h in ev["headers"][:12]]
        if ev.get("excerpt"):
            short["excerpt"] = ev["excerpt"][:300]
        if ev.get("view") and not ev.get("headers"):
            short["result"] = ev["view"][:700]
        lines.append("Step %d [%s] %s%s: %s%s" % (r["step_no"], r["state"], r["tool"], " " + r["op"] if r["op"] else "",
                                                 (r["expect"] or "")[:120],
                                                 (" -> " + json.dumps(short, ensure_ascii=False)[:900]) if r["state"] in ("pass", "fail") else ""))
    tail = ""
    if current is not None:
        tail = "\nNOW: step %d, tool %s. Expected: %s\n" % (current["step_no"], current["tool"], (current["expect"] or "")[:200])
    body = "\n".join(lines)
    room = MAX_RENDER - len(head) - len(tail)
    if len(body) > room:
        body = "...(older steps cut)...\n" + body[-max(room - 30, 0):]
    return head + body + tail


def report_table(rows):
    """The code-written step table for the run report."""
    out = ["\n\n## Task record (written by code from the database, not by AI)\n\nStep | Tool | State | Check | Provider\n"]
    for r in rows:
        ev = r["evidence"] or {}
        what = r["tool"] + (" " + r["op"] if r["op"] else "")
        out.append("\n- %d | %s | %s | %s%s | %s" % (r["step_no"], what, r["state"], r["check_kind"],
                                                     (" (" + str(ev.get("check")) + ")") if ev.get("check") else "",
                                                     (r["provider"] or "-") + ("/" + r["model"] if r["model"] else "")))
    out.append("\n")
    return "".join(out)
