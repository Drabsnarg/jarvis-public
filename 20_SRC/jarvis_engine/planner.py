"""F1 (D108): the planned agent run. Plan first, then run from the persistent task record.

agents.run hands a run here when its production caller asks for a planned run (planned=True: the task
runner, and nested children) and the agent holds tools besides use_ai. In order:
1. Plan: one model call (through the same use_ai grant and budget) returns `PLAN {"steps": [...]}`;
   code validates it (task_record.parse_plan) and writes EVERY step row before any tool runs. One
   re-prompt; then the run is refused (no_valid_plan).
2. Run: for each step that is not `pass`, in order. Concrete args run as planned; a step without args
   asks the model for that step's one TOOL line, from a prompt rendered from the record (bounded, current
   step last), never from a growing transcript. Every tool use still goes through grants.use (and so
   through F0's permission layer, the taints, the caps and the kill switch). A code check grades it.
3. Answer: the last row; its prompt is the record. The report adds the code-written step table and the
   mail header list rebuilt from the evidence.
A crash, quota cap, 429 or the D106 fallback to local leaves the record; the next attempt resumes at the
first unfinished row. A `running` row re-runs only when its tool is read-only; otherwise it becomes
`uncertain` and the run stops (the existing uncertain_tool_completion rule). Read message IDs are never
restored from the record: a resumed run changes no mail until it reads again (fail closed).
"""
import datetime as dt
import json
import os

from . import availability, job_checkpoint, lanes, secretscan, task_record as tr

# v1.1.21 Fix 1: the planning prompt shows ONE concrete, valid PLAN line built for the agent's own tools, and no
# placeholder of any kind (qwen3:8b copied the old `{...}` / "<what this step returns>" style into invalid JSON).
PLAN_SYSTEM = "\n\nPLANNING. Before you use any tool, reply with exactly one line and nothing else: the word PLAN and a JSON object."


def _example(tools, gmail_ops=()):
    """A valid example plan for these granted tools and Gmail ops (real values only)."""
    if "gmail" in tools:
        steps = [{"tool": "gmail", "args": {"op": "search", "filters": {"in_folder": "inbox"}, "limit": 20},
                  "expect": "up to 20 inbox messages", "check": {"kind": "min_items", "field": "messages", "n": 0}}]
        changes = [op for op in ("label", "archive") if op in gmail_ops]
        if changes and "classify" in gmail_ops:  # v1.1.22 item 2a: a change takes only ids a classify step flagged
            steps.append({"tool": "gmail", "args": {"op": "classify", "ids": []}, "expect": "the messages judged, spam flagged",
                          "check": {"kind": "tool_ok"}})
        for op in changes:  # each change is its own step; its ids come from step 1 when it runs
            steps.append({"tool": "gmail", "args": None, "expect": "the picked messages, %s" % (
                "labelled" if op == "label" else "archived"), "check": {"kind": "tool_ok"}})
        if not changes and "notify_cj" in tools:
            steps.append({"tool": "notify_cj", "args": None, "expect": "one notice per message that needs CJ",
                          "check": {"kind": "tool_ok"}})
        elif not changes:
            steps.append({"tool": "gmail", "args": None, "expect": "the first message from step 1, read",
                          "check": {"kind": "has_field", "field": "subject"}})
        return steps
    if "web_search" in tools:
        first = {"tool": "web_search", "args": {"query": "python 3 latest stable release", "count": 5},
                 "expect": "search results with page addresses", "check": {"kind": "min_items", "field": "results", "n": 1}}
        if "web_fetch" in tools:
            return [first, {"tool": "web_fetch", "args": None, "expect": "the text of the most relevant result",
                            "check": {"kind": "tool_ok"}}]
        return [first]
    tool = sorted(tools)[0] if tools else "write_output"
    return [{"tool": tool, "args": None, "expect": "the result of this step", "check": {"kind": "tool_ok"}}]


