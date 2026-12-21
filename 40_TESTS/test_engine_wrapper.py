"""The one provider-call wrapper (D3, D8, D10, D21, D24 Step 2 items 4, 7-10, audit O1/O5, D25).

Fake providers, fake transports and a fake Claude runner only; every test runs with sockets and
process starts blocked (engine_support.forbid_network_and_spawn) and a temp data root."""
import dataclasses
import json
import sys
import threading
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import config, db, lanes, pause, trace, wrapper  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.openai_compat import ProviderError, Reply  # noqa: E402
from jarvis_engine.wrapper import Engine, call  # noqa: E402

KEYS = {"groq": "k-groq", "cerebras": "k-cerebras", "openrouter": "k-openrouter"}


class FakeProvider:
    def __init__(self, cfg, script=None):
        self.cfg = cfg
        self.script = list(script or [Reply("from " + cfg.id, 3, 4, 0.0)])
        self.attempts = []
        self.last_spawned = False

    id = property(lambda self: self.cfg.id)
    kind = property(lambda self: self.cfg.kind)
    model = property(lambda self: self.cfg.model)

    def attempt(self, req, key):
        self.attempts.append({"prompt": req.prompt, "key": key})
        item = self.script.pop(0) if self.script else ProviderError("bad_response")
        if isinstance(item, Exception):
            raise item
        return item


def no_transport(url, headers, body, timeout):
    raise AssertionError("no HTTP provider should be reached here")


class FakeRunner:
    """v1.1.23 (D121): answers the subscription check, then the model call (claude_cli's JSON result)."""

    def __init__(self):
        self.calls = []

    def __call__(self, argv, stdin_text, env, timeout, cwd=None, cancelled=None, merge_stderr=False):
        self.calls.append(argv)
        if list(argv[1:]) == ["auth", "status", "--json"]:
            return 0, json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"})
        return 0, json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                              "result": "claude says hi"})


class WrapperCase(unittest.TestCase):
    def setUp(self):
        self._iso = forbid_network_and_spawn()
        self._iso.__enter__()
        self._home = temp_home()
        self.base, self.home, self.vols = self._home.__enter__()
        self.store = db.Store(self.home, self.base, self.vols)
        self.switch = pause.PauseSwitch(self.store)

    def tearDown(self):
        self._home.__exit__(None, None, None)
        self._iso.__exit__(None, None, None)

    def engine(self, cfg, scripts=None, keys=KEYS, key_backend=None, adapters=None, **kw):
        if adapters is None:
            adapters = {pid: FakeProvider(p, (scripts or {}).get(pid)) for pid, p in cfg.providers.items()}
        return Engine(cfg, self.store, self.switch, KeyStore(key_backend or FakeKeyBackend(keys)), adapters=adapters, **kw)

    def rows(self, call_id):
        with self.store.connect() as c:
            return [(r["provider"], r["attempt_no"], r["outcome"]) for r in trace.rows_for_call(c, call_id)]

    def all_rows(self):
        with self.store.connect() as c:
            cur = c.execute("SELECT * FROM call_log ORDER BY id")
            names = [d[0] for d in cur.description]
            return [dict(zip(names, r)) for r in cur.fetchall()]


