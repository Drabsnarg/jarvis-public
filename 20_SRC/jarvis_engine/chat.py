"""Jarvis Chat (D48; 10_DOCS/SPHERE_DESIGN.md section 7).

CJ's message is written by the dashboard (send(), actor cj_gui); the core answers it on a worker of
its own (apply()), so a slow model never holds the tick. An answer:
1. gathers Jarvis's own facts with read-only internal tools (TOOLS: status, health, alerts,
   approvals, agents); nothing here writes, sends or starts anything;
2. makes ONE call through the provider wrapper on the "chat" lane (sensitive: local first, then
   Claude as shipped; D106 allows free cloud if CJ adds it to the chain; caps, the call log and the data-class rules as for every call), with the
   last few messages as the conversation;
3. may end with one DRAFT_AGENT {...} or DRAFT_TASK {...} line. The draft is checked with the same
   rules as a real create and kept on the reply; nothing is made until CJ confirms it (confirm(),
   CJ only, logged), which then creates the agent (allowed to use AI, local by default) or queues
   the task.
While AI is off (or refused for any reason) the reply says so in one plain sentence and names the
switch. A message that looks like it holds a password or key is refused before any AI sees it.
The history is kept in the DB (chat_message) and CJ can clear it (logged).
A109-01: only the last few messages are sent (CJ's "chat turns", default 10, and at most
MAX_CONVO_CHARS, oldest dropped first; the new message always goes). A local answer streams: the
text so far is kept in one transient engine_state row ("chat:stream", answer text only, never the
thinking) that the page reads while it waits, and the stored reply is still one chat_message row.
CJ's Cancel (cancel(), CJ only, logged) marks that one question ("chat:cancel:<question>"); a stream
stops within a moment and keeps what came so far. An empty answer says plainly why (the model
stopped at its limit while thinking, its thinking came back with no answer, or it answered nothing).
The thinking text is kept only when CJ turned that on, and then only for the latest reply
("chat:thinking").
A109C (P12-01/02): every question gets exactly ONE stored reply. _final() checks, in one write
transaction, that the question is still the same waiting one and whether a Cancel was accepted; an
accepted Cancel always wins (the reply becomes what came so far plus the stopped note). cancel()
takes the same write lock, so a Cancel lands either before that commit (honoured) or after it
(refused: "not waiting"). Keeping the thinking is optional: if that write fails, the stored reply
stays the only one and the failure is logged plainly (chat_thinking_not_kept).
D50 (P12-05): with thinking on, the answer and the thinking share one reply budget. A reply whose
thinking left no answer, or that reached the combined limit while thinking was on, says only that
(A109D: nothing here measures thinking's share) and offers "Answer without thinking": CJ's click
(confirm(), logged) asks the same question again as a new message whose one call sends think false
with the chat's answer budget. Nothing is ever retried by itself (D3).
A109D (A109C-01): SQLite gives a cleared chat's ids out again, so a question is known by its
identity (_qid): the chat's generation ("chat:gen", a new random value on every Clear, never
reused) and its id. Finalizing, the stream row, the kept thinking and the Cancel / no-thinking
marks are all bound to that identity; an answer whose question was cleared touches nothing that
belongs to the question that replaced it, and an accepted Cancel stays until its own question uses
it. (No new column: a migration would stop the deployed engine opening its database after a
rollback.)
"""
import datetime as dt
import json
import re
import time
import uuid

from . import actionlog, agents, alerts, approval_queue, brain, control, grants, lanes, permissions, secretscan, worker

LANE, PURPOSE = "chat", "chat"
MAX_TEXT, HISTORY_TURNS = 2000, brain.DEFAULT_CHAT_TURNS
MAX_CONVO_CHARS = 16000
STREAM_KEY, CANCEL_PREFIX, THINKING_KEY = "chat:stream", "chat:cancel:", "chat:thinking"
ATTR_KEY = "chat:attribution"  # which provider and model answered each recent reply (labels only)
GEN_KEY = "chat:gen"  # A109D: the chat's generation, a new random value on every Clear (never reset)
WEB_OK_PREFIX = "chat:webok:"  # D100: CJ approved this exact search query for this one question (single use)
WEB_ASK = ("Send this to the search engine?\n\n%s\n\nIt holds personal detail, so it goes out only if you "
           "confirm. Nothing has been sent.")
CJ_TYPED_PREFIX = "chat:cjtyped:"  # D100r1: CJ typed this /websearch himself (written only by send())
NO_THINK_PREFIX = "chat:nothink:"  # D50: this question is asked again without thinking (CJ's click)
ORIGINS = ("pc", "phone", "phone_verified")  # v1.1.42 (D169): where CJ's message came from; set by the server handler only
OUTSIDE_KEY = "chat:outside"  # v1.1.42 (D169): a tool, /fetch, /websearch or /rescue ran in this conversation (until Clear)
STREAM_EVERY_S = 0.25
KEYS = ("id", "ts", "role", "text", "state", "reply_to", "draft", "draft_state")
WIZARD_KEY='chat:create_agent'
WIZARD=(('name','Choose an agent ID: 2–32 lowercase letters, numbers or hyphens, starting with a letter.'),
        ('purpose','What is this agent for, in plain English?'),
        ('instructions','What should it do, what should it avoid, and what does a good result look like?'),
        ('examples','Give one example of a good result, or type skip.'),
        ('model','Choose a brain: local, auto, free or claude. Local needs your local-AI switch; other choices need configured, permitted access.'),
        ('data_class','Choose its data boundary: sensitive (private) or public, or type default for the usual one for its purpose (web research: public; mail: private). Private work cannot go to free-cloud AI or search the web.'))
AI_OFF = {
    "refused_brain_off": "The AI brain is set to Off, so I can't answer. Turn it on in Settings, AI brain.",
    "refused_disabled": "AI is switched off right now, so I can't answer. Turn on local AI in Settings, AI brain, then "
                        "ask again.",
    "refused_paused": "Jarvis is paused, so I can't answer. Resume it from the Jarvis menu.",
    "refused_cap": "The AI's daily limit is used up, so I can't answer until tomorrow.",
    "refused_config": "Chat isn't switched on in Jarvis's settings file, so I can't answer.",
    "refused_class": "No AI that may see Jarvis's private data is switched on, so I can't answer. Turn on local AI in "
                     "Settings, AI brain.",
    "refused_forced_class": "The AI brain is set to free cloud only, which may not see Jarvis's private data, so I "
                            "can't answer.",
    "no_engine": "AI isn't connected to this Jarvis yet, so I can't answer.",
    "empty_thinking": "The model used its whole reply budget thinking and gave no answer. Ask again without thinking "
                      "below, or raise the thinking budget in Settings, AI brain.",
    "thinking_no_answer": "The model's thinking came back with no answer. Ask again without thinking below.",
    "empty_reply": "The model sent back an empty answer. Ask again in a moment.",
}
STOPPED = "You stopped this answer before it began."
STOPPED_HERE = "\n\n(You stopped the answer here.)"
FAILED = "I couldn't get an answer: the AI didn't reply. Try again in a minute."
CUT_THINKING = ("\n\n(The answer was cut off: the combined reply limit was reached while thinking was on. "
                "You can ask again without thinking below.)")
CUT_OFF = "\n\n(The answer was cut off at its length limit.)"
NO_THINK_OFFER = {"kind": "no_think"}  # D50: the one-click "Answer without thinking" card
NO_ANSWER_AFTER_THINKING = ("empty_thinking", "thinking_no_answer")  # these offer that card too


class ChatRefused(Exception):
    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code = code
        self.detail = detail  # a plain, CJ-safe sentence (Gmail refusals carry the exact reason)


def _now():
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def _row(r):
    d = dict(zip(KEYS, r))
    if d["draft"]:
        try:
            d["draft"] = json.loads(d["draft"])
        except ValueError:
            d["draft"], d["draft_state"] = None, None
    return d


def history(conn, after=0, limit=200):
    return [_row(r) for r in conn.execute("SELECT %s FROM chat_message WHERE id > ? ORDER BY id LIMIT ?" % ", ".join(KEYS),
                                          (after, limit))]


BRIEF_UNAVAILABLE = "Daily Operations Brief unavailable: a local source could not be read. No action was taken."
BRIEF_IN_DASHBOARD = ("The Daily Operations Brief is shown in the dashboard chat. Send /brief there to see it. "
                      "No action was taken.")


MORNING_IN_DASHBOARD = ("The morning brief is shown in the dashboard chat. Send /morning there to see it, or "
                        "/morning on 07:30 and /morning off to set when it arrives. No action was taken.")
_MORNING_CMD = re.compile(r"/morning\s+(on|off|time)(?:\s+(\d{1,2}):(\d{2}))?\s*", re.I)


def is_morning_request(text):
    """D159: "/morning" or "morning brief" shows the code-written morning brief (the dashboard answers it when sent)."""
    request = (text or "").strip().lower()
    if request.startswith("/") and not request.startswith("/morning"):  # /websearch ... morning brief: CJ's own command
        return False
    return request == "/morning" or "morning brief" in request


def morning_command(text):
    """D159: "/morning on [HH:MM]", "/morning off", "/morning time HH:MM" -> the settings to save; "bad" for a malformed
    one; None when it is not a settings command."""
    request = (text or "").strip()
    if not request.lower().startswith("/morning "):
        return None
    m = _MORNING_CMD.fullmatch(request)
    if not m:
        return "bad"
    word, h, mi = m.group(1).lower(), m.group(2), m.group(3)
    clock = None
    if h is not None:
        if int(h) > 23 or int(mi) > 59:
            return "bad"
        clock = "%02d:%s" % (int(h), mi)
    if word == "time":
        return {"time": clock} if clock else "bad"
    out = {"enabled": word == "on"}
    if clock:
        if word == "off":
            return "bad"
        out["time"] = clock
    return out


def check(text, actor):
    """The checks every CJ chat message passes before anything is stored or read."""
    if actor not in control.CJ_ACTORS:
        raise ChatRefused("not_cj")
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_TEXT:
        raise ChatRefused("bad_text")
    if secretscan.find(text):
        raise ChatRefused("secret")
    from . import query_privacy
    if query_privacy.chat_secret(text):  # v1.1.39 audit r7: a PIN, a password said in words, an SSN
        raise ChatRefused("secret")
    if text.strip().lower().startswith(("/websearch ", "/fetch ", "/research ")):  # v1.1.39 audit r5: text that will leave this PC
        if query_privacy.typed_secret(text.split(None, 1)[1] if len(text.split(None, 1)) > 1 else ""):
            raise ChatRefused("secret")