def plan_system(tools, gmail_ops=()):
    """The planning instructions for an agent holding `tools` (names, use_ai excluded) and these Gmail ops."""
    tools = sorted(t for t in tools if t != "use_ai")
    text = (PLAN_SYSTEM + " Use exactly this form (an example for your tools; your task decides the real steps "
            "and values):\n"
            "PLAN %s\n"
            "The JSON object has ONE key, \"steps\": a list with one step object per tool call, even when there is "
            "only one step. Each step object has the keys \"tool\" (one of your granted tools: %s), \"args\" (a JSON "
            "object with real values, or null), \"expect\" (a short text in quotes) and \"check\" ({\"kind\": "
            "\"tool_ok\"}, or {\"kind\": \"min_items\", \"field\": \"messages\", \"n\": 1}, or {\"kind\": "
            "\"has_field\", \"field\": \"subject\"}). This is a PLAN line, not a TOOL line: do not write a TOOL line now.\n"
            "Write only real JSON values. Never write placeholders such as three dots or text in angle brackets. "
            "Give args when you know them now; when they depend on an earlier step, write null for the whole args "
            "(you will be asked for them then, with the earlier results). One step is one tool call: when the task "
            "names several items (for example read 3 messages, or notify for each matching message), list one step "
            "per item. Do not list a final answer step: Jarvis adds it.") % (
        json.dumps({"steps": _example(set(tools), gmail_ops)}), ", ".join(tools) or "none")
    if "web_fetch" in tools:
        text += (" If your answer will cite or quote a web page, plan a web_fetch step to read that page first "
                 "(args null: you pick the address from the search results).")
    return text


def drafts_made(rows, agent):
    """The draft ids this run's own passed draft-create steps returned, in step order (read by code from the record)."""
    made = []
    for x in rows:
        if x["tool"] == "gmail" and x["op"] == "draft" and x["state"] == "pass" and x["agent"] == agent and \
                (x["args"] or {}).get("action", "create") == "create":
            evidence = x["evidence"] or {}
            ident = evidence.get("draft_id")
            if not ident:
                try:
                    ident = json.loads(evidence.get("view") or "{}").get("draft_id")
                except (ValueError, AttributeError):
                    ident = None
            if isinstance(ident, str) and ident and ident not in made:
                made.append(ident)
    return made


def _draft_from_record(args, rows, agent):
    """v1.1.22 item 1 + fix round 2 (audit finding 1): a propose_send or a draft update/delete in a run that created a
    draft is bound BY CODE to the draft this run's draft step created, whatever id the model wrote (an older own draft
    is never taken). One created draft: that id. Several: the model's id must be one of them, else the step is refused
    before it runs ("ambiguous_draft"). None: left to the tool (propose_send then refuses draft_not_from_this_run).
    Returns (args, why-refused or None)."""
    if not tr._draft_consumer(args):
        return args, None
    producers = [r for r in rows if r["agent"] == agent and r["tool"] == "gmail" and r["op"] == "draft"
                 and r["state"] == "pass" and (r["args"] or {}).get("action", "create") == "create"]
    made = drafts_made(producers, agent)
    if len(made) != len(producers):
        return args, "unknown_draft_producer"
    if len(made) == 1:
        # v1.1.23 item 2b (audit 20261118 LOW 4): an update or delete that names a DIFFERENT draft is refused, never
        # moved onto this run's draft; only an empty or placeholder id is bound by code
        named = args.get("draft_id")
        if args.get("op") == "draft" and args.get("action") in ("update", "delete") and isinstance(named, str) \
                and named.strip() and not tr._placeholder(named) and named != made[0]:
            return args, "draft_not_from_this_run"
        return dict(args, draft_id=made[0]), None
    if len(made) > 1 and args.get("draft_id") not in made:
        return args, "ambiguous_draft"
    return args, None


def _ids_from_run(args, tools):
    """v1.1.22 item 2 (D117): ids a Gmail step left unknown are filled BY CODE from this run: a classify step
    takes the messages this run read; a label / archive / mark_spam step takes the ids this run's classify step
    flagged. Returns (args, why or None, failed?). Ids the model did name are left to the gate.
    Fix round 2 (audit finding 5): "nothing flagged" is a success only after a classify step ran in THIS attempt;
    a resumed run (flags are never restored) or a run without a classify step fails instead."""
    from . import agent_tools
    op = args.get("op")
    if not tr._placeholder(args.get("ids")) and args.get("ids") is not None:
        return args, None, False
    if op == "classify":
        ids = [i for i in tools.mail_seen if i in tools.mail_ids][:25]
        return (dict(args, ids=ids), None, False) if ids else (args, None, False)
    if op in agent_tools.SPAM_CHANGE_OPS:
        if not tools.mail_classified:
            return args, "not_classified_in_this_run", True
        ids = [i for i in tools.mail_seen if i in tools.mail_flagged][:25]
        if not ids:
            return args, "nothing_flagged", False
        return dict(args, ids=ids), None, False
    return args, None, False


