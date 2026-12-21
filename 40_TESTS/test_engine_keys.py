"""Keys and prompts never reach any sink (D9, D21 acceptance case 5, D24 Step 2 item 11, audit O5, T2-1).

What this exercises (corrected for audit T2-1): a marker key and a marker prompt go through the REAL
wrapper and HTTP adapters with fake transports that try to leak them back:
- raised exceptions whose text holds the Authorization header and the request body;
- HTTP error replies that echo the key and the prompt: 401 and 500 with plain bodies, 400 and 429
  with OpenAI-style JSON error bodies;
- a 200 reply that carries an error object (echoing both) instead of an answer, and a malformed one;
- a key-store outage and a paused engine.
A successful reply here is a plain answer without markers. A model reply that itself repeats the key
would be handed to the caller as the reply text; that case is NOT covered by this test.

Every sink is scanned while one connection to the DB stays open, before any checkpoint or close (so
SQLite has not folded or removed its sidecars): the main DB file, its non-empty -wal and its -shm
(raw bytes); console output (stdout and stderr, with a console log handler attached); a file log;
every CallResult field and repr; every exception text; and the JSON the GUI will read
(trace.summary). A canary written through the open connection proves the WAL scan sees fresh
writes. Sockets and process starts are blocked throughout.
"""
import contextlib
import dataclasses
import io
import json
import logging
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeKeyBackend, config_dict, forbid_network_and_spawn, temp_home  # noqa: E402
from jarvis_engine import config, db, pause, trace  # noqa: E402
from jarvis_engine.keystore import KeyStore  # noqa: E402
from jarvis_engine.wrapper import Engine, call  # noqa: E402

KEY = "KEYMARK-9d2c41e7-do-not-leak"
PROMPT = "PROMPTMARK-77ab-private-words"
CANARY = "WALCANARY-3f61-written-last"
DB_FILES = ["jarvis.db", "jarvis.db-shm", "jarvis.db-wal"]
MODES = ("raise", "oserror", "401", "400json", "429json", "500", "200error", "badjson", "ok")


def no_runner(argv, stdin_text, env, timeout):
    raise AssertionError("claude must not be started here")


def leaky_transport(mode):
    def t(url, headers, body, timeout):
        auth = headers["Authorization"]
        key = auth[len("Bearer "):]
        prompt = json.loads(body)["messages"][-1]["content"]
        if mode == "raise":
            raise RuntimeError("upstream said: %s; body %s" % (auth, body.decode()))
        if mode == "oserror":
            raise OSError("connection reset while sending " + auth)
        if mode == "401":
            return 401, ("invalid key " + auth).encode()
        if mode in ("400json", "429json"):
            status = 400 if mode == "400json" else 429
            return status, json.dumps({"error": {"message": "Incorrect API key provided: %s" % key,
                                                 "type": "invalid_request_error", "param": prompt}}).encode()
        if mode == "500":
            return 500, ("echo " + auth + " " + body.decode()).encode()
        if mode == "200error":
            return 200, json.dumps({"error": {"message": "key %s rejected for: %s" % (key, prompt)}}).encode()
        if mode == "badjson":
            return 200, ("{not json " + auth).encode()
        if mode == "ok":
            return 200, json.dumps({"choices": [{"message": {"content": "fine"}}],
                                    "usage": {"prompt_tokens": 1, "completion_tokens": 1}}).encode()
        raise AssertionError(mode)
    return t


def read_db_files(data_dir):
    """Raw bytes of every file in the data folder, read now (while a connection may hold them)."""
    return {name: Path(data_dir, name).read_bytes() for name in sorted(os.listdir(data_dir))}


