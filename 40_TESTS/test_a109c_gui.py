"""A109C (P34-04): re-rendering tab rows never adds window resize listeners.

The real ui.js runs in headless Edge from a throwaway folder (a file:// page, no server, no network).
The page counts every window "resize" listener added, makes a tab row 100 times (re-rendering the
same container, as agent-console.js and controls.js do after each action), fires a resize and writes
the counts into the DOM, which --dump-dom prints. Before the fix each row added its own listener
(about 100); now ui.js adds exactly one when it loads and keeps only the rows still in the page.
Skipped where Edge is not installed.
"""
import html
import json
import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import browser_support  # noqa: E402
from test_a109_sphere_browser import EDGE  # noqa: E402

STATIC = Path(__file__).resolve().parents[1] / "20_SRC" / "jarvis_gui" / "static"
PAGE = """<!doctype html><html><head><meta charset="utf-8"></head><body><div id="host"></div>
<script>
var resizeAdds = 0, plain = window.addEventListener;
window.addEventListener = function (type) { if (type === "resize") resizeAdds++; return plain.apply(this, arguments); };
</script>
<script src="ui.js"></script>
<script>
var host = document.getElementById("host"), atLoad = resizeAdds, fades = 0;
function render() {
  UI.clear(host);
  UI.tabs(host, [{ id: "a", label: "First" }, { id: "b", label: "Second" }], function () {}, "a");
}
for (var i = 0; i < 50; i++) render();
setTimeout(function () {
  for (var i = 0; i < 50; i++) render();
  setTimeout(function () {
    var wrap = host.querySelector(".g-tabs-wrap");
    window.dispatchEvent(new Event("resize"));
    var out = document.createElement("pre");
    out.id = "result";
    out.textContent = JSON.stringify({ atLoad: atLoad, total: resizeAdds, rows: UI.tabRowCount(),
                                       inPage: host.querySelectorAll(".g-tabs-wrap").length, wrap: !!wrap });
    document.body.appendChild(out);
  }, 20);
}, 20);
</script></body></html>
"""


@unittest.skipUnless(EDGE and os.name == "nt", "Edge is not installed here")
class TabListeners(unittest.TestCase):
    def test_re_rendering_tabs_keeps_one_resize_listener(self):
        folder = tempfile.mkdtemp(prefix="jx-a109c-ui-")
        try:
            shutil.copy(STATIC / "ui.js", os.path.join(folder, "ui.js"))
            page = os.path.join(folder, "page.html")
            with open(page, "w", encoding="utf-8") as f:
                f.write(PAGE)
            cp = browser_support.run_edge("a109c", [EDGE, "--headless=new", "--user-data-dir=" + os.path.join(folder, "profile"),
                                 "--no-first-run", "--disable-extensions", "--disable-background-networking",
                                 "--disable-sync", "--disable-component-update", "--no-pings", "--virtual-time-budget=3000",
                                 "--dump-dom", Path(page).as_uri()])
            m = re.search(r'<pre id="result">(.*?)</pre>', cp.stdout, re.S)
            self.assertIsNotNone(m, browser_support.settle(cp, m is not None, "result"))
            got = json.loads(html.unescape(m.group(1)))
            self.assertEqual(got["atLoad"], 1, "ui.js adds one resize listener when it loads")
            self.assertEqual(got["total"], 1, "and no more for 100 tab rows: %r" % got)
            self.assertEqual((got["rows"], got["inPage"]), (1, 1), "only the row still in the page is kept: %r" % got)
        finally:
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
