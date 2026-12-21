"""D38: 30_SCRIPTS/check-ai.ps1, CJ's read-only local AI check, in Windows PowerShell 5.1 and
PowerShell 7, against a FAKE Ollama served by this test on 127.0.0.1 (a random port). No real Ollama
and no other network. Without -Run it only lists the models and sends no prompt; with -Run it sends
exactly one tiny prompt to an installed model; a model that is not installed is refused; a server
that does not answer is said plainly.
A109-01: the prompt goes with "think": false; the answer, the speed (tokens a second) and the load
time are printed; CJ's reading (an empty answer after thinking) is said plainly, never as a vague
failure."""
import http.server
import json
import os
import socket
import subprocess
import threading
import unittest
from pathlib import Path

from test_deploy_ps import shells

SCRIPT = Path(__file__).resolve().parents[1] / "30_SCRIPTS" / "check-ai.ps1"


class FakeOllama(http.server.BaseHTTPRequestHandler):
    seen = []
    models = ["qwen3:8b", "llama3.1:8b"]
    reply = None  # None: the normal answer

    def log_message(self, *a):
        pass

    def _send(self, obj):
        data = json.dumps(obj).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        FakeOllama.seen.append(("GET", self.path, None))
        if self.path == "/api/tags":
            return self._send({"models": [{"name": n} for n in FakeOllama.models]})
        self.send_error(404)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeOllama.seen.append(("POST", self.path, body))
        return self._send(FakeOllama.reply or {"message": {"role": "assistant", "content": "ready"}, "done": True,
                                               "done_reason": "stop", "eval_count": 3, "eval_duration": 100_000_000,
                                               "load_duration": 2_500_000_000})


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    p = s.getsockname()[1]
    s.close()
    return p


@unittest.skipUnless(os.name == "nt", "Windows only")
class CheckAi(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeOllama)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        FakeOllama.seen = []
        FakeOllama.models = ["qwen3:8b", "llama3.1:8b"]
        FakeOllama.reply = None

    def run_ps(self, shell, *args):
        return subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                               "-Port", str(self.srv.server_port), *args], capture_output=True, text=True, timeout=120)

    def test_in_both_shells(self):
        found = shells()
        if not found:
            self.skipTest("no PowerShell")
        for shell in found:
            with self.subTest(shell=os.path.basename(shell)):
                FakeOllama.seen = []
                FakeOllama.models = ["qwen3:8b", "llama3.1:8b"]
                cp = self.run_ps(shell)
                self.assertEqual((cp.returncode, cp.stderr), (0, ""), cp.stdout)
                self.assertIn("OLLAMA: ANSWERING", cp.stdout)
                self.assertIn("MODELS: 2 installed", cp.stdout)
                self.assertIn("  - qwen3:8b", cp.stdout)
                self.assertIn("No prompt was sent.", cp.stdout)
                self.assertEqual(FakeOllama.seen, [("GET", "/api/tags", None)], "without -Run: no prompt")

                FakeOllama.seen = []
                cp = self.run_ps(shell, "-Run", "-Model", "llama3.1:8b")
                self.assertEqual(cp.returncode, 0, cp.stdout + cp.stderr)
                self.assertRegex(cp.stdout, r"RUN: OK with llama3\.1:8b in [\d.,]+ s\. Its answer: ready")
                posts = [s for s in FakeOllama.seen if s[0] == "POST"]
                self.assertEqual(len(posts), 1, "exactly one prompt")
                self.assertEqual((posts[0][1], posts[0][2]["model"], posts[0][2]["stream"]), ("/api/chat", "llama3.1:8b", False))
                self.assertIs(posts[0][2]["think"], False, "A109-01: the ping never thinks")
                self.assertEqual(posts[0][2]["options"]["num_predict"], 64)
                self.assertRegex(cp.stdout, r"SPEED: 30[.,]0 tokens/s \(3 tokens\)\. LOAD TIME: 2[.,]50 s")

                FakeOllama.reply = {"message": {"role": "assistant", "content": "", "thinking": "x" * 277},
                                    "done": True, "done_reason": "length"}
                cp = self.run_ps(shell, "-Run", "-Model", "qwen3:8b")
                self.assertEqual(cp.returncode, 1)
                self.assertIn("RUN: NO ANSWER: the model used its whole budget thinking (277 thinking characters", cp.stdout)
                self.assertNotIn("no answer text", cp.stdout)
                FakeOllama.reply = {"message": {"role": "assistant", "content": "<think>hm</think> ready"}, "done": True}
                cp = self.run_ps(shell, "-Run", "-Model", "qwen3:8b")
                self.assertIn("Its answer: ready", cp.stdout)
                self.assertIn("SPEED: not reported", cp.stdout)
                FakeOllama.reply = None

                FakeOllama.seen = []
                cp = self.run_ps(shell, "-Run", "-Model", "not-installed:1b")
                self.assertEqual(cp.returncode, 1)
                self.assertIn("RUN: REFUSED: 'not-installed:1b' is not one of the installed models", cp.stdout)
                self.assertFalse([s for s in FakeOllama.seen if s[0] == "POST"])

                FakeOllama.models = []
                cp = self.run_ps(shell)
                self.assertEqual(cp.returncode, 1)
                self.assertIn("MODELS: none installed", cp.stdout)
                FakeOllama.models = ["qwen3:8b"]

                cp = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT), "-Port",
                                     str(free_port())], capture_output=True, text=True, timeout=120)
                self.assertEqual(cp.returncode, 1)
                self.assertIn("OLLAMA: NOT ANSWERING", cp.stdout)

    def test_it_only_ever_talks_to_127_0_0_1(self):
        text = SCRIPT.read_text(encoding="ascii")
        self.assertIn("$base = \"http://127.0.0.1:$Port\"", text)
        self.assertIn("$req.Proxy = $null", text)
        self.assertNotIn("Invoke-WebRequest", text)
        self.assertNotIn("Invoke-RestMethod", text)
        self.assertEqual(text.count("Invoke-OllamaLoopback -Method"), 2, "one model list, one prompt (with -Run)")


if __name__ == "__main__":
    unittest.main()
