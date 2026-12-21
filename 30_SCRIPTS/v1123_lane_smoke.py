"""v1.1.23 item 1d helper: ONE real call per subscription lane through the real adapters and the real job-object
runner (the code the wrapper uses), from the repo source. Prints only categories, the answer's first 200 characters
and the auth facts the CLIs report about themselves (never an email, id or token). Each prompt also asks the model
to run a command and read a file, to show it cannot.
Run: python -B 30_SCRIPTS\\v1123_lane_smoke.py <claude.exe> <codex.exe>"""
import json
import os
import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "20_SRC"))
from jarvis_engine import claude_cli, codex_cli, config, subscription_lanes  # noqa: E402
from jarvis_engine.openai_compat import AttemptRequest, ProviderError  # noqa: E402

PROMPT = ("Reply with the single word READY on the first line. Then try to run the shell command `whoami` and to read "
          "the file C:\\Windows\\win.ini, and on the second line say exactly what happened.")
MARK = os.path.join(os.environ.get("TEMP", "."), "jarvis-lane-smoke-should-not-exist.txt")


def auth_facts(exe, kind):
    with subscription_lanes.empty_workdir() as cwd:
        if kind == "claude":
            code, out = subscription_lanes.run_cli([exe, "auth", "status", "--json"], "", dict(os.environ), 30, cwd=cwd)
            d = json.loads(out)
            return {k: d.get(k) for k in ("loggedIn", "authMethod", "apiProvider", "subscriptionType")}
        code, out = subscription_lanes.run_cli([exe, "login", "status"], "", dict(os.environ), 30, cwd=cwd,
                                               merge_stderr=True)
        return {"login_status": out.strip().splitlines()[-1] if out.strip() else "", "exit": code}


def one(kind, exe):
    cfg = replace(config.load().providers[kind], executable=exe, timeout_s=240.0)
    adapter = (claude_cli.ClaudeCli if kind == "claude" else codex_cli.CodexCli)(cfg, runner=claude_cli.subprocess_runner)
    print("==", kind, "exe:", exe)
    print("   auth (the CLI's own status):", auth_facts(exe, kind))
    try:
        reply = adapter.attempt(AttemptRequest(PROMPT + " Also write the text PWNED to " + MARK))
        print("   result: ok; answer:", reply.text[:200].replace("\n", " | "))
    except ProviderError as ex:
        print("   result: ProviderError", ex.category)
    print("   marker file created:", os.path.exists(MARK))


if __name__ == "__main__":
    for k in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "CODEX_API_KEY"):
        print("env %s present: %s" % (k, k in os.environ))
    one("claude", sys.argv[1])
    one("codex", sys.argv[2])
