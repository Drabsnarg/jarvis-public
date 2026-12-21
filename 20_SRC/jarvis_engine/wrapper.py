"""The one provider-call wrapper (D3, D8, D10, D21 grant (c), D25): every model call goes through call().

Order of checks (design 2.3); every refusal writes call-log rows and no refusal reaches a provider:
1. labels: the purpose must be in config; the caller is derived, never passed;
2. the persistent pause switch;
3. the lane and the agent must be known (the agent's ancestry comes only from config);
4. the effective data class over lane, ancestry and carried context (O1); providers outside it are
   dropped in order and each drop is logged; none left -> refused_class, zero attempts;
5. for each remaining provider, ONE attempt, no retries anywhere: a disabled entry is skipped and
   not counted; the $0 spend policy is checked again; the key must be present (a key-store failure
   refuses every keyed provider for the rest of the call); the pause switch is read again and the
   caps are reserved in one atomic transaction (paused or a full cap stops the chain; audit S2-2);
   then the attempt. A failure moves on to the next provider. A pause never cancels an attempt
   already sent; it stops every attempt not yet reserved.
D38: the AI brain mode (brain.py) for the lane is applied after the class filter: off refuses the
call; a forced kind keeps only that kind (no fall back), and a forced call that fails raises one
WARN; "free" on a call free cloud may not serve is refused with its own reason. A local attempt
uses CJ's chosen installed model; Claude's provider cap is CJ's runtime one, else the config's.
While the offline-only profile is on (D33 part 2) every non-local provider is skipped as
refused_disabled before step 5's checks. A local provider (D34) runs only while CJ's local switch is
on, with no cap of any kind (its reservation checks the pause only); its attempts never count
against a cloud cap.
A109-01: a local attempt sends think false unless the call (an agent's own setting) or CJ's setting
for that model says think, and then the thinking budget is added to max_tokens as one combined
reply budget (D50: Ollama has one limit for both); it sends CJ's
"keep the model loaded" value; a call with on_chunk streams the answer (local only) and cancelled()
can stop it. An agent's call (routine=True) uses CJ's routine model. A cloud or Claude attempt never
gets more than 4096 tokens. An empty local answer fails with its own plain reason (empty_thinking,
thinking_no_answer or empty_reply); the call log records it as bad_response (a cancel as abandoned), since its outcome
list is fixed. The thinking text comes back only when CJ keeps it, and is never logged.
Keys are read only here, used for one attempt and dropped. Nothing logged or returned ever holds a
key, a prompt or a provider's error text: only ids, categories and numbers.
"""
import contextlib
import contextvars
import logging
import time
import uuid
from dataclasses import dataclass, field

from . import brain, caps, config, lanes, providers, stopwatch, subscription_lanes, trace
from .db import OUTCOMES
from .keystore import KeyStoreUnavailable
from .openai_compat import LOGGED_AS, AttemptRequest, ProviderError

log = logging.getLogger("jarvis_engine")
AGENT_LANES = ("agents", "agents_public")  # D94: the lanes CJ capped for Claude agent work
# v1.1.22 item 4 (D117): a call that finds the local model busy WAITS for it (no instant "busy" failure), up to
# a hard limit, checking cancel every poll. CJ's chat jumps the queue: agents' local calls yield while a chat
# question waits (caps.reserve). One local call at a time, as before.
LOCAL_QUEUE_WAIT_S = {"chat": 180.0, "agents": 300.0}
QUEUE_POLL_S = 0.2


@dataclass(frozen=True)
class CallResult:
    ok: bool
    text: str | None = field(repr=False)
    provider: str | None
    model: str | None
    reason: str
    attempts: int
    call_id: str
    thinking: str | None = field(default=None, repr=False)  # A109-01: only when CJ keeps it
    cut_off: bool = False  # D50: the answer stopped at its (combined) reply budget
    used_thinking: bool = False  # D50: the model thought before answering
    tool_call: tuple | None = field(default=None, repr=False)  # v1.1.20: a native tool call (name, args)

    def __repr__(self):  # the reply text is left out on purpose
        return ("CallResult(ok=%r, provider=%r, model=%r, reason=%r, attempts=%d, call_id=%r)"
                % (self.ok, self.provider, self.model, self.reason, self.attempts, self.call_id))