def _op_as_tool(call, step_tool):
    """Fix 1 (e2e replay): at a gmail step qwen3:8b may name the Gmail op as the tool, TOOL {"tool": "label",
    "args": {"ids": [...]}}. Read it as gmail with that op. It still runs through grants.use (the agent's
    granted ops, the read-ids rule, caps and the permission layer); any other name is left unchanged."""
    from . import db
    if call and step_tool == "gmail" and call[0] in db.GMAIL_OPS and isinstance(call[1], dict) and \
            call[1].get("op") in (None, call[0]):
        return ("gmail", dict(call[1], op=call[0]))
    return call


def planning_system(ah, spec, granted):
    """The whole system prompt of the planning call: the agent's prompt WITHOUT the TOOL-line paragraph
    (qwen3:8b copied its example into the plan), then the planning instructions."""
    from . import agents
    names = {g["tool"] for g in granted if g["tool"] != "use_ai"}
    ops = [op for g in granted if g["tool"] == "gmail" for op in ((g["scope"] or {}).get("ops") or [])]
    return agents.system_prompt(ah, spec, granted, tool_line=False) + plan_system(names, ops)


def reprompt(ex):
    """The re-prompt after a refused plan: it names the exact fault (Fix 1). Detail text is code-written."""
    detail = ex.detail or ex.code
    if detail == tr.NOT_JSON:
        return ("\n\nYour plan was refused: the PLAN line is not JSON. Every value must be real JSON: replace each "
                "placeholder (three dots, [ ] or { } holding dots, or text in angle brackets) with a real value or "
                "null, and make \"expect\" a short text in quotes. Reply with exactly one PLAN line.")
    if detail == tr.NO_STEPS:
        return ("\n\nYour plan was refused: a PLAN line is PLAN {\"steps\": [ ]} with one step object inside the list "
                "for each tool call, and each step object has \"tool\", \"args\", \"expect\" and \"check\". You wrote "
                "a single step or bare arguments instead. Reply with exactly one PLAN line in the form of the example.")
    return "\n\nYour plan was refused (%s). Reply with exactly one PLAN line." % detail


STEP_ASK = ("\n\nReply with exactly one line for this step and nothing else: TOOL {\"tool\": \"%s\", \"args\": {}} with "
            "the step's real arguments inside \"args\". Take any ids you need from the record above; never write a "
            "placeholder.")
# v1.1.30 (D145): a gmail step is asked with its op (the planned one when there is one), and re-asked with the fault
STEP_ASK_OP = ("\n\nReply with exactly one line for this step and nothing else: TOOL {\"tool\": \"gmail\", \"args\": "
               "{\"op\": \"%s\"}} with the step's real arguments inside \"args\" next to \"op\". Take any ids you need "
               "from the record above; never write a placeholder.")
STEP_OPS = " A gmail step's \"args\" must include \"op\", one of: %s."
OP_REPROMPT = ("\n\nYour TOOL line was refused: a gmail step needs \"op\" inside \"args\", one of: %s. Reply with "
               "exactly one TOOL line.")


def step_ask(row, gmail_ops):
    """The question for a step whose args are decided now (the planned gmail op named; else the agent's ops listed)."""
    if row["tool"] != "gmail":
        return STEP_ASK % row["tool"]
    if tr.gmail_op_ok(row["op"]):
        return STEP_ASK_OP % row["op"]
    from . import db
    return STEP_ASK % "gmail" + STEP_OPS % ", ".join(sorted(gmail_ops) or sorted(set(db.GMAIL_OPS)))


ANSWER_ASK = ("\n\nAll tool steps are done (as planned). Write your answer for CJ now, from the record above only. "
              "If a granted tool step is still needed first, reply with only its TOOL line(s) instead (once).")