class Chain(WrapperCase):
    def test_first_provider_answers(self):
        eng = self.engine(config.load(config_dict()))
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.text, r.provider, r.reason, r.attempts), (True, "from groq", "groq", "ok", 1))
        self.assertEqual(self.rows(r.call_id), [("groq", 1, "ok")])
        self.assertEqual(eng.providers["groq"].attempts[0]["key"], "k-groq")

    def test_failure_falls_through_once_each_no_retry(self):
        eng = self.engine(config.load(config_dict()), {"groq": [ProviderError("rate_limited", 429)],
                                                       "cerebras": [ProviderError("timeout")]})
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.provider, r.attempts), (True, "openrouter", 3))
        self.assertEqual([len(eng.providers[p].attempts) for p in ("groq", "cerebras", "openrouter")], [1, 1, 1])
        self.assertEqual(self.rows(r.call_id), [("groq", 1, "rate_limited"), ("cerebras", 2, "timeout"),
                                                ("openrouter", 3, "ok")])

    def test_all_fail_and_disabled_claude_is_skipped_not_counted(self):
        eng = self.engine(config.load(config_dict()), {p: [ProviderError("http_error", 500)]
                                                       for p in ("groq", "cerebras", "openrouter")})
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "all_failed", 3))
        self.assertEqual(self.rows(r.call_id)[-1], ("claude", 0, "refused_disabled"))
        self.assertEqual(eng.providers["claude"].attempts, [])

    def test_disabled_entry_is_not_an_attempt_and_not_charged(self):
        d = config_dict()
        d["providers"]["groq"]["enabled"] = False
        d["agents"]["worker"]["cap_per_day"] = 1
        eng = self.engine(config.load(d))
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.provider, r.attempts), (True, "cerebras", 1))
        self.assertEqual(self.rows(r.call_id), [("groq", 0, "refused_disabled"), ("cerebras", 1, "ok")])

    def test_unexpected_exception_is_a_category_only(self):
        eng = self.engine(config.load(config_dict()), {"groq": [RuntimeError("boom with k-groq inside")]})
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual(self.rows(r.call_id)[0], ("groq", 1, "bad_response"))
        self.assertTrue(r.ok)

    def test_demotion_is_off_until_thresholds_exist(self):
        self.assertFalse(wrapper.demoted("groq"))


class DataClass(WrapperCase):
    """D8 and audit O1: the effective class over lane, trusted ancestry and carried context.
    D106 (CJ, 2026-11-14): sensitive work may use free cloud too, so the class no longer refuses a
    free provider; it is still computed over the whole ancestry and context and recorded per call."""

    def free_only(self, d):
        d["lanes"]["web"]["chain"] = ["groq", "cerebras", "openrouter"]
        return d

    def assert_served_as_sensitive(self, eng, r, ancestors=None):
        self.assertEqual((r.ok, r.provider, r.reason, r.attempts), (True, "groq", "ok", 1))
        self.assertEqual(len(eng.providers["groq"].attempts), 1)
        rows = [x for x in self.all_rows() if x["call_id"] == r.call_id]
        self.assertTrue(rows and all(x["data_class"] == "sensitive" for x in rows), rows)
        if ancestors is not None:
            self.assertTrue(all(x["ancestors"] == ancestors for x in rows), rows)

    def test_sensitive_lane_reaches_free_cloud_d106(self):
        eng = self.engine(config.load(config_dict(lane_class="sensitive")))
        r = call("web", "aitools notes", agent="worker", purpose="summary", engine=eng)
        self.assert_served_as_sensitive(eng, r)
        self.assertEqual(self.rows(r.call_id), [("groq", 1, "ok")])
        self.assertFalse(any(x[2] == "refused_class" for x in self.rows(r.call_id)))

    def test_o1_sensitive_parent_public_child_lane_free_provider(self):
        d = self.free_only(config_dict())
        d["agents"]["manager"]["data_class"] = "sensitive"
        d["agents"]["worker"]["data_class"] = "sensitive"  # config refuses a wider child
        eng = self.engine(config.load(d))
        r = call("web", "parent's private work", agent="worker", purpose="summary", engine=eng)
        self.assert_served_as_sensitive(eng, r, ancestors="manager/jarvis")

    def test_o1_forged_wider_child_is_still_classed_sensitive(self):
        d = self.free_only(config_dict())
        d["agents"]["manager"]["data_class"] = "sensitive"
        d["agents"]["worker"]["data_class"] = "sensitive"
        cfg = config.load(d)
        agents = dict(cfg.agents)
        agents["worker"] = dataclasses.replace(agents["worker"], data_class="public")  # bypassing load
        eng = self.engine(dataclasses.replace(cfg, agents=agents))
        self.assert_served_as_sensitive(eng, call("web", "x", agent="worker", purpose="summary", engine=eng))

    def test_o1_delegation_carries_the_class_into_a_public_lane(self):
        d = self.free_only(config_dict())
        d["agents"]["manager"]["data_class"] = "sensitive"
        d["agents"]["worker"]["data_class"] = "sensitive"
        d["agents"]["helper"] = {"parent": "jarvis", "data_class": "public", "cap_per_day": 5}
        cfg = config.load(d)
        eng = self.engine(cfg)
        handed = lanes.delegate(cfg, "manager", lanes.Tagged("summarise the work file", "public"))
        self.assertEqual(handed.data_class, "sensitive")
        r = call("web", handed.text, agent="helper", purpose="summary", context=[handed], engine=eng)
        self.assert_served_as_sensitive(eng, r)
        ok = call("web", "public task", agent="helper", purpose="summary",
                  context=[lanes.delegate(cfg, "jarvis", lanes.Tagged("t", "public"))], engine=eng)
        self.assertTrue(ok.ok)
        self.assertTrue(all(x["data_class"] == "public" for x in self.all_rows() if x["call_id"] == ok.call_id))

    def test_o1_retrieval_carries_the_class_into_a_public_lane(self):
        eng = self.engine(config.load(self.free_only(config_dict())))
        note = lanes.retrieved("from personal memory", "sensitive")
        r = call("web", "answer using: " + note.text, agent="worker", purpose="summary", context=[note], engine=eng)
        self.assert_served_as_sensitive(eng, r)
        ok = call("web", "q", agent="worker", purpose="summary", context=[lanes.retrieved("web page", "public")], engine=eng)
        self.assertTrue(ok.ok)
        self.assertTrue(all(x["data_class"] == "public" for x in self.all_rows() if x["call_id"] == ok.call_id))