def _origin(origin):
    """v1.1.42 (D169): None (unknown: the card always stays) or one of ORIGINS; anything else is refused."""
    if origin is None or (isinstance(origin, str) and origin in ORIGINS):
        return origin
    raise ChatRefused("bad_origin")


def is_brief_request(text):
    request = (text or "").strip().lower()
    return request == "/brief" or "daily brief" in request or "daily operations brief" in request


def brief_wanted(conn, text):
    """True when `text` asks for the Daily Operations Brief and the agent-setup wizard (which send()
    asks first) is not waiting for an answer. The dashboard answers it when it is sent."""
    return is_brief_request(text) and _state(conn, WIZARD_KEY) is None


def morning_wanted(conn, text):
    """D159: True when `text` is a /morning request or settings command and the agent-setup wizard is not waiting."""
    return (is_morning_request(text) or morning_command(text) is not None) and _state(conn, WIZARD_KEY) is None


@agents.atomic
def record_answered(conn, log, text, reply, actor, mail=True, *, origin):
    """Store CJ's message and the reply the dashboard made at send time (the Daily Brief) together,
    both done: the chat worker never sees them."""
    check(text, actor)
    ident = conn.execute("INSERT INTO chat_message (ts, role, text, state, origin) VALUES (?, 'user', ?, 'done', ?)",
                         (_now(), text.strip(), _origin(origin))).lastrowid
    conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to) VALUES (?, 'jarvis', ?, 'done', ?)",
                 (_now(), reply, ident))
    from . import chat_web
    if mail:  # a /morning settings reply carries no mail text
        chat_web.mark(conn, "mail")  # v1.1.20 row 14b: the brief carries mail and calendar text into this conversation
    log.write("setting", "jarvis", actor, code="chat_sent", count=ident)
    log.write("run", "jarvis", actor, code="chat_answered", count=ident)
    return ident


def send(conn, log, text, actor, *, origin, ah=None):
    """CJ's message. origin (v1.1.42, D169; plan audit r3 L6: required) comes from the server handler only ('pc', 'phone',
    'phone_verified'; None = unknown, the card always stays) and is written in the row's INSERT. ah: the agents home, for a card made here that may skip the card (chat_no_card)."""
    check(text, actor)
    origin = _origin(origin)
    sync = None
    if text.strip().casefold().startswith('/agent template'):sync=_template_send(conn,log,text.strip(),actor,origin)  # v1.1.20 slice 3
    elif _is_research(text):  # D159: checked research; CJ's click on the card starts it (D156: never without one)
        sync = _research_send(conn, log, text.strip(), actor, origin)
    elif _rule_cmd(text) is not None:  # D159: CJ's own typed /rule sentence; no model sees it
        sync = _rule_send(conn, log, text.strip(), actor, origin)
    elif _remember_body(text) is not None:  # v1.1.38 (D154 / D155): CJ's own words become a pending memory card, no model sees them
        sync = _remember_send(conn, log, text.strip(), actor, origin)
    else:
        sync = _guided_send(conn, log, text.strip(), actor, origin)
    if sync is not None:
        no_card_after(conn, log, ah, sync)  # v1.1.42 (D169): a card answered at once may be made at once
        return sync
    own = not conn.in_transaction
    if own:
        conn.execute("BEGIN IMMEDIATE")
    try:
        cur = conn.execute("INSERT INTO chat_message (ts, role, text, state, origin) VALUES (?, 'user', ?, 'pending', ?)",
                           (_now(), text.strip(), origin))
        if _is_websearch(text) or _is_rescue(text):  # D100r1: the positive mark of CJ authorship, in the same write as the row
            _put(conn, _cj_typed_key(_current_qid(conn, cur.lastrowid)), "1")
        log.write("setting", "jarvis", actor, code="chat_sent", count=cur.lastrowid)
        if own:
            conn.execute("COMMIT")
    except BaseException:
        if own:
            conn.execute("ROLLBACK")
        raise
    return cur.lastrowid


def _rule_cmd(text):
    """D159: the text after "/rule " ("" for a bare /rule), else None."""
    t = (text or "").strip()
    low = t.casefold()
    if low == "/rule":
        return ""
    return t[6:].strip() if low.startswith("/rule ") else None


def _is_rescue(text):
    t = (text or "").strip().lower()
    return t == "/rescue" or t.startswith("/rescue ")


@agents.atomic
def _rule_send(conn, log, text, actor, origin=None):
    """D159: CJ's typed "/rule <sentence>" -> ONE proposal card showing the structured rule (nothing saved until CJ confirms).
    "/rule list" and "/rule remove rN" are CJ's own typed commands too. Code only: no model, no mail read."""
    from . import chat_web, mail_rules
    body = _rule_cmd(text)
    ident = conn.execute("INSERT INTO chat_message(ts,role,text,state,origin) VALUES (?,'user',?,'done',?)",
                         (_now(), text, origin)).lastrowid
    draft = None
    low = body.casefold()
    try:
        if low == "list":
            reply = mail_rules.list_text(conn)
        elif low.startswith("remove "):
            hit = mail_rules.remove(conn, log, body[7:].strip().lower(), actor)
            reply = "Removed rule %s. No mail was changed." % hit["id"]
        else:
            # v1.1.39 audit r1: mail text in this chat (D105) -> no new rule. (Removing one only narrows, so it stays.)
            card = mail_rules.propose(conn, body, actor, mail_tainted=chat_web.taint(conn)["mail"])
            draft = card
            reply = "\n".join(card["lines"])
    except mail_rules.RuleRefused as ex:
        reply = "No rule was made. %s" % ex
    conn.execute("INSERT INTO chat_message(ts,role,text,state,reply_to,draft,draft_state) VALUES (?,'jarvis',?,'done',?,?,?)",
                 (_now(), reply, ident, json.dumps(draft) if draft else None, 'waiting' if draft else None))
    log.write("setting", "jarvis", actor, code="chat_rule", count=ident)
    return ident


REMEMBER_PREFIXES = ("/remember", "remember that ")
REMEMBER_ASK = "What should I remember? Type /remember followed by the fact. Nothing was saved."
REMEMBER_SAVED = ("Saved as a card on the Memory page. It is not used until you approve it there. (%s)")


def _remember_body(text):
    """The fact text after "/remember " or "remember that " (casefolded prefix), "" for a bare "/remember", else None."""
    t = (text or "").strip()
    low = t.casefold()
    if low == "/remember":
        return ""
    for prefix in REMEMBER_PREFIXES:
        if low.startswith(prefix + (" " if prefix == "/remember" else "")):
            return t[len(prefix):].strip()
    return None


@agents.atomic
def _remember_send(conn, log, text, actor, origin=None):
    """CJ's own typed message (check() already refused any other actor and a secret) is stored, answered at once and turned
    into ONE pending memory card (source chat, the message as its origin). The reply says it waits on the Memory page."""
    from . import memory_facts
    body = _remember_body(text)
    ident = conn.execute("INSERT INTO chat_message(ts,role,text,state,origin) VALUES (?,'user',?,'done',?)",
                         (_now(), text, origin)).lastrowid
    if not body:
        reply = REMEMBER_ASK
    else:
        try:
            card = memory_facts.propose(conn, log, body, "chat", actor, origin_ref="chat:%d" % ident)
            reply = REMEMBER_SAVED % {"add": "new", "update": "it changes a fact you have", "delete": "it ends a fact you have",
                                      "noop": "you already have this"}[card["decision"]]
        except memory_facts.MemoryRefused as ex:
            reply = "I could not save that as a memory card (%s). Nothing was saved." % ex.code
    conn.execute("INSERT INTO chat_message(ts,role,text,state,reply_to) VALUES (?,'jarvis',?,'done',?)", (_now(), reply, ident))
    log.write("setting", "jarvis", actor, code="chat_remember", count=ident)
    return ident


def _is_research(text):
    t = (text or "").strip().lower()
    return t == "/research" or t.startswith("/research ")


def _is_websearch(text):
    t = (text or "").strip().lower()
    return t == "/websearch" or t.startswith("/websearch ")


@agents.atomic
def _research_send(conn, log, text, actor, origin=None):
    """D159: CJ's typed "/research <question>" -> ONE card. No search, model or task here; his click runs Research Desk
    Quick (cited_research.start, every one of its checks) as a background task. The rules are Research Desk's own for text
    CJ typed (D100r1, D100r1-a): sent as typed, only an accidental secret or card / account number is refused, here before
    anything is stored and again by start() at the click. A private question then runs on the private lanes only and is
    never searched itself (D143, D144 / D145). D156: no task without CJ's click."""
    from . import research_desk
    question = text[len("/research"):].strip()
    draft = None
    if not question or len(question) > research_desk.MAX_QUERY:
        reply = ("Use /research followed by a question of at most %d characters, for example: /research grants for small "
                 "businesses in New York. For a fast search with nothing checked, use /websearch." % research_desk.MAX_QUERY)
    else:
        try:
            research_desk.guard(conn, question, origin="cj_typed")  # the exact guard cited_research.start uses
        except research_desk.ResearchUnavailable as ex:
            raise ChatRefused("research_refused", str(ex)[:300]) from ex
        reply = ("I can research this: read pages, check each claim against a quote on its page, and report back here. Click "
                 "Confirm to start. You can keep chatting while it runs. For a fast search with nothing checked, use /websearch.")
        draft = {"kind": "task", "agent": "research-helper", "text": "Quick research: " + question, "research": question}
    mid = conn.execute("INSERT INTO chat_message (ts, role, text, state, origin) VALUES (?, 'user', ?, 'done', ?)",
                       (_now(), text, origin)).lastrowid
    conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to, draft, draft_state) VALUES (?, 'jarvis', ?, 'done', ?, ?, ?)",
                 (_now(), reply, mid, json.dumps(draft) if draft else None, "waiting" if draft else None))
    log.write("setting", "jarvis", actor, code="chat_sent", count=mid)
    return mid


