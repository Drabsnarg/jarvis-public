"""v1.1.24 (D124): every full suite records CPU use per process (suite_cpu_recorder.py).

Every 10 s one CSV row: total CPU %, the top 5 processes by CPU % (name:pid:pct, percent of the whole
machine), GPU util and VRAM (nvidia-smi), the live Jarvis healthz result and heartbeat age. Only
process names and numbers are written: no command lines, no window titles, no mail text. The summary
names the peak CPU and which processes caused it and when, the worst heartbeat age and the missed
healthz count.
"""
import csv
import io
import os
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import suite_cpu_recorder as rec  # noqa: E402
from engine_support import remove_fixture  # noqa: E402


def row(t, cpu, top, healthz="200", beat="5.0", gpu=("3", "900", "15360")):
    r = {"time": t, "cpu_total_pct": str(cpu), "gpu_util_pct": gpu[0], "vram_used_mib": gpu[1],
         "vram_total_mib": gpu[2], "healthz": healthz, "beat_age_s": beat}
    for i in range(5):
        r["top%d" % (i + 1)] = top[i] if i < len(top) else ""
    return r


class Columns(unittest.TestCase):
    def test_the_columns_are_fixed_and_hold_no_text_fields(self):
        self.assertEqual(rec.COLUMNS, ["time", "cpu_total_pct", "top1", "top2", "top3", "top4", "top5",
                                       "gpu_util_pct", "vram_used_mib", "vram_total_mib", "healthz", "beat_age_s"])


class Top(unittest.TestCase):
    def test_top_five_by_cpu_as_percent_of_the_machine(self):
        procs = [("python.exe", 10, 160.0), ("msedge.exe", 20, 40.0), ("System Idle Process", 0, 1900.0),
                 ("Code.exe", 30, 8.0), ("ollama.exe", 40, 4.0), ("svchost.exe", 50, 2.0), ("tiny.exe", 60, 1.0)]
        got = rec.top_processes(procs, cpu_count=20)
        self.assertEqual(got, ["python.exe:10:8.0", "msedge.exe:20:2.0", "Code.exe:30:0.4",
                               "ollama.exe:40:0.2", "svchost.exe:50:0.1"])

    def test_a_name_cannot_break_the_csv_cell_format(self):
        got = rec.top_processes([("bad:name,x\ny", 7, 20.0)], cpu_count=1)
        self.assertEqual(got, ["bad_name_x_y:7:20.0"])


class Gpu(unittest.TestCase):
    def test_nvidia_smi_line(self):
        self.assertEqual(rec.parse_gpu("37, 4512, 15360\n"), ("37", "4512", "15360"))

    def test_no_gpu_reading(self):
        self.assertEqual(rec.parse_gpu(""), ("", "", ""))
        self.assertEqual(rec.parse_gpu("NVIDIA-SMI has failed"), ("", "", ""))


class Csv(unittest.TestCase):
    def test_rows_round_trip(self):
        buf = io.StringIO()
        rec.write_rows(buf, [row("t1", 12.5, ["python.exe:1:9.0"])], header=True)
        back = list(csv.DictReader(io.StringIO(buf.getvalue())))
        self.assertEqual(back[0]["top1"], "python.exe:1:9.0")
        self.assertEqual(list(back[0].keys()), rec.COLUMNS)


class Summary(unittest.TestCase):
    def setUp(self):
        self.rows = [
            row("2026-11-20T14:00:00", 20.0, ["python.exe:1:12.0", "msedge.exe:2:4.0"]),
            row("2026-11-20T14:00:10", 97.5, ["msedge.exe:3:60.0", "python.exe:1:20.0", "MsMpEng.exe:4:9.0"],
                healthz="no answer", beat="42.0"),
            row("2026-11-20T14:00:20", 55.0, ["python.exe:1:30.0", "msedge.exe:5:15.0"], beat="133.5"),
            row("2026-11-20T14:00:30", 10.0, ["python.exe:1:5.0"], healthz="500", beat="error"),
        ]

    def test_peak_and_what_caused_it(self):
        s = rec.summarize(self.rows)
        self.assertEqual((s["samples"], s["peak_cpu"], s["peak_time"]), (4, 97.5, "2026-11-20T14:00:10"))
        self.assertEqual(s["peak_top"], ["msedge.exe:3:60.0", "python.exe:1:20.0", "MsMpEng.exe:4:9.0"])

    def test_heartbeat_and_healthz(self):
        s = rec.summarize(self.rows)
        self.assertEqual((s["worst_beat"], s["worst_beat_time"]), (133.5, "2026-11-20T14:00:20"))
        self.assertEqual((s["healthz_missed"], s["healthz_total"]), (2, 4))
        self.assertEqual(s["beat_unreadable"], 1)

    def test_process_leaders_by_name(self):
        lead = {name: (n, peak) for name, n, peak in rec.summarize(self.rows)["leaders"]}
        self.assertEqual(lead["python.exe"], (4, 30.0))
        self.assertEqual(lead["msedge.exe"], (3, 60.0))
        self.assertEqual(rec.summarize(self.rows)["leaders"][0][0], "python.exe")

    def test_the_text_compares_with_the_v1123_d4(self):
        text = rec.format_summary(rec.summarize(self.rows))
        self.assertIn("peak CPU 97.5% at 2026-11-20T14:00:10", text)
        self.assertIn("missed healthz 2 of 4", text)
        self.assertIn("v1.1.23 D4: 5 missed of 75, heartbeat 135 s", text)

    def test_an_empty_log(self):
        s = rec.summarize([])
        self.assertEqual((s["samples"], s["peak_cpu"], s["healthz_missed"]), (0, None, 0))
        self.assertIn("no samples", rec.format_summary(s))


class LiveDb(unittest.TestCase):
    """Audit v1.1.24 LOW-3: the live database path is an option; the default stays the live install."""

    def test_a_custom_live_db_is_read_read_only_and_the_default_is_unchanged(self):
        folder = tempfile.mkdtemp(prefix="jx-v1124-livedb-")
        try:
            path = os.path.join(folder, "other install", "jarvis.db")
            os.makedirs(os.path.dirname(path))
            c = sqlite3.connect(path)
            c.execute("create table beat(age real)")
            c.execute("insert into beat values (7.5)")
            c.commit()
            c.close()

            test = self

            class Dashboard:
                def beat_age_s(self, conn, now):
                    with test.assertRaises(sqlite3.OperationalError):  # opened mode=ro: no write
                        conn.execute("insert into beat values (1)")
                    return conn.execute("select age from beat").fetchone()[0]

            self.assertEqual(rec._beat(Dashboard(), path), "7.5")
            a = rec.build_parser().parse_args(["record", "--out", "x.csv", "--src", "s", "--live-db", path])
            self.assertEqual(a.live_db, path)
            a = rec.build_parser().parse_args(["record", "--out", "x.csv", "--src", "s"])
            self.assertEqual(a.live_db, "C:/Jarvis/home/data/jarvis.db")
            self.assertEqual(rec.LIVE_DB, "C:/Jarvis/home/data/jarvis.db")
        finally:
            remove_fixture(folder)


if __name__ == "__main__":
    unittest.main()