class Refusals(WrapperCase):
    def test_pause_blocks_and_survives_a_restart(self):
        cfg = config.load(config_dict())
        self.switch.pause()
        eng = self.engine(cfg)
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.reason, r.attempts), ("refused_paused", 0))
        restarted = Engine(cfg, db.Store(self.home, self.base, self.vols), pause.PauseSwitch(db.Store(self.home, self.base, self.vols)),
                           KeyStore(FakeKeyBackend(KEYS)), adapters=eng.providers)
        self.assertEqual(call("web", "x", agent="worker", purpose="summary", engine=restarted).reason, "refused_paused")
        self.assertEqual(sum(len(p.attempts) for p in eng.providers.values()), 0)
        self.switch.resume()
        self.assertTrue(call("web", "x", agent="worker", purpose="summary", engine=restarted).ok)

    def test_missing_key_skips_that_provider(self):
        eng = self.engine(config.load(config_dict()), keys={"cerebras": "k-c"})
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.provider, r.attempts), ("cerebras", 1))
        self.assertEqual(self.rows(r.call_id)[0], ("groq", 0, "refused_no_key"))

    def test_key_store_unavailable_refuses_every_keyed_provider(self):
        backend = FakeKeyBackend(KEYS, fail=True)
        eng = self.engine(config.load(config_dict()), key_backend=backend)
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.attempts), (False, 0))
        self.assertEqual([x[2] for x in self.rows(r.call_id)], ["refused_no_key"] * 3 + ["refused_disabled"])
        self.assertEqual(len(backend.reads), 1)  # fail closed: it is not asked again in this call

    def test_cap_reached_stops_the_chain(self):
        d = config_dict()
        d["lanes"]["web"]["cap_per_day"] = 1
        eng = self.engine(config.load(d))
        self.assertTrue(call("web", "x", agent="worker", purpose="summary", engine=eng).ok)
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.reason, r.attempts), ("refused_cap", 0))
        self.assertEqual(len(eng.providers["groq"].attempts), 1)
        self.assertEqual(len(eng.providers["cerebras"].attempts), 0)  # a cap is not a provider fault

    def test_paid_routing_refused_at_call_time(self):
        cfg = config.load(config_dict())
        # a paid kind is already dropped by the class filter (no class allows paid_cloud); a priced
        # model of an allowed kind is caught by the spend check itself
        for change, first in (({"price_in_per_mtok": 0.5}, "refused_spend"), ({"kind": "paid_cloud"}, "refused_class")):
            eng = self.engine(cfg)
            eng.providers["groq"].cfg = dataclasses.replace(cfg.providers["groq"], **change)  # changed after load
            eng.providers["openrouter"].cfg = dataclasses.replace(cfg.providers["openrouter"], model="openai/gpt-x")
            eng.providers["cerebras"].script = [ProviderError("timeout")]
            with self.subTest(change=change):
                r = call("web", "x", agent="worker", purpose="summary", engine=eng)
                self.assertEqual(self.rows(r.call_id)[:3], [("groq", 0, first), ("cerebras", 1, "timeout"),
                                                             ("openrouter", 0, "refused_spend")])
                self.assertEqual(len(eng.providers["groq"].attempts) + len(eng.providers["openrouter"].attempts), 0)

    def test_labels_are_validated_and_never_stored_raw(self):
        eng = self.engine(config.load(config_dict()))
        bad = [call("web", "x", agent="worker", purpose="sk-or-v1-LEAKED-purpose", engine=eng),
               call("web", "x", agent="gsk_LEAKED_agent", purpose="summary", engine=eng),
               call("LEAKED-lane", "x", agent="worker", purpose="summary", engine=eng),
               call("web", "", agent="worker", purpose="summary", engine=eng)]
        self.assertTrue(all(r.reason == "refused_config" and r.attempts == 0 for r in bad))
        rows = self.all_rows()
        self.assertEqual({(x["purpose"], x["agent"], x["lane"]) for x in rows},
                         {("invalid", "worker", "web"), ("summary", "unknown", "web"), ("summary", "worker", "unknown"),
                          ("summary", "worker", "web")})  # the last one: an empty prompt
        self.assertNotIn("LEAKED", json.dumps(rows))
        self.assertEqual({x["caller"] for x in rows}, {__name__ + ".test_labels_are_validated_and_never_stored_raw"})

    def test_shipped_config_refuses_everything(self):
        cfg = config.load()
        eng = self.engine(cfg)
        r = call("general", "x", agent="jarvis", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.attempts), (False, 0))
        self.assertEqual(sum(len(p.attempts) for p in eng.providers.values()), 0)


