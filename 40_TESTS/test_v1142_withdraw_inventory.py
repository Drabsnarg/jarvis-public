"""v1.1.42 (D169, plan audit r7 L1): every writer of withdrawal state either withdraws held trusted-list emails
(control.withdraws, control._withdraw_held or trusted_send.withdraw) or is on the named exempt list below.

Withdrawal state: the freedoms and autonomy settings, gmail grants, agent pause / kill / lifecycle, task cancel, the engine
pause, a node pause, and the connected Gmail account. A new writer that does neither fails this test."""
import ast
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
SRC = Path(__file__).resolve().parents[1] / "20_SRC"

WRITES = {
    "freedoms": re.compile(r"freedoms\.KEY|\(KEY, json\.dumps\(cur"),
    "autonomy": re.compile(r"autonomy\.KEY|\(KEY, json\.dumps\(cur"),
    "grant": re.compile(r"(INSERT INTO|UPDATE) agent_grant"),
    "task_cancel": re.compile(r"agent_task_control VALUES|UPDATE agent_task_control"),
    "agent_lifecycle": re.compile(r"(INSERT INTO|UPDATE) agent_lifecycle"),
    "agent_pause_kill": re.compile(r"_put\(conn,\s*(agents\.)?(GROUP_PAUSE|PAUSE|KILL)\b"),
    "engine_pause": re.compile(r"_put\(conn,\s*pause_state\.KEY|_write\(\"(paused|killed)\"\)"),
    "node_pause": re.compile(r"_put\(conn,\s*['\"]pause:['\"]"),
    "account": re.compile(r"UPDATE connected_account"),
}
MARKERS = ("withdraws(", "_withdraw_held(", "trusted_send.withdraw(")

# (file under 20_SRC, function) -> why it may write withdrawal state without withdrawing
EXEMPT = {
    ("jarvis_engine/backup_state.py", "safe_database"): "restore: refuses held rows itself and turns every switch off (r1 M4)",
    ("jarvis_engine/freedoms.py", "_save"): "a helper called only by set_switch and set_trusted, which withdraw (see the test)",
    ("jarvis_engine/pause.py", "PauseSwitch.pause"): "no caller outside tests; the sweep and release re-check pause (second line)",
    ("jarvis_engine/pause.py", "PauseSwitch.kill"): "no caller outside tests; the sweep and release re-check pause (second line)",
    ("jarvis_engine/agent_management.py", "create_child"): "a NEW agent (active): nothing of it is held",
    ("jarvis_engine/agent_management.py", "duplicate"): "a NEW agent copy, paused: nothing of it is held",
    ("jarvis_engine/accounts.py", "finish"): "connects an account (raises); release requires stored == connected == profile",
    ("jarvis_engine/accounts.py", "set_calendar_permission"): "the Calendar permission only; Gmail sending is unchanged",
}


def functions(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    src = path.read_text(encoding="utf-8")
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            yield node.name, node, src
        elif isinstance(node, ast.ClassDef):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    yield "%s.%s" % (node.name, sub.name), sub, src


def segment(src, node):
    first = min([node.lineno] + [d.lineno for d in node.decorator_list])
    return "\n".join(src.splitlines()[first - 1:node.end_lineno])


def marked(rel, name):
    """True when this function (its decorators included) withdraws."""
    for fname, node, src in functions(SRC / rel):
        if fname == name:
            return any(m in segment(src, node) for m in MARKERS)
    raise AssertionError("no such function: %s %s" % (rel, name))


def writers():
    out = {}
    for path in sorted(SRC.rglob("*.py")):
        rel = path.relative_to(SRC).as_posix()
        if rel.startswith(("psutil", "skills")) or "/static/" in rel:
            continue
        for name, node, src in functions(path):
            text = segment(src, node)
            kinds = sorted(k for k, rx in WRITES.items() if rx.search(text))
            if kinds:
                out[(rel, name)] = (kinds, any(m in text for m in MARKERS))
    return out


class WithdrawInventory(unittest.TestCase):
    def test_every_writer_withdraws_or_is_exempt(self):
        bad = [(key, kinds) for key, (kinds, withdraws) in writers().items() if not withdraws and key not in EXEMPT]
        self.assertEqual(bad, [], "a writer of withdrawal state must call withdraw or be on EXEMPT with its reason")

    def test_the_named_routes_withdraw(self):
        for key in (("jarvis_engine/freedoms.py", "set_switch"), ("jarvis_engine/freedoms.py", "set_trusted"),
                    ("jarvis_engine/autonomy.py", "set_level"), ("jarvis_engine/grants.py", "give"),
                    ("jarvis_engine/grants.py", "revoke"), ("jarvis_engine/agents.py", "set_paused"),
                    ("jarvis_engine/agents.py", "pause_by_code"), ("jarvis_engine/agents.py", "set_killed"),
                    ("jarvis_engine/agents.py", "task_cancel"), ("jarvis_engine/agent_management.py", "change_lifecycle"),
                    ("jarvis_engine/control.py", "pause"), ("jarvis_engine/worker_config.py", "lifecycle_action"),
                    ("jarvis_engine/accounts.py", "save"), ("jarvis_engine/gmail_oauth.py", "GmailConnector._disconnect_locked")):
            with self.subTest(route=key):
                self.assertTrue(marked(*key), key)

    def test_exempt_entries_are_real_writers(self):
        found = writers()
        for key in EXEMPT:
            with self.subTest(key=key):
                self.assertIn(key, found, "a stale exemption: remove it")
                self.assertFalse(found[key][1], "it withdraws now: remove the exemption")

    def test_freedoms_save_is_called_only_by_withdrawing_routes(self):
        tree = ast.parse((SRC / "jarvis_engine" / "freedoms.py").read_text(encoding="utf-8"))
        callers = sorted(f.name for f in tree.body if isinstance(f, ast.FunctionDef)
                         for n in ast.walk(f) if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "_save")
        self.assertEqual(callers, ["set_switch", "set_trusted"])
        for path in SRC.rglob("*.py"):
            if path.name != "freedoms.py":
                self.assertNotIn("freedoms._save", path.read_text(encoding="utf-8", errors="replace"), path)

    def test_the_scan_sees_a_new_writer(self):
        rx = WRITES["grant"]
        self.assertTrue(rx.search("conn.execute('UPDATE agent_grant SET revoked_ts=?')"))
        self.assertTrue(WRITES["agent_pause_kill"].search("_put(conn, KILL + name, 'killed')"))


if __name__ == "__main__":
    unittest.main()