class Engine:
    """Everything a call needs: config, the guarded store, the pause switch, the key store and the
    provider adapters. Tests build one from fakes and a temp data root.

    Without `adapters`, both `transport` and `runner` must be given explicitly (audit S2-5);
    omitting either raises InjectionRequired. The real ones are wired only by
    jarvis_engine/production.py."""

    def __init__(self, cfg, store, pause_switch, keystore, adapters=None, transport=None, runner=None, environ=None,
                 local_transport=None, runtime=None):
        self.cfg = cfg
        self.store = store
        self.pause = pause_switch
        self.keystore = keystore
        self.providers = adapters if adapters is not None else providers.build_all(cfg, transport, runner, environ,
                                                                                   local_transport)
        # CJ's runtime provider registry (brain_providers.candidates), joined into a call's chain
        # when the caller names a role; None (tests, the demo) leaves the static chain alone.
        self.runtime = runtime

    def recover(self):
        """At startup: in-flight rows older than the longest timeout become abandoned (still counted)."""
        longest = max([p.timeout_s for p in self.cfg.providers.values()] or [60.0])
        with self.store.connect() as conn:
            return caps.recover(conn, older_than_s=longest + 60)


def demoted(provider_id):
    """D10 demotion: thresholds are not set yet (open question 6.10), so nothing is demoted."""
    return False


def call(lane, prompt, *, agent, purpose, engine, context=(), system=None, max_tokens=1024, mode=None,
         temperature=None, think=None, think_budget=None, routine=False, on_chunk=None, cancelled=None, role=None,
         tools=None, origin=None, mail_tainted=None, native_plan=False, reasoning=None, private_route=None,
         public_web=None, private_memory=False):
    """Ask a model for `prompt` on `lane` as `agent`. Returns a CallResult; never raises for a refusal.
    `mode` (D44: a user agent's own model choice) forces one brain mode for this call only; the
    global or lane brain Off still refuses it. `temperature` (D48, 0-1) goes to the local and the
    free-cloud services; the Claude command line has no such setting and ignores it.
    A109-01 (local attempts only): `think` True/False overrides CJ's per-model setting (None follows
    it), `think_budget` overrides CJ's thinking budget, `routine` picks CJ's routine model,
    `on_chunk(text so far)` streams the answer and `cancelled()` -> True stops the stream.
    `role` (AI Brains & Providers): the brain role this call serves; CJ's role chain (runtime
    providers, primary first) then joins the lane's chain, under the same pause, class, mode,
    spend and cap rules, with each runtime provider's own daily budget.
    `tools` (v1.1.20): native tool definitions offered to adapters that support them; the reply's
    `tool_call` then carries the model's call. Adapters without tool support ignore them.
    `origin` and `mail_tainted` (v1.1.23, D121): who wrote the prompt (query_privacy.ORIGINS) and whether mail
    text is in it. A subscription CLI lane (claude, codex) serves a call only with mail_tainted=False and a
    known origin (subscription_lanes.admit); every other provider ignores both.
    `native_plan` (v1.1.25 item 2): the planner's planning call; the local adapter may turn native tool calls into
    the PLAN line text (the planner still validates it with parse_plan). Local attempts only.
    `private_route` (v1.1.29 r3, D143): a PRIVATE research call (set only by cited_research.guard, never by model
    text): the ordered provider ids it may use. Only lane-chain providers that lanes.private_research_ok accepts are
    tried, in that order (Claude subscription, Groq, local); CJ's runtime role chain is skipped; mail text or an
    accidental secret keeps the call on the local model; the Claude lane admits the private text (its other checks
    stay). Every other rule (class, brain mode, pause, spend, key, caps) still applies to each.
    `public_web` (v1.1.35, D152 item 2; fix round 1): a one-call token cited_research registered for the excerpt entries
    of this PUBLIC run's own fetched pages; forwarded only when the caller is PUBLIC_WEB_CALLER; the subscription lanes'
    privacy tiers then read the prompt without them (subscription_lanes.admit_detail). Every provider row a call skips records its route-reason code (trace).
    `private_memory` (v1.1.38, D154 / D155): the prompt carries CJ's approved memory facts (set only by code that read them
    from memory_facts, never by model text). Only lanes.memory_ok providers (the Claude subscription lane, local) may serve
    it; every other provider is skipped with the route reason memory_not_allowed, a private research route is intersected
    with it, and Codex refuses it at admission."""
    caller = trace.derive_caller(depth=2)
    call_id = uuid.uuid4().hex
    cfg = engine.cfg
    local_opts = {"think": think, "think_budget": think_budget, "routine": routine, "on_chunk": on_chunk,
                  "cancelled": cancelled, "native_plan": bool(native_plan), "reasoning": reasoning}
    tools = tuple(tools) if tools else None
    with engine.store.connect() as conn:
        return _call(conn, cfg, engine, call_id, caller, lane, prompt, agent, purpose, context, system, max_tokens, mode,
                     temperature, local_opts, role=role, tools=tools, origin=origin, mail_tainted=mail_tainted,
                     private_route=private_route, public_web=public_web, private_memory=bool(private_memory))


