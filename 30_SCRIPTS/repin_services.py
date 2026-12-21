"""Builder tool: re-pin every service in 20_SRC/jarvis_engine/registry.json after its approved code changed.

A service's `sha256` is registry.tree_pin() over its packages and extra files; a changed program is
never started without a re-pinned, COMMITTED entry (registry.py). This recomputes each pin and
rewrites only the `"sha256": "<hex>"` value inside that service's entry, keeping every other byte,
so the diff shows exactly which pins moved. Tool entries (one script each) are left alone.

  python -I -B 30_SCRIPTS\\repin_services.py          show what would change
  python -I -B 30_SCRIPTS\\repin_services.py --write  write registry.json

Re-pinning is an approval of the code as it is in this checkout: the commit that carries it is
audited like any code change. Stdlib only.
"""
import json
import os
import re
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(REPO, "20_SRC")
REG = os.path.join(SRC, "jarvis_engine", "registry.json")


def main(argv):
    sys.path.insert(0, SRC)
    from jarvis_engine import registry
    raw = open(REG, "rb").read().decode("utf-8")
    doc = json.loads(raw)
    text = raw
    changed = []
    for name, e in doc.get("services", {}).items():
        if "sha256" not in e:
            continue
        new = registry.tree_pin(registry.CODE_ROOT, e.get("packages", []), e.get("extra_files", []))
        if new == e["sha256"]:
            continue
        start = text.index('"%s"' % name)
        m = re.compile(r'"sha256":\s*"%s"' % e["sha256"]).search(text, start)
        if m is None:
            print("REFUSED: could not find the pin of %s" % name)
            return 1
        text = text[:m.start()] + '"sha256": "%s"' % new + text[m.end():]
        changed.append(name)
    json.loads(text)  # still valid JSON
    if not changed:
        print("every service pin is current")
        return 0
    print("pins to update: " + ", ".join(changed))
    if "--write" in argv:
        with open(REG, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("WROTE " + REG)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
