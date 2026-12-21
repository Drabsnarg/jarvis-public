// v1.1.28 (D137) Part A item 8: a read-only layout probe, run on each screenshot's page by v1128_ui_shots.py --probe.
// Reports: the page scrolling sideways; visible text cut off by its own box (scrollWidth or scrollHeight beyond the
// box with overflow hidden/clip, or an ellipsis); and any two pieces of the fixed page chrome overlapping each other.
(function () {
  function vis(e) {
    if (!e || !e.isConnected || e.hidden) return false;
    var s = getComputedStyle(e);
    if (s.display === "none" || s.visibility === "hidden" || parseFloat(s.opacity) === 0) return false;
    var r = e.getBoundingClientRect();
    return r.width > 0 && r.height > 0 && r.bottom > 0 && r.right > 0 && r.top < innerHeight && r.left < innerWidth;
  }
  function name(e) {
    return e.tagName.toLowerCase() + (e.id ? "#" + e.id : "") +
      (typeof e.className === "string" && e.className.trim() ? "." + e.className.trim().split(/\s+/).slice(0, 2).join(".") : "");
  }
  var out = { w: innerWidth, h: innerHeight, sideways: document.documentElement.scrollWidth > innerWidth + 1, clipped: [], overlaps: [] };
  var textTags = /^(P|SPAN|H1|H2|H3|H4|LABEL|BUTTON|A|LI|SUMMARY|DT|DD|STRONG|SMALL)$/;
  Array.prototype.forEach.call(document.querySelectorAll("body *"), function (e) {
    if (!textTags.test(e.tagName) || !vis(e) || !e.textContent.trim() || e.closest(".sphere-labels")) return;
    var s = getComputedStyle(e);
    var hidden = /hidden|clip/.test(s.overflowX + s.overflowY) || s.textOverflow === "ellipsis";
    if (!hidden) return;
    if (e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.clientHeight + 2) {
      if (out.clipped.length < 25) out.clipped.push(name(e) + ": " + e.textContent.trim().slice(0, 60));
    }
  });
  var chrome = [".topbar", ".rail", ".sphere-bar", ".sphere-legend", ".busy-bar", "#drawer", "#sphere-note"];
  var boxes = chrome.map(function (sel) { var e = document.querySelector(sel); return vis(e) ? [sel, e.getBoundingClientRect()] : null; })
    .filter(Boolean);
  for (var i = 0; i < boxes.length; i++) for (var j = i + 1; j < boxes.length; j++) {
    var a = boxes[i][1], b = boxes[j][1];
    var ix = Math.min(a.right, b.right) - Math.max(a.left, b.left), iy = Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top);
    if (ix > 2 && iy > 2) out.overlaps.push(boxes[i][0] + " x " + boxes[j][0] + " (" + Math.round(ix) + "x" + Math.round(iy) + ")");
  }
  return out;
})()
