"""v1.1.39 audit r8. (H1) the accidental-secret check reads the plain ways of writing a labelled password, PIN, key or token.
(H2) it runs for EVERY search, whoever wrote it (a watchlist CJ saved, an agent, the chat model), and for an agent's page address.
(LOW) the mail rule runner never settles another mail batch that may still be running."""
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_d156_delegate_report as dr  # noqa: E402
import test_d159_rule_runner as rr  # noqa: E402
from jarvis_engine import agent_tools, chat, query_privacy as qp, research_desk as rd  # noqa: E402

SECRET = ("my API key is abcdef123456", "the API key is abcdefghijkl", "api key abcd1234efgh", "the token is abcdef123456",
          "my access token abc123def456", "secret key is abcdef12", "password hunter2xyz", "the password Blue42!sky",
          "my password for gmail is correcthorse", "password for my router is hunter22", "my wifi password at home is Blue42sky",
          "pass: hunter22", "pass=hunter22", "pin for my debit card is 4821", "my debit card pin is 4821", "the pin to the safe is 482193",
          "pin for debit 4821", "passcode for the door: 4821", "login password = hunter22", "pwd hunter22", "passphrase is blue42horse",
          "my PIN is: 4821", "my password is: hunter22", "passcode is: 482193", "my api key is: abcdef123456", "the password was: hunter22",
          "my password is now hunter22", "my password is now correcthorse", "my pin is four eight two one", "my password's hunter22",
          "password -> hunter22", "pin is = 4821", "my pin is now: 4821", "my password is set to hunter22", "PIN (4821)",
          "pin for my card is: 4821", "my password for gmail is: correcthorse", "my PIN is \u201c4821\u201d",
          "change my PIN to 4821", "set my password to hunter22", "my password for gmail hunter22", "reset the passcode to 482193",
          "a password of hunter22", "password for my router hunter22", "api key for weather abcdef123456", "PIN to 4821",
          "https://example.org/?pass=hunter22", "https://example.org/?apikey=abcdef123456", "https://example.org/?auth_token=abcdef12")
FINE = ("my password for gmail is not working", "my password for netflix is expired", "password rules for 2026", "reset password 2026",
        "best password manager 2026", "boarding pass: how to print", "ski pass prices 2026", "mountain pass 2500 feet", "api key is missing error",
        "what is an api key", "api key best practices", "the token is invalid error", "token ring network", "bus pass for seniors",
        "pin for a lapel", "what is the pin for in a grenade", "password protected pdf", "my password keeps failing", "bitcoin token is falling",
        "pass the 2026 budget", "passing 4821 yards", "my password is asking again", "key is stuck in ignition", "house key is lost",
        "my password is: not working", "my password is now expired", "my password is now not working", "pin: how to pin a tweet",
        "change my password to something stronger", "set a pin to unlock my phone", "password must be case-sensitive", "lapel pin, 1984",
        "https://example.org/password/reset", "https://example.org/pass/ski", "https://example.org/token/ethereum")


class Words(unittest.TestCase):
    def test_labelled_secrets_are_seen(self):
        for text in SECRET:
            with self.subTest(text=text):
                self.assertIsNotNone(qp.typed_secret(text))

    def test_ordinary_searches_still_go_out(self):
        for text in FINE:
            with self.subTest(text=text):
                self.assertIsNone(qp.typed_secret(text))
                self.assertIsNone(qp.chat_secret(text))


