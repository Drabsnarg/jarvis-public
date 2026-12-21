"""CJ's versioned prospecting controls, shared by the GUI and real workflow entry points.

Text is guidance, never executable code or a grant. Fixed workflows expose settings rather than
invented AI personas. No provider, source, renderer, permission or budget can be enabled here.
Revisions and the active pointer are committed with their action log under one write lock.
Every save carries the version CJ reviewed; stale forms cannot overwrite newer work.
"""
import dataclasses
import json

from . import config, control, secretscan, team

PREFIX = "worker_config:"
AI_RULES = ("Write two short, friendly sentences introducing this local business on the front page of its website. "
            "Use only the supplied business facts. Do not invent prices, awards, dates or claims. No links, no markup.")
CATALOG = {
    team.MANAGER: {
        "title": "Prospecting manager", "uses_ai": False,
        "purpose": "Queues searches and sample builds, watches worker progress and raises failures for CJ.",
        "inputs": "Search areas/categories, existing prospects, review items and worker heartbeats.",
        "outputs": "Persistent search/build orders, review holds and failure notices; never sends outreach.",
        "rules": "One open search per area/category. Build only flagged prospects. Hold expired reviews. "
                 "Restart proposals and retries follow engine limits. Pausing the team stops ordinary work.",
        "limits": "Fixed workflow; editing scope changes future searches, not already queued orders. "
                  "Production search and AI providers are not wired. This editor cannot enable them.",
        "fields": ("areas", "categories", "search_every_h")},
    team.FINDER: {
        "title": "Site finder", "uses_ai": False,
        "purpose": "Checks search results for practical website problems and records evidence for review.",
        "inputs": "An area's search order, a configured search/page source and scoring thresholds.",
        "outputs": "Business facts, issue reasons and scores; flagged candidates may be queued for samples.",
        "rules": "Fixed HTML checks for mobile setup, contacts, speed and other signals; not a visual browser audit. "
                 "Deduplicates businesses and checks pause between sites.",
        "limits": "HTTPS source stays off until its endpoint/access review are configured under Tools & schedule. "
                  "Copyright age alone scores zero. HTML checks are evidence, not a visual usability audit. "
                  "max_results is per search; the configured pilot additionally caps candidates at 20/day.",
        "fields": ("max_results", "weak_score", "slow_ms")},
    team.MAKER: {
        "title": "Sample maker", "uses_ai": True,
        "purpose": "Makes an unofficial private concept page and an outreach draft for CJ's review.",
        "inputs": "A flagged business's public facts and optional AI introduction guidance.",
        "outputs": "An escaped bundled-template page and fixed draft in the local approval queue; nothing sent.",
        "rules": AI_RULES + " Returned copy is checked as plain text and escaped. Templates, concept notices and "
                 "email safeguards are fixed code. Imported or edited guidance never runs commands.",
        "limits": "Only the optional introduction uses AI. Production AI adapters and screenshots are unconfigured. "
                  "AI model/caps/data rules come from the prospecting lane and inherited limits, not this editor. "
                  "Saved guidance is treated as sensitive and cannot go to free-cloud providers. "
                  "No separate knowledge store or learned weights; improve guidance/examples and review output.",
        "fields": ("instructions", "examples", "ai_step")},
}


class Refused(ValueError):
    pass


def _node(node):
    if node not in CATALOG:
        raise Refused("Unknown prospecting worker.")
    return CATALOG[node]


def _key(node, suffix):
    return PREFIX + node + ":" + str(suffix)


def _read(conn, key):
    r = conn.execute("SELECT value FROM engine_state WHERE key = ?", (key,)).fetchone()
    return r[0] if r else None


def current(conn, node, settings):
    """Effective editable values and revision; version zero means the shipped/config-file defaults."""
    meta = _node(node)
    raw = _read(conn, _key(node, "active"))
    version = int(raw) if raw else 0
    if version:
        record = json.loads(_read(conn, _key(node, version)))
        values = validate(node, record["values"])
    else:
        values = {k: list(getattr(settings, k)) if k in ("areas", "categories") else getattr(settings, k)
                  for k in meta["fields"] if k not in ("instructions", "examples")}
        if node == team.MAKER:
            values.update(instructions="Use a clear, welcoming tone.", examples=[])
    return {"version": version, "values": values}


def validate(node, raw):
    meta = _node(node)
    if not isinstance(raw, dict) or set(raw) != set(meta["fields"]):
        raise Refused("Supply exactly the editable fields shown for this worker.")
    if node != team.MAKER:
        try:
            config._prospecting(raw)  # same bounded types/ranges as the actual workflow configuration
        except config.ConfigError as ex:
            raise Refused(str(ex))
    else:
        if not isinstance(raw["instructions"], str) or len(raw["instructions"]) > 8000:
            raise Refused("Instructions must be text, at most 8000 characters.")
        ex = raw["examples"]
        if not isinstance(ex, list) or len(ex) > 20 or any(
                not isinstance(x, str) or not x.strip() or len(x) > 2000 for x in ex):
            raise Refused("Use at most 20 text examples, at most 2000 characters each.")
        if not isinstance(raw["ai_step"], bool):
            raise Refused("Say whether the optional AI step is on or off.")
    if secretscan.find(json.dumps(raw, ensure_ascii=False)):
        raise Refused("That appears to contain a password or key; it was not saved.")
    return json.loads(json.dumps(raw))  # independent snapshot, never mutate the caller's lists


