"""v1.1.39 audit r7 HIGH: a short labelled PIN or code is an accidental secret too, in a search, a page address and ordinary chat;
ordinary chat also refuses a password said in words and an SSN before anything is stored."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
from jarvis_engine import chat, query_privacy as qp, research_desk as rd  # noqa: E402

PINS = ("PIN: 4821", "pin=4821", "pin 4821", "pin is 4821", "my PIN # 4821", "pin code: 482193", "pin-4821", "PIN number is 4821",
        "cvv 123", "CVC: 1234", "passcode: 4821", "passcode 482193", "password 48213", "pin\n4821")
URLS = ("https://example.org/?pin=4821", "https://example.org/?q=PIN%3A%204821", "https://example.org/pin/4821",
        "https://example.org/?q=PIN%253A%25204821", "https://example.org/?user_pin=4821", "https://example.org/?userPin=4821")
CHAT = PINS + ("my password is correcthorse", "the wifi password is Blue42!sky", "my ssn is 078051120", "SSN 078-05-1120",
               "social security number 078 05 1120")
FINE = ("connect pin 13 to ground", "gpio pin 7 voltage", "pin the note please", "bowling pin 10", "how do I change my pin",
        "what is a cvv", "password rules for 2026", "my password is not working", "call the bank about account 12345678",
        "set key=value in the file", "remind me at 4821 Main", "pinned 4821 items", "spin 4821")


class Search(unittest.TestCase):
    def test_a_short_labelled_code_is_a_secret(self):
        for text in PINS + URLS:
            with self.subTest(text=text):
                self.assertIsNotNone(qp.typed_secret(text))

    def test_the_page_is_never_requested(self):
        calls = []
        for url in URLS:
            with self.subTest(url=url), self.assertRaises(rd.ResearchUnavailable):
                rd.web_fetch(url, transport=lambda *a: calls.append(a))
        self.assertEqual(calls, [])


class Chat(dr.Base):
    def test_ordinary_chat_and_each_command_refuse_one_before_storing(self):
        for text in CHAT:
            for lead in ("", "/websearch ", "/research ", "/fetch ", "/remember ", "remember that "):
                with self.subTest(text=text, lead=lead), self.assertRaises(chat.ChatRefused):
                    chat.send(self.conn, self.log, lead + text, "cj_gui", origin=None)
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM chat_message").fetchone()[0], 0)

    def test_the_search_guard_refuses_one(self):
        for text in PINS[:-1]:
            with self.subTest(text=text), self.assertRaises(rd.ResearchUnavailable):
                rd.guard(self.conn, text, origin="cj_typed")

    def test_talk_about_pins_and_accounts_is_still_fine(self):
        for text in FINE:
            with self.subTest(text=text):
                chat.check(text, "cj_gui")


if __name__ == "__main__":
    unittest.main()
