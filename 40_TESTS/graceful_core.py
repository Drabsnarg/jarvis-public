"""Not a test module: one real core in a process of its own, for test_graceful_stop.py (D176).

    python -I -B graceful_core.py HOME BASE CODE_ROOT OUT MODE

A disposable jx-* home, fixture services only, no channel, no network, no real key. MODE: "plain"; "busy" (a worker
holds a pass for 60 s); "slow_start" (start-up waits for the file OUT/go); "bad_step" (a shutdown step raises);
"bad_tick" (once OUT/fail exists a tick
begins, writes OUT/failing, waits for the request and raises); "late_ask" (a tick raises, and the shutdown waits for a
request); "slow_tick" (the normal 1 s tick); "crash" (a tick raises at once, nobody asked for a stop)."""
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from engine_support import FakeVolumes  # noqa: E402
from runtime_support import FX_PREFIX  # noqa: E402
from jarvis_engine import cli, core, registry  # noqa: E402


def main():
    home, base, code_root, out, mode = sys.argv[1:6]
    reg = registry.load(os.path.join(code_root, "registry.json"), code_root=code_root, module_prefix=FX_PREFIX,
                        agents=("jarvis",))
    tick, start, shut = core.Core.tick, core.Core.start, core.Core.shutdown

    def my_tick(self):
        if mode == "crash" or (mode == "bad_tick" and os.path.exists(os.path.join(out, "fail"))):
            if mode == "bad_tick":  # fail only once the stop is on record, as a tick cut across by it would
                Path(out, "failing").write_text("1")
                while not self._stop_asked():
                    time.sleep(0.05)
                self.stop_requested = False
            raise RuntimeError("tick probe")
        if mode == "late_ask" and os.path.exists(os.path.join(out, "fail")):
            raise RuntimeError("tick probe")
        tick(self)
        if mode == "busy" and not self.backup_worker.busy():
            self.backup_worker.submit(lambda conn: time.sleep(60))
        Path(out, "ticked").write_text("1")

    def my_shutdown(self):
        if mode == "late_ask":
            real = self.sup.stop_all

            def slow_stop(*a, **k):
                Path(out, "stopping").write_text("1")
                time.sleep(3)
                return real(*a, **k)
            self.sup.stop_all = slow_stop
        if mode == "bad_step":
            self.sup.stop_all = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("step probe"))
        shut(self)

    if mode == "slow_start":
        from jarvis_engine import agent_work
        real = agent_work.setup

        def slow(c):
            Path(out, "starting").write_text("1")
            while not os.path.exists(os.path.join(out, "go")):
                time.sleep(0.05)
            real(c)
        agent_work.setup = slow
    core.Core.tick, core.Core.start, core.Core.shutdown = my_tick, start, my_shutdown
    core.WORKERS_CLOSE_S = 1.0 if mode == "busy" else core.WORKERS_CLOSE_S
    return cli.main(["core", "--tick", "1" if mode == "slow_tick" else "0.1"], environ={"JARVIS_HOME": home}, allowed_base=base, resolver=FakeVolumes(),
                    reg=reg, require_release=False)


if __name__ == "__main__":
    sys.exit(main())