class PauseAtAdmission(WrapperCase):
    """Audit S2-2: a persisted pause blocks every NEW attempt, checked when each attempt is reserved
    (in the same transaction as the caps), including every fallback attempt. The pause comes from
    another thread with its own connection, at a point fixed by a barrier."""

    def pause_from_another_thread(self):
        """A function that, when called on the call's thread, waits until another thread has
        persisted a pause through its own store and switch, then returns."""
        barrier, done = threading.Barrier(2, timeout=10), threading.Event()

        def pauser():
            barrier.wait()
            pause.PauseSwitch(db.Store(self.home, self.base, self.vols)).pause()
            done.set()

        t = threading.Thread(target=pauser, daemon=True)
        t.start()
        fired = []

        def hold_until_paused():
            if not fired:
                fired.append(True)
                barrier.wait()
                self.assertTrue(done.wait(10), "the pause was not persisted")
            t.join(10)
        return hold_until_paused

    def test_pause_persisted_during_key_lookup_means_zero_attempts(self):
        hold = self.pause_from_another_thread()

        class PausingBackend(FakeKeyBackend):
            def read(self, target):
                hold()  # the call is inside present()/read() while the pause lands
                return super().read(target)

        eng = self.engine(config.load(config_dict()), key_backend=PausingBackend(KEYS))
        with self.assertLogs("jarvis_engine", level="INFO") as logs:
            r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertTrue(self.switch.paused())
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_paused", 0))
        self.assertEqual(sum(len(p.attempts) for p in eng.providers.values()), 0)
        self.assertEqual(self.rows(r.call_id), [("groq", 0, "refused_paused")])
        self.assertTrue(any("paused" in m and r.call_id in m for m in logs.output), logs.output)

    def test_pause_between_attempt_one_and_two_stops_the_fallback(self):
        hold = self.pause_from_another_thread()
        cfg = config.load(config_dict())
        eng = self.engine(cfg)

        class FailsWhilePauseLands(FakeProvider):
            def attempt(self, req, key):
                self.attempts.append({"prompt": req.prompt, "key": key})
                hold()
                raise ProviderError("timeout")

        eng.providers["groq"] = FailsWhilePauseLands(cfg.providers["groq"])
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_paused", 1))
        self.assertEqual(len(eng.providers["groq"].attempts), 1)
        self.assertEqual([len(eng.providers[p].attempts) for p in ("cerebras", "openrouter")], [0, 0])
        self.assertEqual(self.rows(r.call_id), [("groq", 1, "timeout"), ("cerebras", 0, "refused_paused")])

    def test_an_attempt_already_sent_is_not_cancelled(self):
        """Documented behaviour: a pause stops new attempts; one already admitted runs to its end."""
        hold = self.pause_from_another_thread()
        cfg = config.load(config_dict())
        eng = self.engine(cfg)

        class AnswersWhilePauseLands(FakeProvider):
            def attempt(self, req, key):
                hold()
                return super().attempt(req, key)

        eng.providers["groq"] = AnswersWhilePauseLands(cfg.providers["groq"])
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.provider, r.attempts), (True, "groq", 1))
        self.assertTrue(self.switch.paused())
        self.assertEqual(call("web", "x", agent="worker", purpose="summary", engine=eng).reason, "refused_paused")

    def test_killed_and_unreadable_states_block_admission_too(self):
        from jarvis_engine import caps
        cfg = config.load(config_dict())
        row = dict(trace.base_row("c", "worker", ["manager", "jarvis"], "web", "public", "summary", "m.f", "x"),
                   attempt_no=1, provider="groq", provider_kind="free_cloud", model="m")
        for state in ("killed", "weird"):
            with self.subTest(state=state), self.store.connect() as c:
                c.execute("INSERT INTO engine_state VALUES ('pause', ?, 't') ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                          (state,))
                row_id, why = caps.reserve(c, row, caps.limits_for(cfg, ["worker", "manager", "jarvis"], "web", "groq"))
                self.assertEqual((row_id, why[0]), (None, "pause"))
                self.assertEqual(c.execute("SELECT COUNT(*) FROM call_log").fetchone()[0], 0)


class ClaudeLane(WrapperCase):
    """D24 Step 2 item 4: DISABLED with cap 0 by default; refused, recorded, nothing started."""

    # v1.1.23 (D121): a subscription lane serves only a caller that states clean content and its origin, and
    # only under CJ's runtime cap (default 0)
    CLEAN = {"origin": "cj_typed", "mail_tainted": False}

    def claude_engine(self, d, runner, environ=None, cj_cap=5):
        d["lanes"]["web"]["chain"] = ["claude"]
        cfg = config.load(d)
        if cj_cap:
            from jarvis_engine import subscription_lanes

            class _Log:
                def write(self, *a, **kw):
                    pass
            with self.store.connect() as c:
                subscription_lanes.set_cap(c, _Log(), "claude", cj_cap, "cj_cli")
        return Engine(cfg, self.store, self.switch, KeyStore(FakeKeyBackend(KEYS)), runner=runner,
                      transport=no_transport, environ=environ if environ is not None else {"PATH": "x"})

    def test_disabled_is_refused_recorded_and_spawns_nothing(self):
        runner = FakeRunner()
        eng = self.claude_engine(config_dict(lane_class="sensitive"), runner)
        r = call("web", "x", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "refused_disabled", 0))
        self.assertEqual(runner.calls, [])
        self.assertEqual([(x["provider"], x["outcome"], x["spawned"]) for x in self.all_rows()],
                         [("claude", "refused_disabled", 0)])

    def test_enabled_with_cap_zero_is_refused_before_any_start(self):
        runner = FakeRunner()
        d = config_dict(claude_enabled=True)
        eng = self.claude_engine(d, runner, cj_cap=0)  # D121: CJ's runtime cap unset = 0, whatever the config says
        r = call("web", "x", agent="worker", purpose="summary", engine=eng, **self.CLEAN)
        self.assertEqual((r.reason, r.attempts), ("refused_disabled", 0))  # D121: a cap of 0 means the lane is off
        self.assertEqual(runner.calls, [])

    def test_enabled_lane_uses_only_the_injected_runner(self):
        runner = FakeRunner()
        eng = self.claude_engine(config_dict(claude_enabled=True, lane_class="sensitive"), runner)
        r = call("web", "private", agent="worker", purpose="summary", engine=eng, **self.CLEAN)
        self.assertEqual((r.ok, r.text, r.provider), (True, "claude says hi", "claude"))
        self.assertEqual(len(runner.calls), 2)  # the subscription check, then the one model call
        self.assertEqual([(x["outcome"], x["spawned"], x["prompt_chars"]) for x in self.all_rows()], [("ok", 1, None)])

    def test_api_key_in_environment_blocks(self):
        runner = FakeRunner()
        eng = self.claude_engine(config_dict(claude_enabled=True), runner, environ={"ANTHROPIC_API_KEY": "x"})
        r = call("web", "x", agent="worker", purpose="summary", engine=eng, **self.CLEAN)
        self.assertEqual((r.ok, r.attempts), (False, 1))
        self.assertEqual([(x["outcome"], x["spawned"]) for x in self.all_rows()], [("key_present_blocked", 0)])
        self.assertEqual(runner.calls, [])

    def test_full_outbound_pool_refuses_claude_and_runs_nothing(self):
        """Audit A1-01 (D31): with 4 blocked outbound workers an enabled Claude call is refused
        (busy, recorded network_error, not spawned) and its runner never runs."""
        from test_engine_claude import FullPool
        pool = FullPool()
        self.addCleanup(pool.release)
        runner = FakeRunner()
        eng = self.claude_engine(config_dict(claude_enabled=True, lane_class="sensitive"), runner)
        r = call("web", "x", agent="worker", purpose="summary", engine=eng, **self.CLEAN)
        self.assertEqual((r.ok, r.reason, r.attempts), (False, "all_failed", 1))
        self.assertEqual(runner.calls, [])
        self.assertEqual([(x["provider"], x["outcome"], x["spawned"]) for x in self.all_rows()],
                         [("claude", "network_error", 0)])
        self.assertTrue(pool.release())


