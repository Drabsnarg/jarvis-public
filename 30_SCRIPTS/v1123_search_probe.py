"""v1.1.23 item 2e: probe Jarvis's built-in SearXNG (loopback, search only) with the 3 fixed public questions and the
query that failed live on 2026-11-18, once per engine set. Read-only GETs to 127.0.0.1. Run: python -B <this> [engines...]
Each argument is one engine set ("default" = Jarvis's request without engines=). Prints the top 5 (engine, url) per
question and whether an on-topic host was in the top 5."""
import json
import sys
import time
import urllib.parse
import urllib.request

ENDPOINT = "http://127.0.0.1:8891/search"
QUESTIONS = [("latest stable Python release version", ("python.org", "endoflife.date", "wikipedia.org")),
             ("how to create a virtual environment in Python venv", ("python.org", "realpython.com", "stackoverflow.com",
                                                                      "w3schools.com", "geeksforgeeks.org", "python.land")),
             ("what is the boiling point of water at sea level", ("wikipedia.org", "usgs.gov", "britannica.com",
                                                                  "engineeringtoolbox.com", "noaa.gov", "thoughtco.com",
                                                                  "temperatures.com", "sciencing.com", "chem.libretexts.org")),
             ("latest Python release python.org downloads", ("python.org",))]


def ask(q, engines):
    params = {"q": q, "format": "json", "safesearch": "1"}
    if engines != "default":
        params["engines"] = engines
    url = ENDPOINT + "?" + urllib.parse.urlencode(params)
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Accept": "application/json"}), timeout=25) as r:
        d = json.loads(r.read().decode("utf-8"))
    return d.get("results", [])[:5], d.get("unresponsive_engines", [])


def main(sets):
    score = {}
    for engines in sets:
        print("=== engines:", engines)
        good = 0
        for q, hosts in QUESTIONS:
            try:
                top, dead = ask(q, engines)
            except Exception as ex:
                print("  %s -> ERROR %s" % (q, type(ex).__name__))
                continue
            hit = any(any(h in (r.get("url") or "") for h in hosts) for r in top)
            good += hit
            print("  %s -> on-topic in top 5: %s; unresponsive: %s" % (q, hit, [e[0] for e in dead]))
            for r in top:
                print("     %-12s %s" % (",".join(r.get("engines") or [r.get("engine", "?")])[:12], (r.get("url") or "")[:90]))
            time.sleep(1.5)
        score[engines] = good
    print("SCORE (questions with an on-topic top-5 result, of %d):" % len(QUESTIONS), score)


if __name__ == "__main__":
    main(sys.argv[1:] or ["default"])
