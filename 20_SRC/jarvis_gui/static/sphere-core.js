// D45: the sphere's pure logic, with no drawing and no page access, so node.js can test it
// (40_TESTS/test_sphere.py). The server (jarvis_gui/sphere.py) decides every node's state, group
// and home; this decides what is visible under the collapsed groups, the group badge text, which
// labels fit without overlapping, the snap grid, which line a real event lights, and the motion
// rules (none with prefers-reduced-motion). Loaded in the page as window.JarvisSphereCore.
(function (root, factory) {
  "use strict";
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.JarvisSphereCore = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";
  var ORDER = ["failed", "paused", "running", "idle", "off", "unmounted"];
  var WORD = { failed: "failed", paused: "paused", running: "running", idle: "idle", off: "off", unmounted: "not mounted" };

  function index(sphere) {
    var byId = {}, kids = {};
    (sphere.nodes || []).forEach(function (n) { byId[n.id] = n; });
    (sphere.nodes || []).forEach(function (n) {
      if (n.parent !== null && n.parent !== undefined) (kids[n.parent] = kids[n.parent] || []).push(n.id);
    });
    return { byId: byId, kids: kids, root: sphere.root, extraEdges: sphere.extra_edges || [] };
  }

  // The node itself, or the outermost closed group above it (which stands in for it).
  function visibleOf(ix, id, open) {
    if (!ix.byId[id]) return null;
    var out = id, cur = id, guard = 0;
    while (ix.byId[cur] && ix.byId[cur].parent !== null && ix.byId[cur].parent !== undefined && guard++ < 64) {
      var p = ix.byId[cur].parent;
      if (p !== ix.root && ix.byId[p] && ix.byId[p].group && !open[p]) out = p;
      cur = p;
    }
    return out;
  }

  function visibleIds(ix, open) {
    var seen = {}, out = [];
    Object.keys(ix.byId).forEach(function (id) {
      var v = visibleOf(ix, id, open);
      if (v && !seen[v]) { seen[v] = true; out.push(v); }
    });
    return out.sort();
  }

  // "2 failed / 1 paused / 3 idle": the three worst states first.
  function countsText(counts) {
    var parts = ORDER.filter(function (s) { return counts && counts[s]; }).slice(0, 3).map(function (s) {
      return counts[s] + " " + WORD[s];
    });
    return parts.length ? parts.join(" / ") : "empty";
  }

  function worst(counts) {
    for (var i = 0; i < ORDER.length; i++) if (counts && counts[ORDER[i]]) return ORDER[i];
    return "off";
  }

  // Labels: boxes {id, x, y, w, h, priority} in screen pixels (x, y = the label's centre). The
  // highest priority goes first; a label overlapping one already placed is hidden. Returns the
  // set of shown ids. Ties keep the input order, so the picture is stable from frame to frame.
  function placeLabels(boxes, pad) {
    pad = pad === undefined ? 4 : pad;
    var order = boxes.map(function (b, i) { return [b, i]; }).sort(function (a, b) {
      return (b[0].priority - a[0].priority) || (a[1] - b[1]);
    });
    var placed = [], shown = {};
    order.forEach(function (pair) {
      var b = pair[0];
      var r = { l: b.x - b.w / 2 - pad, r: b.x + b.w / 2 + pad, t: b.y - b.h / 2 - pad, b: b.y + b.h / 2 + pad };
      for (var i = 0; i < placed.length; i++) {
        var q = placed[i];
        if (r.l < q.r && q.l < r.r && r.t < q.b && q.t < r.b) return;
      }
      placed.push(r);
      shown[b.id] = true;
    });
    return shown;
  }

  // Who gets a label first: what CJ points at or focused, then groups, then trouble, then the rest.
  function priority(n, hoverId, focusId) {
    if (n.id === focusId) return 100;
    if (n.id === hoverId) return 90;
    if (n.kind === "root") return 80;
    if (n.group) return 70;
    if (n.visual === "failed") return 60;
    if (n.visual === "paused") return 50;
    if (n.visual === "running") return 40;
    return 10;
  }

  function snap(v) { return Math.max(-60, Math.min(60, Math.round(v))); }

  // The visible line a real action-log row lights: its edge [from, to] mapped onto what is shown.
  // Both ends folded into the same group: no line (the group itself flashes). Unknown: null.
  function eventLine(ix, edge, open) {
    if (!edge || edge.length !== 2) return null;
    var a = visibleOf(ix, edge[0], open), b = visibleOf(ix, edge[1], open);
    if (!a || !b) return null;
    if (a === b) return { flash: a };
    return { from: a, to: b };
  }

  function motion(reduce) {
    return { breathe: !reduce, ease: !reduce, dot: !reduce, flashMs: 1200, pulseMs: 1300, speedPx: 300, tweenMs: reduce ? 0 : 750 };
  }

  // ---------------------------------------------------------------- A109: labels that avoid labels AND nodes
  // items: [{id, x, y, r, w, h, priority}] in screen pixels: (x, y) the node's centre, r its drawn
  // radius (rim included), w x h the label. discs: [{id, x, y, r}] every visible node. A label first
  // tries below its node (with clearance), then above, right, left and the two lower diagonals; a
  // spot is taken only if it overlaps no label already placed and no node's disc (its own included)
  // and stays inside the view; then the same six a little further out. Highest priority first; ties
  // keep the input order (a steady picture). Returns {id: {x, y, side, tier}} with (x, y) the
  // label's centre.
  // A109C (P34-01): a label with priority >= MUST (Jarvis, every group or parent, and what CJ points
  // at or focused with the keyboard) is placed first and is ALWAYS shown. It gets eight sides and six
  // rings; if none is free it takes, in this order (its tier): 1 a spot that covers only leaf nodes,
  // never Jarvis or a group; 2 a spot that covers nodes but no label; 3 the spot overlapping the
  // labels already placed the least, kept inside the view. Every other label then yields: it takes a
  // spot free of every label placed and every node, or it is hidden (the tooltip still names it).
  var SIDES = ["below", "above", "right", "left", "below-right", "below-left"];
  var MUST_SIDES = SIDES.concat(["above-right", "above-left"]);
  var MUST = 70;
  function boxHitsDisc(b, d, pad) {
    var cx = Math.max(b.l, Math.min(d.x, b.r)), cy = Math.max(b.t, Math.min(d.y, b.b));
    var dx = d.x - cx, dy = d.y - cy, rr = d.r + pad;
    return dx * dx + dy * dy < rr * rr;
  }
  function spot(it, side, gap) {
    var r = it.r + gap;
    switch (side) {
      case "below": return { x: it.x, y: it.y + r + it.h / 2 };
      case "above": return { x: it.x, y: it.y - r - it.h / 2 };
      case "right": return { x: it.x + r + it.w / 2, y: it.y };
      case "left": return { x: it.x - r - it.w / 2, y: it.y };
      case "below-right": return { x: it.x + r * 0.72 + it.w / 2, y: it.y + r * 0.72 + it.h / 2 };
      case "above-right": return { x: it.x + r * 0.72 + it.w / 2, y: it.y - r * 0.72 - it.h / 2 };
      case "above-left": return { x: it.x - r * 0.72 - it.w / 2, y: it.y - r * 0.72 - it.h / 2 };
      default: return { x: it.x - r * 0.72 - it.w / 2, y: it.y + r * 0.72 + it.h / 2 };
    }
  }
  function placeLabelsAvoid(items, discs, opts) {
    opts = opts || {};
    var pad = opts.pad === undefined ? 3 : opts.pad, gap = opts.gap === undefined ? 6 : opts.gap;
    var view = opts.view || null;
    var order = items.map(function (b, i) { return [b, i]; }).sort(function (a, b) {
      return (b[0].priority - a[0].priority) || (a[1] - b[1]);
    });
    var must = {};
    items.forEach(function (it) { if (it.priority >= MUST) must[it.id] = true; });
    var mustDiscs = discs.filter(function (d) { return must[String(d.id).split("#")[0]]; });
    var placed = [], out = {};
    function hitsLabel(b) {
      for (var i = 0; i < placed.length; i++) {
        var q = placed[i];
        if (b.l < q.r + pad && q.l < b.r + pad && b.t < q.b + pad && q.t < b.b + pad) return true;
      }
      return false;
    }
    function hitsDisc(b, list) {
      for (var i = 0; i < list.length; i++) if (boxHitsDisc(b, list[i], pad)) return true;
      return false;
    }
    function overlap(b) {
      var area = 0;
      placed.forEach(function (q) {
        area += Math.max(0, Math.min(b.r, q.r) - Math.max(b.l, q.l)) * Math.max(0, Math.min(b.b, q.b) - Math.max(b.t, q.t));
      });
      return area;
    }
    function inside(c, it) {  // the spot moved inside the view (the last resort only)
      if (!view) return c;
      return { x: Math.max(it.w / 2, Math.min(view.w - it.w / 2, c.x)), y: Math.max(it.h / 2, Math.min(view.h - it.h / 2, c.y)) };
    }
    order.forEach(function (pair) {
      var it = pair[0], isMust = !!must[it.id], sides = isMust ? MUST_SIDES : SIDES;
      var gaps = isMust ? [gap, gap + 16, gap + 34, gap + 58, gap + 90, gap + 130] : [gap, gap + 16, gap + 34];
      var cands = [], g, k;
      for (g = 0; g < gaps.length; g++) {
        for (k = 0; k < sides.length; k++) {
          var c = spot(it, sides[k], gaps[g]);
          cands.push({ c: c, side: sides[k], b: { l: c.x - it.w / 2, r: c.x + it.w / 2, t: c.y - it.h / 2, b: c.y + it.h / 2 } });
        }
      }
      var tiers = isMust ? [discs, mustDiscs, []] : [discs];
      for (var t = 0; t < tiers.length; t++) {
        for (k = 0; k < cands.length; k++) {
          var b = cands[k].b;
          if (view && (b.l < 0 || b.t < 0 || b.r > view.w || b.b > view.h)) continue;
          if (hitsLabel(b) || hitsDisc(b, tiers[t])) continue;
          placed.push(b);
          out[it.id] = { x: cands[k].c.x, y: cands[k].c.y, side: cands[k].side, tier: t };
          return;
        }
      }
      if (!isMust) return;
      var best = null;
      cands.forEach(function (cd) {
        var c2 = inside(cd.c, it), b2 = { l: c2.x - it.w / 2, r: c2.x + it.w / 2, t: c2.y - it.h / 2, b: c2.y + it.h / 2 };
        var cost = overlap(b2);
        if (!best || cost < best.cost) best = { cost: cost, c: c2, b: b2, side: cd.side };
      });
      placed.push(best.b);
      out[it.id] = { x: best.c.x, y: best.c.y, side: best.side, tier: 3 };
    });
    return out;
  }

  // Counts for the self-test: label boxes overlapping each other, and label boxes over any disc
  // (a disc whose id is the box's own counts too: a label never covers its own node).
  function labelClashes(boxes, discs) {
    var pairs = 0, onNodes = 0, i, j;
    for (i = 0; i < boxes.length; i++) {
      var a = boxes[i];
      for (j = i + 1; j < boxes.length; j++) {
        var b = boxes[j];
        if (a.l < b.r && b.l < a.r && a.t < b.b && b.t < a.b) pairs++;
      }
      for (j = 0; j < discs.length; j++) if (boxHitsDisc(a, discs[j], 0)) onNodes++;
    }
    return { pairs: pairs, onNodes: onNodes };
  }

  // ---------------------------------------------------------------- A109: the edge's one path
  // Every edge is ONE quadratic curve from its parent's centre to its child's, bowed a little to one
  // side; the drawn line, its highlight and every event particle use exactly this function.
  function sub(a, b) { return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]; }
  function len(a) { return Math.sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]); }
  function cross(a, b) { return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]; }
  function control(a, b, bend) {
    bend = bend === undefined ? 0.14 : bend;
    var d = sub(b, a), L = len(d) || 1, mid = [(a[0] + b[0]) / 2, (a[1] + b[1]) / 2, (a[2] + b[2]) / 2];
    var side = cross(d, [0, 0, 1]);
    if (len(side) < 1e-6 * L) side = cross(d, [0, 1, 0]);
    var s = len(side) || 1;
    return [mid[0] + side[0] / s * L * bend, mid[1] + side[1] / s * L * bend, mid[2] + side[2] / s * L * bend];
  }
  function bezier(a, c, b, t) {
    var u = 1 - t;
    return [u * u * a[0] + 2 * u * t * c[0] + t * t * b[0], u * u * a[1] + 2 * u * t * c[1] + t * t * b[1],
            u * u * a[2] + 2 * u * t * c[2] + t * t * b[2]];
  }
  // Where the curve leaves the node at `a` (radius ra) and enters the one at `b` (radius rb).
  function rimRange(a, c, b, ra, rb) {
    function solve(centre, r, lo, hi, leaving) {
      for (var k = 0; k < 32; k++) {
        var m = (lo + hi) / 2, inside = len(sub(bezier(a, c, b, m), centre)) < r;
        if (inside === leaving) lo = m; else hi = m;
      }
      return (lo + hi) / 2;
    }
    var t0 = solve(a, ra, 0, 0.5, true), t1 = solve(b, rb, 0.5, 1, false);
    return t0 < t1 ? [t0, t1] : [0.5, 0.5];
  }
  // [{x, y}] screen points -> cumulative lengths; `at` gives the curve parameter index for a length.
  function arcTable(pts) {
    var acc = [0];
    for (var i = 1; i < pts.length; i++) acc.push(acc[i - 1] + Math.hypot(pts[i].x - pts[i - 1].x, pts[i].y - pts[i - 1].y));
    return acc;
  }
  function atLength(acc, d) {
    if (d <= 0) return 0;
    var n = acc.length - 1;
    if (d >= acc[n]) return n;
    var lo = 0, hi = n;
    while (hi - lo > 1) { var m = (lo + hi) >> 1; if (acc[m] < d) lo = m; else hi = m; }
    var span = acc[hi] - acc[lo];
    return lo + (span > 0 ? (d - acc[lo]) / span : 0);
  }
  // Distance in pixels from a point to a polyline (the self-test's "is it on the path").
  function offPath(p, pts) {
    var best = Infinity;
    for (var i = 1; i < pts.length; i++) {
      var a = pts[i - 1], b = pts[i], dx = b.x - a.x, dy = b.y - a.y, L2 = dx * dx + dy * dy;
      var t = L2 ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L2)) : 0;
      best = Math.min(best, Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy)));
    }
    return best;
  }

  // The drawn path an event takes between two visible parts: along the tree's lines (up to their
  // common ancestor and down again), never a shortcut. [ids] or null.
  function route(ix, open, from, to) {
    function up(id) {
      var out = [id], cur = id, guard = 0;
      while (guard++ < 64) {
        var n = ix.byId[cur];
        if (!n || n.parent === null || n.parent === undefined) break;
        cur = visibleOf(ix, n.parent, open);
        if (!cur || cur === out[out.length - 1]) break;
        out.push(cur);
      }
      return out;
    }
    if (!ix.byId[from] || !ix.byId[to]) return null;
    if (from === to) return [from];
    var a = up(from), b = up(to);
    for (var i = 0; i < a.length; i++) {
      var j = b.indexOf(a[i]);
      if (j >= 0) return a.slice(0, i + 1).concat(b.slice(0, j).reverse());
    }
    return null;
  }

  // Which colour a real action-log row's particle takes (the legend shows the four).
  function eventKind(row) {
    var kind = (row && row.kind) || "", code = String((row && row.code) || "");
    if (kind === "alert" || kind === "escalate" || kind === "ack" || kind === "failed" || kind === "refuse") return "alert";
    if (kind === "heartbeat" || kind === "health") return "heartbeat";
    if (/^(agent_|chat_|bench|brain)/.test(code) || kind === "training") return "ai";
    return "data";
  }

  // ---------------------------------------------------------------- A109: the frame budget (the GPU is shared with local AI)
  // paused: the window is hidden or minimised (nothing is drawn); smooth: something moves, CJ acts or
  // an event just came; low: only gentle breathing, drawn a few times a second; still: nothing to draw.
  var IDLE_MS = 6000, LOW_FPS = 8;
  function frameMode(o) {
    if (o.hidden) return "paused";
    if (o.moving || o.now < o.activeUntil) return "smooth";
    return o.breathing ? "low" : "still";
  }

  // ---------------------------------------------------------------- A109: the remembered view (this browser only)
  function cleanView(v) {
    if (!v || typeof v !== "object") return null;
    var keys = ["theta", "phi", "r", "tx", "ty", "tz"];
    for (var i = 0; i < keys.length; i++) if (typeof v[keys[i]] !== "number" || !isFinite(v[keys[i]])) return null;
    if (v.r < 6 || v.r > 90 || v.phi < 0.2 || v.phi > Math.PI - 0.2) return null;
    if (Math.abs(v.tx) > 80 || Math.abs(v.ty) > 80 || Math.abs(v.tz) > 80) return null;
    return { theta: v.theta % (Math.PI * 2), phi: v.phi, r: v.r, tx: v.tx, ty: v.ty, tz: v.tz };
  }

  // ---------------------------------------------------------------- A109: the command palette's ranking
  // Every word typed must appear in the item's text; a match at a word's start ranks higher, a
  // shorter text higher. Returns the items in order (at most `limit`).
  function rank(items, query, limit) {
    var words = String(query || "").toLowerCase().split(/\s+/).filter(Boolean);
    var scored = [];
    items.forEach(function (it, i) {
      var text = (it.label + " " + (it.hint || "") + " " + (it.keywords || "")).toLowerCase(), score = 0;
      for (var k = 0; k < words.length; k++) {
        var at = text.indexOf(words[k]);
        if (at < 0) return;
        score += (at === 0 || /[\s:/(-]/.test(text.charAt(at - 1))) ? 10 : 3;
      }
      scored.push([it, score - it.label.length / 100, i]);
    });
    scored.sort(function (a, b) { return (b[1] - a[1]) || (a[2] - b[2]); });
    return scored.slice(0, limit || 50).map(function (s) { return s[0]; });
  }

  return { ORDER: ORDER, WORD: WORD, index: index, visibleOf: visibleOf, visibleIds: visibleIds, countsText: countsText,
           worst: worst, placeLabels: placeLabels, priority: priority, snap: snap, eventLine: eventLine, motion: motion,
           placeLabelsAvoid: placeLabelsAvoid, MUST: MUST, labelClashes: labelClashes, control: control, bezier: bezier,
           rimRange: rimRange, arcTable: arcTable, atLength: atLength, offPath: offPath, route: route,
           eventKind: eventKind, frameMode: frameMode, IDLE_MS: IDLE_MS, LOW_FPS: LOW_FPS, cleanView: cleanView, rank: rank };
});