class EndToEndHttp(WrapperCase):
    """The real adapters with fake transports: OpenRouter is reached when Groq and Cerebras fail."""

    def test_openrouter_through_a_fake_transport(self):
        seen = []

        def transport(url, headers, body, timeout):
            seen.append(url)
            if "openrouter.ai" in url:
                return 200, json.dumps({"choices": [{"message": {"content": "free answer"}}],
                                        "usage": {"prompt_tokens": 1, "completion_tokens": 2}}).encode()
            return (429 if "groq" in url else 503), b""

        cfg = config.load(config_dict())
        eng = Engine(cfg, self.store, self.switch, KeyStore(FakeKeyBackend(KEYS)), transport=transport,
                     runner=FakeRunner(), environ={})
        r = call("web", "hello", agent="worker", purpose="summary", engine=eng)
        self.assertEqual((r.ok, r.text, r.provider, r.attempts), (True, "free answer", "openrouter", 3))
        self.assertEqual(seen, ["https://api.groq.com/openai/v1/chat/completions",
                                "https://api.cerebras.ai/v1/chat/completions",
                                "https://openrouter.ai/api/v1/chat/completions"])
        self.assertEqual(self.rows(r.call_id), [("groq", 1, "rate_limited"), ("cerebras", 2, "http_error"),
                                                ("openrouter", 3, "ok")])
        rows = self.all_rows()
        self.assertEqual([x["http_status"] for x in rows], [429, 503, None])
        self.assertEqual(rows[-1]["cost_usd"], 0.0)
        self.assertEqual(rows[-1]["prompt_chars"], len("hello"))  # public call: length and hash only

    def test_recover_marks_old_in_flight_rows(self):
        eng = self.engine(config.load(config_dict()))
        self.assertEqual(eng.recover(), 0)


if __name__ == "__main__":
    unittest.main()