WAIT = "waiting_provider:"
# v1.1.28 (D137) Part B: the v1.1.27 judge pattern for every planner model call (plan, step, answer). gpt-oss always
# reasons ("think": false is ignored) and default-level reasoning could use up the agent's 1024 tokens before any answer
# (live: inbox-watcher empty_thinking, alert 18). The call asks for LOW reasoning (ollama.reasoning_level sends it to
# gpt-oss only; other models keep think false); the planning eval (70_LOGS/v1128_planner_eval.json) measured it at no
# loss of first-try valid plans. ONE retry when the model answered with nothing, as a use_ai call of its own after the
# stop / budget / grant checks again; a refusal or a cap is never retried. A second blank answer = NO_ANSWER: no tool
# runs, and the run says so plainly (the task runner's normal retry rules then apply, unchanged).
PLAN_REASONING = "low"
EMPTY_ANSWER = ("empty_thinking", "thinking_no_answer", "empty_reply")  # the wrapper's plain reasons for "no answer"
NO_ANSWER = "no_answer_twice"  # fits the action log's 80-character detail with the agent name


def wanted(tools, granted):
    """Planned only for multi-step work: the agent holds a tool besides use_ai and the run has a task id."""
    return tools.task_id is not None and tools.delegation_task is None and any(g["tool"] != "use_ai" for g in granted)


def resumable(conn, task_id):
    rec = tr.record(conn, task_id) if task_id is not None else None
    return bool(rec and rec["state"] == "waiting")


