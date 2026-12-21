// D46: the component helpers (10_DOCS/SPHERE_DESIGN.md section 2): glass dialog with a focus trap,
// confirm, tabs, dropdown menu, toast, chip, status badge, field and copy-a-command box. Every
// element is built with createElement and textContent: no markup is ever made from strings.
(function () {
  "use strict";

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = String(text);
    return e;
  }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); return node; }
  function btn(label, cls, onClick) {
    var b = el("button", "g-btn" + (cls ? " " + cls : ""), label);
    b.type = "button";
    if (onClick) b.addEventListener("click", onClick);
    return b;
  }
  function focusables(root) {
    return Array.prototype.filter.call(root.querySelectorAll(
      'button, [href], input, select, textarea, [tabindex]:not([tabindex="-1"])'), function (x) {
      return !x.disabled && x.offsetParent !== null;
    });
  }

  // ---------------------------------------------------------------- layers (v1.1.28, D137: the close-out rules)
  // Every overlay is a layer: it carries data-overlay and a visible X (xButton: top right, a real <button> with an
  // aria-label); ONE Esc handler closes the top-most layer only; closing returns focus to the element that opened
  // it and puts back the scroll position under it. Passive layers (the toasts, the banner) take no focus and close
  // on Esc only when no other layer is open. Tested by 40_TESTS/test_v1128_overlays_browser.py.
  var layers = [];
  function scrollers(node) {
    var out = [];
    for (var n = node && node.parentElement; n && n !== document.documentElement; n = n.parentElement) {
      if (n.scrollHeight > n.clientHeight || n.scrollWidth > n.clientWidth) out.push([n, n.scrollTop, n.scrollLeft]);
    }
    return out;
  }
  function layerIndex(node) {
    for (var i = layers.length - 1; i >= 0; i--) if (layers[i].el === node) return i;
    return -1;
  }
  function layerOpen(node, close, opts) {
    opts = opts || {};
    node.setAttribute("data-overlay", opts.kind || "overlay");
    var i = layerIndex(node);
    if (i >= 0) { var again = layers.splice(i, 1)[0]; again.close = close; layers.push(again); return again; }
    var opener = opts.opener || document.activeElement;
    var entry = { el: node, close: close, passive: !!opts.passive, opener: opener, scroll: opts.passive ? [] : scrollers(opener) };
    layers.push(entry);
    return entry;
  }
  function layerClosed(node, noRestore) {
    var i = layerIndex(node);
    if (i < 0) return;
    var entry = layers.splice(i, 1)[0];
    if (entry.passive || noRestore) return;  // noRestore: the overlay hands off to what it ran (e.g. a palette item)
    var a = document.activeElement, lost = !a || a === document.body || !a.isConnected || node.contains(a);
    if (lost && entry.opener && entry.opener.isConnected && entry.opener.focus) {
      try { entry.opener.focus({ preventScroll: true }); } catch (e) { entry.opener.focus(); }
    }
    entry.scroll.forEach(function (s) { s[0].scrollTop = s[1]; s[0].scrollLeft = s[2]; });
  }
  function isShown(node) {
    return !!(node && node.isConnected && !node.hidden && node.getClientRects().length);
  }
  function topLayer() {
    for (var pass = 0; pass < 2; pass++) {
      for (var i = layers.length - 1; i >= 0; i--) {
        var l = layers[i];
        if (!isShown(l.el)) { layers.splice(i, 1); continue; }  // gone some other way: forget it
        if (l.passive === (pass === 1)) return l;
      }
    }
    return null;
  }
  window.addEventListener("keydown", function (e) {
    if (e.key !== "Escape" || e.defaultPrevented) return;
    var top = topLayer();
    if (!top) return;
    e.preventDefault();
    e.stopImmediatePropagation();
    top.close();
  }, true);
  function xButton(label, onClick) {
    var b = el("button", "g-x");
    b.type = "button";
    b.title = label;
    b.setAttribute("aria-label", label);
    b.setAttribute("data-overlay-close", "");
    if (onClick) b.addEventListener("click", function (e) { e.stopPropagation(); onClick(); });
    return b;
  }

  // ---------------------------------------------------------------- dialog (one at a time, plus a confirm on top)
  var stack = [];
  function dialog(opts) {
    var scrim = el("div", "g-scrim");
    var box = el("div", "g-dialog g-panel" + (opts.small ? " g-small" : ""));
    box.setAttribute("role", "dialog");
    box.setAttribute("aria-modal", "true");
    var head = el("div", "g-dialog-head");
    var titles = el("div");
    if (opts.eyebrow) titles.appendChild(el("p", "g-eyebrow", opts.eyebrow));
    var h = el("h2", "g-title", opts.title || "");
    h.id = "g-dialog-title-" + stack.length;
    box.setAttribute("aria-labelledby", h.id);
    titles.appendChild(h);
    head.appendChild(titles);
    var entry = { box: box, scrim: scrim, title: h, onClose: opts.onClose };
    function shut() {
      var i = stack.indexOf(entry);
      if (i < 0) return;
      stack.splice(i, 1);
      if (scrim.parentNode) scrim.parentNode.removeChild(scrim);
      if (box.parentNode) box.parentNode.removeChild(box);
      if (entry.onClose) entry.onClose();  // a confirm resolves false here: X, Esc and a click outside are Cancel
      layerClosed(box);
    }
    entry.close = shut;
    var close = xButton("Close", shut);  // v1.1.28: a visible X, top right
    head.appendChild(close);
    var body = el("div", "g-dialog-body");
    entry.body = body;
    box.appendChild(head);
    box.appendChild(body);
    scrim.setAttribute("data-overlay", "backdrop");
    scrim.addEventListener("click", shut);
    document.body.appendChild(scrim);
    document.body.appendChild(box);
    stack.push(entry);
    layerOpen(box, shut, { kind: opts.small ? "confirm" : "dialog" });
    if (opts.build) opts.build(body, entry);
    var f = focusables(box);
    (f[1] || f[0] || box).focus();
    return entry;
  }
  document.addEventListener("keydown", function (e) {
    var top = stack[stack.length - 1];
    if (!top) return;
    if (e.key === "Tab") {  // the focus stays inside the open dialog (Esc: the layers' one handler above)
      var f = focusables(top.box);
      if (!f.length) return;
      if (e.shiftKey && document.activeElement === f[0]) { e.preventDefault(); f[f.length - 1].focus(); }
      else if (!e.shiftKey && document.activeElement === f[f.length - 1]) { e.preventDefault(); f[0].focus(); }
    }
  });

  // A confirm for anything risky: resolves true only on the OK button.
  function confirm(opts) {
    return new Promise(function (resolve) {
      var done = false;
      dialog({ small: true, eyebrow: opts.eyebrow || "Please confirm", title: opts.title, onClose: function () {
        if (!done) resolve(false);
      }, build: function (body, d) {
        body.appendChild(el("p", "g-muted", opts.text));
        var foot = el("div", "g-row g-end");
        foot.appendChild(btn("Cancel", "g-btn-ghost", function () { d.close(); }));
        // v1.1.28 (D137): the confirming button wears Tally, the brand's colour for Send and confirm actions
        foot.appendChild(btn(opts.ok || "OK", (opts.danger ? "g-btn-danger" : "g-btn-primary") + " g-btn-confirm", function () {
          done = true; d.close(); resolve(true);
        }));
        body.appendChild(foot);
      } });
    });
  }

  // v1.1.28 (D137): a small form in place of the browser's own prompt() (which had no X and blocked the page).
  // Resolves the field values on the OK button only; X, Esc and a click outside resolve null (cancel).
  function ask(opts) {
    return new Promise(function (resolve) {
      var done = false;
      dialog({ small: true, eyebrow: opts.eyebrow, title: opts.title, onClose: function () { if (!done) resolve(null); },
        build: function (body, d) {
          var inputs = (opts.fields || []).map(function (f) {
            var i = input(f.value, { type: f.type || "text", "aria-label": f.label });
            body.appendChild(field(f.label, i, f.hint));
            return i;
          });
          var foot = el("div", "g-row g-end");
          foot.appendChild(btn("Cancel", "g-btn-ghost", function () { d.close(); }));
          foot.appendChild(btn(opts.ok || "OK", "g-btn-primary", function () {
            done = true; d.close(); resolve(inputs.map(function (i) { return i.value; }));
          }));
          body.appendChild(foot);
          setTimeout(function () { if (inputs[0]) inputs[0].focus(); }, 0);
        } });
    });
  }

  // ---------------------------------------------------------------- tabs
  // A109C (P34-04): ONE window resize listener serves every tab row. A row leaves the list once it is
  // out of the page (checked after the render that made it), so re-rendering never adds listeners.
  var tabRows = [];
  function pruneRows() {
    tabRows = tabRows.filter(function (r) { return r.wrap.isConnected || !r.checked; });
  }
  window.addEventListener("resize", function () {
    pruneRows();
    tabRows.forEach(function (r) { if (r.wrap.isConnected) r.fades(); });
  });
  function tabs(container, items, onPick, selected) {
    // A109: the tab row scrolls sideways when it doesn't fit, with soft fades at the edges that have
    // more tabs; the chosen tab is scrolled into view; the mouse wheel scrolls the row.
    var wrap = el("div", "g-tabs-wrap");
    var bar = el("div", "g-tabs");
    bar.setAttribute("role", "tablist");
    wrap.appendChild(bar);
    function fades() {
      wrap.classList.toggle("g-more-left", bar.scrollLeft > 2);
      wrap.classList.toggle("g-more-right", bar.scrollLeft + bar.clientWidth < bar.scrollWidth - 2);
    }
    bar.addEventListener("scroll", fades);
    bar.addEventListener("wheel", function (e) {
      if (bar.scrollWidth <= bar.clientWidth || Math.abs(e.deltaX) > Math.abs(e.deltaY)) return;
      e.preventDefault();
      bar.scrollLeft += e.deltaY;
    }, { passive: false });
    var row = { wrap: wrap, fades: fades, checked: false };
    pruneRows();
    tabRows.push(row);
    setTimeout(function () { row.checked = true; }, 0);
    var panel = el("div", "g-tabpanel");
    panel.setAttribute("role", "tabpanel");
    var buttons = {};
    function select(id) {
      items.forEach(function (it) {
        var on = it.id === id;
        buttons[it.id].setAttribute("aria-selected", on ? "true" : "false");
        buttons[it.id].tabIndex = on ? 0 : -1;
      });
      panel.setAttribute("aria-labelledby", "g-tab-" + id);
      clear(panel);
      onPick(id, panel);
      cur = id;
      reveal(id);
    }
    var cur = null;
    function reveal(id) {
      var b = buttons[id];
      if (b && bar.scrollWidth > bar.clientWidth) {
        var l = b.offsetLeft, r = l + b.offsetWidth;
        if (l < bar.scrollLeft + 24) bar.scrollLeft = Math.max(0, l - 24);
        else if (r > bar.scrollLeft + bar.clientWidth - 24) bar.scrollLeft = r - bar.clientWidth + 24;
      }
      fades();
    }
    items.forEach(function (it, i) {
      var b = el("button", "g-tab", it.label);
      b.type = "button";
      b.id = "g-tab-" + it.id;
      b.setAttribute("role", "tab");
      b.addEventListener("click", function () { select(it.id); });
      b.addEventListener("keydown", function (e) {
        var d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
        if (!d) return;
        var next = items[(i + d + items.length) % items.length];
        select(next.id);
        buttons[next.id].focus();
      });
      buttons[it.id] = b;
      bar.appendChild(b);
    });
    container.appendChild(wrap);
    container.appendChild(panel);
    select(selected || items[0].id);
    setTimeout(function () { reveal(cur); }, 0);  // again once it is laid out
    return { select: select, panel: panel };
  }
  function tabRowCount() { pruneRows(); return tabRows.length; }  // for the A109C listener test

  // ---------------------------------------------------------------- dropdown menu
  var openMenu = null;
  function closeMenu() {
    if (openMenu) {
      var m = openMenu.menu;
      if (m.parentNode) m.parentNode.removeChild(m);
      openMenu.button.setAttribute("aria-expanded", "false");
      openMenu = null;
      layerClosed(m);  // v1.1.28: focus goes back to the menu's button
    }
  }
  function menu(label, items, cls) {
    var wrap = el("span", "g-menu-wrap");
    var b = btn(label, cls || "g-btn-sm");
    b.setAttribute("aria-haspopup", "menu");
    b.setAttribute("aria-expanded", "false");
    b.addEventListener("click", function (e) {
      e.stopPropagation();
      var was = openMenu && openMenu.button === b;
      closeMenu();
      if (was) return;
      var m = el("div", "g-menu g-panel");
      m.setAttribute("role", "menu");
      var x = xButton("Close menu", closeMenu);  // v1.1.28: a visible X, top right
      x.setAttribute("role", "menuitem");
      m.appendChild(x);
      (typeof items === "function" ? items() : items).forEach(function (it) {
        var x = el("button", it.danger ? "g-danger" : "", it.label);
        x.type = "button";
        x.setAttribute("role", "menuitem");
        x.disabled = !!it.disabled;
        if (it.title) x.title = it.title;
        x.addEventListener("click", function (ev) { ev.stopPropagation(); closeMenu(); it.run(); });
        m.appendChild(x);
      });
      m.addEventListener("keydown", function (ev) {
        var f = focusables(m), i = f.indexOf(document.activeElement);
        if (ev.key === "ArrowDown") { ev.preventDefault(); (f[i + 1] || f[0]).focus(); }
        if (ev.key === "ArrowUp") { ev.preventDefault(); (f[i - 1] || f[f.length - 1]).focus(); }
      });
      wrap.appendChild(m);
      b.setAttribute("aria-expanded", "true");
      openMenu = { menu: m, button: b };
      layerOpen(m, closeMenu, { kind: "menu", opener: b });
      var first = focusables(m)[1] || focusables(m)[0];  // the first item (the X comes first in the DOM)
      if (first) first.focus();
    });
    wrap.appendChild(b);
    return wrap;
  }
  document.addEventListener("click", closeMenu);

  // ---------------------------------------------------------------- small pieces
  var toastTimer = null;
  // v1.1.28: a toast is a passive layer with its own X (the message is the text node; the X is drawn by CSS, so
  // textContent stays the message). An error stays until closed or 8 s, a note 4.5 s.
  function passive(t, hide) {
    layerOpen(t, hide, { kind: "toast", passive: true });
  }
  function toastBox(id, cls) {
    var t = document.getElementById(id);
    if (!t) {
      t = el("div", cls);
      t.id = id;
      t.setAttribute("role", "status");
      t.setAttribute("aria-live", "polite");
      document.body.appendChild(t);
    }
    return t;
  }
  function setToastText(t, text, label, hide) {
    clear(t);
    t.appendChild(el("span", "g-toast-text", text));
    t.appendChild(xButton(label || "Dismiss this message", hide));
  }
  function toast(text, isError) {
    var t = toastBox("g-toast", "g-toast g-panel");
    function hide() { clearTimeout(toastTimer); t.hidden = true; layerClosed(t); }
    setToastText(t, text, "Dismiss this message", hide);
    t.className = "g-toast g-panel" + (isError ? " g-bad" : "");
    t.hidden = false;
    passive(t, hide);
    clearTimeout(toastTimer);
    toastTimer = setTimeout(hide, isError ? 8000 : 4500);
  }
  function chip(text, kind) { return el("span", "g-chip" + (kind ? " g-" + kind : ""), text); }
  var STATE_WORDS = { running: "running", idle: "idle", off: "off", paused: "paused", failed: "failed", unmounted: "not mounted" };
  function badge(state, text) {
    var s = STATE_WORDS[state] ? state : "off";
    return el("span", "g-badge gs-" + s, text || STATE_WORDS[s]);
  }
  function field(label, input, hint) {
    var f = el("label", "g-field");
    f.appendChild(el("span", "", label));
    f.appendChild(input);
    if (hint) f.appendChild(el("small", "", hint));
    return f;
  }
  function input(value, attrs) {
    var i = el((attrs && attrs.multiline) ? "textarea" : "input", (attrs && attrs.multiline) ? "g-textarea" : "g-input");
    if (!(attrs && attrs.multiline)) i.type = (attrs && attrs.type) || "text";
    i.value = value === undefined || value === null ? "" : String(value);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k !== "multiline" && k !== "type") i.setAttribute(k, attrs[k]);
    });
    return i;
  }
  function select(options, value) {
    var s = el("select", "g-select");
    options.forEach(function (o) {
      var opt = el("option", "", o[1]);
      opt.value = o[0];
      if (o[2]) opt.disabled = true;
      s.appendChild(opt);
    });
    s.value = value;
    return s;
  }
  function command(text) {
    var box = el("div", "g-cmd");
    box.appendChild(el("code", "", text));
    box.appendChild(btn("Copy", "g-btn-sm", function () {
      var ok = function () { toast("Copied. Paste it into PowerShell."); };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(ok, function () { toast("Copy didn't work here. Select the text instead.", true); });
      } else {
        toast("Copy didn't work here. Select the text instead.", true);
      }
    }));
    return box;
  }
  function kv(pairs) {
    var dl = el("dl", "g-kv");
    pairs.forEach(function (p) {
      if (p[1] === undefined || p[1] === null || p[1] === "") return;
      dl.appendChild(el("dt", "", p[0]));
      var dd = el("dd");
      if (p[1] instanceof Node) dd.appendChild(p[1]); else dd.textContent = String(p[1]);
      dl.appendChild(dd);
    });
    return dl;
  }
  function eyebrow(num, text) {
    var p = el("p", "g-eyebrow");
    if (num) p.appendChild(el("span", "g-num", num + " /"));
    p.appendChild(document.createTextNode(text));
    return p;
  }
  // An API write with the reply shown: a toast either way; resolves the reply.
  function write(path, body, okText) {
    return window.JarvisApi.post(path, body).then(function (r) {
      toast(r.ok ? (okText || (r.data && r.data.message) || "Saved.") :
            ((r.data && r.data.error) || "That didn't work."), !r.ok);
      return r;
    }, function () {
      toast("Jarvis's dashboard didn't answer. Is it still running?", true);
      return { ok: false, status: 0, data: {} };
    });
  }

  window.UI = { el: el, clear: clear, btn: btn, dialog: dialog, confirm: confirm, tabs: tabs, tabRowCount: tabRowCount, menu: menu, toast: toast,
                chip: chip, badge: badge, field: field, input: input, select: select, command: command, kv: kv,
                eyebrow: eyebrow, write: write, top: function () { return stack[stack.length - 1] || null; },
                // v1.1.28 (D137): the close-out rules, for the overlays built outside this file
                xButton: xButton, ask: ask, layerOpen: layerOpen, layerClosed: layerClosed, setToastText: setToastText,
                layers: function () { return layers.slice(); } };
})();
