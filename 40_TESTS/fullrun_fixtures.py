"""Fixture data for the full-run demo and soak (not a test module). seed() fills a DISPOSABLE data
root with made-up data for every new panel, through the real code paths and fakes only:
- the website team's work: three weak fixture sites found, three samples built (placeholder
  renderer, template text) and put in the approval queue;
- one research idea (template brief, waiting for AI);
- memory: a small notes file imported into staging (one item holds a fake key, shown redacted);
- one skill imported into quarantine from a temp folder (its scan flags a script);
- AI calls: the local lane switched on and a few calls answered by a FAKE local Ollama transport
  (nothing listens on 127.0.0.1:11434; no model runs), so the Calls panel has real rows.
Nothing leaves the PC. Returns a short summary dict.
"""
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "20_SRC"))
from engine_support import remove_fixture  # noqa: E402
from team_support import AREA, CATEGORY, fixture_data  # noqa: E402
from jarvis_engine import (actionlog, approval_queue as aq, config, db, local, memory, ollama, pause, research,  # noqa: E402
                           skills, team, wrapper)
from jarvis_services.prospecting import finder, sample, sources  # noqa: E402

FAKE_KEY = "sk-" + "DEMO0demo1DEMO2demo3DEMO4"  # made up, shaped like a key so the scan flags it


def fake_local(url, headers, body, timeout):
    """A made-up local Ollama answer (no server, no model)."""
    return 200, json.dumps({"message": {"content": "A short made-up answer from the fake local model."},
                            "prompt_eval_count": 12, "eval_count": 9}).encode()


def demo_config():
    """The shipped config with the general lane switched on (it is local-first, D34)."""
    d = json.loads(Path(config.DEFAULT_CONFIG).read_text(encoding="utf-8"))
    d["lanes"]["general"]["enabled"] = True
    return config.load(d)


def local_calls(store, n=3):
    cfg = demo_config()
    eng = wrapper.Engine(cfg, store, pause.PauseSwitch(store), None,
                         adapters={"ollama": ollama.OllamaProvider(cfg.providers["ollama"], fake_local)})
    return [wrapper.call("general", "Say hello in one line.", agent="jarvis", purpose="summary", engine=eng).ok
            for _ in range(n)]


def seed(home, base, resolver=None):
    store = db.Store(home, base, resolver)
    scratch = tempfile.mkdtemp(prefix="jx-seed-")
    try:
        with store.connect() as conn:
            log = actionlog.ActionLog(conn, list(team.MEMBERS) + ["jarvis", research.AGENT])
            settings = config.load().prospecting
            finder.run_search(conn, AREA, CATEGORY, sources.FixtureSource(data=fixture_data()), settings, year=2026)
            files = sample.SampleFiles(home, base, resolver)
            items = [sample.build(conn, log, team.MAKER, pid, files, sample.PlaceholderRenderer(),
                                  config.ProspectingConfig(ai_step=False))["item"]
                     for pid in finder.flagged_without_item(conn)]
            idea, _ = aq.submit(conn, log, research.AGENT, None, "none", research.brief("Weekend lawn care in Springfield"),
                                False, action="research_idea")
            notes = os.path.join(scratch, "notes.md")
            Path(notes).write_text("# Bakery\nRosa's Bakery opens at 7 on weekdays.\n\n# Keys\nOld test key %s\n\n"
                                   "# Car\nOil change due in March.\n" % FAKE_KEY, encoding="utf-8")
            staged = memory.import_file(conn, log, notes, source="demo notes", actor="cj_cli")
            sk_dir = os.path.join(scratch, "bakery-helper")
            os.makedirs(sk_dir)
            Path(sk_dir, "SKILL.md").write_text("---\nname: bakery-helper\ndescription: Writes friendly bakery copy "
                                                "(demo).\n---\n# Bakery helper\nA made-up skill for the demo.\n",
                                                encoding="utf-8")
            Path(sk_dir, "tool.py").write_text("import subprocess  # flagged by the scan; never run\n", encoding="utf-8")
            skill = skills.import_source(conn, log, sk_dir)
            local.switch(conn, log, True, "cj_cli")
            made = seed_agents(conn, log, home, base, resolver, store)
        calls = local_calls(store)
    finally:
        remove_fixture(scratch)
    return {"website_items": items, "idea": idea, "memory_staged": staged[0], "memory_flagged": staged[1],
            "skill": skill[0], "local_calls_ok": sum(calls), "agents": made}


