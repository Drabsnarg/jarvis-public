"""v1.1.32 (D146): a markdown table from 30_SCRIPTS/v1132_page_timing.py output (one or two runs: before / after).

Usage: python -B 30_SCRIPTS/v1132_speed_table.py BEFORE.json [AFTER.json] > table.md
Per page and mode: median (min-max) of first view (shell) and fully loaded; "timeout" when a run never finished
(the harness waits at most --max-s); the slowest request by server time in the median run.
"""
import json
import statistics
import sys


def cell(runs, key):
    v = [r.get(key) for r in runs]
    nums = [x for x in v if isinstance(x, (int, float))]
    bad = len(v) - len(nums)
    if not nums:
        return "timeout x%d" % bad
    s = "%d (%d-%d)" % (statistics.median(nums), min(nums), max(nums))
    return s + (" +%d timeout" % bad if bad else "")


def slowest(runs):
    reqs = [q for r in runs for q in r.get("reqs", []) if isinstance(q.get("server_ms"), (int, float))]
    if not reqs:
        return ""
    q = max(reqs, key=lambda q: q["server_ms"])
    return "%s %d ms" % (q["url"].split("?")[0], q["server_ms"])


def load(path):
    d = json.load(open(path, encoding="utf-8"))
    return d, d.get("pages", {})


def main():
    runs = [load(p) for p in sys.argv[1:3]]
    names = ["before", "after"][: len(runs)]
    keys = list(runs[0][1])
    for d, _ in runs:
        print("- %s: %s .. %s, browser %s, renderer %s, model calls today %s -> %s" % (
            d.get("base"), d.get("started"), d.get("finished"), d.get("browser"), d.get("renderer"),
            d.get("calls_today_before"), d.get("calls_today_after")))
    print()
    head = "| page | mode |" + "".join(" %s first view ms | %s loaded ms |" % (n, n) for n in names) + " slowest request (%s) |" % names[-1]
    print(head)
    print("|" + "---|" * (head.count("|") - 1))
    for k in keys:
        for mode in ("cold", "warm"):
            cols = []
            last = None
            for _, pages in runs:
                m = pages.get(k, {}).get(mode)
                if not m:
                    cols += ["-", "-"]
                    continue
                cols += [cell(m["runs"], "shell_ms"), cell(m["runs"], "loaded_ms")]
                last = m["runs"]
            if all(c == "-" for c in cols):
                continue
            print("| %s | %s | %s | %s |" % (k, mode, " | ".join(cols), slowest(last) if last else ""))


if __name__ == "__main__":
    main()