class Shapes(unittest.TestCase):
    """v1.1.39 audit r9: every label with every ordinary way of joining it to its value, not a hand-picked few."""
    LABELS = {"password": "hunter22", "pin": "4821", "passcode": "482193", "api key": "abcdef123456", "access token": "abcdef123456",
              "passphrase": "blue42horse", "pin code": "4821", "pin number": "4821", "pass word": "hunter22", "pwd": "hunter22"}
    LEADS = ("my {}", "the {}", "{}", "my wifi {}", "the {} for my bank", "my {} for the safe", "{} for gmail", "hi jarvis my {}")
    JOINS = (" is ", " is: ", " was: ", ": ", " : ", " = ", "=", " - ", " -> ", " is now ", " is set to ", " is currently ",
             " is called ", " would be ", " has been ", "'s ", " equals ", ' is "', " is just ", " is actually ", " is still ",
             " is - ", " (", " ... ", " is\n", " number is ", " should be ", " used to be ")

    def test_every_combination_is_seen(self):
        missed = [t for t in (lead.format(label) + join + value for lead in self.LEADS for label, value in self.LABELS.items()
                              for join in self.JOINS) if not qp.typed_secret(t)]
        self.assertEqual(missed, [])


class EveryOrigin(dr.Base):
    BAD = ("PIN: 4821", "my password is correcthorse", "ssn 078051120", "account_number=12345678", "my api key is abcdef123456")

    def test_every_search_origin_refuses_one(self):
        for origin in sorted(qp.ORIGINS):
            for text in self.BAD:
                with self.subTest(origin=origin, text=text), self.assertRaises(rd.ResearchUnavailable):
                    rd.guard(self.conn, text, origin=origin)

    def test_cjs_approval_does_not_pass_one(self):
        with self.assertRaises(rd.ResearchUnavailable) as got:
            rd.guard(self.conn, "PIN: 4821", origin="ai_chat", approved="PIN: 4821")
        self.assertEqual(got.exception.code, "private_query")

    def test_a_watchlist_holding_one_is_never_stored(self):
        for text in self.BAD:
            with self.subTest(text=text), self.assertRaises(rd.ResearchUnavailable):
                rd.add_watchlist(self.conn, "topic", text, next(iter(rd.CADENCES)))
        self.assertEqual(self.conn.execute("SELECT COUNT(*) FROM research_watchlist").fetchone()[0], 0)

    def test_chat_refuses_the_password_and_pin_forms_too(self):
        for text in ("my password for gmail is correcthorse", "pin for my debit card is 4821", "my api key is abcdef123456"):
            with self.subTest(text=text), self.assertRaises(chat.ChatRefused):
                chat.check(text, "cj_gui")

    def test_an_agents_page_address_holding_one_is_never_requested(self):
        ctx = mock.Mock(conn=self.conn, parent=None, parent_ctx=None, memory_facts=False, research_route=None, search_results=set())
        for url in ("https://example.org/?pin=4821", "https://example.org/?pass=hunter22"):
            with self.subTest(url=url), mock.patch.object(agent_tools, "_private_url"), \
                    mock.patch.object(agent_tools, "_memory_url"), self.assertRaises(agent_tools.ToolRefused) as got:
                agent_tools.fetch_public_url(ctx, "a", {"domains": ["example.org"]}, {"url": url})
            self.assertEqual(str(got.exception), "private_detail_in_url")
            ctx.fetch.assert_not_called()


class Settling(rr.Base):
    def test_a_fresh_batch_of_someone_else_is_left_alone_and_an_old_one_is_settled(self):
        self.rule("from @school.edu skip the inbox")
        self.mail("m1")
        self.mail("m2")
        for age, expect in ((5, "pending"), (3600, "not_started")):
            with self.subTest(age=age):
                tri = self.journal()
                rec = {"kind": "agent", "agent": "inbox-watcher", "op": "archive", "label": None, "account": tri.identity(),
                       "ids": ["m2"], "created": tri.clock() - age, "operation_id": "o%d" % age, "proposal_id": "p%d" % age,
                       "proposal_digest": "d", "results": [{"id": "m2", "status": "pending", "action": "archive"}]}
                tri._save("operation", rec["proposal_id"], rec)
                self.go(["m1"])
                got = self.journal().operations[rec["proposal_id"]]
                self.assertEqual(got["results"][0]["status"], expect)


if __name__ == "__main__":
    unittest.main()