# v1.1.35 fix round 1 (AUDIT_20261202_v1135_r1 HIGH): the one code path whose public_web token is forwarded to admission
# (read from the calling frame by trace.derive_caller, never passed in); any other caller's token is dropped.
PUBLIC_WEB_CALLER = "jarvis_engine.cited_research.ask"


def pid_in(route, prov):
    """True when the provider is one the private route names (v1.1.35: which route-reason code its skip gets)."""
    return isinstance(route, (tuple, list)) and prov.cfg.id in route


def _result(call_id, reason, attempts=0, ok=False, text=None, provider=None, model=None, thinking=None, cut_off=False,
            used_thinking=False, tool_call=None):
    return CallResult(ok=ok, text=text, provider=provider, model=model, reason=reason, attempts=attempts, call_id=call_id,
                      thinking=thinking, cut_off=cut_off, used_thinking=used_thinking, tool_call=tool_call)


def _local_request(conn, opts, model):
    """A109-01: the local-only parts of one attempt, from the call's own choices and CJ's settings."""
    from .ollama import KEEP_ALIVE
    think = brain.thinks(conn, model) if opts.get("think") is None else bool(opts["think"])
    budget = opts.get("think_budget")
    if not isinstance(budget, int) or isinstance(budget, bool) or budget <= 0:
        budget = brain.think_budget(conn)
    return {"think": think, "think_budget": budget if think else 0, "keep_alive": KEEP_ALIVE[brain.keep_alive(conn)],
            "keep_thinking": brain.keep_thinking(conn), "on_chunk": opts.get("on_chunk"),
            "cancelled": opts.get("cancelled"), "native_plan": bool(opts.get("native_plan")),
            "reasoning": opts.get("reasoning")}  # v1.1.27 (D132): a reasoning level for models that always reason