def _proposed(raw):
    """v1.1.20 (D99 rows 13, 28): (data class, checked grants) a new agent's purpose needs. The
    grants come only from agents.propose_setup (never from model text) and CJ approves them in the
    same confirm card as the agent. Web tools are proposed only for a public agent."""
    setup = agents.propose_setup(raw)
    cls = raw.get("data_class") or setup["data_class"] or "sensitive"
    out = []
    for g in setup["grants"]:
        if g["tool"] in ("web_search", "web_fetch") and cls != "public":
            continue
        out.append({"tool": g["tool"], "scope": grants.clean_scope(g["tool"], g["scope"])})
    return cls, out


def _tools_line(proposed):
    if not proposed:
        return "Only AI use is granted; no other tools."
    names = {"web_search": "public web search", "web_fetch": "reading pages its own search found",
             "write_output": "writing new files in its own output folder",
             "gmail": "reading your Gmail and proposing changes only you can confirm",
             "notify_cj": "telling you through Jarvis notifications"}

    def describe(g):
        scope = g.get("scope") or {}
        if g["tool"] == "gmail":
            ops = set(scope.get("ops") or ())
            change = sorted(ops & {"label", "unlabel", "archive", "mark_read"})
            text = "Gmail (%s)" % ", ".join(scope.get("ops") or [])
            if change:
                text += "; it changes mail itself only with %s%s, on messages it read, at most %d per run, " \
                        "each with Undo" % (", ".join(change), " (" + ", ".join(scope.get("labels") or []) + ")"
                                            if scope.get("labels") else "", scope.get("max_changes_per_run", 100))
            if ops & {"mark_spam", "trash", "propose"}:
                text += "; Spam and Trash moves are only proposed for your click"
            return text
        if g["tool"] == "notify_cj" and scope.get("channels") == ["jarvis"]:
            return "notices in Jarvis notifications and the PC tray only (never email or phone)"
        return names.get(g["tool"], g["tool"])
    return ("When you confirm, it also gets these tools: " + "; ".join(describe(g) for g in proposed) + ".")


@agents.atomic
def _template_send(conn, log, text, actor, origin=None):
    """v1.1.20 slice 3: `/agent template <name>` drafts a ready-made agent with its tools for CJ's click."""
    from . import agent_templates
    name = text.split()[-1].casefold() if len(text.split()) == 3 else ""
    tpl = agent_templates.TEMPLATES.get(name)
    draft = None
    if tpl is None:
        reply = "Templates: " + ", ".join(sorted(agent_templates.TEMPLATES)) + ". Type /agent template <name>."
    elif name in agents.names(conn):
        reply = "An agent called %s already exists, so nothing new was drafted." % name
    else:
        spec = agents.clean_spec(tpl["spec"])
        proposed = [dict({"tool": g["tool"], "scope": grants.clean_scope(g["tool"], g["scope"])},
                         **{k: g[k] for k in ("per_hour", "per_day") if k in g}) for g in tpl["grants"]]
        draft = {"kind": "agent", "spec": {k: v for k, v in spec.items() if k not in ("knowledge", "feedback")},
                 "grants": proposed, "typed": True}
        reply = tpl["summary"] + " " + _tools_line(proposed) + " Nothing is created until you confirm."
    ident = conn.execute("INSERT INTO chat_message(ts,role,text,state,origin) VALUES (?,'user',?,'done',?)",
                         (_now(), text, origin)).lastrowid
    conn.execute("INSERT INTO chat_message(ts,role,text,state,reply_to,draft,draft_state) VALUES (?,'jarvis',?,'done',?,?,?)",
                 (_now(), reply, ident, json.dumps(draft) if draft else None, 'waiting' if draft else None))
    log.write('setting', 'jarvis', actor, code='chat_agent_template', count=ident)
    return ident


@agents.atomic
def _guided_send(conn,log,text,actor,origin=None):
    start=text.casefold() in ('create an agent','create agent','/agent new')
    raw=_state(conn,WIZARD_KEY)
    if not start and raw is None:return None
    fields={} if start else json.loads(raw)
    draft=None
    if text.casefold() in ('cancel','/cancel'):
        conn.execute('DELETE FROM engine_state WHERE key=?',(WIZARD_KEY,))
        reply='Agent setup cancelled. Nothing was created.'
    else:
        if not start:
            key=WIZARD[len(fields)][0]
            value=[] if key=='examples' and text.casefold()=='skip' else [text] if key=='examples' else text
            if key=='data_class' and text.casefold()=='private':value='sensitive'
            if key=='data_class' and text.casefold() in ('default','skip'):value=agents.propose_setup(fields)['data_class'] or 'sensitive'
            try:
                if key in ('purpose','instructions') and not text.strip():raise ValueError()
                agents.clean_spec(dict(fields,**{key:value}))
                if key=='name' and value in agents.names(conn):raise ValueError()
                fields[key]=value
            except (ValueError,agents.AgentRefused):
                reply='That value did not pass the checks. '+WIZARD[len(fields)][1]
            else:reply=None
        else:reply=None
        if len(fields)==len(WIZARD):
            spec=agents.clean_spec(fields)
            _cls,proposed=_proposed(dict(fields))
            draft={'kind':'agent','spec':{k:v for k,v in spec.items() if k not in ('knowledge','feedback')},'grants':proposed,'typed':True}
            reply=('Review this complete configuration before confirming. It runs on demand with 5 runs/day, 20 AI calls/day and a 1024-token reply limit. '
                   +_tools_line(proposed)+' No secrets, schedules or spending. You can edit it and its tools after creation.')
            conn.execute('DELETE FROM engine_state WHERE key=?',(WIZARD_KEY,))
        else:
            _put(conn,WIZARD_KEY,json.dumps(fields))
            reply=reply or WIZARD[len(fields)][1]+' Type /cancel to leave setup.'
    ident=conn.execute("INSERT INTO chat_message(ts,role,text,state,origin) VALUES (?,'user',?,'done',?)",(_now(),text,origin)).lastrowid
    conn.execute("INSERT INTO chat_message(ts,role,text,state,reply_to,draft,draft_state) VALUES (?,'jarvis',?,'done',?,?,?)",
        (_now(),reply,ident,json.dumps(draft) if draft else None,'waiting' if draft else None))
    log.write('setting','jarvis',actor,code='chat_agent_setup',count=ident)
    return ident


def clear(conn, log, actor):
    if actor not in control.CJ_ACTORS:
        raise ChatRefused("not_cj")
    conn.execute("BEGIN IMMEDIATE")
    try:  # A109D: the ids may come back, the generation never does
        n = conn.execute("DELETE FROM chat_message").rowcount
        conn.execute("DELETE FROM engine_state WHERE key IN (?, ?, ?, ?) OR key LIKE ? OR key LIKE ?",
                     (THINKING_KEY, STREAM_KEY, ATTR_KEY, OUTSIDE_KEY, CANCEL_PREFIX + "%", NO_THINK_PREFIX + "%"))
        conn.execute("DELETE FROM engine_state WHERE key LIKE ? OR key LIKE ?",  # D100, D100r1
                     (WEB_OK_PREFIX + "%", CJ_TYPED_PREFIX + "%"))
        _put(conn, GEN_KEY, uuid.uuid4().hex)
        conn.execute('DELETE FROM engine_state WHERE key=?',(WIZARD_KEY,))
        from . import chat_web
        keys = chat_web.clear_keys()  # v1.1.20 row 14b (+ the kept memory-chat queries, v1.1.38 fix round 2)
        conn.execute("DELETE FROM engine_state WHERE key IN (%s)" % ", ".join("?" * len(keys)), keys)
        log.write("setting", "jarvis", actor, code="chat_cleared", count=n)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return n


def _state(conn, key):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else None


def _put(conn, key, value):
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) ON CONFLICT(key) DO UPDATE "
                 "SET value = excluded.value, ts = excluded.ts", (key, value))


_GEN = "COALESCE((SELECT value FROM engine_state WHERE key = '%s'), '')" % GEN_KEY
_QUESTION = "SELECT %s, %s FROM chat_message" % (", ".join(KEYS), _GEN)  # a question and its identity, in one read


def _qid(gen, message_id):
    """A109D: a question's identity, never given out twice (ids are, after a Clear; generations aren't)."""
    return "%s:%d" % (gen, message_id)


def _question(r):
    d = _row(r[:-1])
    d["qid"] = _qid(r[-1], d["id"])
    return d


def _current_qid(conn, message_id):
    return _qid(conn.execute("SELECT " + _GEN).fetchone()[0], message_id)


def _cancel_key(qid):
    return CANCEL_PREFIX + qid


def _no_think_key(qid):
    return NO_THINK_PREFIX + qid


def _web_ok_key(qid):
    return WEB_OK_PREFIX + qid


def _cj_typed_key(qid):
    return CJ_TYPED_PREFIX + qid


def cancel(conn, log, message_id, actor):
    """A109-01: CJ stops the answer to one waiting message (CJ only, logged). A109C: the check and
    the mark are one write transaction, the same lock _final() commits under, so an accepted
    Cancel is always honoured and a Cancel after the reply is stored is refused."""
    if actor not in control.CJ_ACTORS:
        raise ChatRefused("not_cj")
    if not isinstance(message_id, int) or isinstance(message_id, bool):
        raise ChatRefused("not_waiting")
    conn.execute("BEGIN IMMEDIATE")
    try:
        if not conn.execute("SELECT 1 FROM chat_message WHERE id = ? AND role = 'user' AND state = 'pending'",
                            (message_id,)).fetchone():
            raise ChatRefused("not_waiting")
        _put(conn, _cancel_key(_current_qid(conn, message_id)), "1")
        log.write("setting", "jarvis", actor, code="chat_cancelled", count=message_id)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return message_id


def streaming(conn):
    """The answer so far while one streams: {"reply_to", "text"} or None (answer text only)."""
    try:
        d = json.loads(_state(conn, STREAM_KEY) or "null")
    except ValueError:
        return None
    if not isinstance(d, dict) or not isinstance(d.get("reply_to"), int) or not isinstance(d.get("text"), str):
        return None
    return {"reply_to": d["reply_to"], "text": d["text"]}


def attribution(conn):
    """{reply id (str): {"provider", "model"}} for recent replies (labels only, bounded)."""
    try:
        d = json.loads(_state(conn, ATTR_KEY) or "{}")
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def _note_attribution(conn, rid, res):
    """Which brain answered this reply, for the page. Names and model labels only; optional."""
    try:
        d = attribution(conn)
        from . import brain_providers
        names = brain_providers.display_names(conn)
        d[str(rid)] = {"provider": names.get(res.provider, res.provider), "model": res.model}
        keep = sorted((k for k in d if str(k).isdigit()), key=int)[-50:]
        _put(conn, ATTR_KEY, json.dumps({k: d[k] for k in keep}))
    except Exception:
        pass


