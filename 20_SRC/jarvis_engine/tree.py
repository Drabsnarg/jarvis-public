"""The supervision tree and its inherited limits (D18, D21 inheritance; STEP3_DESIGN section 3).

Nodes are the engine config's agents (Step 2: one root, `jarvis`) and the registry's services and
jobs, each with a parent. Every node's EFFECTIVE limits are its declared limits narrowed by its
parent's effective limits, all the way up, using the Step 2 policy core:
- data class: the most restrictive (lanes.most_restrictive);
- budget: the smallest cap_per_day (a child's budget never adds to its parent's);
- filesystem: the fs_write folder names under the data root, intersected with the parent's (the
  root may write anywhere under the data root, which the Step 2 guard itself confines);
- pause: paused if the engine, the node or any ancestor is paused (control.paused).
A declared limit wider than the parent's is a widening: it does not take effect (the parent's
limit is kept) and the core logs one policy_denial for it. request() is the runtime form: a node
may ask only to narrow; asking to widen is refused, logged, and changes nothing.
"""
from dataclasses import dataclass

from . import config, lanes

ALL = "*"  # the whole (guarded) data root


@dataclass(frozen=True)
class Limits:
    data_class: str
    cap_per_day: int
    fs_write: frozenset  # folder names; frozenset({ALL}) = the whole data root


def _narrow_fs(declared, parent):
    if ALL in parent:
        return frozenset(declared)
    return frozenset(x for x in declared if x in parent)


class Tree:
    def __init__(self, cfg, reg):
        self.cfg, self.reg = cfg, reg
        self.overrides = {}  # name -> Limits narrowed at run time by request()

    # ------------------------------------------------------------ shape
    def parent(self, name):
        if name in self.reg.entries:
            return self.reg.entries[name].parent
        if name in self.cfg.agents:
            return self.cfg.agents[name].parent
        raise KeyError(name)

    def ancestors(self, name):
        out, cur = [], self.parent(name)
        while cur is not None:
            out.append(cur)
            cur = self.parent(cur)
        return out

    def nodes(self):
        return list(self.cfg.agents) + list(self.reg.entries)

    def children(self, name):
        return [n for n in self.nodes() if n != name and self.parent(n) == name]

    # ------------------------------------------------------------ limits
    def declared(self, name):
        if name in self.reg.entries:
            e = self.reg.entries[name]
            return Limits(e.data_class, e.cap_per_day, frozenset(e.fs_write))
        a = self.cfg.agents[name]
        return Limits(a.data_class, a.cap_per_day, frozenset({ALL}))

    def effective(self, name):
        d = self.overrides.get(name) or self.declared(name)
        p = self.parent(name)
        if p is None:
            return d
        pe = self.effective(p)
        return Limits(lanes.most_restrictive(d.data_class, pe.data_class), min(d.cap_per_day, pe.cap_per_day),
                      _narrow_fs(d.fs_write, pe.fs_write))

    def widenings(self, name):
        """[(field, declared, kept)] where the declaration is wider than the parent's effective limit."""
        p = self.parent(name)
        if p is None:
            return []
        d, pe, out = self.declared(name), self.effective(p), []
        if config.CLASS_RANK[d.data_class] < config.CLASS_RANK[pe.data_class]:
            out.append(("data_class", d.data_class, pe.data_class))
        if d.cap_per_day > pe.cap_per_day:
            out.append(("cap_per_day", d.cap_per_day, pe.cap_per_day))
        extra = d.fs_write - pe.fs_write if ALL not in pe.fs_write else frozenset()
        if extra:
            out.append(("fs_write", ",".join(sorted(extra)), ",".join(sorted(pe.fs_write)) or "-"))
        return out

    def request(self, name, field, value):
        """A node asks for a new limit. Only a narrower (or equal) one is granted. Returns
        (granted, effective Limits)."""
        cur = self.effective(name)
        if field == "data_class":
            ok = value in config.DATA_CLASSES and config.CLASS_RANK[value] >= config.CLASS_RANK[cur.data_class]
            new = Limits(value, cur.cap_per_day, cur.fs_write) if ok else cur
        elif field == "cap_per_day":
            ok = isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= cur.cap_per_day
            new = Limits(cur.data_class, value, cur.fs_write) if ok else cur
        elif field == "fs_write":
            want = frozenset(value) if isinstance(value, (list, tuple, set, frozenset)) else None
            ok = want is not None and (ALL in cur.fs_write or want <= cur.fs_write) and ALL not in want
            new = Limits(cur.data_class, cur.cap_per_day, want) if ok else cur
        else:
            ok, new = False, cur
        if ok:
            self.overrides[name] = new
        return ok, self.effective(name)
