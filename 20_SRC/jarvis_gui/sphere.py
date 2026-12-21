"""The 3D sphere's data (D45; 10_DOCS/SPHERE_DESIGN.md sections 1, 3 and 8).

The server decides what the sphere shows, so the browser only draws it:
- visual_state(node): one of the legend's six states, from the node's real state;
- build(nodes, edges): the display tree. Jarvis at the centre; five collapsible groups around it
  (AITOOLS with the projects, the AI brain with the model services, the prospecting manager with
  its workers, Jarvis's core services, and Agents); every node's display parent, its home position
  in sphere units, and each group's counts of its members' states and its worst state;
- the saved layout: CJ's moved positions (whole grid units, [x, y, z]) and which groups are open,
  in the engine DB (engine_state "ui:sphere"), never trusted as stored: anything malformed is
  dropped. clean_layout() and change() hold the rules; runtime.RuntimeView reads and writes them.
Nothing here reads a file, the network or the DB by itself.
"""
import json
import math
import re

VISUALS = ("running", "idle", "off", "paused", "failed", "unmounted")
WORST_FIRST = ("failed", "paused", "running", "idle", "off", "unmounted")
GROUPS = ("aitools", "brain", "prospecting-manager", "grp:core", "grp:agents")  # the order round the shell
SYNTHETIC = {"grp:core": "Core services", "grp:agents": "Agents"}
NICE = {"aitools": "AITOOLS", "brain": "AI brain", "prospecting-manager": "Prospecting manager"}
SHELL_R = 9.0  # where the groups sit from Jarvis
RING0, RING_STEP, SPACING, FAN = 3.6, 2.7, 2.9, math.radians(150)  # A109: the members' fan
KEY = "ui:sphere"
OLD_KEY = "ui:layout"  # D42's 2D holoscape layout, migrated once (PART 6)
SPAN = 60  # whole grid units either way from Jarvis
MAX_NODES = 500
NODE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:._/-]{0,127}$")


def visual_state(n):
    """The legend's state for one graph node (D45). Groups take their worst member's state."""
    s = str(n.get("state") or "").lower()
    kind = n.get("kind")
    if kind == "aitools":
        return "running" if s == "mounted" else "unmounted" if re.search(r"not_mounted|unmounted|missing", s) else "idle"
    if kind == "brain":
        return "off" if s == "off" else "paused" if s == "blocked" else "running" if s == "on" else "idle"
    if re.search(r"fail|error", s) or s == "red":
        return "failed"
    if re.search(r"pause|held|blocked", s) or s == "amber":
        return "paused"
    if re.fullmatch(r"running|on|ok|green|mounted|answering", s):
        return "idle" if kind == "project" else "running"
    if re.search(r"sched|idle|configured|seen|waiting|ready|due|backoff", s):
        return "idle"
    return "off"


def worst(counts):
    return next((s for s in WORST_FIRST if counts.get(s)), "off")


def _display_parent(n, data_parent, root):
    kind = n.get("kind")
    if kind == "aitools" or n["id"] == "prospecting-manager" or kind == "brain":
        return root
    if kind in ("agent", "user_agent"):
        return "grp:agents"
    p = data_parent.get(n["id"]) or root
    if kind in ("service", "job") and p == root:
        return "grp:core"
    return p


def _fib(i, count):
    """The i-th of `count` points spread evenly over a unit sphere (a Fibonacci lattice)."""
    if count <= 1:
        return (0.0, 0.0, 1.0)
    y = 1 - 2 * (i + 0.5) / count
    r = math.sqrt(max(0.0, 1 - y * y))
    a = i * math.pi * (3 - math.sqrt(5))
    return (math.cos(a) * r, y, math.sin(a) * r)


def _anchor(i, count):
    """Group i of `count` on a ring round Jarvis as the default camera (on +z) sees it, a little wider
    than tall, alternately nearer and further, so no group hides Jarvis and the depth still shows."""
    a = math.pi / 2 + 2 * math.pi * i / max(1, count)
    return (math.cos(a) * SHELL_R * 1.15, math.sin(a) * SHELL_R * 0.8, 2.5 if i % 2 else -2.5)