def thinking_of(conn):
    """The kept thinking of the latest reply ({"id", "text"}) or None; only while CJ keeps it."""
    if not brain.keep_thinking(conn):
        return None
    try:
        d = json.loads(_state(conn, THINKING_KEY) or "null")
    except ValueError:
        return None
    return d if isinstance(d, dict) and isinstance(d.get("id"), int) and isinstance(d.get("text"), str) else None


def conversation(rows, limit_chars=MAX_CONVO_CHARS):
    """The text sent to the model from (role, text) rows, newest last: the newest message always,
    then older ones while they fit."""
    out, used = [], 0
    for i, (role, text) in enumerate(reversed(rows)):
        line = "%s: %s" % ("CJ" if role == "user" else "Jarvis", text)
        if i and used + len(line) > limit_chars:
            break
        out.append(line)
        used += len(line) + 2
    return "\n\n".join(reversed(out))


# ---------------------------------------------------------------- read-only internal tools
def _status(conn, core):
    alive, tick, _ = control.core_alive(conn)
    return "Jarvis is %s; its core is %s (last heartbeat %s)." % (
        control.engine_state(conn), "running" if alive else "not running", tick or "never")


def _health(conn, core):
    h = conn.execute("SELECT code, detail, ts FROM action_log WHERE kind = 'health' ORDER BY id DESC LIMIT 1").fetchone()
    return "Last self-check: %s at %s (%s)." % (h[0], h[2], h[1]) if h else "No self-check has run yet."


def _alerts(conn, core):
    rows = alerts.listing(conn, ("open",), limit=10)
    if not rows:
        return "No open alerts."
    return "Open alerts: " + "; ".join("%s %s on %s (%d times, since %s)" % (a["level"], a["code"], a["node"], a["count"],
                                                                         a["ts"]) for a in rows)


def _approvals(conn, core):
    c = approval_queue.counts(conn)
    cards = conn.execute("SELECT COUNT(*) FROM agent_card WHERE state = 'open'").fetchone()[0]
    return "Approvals waiting for CJ: %d website samples or ideas; %d cards from agents." % (c.get("ready_for_review", 0), cards)


def _agents(conn, core):
    ah = agents.Home(core.home, core.allowed_base, core.resolver)
    rows = [a for a in agents.listing(conn, ah) if not a.get("broken")]
    if not rows:
        return "CJ has no agents yet."
    return "Agents: " + "; ".join("%s (%s; %s; %d waiting; grants: %s)" % (
        a["name"], a["purpose"] or "no purpose", "kill switch on" if a["killed"] else "paused" if a["paused"] else "ready",
        a["queued"], ", ".join(a["grants"]) or "none") for a in rows)


def _gmail(conn, core):
    access = getattr(core, "gmail", None)
    if access is None:
        return "Gmail access is not wired into this build."
    return access.overview(conn)["reason"]


def _calendar(conn, core):
    access = getattr(core, "calendar", None)
    if access is None:
        return "Calendar access is not wired into this build."
    return access.overview(conn)["reason"]


def _tasks(conn, core):
    """Session 4: the task state block, written by code from the F1 record (D108). It shows CJ where
    each task stands; the model may quote it but cannot change it."""
    from . import claims
    return claims.state_block(conn)


def _task_progress(conn, core):
    """D156 (B2): "how is that going" for tasks started from chat, from the task record, code-written, no evidence text."""
    from . import chat_report
    return chat_report.progress(conn, core)


TOOLS = {"status": _status, "health": _health, "alerts": _alerts, "approvals": _approvals, "agents": _agents,
         "gmail": _gmail, "calendar": _calendar, "tasks": _tasks, "task_progress": _task_progress}
MAX_TOOL_STEPS = 6   # Gmail tool uses inside one answer
MAX_TOOL_CALLS = 8   # model calls inside one answer (first call + tool rounds)


def facts(conn, core):
    out = []
    for name, fn in TOOLS.items():
        try:
            out.append("%s: %s" % (name, fn(conn, core)))
        except Exception as ex:  # one unreadable part never stops the others
            out.append("%s: could not be read (%s)" % (name, type(ex).__name__))
    return "\n".join(out)


SYSTEM = ("You are Jarvis, CJ's own assistant on his PC. Answer briefly and plainly from the facts below; if they "
          "don't say, say you don't know. You cannot change, send or start anything yourself. If CJ asks you to make "
          "an agent or give one a task, you may draft it: end your reply with exactly one line, either\n"
          "DRAFT_AGENT {\"name\": \"<2-32 small letters, digits or dashes>\", \"purpose\": \"...\", \"instructions\": \"...\"}\n"
          "or\nDRAFT_TASK {\"agent\": \"<an existing agent>\", \"text\": \"...\"}\n"
          "CJ then confirms it with one click.\n\nJarvis's facts right now:\n")


def parse_draft(text, conn, ah):
    """(reply without the draft line, draft or None, draft_state or None)."""
    lines = (text or "").rstrip().split("\n")
    last = lines[-1].strip() if lines else ""
    for kind in ("DRAFT_AGENT", "DRAFT_TASK"):
        if last.startswith(kind + " "):
            body = "\n".join(lines[:-1]).rstrip()
            try:
                d = json.loads(last[len(kind) + 1:])
                if not isinstance(d, dict):
                    raise ValueError
                if kind == "DRAFT_AGENT":
                    if set(d) - {"name", "purpose", "instructions"}:  # a draft never carries tools, grants or settings
                        raise ValueError
                    spec = agents.clean_spec(d)
                    if "name" not in spec or spec["name"] in agents.names(conn):
                        raise agents.AgentRefused("exists")
                    cls, proposed = _proposed(dict(d))  # v1.1.20 row 28: tools come from Jarvis, never the model
                    return body, {"kind": "agent", "spec": dict({k: spec[k] for k in ("name", "purpose", "instructions")},
                                                                data_class=cls), "grants": proposed}, "waiting"
                if set(d) != {"agent", "text"} or d["agent"] not in agents.names(conn) or not isinstance(d["text"], str) \
                        or not d["text"].strip() or len(d["text"]) > agents.LIMITS["task"] or secretscan.find(d["text"]):
                    raise agents.AgentRefused("bad_task")
                return body, {"kind": "task", "agent": d["agent"], "text": d["text"].strip()}, "waiting"
            except (ValueError, agents.AgentRefused):
                return (body + "\n\n(I tried to draft something, but it didn't pass Jarvis's checks, so there is "
                               "nothing to confirm.)"), None, "refused"
    return text, None, None


DRAFT_MAIL_WEB = ("(Mail or web text is in this chat, so I can't draft a task or an agent here. Clear the chat and ask again, or "
                  "use the Agents page.)")
DRAFT_MEMORY = ("(Your private memory is in this chat, so I can't draft an agent here: its instructions would be kept. Clear the "
                "chat and ask again, or use the Agents page.)")


def _draft_refusal(conn, draft):
    """v1.1.39 (audit r2): why a card the model drafted (task or agent) may not be shown or confirmed now, else None. D105: mail
    or web text must not put work in front of CJ. A saved agent must not carry memory (a task may: it then runs private).
    Cards built from CJ's own typed commands are not the model's: /research ("research"), /agent template and the typed agent
    setup ("typed"). parse_draft builds its own dict, so a model can write neither key."""
    if not isinstance(draft, dict) or draft.get("kind") not in ("task", "agent") or "research" in draft \
            or draft.get("typed") is True:
        return None
    from . import chat_web
    t = chat_web.taint(conn)
    if t["mail"] or t["web"]:
        return DRAFT_MAIL_WEB
    if draft["kind"] == "agent" and chat_web.memory_marked(conn):
        return DRAFT_MEMORY
    return None


_OWNED = "id = ? AND role = 'user' AND state = 'pending' AND %s || ':' || id = ?" % _GEN


def _still_waiting(conn, msg):
    """The same question is still waiting: not answered, and not cleared and replaced by a new one
    (A109D: by its identity, so a replacement with the same id, text and second is not it)."""
    return conn.execute("SELECT 1 FROM chat_message WHERE " + _OWNED, (msg["id"], msg["qid"])).fetchone() is not None


