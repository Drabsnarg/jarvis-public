"""v1.1.39 audit r4 LOWs: a search query holding a secret is never kept in this chat's query list; a network-share path is not
a local voice path."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
import test_d159_voice as tv  # noqa: E402
from jarvis_engine import chat_web, voice  # noqa: E402

CARD = "4111 1111 1111 1111"


class Queries(dr.Base):
    def test_a_query_holding_a_secret_is_refused_and_not_kept(self):
        chat_web.mark(self.conn, "memory")
        out = chat_web.run(self.conn, self.c, "web_search", {"query": "who owns card " + CARD}, [])
        self.assertFalse(out["ok"])
        kept = self.conn.execute("SELECT value FROM engine_state WHERE key = ?", (chat_web.QUERIES_KEY,)).fetchone()
        self.assertNotIn("4111", kept[0] if kept else "")

    def test_an_ordinary_query_is_still_kept_for_the_split_fact_check(self):
        chat_web.mark(self.conn, "memory")
        chat_web.run(self.conn, self.c, "web_search", {"query": "public copper lanterns"}, [])
        kept = self.conn.execute("SELECT value FROM engine_state WHERE key = ?", (chat_web.QUERIES_KEY,)).fetchone()
        self.assertIn("copper", kept[0])


class Share(unittest.TestCase):
    def test_a_network_share_is_refused_before_it_is_touched(self):
        for share in ("\\\\server\\share\\python.exe", "//server/share/python.exe"):
            with self.subTest(share=share), mock.patch.object(voice.os, "lstat", side_effect=AssertionError("touched")):
                with self.assertRaises(ValueError):
                    voice.checked_interpreter(share)
                with self.assertRaises(ValueError):
                    voice.checked_model(share)


if __name__ == "__main__":
    unittest.main()
