"""Lanes and data classes (D8, D21 inheritance, audit O1, D25 #3).

The effective data class of a call is the MOST restrictive of:
- the lane's class;
- the calling agent's class and EVERY ancestor's class, from the trusted tree in config (the caller
  names only itself; it never supplies its ancestors);
- the class of every Tagged item carried into the call (retrieval results, delegation payloads).
So a child can never widen what its parent may send out.

Which provider kinds a class may use:
- public: free_cloud and claude;
- sensitive (AITOOLS, work, memory, mail, and anything not marked public): local, claude and
  free cloud (D106, CJ 2026-11-14: "All sensitive data"; before D106 sensitive never reached free
  cloud). Local models count as PRIVATE (D34, which supersedes D16's block); they stay off until CJ
  switches the local lane on (local.py). paid_cloud stays refused for every class (D25 #4).
- private research (D143, research only, temporary): the Claude subscription lane, Groq and local, nothing else
  (private_research_ok / private_research_chain; enforced by wrapper.call's private_route).
"""
from dataclasses import dataclass
from urllib.parse import urlsplit

from . import config

ALLOWED_KINDS = {"public": frozenset({"free_cloud", "local", "claude", "codex"}),
                 "sensitive": frozenset({"free_cloud", "local", "claude", "codex"})}  # D106; codex v1.1.23 (D121)

# D143 (CJ, 2026-11-29; TEMPORARY "until I have better hardware for models"): private research content may go to the
# Claude subscription lane, the Groq lane (CJ's own free key) and the local model ONLY, in this order.
PRIVATE_RESEARCH_ORDER = ("claude", "free_cloud", "local")
GROQ_ID, GROQ_HOST = "groq", "api.groq.com"


def private_research_ok(pcfg):
    """D143: may this provider serve a PRIVATE research call? Only the built-in `claude -p` subscription lane, the
    built-in Groq provider (id groq, api.groq.com) and a local model. Never a runtime (API-key) provider, which may
    share the kind (the Anthropic API preset is kind "claude"), Codex, Cerebras, OpenRouter or any other."""
    if pcfg is None or getattr(pcfg, "runtime", False):
        return False
    kind = getattr(pcfg, "kind", None)
    if kind in ("claude", "local"):
        return True
    if kind == "free_cloud" and getattr(pcfg, "id", None) == GROQ_ID:
        try:
            return urlsplit(getattr(pcfg, "base_url", None) or "").hostname == GROQ_HOST
        except ValueError:
            return False
    return False


def mail_ok(pcfg):
    """v1.1.31 (D142 built, D144 / D145): may this provider take MAIL text? Only the built-in `claude -p` subscription
    lane and a local model. Never Codex, Groq, Cerebras, OpenRouter or any runtime (API-key) provider, even of kind
    claude (the Anthropic API preset). Unknown taint is not decided here (the subscription lanes refuse it)."""
    if pcfg is None or getattr(pcfg, "runtime", False):
        return False
    return getattr(pcfg, "kind", None) in ("claude", "local")


def memory_ok(pcfg):
    """v1.1.38 (D154 / D155, F2 memory): may this provider take CJ's private memory facts? The mail rule: only the built-in
    `claude -p` subscription lane and a local model; never Codex, Groq, Cerebras, OpenRouter or any runtime (API-key)
    provider, even of kind claude."""
    return mail_ok(pcfg)


def private_research_chain(cfg, local_only=False, mail=False):
    """D143: the provider ids a private research call may use, in order: Claude subscription, Groq, local.
    local_only: the local model(s) only. mail (v1.1.31, D142): a run holding mail text: Claude subscription or local."""
    order = {k: n for n, k in enumerate(PRIVATE_RESEARCH_ORDER)}
    ids = [pid for pid, p in cfg.providers.items() if private_research_ok(p) and (not local_only or p.kind == "local")
           and (not mail or mail_ok(p))]
    return tuple(sorted(ids, key=lambda pid: order[cfg.providers[pid].kind]))


class UnknownAgent(LookupError):
    pass


class UnknownLane(LookupError):
    pass


@dataclass(frozen=True)
class Tagged:
    """Text that came from somewhere (a retrieval result or a delegation payload), with its class.
    An unknown class is treated as sensitive (fail closed)."""
    text: str
    data_class: str = "sensitive"

    def __post_init__(self):
        if self.data_class not in config.DATA_CLASSES:
            object.__setattr__(self, "data_class", "sensitive")


def most_restrictive(*classes):
    """The most restrictive of the given classes; anything unknown counts as sensitive."""
    rank = 0
    for c in classes:
        rank = max(rank, config.CLASS_RANK.get(c, config.CLASS_RANK["sensitive"]))
    return config.DATA_CLASSES[rank]


def ancestry(cfg, agent_id):
    """[agent, parent, ..., root] from the trusted tree. Raises UnknownAgent."""
    if agent_id not in cfg.agents:
        raise UnknownAgent(agent_id)
    out, cur = [], cfg.agents[agent_id]
    while True:
        out.append(cur.id)
        if cur.parent is None:
            return out
        cur = cfg.agents[cur.parent]


def agent_class(cfg, agent_id):
    """The most restrictive class along the agent's whole ancestry."""
    return most_restrictive(*(cfg.agents[a].data_class for a in ancestry(cfg, agent_id)))


def effective_class(cfg, lane_id, agent_id, context=()):
    """(effective class, ancestry) for a call. Raises UnknownLane / UnknownAgent."""
    if lane_id not in cfg.lanes:
        raise UnknownLane(lane_id)
    chain = ancestry(cfg, agent_id)
    carried = []
    for item in context:
        carried.append(item.data_class if isinstance(item, Tagged) else "sensitive")
    cls = most_restrictive(cfg.lanes[lane_id].data_class, *(cfg.agents[a].data_class for a in chain), *carried)
    return cls, chain


def allowed(provider_kind, data_class):
    """May a provider of this kind serve a call of this class?"""
    return provider_kind in ALLOWED_KINDS.get(data_class, ALLOWED_KINDS["sensitive"])


def delegate(cfg, from_agent, payload, lane_id=None):
    """What a delegating agent hands to another: the payload tagged with the most restrictive of its
    own class, the delegator's whole ancestry and (if given) the lane it was working in."""
    base = payload.data_class if isinstance(payload, Tagged) else "sensitive"
    text = payload.text if isinstance(payload, Tagged) else str(payload)
    classes = [base, agent_class(cfg, from_agent)]
    if lane_id is not None:
        if lane_id not in cfg.lanes:
            raise UnknownLane(lane_id)
        classes.append(cfg.lanes[lane_id].data_class)
    return Tagged(text, most_restrictive(*classes))


def retrieved(text, source_class):
    """A retrieval result carrying its source's class (unknown -> sensitive)."""
    return Tagged(text, source_class)