def _final(conn, log, msg, text, state, draft=None, draft_state=None, so_far=""):
    """A109C (P12-01/02): store the ONE reply to `msg`, in one write transaction. An accepted Cancel
    wins over any answer (the reply becomes what came so far plus the stopped note). Returns
    (reply id, honoured cancel?), or (None, False) when the question is no longer waiting (already
    answered, or cleared): then nothing is stored or deleted (A109D: a question that replaced it may
    have the same id; its marks are its own)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        keys = (_cancel_key(msg["qid"]), _no_think_key(msg["qid"]))
        conn.execute("DELETE FROM engine_state WHERE key IN (?, ?)",  # D100: single use
                     (_web_ok_key(msg["qid"]), _cj_typed_key(msg["qid"])))
        if not _still_waiting(conn, msg):
            conn.execute("COMMIT")
            return None, False
        honoured = _state(conn, keys[0]) is not None
        if honoured:
            partial = secretscan.redact(so_far or "").strip()
            text, state = (partial + STOPPED_HERE, "done") if partial else (STOPPED, "refused")
            draft = draft_state = None
        cur = conn.execute("INSERT INTO chat_message (ts, role, text, state, reply_to, draft, draft_state) "
                           "VALUES (?, 'jarvis', ?, ?, ?, ?, ?)",
                           (_now(), text, state, msg["id"], json.dumps(draft) if draft else None, draft_state))
        conn.execute("UPDATE chat_message SET state = ? WHERE id = ?", ("done" if state == "done" else "refused", msg["id"]))
        conn.execute("DELETE FROM engine_state WHERE key IN (?, ?)", keys)
        log.write("run", "jarvis", "core", code="chat_stopped" if honoured else
                  "chat_answered" if state == "done" else "chat_refused", count=msg["id"])
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return cur.lastrowid, honoured


def _rescue_answer(core, conn, log, msg):
    """D159: CJ's typed "/rescue [days]": ONE card listing mail Jarvis moved that CJ probably wants back. Reads Gmail
    metadata only; nothing moves until CJ confirms. Not CJ-typed (marked by send() only) -> refused; no model is asked."""
    from . import mail_rescue
    from .gmail_workflows import GmailUnavailable
    if _state(conn, _cj_typed_key(msg["qid"])) is None:
        return _final(conn, log, msg, "A rescue pass runs only when you type /rescue yourself. Nothing was changed.", "refused")
    parts = (msg.get("text") or "").split()
    try:
        days = int(parts[1]) if len(parts) > 1 else mail_rescue.DEFAULT_DAYS
    except ValueError:
        return _final(conn, log, msg, "Use /rescue or /rescue 14 (days, 1 to %d)." % mail_rescue.MAX_DAYS, "done")
    access = getattr(core, "gmail", None)
    if access is None:
        return _final(conn, log, msg, "Gmail is not connected, so there is nothing to rescue. Nothing was changed.", "done")
    svc = None
    try:
        svc = access.service(None)
        card = mail_rescue.propose(svc, days)
    except (GmailUnavailable, mail_rescue.RescueRefused, ValueError) as ex:
        return _final(conn, log, msg, "The rescue pass could not run: %s. Nothing was changed." % str(ex)[:200], "done")
    finally:
        if svc is not None:
            svc.close()
    if card is None:
        return _final(conn, log, msg, "Nothing Jarvis moved in the last %d days looks like mail you want back." % days, "done")
    from . import chat_web
    chat_web.mark(conn, "mail")  # sender and subject lines are now in this conversation
    return _final(conn, log, msg, "\n".join(mail_rescue.card_lines(card)), "done", card, "waiting")


def answer(core, conn, msg):
    """Answer one pending message on the chat worker (its own connection)."""
    log = actionlog.ActionLog(conn, core.tree.nodes())
    if "qid" not in msg:  # given only its id: the stored question (and its identity) decides
        r = conn.execute(_QUESTION + " WHERE id = ?", (msg["id"],)).fetchone()
        if r is None:
            return None, False
        msg = _question(r)
    request = (msg.get("text") or "").strip().lower()
    if is_brief_request(request):
        # The dashboard answers the Daily Brief when it is sent (record_answered). A brief that still
        # reaches the worker gets one plain sentence: no source is read and no model is asked, so
        # private mailbox subjects never enter a model prompt.
        return _final(conn, log, msg, BRIEF_IN_DASHBOARD, "done")
    if is_morning_request(request) or morning_command(request) is not None:
        return _final(conn, log, msg, MORNING_IN_DASHBOARD, "done")  # like /brief: the dashboard answers it; no source is read here
    if _is_rescue(request) or _is_websearch(request) or request == "/fetch" or request.startswith("/fetch "):
        _put(conn, OUTSIDE_KEY, "1")  # v1.1.42 (D169): outside text may come back (even in a refusal); kept until Clear
    if _is_rescue(request):
        return _rescue_answer(core, conn, log, msg)
    if _is_websearch(request):
        from . import research_desk
        question = (msg.get("text") or "").strip()[len("/websearch"):].strip()
        if not question:
            return _final(conn, log, msg, "Use /websearch followed by a public question, for example: /websearch grants for small businesses in New York. For a checked answer, use /research.", "done")
        # D100r1: CJ authorship is a positive mark written only by send() (CJ's own typed message). Any
        # other /websearch row (one queued by CJ's click on the model's card) is AI-authored: it passes
        # CONFIRM only with CJ's approval of this exact query, used up here.
        cj_typed = _state(conn, _cj_typed_key(msg["qid"])) is not None
        approved = _state(conn, _web_ok_key(msg["qid"]))
        conn.execute("DELETE FROM engine_state WHERE key = ?", (_web_ok_key(msg["qid"]),))
        try:  # the same choke point as every other search, checked before a report is even started
            if cj_typed:
                research_desk.guard(conn, question, origin="cj_typed")
            else:
                research_desk.guard(conn, question, origin="ai_chat", approved=approved)
        except research_desk.ResearchUnavailable as ex:
            if ex.code == "needs_confirmation":
                return _final(conn, log, msg, WEB_ASK % ex.query, "done",
                              {"kind": "web_query", "query": ex.query}, "waiting")
            return _final(conn, log, msg, "Research Desk refused this search: " + str(ex), "refused")
        try:
            if cj_typed:
                report = research_desk.create_report(conn, question, origin="cj_typed",
                                                     cancelled=lambda: not _still_waiting(conn, msg))
            else:
                report = research_desk.create_report(conn, question, origin="ai_chat", approved=approved,
                                                     cancelled=lambda: not _still_waiting(conn, msg))
            from . import chat_web
            chat_web.mark(conn, "web")  # v1.1.20 row 14b: web text is now in this conversation
            lines = ["Research Desk search results, not checked · " + report["generated_at"], "Question: " + report["question"],
                     "Search provider: " + report["search_provider"], "Public sources (untrusted information):"]
            lines.extend("- " + item["title"] + " — " + item["url"] + "\n  " + item["snippet"] for item in report["sources"])
            lines.extend(["Conclusion: " + report["conclusion"], "Confidence: " + report["confidence"],
                          "Inference: " + report["model_inference"], "Conflicting evidence: " + report["conflicting_evidence"],
                          "Suggested next action: " + report["suggested_next_actions"][0]])
            return _final(conn, log, msg, "\n".join(lines)[:6000], "done")
        except research_desk.ResearchUnavailable as ex:
            return _final(conn, log, msg, "Research Desk is unavailable: " + str(ex), "refused")
    if request == "/fetch" or request.startswith("/fetch "):
        from . import research_desk
        url = (msg.get("text") or "").strip()[len("/fetch"):].strip()
        if not url:
            return _final(conn, log, msg, "Use /fetch followed by one public HTTPS page address.", "done")
        try:
            page = research_desk.web_fetch(url, cancelled=lambda: not _still_waiting(conn, msg))
            from . import chat_web
            chat_web.mark(conn, "web")  # v1.1.20 row 14b
            return _final(conn, log, msg, "Public page text (untrusted external data): " + page["url"] +
                          "\n" + page["text"][:5000] + "\nCheck the original page before relying on a claim.", "done")
        except research_desk.ResearchUnavailable as ex:
            return _final(conn, log, msg, "Public page could not be read: " + str(ex), "refused")
    if core.models_engine is None:
        return _final(conn, log, msg, AI_OFF["no_engine"], "refused")
    rows = conn.execute("SELECT role, text FROM chat_message WHERE id <= ? AND (state != 'pending' OR id = ?) "
                        "ORDER BY id DESC LIMIT ?", (msg["id"], msg["id"], brain.chat_turns(conn))).fetchall()
    convo = conversation(list(reversed(rows)))
    so_far, last = {"text": ""}, {"at": 0.0}
    no_think = _state(conn, _no_think_key(msg["qid"])) is not None  # D50: CJ asked for an answer without thinking

    def stopped():  # this question's Cancel was accepted, or the question was cleared
        return getattr(getattr(core,'chat_worker',None),'stopping',lambda:False)() or _state(conn, _cancel_key(msg["qid"])) is not None or not _still_waiting(conn, msg)

    def on_chunk(text):  # the answer so far (never the thinking), written at most every STREAM_EVERY_S
        so_far["text"] = text
        now = time.monotonic()
        if now - last["at"] >= STREAM_EVERY_S:
            last["at"] = now
            # A109D: only while this question is still the waiting one (one statement, so no gap)
            conn.execute("INSERT INTO engine_state (key, value, ts) SELECT ?, ?, datetime('now') WHERE EXISTS "
                         "(SELECT 1 FROM chat_message WHERE " + _OWNED + ") ON CONFLICT(key) DO UPDATE SET "
                         "value = excluded.value, ts = excluded.ts",
                         (STREAM_KEY, json.dumps({"reply_to": msg["id"], "text": secretscan.redact(text)[:20000]}),
                          msg["id"], msg["qid"]))

    from . import availability, chat_calendar, chat_gmail, chat_web, wrapper
    access = getattr(core, "gmail", None)
    gmail_ready = False
    if access is not None:
        try:
            gmail_ready = access.overview(conn).get("state") == "connected"
        except Exception:
            gmail_ready = False
    cal_access = getattr(core, "calendar", None)
    calendar_ready = False
    if cal_access is not None:
        try:
            calendar_ready = cal_access.overview(conn).get("state") == "connected"
        except Exception:
            calendar_ready = False
    try:
        zone = availability.settings(conn).get("home_timezone") or "UTC"
    except Exception:
        zone = "UTC"
    web_ready = chat_web.ready(conn, core)  # v1.1.20 slice 2: public web tools, with conversation taint
    tools_ready = gmail_ready or calendar_ready or web_ready
    cj_texts = [text for role, text in rows if role == "user"]
    system = SYSTEM + facts(conn, core)
    if gmail_ready:
        system += "\n\n" + chat_gmail.TOOLS_HELP
    if calendar_ready:
        system += "\n\n" + chat_calendar.TOOLS_HELP
    if web_ready:
        system += "\n\n" + chat_web.TOOLS_HELP
    # v1.1.38 (D154 / D155, F2 memory): the few CURRENT accepted facts that fit this question join the prompt, and the call is
    # private_memory (Claude subscription lane or local only, never Groq). A conversation that already held facts stays private.
    from . import memory_facts
    mem_block, mem_ids = "", []
    try:
        mem_block, mem_ids = memory_facts.retrieve_for_prompt(conn, msg.get("text") or "")
    except Exception:
        mem_block, mem_ids = "", []  # an unreadable memory means no facts, never a failed answer
    mem_marked = chat_web.memory_marked(conn)
    base_system, mem_dropped = system, False
    if mem_ids:
        system = base_system + "\n\n" + mem_block
    mem_kw = {"private_memory": True} if (mem_ids or mem_marked) else {}

    def stream_chunk(text):
        # A TOOL request is a step, not the answer: it never reaches the live bubble.
        t = text.lstrip()
        if (len(t) < 5 and "TOOL ".startswith(t)) or (t.startswith("TOOL") and (len(t) == 4 or t[4] in " {")):
            return
        on_chunk(text)

    transcript, res, steps, calls = convo, None, 0, 0
    holder, pending, web_turn = {"svc": None}, {"card": None}, {}
    used = []  # session 4 claims gate: this answer's own tool results
    from . import stopwatch
    stopwatch.chat_waiting(conn, True, msg["id"])  # v1.1.22 item 4: agents' local calls yield until this answer ends
    try:
        while True:
            calls += 1
            res = wrapper.call(LANE, transcript, agent=core.cfg.root_agent, purpose=PURPOSE, engine=core.models_engine,
                               context=[lanes.Tagged("Jarvis's own data", "sensitive")], system=system,
                               max_tokens=brain.CHAT_MAX_TOKENS, on_chunk=stream_chunk, cancelled=stopped,
                               think=False if no_think else None, role="general_chat", **mem_kw,
                               # D121: CJ's own conversation; once web text is in it, AI-authored tiers apply,
                               # and mail or calendar text keeps it off the subscription lanes
                               origin="ai_chat" if chat_web.taint(conn)["web"] else "cj_typed",
                               mail_tainted=chat_web.taint(conn)["mail"])
            if mem_ids and not res.ok and res.reason != "cancelled" and not getattr(res, "attempts", 0) and not mem_marked:
                # no private AI took the call (refused before any provider was tried; a cancel never counts): ask again
                # WITHOUT the facts (and say so), never with them on another provider
                system, mem_ids, mem_kw, mem_dropped = base_system, [], {}, True
                calls -= 1
                continue
            if mem_ids:
                # a call that carried facts was made (answered, cancelled or failed after dispatch): its text, or a partial
                # answer, may repeat one, so this conversation is marked now and stays private. Marked here, so a later
                # call in this answer cannot take the retry above (L2).
                chat_web.mark(conn, "memory")
                mem_marked = True
            if res.reason == "cancelled" or not res.ok or not tools_ready:
                break
            asked = agents.parse_tool(res.text)
            if asked is None or calls >= MAX_TOOL_CALLS:
                break
            steps += 1
            _put(conn, OUTSIDE_KEY, "1")  # v1.1.42 (D169): a tool result is in this conversation now (any tool, any outcome)
            if steps > MAX_TOOL_STEPS:
                out = {"ok": False, "why": "Tool limit reached for this answer. Answer CJ now with what you have."}
            elif not (perm := permissions.check(conn, "chat_tool", "chat:%s" % asked[0], actor="core")):  # F0 (D107)
                out = {"ok": False, "why": perm.why}
            elif (mem_gate := chat_web.memory_gate(conn, asked[0], asked[1])) is not None:  # v1.1.38 fix round 4 (D160)
                out = mem_gate
            elif web_ready and asked[0] in chat_web.TOOL_NAMES:
                out = chat_web.run(conn, core, asked[0], asked[1], cj_texts, stopped, turn=web_turn)
                if pending["card"] is None and web_turn.get("card"):  # D100: CJ approves the exact query
                    pending["card"] = web_turn["card"]
            elif chat_web.gate(conn, asked[0]) is not None:
                out = chat_web.gate(conn, asked[0])
            elif calendar_ready and isinstance(asked[0], str) and asked[0].startswith("calendar_"):
                out = chat_calendar.run(cal_access, conn, holder, pending, asked[0], asked[1], zone=zone)
            elif access is None:  # only web tools are offered and Gmail is not wired
                out = {"ok": False, "why": "unknown_tool"}
            else:
                out = chat_gmail.run(access, conn, holder, pending, asked[0], asked[1])
            used.append({"tool": asked[0], "op": asked[1].get("op") if isinstance(asked[1], dict) and
                         isinstance(asked[1].get("op"), str) else None,
                         "ok": bool(out.get("ok")) if isinstance(out, dict) else False})
            if chat_web.is_private_tool(asked[0]) and isinstance(out, dict) and out.get("ok"):
                chat_web.mark(conn, "mail")  # v1.1.20 row 14b: private text is now in this conversation
            transcript += chat_gmail.result_line(asked[0], asked[1], out)
    finally:
        chat_gmail.close(holder)
        conn.execute("DELETE FROM engine_state WHERE key = ?", (STREAM_KEY,))
        stopwatch.chat_waiting(conn, False)
    offer = None if no_think else NO_THINK_OFFER  # D50: never offered twice for one question
    if res.reason == "cancelled":
        rid, honoured = _final(conn, log, msg, STOPPED, "refused", so_far=so_far["text"])
        return rid, honoured
    if not res.ok:
        card = offer if res.reason in NO_ANSWER_AFTER_THINKING else None
        return _final(conn, log, msg, AI_OFF.get(res.reason, FAILED), "refused", card, "waiting" if card else None,
                      so_far=so_far["text"])
    ah = agents.Home(core.home, core.allowed_base, core.resolver)
    body, draft, dstate = parse_draft(secretscan.redact(res.text or ""), conn, ah)
    why_not = _draft_refusal(conn, draft)
    if why_not:
        body, draft, dstate = (body + "\n\n" + why_not).strip(), None, "refused"
    elif draft is not None and draft["kind"] == "task" and chat_web.memory_marked(conn):
        draft = dict(draft, memory=True)  # the card remembers it, so a mark cleared before the click is not lost
    if tools_ready and agents.parse_tool(res.text or "") is not None:  # the call cap ended the loop mid-tool
        body, draft, dstate = ("I couldn't finish that within this chat's tool limit. "
                               "Ask again more narrowly."), None, None
    if draft is None and dstate is None and pending["card"] is not None:
        draft, dstate = pending["card"], "waiting"
    body = body or "(no answer)"
    from . import claims  # session 4: a DOING claim needs a tool result in this answer or a completed record step
    body = claims.gate_chat(conn, body, used,
                            pending_kinds=[d.get("kind") for d in (draft,) if isinstance(d, dict)])
    if getattr(res, "cut_off", False):  # D50: say plainly why the answer stops short
        thought = getattr(res, "used_thinking", False)
        body += CUT_THINKING if thought and offer else CUT_OFF
        if thought and offer and draft is None:
            draft, dstate = offer, "waiting"
    if mem_dropped:
        body += MEMORY_NOT_USED
    rid, honoured = _final(conn, log, msg, body, "done", draft, dstate, so_far=so_far["text"])
    if rid and not honoured and dstate == "waiting" and isinstance(draft, dict) and draft.get("kind") == "agent":
        no_card(conn, log, ah, rid)  # v1.1.42 (D169): CJ's switch may make it at once, through the card's own confirm
    if rid and not honoured and mem_ids:
        try:  # which facts this answer used (the dashboard shows them); a failure here never adds a second reply
            memory_facts.record_use(conn, mem_ids, "chat", msg["id"], call_id=getattr(res, "call_id", None),
                                    provider=getattr(res, "provider", None))
        except Exception as ex:
            log.write("run", "jarvis", "core", code="chat_memory_use_not_kept", detail=type(ex).__name__, count=msg["id"])
    if rid and not honoured:
        _note_attribution(conn, rid, res)  # visible provider/model attribution on the page
    if rid and not honoured and getattr(res, "thinking", None) and brain.keep_thinking(conn):
        try:  # optional: a failure here never adds a second reply; it is logged plainly
            _keep_thinking(conn, msg, rid, res.thinking)
        except Exception as ex:
            log.write("run", "jarvis", "core", code="chat_thinking_not_kept", detail=type(ex).__name__, count=msg["id"])
    return rid, honoured


MEMORY_NOT_USED = "\n\nMemory not used: no private AI available."


def _keep_thinking(conn, msg, rid, thinking):
    """A109D: kept only while the chat is still the one this reply went into (a Clear in between
    may already have given `rid` out again)."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        if conn.execute("SELECT 1 FROM chat_message WHERE id = ? AND role = 'jarvis' AND reply_to = ? AND %s || ':' "
                        "|| reply_to = ?" % _GEN, (rid, msg["id"], msg["qid"])).fetchone():
            _put(conn, THINKING_KEY, json.dumps({"id": rid, "text": secretscan.redact(thinking)[:20000]}))
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def draft_kind(conn, message_id):
    """The kind of the card on one reply ("agent", "task", "no_think") or None."""
    if not isinstance(message_id, int) or isinstance(message_id, bool):
        return None
    r = conn.execute("SELECT %s FROM chat_message WHERE id = ?" % ", ".join(KEYS), (message_id,)).fetchone()
    d = _row(r)["draft"] if r else None
    return d.get("kind") if isinstance(d, dict) else None