def build(nodes, edges):
    """{"root", "nodes": [...], "edges": [[parent, child]], "groups": [...]} for the sphere.

    Each node: id, label, kind, visual, parent (its display parent), group (bool), home [x, y, z],
    and for a group: counts {state: n} over every member below it, worst, size."""
    by_id = {n["id"]: n for n in nodes}
    root = next((n["id"] for n in nodes if n.get("kind") == "root"), "jarvis")
    data_parent = {e["to"]: e["from"] for e in edges}
    out = {}
    for gid, label in SYNTHETIC.items():
        out[gid] = {"id": gid, "label": label, "kind": "group", "visual": "off", "parent": root}
    for n in nodes:
        item = {"id": n["id"], "label": NICE.get(n["id"], n.get("label") or n["id"]), "kind": n.get("kind"),
                "visual": visual_state(n), "parent": None if n["id"] == root else _display_parent(n, data_parent, root)}
        if item["parent"] is not None and item["parent"] not in by_id and item["parent"] not in SYNTHETIC:
            item["parent"] = root  # a parent that is not on the sphere: hang it from Jarvis
        out[n["id"]] = item
    kids = {}
    for item in out.values():
        if item["parent"] is not None:
            kids.setdefault(item["parent"], []).append(item["id"])
    for k in kids.values():
        k.sort()

    def members(gid):
        found, todo = [], list(kids.get(gid, []))
        while todo:
            cur = todo.pop()
            found.append(cur)
            todo.extend(kids.get(cur, []))
        return found
    groups = [g for g in GROUPS if g in out]
    for item in out.values():
        item["group"] = item["id"] in groups
    for gid in groups:
        counts = {}
        for m in members(gid):
            v = out[m]["visual"]
            counts[v] = counts.get(v, 0) + 1
        g = out[gid]
        g["counts"], g["size"] = counts, sum(counts.values())
        g["worst"] = worst(counts)
        if gid in SYNTHETIC:
            g["visual"] = g["worst"]
    # home positions: Jarvis at 0; the groups on the shell; members round their group, further out
    homes = {root: (0.0, 0.0, 0.0)}
    for i, gid in enumerate(groups):
        homes[gid] = _anchor(i, len(groups))

    def place(pid, depth=0):
        """A109: members fan out radially from their group, away from Jarvis, on rings with real
        spacing: each ring holds as many as fit SPACING apart over a FAN-wide arc facing outward
        (as the default camera sees it), the next ring further out; alternate members sit a little
        nearer and further for depth. A member's own members fan out from it the same way, smaller."""
        ks = [k for k in kids.get(pid, []) if k not in homes]
        if not ks:
            return
        cx, cy, cz = homes[pid]
        if (cx, cy) == (0.0, 0.0):
            cx, cy = 0.0, 1.0
        out = math.atan2(cy, cx)
        scale = 1.0 if depth == 0 else 0.7
        j, ring = 0, 0
        while j < len(ks):
            r = (RING0 + RING_STEP * ring) * scale
            fan = FAN if len(ks) > 1 else 0.0
            fit = max(1, int(r * fan / (SPACING * scale)) + 1) if fan else 1
            n = min(fit, len(ks) - j)
            for m in range(n):
                a = out + (fan * ((m + 0.5) / n - 0.5) if n > 1 else 0.0) + (0.5 * SPACING * scale / r if ring % 2 else 0.0)
                z = cz + (1.2 if (j + m) % 2 else -1.2) * scale
                homes[ks[j + m]] = (cx + math.cos(a) * r, cy + math.sin(a) * r, z)
            j += n
            ring += 1
        for k in ks:
            place(k, depth + 1)
    for gid in groups:
        place(gid)
    loose = [k for k in kids.get(root, []) if k not in homes]
    for j, k in enumerate(loose):
        fx, fy, fz = _fib(j, len(loose))
        homes[k] = (fx * SHELL_R * 0.55, fy * SHELL_R * 0.55, fz * SHELL_R * 0.55)
        place(k)
    for item in out.values():
        h = homes.get(item["id"], (0.0, 0.0, 0.0))
        item["home"] = [round(c, 2) for c in h]
    ordered = [out[root]] if root in out else []
    ordered += [out[g] for g in groups] + sorted((v for k, v in out.items() if k != root and k not in groups),
                                                  key=lambda v: v["id"])
    return {"root": root, "nodes": ordered, "groups": groups,
            "edges": [[v["parent"], v["id"]] for v in ordered if v["parent"] is not None]}