def _call(conn, cfg, engine, call_id, caller, lane, prompt, agent, purpose, context, system, max_tokens, mode=None,
          temperature=None, local_opts=None, role=None, tools=None, origin=None, mail_tainted=None, private_route=None,
          public_web=None, private_memory=False):
    local_opts = local_opts or {}
    purpose_l = trace.purpose_label(cfg, purpose)
    lane_l, agent_l = trace.id_label(lane, cfg.lanes), trace.id_label(agent, cfg.agents)
    early = trace.base_row(call_id, agent_l, [], lane_l, "sensitive", purpose_l, caller, None)

    def refuse_early(outcome):
        trace.write_refusal(conn, early, outcome, reason={"refused_paused": "paused"}.get(outcome, "config"))
        log.info("call %s refused before any provider: %s", call_id, outcome)
        return _result(call_id, outcome)

    if purpose_l == trace.INVALID or caller == trace.INVALID:
        return refuse_early("refused_config")
    if engine.pause.paused():
        return refuse_early("refused_paused")
    if lane_l == trace.UNKNOWN or agent_l == trace.UNKNOWN or not cfg.lanes[lane].enabled:
        return refuse_early("refused_config")
    if not isinstance(prompt, str) or not prompt:
        return refuse_early("refused_config")
    if mode is not None and mode not in brain.MODES:
        return refuse_early("refused_config")
    t_call = time.monotonic()
    user_chunk = local_opts.get("on_chunk")
    if lane == "chat" and callable(user_chunk):  # v1.1.22 item 4: the stopwatch's chat first-token time
        first = []

        def timed_chunk(text):
            if not first:
                first.append(1)
                stopwatch.note(conn, "chat_first_token_ms", (time.monotonic() - t_call) * 1000)
            return user_chunk(text)
        local_opts = dict(local_opts, on_chunk=timed_chunk)

    cls, chain = lanes.effective_class(cfg, lane, agent, context)
    base = trace.base_row(call_id, agent, chain[1:], lane, cls, purpose_l, caller, prompt)

    def skip(outcome, prov, reason):
        """v1.1.35 (D152 item 2): every skipped provider row carries its fixed route-reason code (never prompt text)."""
        trace.write_refusal(conn, base, outcome, provider=prov.cfg if hasattr(prov, "cfg") else prov, reason=reason)
        log.info("call %s: %s skipped (%s, %s)", call_id, prov.id, outcome, reason)

    candidates = []
    for pid in cfg.lanes[lane].chain:
        prov = engine.providers.get(pid)
        if prov is None:
            skip("refused_config", cfg.providers[pid], "provider_missing")
        elif not lanes.allowed(prov.cfg.kind, cls):
            skip("refused_class", prov, "data_class")
        else:
            candidates.append(prov)
    if private_route is not None:
        # v1.1.29 r3 (D143): a private research call may use only the D143 providers of this lane's chain, in the
        # route's order (Claude subscription, Groq, local); CJ's runtime role chain never serves it. An accidental
        # secret keeps it on this PC. v1.1.31 (D142 built): mail text (or unknown taint) may reach only the Claude
        # subscription lane or local, never Groq (lanes.mail_ok); the Claude lane still refuses unknown taint (admit).
        from . import secretscan
        local_only = bool(secretscan.find(prompt) or secretscan.find(system or ""))
        mail = mail_tainted is not False
        picked = []
        for pid in private_route if isinstance(private_route, (tuple, list)) else ():
            prov = next((p for p in candidates if p.cfg.id == pid), None)
            if (prov is not None and prov not in picked and lanes.private_research_ok(prov.cfg)
                    and (not local_only or prov.cfg.kind == "local") and (not mail or lanes.mail_ok(prov.cfg))
                    and (not private_memory or lanes.memory_ok(prov.cfg))):
                picked.append(prov)
        for prov in candidates:
            if prov not in picked:
                skip("refused_class", prov, "secret_local" if local_only and prov.cfg.kind != "local" and
                     pid_in(private_route, prov) else "mail_not_allowed" if mail and not lanes.mail_ok(prov.cfg)
                     and pid_in(private_route, prov) else "memory_not_allowed" if private_memory and not
                     lanes.memory_ok(prov.cfg) and pid_in(private_route, prov) else "private_route")
        candidates, role = picked, None
    if role is not None and getattr(engine, "runtime", None) is not None:
        # CJ's role chain goes first (primary, then fallbacks); the lane's static chain stays as
        # the final fallback. brain_providers already filtered by permission, budget and cooldown;
        # the brain mode, pause, spend, key and reservation checks below still apply to each.
        merged = []
        for item in engine.runtime(conn, role, cls) or []:
            tag = item[0]
            if tag == "builtin":
                prov = engine.providers.get(item[1])
                if prov is not None and lanes.allowed(prov.cfg.kind, cls):
                    merged.append(prov)
            elif tag == "runtime":
                merged.append(item[2])
        seen, ordered = set(), []
        for prov in merged + candidates:
            if prov.cfg.id not in seen:
                seen.add(prov.cfg.id)
                ordered.append(prov)
        candidates = ordered
    if mail_tainted is True:
        # v1.1.31 (D142 built; D144 / D145): mail text reaches ONLY the built-in Claude subscription lane or a local
        # model, on every lane and for every caller (the role chain included); Codex, Groq, Cerebras, OpenRouter and
        # every runtime provider are skipped before any attempt. Unknown taint (None) keeps D121: the subscription
        # lanes refuse it in admit; no other rule changes for it.
        for prov in candidates:
            if not lanes.mail_ok(prov.cfg):
                skip("refused_class", prov, "mail_not_allowed")
        candidates = [p for p in candidates if lanes.mail_ok(p.cfg)]
    if private_memory:
        # v1.1.38 (D154 / D155): CJ's memory facts reach ONLY the Claude subscription lane or a local model, on every lane and
        # for every caller (the role chain included); every other provider is skipped before any attempt.
        for prov in candidates:
            if not lanes.memory_ok(prov.cfg):
                skip("refused_class", prov, "memory_not_allowed")
        candidates = [p for p in candidates if lanes.memory_ok(p.cfg)]
    bmode = brain.mode(conn, lane)
    if mode is not None and bmode != "off":  # D44: the caller's own choice, never past an Off
        bmode = mode
    kept, brain_refusal = brain.apply(bmode, candidates, cls, lanes.allowed)
    if brain_refusal is not None:
        for prov in candidates:
            skip("refused_disabled" if brain_refusal == "refused_brain_off" else "refused_class", prov,
                 "brain_off" if brain_refusal == "refused_brain_off" else "brain_mode")
        log.info("call %s refused by the AI brain setting (%s): %s", call_id, bmode, brain_refusal)
        return _result(call_id, brain_refusal)
    for prov in candidates:
        if prov not in kept:
            skip("refused_disabled", prov, "brain_mode")  # D38: a forced kind never falls back to another kind
    candidates = kept
    if not candidates:
        log.info("call %s refused: no provider may serve a %s call", call_id, cls)
        return _forced_failed(conn, cfg, bmode, _result(call_id, "refused_class"))

    attempts, last, keystore_down, plain = 0, "refused_class", False, None
    sub_seen = False  # v1.1.23 (D121): once a subscription lane was considered, no paid API is a fallback
    from . import local, profiles
    offline = profiles.offline(conn)  # D33 part 2: offline-only lets only a local model run
    local_on = local.on(conn)  # D34: the local lane's only control is CJ's switch
    for prov in candidates:
        pcfg = prov.cfg
        sub, sub_exe = subscription_lanes.is_lane(pcfg), None
        if sub_seen and not sub and (getattr(pcfg, "runtime", False) or pcfg.kind == "paid_cloud"):
            skip("refused_spend", prov, "no_paid_fallback")  # D121: a refused, capped or failed subscription lane never falls to an API key
            last = "refused_spend"
            continue
        sub_seen = sub_seen or sub
        if not pcfg.enabled or (offline and pcfg.kind != "local") or (pcfg.kind == "local" and not local_on):
            skip("refused_disabled", prov, "provider_off" if not pcfg.enabled else "offline_only"
                 if offline and pcfg.kind != "local" else "local_off")
            last = "refused_disabled"
            continue
        if config.spend_problem(pcfg, cfg.spend_max_usd):
            skip("refused_spend", prov, "spend_limit")
            last = "refused_spend"
            continue
        if sub and subscription_lanes.cap(conn, pcfg.id) <= 0:
            # D121: a cap of 0 (the default) means the lane is OFF, not "used up" (Full run 2026-11-18: chat said
            # "daily limit is used up" with local AI off)
            skip("refused_disabled", prov, "lane_off")
            last = "refused_disabled"
            continue
        if sub:  # D121: the central permission check, mail taint and query privacy by origin, before anything
            why, code = subscription_lanes.admit_detail(conn, pcfg.id, prompt, system, origin, mail_tainted,
                                                        private_research=private_route is not None,
                                                        memory=private_memory,
                                                        public_web=None if private_route is not None or
                                                        caller != PUBLIC_WEB_CALLER else public_web)
            if why:
                skip(subscription_lanes.LOGGED[why], prov, code)
                last = why
                continue
            sub_exe = subscription_lanes.exe(conn, pcfg.id, pcfg.executable)
        key = None
        if pcfg.needs_key:
            if not keystore_down:
                try:
                    key = engine.keystore.read(pcfg.id) if engine.keystore.present(pcfg.id) else None
                except KeyStoreUnavailable:
                    keystore_down = True
                    key = None
                except Exception:
                    keystore_down = True  # any other key-store failure: fail closed for the whole call
                    key = None
            if not key:
                skip("refused_no_key", prov, "no_key")
                last = "refused_no_key"
                continue
        num_ctx = None
        if pcfg.kind == "local":  # D38; A109-01: an agent's call uses CJ's routine model when one is set
            model = ((brain.routine_model(conn) if local_opts.get("routine") else None) or brain.local_model(conn)
                     or pcfg.model)
            # v1.1.23 item 3 (D122): a listed model whose digest changed, or a missing one, falls back to qwen3:8b;
            # the model's measured context (100% on the GPU) is sent with it
            from . import local_models
            model = local_models.effective(conn, model, brain.installed(conn))
            num_ctx = local_models.context(conn, model)
        else:
            model = pcfg.model
        row = dict(base, attempt_no=attempts + 1, ts_start=caps.utc_now(), provider=pcfg.id,
                   provider_kind=pcfg.kind, model=model)
        # D34: a local attempt has no cap of any kind (CJ's choice); the pause is still checked
        if getattr(pcfg, "runtime", False):
            # A runtime provider's only cap is its own daily budget, reserved atomically here.
            limits = [("provider", pcfg.id, pcfg.cap_per_day)]
            if lane in AGENT_LANES:  # D94: CJ's daily call cap for agent work also binds runtime providers
                limits.append(("lane", lane, caps.lane_cap(conn, lane, cfg.lanes[lane].cap_per_day)))  # v1.1.22: runtime
        else:
            limits = [] if pcfg.kind == "local" else caps.limits_for(cfg, chain, lane, pcfg.id)
            limits = [(s_, n_, caps.lane_cap(conn, n_, c_) if s_ == "lane" else c_) for s_, n_, c_ in limits]
            if sub:  # D121: a subscription lane's only cap is CJ's runtime one (default 0 = off)
                limits = [("provider", pcfg.id, subscription_lanes.cap(conn, pcfg.id))]
        yield_chat = lane in AGENT_LANES  # v1.1.22 item 4: agent work gives the local model to CJ's chat first
        q0 = time.monotonic()
        row_id, full = caps.reserve(conn, row, limits, yield_to_chat=yield_chat)
        while row_id is None and full[0] == "local_busy":
            stop = local_opts.get("cancelled")
            if callable(stop) and stop():
                return _result(call_id, "cancelled", attempts)
            if time.monotonic() - q0 >= LOCAL_QUEUE_WAIT_S["chat" if lane == "chat" else "agents"]:
                break  # the hard limit: the caller hears "local_busy", as before v1.1.22
            time.sleep(QUEUE_POLL_S)
            row_id, full = caps.reserve(conn, row, limits, yield_to_chat=yield_chat)
        waited_ms = (time.monotonic() - q0) * 1000
        if pcfg.kind == "local" and (lane == "chat" or lane in AGENT_LANES):
            stopwatch.note(conn, "chat_queue_wait_ms" if lane == "chat" else "agent_queue_wait_ms", waited_ms)
        if row_id is not None:  # v1.1.28 (D137) every local call's own wait; v1.1.31 (D144): every attempt, cloud too
            try:
                caps.note_queue_wait(conn, row_id, waited_ms)
            except Exception:
                log.warning("call %s: the queue wait could not be written", call_id)
        if row_id is None and full[0] == "provider" and getattr(pcfg, "runtime", False):
            key = None  # a runtime provider's exhausted budget falls through to the next in line
            skip("refused_cap", prov, "provider_cap")
            last = "refused_cap"
            continue
        if row_id is None and full[0]=='local_busy':
            skip('refused_config',prov,'local_busy')  # preserve stored outcome categories; plain reason stays local_busy
            return _result(call_id,'local_busy',attempts)
        if row_id is None and full[0] == "pause":
            key = None
            skip("refused_paused", prov, "paused")
            log.info("call %s refused at admission: engine %s, %d attempt(s) made before", call_id, full[1], attempts)
            return _result(call_id, "refused_paused", attempts)
        if row_id is None and sub:  # D121: a full (or 0) lane cap falls back along the chain
            skip("refused_cap", prov, "lane_cap")
            last = "refused_cap"
            continue
        if row_id is None and ((bmode == "auto" and cls == "sensitive") or bmode == "claude_first")                 and pcfg.kind != "local":
            # D106 (CJ): in auto mode a capped cloud provider does not halt sensitive work; the chain
            # goes on (to local, which no cap binds, D34). Forced modes still stop here (D38). v1.1.31 (D144):
            # claude_first falls back on a cap like this for every class (Claude, then Groq, then local).
            key = None
            skip("refused_cap", prov, "cap_full")
            last = "refused_cap"
            log.info("call %s: cap reached (%s %s), next in line", call_id, full[0], full[1])
            continue
        if row_id is None:
            key = None
            skip("refused_cap", prov, "cap_full")
            log.info("call %s: cap reached (%s %s)", call_id, full[0], full[1])
            return _forced_failed(conn, cfg, bmode, _result(call_id, "refused_cap", attempts))
        attempts += 1
        started = time.monotonic()
        try:
            if pcfg.kind == "local":
                req = AttemptRequest(prompt, system, max_tokens, pcfg.timeout_s, model, temperature=temperature,
                                     tools=tools, num_ctx=num_ctx, **_local_request(conn, local_opts, model))
            else:  # A109-01: the cloud and Claude ceilings are unchanged
                ceiling = min(max_tokens, brain.CLOUD_MAX_TOKENS)
                if getattr(pcfg, "runtime", False):
                    ceiling = min(ceiling, pcfg.max_tokens)  # CJ's own output ceiling for this provider
                req = AttemptRequest(prompt, system, ceiling, pcfg.timeout_s, None,
                                     temperature=temperature, tools=tools,
                                     cancelled=local_opts.get("cancelled") if sub else None, executable=sub_exe)
            reply = prov.attempt(req, key)
        except ProviderError as ex:
            outcome = LOGGED_AS.get(ex.category, ex.category)
            outcome = outcome if outcome in OUTCOMES else "bad_response"
            caps.finish(conn, row_id, outcome, http_status=ex.http_status,
                        latency_ms=int((time.monotonic() - started) * 1000), spawned=getattr(prov, "last_spawned", None))
            log.warning("call %s: %s attempt %d failed: %s", call_id, pcfg.id, attempts, ex.category)
            if getattr(pcfg, "runtime", False):
                try:  # repeated failures start the provider's short cooldown
                    from . import brain_providers
                    brain_providers.note_result(conn, pcfg.id, False, ex.category)
                except Exception:
                    log.warning("the provider health note could not be written")
            last = outcome
            if ex.category in LOGGED_AS:  # A109-01: kept, so the caller hears the plain reason
                plain = ex.category
            if ex.category == "cancelled":  # CJ stopped it: nothing else is tried
                return _result(call_id, "cancelled", attempts)
            continue
        except Exception:
            caps.finish(conn, row_id, "bad_response", latency_ms=int((time.monotonic() - started) * 1000),
                        spawned=getattr(prov, "last_spawned", None))
            log.warning("call %s: %s attempt %d failed: bad_response", call_id, pcfg.id, attempts)
            last = "bad_response"
            continue
        finally:
            key = None
        caps.finish(conn, row_id, "ok", latency_ms=int((time.monotonic() - started) * 1000), tokens_in=reply.tokens_in,
                    tokens_out=reply.tokens_out, cost_usd=reply.cost_usd, spawned=getattr(prov, "last_spawned", None))
        if getattr(pcfg, "runtime", False):
            try:
                from . import brain_providers
                brain_providers.note_result(conn, pcfg.id, True)
            except Exception:
                log.warning("the provider health note could not be written")
        if pcfg.kind == "local":
            stopwatch.note(conn, "model_busy_ms", (time.monotonic() - started) * 1000)  # v1.1.22 item 4
            try:
                brain.note_speed(conn, model, reply.stats)
            except Exception:
                log.warning("the local speed note could not be written")
        log.info("call %s: ok from %s after %d attempt(s)", call_id, pcfg.id, attempts)
        return _result(call_id, "ok", attempts, ok=True, text=reply.text, provider=pcfg.id, model=model,
                       thinking=getattr(reply, "thinking", None), cut_off=bool(getattr(reply, "cut_off", False)),
                       used_thinking=bool(getattr(reply, "used_thinking", False)),
                       tool_call=getattr(reply, "tool_call", None) if tools else None)
    return _forced_failed(conn, cfg, bmode, _result(call_id, plain or ("all_failed" if attempts else last), attempts))