def confirm(conn, log, ah, message_id, actor, gmail=None, mutations_enabled=False, calendar=None,
            calendar_mutations_enabled=False):
    """CJ's one click on a draft: the agent is made (allowed to use AI), the task queued, or a
    previewed Gmail send/action or Calendar operation executed through the trusted boundary
    (never by model text)."""
    if actor not in control.CJ_ACTORS:
        raise ChatRefused("not_cj")
    row = conn.execute(_QUESTION + " WHERE id = ?", (message_id,)).fetchone() \
        if isinstance(message_id, int) and not isinstance(message_id, bool) else None
    m = _question(row) if row else None
    if m is None or m["draft_state"] != "waiting" or not m["draft"]:
        raise ChatRefused("no_draft")
    d = m["draft"]
    from . import permissions  # F0 (D107): CJ's click on a card also goes through the one layer
    kind = {"agent": "create_agent", "task": "queue_task", "gmail_send": "send"}.get(d.get("kind"), d.get("kind"))
    approval = permissions.Approval("send", actor, str(d.get("preview_id") or ""), str(d.get("digest") or ""))         if kind == "send" else None
    allowed = permissions.check(conn, "chat_confirm", kind, actor=actor, approval=approval, log=log)
    if not allowed:
        raise ChatRefused(allowed.why)
    if d["kind"] == "no_think":  # D50: CJ's one click asks the same question again, without thinking
        return _ask_without_thinking(conn, log, m, actor)
    if d["kind"] in ("gmail_send", "gmail_actions", "mail_rescue"):
        return _confirm_gmail(conn, log, m, actor, gmail, mutations_enabled)
    if d["kind"] == "mail_rule":
        return _confirm_mail_rule(conn, log, m, actor)
    if d["kind"] == "calendar_op":
        return _confirm_calendar(conn, log, m, actor, calendar, calendar_mutations_enabled)
    if d["kind"] == "web_query":
        return _confirm_web_query(conn, log, m, actor)
    return _confirm_configuration(conn,log,ah,m,actor)