# ---------------------------------------------------------------- the saved layout
def _coord(v):
    return isinstance(v, int) and not isinstance(v, bool) and -SPAN <= v <= SPAN


def clean_layout(raw):
    """{"positions": {id: [x, y, z]}, "open": [group ids]} from the stored text; malformed parts dropped."""
    try:
        data = json.loads(raw) if raw else {}
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    pos = {}
    stored = data.get("positions")
    if isinstance(stored, dict):
        for k, v in list(stored.items())[:MAX_NODES]:
            if isinstance(k, str) and NODE_ID.match(k) and isinstance(v, list) and len(v) == 3 and all(map(_coord, v)):
                pos[k] = v
    opened = data.get("open")
    opened = sorted({g for g in opened if g in GROUPS}) if isinstance(opened, list) else []
    return {"positions": pos, "open": opened}


class LayoutRefused(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code, self.message = code, message


def change(layout, body):
    """(new layout, what) for CJ's change: {"node", "x", "y", "z"} moves one node, {"group", "open"}
    opens or closes a group, {"reset": true} clears every moved position. Raises LayoutRefused."""
    new = {"positions": dict(layout["positions"]), "open": list(layout["open"])}
    if body == {"reset": True}:
        new["positions"] = {}
        return new, "reset"
    if set(body) == {"group", "open"}:
        if body["group"] not in GROUPS:
            raise LayoutRefused(400, "That isn't one of the sphere's groups.")
        if not isinstance(body["open"], bool):
            raise LayoutRefused(400, "Say open or closed.")
        s = set(new["open"])
        (s.add if body["open"] else s.discard)(body["group"])
        new["open"] = sorted(s)
        return new, ("open=" if body["open"] else "close=") + body["group"]
    if set(body) != {"node", "x", "y", "z"}:
        raise LayoutRefused(400, "The request didn't say which node to move and where.")
    node = body["node"]
    if not isinstance(node, str) or not NODE_ID.match(node):
        raise LayoutRefused(400, "That isn't a node name.")
    if not all(_coord(body[c]) for c in ("x", "y", "z")):
        raise LayoutRefused(400, "That place is off the grid.")
    if node not in new["positions"] and len(new["positions"]) >= MAX_NODES:
        raise LayoutRefused(409, "The layout already holds as many nodes as it can.")
    new["positions"][node] = [body["x"], body["y"], body["z"]]
    return new, "moved"


def migrate_2d(raw_old):
    """D42's 2D layout ({id: [x, y]} in 20 px holoscape grid cells, y down) as sphere positions: the
    same picture on the plane facing the default camera, 3 old cells to one sphere unit, z = 0."""
    out = {}
    try:
        data = json.loads(raw_old) if raw_old else {}
    except ValueError:
        return out
    if not isinstance(data, dict):
        return out
    for k, v in list(data.items())[:MAX_NODES]:
        if (isinstance(k, str) and NODE_ID.match(k) and isinstance(v, list) and len(v) == 2
                and all(isinstance(c, int) and not isinstance(c, bool) for c in v)):
            x, y = round(v[0] / 3), round(-v[1] / 3)
            if _coord(x) and _coord(y):
                out[k] = [x, y, 0]
    return out