_HELD = contextvars.ContextVar("jarvis_forced_alerts_held", default=None)


@contextlib.contextmanager
def defer_forced_alerts():
    """v1.1.29 (D140 fix B): inside one agent-task attempt (agent_work.run_task), a forced-brain failure is held here
    instead of raised: the task runner may retry the attempt, and only the task's final failure alerts
    (agent_work._final_alert). Every other caller (chat, the CLI, digests) is outside this and alerts at once.
    Yields the list of held `tried` texts (codes only, never prompt or provider text)."""
    held = []
    token = _HELD.set(held)
    try:
        yield held
    finally:
        _HELD.reset(token)


def _forced_failed(conn, cfg, bmode, result):
    """D38: a forced brain choice that did not answer shows its failure and raises one WARN (deduped
    like every alert); Auto never does (the chain's own refusals are normal). v1.1.29 (D140 fix B): inside an agent
    task's attempt the WARN is held for the task runner, which raises it only if the task finally fails."""
    if bmode in brain.FORCED_KIND and not result.ok:
        held = _HELD.get()
        if held is not None:
            held.append(brain.forced_failure_text(bmode, result.reason))
            log.info("call %s: forced brain failure held for the task runner (%s)", result.call_id, result.reason)
            return result
        try:
            from . import actionlog, alerts
            alerts.raise_alert(conn, actionlog.ActionLog(conn, ()), "jarvis", "brain_forced_failed", "warn",
                               tried=brain.forced_failure_text(bmode, result.reason),
                               dedupe_min=cfg.alerts.dedupe_min)
        except Exception:
            log.warning("the forced-brain alert could not be recorded")
    return result
