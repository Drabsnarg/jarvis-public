"""v1.1.39 audit r6 HIGH: the accidental-secret check for text CJ types reads more of the ways a secret is written (a password
said in words, key=..., account_number, an SSN without hyphens), and the search guard itself uses it. Ordinary searches that only
talk about passwords or accounts still go out (D161)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
from jarvis_engine import chat, query_privacy as qp, research_desk as rd  # noqa: E402

SECRET = ("my password is correcthorse", "the wifi password is Blue42!sky", "password was hunter2", "my gmail password hunter2 fails",
          "my pin is 4821", "key=abcdefgh", "api_key = abcdefgh1", "access_token=abcdef12", "secretKey=abcdef12", "key: abc12345",
          "account_number=12345678", "accountNumber 12345678", "acct-no 12345678", "routing_number 021000021",
          "ssn 078051120", "SSN: 078 05 1120", "social security number 078.05.1120", "social_security=078051120", "078 05 1120",
          "078051120", "ssn \uff10\uff17\uff18\uff10\uff15\uff11\uff11\uff12\uff10", "pass\u200bword: hunter22",
          "https://example.org/?account_number=12345678", "https://example.org/?ssn=078051120", "https://example.org/?pwd=abcd1234",
          "https://example.org/?accountNumber=12345678", "https://example.org/ssn/078051120")
FINE = ("how do I reset my password", "my password is not working on gmail", "my password is wrong", "best password manager 2026",
        "what password is strongest", "bank account with no fees", "checking account bonus 2026", "account manager salary 95000",
        "keyboard key sizes", "key west hotels", "turkey = country", "social security changes 2026", "ssn meaning",
        "Is 123 Main Street safe for my kids?", "call 607 555 0134", "zip 14830 weather", "Robert Examplesen mortgage",
        "pin bar chart trading", "token ring network", "python key error 404", "https://example.org/2026/12/10/story-123456",
        "https://example.org/article/123456789", "https://example.org/forgot-password", "https://example.org/accounts/answer/61416")


class Words(unittest.TestCase):
    def test_each_way_of_writing_a_secret_is_seen(self):
        for text in SECRET:
            with self.subTest(text=text):
                self.assertIsNotNone(qp.typed_secret(text))

    def test_ordinary_searches_still_go_out(self):
        for text in FINE:
            with self.subTest(text=text):
                self.assertIsNone(qp.typed_secret(text))


class Edges(dr.Base):
    def test_the_search_guard_itself_refuses_each_one_and_the_chat_stores_none(self):
        for text in SECRET:
            with self.subTest(text=text):
                with self.assertRaises(rd.ResearchUnavailable):
                    rd.guard(self.conn, text, origin="cj_typed")
                with self.assertRaises(chat.ChatRefused):
                    chat.send(self.conn, self.log, "/websearch " + text, "cj_gui", origin=None)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_message").fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