def _confirm_web_query(conn, log, reply_row, actor):
    """D100: CJ approved one exact search query the model composed. A new waiting "/websearch <query>"
    message carries a single-use approval for that text; it is AI-authored (no CJ mark), so taint and
    BLOCK are checked again now (the shared guard, contacts included) and again at send time. Clear
    drops both the card and the approval."""
    from . import research_desk
    query = reply_row["draft"].get("query")
    conn.execute("BEGIN IMMEDIATE")
    try:
        current = conn.execute(_QUESTION + " WHERE id = ?", (reply_row["id"],)).fetchone()
        if current is None or _question(current) != reply_row or not isinstance(query, str):
            raise ChatRefused("no_draft")
        try:
            research_desk.guard(conn, query, origin="ai_chat", approved=query)
        except research_desk.ResearchUnavailable as ex:
            if ex.code == "private_text_in_conversation":
                raise ChatRefused("private_text_in_conversation", "Mail or calendar text is now in this "
                                  "conversation, so web search is off. Clear the chat first.") from ex
            if ex.code == "private_query":
                raise ChatRefused("private_query", "This query holds a private detail and cannot be sent.") from ex
            raise ChatRefused("no_draft") from ex
        if not conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ? AND draft_state = 'waiting'",
                            (reply_row["id"],)).rowcount:
            raise ChatRefused("no_draft")
        new = conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES (?, 'user', ?, 'pending')",
                           (_now(), "/websearch " + query)).lastrowid
        _put(conn, _web_ok_key(_current_qid(conn, new)), query)
        log.write("setting", "jarvis", actor, code="chat_web_query_confirmed", count=new)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return new


def _confirm_calendar(conn, log, m, actor, calendar, mutations_enabled):
    """Execute one previewed Calendar operation after CJ's click. Expiry, digest, account and the
    event's unchanged state are revalidated by the trusted path; the card is revalidated by its
    question's identity first (A109E)."""
    current = conn.execute(_QUESTION + " WHERE id = ?", (m["id"],)).fetchone()
    if current is None or _question(current) != m:
        raise ChatRefused("no_draft")
    if calendar is None:
        raise ChatRefused("calendar_unwired")
    if not mutations_enabled:
        raise ChatRefused("calendar_mutations_disabled")
    from . import chat_calendar
    from .calendar_connector import CalendarRefused
    from .google_calendar import CalendarUnavailable
    try:
        outcome = chat_calendar.confirm(conn, calendar, m["draft"], approver=actor)
    except (CalendarUnavailable, CalendarRefused, ValueError) as ex:
        raise ChatRefused("calendar_refused", str(ex)[:300]) from None
    conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ? AND draft_state = 'waiting'", (m["id"],))
    log.write("setting", "jarvis", actor, code="chat_calendar_confirmed", detail="action=%s" % m["draft"].get("action"),
              count=m["id"])
    return outcome


def _confirm_mail_rule(conn, log, m, actor):
    """D159: CJ's click saves the structured rule he was shown (same digest), once. Nothing else changes."""
    from . import chat_web, mail_rules
    current = conn.execute(_QUESTION + " WHERE id = ?", (m["id"],)).fetchone()
    if current is None or _question(current) != m:
        raise ChatRefused("no_draft")
    d = m["draft"]
    try:
        saved = mail_rules.confirm(conn, log, d.get("proposal_id"), d.get("digest"), actor,
                                   mail_tainted=chat_web.taint(conn)["mail"])  # v1.1.39 audit r1: checked again at the click
    except mail_rules.RuleRefused as ex:
        raise ChatRefused("mail_rule_refused", str(ex)[:300]) from None
    conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ? AND draft_state = 'waiting'", (m["id"],))
    return saved


def _confirm_gmail(conn, log, m, actor, gmail, mutations_enabled):
    """Execute one previewed Gmail send or action batch after CJ's click. The preview identity,
    digest, expiry and account are revalidated by the trusted boundary; the journal there makes
    execution once-only. A109E: the card is revalidated by its question's identity first."""
    current = conn.execute(_QUESTION + " WHERE id = ?", (m["id"],)).fetchone()
    if current is None or _question(current) != m:
        raise ChatRefused("no_draft")
    if gmail is None:
        raise ChatRefused("gmail_unwired")
    d = m["draft"]
    # v1.1.20 (D99 row 7): the permanent off switch on CJ's own click is gone for action batches
    # (archive, labels, read state, Spam, Trash): the exact preview, its digest, expiry, account and
    # once-only journal are what protect them. Sending stays off until session 3 (D98): only the
    # isolated fake-provider tests pass mutations_enabled for a send.
    if d["kind"] == "gmail_send" and not mutations_enabled:
        raise ChatRefused("gmail_mutations_disabled")
    from .gmail_workflows import GmailUnavailable
    svc = None
    try:
        try:
            svc = gmail.service(d.get("account_id"))
            if d["kind"] == "mail_rescue":
                from . import mail_rescue
                outcome = mail_rescue.confirm(svc, d)
            elif d["kind"] == "gmail_send":
                outcome = svc.confirm_send(d["account"], d["preview_id"], d["digest"],
                                           approval=permissions.Approval("send", actor, d["preview_id"], d["digest"]))
            else:
                outcome = svc.confirm_actions(d["account"], d["proposal_id"], d["digest"], d["ordered_ids"])
        except (GmailUnavailable, ValueError) as ex:  # mail_rescue.RescueRefused is a ValueError
            raise ChatRefused("gmail_refused", str(ex)[:300]) from None
        except KeyError:
            raise ChatRefused("no_draft") from None
    finally:
        if svc is not None:
            svc.close()
    conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ? AND draft_state = 'waiting'", (m["id"],))
    log.write("setting", "jarvis", actor, code="chat_gmail_confirmed", detail="kind=%s" % d["kind"], count=m["id"])
    return outcome


@agents.atomic
def _confirm_configuration(conn,log,ah,m,actor):
    message_id=m['id']
    current=conn.execute(_QUESTION+' WHERE id=?',(message_id,)).fetchone()
    if current is None or _question(current)!=m:raise ChatRefused('no_draft')
    d=m['draft']
    from . import chat_web
    why_not = _draft_refusal(conn, d)  # v1.1.39 audit r2: checked again at the click
    if why_not:
        raise ChatRefused("draft_refused", why_not.strip("()"))
    if d["kind"] == "agent":
        agents.create(conn, log, ah, d["spec"], actor)
        grants.give(conn, log, d["spec"]["name"], "use_ai", {}, actor)
        for g in d.get("grants") or []:  # v1.1.20 row 28: the tools CJ saw on this card, checked again here
            grants.give(conn, log, d["spec"]["name"], g["tool"], g["scope"], actor,
                        per_hour=g.get("per_hour"), per_day=g.get("per_day"))
        made = d["spec"]["name"]
    elif d['kind']=='task':
        if isinstance(d.get("research"), str):  # D159: only _research_send writes this key (parse_draft never does)
            from . import cited_research, research_desk
            try:  # start() checks actor, question, agent, grants and one-at-a-time again, as for Research Desk
                made = cited_research.start(conn, log, ah, d["research"], "quick", actor)
            except research_desk.ResearchUnavailable as ex:
                raise ChatRefused("research_refused", str(ex)[:300]) from ex
        else:
            made = agents.task_create(conn, log, d["agent"], d["text"], "chat", actor)
        from . import chat_report  # D156 (B2): the link is part of this one transaction, so a task never lacks its report
        chat_report.link_task(conn, made, m, memory=d.get("memory") is True or (
            "research" not in d and chat_web.memory_marked(conn)))
    else:raise ChatRefused('no_draft')
    conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ?", (message_id,))
    log.write("setting", "jarvis", actor, code="chat_draft_confirmed", detail="kind=%s" % d["kind"], count=message_id)
    return made


# ---------------------------------------------------------------- v1.1.42 (D167 / D169): no second card
NO_CARD_ACTOR = "cj_gui"  # the actor CJ's chat messages arrive as (runtime.chat_action, PC and phone alike)
NO_CARD_ORIGINS = ("pc", "phone_verified")
DONE = {"agent": "Done. The agent %s was made.",
        "mail_rule": "Done. Saved as rule %s. No mail was changed."}
UNDO_NOTE = " You can undo it below."
UNDONE = {"agent": "Undone: the agent %s was archived.",
          "mail_rule": "Undone: rule %s was removed. Only the rule: mail it already moved stays where it is. To put that "
                       "mail back, use Undo in Gmail Review."}


def no_card_refusal(conn, reply):
    """Why `reply` (a stored reply row, as _row gives it) keeps its card, or None when CJ's switch lets it be made at once.
    Fails closed: any doubt keeps the card. The conversation is judged whole (every row since the last Clear)."""
    from . import chat_web, freedoms
    if not freedoms.enabled(conn, "chat_no_card"):
        return "switch_off"
    d = reply.get("draft")
    if reply.get("role") != "jarvis" or reply.get("draft_state") != "waiting" or not isinstance(d, dict):
        return "no_card_here"
    kind = d.get("kind")
    if kind == "agent":
        fixed = _fixed_grants()
        gs = d.get("grants") or []
        if not isinstance(gs, list) or not all(isinstance(g, dict) and set(g) == {"tool", "scope"} and isinstance(g["tool"], str)
                                               and (g["tool"], json.dumps(g["scope"], sort_keys=True)) in fixed for g in gs):
            return "grants"  # only Jarvis's fixed propose_setup tools (plus AI use); any other grant asks CJ
        if d.get("typed") is not True and conn.execute(
                "SELECT 1 FROM agent_lifecycle WHERE state = 'active' AND created_by IS NOT NULL AND created_by NOT IN (%s) "
                "LIMIT 1" % ", ".join("?" * len(control.CJ_ACTORS)), control.CJ_ACTORS).fetchone():
            return "agent_made_agents"  # plan audit r2 M3: an agent-written purpose may be in the facts the model saw
    elif kind == "task":
        return "task_kind"  # plan audit (M1): a task, /research included, always keeps its card
    elif kind == "mail_rule":
        if d.get("source") != "words":  # only CJ's own typed /rule sentence
            return "rule_source"
    else:
        return "kind"
    ask = conn.execute("SELECT role, origin FROM chat_message WHERE id = ?", (reply.get("reply_to"),)).fetchone() \
        if isinstance(reply.get("reply_to"), int) else None
    if ask is None or ask[0] != "user" or ask[1] not in NO_CARD_ORIGINS:
        return "origin"
    if conn.execute("SELECT 1 FROM chat_message WHERE role = 'user' AND (origin IS NULL OR origin NOT IN (?, ?)) LIMIT 1",
                    NO_CARD_ORIGINS).fetchone():
        return "conversation_origin"  # an unverified (or unknown) message is in the model's context
    t = chat_web.taint(conn)
    if t["mail"] or t["web"] or _state(conn, OUTSIDE_KEY) is not None:
        return "outside_text"
    if conn.execute("SELECT 1 FROM chat_task c JOIN chat_message m ON m.id = c.report_id LIMIT 1").fetchone():
        return "outside_text"  # a task's report (its result may quote what it read)
    if chat_web.memory_marked(conn):
        return "memory"
    return None


