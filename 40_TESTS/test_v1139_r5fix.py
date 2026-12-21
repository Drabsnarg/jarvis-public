"""v1.1.39 audit r5 HIGH: an accidental secret CJ types (card, SSN, account number) is refused before a typed search command is
stored, and before any page address holding one is requested (each redirect too). D161 stays: other private details CJ types go
out as typed."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
from jarvis_engine import chat, research_desk as rd  # noqa: E402

SSN = "078-05-1120"
BAD = ("my ssn " + SSN, "account number 12345678", "card 4111 1111 1111 1111")


class Stored(dr.Base):
    def rows(self):
        return self.conn.execute("SELECT COUNT(*) FROM chat_message").fetchone()[0]

    def test_a_typed_command_holding_a_secret_is_refused_before_it_is_stored(self):
        for cmd in ("/websearch", "/WebSearch", "/fetch", "/research", " /websearch"):
            for text in BAD:
                with self.subTest(cmd=cmd, text=text[:8]):
                    try:
                        chat.send(self.conn, self.log, "%s %s" % (cmd, text), "cj_gui", origin=None)
                    except chat.ChatRefused:
                        pass
                    stored = " ".join(r[0] for r in self.conn.execute("SELECT text FROM chat_message"))
                    self.assertFalse([x for x in (SSN, "12345678", "4111") if x in stored], stored)

    def test_a_percent_encoded_address_is_read_decoded(self):
        with self.assertRaises(chat.ChatRefused):
            chat.send(self.conn, self.log, "/fetch https://example.org/?q=account%20number%2012345678", "cj_gui", origin=None)
        self.assertEqual(self.rows(), 0)

    def test_other_private_detail_still_goes_as_typed(self):
        chat.send(self.conn, self.log, "/websearch Is 123 Main Street safe for my kids?", "cj_gui", origin=None)
        self.assertEqual(self.rows(), 1)


class Fetched(unittest.TestCase):
    def setUp(self):
        self.calls = []

    def go(self, url, hops=None):
        hops = hops or {}

        def transport(target, host):
            self.calls.append(target)
            if target in hops:
                return 302, {"location": hops[target]}, b"", False
            return 200, {"content-type": "text/plain"}, b"hello", False
        return rd.web_fetch(url, transport=transport)

    def test_an_address_holding_a_secret_is_never_requested(self):
        for url in ("https://example.org/?ssn=" + SSN, "https://example.org/?q=account%20number%2012345678",
                    "https://example.org/account/12345678", "https://example.org/?c=4111%201111%201111%201111",
                    "https://example.org/?ssn=078%252D05%252D1120"):
            with self.subTest(url=url):
                with self.assertRaises(rd.ResearchUnavailable):
                    self.go(url)
                self.assertEqual(self.calls, [])

    def test_a_redirect_to_one_is_not_followed(self):
        with self.assertRaises(rd.ResearchUnavailable):
            self.go("https://example.org/a", {"https://example.org/a": "https://example.org/?ssn=" + SSN})
        self.assertEqual(self.calls, ["https://example.org/a"])

    def test_an_ordinary_address_and_a_typed_private_detail_are_still_read(self):
        for url in ("https://example.org/2026/12/10/story-123456", "https://example.org/listing/123-main-street"):
            self.assertEqual(self.go(url)["text"], "hello")


if __name__ == "__main__":
    unittest.main()
