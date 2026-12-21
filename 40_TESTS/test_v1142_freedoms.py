"""v1.1.42 (D169): the three freedom switches and the trusted list: off by default, fail closed, CJ only."""
import json
import sqlite3
import unittest
import engine_support  # noqa: F401  (puts 20_SRC on the path)
from jarvis_engine import freedoms as fr


def conn():
    c = sqlite3.connect(":memory:")
    c.execute("CREATE TABLE engine_state (key TEXT PRIMARY KEY, value TEXT, ts TEXT)")
    return c


class Log:
    def __init__(self):
        self.rows = []

    def write(self, *a, **k):
        self.rows.append((a, k))


class Freedoms(unittest.TestCase):
    def test_everything_off_by_default(self):
        c = conn()
        for s in fr.SWITCHES:
            self.assertFalse(fr.enabled(c, s))
        self.assertEqual(fr.trusted(c), [])

    def test_damaged_value_reads_off(self):
        for raw in ("not json", "[]", json.dumps({"switches": {"trusted_send": True}, "trusted": ["Bad Name <a@b.c>"]}),
                    json.dumps({"switches": {"trusted_send": "yes"}, "trusted": []}), json.dumps({"switches": 1, "trusted": []})):
            c = conn()
            c.execute("INSERT INTO engine_state VALUES (?, ?, '0')", (fr.KEY, raw))
            with self.subTest(raw=raw):
                self.assertFalse(fr.enabled(c, "trusted_send"))
                self.assertEqual(fr.trusted(c), [])

    def test_only_cj_changes(self):
        c = conn()
        for actor in ("agent", "core", "chat", "cj", "service", "cj_gui "):
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                fr.set_switch(c, None, "trash_alone", False, actor, step_up="fresh")
            with self.subTest(actor=actor), self.assertRaises(PermissionError):
                fr.set_trusted(c, None, "a@example.com", True, actor, step_up="fresh")

    def test_phone_raises_only_with_password(self):
        c = conn()
        with self.assertRaises(PermissionError):
            fr.set_switch(c, None, "trusted_send", True, "cj_phone")
        with self.assertRaises(PermissionError):
            fr.set_trusted(c, None, "a@example.com", True, "cj_phone")
        fr.set_switch(c, None, "trusted_send", True, "cj_phone", step_up="fresh")
        fr.set_trusted(c, None, "a@example.com", True, "cj_phone", step_up="fresh")
        self.assertEqual(fr.trusted(c), ["a@example.com"])
        fr.set_trusted(c, None, "a@example.com", False, "cj_phone")
        fr.set_switch(c, None, "trusted_send", False, "cj_phone")
        self.assertFalse(fr.enabled(c, "trusted_send"))

    def test_list_needs_the_switch_and_exact_addresses(self):
        c = conn()
        fr.set_trusted(c, None, "a@example.com", True, "cj_gui")
        self.assertEqual(fr.trusted(c), [])
        fr.set_switch(c, None, "trusted_send", True, "cj_gui")
        self.assertEqual(fr.trusted(c), ["a@example.com"])
        for bad in ("A@example.com", "a@example.com, b@example.com", "Ann <a@example.com>", "a@example", " a@example.com",
                    "a@example.com\n", "", None, 5, ".a@example.com", "a.@example.com", "a..b@example.com"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                fr.set_trusted(c, None, bad, True, "cj_gui")

    def test_list_cap_and_log_without_addresses(self):
        c, log = conn(), Log()
        for i in range(fr.MAX_TRUSTED):
            fr.set_trusted(c, log, "p%d@example.com" % i, True, "cj_gui")
        with self.assertRaises(ValueError):
            fr.set_trusted(c, log, "extra@example.com", True, "cj_gui")
        self.assertNotIn("@", json.dumps(log.rows))

    def test_view_texts(self):
        v = fr.view(conn())
        self.assertEqual([s["name"] for s in v["switches"]], list(fr.SWITCHES))
        self.assertTrue(all(not s["on"] for s in v["switches"]))
        self.assertIn("2 minutes", v["switches"][0]["what"])


if __name__ == "__main__":
    unittest.main()