def _fixed_grants():
    """The only grants a cardless agent may get: AI use and agents.propose_setup's fixed outputs (mail read/propose,
    public research), cleaned exactly as _proposed cleans them. Anything else (a template's limits, label or spam ops)
    keeps the card."""
    out = {("use_ai", "{}")}
    for text in ("email", "research"):
        for g in agents.propose_setup({"purpose": text})["grants"]:
            out.add((g["tool"], json.dumps(grants.clean_scope(g["tool"], g["scope"]), sort_keys=True)))
    return out


@agents.atomic
def confirm_cardless(conn, log, ah, reply_id):
    """v1.1.42 (D169, plan audit r2): THE one cardless confirm. In one write transaction it re-reads the reply, re-checks
    every part C condition (no_card_refusal reads the switch, origins, taint, marks and grants directly), passes the same
    permission layer as a click, and makes the thing through the card's own code: an agent through _confirm_configuration
    (agent kind only), a typed rule through _confirm_mail_rule. Actor cj_gui; logged cardless=1 with the origin."""
    r = conn.execute(_QUESTION + " WHERE id = ?", (reply_id,)).fetchone()
    if r is None:
        return None
    reply = _question(r)
    why = no_card_refusal(conn, reply)
    if why is not None:
        if why != "switch_off":
            log.write("setting", "jarvis", "core", code="chat_no_card_kept", detail="why=" + why, count=reply_id)
        return None
    d = reply["draft"]
    origin = conn.execute("SELECT origin FROM chat_message WHERE id = ?", (reply["reply_to"],)).fetchone()[0]
    kind = {"agent": "create_agent", "mail_rule": "mail_rule"}[d["kind"]]
    allowed = permissions.check(conn, "chat_confirm", kind, actor=NO_CARD_ACTOR, log=log)
    if not allowed:
        raise ChatRefused(allowed.why)
    if d["kind"] == "agent":
        made = _confirm_configuration(conn, log, ah, reply, NO_CARD_ACTOR)
    else:
        made = _confirm_mail_rule(conn, log, reply, NO_CARD_ACTOR)
    ref = made.get("id") if d["kind"] == "mail_rule" and isinstance(made, dict) else made
    if d["kind"] == "mail_rule":
        text = "\n".join([DONE["mail_rule"] % ref] + [ln for ln in (d.get("lines") or [])[:2]]) + UNDO_NOTE
    else:
        text = ((reply["text"] or "").strip() + "\n\n" + DONE["agent"] % ref + " " +
                _tools_line(d.get("grants") or []).replace("When you confirm, it also gets", "It also has")
                + UNDO_NOTE).strip()
    marked = dict(d, no_card={"made": ref, "origin": origin, "undone": False})
    conn.execute("UPDATE chat_message SET text = ?, draft = ? WHERE id = ? AND draft_state = 'done'",
                 (text, json.dumps(marked), reply_id))
    log.write("setting", "jarvis", NO_CARD_ACTOR, code="chat_no_card", detail="cardless=1,kind=%s,origin=%s" % (d["kind"], origin),
              count=reply_id)
    return made


def no_card(conn, log, ah, reply_id):
    """v1.1.42 (D169): make what the waiting card on `reply_id` offers, at once, when CJ's chat_no_card switch and every
    condition of no_card_refusal allow it. Runs the card's own confirm() as the CJ actor his message came in as. Any
    refusal or error leaves the card waiting exactly as before. Returns what was made, or None."""
    try:
        return confirm_cardless(conn, log, ah, reply_id)
    except Exception as ex:  # a refused confirm (or any failure) rolls back: the card stays for CJ's click
        try:
            log.write("setting", "jarvis", "core", code="chat_no_card_kept", detail="why=" + type(ex).__name__,
                      count=reply_id)
        except Exception:
            pass
        return None


def no_card_after(conn, log, ah, ask_id):
    """For a card answered at send time (/rule, the agent setup questions, a template): the reply to `ask_id`."""
    if log is None or not isinstance(ask_id, int):
        return None
    r = conn.execute("SELECT id FROM chat_message WHERE role = 'jarvis' AND reply_to = ? AND draft_state = 'waiting' "
                     "ORDER BY id DESC LIMIT 1", (ask_id,)).fetchone()
    return no_card(conn, log, ah, r[0]) if r else None


def made_without_card(conn, ask_id):
    """True when the reply to `ask_id` was made at once (the page's send message says Done)."""
    r = conn.execute("SELECT draft FROM chat_message WHERE role = 'jarvis' AND reply_to = ? ORDER BY id DESC LIMIT 1",
                     (ask_id,)).fetchone() if isinstance(ask_id, int) else None
    try:
        return bool(r and r[0] and isinstance(json.loads(r[0]).get("no_card"), dict))
    except (ValueError, AttributeError):
        return False


@agents.atomic
def undo(conn, log, message_id, actor):
    """v1.1.42 (D169): CJ's Undo on a reply made without a card: the rule is removed or the agent archived. Once only. CJ actors and the phone (cj_phone) may: it only takes away. The target comes from the stored
    reply, never from the request."""
    from . import agent_management, mail_rules
    if actor not in control.CJ_ACTORS and actor != "cj_phone":
        raise ChatRefused("not_cj")
    r = conn.execute(_QUESTION + " WHERE id = ?", (message_id,)).fetchone() \
        if isinstance(message_id, int) and not isinstance(message_id, bool) else None
    m = _question(r) if r else None
    d = m["draft"] if m else None
    nc = d.get("no_card") if isinstance(d, dict) else None
    if m is None or m["role"] != "jarvis" or m["draft_state"] != "done" or not isinstance(nc, dict) or nc.get("undone") is not False:
        raise ChatRefused("no_undo")
    inner = actor if actor in control.CJ_ACTORS else NO_CARD_ACTOR  # the phone's Undo acts through the CJ actor it chats as
    ref = nc.get("made")
    try:
        if d["kind"] == "mail_rule":
            mail_rules.remove(conn, log, ref, inner)
        elif d["kind"] == "agent":
            agent_management.change_lifecycle(conn, log, ref, "archived", inner)
        else:
            raise ChatRefused("no_undo")
    except (mail_rules.RuleRefused, agents.AgentRefused) as ex:
        raise ChatRefused("undo_refused", {"mail_rule": "That rule is already gone.",
                                            "agent": "That agent can no longer be archived from here."}
                          .get(d["kind"], "")) from ex
    marked = dict(d, no_card=dict(nc, undone=True))
    note = UNDONE[d["kind"]] % ref
    conn.execute("UPDATE chat_message SET text = ?, draft = ? WHERE id = ?",
                 ((m["text"] or "").replace(UNDO_NOTE, "") + "\n\n" + note, json.dumps(marked), message_id))
    log.write("setting", "jarvis", actor, code="chat_no_card_undone", detail="kind=%s" % d["kind"], count=message_id)
    return note


def _ask_without_thinking(conn, log, reply_row, actor):
    """D50: a new waiting message with the original question's text, marked so its one call sends
    think false with the chat's answer budget. Logged; the card is marked done in the same commit.
    A109E: capture the card with its generation, then revalidate under the write lock before
    reading its question. Clear may reuse every field of both rows, but never their generation."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        current = conn.execute(_QUESTION + " WHERE id = ?", (reply_row["id"],)).fetchone()
        if current is None or _question(current) != reply_row:
            raise ChatRefused("no_draft")
        q = conn.execute("SELECT text FROM chat_message WHERE id = ? AND role = 'user'",
                         (reply_row["reply_to"],)).fetchone() if reply_row["reply_to"] else None
        if q is None:
            raise ChatRefused("no_draft")
        if not conn.execute("UPDATE chat_message SET draft_state = 'done' WHERE id = ? AND draft_state = 'waiting'",
                            (reply_row["id"],)).rowcount:
            raise ChatRefused("no_draft")
        new = conn.execute("INSERT INTO chat_message (ts, role, text, state) VALUES (?, 'user', ?, 'pending')",
                           (_now(), q[0])).lastrowid
        _put(conn, _no_think_key(_current_qid(conn, new)), "1")
        log.write("setting", "jarvis", actor, code="chat_answer_without_thinking", count=new)
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    return new


def dismiss(conn, log, message_id, actor):
    if actor not in control.CJ_ACTORS:
        raise ChatRefused("not_cj")
    n = conn.execute("UPDATE chat_message SET draft_state = 'dismissed' WHERE id = ? AND draft_state = 'waiting'",
                     (message_id,)).rowcount if isinstance(message_id, int) and not isinstance(message_id, bool) else 0
    if not n:
        raise ChatRefused("no_draft")
    log.write("setting", "jarvis", actor, code="chat_draft_dismissed", count=message_id)
    return message_id


# ---------------------------------------------------------------- the core's part
def setup(core):
    core.chat_worker = worker.Worker("chat", core.store.open)


def _answer_safely(core, conn, msg):
    """An answer that fails unexpectedly still gets a plain reply, so a message never waits forever.
    A109C: through _final(), so a question already answered never gets a second reply."""
    try:
        answer(core, conn, msg)
    except Exception as ex:
        log = actionlog.ActionLog(conn, core.tree.nodes())
        _final(conn, log, msg, FAILED, "refused")
        log.write("run", "jarvis", "core", code="chat_failed", detail=type(ex).__name__, count=msg["id"])


def apply(core):
    w = getattr(core, "chat_worker", None)
    if w is None or w.busy():
        return
    lost = w.take_error()
    if lost:
        core.log("run", "jarvis", "core", code="chat_worker_error", detail=lost[:120])
    r = core.conn.execute(_QUESTION + " WHERE role = 'user' AND state = 'pending' ORDER BY id LIMIT 1").fetchone()
    if r is None:
        return
    msg = _question(r)
    w.submit(lambda conn, m=msg: _answer_safely(core, conn, m))