class KeySinks(unittest.TestCase):
    def test_no_marker_in_any_sink(self):
        with forbid_network_and_spawn(), temp_home() as (base, home, vols), tempfile.TemporaryDirectory() as logdir:
            store = db.Store(home, base, vols)
            switch = pause.PauseSwitch(store)
            data_dir = os.path.join(home, "data")
            logger = logging.getLogger("jarvis_engine")
            old_level = logger.level
            logger.setLevel(logging.DEBUG)
            file_log = os.path.join(logdir, "engine.log")
            fh = logging.FileHandler(file_log, encoding="utf-8")
            out, err = io.StringIO(), io.StringIO()
            sh = logging.StreamHandler(err)  # a console handler, as a deployed engine would have
            logger.addHandler(fh)
            logger.addHandler(sh)
            texts = []
            holder = store.open()  # kept open until every DB file has been scanned: no checkpoint-on-close
            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                    for lane_class in ("public", "sensitive"):
                        for mode in MODES:
                            d = config_dict(lane_class=lane_class, root_class="public", caps=500)
                            d["providers"]["claude"]["enabled"] = False
                            cfg = config.load(d)
                            eng = Engine(cfg, store, switch, KeyStore(FakeKeyBackend({p: KEY for p in
                                                                                       ("groq", "cerebras", "openrouter")})),
                                         transport=leaky_transport(mode), runner=no_runner, environ={})
                            try:
                                r = call("web", PROMPT, agent="worker", purpose="summary", engine=eng)
                                texts += [repr(r), str(r), json.dumps(dataclasses.asdict(r))]
                            except Exception as ex:  # a call should not raise; if it does, its text is a sink too
                                texts.append("%s %r" % (ex, ex))
                    # key store down, and a paused engine
                    cfg = config.load(config_dict())
                    down = Engine(cfg, store, switch, KeyStore(FakeKeyBackend({"groq": KEY}, fail=True)),
                                  transport=leaky_transport("ok"), runner=no_runner, environ={})
                    texts.append(repr(call("web", PROMPT, agent="worker", purpose="summary", engine=down)))
                    switch.pause()
                    texts.append(repr(call("web", PROMPT, agent="worker", purpose="summary", engine=down)))
                    switch.resume()
                    texts.append(json.dumps(trace.summary(holder)))
                    outcomes = {r[0] for r in holder.execute("SELECT outcome FROM call_log")}

                # scan the DB files NOW: the holder is still open and nothing was checkpointed
                raw = read_db_files(data_dir)
                self.assertEqual(sorted(raw), DB_FILES)
                self.assertGreater(len(raw["jarvis.db-wal"]), 0, "the WAL must hold the calls when it is scanned")
                self.assertGreater(len(raw["jarvis.db-shm"]), 0)
                # the WAL scan sees fresh writes: a canary written through the open connection is found there
                holder.execute("INSERT INTO engine_state (key, value, ts) VALUES ('canary', ?, 't')", (CANARY,))
                canary_raw = read_db_files(data_dir)
                self.assertIn(CANARY.encode(), canary_raw["jarvis.db-wal"])
            finally:
                holder.close()
                logger.removeHandler(fh)
                logger.removeHandler(sh)
                fh.close()
                logger.setLevel(old_level)
            log_text = Path(file_log).read_text(encoding="utf-8")
            sinks = {"console stdout": out.getvalue(), "console stderr": err.getvalue(), "file log": log_text,
                     "results and errors": "\n".join(texts)}
            sinks.update({"db file " + n: b.decode("latin-1") for n, b in raw.items()})
            sinks.update({"db file after canary " + n: b.decode("latin-1") for n, b in canary_raw.items()})
            for name, text in sinks.items():
                with self.subTest(sink=name):
                    self.assertNotIn(KEY, text)
                    self.assertNotIn(PROMPT, text)
            # the scans were not vacuous: the sinks really hold call data
            self.assertIn("failed", log_text)
            self.assertIn("refused", err.getvalue())
            self.assertIn(b"call_log", raw["jarvis.db"] + raw["jarvis.db-wal"])
            # D106: a sensitive call is no longer class-refused, so refused_class is no longer produced here
            self.assertLessEqual({"network_error", "auth_error", "http_error", "rate_limited", "bad_response", "ok",
                                  "refused_no_key", "refused_paused"}, outcomes)
            self.assertNotIn(KEY, " ".join(os.environ.values()))  # never put in the environment either

    def test_echoing_transports_really_echo(self):
        """Control: each leaky reply does carry the markers, so their absence above means something."""
        req = json.dumps({"messages": [{"role": "user", "content": PROMPT}]}).encode()
        headers = {"Authorization": "Bearer " + KEY}
        for mode in MODES:
            if mode == "ok":
                continue
            with self.subTest(mode=mode):
                try:
                    status, body = leaky_transport(mode)("https://x.invalid", headers, req, 1)
                    text = body.decode()
                except Exception as ex:
                    text = str(ex)
                self.assertIn(KEY, text)
                if mode in ("400json", "429json", "200error"):
                    self.assertIn(PROMPT, text)

    def test_sensitive_prompt_has_no_length_or_hash(self):
        with forbid_network_and_spawn(), temp_home() as (base, home, vols):
            store = db.Store(home, base, vols)
            cfg = config.load(config_dict(lane_class="sensitive", claude_enabled=True))
            import json as _json
            from jarvis_engine import subscription_lanes

            def runner(argv, stdin, env, timeout, **kw):  # v1.1.23 (D121): the subscription check, then the call
                if list(argv[1:]) == ["auth", "status", "--json"]:
                    return 0, _json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty"})
                return 0, _json.dumps({"type": "result", "subtype": "success", "is_error": False, "num_turns": 1,
                                       "result": "ok"})

            class _Log:
                def write(self, *a, **kw):
                    pass
            with store.connect() as c:
                subscription_lanes.set_cap(c, _Log(), "claude", 5, "cj_cli")
            eng = Engine(cfg, store, pause.PauseSwitch(store), KeyStore(FakeKeyBackend()),
                         runner=runner, transport=leaky_transport("ok"), environ={})
            r = call("web", PROMPT, agent="worker", purpose="summary", engine=eng, origin="cj_typed",
                     mail_tainted=False)
            self.assertTrue(r.ok)
            with store.connect() as c:
                rows = c.execute("SELECT data_class, prompt_chars, prompt_sha256 FROM call_log").fetchall()
            self.assertTrue(rows)
            self.assertTrue(all(x == ("sensitive", None, None) for x in rows), rows)


if __name__ == "__main__":
    unittest.main()