def history(conn, node):
    _node(node)
    rows = conn.execute("SELECT value FROM engine_state WHERE key GLOB ? ORDER BY rowid DESC LIMIT 100",
                        (_key(node, "[0-9]*"),)).fetchall()
    return [json.loads(r[0]) for r in rows]


def save(conn, log, node, settings, values, expected_version, actor, restore_version=None):
    if actor not in control.CJ_ACTORS:
        raise Refused("Only CJ may change worker configuration.")
    _node(node)
    if type(expected_version) is not int or expected_version < 0:
        raise Refused("Reload this worker before saving.")
    conn.execute("BEGIN IMMEDIATE")
    try:
        old = current(conn, node, settings)
        if old["version"] != expected_version:
            raise Refused("This worker changed since you opened it. Reload before saving.")
        if restore_version is not None:
            if type(restore_version) is not int or not 1 <= restore_version <= old["version"]:
                raise Refused("That saved version does not exist.")
            values = json.loads(_read(conn, _key(node, restore_version)))["values"]
        values = validate(node, values)
        if values == old["values"]:
            raise Refused("No settings changed.")
        version = old["version"] + 1
        record = {"version": version, "values": values, "actor": actor,
                  "at": conn.execute("SELECT datetime('now')").fetchone()[0], "restored_from": restore_version}
        payload = json.dumps(record, ensure_ascii=False)
        # immutable by application: new revision keys only, never INSERT OR REPLACE
        conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now'))",
                     (_key(node, version), payload))
        conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, datetime('now')) "
                     "ON CONFLICT(key) DO UPDATE SET value=excluded.value, ts=excluded.ts",
                     (_key(node, "active"), str(version)))
        log("setting", node, actor, code="worker_config", detail="version=%d" % version)
        conn.execute("COMMIT")
        return version
    except BaseException:
        conn.execute("ROLLBACK")
        raise


def effective_settings(conn, node, settings):
    """Read once at a safe work boundary; existing work keeps its snapshot."""
    values = current(conn, node, settings)["values"]
    return dataclasses.replace(settings, **{k: tuple(v) if isinstance(v, list) else v for k, v in values.items()
                                          if k not in ("instructions", "examples")})


# Fixed registry workers keep their identity/parent links. Configuration copies are inert
# reusable presets, never a second live service or an authority/schedule duplication.
LIFECYCLE_EFFECTS = ('Archive/trash retain configuration, fixed parent links, history and queued jobs. '
    'Running work stops at its next safe boundary; completed results remain. The core stops the '
    'owned service on its next tick. Recovery remains paused until CJ resumes; no other parent '
    'or custom-agent link is changed. Configuration copies are inactive presets, not live workers.')


def export_config(conn,node,settings):
    current_config=current(conn,node,settings)
    return dict(format='jarvis-worker-config-v1',node=node,purpose=CATALOG[node]['purpose'],
                values=current_config['values'],source_version=current_config['version'],active=False)


def presets(conn,node):
    _node(node)
    return [json.loads(row[0]) for row in conn.execute(
        "SELECT value FROM engine_state WHERE key GLOB ? ORDER BY rowid DESC",('worker_preset:'+node+':*',))]


def preset(conn,node,ident):
    _node(node)
    if not isinstance(ident,str) or len(ident)!=32 or any(c not in '0123456789abcdef' for c in ident):raise Refused('Unknown configuration copy.')
    row=_read(conn,'worker_preset:'+node+':'+ident)
    if not row:raise Refused('Unknown configuration copy.')
    data=json.loads(row);validate(node,data['configuration']['values'])
    return data


def lifecycle_action(conn,log,node,action,version,expected_state,settings,actor):
    from . import availability
    @availability.atomic
    def change(conn):
        if actor not in control.CJ_ACTORS:raise Refused('Only CJ may change worker lifecycle.')
        _node(node)
        if type(version)is not int or current(conn,node,settings)['version']!=version or control.node_lifecycle(conn,node)!=expected_state:raise Refused('Worker changed; reload before confirming.')
        old=control.node_lifecycle(conn,node)
        target={'archive':'archived','trash':'trashed','recover':'active'}.get(action)
        if not target or old not in ('active','archived','trashed') or target==old or (action=='recover' and old=='active'):raise Refused('Invalid lifecycle action.')
        control._put(conn,'worker_lifecycle:'+node,target)
        control._put(conn,'pause:'+node,'paused')
        control._withdraw_held(conn,'paused')  # v1.1.42 (D169, plan audit r7 L2): a pause:<node> write, same transaction
        log('setting',node,actor,code='worker_'+action,detail='queued jobs retained; recovery paused')
    return change(conn)


def duplicate_config(conn,log,node,version,label,settings,actor):
    from . import availability
    import uuid
    @availability.atomic
    def copy(conn):
        if actor not in control.CJ_ACTORS:raise Refused('Only CJ may duplicate configuration.')
        _node(node)
        if type(version)is not int or current(conn,node,settings)['version']!=version:raise Refused('Worker changed; reload before confirming.')
        if not isinstance(label,str) or not 1<=len(label)<=80 or not label.isprintable() or secretscan.find(label):raise Refused('Use a plain label without secrets.')
        if len(presets(conn,node))>=100:raise Refused('At most 100 configuration copies per worker.')
        ident=uuid.uuid4().hex
        data=dict(id=ident,label=label,configuration=export_config(conn,node,settings))
        control._put(conn,'worker_preset:'+node+':'+ident,json.dumps(data,ensure_ascii=False))
        log('setting',node,actor,code='worker_config_duplicate',detail=ident)
        return ident
    return copy(conn)
