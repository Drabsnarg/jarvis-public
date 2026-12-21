"""Shared helpers for the Step 5 tests (not a test module itself).

- sample_payload(): a complete approval-queue payload for one business, with its sample files
  written into <data root>\\prospecting through the data-root guard (real SHA-256 of each file).
- good_draft(): a draft carrying every CAN-SPAM placeholder and the concept notice.
"""
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import approval_queue as aq, dataroot  # noqa: E402


def daytime_availability(conn):
    """Ordinary-work fixtures use a window twelve hours away from their real child clock.
    Dedicated home-time/quiet/checkpoint tests cover the shipped overnight policy separately.
    """
    import datetime as dt
    import json
    hour=(dt.datetime.now(dt.timezone.utc).hour+12)%24
    value=dict(home_timezone='UTC',quiet_from='%02d:00'%hour,quiet_to='%02d:01'%hour)
    conn.execute("INSERT INTO engine_state(key,value,ts) VALUES ('availability',?,datetime('now')) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(json.dumps(value),))


def good_draft(business="Rosa's Bakery"):
    body = "\n".join([
        "Hello,", "",
        "I made a free one-page concept of a new website for %s." % business,
        aq.CONCEPT_NOTICE.format(business=business), "",
        "You can see it here: [LINK TO THE SAMPLE - CJ adds this before sending]", "",
        "Best regards,", aq.SENDER_PLACEHOLDER, aq.ADDRESS_PLACEHOLDER, "", aq.OPT_OUT_PLACEHOLDER])
    return {"subject": aq.SUBJECT_PREFIX + business, "body": body}


def write_sample(home, base, vols, n, html=None, png=b"\x89PNG\r\n\x1a\nfake"):
    folder = dataroot.ensure_dir(home, aq.FOLDER, base, vols)
    files = []
    html = html if html is not None else ("<!doctype html><title>Sample %d</title><p>Concept %d</p>" % (n, n)).encode()
    for name, data in (("sample-%d.html" % n, html), ("sample-%d-desktop.png" % n, png)):
        with open(os.path.join(folder, name), "wb") as f:
            f.write(data)
        files.append({"name": name, "sha256": hashlib.sha256(data).hexdigest(),
                      "kind": "page" if name.endswith(".html") else "screenshot"})
    return files


def sample_payload(home, base, vols, n=1, business="Rosa's Bakery", website="http://rosas-bakery.example"):
    return {"business": {"name": business, "website": website, "area": "Springfield", "category": "bakery"},
            "flagged_because": ["The site does not use a secure (https) connection.",
                                "The site is not set up for phones (no mobile layout)."],
            "score": 4,
            "sample": {"files": write_sample(home, base, vols, n), "renderer": "placeholder"},
            "draft": good_draft(business)}


AREA, CATEGORY = "Springfield", "bakery"
WEAK_HTML = ("<html><head><title>{name}</title></head><body><h1>{name}</h1><h2>Fresh bread daily</h2>"
             "<p>Welcome to our shop.</p><p>&copy; {year} {name}</p></body></html>")
STRONG_HTML = ('<html><head><title>{name}</title><meta name="viewport" content="width=device-width, initial-scale=1">'
               '<meta name="description" content="Cakes and more."></head><body><h1>{name}</h1>'
               '<a href="tel:+1-555-010-0199">Call us</a><p>&copy; 2026 {name}</p></body></html>')


def fixture_data(year=2014):
    """Search results for (Springfield, bakery): three weak sites, one good site, one that does not
    answer, the first weak site again under www., and an address that is not a website."""
    weak = [("Rosa's Bakery", "http://rosas-bakery.example/", 4200),
            ("Main Street Bread", "http://mainstreetbread.example/", 900),
            ("Corner Cakes", "http://corner-cakes.example/", 5100)]
    sites = {url: {"status": 200, "final_url": url, "elapsed_ms": ms, "html": WEAK_HTML.format(name=n, year=year)}
             for n, url, ms in weak}
    sites["https://goodcakes.example/"] = {"status": 200, "final_url": "https://goodcakes.example/", "elapsed_ms": 300,
                                           "html": STRONG_HTML.format(name="Good Cakes")}
    sites["http://gone.example/"] = {"error": "unreachable"}
    results = [{"name": n, "url": u} for n, u, _ in weak] + [
        {"name": "Good Cakes", "url": "https://goodcakes.example/"},
        {"name": "Gone Bakery", "url": "http://gone.example/"},
        {"name": "Rosa's Bakery (again)", "url": "http://www.rosas-bakery.example/"},
        {"name": "Not a site", "url": "ftp://files.example/"}]
    return {"search": {"%s|%s" % (AREA, CATEGORY): results}, "sites": sites}


def write_fixture(folder, data=None):
    import json
    path = os.path.join(folder, "fixture.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data or fixture_data(), f)
    return path


def team_config(ai_step=True, caps=5, lane_enabled=True, areas=(AREA,), categories=(CATEGORY,), **prospecting):
    """A test engine config: engine_support.config_dict plus the team's public lane "prospecting"
    (on, cap `caps`), the purpose "sample_copy" and a prospecting section for Springfield bakeries."""
    from engine_support import config_dict
    d = config_dict(caps=caps)
    d["lanes"]["prospecting"] = {"data_class": "public", "enabled": lane_enabled, "cap_per_day": caps,
                                 "chain": ["groq", "cerebras", "openrouter", "claude"]}
    d["purposes"] = d["purposes"] + ["sample_copy"]
    d["prospecting"] = dict({"areas": list(areas), "categories": list(categories), "ai_step": ai_step}, **prospecting)
    return d


INTRO = "Rosa's Bakery bakes fresh bread every morning in Springfield. Stop by for a warm loaf and a friendly hello."


def fake_engine(store, cfg, replies=None):
    """A real wrapper Engine with fake providers (no network): groq answers each scripted reply."""
    import importlib
    wrapper_test = importlib.import_module("test_engine_wrapper")
    from engine_support import FakeKeyBackend
    from jarvis_engine import pause
    from jarvis_engine.keystore import KeyStore
    from jarvis_engine.openai_compat import Reply
    from jarvis_engine.wrapper import Engine
    script = [Reply(r, 10, 20, 0.0) if isinstance(r, str) else r for r in (replies if replies is not None else [INTRO] * 20)]
    adapters = {pid: wrapper_test.FakeProvider(p, script if pid == "groq" else []) for pid, p in cfg.providers.items()}
    return Engine(cfg, store, pause.PauseSwitch(store), KeyStore(FakeKeyBackend(wrapper_test.KEYS)), adapters=adapters)


def set_limits(conn, node, chain, data_class="public"):
    """Write a node's effective limits the way the core does at start (team.write_limits)."""
    import json
    conn.execute("INSERT INTO engine_state (key, value, ts) VALUES (?, ?, 't') ON CONFLICT(key) DO UPDATE SET "
                 "value = excluded.value", ("limits:" + node, json.dumps({"data_class": data_class,
                                                                         "cap_per_day": chain[0][1],
                                                                         "chain": [list(x) for x in chain]})))


def team_registry(folder, cfg_dict=None, fixture=None, renderer="placeholder", poll="0.2", tick="0.3", other=True,
                  caps=(0, 0, 0)):
    """A registry file (in `folder`) running the REAL team modules from the real code root, with test
    arguments: the fixture source, the placeholder renderer, a test config file, fast polling. With
    `other`, the real acceptance fixture runs beside them (autostart) as "the rest of Jarvis".
    Returns (registry path, config path)."""
    import json
    from jarvis_engine import registry
    cfg_path = os.path.join(folder, "config.json")
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg_dict or team_config(ai_step=False), f)
    fixture = fixture or write_fixture(folder)
    pin = registry.tree_pin(registry.CODE_ROOT, ["jarvis_engine", "jarvis_services"])

    def svc(module, parent, args, fs, cap, autostart=False):
        return {"module": "jarvis_services." + module, "args": args, "packages": ["jarvis_engine", "jarvis_services"],
                "sha256": pin, "parent": parent, "data_class": "public", "cap_per_day": cap, "fs_write": fs,
                "restart": "always", "max_restarts": 5, "window_s": 3600, "autostart": autostart}
    services = {
        "prospecting-manager": svc("prospecting_manager", "jarvis", ["--tick", tick, "--config", cfg_path],
                                   ["prospecting"], caps[0]),
        "site-finder": svc("site_finder", "prospecting-manager",
                           ["--source", "fixture:" + fixture, "--poll", poll, "--config", cfg_path], [], caps[1]),
        "sample-maker": svc("sample_maker", "prospecting-manager",
                            ["--renderer", renderer, "--poll", poll, "--config", cfg_path], ["prospecting"], caps[2])}
    if other:
        services["acceptance-fixture"] = svc("acceptance_fixture", "jarvis", ["--beat", "1"], ["acceptance"], 0, True)
    path = os.path.join(folder, "registry.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"format": registry.FORMAT, "services": services, "jobs": {}}, f, indent=1)
    return path, cfg_path


def load_team_registry(path, cfg):
    from jarvis_engine import core, registry
    return registry.load(path, agents=tuple(cfg.agents), job_functions=tuple(core.JOB_FUNCTIONS))


HOSTILE_PAGES = {  # D33 part 1: what a hostile business page may hold
    "script": "<title>Bad<script>alert(1)</script></title><h1>Hi<script>steal()</script></h1>",
    "events": '<title>Ev</title><h1 onmouseover="x()">Hover <img src=x onerror=alert(1)></h1>',
    "js_url": '<title>JS</title><h2><a href="javascript:alert(1)">javascript:alert(1)</a></h2>',
    "data_url": '<title>Data</title><meta name="description" content="data:text/html,<script>x</script>">',
    "meta_refresh": '<title>Refresh</title><meta http-equiv="refresh" content="0;url=http://evil.example/">',
    "css": '<title>Css</title><style>@import url(http://evil.example/x.css); body{background:url(x)}</style>'
           '<h2 style="background:url(http://evil.example/t.png)">Styled</h2>',
    "external": '<title>Ext</title><img src="http://evil.example/p.png"><iframe src="http://evil.example/"></iframe>',
    "svg": '<title>Svg</title><svg><script>alert(1)</script><a xlink:href="javascript:x"><text>t</text></a></svg>',
    "escaped_payload": '<title>H</title><h2>&lt;script&gt;alert(1)&lt;/script&gt;</h2><h2>url(x) onerror=1</h2>',
    "description_payload": '<title>D</title><meta name="description" content="<img src=x onerror=alert(1)> @import">',
}