def run(conn, log, ah, name, spec, task, engine, actor, call, tools, granted, system, lane):
    from . import agents, db, grants, permissions
    tid = tools.task_id
    tool_names = {g["tool"] for g in granted if g["tool"] != "use_ai"}
    gmail_ops = {op for g in granted if g["tool"] == "gmail" for op in ((g["scope"] or {}).get("ops") or [])}
    daily_caps = not permissions.relaxed("agent_daily_caps")
    # v1.1.38 (D154 / D155, F2 memory): an agent that holds a live memory_query grant gets the few CURRENT accepted facts that
    # fit its task in every call's system text; the run is then private (Claude subscription lane or local only) and the
    # facts used are recorded for the task. A resumed run that used memory was already marked in agents.run (fail closed).
    from . import memory_facts
    memory_text = ""
    if "memory_query" in tool_names:
        try:
            block, ids = memory_facts.retrieve_for_prompt(conn, task)
        except Exception:
            block, ids = "", []
        if ids:
            memory_facts.mark_run(tools)
            memory_facts.record_use(conn, ids, "planner", tid)
            memory_text = "\n\n" + block

    def result(ok, reason, fname=None, provider=None, model=None, steps=0):
        return {"ok": ok, "reason": reason, "result": fname, "provider": provider, "model": model, "steps": steps}

    def refused(why, steps=0, detail=None):
        log.write("run", "jarvis", actor, code="agent_refused", detail="name=%s,why=%s" % (name, why))
        out = result(False, why, steps=steps)
        if detail is not None:  # Fix 2: the code-written refusal fault, so two identical refusals can stop the task
            out["detail"] = detail
        return out

    def stop_reason():
        why = agents.stopped(conn, name)
        if (tools.should_stop is not None and tools.should_stop()) or agents.task_cancelled(conn, tid):
            why = why or "paused"
        return why

    blank_twice = [None]  # (result, first reason, second reason) after the latest call's two blank answers

    def model_call(prompt, extra="", base=None, native_plan=False):
        """One model call; v1.1.28 (D137): one more when the first answered with nothing (see EMPTY_ANSWER).
        Returns (res, why); after two blank answers blank_twice names that result and both reasons."""
        blank_twice[0] = None
        res, why = ask_model(prompt, extra, base, native_plan)
        if why or res.ok or res.reason not in EMPTY_ANSWER:
            return res, why
        first = res.reason
        again, why2 = ask_model(prompt, extra, base, native_plan)  # the stop / budget / grant checks run again
        if why2:
            return res, why2
        if not again.ok and again.reason in EMPTY_ANSWER:
            blank_twice[0] = (again, first, again.reason)
        return again, None

    def no_answer(res):
        """The safe outcome's plain reason after two blank answers, else the call's own reason."""
        return NO_ANSWER if blank_twice[0] and blank_twice[0][0] is res else res.reason

    def ask_model(prompt, extra="", base=None, native_plan=False):
        if stop_reason():
            return None, "stopped_during_run"
        if daily_caps and grants.uses(conn, name, "use_ai", tools.clock() - dt.timedelta(days=1),
                                      own_only=True) >= spec["caps"]["ai_calls_per_day"]:
            return None, "ai_budget"
        allow = grants.use(tools, name, "use_ai", {})
        if not allow["ok"]:
            return None, allow["why"] if allow["why"] in ("killed", "paused") else "ai_" + allow["why"]
        context = [lanes.Tagged("agent " + name, spec["data_class"])] + \
                  [lanes.Tagged("read by its tools", c) for c in sorted(set(tools.tagged))]
        res = call(lane, prompt, agent=engine.cfg.root_agent, purpose=agents.PURPOSE, engine=engine, context=context,
                   system=(system if base is None else base) + extra + memory_text, max_tokens=spec["caps"]["max_tokens"],
                   mode=None if spec["model"] == "auto" else spec["model"], temperature=spec.get("temperature"),
                   think=bool(spec.get("think")), think_budget=spec.get("think_budget"), routine=True,
                   reasoning=PLAN_REASONING,  # v1.1.28 (D137): gpt-oss only; others keep think false
                   cancelled=lambda: bool(stop_reason()), role=agents.AGENT_ROLE,
                   origin="agent", mail_tainted=bool(tools.untrusted_mail),  # D121: subscription lanes only when clean
                   **({"native_plan": True} if native_plan else {}))  # v1.1.25 item 2: the plan call only
        return res, None

    def ceiling_hit():  # D112: the run-wide backstop stopped the tree; the plain reason, not a step check
        return "run_step_ceiling" if tools.subrun is not None and tools.subrun.get("ceiling_hit") else None

    def own_steps(rows):  # D112: a child's rows count against the child's own budget, not this agent's
        return sum(1 for x in rows if x["tool"] != "answer" and x["agent"] == name)

    def save_taint(state="running"):
        marks = list(tools.tagged) + ([job_checkpoint.MAIL_MARKER] if tools.untrusted_mail else []) + \
                ([job_checkpoint.WEB_MARKER] if tools.untrusted_web else [])
        tr.set_state(conn, tid, state, taint=marks)

    # ------------------------------------------------ 1. the plan, written before any tool runs
    rec = tr.record(conn, tid)
    if rec is None:
        prompt = "Task from CJ: " + task
        steps = None
        plan_base = planning_system(ah, spec, granted)
        for attempt in (1, 2):
            res, why = model_call(prompt, base=plan_base, native_plan=True)  # gpt-oss: tool calls -> PLAN text
            if why:
                return refused(why)
            if not res.ok:
                why_failed = no_answer(res)
                detail = "name=%s,why=%s" % (name, why_failed)
                if why_failed == NO_ANSWER:  # v1.1.28 (D137): the second blank reason, so the log says what happened
                    detail += ",last=%s" % blank_twice[0][2]
                log.write("run", "jarvis", actor, code="agent_failed", detail=detail)
                return result(False, why_failed, provider=res.provider, model=res.model)
            try:
                ops = {op for g in granted if g["tool"] == "gmail" for op in ((g["scope"] or {}).get("ops") or [])}
                steps = tr.parse_plan(res.text, tool_names, spec["caps"].get("steps", agents.DEFAULT_STEPS),
                                      gmail_ops=ops if "gmail" in tool_names else None)
                break
            except tr.PlanRefused as ex:
                if ex.code == "fixed_gmail_workflow":
                    return refused(tr.FIXED_MAIL_ONLY)
                if attempt == 2:
                    return refused("no_valid_plan", detail=(ex.detail or ex.code)[:120])
                prompt += reprompt(ex)
        tr.create(conn, tid, name, task, steps)
        log.write("run", "jarvis", actor, code="task_planned", detail="name=%s,steps=%d" % (name, len(steps)), count=tid)
        rec = tr.record(conn, tid)
    else:
        log.write("run", "jarvis", actor, code="task_resumed", detail="name=%s" % name, count=tid)
    def deny_change(step):
        if step["state"] in ("running", "uncertain"):
            tr.finish_step(conn, tid, step["step_no"], False, {"ok": False, "why": "interrupted_change"},
                           state="uncertain")
            tr.set_state(conn, tid, "failed")
            return refused("uncertain_tool_completion")
        if step["state"] == "pending":
            tr.finish_step(conn, tid, step["step_no"], False, {"ok": False, "why": tr.FIXED_MAIL_ONLY})
        tr.set_state(conn, tid, "failed")
        return refused(tr.FIXED_MAIL_ONLY)

    for step in tr.steps(conn, tid):
        if any(tr.planned_mail_change(step["tool"], args) for args in (step["args"], {"op": step["op"]})):
            return deny_change(step)
    # restore what the record knows: taints (never the read message IDs) and the header rows for the report
    tools.tagged.extend(t for t in rec["taint"] if t not in (job_checkpoint.MAIL_MARKER, job_checkpoint.WEB_MARKER))
    tools.untrusted_mail = tools.untrusted_mail or job_checkpoint.MAIL_MARKER in rec["taint"]
    tools.untrusted_web = tools.untrusted_web or job_checkpoint.WEB_MARKER in rec["taint"]
    for r in tr.steps(conn, tid):
        if r["state"] == "pass" and r["tool"] == "gmail":
            for h in (r["evidence"] or {}).get("headers") or []:
                if isinstance(h, dict) and isinstance(h.get("id"), str):
                    tools.mail_seen.setdefault(h["id"], h)
    # the drafts this run's own draft steps created are durable facts of THIS run (unlike read ids and spam flags)
    tools.mail_drafts.update(drafts_made(tr.steps(conn, tid), name))
    tr.set_state(conn, tid, "running")

    # ------------------------------------------------ 2. run each unfinished step from the record
    answer = provider = model = None
    answer_added = False
    from . import agent_tools
    watcher = agent_tools._watcher(tools, name)  # holds a notify_cj grant with mail_notices
    while True:
        rows = tr.steps(conn, tid)
        done_tools = sum(1 for r in rows if r["state"] == "pass" and r["tool"] != "answer")
        # r6 (ultrareview 10): only this agent's OWN rows drive the run. A child's fail row is the
        # child's own record; the parent's manage_agents step carries the child run's outcome through
        # its check, so a child that recovered after a refused tool does not stop the parent.
        r = tr.first_unfinished([x for x in rows if x["agent"] == name])
        if r is None:
            break
        why = stop_reason()
        if why:
            log.write("run", "jarvis", actor, code="agent_paused" if why == "paused" else "agent_killed",
                      detail="name=%s,dropped" % name)
            save_taint("waiting")
            return refused("stopped_during_run", done_tools)
        if tools.observes_quiet and tools.work_clock is not None and availability.quiet(conn, tools.work_clock(), spec):
            # quiet hours began mid-run: wait like the legacy loop does; the record resumes after them
            save_taint("waiting")
            return result(False, "waiting_quiet", steps=done_tools)
        if r["state"] in ("fail", "uncertain"):
            tr.set_state(conn, tid, "failed")
            return refused(ceiling_hit() or ("step_check_failed" if r["state"] == "fail" else "uncertain_tool_completion"),
                           done_tools)
        if r["state"] == "running" and r["tool"] != "answer" and not tr.read_only(r["tool"], r["op"]):
            tr.finish_step(conn, tid, r["step_no"], False, {"ok": False, "why": "interrupted_change"}, state="uncertain")
            tr.set_state(conn, tid, "failed")
            return refused("uncertain_tool_completion", done_tools)
        if r["tool"] == "answer":
            prompt = tr.render(rec, rows, current=r) + ANSWER_ASK
            text, res = "", None
            for attempt in (1, 2):  # one re-prompt for an empty or unreadable answer (live check, item 11)
                res, why = model_call(prompt)
                if why:
                    return refused(why, done_tools)
                if not res.ok:
                    save_taint("waiting")
                    return result(False, WAIT + str(no_answer(res)), provider=res.provider, model=res.model, steps=done_tools)
                text = secretscan.redact(res.text or "").strip()
                more = [agents.parse_tool_lenient(line) for line in text.splitlines() if line.strip()]
                if any(m and tr.planned_mail_change(*m) for m in more):
                    return deny_change(r)
                more = [m for m in more if m and m[0] in tool_names and isinstance(m[1], dict)]
                room = spec["caps"].get("steps", agents.DEFAULT_STEPS) - own_steps(rows)
                if more and not answer_added and room > 0:
                    # the model asked for granted tool steps at the answer: they become `added` rows, written
                    # before they run (once per run, within the step cap); then the answer is asked again
                    for m in more[:room]:
                        tr.add_step(conn, tid, name, m[0], m[1].get("op") if isinstance(m[1].get("op"), str) else None,
                                    m[1], parent_step=r["step_no"])
                    answer_added = True
                    text = None
                    break
                if text and not text.startswith(("TOOL ", "PLAN ")):
                    break
                prompt += "\n\nYour reply was empty or not an answer. Write the answer for CJ in plain text now."
            if text is None:
                continue
            ok = bool(text) and not text.startswith(("TOOL ", "PLAN "))
            tr.finish_step(conn, tid, r["step_no"], ok, {"ok": ok, "why": "ok" if ok else "no_answer", "chars": len(text),
                                                         "text": text[:3000]}, res.provider, res.model)
            if not ok:
                tr.set_state(conn, tid, "failed")
                return refused("step_check_failed", done_tools)
            answer, provider, model = text, res.provider, res.model
            continue
        args, prov, mod = r["args"], None, None
        if args is None and watcher and r["tool"] == "notify_cj":
            # the code already wrote one notice row per matched message (above); the model picks none itself
            tr.finish_step(conn, tid, r["step_no"], True, {"ok": True, "why": "decided_by_code", "check": "ok"})
            continue
        if args is None:
            prompt = tr.render(rec, rows, current=r) + step_ask(r, gmail_ops)
            calls = []
            op_bad = False
            for attempt in (1, 2):  # one re-prompt for an unreadable reply, as in the legacy loop
                res, why = model_call(prompt)
                if why:
                    return refused(why, done_tools)
                if not res.ok:
                    save_taint("waiting")
                    return result(False, WAIT + str(no_answer(res)), provider=res.provider, model=res.model, steps=done_tools)
                calls = [_op_as_tool(agents.parse_tool_lenient(line), r["tool"])
                         for line in (res.text or "").splitlines() if line.strip()]
                if any(c and tr.planned_mail_change(*c) for c in calls):
                    return deny_change(r)
                calls = [c for c in calls if c and c[0] == r["tool"] and isinstance(c[1], dict)]
                if r["tool"] == "gmail":
                    # v1.1.30 (D145): a reply that leaves the op out takes the planned op; with none planned, or an
                    # unknown op, the step is asked once more with the fault, and never runs without a valid op
                    calls = [(c[0], dict(c[1], op=r["op"])) if c[1].get("op") is None and r["op"] else c for c in calls]
                    op_bad = bool(calls) and not all(tr.gmail_op_ok(c[1].get("op")) for c in calls)
                    if op_bad:
                        calls = []
                        prompt += OP_REPROMPT % ", ".join(sorted(gmail_ops) or sorted(set(db.GMAIL_OPS)))
                        continue
                if calls:
                    break
                prompt += agents.REPROMPT
            if not calls:
                tr.finish_step(conn, tid, r["step_no"], False, {"ok": False, "why": "no_valid_op" if op_bad else
                                                                "no_matching_tool_call"}, res.provider, res.model)
                tr.set_state(conn, tid, "failed")
                return refused("no_valid_op" if op_bad else "step_check_failed", done_tools)
            args, prov, mod = calls[0][1], res.provider, res.model
            # Fan-out: further TOOL lines for this step become `added` rows, written before any of them runs.
            room = spec["caps"].get("steps", agents.DEFAULT_STEPS) - own_steps(rows)
            for more in calls[1:1 + max(0, room)]:
                tr.add_step(conn, tid, name, r["tool"], more[1].get("op") if isinstance(more[1].get("op"), str) else None,
                            more[1], parent_step=r["step_no"])
        if r["tool"] == "gmail" and isinstance(args, dict) and not tr.gmail_op_ok(args.get("op")):
            # v1.1.30 (D145) defense in depth: a row added at the answer, or resumed from an older record, without a
            # valid op never reaches the gmail tool; the task ends with the plain reason
            tr.finish_step(conn, tid, r["step_no"], False, {"ok": False, "why": "no_valid_op", "check": "refused:no_valid_op"},
                           prov, mod)
            tr.set_state(conn, tid, "failed")
            return refused("no_valid_op", done_tools)
        if r["tool"] == "gmail" and isinstance(args, dict):
            args, bad = _draft_from_record(args, rows, name)
            failed = bool(bad)
            if not bad:
                args, bad, failed = _ids_from_run(args, tools)
            if bad and not failed:  # v1.1.22 item 2: nothing was flagged, so a spam change step has nothing to do
                tr.finish_step(conn, tid, r["step_no"], True, {"ok": True, "why": bad, "check": "ok"})
                continue
            if bad:  # fix round 2: refused by code before the tool ran; nothing was changed or proposed
                tr.finish_step(conn, tid, r["step_no"], False, {"ok": False, "why": bad, "op": args.get("op"),
                                                                "check": "refused:" + bad}, prov, mod)
                tr.set_state(conn, tid, "failed")
                return refused("step_check_failed", done_tools)
        tr.start_step(conn, tid, r["step_no"], args)
        tools.record_step = r["step_no"]  # a child run inside this step writes its rows under it (item 4)
        out = grants.use(tools, name, r["tool"], args)
        tools.record_step = None
        ev = tr.evidence(r["tool"], args, out)
        kind, karg = tr.step_check(r["tool"], r["op"], args, r["check_kind"], r["check_arg"])
        passed, why = tr.run_check(kind, karg, out, ev)
        ev["check"] = why
        if kind != r["check_kind"]:  # v1.1.34 (task 600): the planned check named, so the record shows why it changed
            planned_arg = r["check_arg"] if isinstance(r["check_arg"], dict) else {}
            ev["check_planned"] = "%s:%s" % (r["check_kind"], planned_arg.get("field"))
        if why == "uncertain_effect":
            # fix round 2 (audit finding 6): a change that may or may not have landed is never a success; the journal
            # keeps it "uncertain" (never retried) until a read-back settles it
            tr.finish_step(conn, tid, r["step_no"], False, ev, prov, mod, state="uncertain")
            save_taint("failed")
            return refused("uncertain_tool_completion", done_tools + 1)
        tr.finish_step(conn, tid, r["step_no"], passed, ev, prov, mod)
        save_taint()
        if tools.spam_breaker:  # v1.1.22 item 2b: the circuit breaker ends the run here; nothing was changed
            tr.set_state(conn, tid, "failed")
            return refused("spam_breaker:%(flagged)d of %(scanned)d flagged" % tools.spam_breaker, done_tools + 1)
        if passed and r["tool"] == "gmail" and watcher:
            # inbox-watcher: which messages to notify is decided by CODE from rules_matched (D103/D105a), never
            # left to the model's plan; one notify row per matched message, written before it runs
            planned = {json.dumps((x["args"] or {}).get("message_id")) for x in tr.steps(conn, tid) if x["tool"] == "notify_cj"}
            room = spec["caps"].get("steps", agents.DEFAULT_STEPS) - own_steps(tr.steps(conn, tid))
            for h in (ev.get("headers") or []):
                if room <= 0:
                    break
                if h.get("rules_matched") and json.dumps(h.get("id")) not in planned:
                    tr.add_step(conn, tid, name, "notify_cj", None, {"message_id": h["id"], "rule": h["rules_matched"][0]},
                                parent_step=r["step_no"])
                    room -= 1
        if not passed:
            tr.set_state(conn, tid, "failed")
            return refused(ceiling_hit() or "step_check_failed", done_tools + 1)

    # ------------------------------------------------ 3. the report: answer + code-written sections
    rows = tr.steps(conn, tid)
    tool_steps = sum(1 for r in rows if r["tool"] != "answer")
    if answer is None:  # the answer row passed in an earlier attempt
        last = rows[-1]
        answer, provider, model = (last["evidence"] or {}).get("text") or "", last["provider"], last["model"]
    tr.set_state(conn, tid, "done")
    return agents.write_report(conn, log, ah, name, spec, task, tools, granted, tool_steps, answer, provider, model, actor,
                               extra="\n(Planned run: task record %d.)\n" % tid + tr.report_table(rows))


def describe(conn, task_id):
    """The record as plain data (for the Tasks tab and, in session 4, the claims gate)."""
    rec = tr.record(conn, task_id)
    return None if rec is None else dict(rec, steps=tr.steps(conn, task_id))


__all__ = ["run", "wanted", "resumable", "describe", "plan_system", "reprompt", "json"]
