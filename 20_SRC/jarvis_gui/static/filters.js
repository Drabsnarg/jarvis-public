/* Jarvis GUI: filter chips, search and sort for the project cards (D26). Pure functions, no DOM.
   The server supplies each project's plain.chips, plain.search_text, plain.last_activity and
   plain.needs_count; this file only combines them. Loaded by the page and by a Node test
   (40_TESTS/test_gui_v02.py), so it works with or without `module`. */
(function (root) {
  "use strict";

  var CHIPS = ["needs_me", "codex", "claude", "idle", "unclear"];
  var SORTS = ["activity", "name", "needs"];
  var DEFAULT_VIEW = { chips: [], query: "", sort: "activity" };

  function terms(query) {
    return String(query || "").toLowerCase().split(/\s+/).filter(function (t) { return t.length > 0; });
  }

  // A project shows when it has ANY selected chip (none selected = all) and EVERY search term
  // appears in its name or About text.
  function matches(p, view) {
    var pl = p.plain || {};
    var chips = (view && view.chips) || [];
    if (chips.length) {
      var mine = pl.chips || [];
      var hit = false;
      for (var i = 0; i < chips.length; i++) if (mine.indexOf(chips[i]) !== -1) { hit = true; break; }
      if (!hit) return false;
    }
    var hay = String(pl.search_text || p.id || "").toLowerCase();
    var ts = terms(view && view.query);
    for (var j = 0; j < ts.length; j++) if (hay.indexOf(ts[j]) === -1) return false;
    return true;
  }

  function byName(a, b) {
    var x = String(a.id).toLowerCase(), y = String(b.id).toLowerCase();
    return x < y ? -1 : x > y ? 1 : 0;
  }

  var COMPARE = {
    // newest first; a project with no known time goes last
    activity: function (a, b) {
      var x = (a.plain && a.plain.last_activity) || 0, y = (b.plain && b.plain.last_activity) || 0;
      return y - x || byName(a, b);
    },
    name: byName,
    // most items for you first
    needs: function (a, b) {
      var x = (a.plain && a.plain.needs_count) || 0, y = (b.plain && b.plain.needs_count) || 0;
      return y - x || byName(a, b);
    }
  };

  // A stored or typed view, made safe: unknown chips dropped, unknown sort -> activity.
  function cleanView(v) {
    v = v && typeof v === "object" ? v : {};
    var chips = Array.isArray(v.chips) ? v.chips.filter(function (c) { return CHIPS.indexOf(c) !== -1; }) : [];
    var sort = SORTS.indexOf(v.sort) !== -1 ? v.sort : DEFAULT_VIEW.sort;
    var query = typeof v.query === "string" ? v.query.slice(0, 200) : "";
    return { chips: chips, query: query, sort: sort };
  }

  function apply(projects, view) {
    view = cleanView(view);
    return (projects || []).filter(function (p) { return matches(p, view); }).sort(COMPARE[view.sort]);
  }

  // How many projects each chip would show on its own (for the chip labels).
  function counts(projects) {
    var out = {};
    CHIPS.forEach(function (c) { out[c] = 0; });
    (projects || []).forEach(function (p) {
      ((p.plain && p.plain.chips) || []).forEach(function (c) { if (c in out) out[c] += 1; });
    });
    return out;
  }

  var api = { CHIPS: CHIPS, SORTS: SORTS, DEFAULT_VIEW: DEFAULT_VIEW, matches: matches, apply: apply,
    cleanView: cleanView, counts: counts };
  if (typeof module === "object" && module && module.exports) module.exports = api;
  else root.JarvisFilters = api;
})(this);
