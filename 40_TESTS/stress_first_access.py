"""Stress: the core and the CLI open a FRESH data root at the same instant (the audit's open CLI
flake, test_runtime_cli.test_core_runs_and_stops_everything). Not a unittest module.

Each round: a new temp data root (fake volume answers), a barrier, then thread A starts a core
(Core.start: opens and migrates the DB) while thread B runs `status` through cli.main. Every
exception from either side and every CLI output that is not a normal status is recorded.

    python -B 40_TESTS\\stress_first_access.py [--rounds 200]
"""
import argparse
import collections
import io
import sys
import threading
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import config_dict, temp_home  # noqa: E402
from runtime_support import FixtureCode  # noqa: E402
from jarvis_engine import cli, config, core  # noqa: E402


def one_round(fx, reg, cfg):
    out = {"core": None, "cli": None, "cli_text": ""}
    with temp_home() as (base, home, vols):
        gate = threading.Barrier(2)

        def run_core():
            c = core.Core(home, reg, allowed_base=base, resolver=vols, cfg=cfg)
            try:
                gate.wait()
                c.start()
            except BaseException as ex:  # noqa: BLE001 - recorded, not hidden
                out["core"] = "%s: %s" % (type(ex).__name__, ex)
                out["core_tb"] = traceback.format_exc()
            finally:
                try:
                    c.shutdown()
                except BaseException as ex:  # noqa: BLE001
                    out["core"] = out["core"] or "shutdown %s: %s" % (type(ex).__name__, ex)

        def run_cli():
            buf = io.StringIO()
            try:
                gate.wait()
                code = cli.main(["status"], environ={"JARVIS_HOME": home}, allowed_base=base, resolver=vols, reg=reg,
                                cfg=cfg, out=buf)
                out["cli_code"] = code
            except BaseException as ex:  # noqa: BLE001
                out["cli"] = "%s: %s" % (type(ex).__name__, ex)
                out["cli_tb"] = traceback.format_exc()
            out["cli_text"] = buf.getvalue()

        ta, tb = threading.Thread(target=run_core), threading.Thread(target=run_cli)
        ta.start(), tb.start()
        ta.join(120), tb.join(120)
        out["hung"] = ta.is_alive() or tb.is_alive()
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", type=int, default=200)
    ns = ap.parse_args(argv)
    thread_errors = []
    threading.excepthook = lambda a: thread_errors.append("%s: %s" % (a.exc_type.__name__, a.exc_value))
    cfg = config.load(config_dict())
    tally = collections.Counter()
    examples = {}
    with FixtureCode() as fx:
        reg = fx.load(jobs={"check": {"function": "selfcheck", "every_s": 300, "parent": "jarvis",
                                      "runs_while_paused": True, "effects": "none"}}, job_functions=("selfcheck",))
        for i in range(ns.rounds):
            r = one_round(fx, reg, cfg)
            bad = []
            if r["core"]:
                bad.append("core " + r["core"])
            if r["cli"]:
                bad.append("cli " + r["cli"])
            if r.get("cli_code") not in (0, None) or (r["cli"] is None and not r["cli_text"].startswith("Jarvis:")):
                bad.append("cli exit %s: %s" % (r.get("cli_code"), r["cli_text"].strip()[:160]))
            if r["hung"]:
                bad.append("hung")
            key = " | ".join(bad) or "ok"
            tally[key] += 1
            if bad and key not in examples:
                examples[key] = (i, r.get("core_tb") or r.get("cli_tb") or "")
    print("rounds: %d" % ns.rounds)
    for k, n in tally.most_common():
        print("  %4d  %s" % (n, k))
    print("thread exceptions outside the rounds: %d %s" % (len(thread_errors), thread_errors[:5]))
    for k, (i, tb) in examples.items():
        print("\nfirst example (round %d): %s\n%s" % (i, k, tb))
    ok = tally.get("ok", 0) == ns.rounds and not thread_errors
    print("RESULT: %s" % ("NO FAILURE IN %d ROUNDS" % ns.rounds if ok else "FAILURES SEEN"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