def demo_engine(store):
    """The sphere round's demo: the one wrapper engine with only the fake local model in it, so CJ's
    queued agent tasks and Jarvis Chat get a made-up answer and nothing leaves this PC."""
    cfg = config.load()
    return wrapper.Engine(cfg, store, pause.PauseSwitch(store), None,
                          adapters={"ollama": ollama.OllamaProvider(cfg.providers["ollama"], fake_local)})


def seed_agents(conn, log, home, base, resolver, store):
    """Two made-up agents with grants, a schedule, a finished task with its answer and a card for CJ."""
    from jarvis_engine import agents, grants
    ah = agents.Home(home, base, resolver)
    agents.create(conn, log, ah, {"name": "week-planner", "purpose": "Plans my week from my notes",
                                  "instructions": "Answer in short bullet points. Mention anything due this week.",
                                  "goals": ["Keep Mondays light", "Flag anything overdue"],
                                  "schedule": {"kind": "daily", "at": "07:30", "task": "Plan today"},
                                  "quiet": {"from": "22:00", "to": "07:00"}, "temperature": 0.3}, "cj_cli")
    agents.create(conn, log, ah, {"name": "site-reader", "purpose": "Reads the town council's public pages",
                                  "model": "auto", "data_class": "public"}, "cj_cli")
    for name, tool, scope in (("week-planner", "use_ai", {}), ("week-planner", "write_output", {}),
                              ("week-planner", "create_task", {}), ("week-planner", "read_folders",
                                                                    {"folders": [r"D:\Notes\Planning"]}),
                              ("site-reader", "use_ai", {}),
                              ("site-reader", "fetch_public_url", {"domains": ["example.org", "*.example.gov"]})):
        grants.give(conn, log, name, tool, scope, "cj_cli")
    eng = demo_engine(store)
    t = agents.task_create(conn, log, "week-planner", "Plan Tuesday around the dentist", "cj_gui", "cj_gui")
    agents.task_state(conn, t, "running")
    r = agents.run(conn, log, ah, "week-planner", "Plan Tuesday around the dentist", eng, "cj_cli")
    agents.task_state(conn, t, "done" if r["ok"] else "failed", why=r["reason"], result=r["result"])
    agents.task_create(conn, log, "week-planner", "Draft Friday's shopping list", "cj_gui", "cj_gui")
    conn.execute("INSERT INTO agent_card (ts, agent, kind, title, body) VALUES (datetime('now'), 'week-planner', "
                 "'approval', 'Move the gym to Thursday?', 'Tuesday is full; Thursday evening is free.')")
    # a made-up chat: one answer and one drafted agent waiting for CJ's Confirm (nothing is made until then)
    for role, text, draft in (
            ("user", "What's waiting for me?", None),
            ("jarvis", "Three website samples and one research idea wait in Approvals, and week-planner left you a "
                       "proposal. Jarvis itself is healthy.", None),
            ("user", "Make me an agent that checks my bills each Monday.", None),
            ("jarvis", "Here is a draft. Confirm it and it can use local AI; give it more tools in its console.",
             {"kind": "agent", "spec": {"name": "bill-checker", "purpose": "Checks which bills are due this week",
                                        "instructions": "List each bill, its amount and its due date. Flag anything late."}})):
        conn.execute("INSERT INTO chat_message (ts, role, text, state, draft, draft_state) VALUES (datetime('now'), ?, ?, "
                     "'done', ?, ?)", (role, text, json.dumps(draft) if draft else None, "waiting" if draft else None))
    return ["week-planner", "site-reader"]
