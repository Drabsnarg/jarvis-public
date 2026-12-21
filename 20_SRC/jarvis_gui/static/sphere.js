// D45: the one 3D sphere, front and centre (10_DOCS/SPHERE_DESIGN.md sections 1 and 4).
// three.js r170 is vendored (/vendor/three.module.min.js, 10_DOCS/THIRD_PARTY.md); nothing loads from
// the internet. Every node, state, group and home position comes from GET /api/runtime (the server's
// jarvis_gui/sphere.py); a line lights ONLY for a NEW action-log row from /api/runtime/events.
// Drag = orbit, wheel = zoom, click = focus (a group also opens or closes), double-click = the node's
// overlay, double-click on empty space = back to the start view. Edit layout: drag a node in 3D (on
// the plane facing you), dropped on whole grid units and saved in Jarvis's database (POST
// /api/sphere/layout, token, logged); Reset layout clears them.
// A109 (the GUI polish): each node is three layers: an opaque, softly shaded body, a crisp rim, and a
// glow that starts AT the rim and fades outward (it never covers the body); a small type icon sits in
// the body. Edges are tapered, slightly curved ribbons; an event's particle travels the EXACT curve the
// edge is drawn with (sphere-core.js control/bezier), rim to rim, at a steady speed on screen, along
// the tree's lines (never a shortcut), brightening the edge under it, coloured by event type. Labels
// sit below their node with clearance on a backing plate and avoid every other label AND every node
// (sphere-core.js placeLabelsAvoid). Hover dims what is unrelated. Depth fog, guide rings, eased camera
// moves, a Recenter button, the view remembered in this browser, keyboard control. The GPU is shared
// with local AI: nothing is drawn while the window is hidden, a few frames a second while only the
// glow breathes, full speed only while something moves (core.frameMode); Health shows which.
import * as THREE from "/vendor/three.module.min.js";

const api = window.JarvisApi, core = window.JarvisSphereCore;
const stage = document.getElementById("sphere");
const holder = document.getElementById("sphere-canvas");
const labelLayer = document.getElementById("sphere-labels");
const reduce = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);
const MOTION = core.motion(reduce);
const GRAPH_MS = 10000, EVENTS_MS = 2000;
const SIZE = { root: 0.95, group: 0.7, node: 0.42 };
const SEG = 20;  // points per edge curve
const VIEW_KEY = "jarvis.view";
const START = { theta: 0.18, phi: 1.38 };
const EDIT_NOTE = "Drag a part to move it. It lands on the grid and is saved.";

const st = {
  graph: null, visualSignature: null, ix: null, open: {}, saved: {}, objects: {}, visible: [], pulses: [], flashes: [], lastId: null,
  editing: false, drag: null, hover: null, focus: null, frames: [], scheduled: false, busy: false, colors: {},
  cam: { theta: START.theta, phi: 1.38, r: 34, target: new THREE.Vector3() },
  goal: { theta: START.theta, phi: 1.38, r: 34, target: new THREE.Vector3() },
  tween: null, activeUntil: 0, lastFrame: 0, related: null, lastEvent: {}, boxes: [], discs: [], mode: "still",
  placed: {}, calm: 0, settled: false, selfTestWanted: false, kfocus: null, ring: null, live: null
};
const SETTLE_FRAMES = 8;  // A109C (P34-02): frames in a row with nothing moving = the layout has settled
const HASH = {};
String(window.location.hash || "").replace(/^#/, "").split("&").forEach(function (kv) {
  const i = kv.indexOf("=");
  if (i <= 0) return;
  try { HASH[kv.slice(0, i)] = decodeURIComponent(kv.slice(i + 1)); } catch (e) { /* A109C (P34-06): a malformed link value is ignored */ }
});

function note(text) {
  const n = document.getElementById("sphere-note");
  if (n) n.textContent = text || "";
}
function css(name, fallback) {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || fallback;
}
function readColors() {
  st.light = document.documentElement.getAttribute("data-theme") === "light";
  // v1.1.28 (D137): the brand's status roles (theme.css): running Live Green, idle Sea Glass, paused Lamp, failed Tally
  st.colors = { running: css("--st-running", "#3DF0A0"), idle: css("--st-idle", "#A8D8C0"), off: css("--grey", "#5E7F74"),
                paused: css("--st-paused", "#F5B040"), failed: css("--st-failed", "#FF4A2E"), unmounted: css("--faint", "#8FBFA8"),
                line: css("--edge", "#7FB09C"), text: css("--text", "#ECE5D2"), bg: css("--bg", "#0B1A18"),
                alert: css("--ev-alert", "#FF4A2E"), heartbeat: css("--ev-heartbeat", "#3DF0A0"),
                data: css("--ev-data", "#A8D8C0"), ai: css("--ev-ai", "#F5B040"), guide: css("--faint", "#8FBFA8"),
                ring1: css("--mark-ring-1", "#A8D8C0"), ring2: css("--mark-ring-2", "#6FA894"), ring3: css("--mark-ring-3", "#477C6C"),
                core: css("--mark-core", "#3DF0A0"), dot: css("--mark-dot", "#ECE5D2") };
  st.bg = new THREE.Color(st.colors.bg);
}

// ---------------------------------------------------------------- the scene
let renderer = null;  // made at the end of this file, once every constant above is defined

function start() {
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2));
  renderer.setClearColor(0x000000, 0);
  holder.appendChild(renderer.domElement);
  const cv = renderer.domElement;
  cv.tabIndex = 0;
  cv.setAttribute("role", "application");
  cv.setAttribute("aria-label", "Jarvis's network in 3D. Tab moves from part to part, Enter opens a group or a part's details, " +
                  "Escape lets go. Arrow keys turn it, plus and minus zoom, R goes back to the start view.");
  st.ring = document.createElement("div");  // A109C (P34-05): the keyboard focus ring on one part
  st.ring.className = "s-kfocus";
  st.ring.hidden = true;
  st.ring.setAttribute("aria-hidden", "true");
  labelLayer.appendChild(st.ring);
  st.live = document.createElement("div");  // says the focused part's name to a screen reader
  st.live.className = "s-live";
  st.live.setAttribute("aria-live", "polite");
  holder.appendChild(st.live);
  readColors();
  st.scene = new THREE.Scene();
  st.scene.fog = new THREE.Fog(st.bg, 30, 80);
  st.camera = new THREE.PerspectiveCamera(46, 1, 0.1, 400);
  st.scene.add(st.camera);
  st.hemi = new THREE.HemisphereLight(0xffffff, 0x223030, 1.15);
  st.scene.add(st.hemi);
  const key = new THREE.DirectionalLight(0xffffff, 1.1);
  key.position.set(-6, 8, 10);  // from the upper left of the view, with the camera
  st.camera.add(key);
  st.camera.add(key.target);
  st.geo = new THREE.SphereGeometry(1, 40, 28);
  st.hitGeo = new THREE.SphereGeometry(1, 10, 8);
  st.tex = { glow: glowTexture(), ring: ringTexture(false, 0.10), dashed: ringTexture(true, 0.10), thin: ringTexture(false, 0.045),
             spark: sparkTexture(), icons: {} };
  st.edgeMat = new THREE.MeshBasicMaterial({ vertexColors: true, transparent: true, depthWrite: false, side: THREE.DoubleSide,
                                             fog: false });
  st.edgeMesh = new THREE.Mesh(new THREE.BufferGeometry(), st.edgeMat);
  st.edgeMesh.frustumCulled = false;
  st.edgeMesh.renderOrder = 1;
  st.scene.add(st.edgeMesh);
  st.guides = buildGuides();
  st.scene.add(st.guides);
  // v1.1.28 (D137): Settings -> Appearance -> Centerpiece: the sphere's guide rings, or the Drabsnarg D in 3D
  setCenterpiece(document.documentElement.getAttribute("data-centerpiece"));
  new MutationObserver(function () { setCenterpiece(document.documentElement.getAttribute("data-centerpiece")); kick(true); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ["data-centerpiece"] });
  st.raycaster = new THREE.Raycaster();
  bindPointer();
  bindKeys();
  window.addEventListener("resize", function () { resize(); kick(true); });
  document.addEventListener("visibilitychange", function () { kick(!document.hidden); });
  new MutationObserver(function () { readColors(); restyleAll(); kick(true); })
    .observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
  new MutationObserver(function () { offset(); kick(true); }).observe(document.body, { attributes: true, attributeFilter: ["class"] });
  resize();
  window.JarvisSphere = {
    available: true, reload: load, focus: focusOn, graph: function () { return st.graph; },
    setEditing: setEditing, reset: resetLayout, recenter: recenter, selfTest: selfTest, show: show,
    // v1.1.28 (D137), read-only, for the centerpiece tests: what a pointer at (x, y) picks, where a part is on
    // screen, and the camera's place
    pickAt: function (x, y) { return pick({ clientX: x, clientY: y }); },
    screenOf: function (id) { const o = st.objects[id]; return o && o.screen ? { x: o.screen.x, y: o.screen.y } : null; },
    visibleIds: function () { return st.visible.slice(); },
    view: function () { return { theta: st.cam.theta, phi: st.cam.phi, r: st.cam.r }; },
    stats: { fps: 0, frameMs: 0, nodes: 0, mode: "still", paused: false, centerpiece: st.centerpiece || "sphere",
             triangles: 0, calls: 0, frames: 0 }
  };
  const edit = document.getElementById("sphere-edit"), reset = document.getElementById("sphere-reset");
  const home = document.getElementById("sphere-recenter");
  if (edit) edit.addEventListener("click", function () { setEditing(!st.editing); });
  if (reset) reset.addEventListener("click", resetLayout);
  if (home) home.addEventListener("click", recenter);
  if (HASH.edit === "1") setEditing(true);
  restoreView();
  Promise.all([api.get("/api/sphere/layout").catch(function () { return {}; })]).then(function (r) {
    const lay = r[0] || {};
    st.saved = lay.positions || {};
    (lay.open || []).forEach(function (g) { st.open[g] = true; });
    (HASH.open || "").split(",").forEach(function (g) { if (g) st.open[g] = true; });
    load();
  });
  setInterval(function () { if (!document.hidden) load(); }, GRAPH_MS);
  setInterval(function () { if (!document.hidden) pollEvents(); }, EVENTS_MS);
}

function canvasTexture(size, draw) {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  draw(c.getContext("2d"), size);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 4;
  return t;
}
// The glow starts AT the rim (radius RIM of the texture) and fades outward; inside it is empty, so
// it never washes over the body.
const GLOW_RIM = 0.36;
function glowTexture() {
  return canvasTexture(256, function (g, s) {
    const h = s / 2, img = g.createImageData(s, s);
    for (let y = 0; y < s; y++) {
      for (let x = 0; x < s; x++) {
        const r = Math.hypot(x + 0.5 - h, y + 0.5 - h) / h;
        let a = 0;
        if (r >= GLOW_RIM && r <= 1) a = Math.pow(1 - (r - GLOW_RIM) / (1 - GLOW_RIM), 2.4);
        const i = (y * s + x) * 4;
        img.data[i] = img.data[i + 1] = img.data[i + 2] = 255;
        img.data[i + 3] = Math.round(255 * a);
      }
    }
    g.putImageData(img, 0, 0);
  });
}
// A crisp ring whose centre line is at RING_AT of the texture's half-width.
const RING_AT = 0.86;
function ringTexture(dashed, width) {
  return canvasTexture(256, function (g, s) {
    g.strokeStyle = "rgba(255,255,255,1)";
    g.lineWidth = s / 2 * width;
    if (dashed) g.setLineDash([s * 0.09, s * 0.07]);
    g.beginPath();
    g.arc(s / 2, s / 2, s / 2 * RING_AT, 0, Math.PI * 2);
    g.stroke();
  });
}
function sparkTexture() {
  return canvasTexture(128, function (g, s) {
    const grd = g.createRadialGradient(s / 2, s / 2, 0, s / 2, s / 2, s / 2);
    grd.addColorStop(0, "rgba(255,255,255,1)");
    grd.addColorStop(0.22, "rgba(255,255,255,1)");
    grd.addColorStop(0.32, "rgba(255,255,255,0.55)");
    grd.addColorStop(0.6, "rgba(255,255,255,0.16)");
    grd.addColorStop(1, "rgba(255,255,255,0)");
    g.fillStyle = grd;
    g.fillRect(0, 0, s, s);
  });
}
// Small type icons drawn as strokes (never text from the data): core, project, service, agent, AI
// provider, and one per group.
function iconKind(n) {
  if (n.kind === "root") return "core";
  if (n.group) return { aitools: "project", brain: "provider", "prospecting-manager": "team", "grp:core": "service",
                        "grp:agents": "agent" }[n.id] || "service";
  const id = String(n.id);
  if (n.kind === "project" || id.indexOf("project:") === 0) return "project";
  if (n.kind === "agent" || id.indexOf("agent:") === 0 || n.kind === "worker") return "agent";
  if (n.kind === "provider" || n.kind === "model" || id.indexOf("provider:") === 0) return "provider";
  return "service";
}
function iconTexture(kind) {
  if (st.tex.icons[kind]) return st.tex.icons[kind];
  st.tex.icons[kind] = canvasTexture(128, function (g, s) {
    g.strokeStyle = g.fillStyle = "#ffffff";
    g.lineWidth = 9;
    g.lineCap = g.lineJoin = "round";
    g.translate(s / 2, s / 2);
    g.beginPath();
    if (kind === "core") {  // a hexagon with a dot
      for (let k = 0; k < 6; k++) { const a = Math.PI / 6 + k * Math.PI / 3; g[k ? "lineTo" : "moveTo"](Math.cos(a) * 30, Math.sin(a) * 30); }
      g.closePath(); g.stroke(); g.beginPath(); g.arc(0, 0, 9, 0, Math.PI * 2); g.fill();
    } else if (kind === "project") {  // a folder
      g.moveTo(-30, -16); g.lineTo(-10, -16); g.lineTo(-4, -9); g.lineTo(30, -9); g.lineTo(30, 22); g.lineTo(-30, 22); g.closePath(); g.stroke();
    } else if (kind === "agent") {  // a small robot head
      g.strokeRect(-24, -14, 48, 36); g.moveTo(0, -14); g.lineTo(0, -26); g.stroke();
      g.beginPath(); g.arc(-10, 3, 5, 0, Math.PI * 2); g.arc(10, 3, 5, 0, Math.PI * 2); g.fill();
    } else if (kind === "provider") {  // a chip
      g.strokeRect(-18, -18, 36, 36);
      for (let k = -1; k <= 1; k++) {
        g.moveTo(k * 11, -18); g.lineTo(k * 11, -28); g.moveTo(k * 11, 18); g.lineTo(k * 11, 28);
        g.moveTo(-18, k * 11); g.lineTo(-28, k * 11); g.moveTo(18, k * 11); g.lineTo(28, k * 11);
      }
      g.stroke();
    } else if (kind === "team") {  // two people
      g.arc(-12, -10, 8, 0, Math.PI * 2); g.moveTo(20, -10); g.arc(12, -10, 8, 0, Math.PI * 2); g.stroke();
      g.beginPath(); g.moveTo(-28, 24); g.quadraticCurveTo(-12, 0, 4, 24); g.moveTo(-4, 24); g.quadraticCurveTo(12, 0, 28, 24); g.stroke();
    } else {  // a gear: a service or a job
      g.arc(0, 0, 14, 0, Math.PI * 2); g.stroke();
      for (let k = 0; k < 8; k++) { const a = k * Math.PI / 4; g.moveTo(Math.cos(a) * 20, Math.sin(a) * 20); g.lineTo(Math.cos(a) * 29, Math.sin(a) * 29); }
      g.stroke();
    }
  });
  return st.tex.icons[kind];
}

// Faint latitude and longitude rings round Jarvis, and the groups' orbit, so the space reads as 3D.
function buildGuides() {
  const pts = [], R = 15, g = new THREE.Group();
  for (let lat = -60; lat <= 60; lat += 30) {
    const y = R * Math.sin(lat * Math.PI / 180), rr = R * Math.cos(lat * Math.PI / 180);
    for (let k = 0; k < 72; k++) {
      const a = k / 72 * Math.PI * 2, b = (k + 1) / 72 * Math.PI * 2;
      pts.push(Math.cos(a) * rr, y, Math.sin(a) * rr, Math.cos(b) * rr, y, Math.sin(b) * rr);
    }
  }
  for (let lon = 0; lon < 180; lon += 30) {
    const o = lon * Math.PI / 180;
    for (let k = 0; k < 72; k++) {
      const a = k / 72 * Math.PI * 2, b = (k + 1) / 72 * Math.PI * 2;
      pts.push(R * Math.cos(a) * Math.cos(o), R * Math.sin(a), R * Math.cos(a) * Math.sin(o),
               R * Math.cos(b) * Math.cos(o), R * Math.sin(b), R * Math.cos(b) * Math.sin(o));
    }
  }
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.Float32BufferAttribute(pts, 3));
  st.guideMat = new THREE.LineBasicMaterial({ color: st.colors.guide, transparent: true, opacity: 0.075, depthWrite: false });
  g.add(new THREE.LineSegments(geo, st.guideMat));
  const orbit = [];
  for (let k = 0; k <= 120; k++) { const a = k / 120 * Math.PI * 2; orbit.push(Math.cos(a) * 10.35, Math.sin(a) * 7.2, 0); }
  const og = new THREE.BufferGeometry();
  og.setAttribute("position", new THREE.Float32BufferAttribute(orbit, 3));
  st.orbitMat = new THREE.LineBasicMaterial({ color: st.colors.running, transparent: true, opacity: 0.12, depthWrite: false });
  g.add(new THREE.Line(og, st.orbitMat));
  return g;
}

// ---------------------------------------------------------------- v1.1.28 (D137): the centerpiece
// "sphere" (the default) shows the guide rings; "d" shows CJ's mark in 3D in their place: the three nested D rings of
// brand/drabsnarg-mark-color.svg (viewBox 0 0 100, centre 50,50; each ring a stroked "M L,top H50 A R R 0 0 1 50,bottom
// H L Z") extruded at separate depths (lightest ring outside, darkest inside, as the brand README says), and the core
// always lit (Live Green, unlit material, with its cream dot). It sits BEHIND the nodes' plane, is never picked (the
// pointer and keyboard only ever test the nodes' hit spheres), turns slowly only on frames the sphere draws anyway (so
// it never asks for a frame of its own: the frame modes are unchanged) and takes its colours from theme.css, so the
// light theme uses the light mark's colours. Built once, on first use.
const MARK = { k: 0.17, z: -1.4, rings: [[12, 40, 9, 0], [27, 26, 8, -4], [40, 12, 7, -8]], depth: 4.2, core: [5.5, 2.2],
               face: { dark: 0.45, light: 0.2 }, side: { dark: 0.76, light: 0.45 },
               opacity: { dark: 1, light: 0.5 } };  // light: the light mark's own ink and teals, half see-through  // how far each blends to the background
function dShape(left, radius, half) {  // the outline of one D, in mark units around (50,50), y up
  const sh = new THREE.Shape(), r = radius + half, x = left - half - 50;
  sh.moveTo(x, r); sh.lineTo(0, r); sh.absarc(0, 0, r, Math.PI / 2, -Math.PI / 2, true); sh.lineTo(x, -r); sh.lineTo(x, r);
  return sh;
}
function dRing(left, radius, stroke) {
  const shape = dShape(left, radius, stroke / 2), inner = dShape(left, radius, -stroke / 2);  // the stroke's two edges
  const hole = new THREE.Path(inner.getPoints(24));
  shape.holes.push(hole);
  return shape;
}
// The whole mark is TWO meshes (two draw calls, as many as the sphere's guide lines): the three rings merged into one
// geometry with a colour per vertex (each ring's face and wall shades), and the core with its dot merged into another.
function mergeInto(parts) {  // parts: [{ geo (non-indexed), slotOf(groupIndex) }] -> one geometry + a slot per vertex
  let n = 0;
  parts.forEach(function (p) { n += p.geo.attributes.position.count; });
  const pos = new Float32Array(n * 3), nor = new Float32Array(n * 3), slots = new Array(n);
  let at = 0;
  parts.forEach(function (p) {
    const g = p.geo, c = g.attributes.position.count;
    pos.set(g.attributes.position.array, at * 3);
    nor.set(g.attributes.normal.array, at * 3);
    const groups = g.groups.length ? g.groups : [{ start: 0, count: c, materialIndex: 0 }];
    groups.forEach(function (gr) { for (let i = gr.start; i < gr.start + gr.count; i++) slots[at + i] = p.slotOf(gr.materialIndex); });
    at += c;
    g.dispose();
  });
  const out = new THREE.BufferGeometry();
  out.setAttribute("position", new THREE.BufferAttribute(pos, 3));
  out.setAttribute("normal", new THREE.BufferAttribute(nor, 3));
  out.setAttribute("color", new THREE.BufferAttribute(new Float32Array(n * 3), 3));
  out.userData.slots = slots;
  return out;
}
function buildMark() {
  const g = new THREE.Group(), k = MARK.k;
  const rings = mergeInto(MARK.rings.map(function (r, i) {
    const geo = new THREE.ExtrudeGeometry(dRing(r[0], r[1], r[2]), { depth: MARK.depth, bevelEnabled: false, curveSegments: 24 });
    geo.translate(0, 0, r[3] - MARK.depth);
    return { geo: geo.index ? geo.toNonIndexed() : geo, slotOf: function (mi) { return (mi === 0 ? "face" : "side") + ":ring" + (i + 1); } };
  }));
  // drawn first and never written to the depth buffer: every node, line and label always draws over the mark,
  // wherever a node sits (an expanded group's children too); no fog, so the light theme keeps the mark's own colours.
  // Lambert, not the nodes' standard material: it covers much of the screen, so the cheaper shading keeps the GPU
  // cost at or under the sphere's (40_TESTS/test_v1128_centerpiece_perf.py)
  st.markRings = new THREE.Mesh(rings, new THREE.MeshLambertMaterial({ vertexColors: true, depthWrite: false, fog: false }));
  st.markRings.renderOrder = -2;
  const coreZ = MARK.rings[2][3] + 0.8;
  const core = new THREE.CylinderGeometry(MARK.core[0], MARK.core[0], 1.2, 32).toNonIndexed();
  core.rotateX(Math.PI / 2);
  core.translate(0, 0, coreZ);
  const dot = new THREE.CircleGeometry(MARK.core[1], 24).toNonIndexed();
  dot.translate(0, 0, coreZ + 0.62);
  const lit = mergeInto([{ geo: core, slotOf: function () { return "core"; } }, { geo: dot, slotOf: function () { return "dot"; } }]);
  st.markCore = new THREE.Mesh(lit, new THREE.MeshBasicMaterial({ vertexColors: true, depthWrite: false, fog: false }));
  st.markCore.renderOrder = -1;  // the core is always lit: an unlit material
  g.add(st.markRings);
  g.add(st.markCore);
  g.scale.setScalar(k);
  g.position.z = MARK.z;
  g.traverse(function (o) { o.raycast = function () {}; });  // never picked: clicks and hover go to the nodes only
  return g;
}
function paintSlots(geo, colorOf) {
  const col = geo.attributes.color.array, slots = geo.userData.slots, cache = {};
  for (let i = 0; i < slots.length; i++) {
    const c = cache[slots[i]] || (cache[slots[i]] = colorOf(slots[i]));
    col[i * 3] = c.r; col[i * 3 + 1] = c.g; col[i * 3 + 2] = c.b;
  }
  geo.attributes.color.needsUpdate = true;
}
function styleMark() {
  if (!st.mark) return;
  const bg = new THREE.Color(st.colors.bg), mode = st.light ? "light" : "dark";
  paintSlots(st.markRings.geometry, function (slot) {
    const part = slot.split(":");  // "face:ring1" -> a backdrop shade; walls darker, as in the 3D reference
    return new THREE.Color(st.colors[part[1]]).lerp(bg, MARK[part[0]][mode]);
  });
  paintSlots(st.markCore.geometry, function (slot) { return new THREE.Color(st.colors[slot]); });
  const m = st.markRings.material;
  m.transparent = MARK.opacity[mode] < 1;
  m.opacity = MARK.opacity[mode];
  m.needsUpdate = true;
}
function setCenterpiece(value) {
  const mode = value === "d" ? "d" : "sphere";
  if (mode === "d" && !st.mark) {
    st.mark = buildMark();
    st.scene.add(st.mark);
    styleMark();
  }
  st.centerpiece = mode;
  if (st.guides) st.guides.visible = mode === "sphere";
  if (st.mark) st.mark.visible = mode === "d";
  if (window.JarvisSphere && window.JarvisSphere.stats) window.JarvisSphere.stats.centerpiece = mode;
}

function resize() {
  const w = holder.clientWidth || window.innerWidth, h = holder.clientHeight || window.innerHeight;
  renderer.setSize(w, h, false);
  st.camera.aspect = w / Math.max(1, h);
  st.w = w;
  st.h = h;
  offset();
}

// While a side tab covers the left of the page, the picture moves right so Jarvis stays in view.
function offset() {
  const shift = document.body.classList.contains("drawer-open") ? Math.min(270, st.w * 0.17) : 0;
  if (shift) st.camera.setViewOffset(st.w, st.h, -shift, 0, st.w, st.h); else st.camera.clearViewOffset();
  st.camera.updateProjectionMatrix();
}

// ---------------------------------------------------------------- data
function load() {
  if (st.busy) return;
  st.busy = true;
  api.get("/api/runtime").then(function (g) {
    st.busy = false;
    st.graph = g;
    if (!g.sphere) { st.visualSignature = null; note("Jarvis's network couldn't be read."); return; }
    note(g.connected ? (st.editing ? EDIT_NOTE : "") : (g.reason || "Jarvis's engine isn't connected."));
    // Runtime counters/history still reach every subscriber below. Rebuild the
    // WebGL scene only when its visual model changes; unchanged ten-second polls
    // must not restart six seconds of full-rate rendering on an idle phone.
    const visualSignature = JSON.stringify(g.sphere);
    if (visualSignature !== st.visualSignature) {
      st.visualSignature = visualSignature;
      st.ix = core.index(g.sphere);
      rebuild();
      if (HASH.node && st.objects[HASH.node]) { focusOn(HASH.node, true); }
    }
    linkOptions();
    if (st.lastId === null) pollEvents();
    document.dispatchEvent(new CustomEvent("jarvis:graph", { detail: g }));
    if (HASH.selftest === "1" && !st.selfTestDone) {  // A109C (P34-02): runs on the first settled frame
      st.selfTestDone = true;
      st.selfTestWanted = true;
      kick(true);
    }
  }, function () {
    st.busy = false;
    note("The dashboard didn't answer. It tries again in a few seconds.");
  });
}

// View-only link options for stills (like #open= and #node=): #hover=<id> holds the hover focus on a
// part; #pulse=<from>,<to> shows one made-up particle held halfway along its route. Neither reads or
// writes anything.
function linkOptions() {
  if (HASH.hover && st.objects[HASH.hover] && !st.linkHover) {
    st.linkHover = true;
    st.hover = HASH.hover;
    relate();
  }
  if (HASH.pulse && !st.linkPulse) {
    const ends = HASH.pulse.split(",");
    const hit = core.eventLine(st.ix, ends, st.open);
    const path = hit && !hit.flash ? core.route(st.ix, st.open, hit.from, hit.to) : null;
    if (path && path.length > 1) {
      st.linkPulse = true;
      addPulse({ path: path, kind: "data", seg: 0, dist: 0, sprite: null, edge: -1, t: 0, held: 0.35 });
    }
  }
}

function pollEvents() {
  api.get("/api/runtime/events?after=" + (st.lastId === null ? -1 : st.lastId)).then(function (d) {
    if (!d || !d.connected) return;
    if (st.lastId !== null) {  // only real action-log rows light a line, and only new ones
      (d.events || []).forEach(function (ev) { lightEvent(ev); });
    }
    st.lastId = d.last_id;
  }, function () { /* the next poll tries again */ });
}

function addPulse(p) {
  st.pulses.push(p);
  kick(true);
}

function lightEvent(ev) {
  (ev.edge || []).concat([ev.node]).forEach(function (id) {
    if (id) st.lastEvent[id] = ev.ts;
  });
  const hit = core.eventLine(st.ix, ev.edge, st.open);
  if (!hit) return;
  const now = performance.now(), kind = core.eventKind(ev);
  if (hit.flash) {
    st.lastEvent[hit.flash] = ev.ts;
    const o = st.objects[hit.flash];
    if (o) o.flashUntil = now + MOTION.flashMs;
    kick(true);
    return;
  }
  st.lastEvent[hit.from] = st.lastEvent[hit.to] = ev.ts;
  const path = core.route(st.ix, st.open, hit.from, hit.to);
  if (!path || path.length < 2) return;
  if (MOTION.dot) {
    addPulse({ path: path, kind: kind, seg: 0, dist: 0, sprite: null, edge: -1, t: 0 });
  } else {  // reduced motion: no particle; the lines along its way glow for a moment
    st.flashes.push({ path: path, kind: kind, until: now + MOTION.flashMs });
  }
  kick(true);
}

// ---------------------------------------------------------------- nodes
function homeOf(id) {
  if (st.saved[id]) return new THREE.Vector3(st.saved[id][0], st.saved[id][1], st.saved[id][2]);
  const n = st.ix.byId[id];
  return new THREE.Vector3(n.home[0], n.home[1], n.home[2]);
}

function rebuild() {
  const want = core.visibleIds(st.ix, st.open);
  const keep = {};
  want.forEach(function (id) { keep[id] = true; });
  Object.keys(st.objects).forEach(function (id) {
    if (!keep[id]) { dropObject(st.objects[id]); delete st.objects[id]; }
  });
  want.forEach(function (id) {
    const n = st.ix.byId[id];
    let o = st.objects[id];
    if (!o) {
      o = makeObject(n);
      // a node that appears grows out of its group (or Jarvis), so the picture keeps its sense
      const parentObj = st.objects[n.parent];
      o.group3.position.copy(parentObj ? parentObj.group3.position : new THREE.Vector3());
      st.objects[id] = o;
    }
    o.node = n;
    o.target = homeOf(id);
    if (!MOTION.ease) o.group3.position.copy(o.target);
    styleObject(o);
  });
  st.visible = want;
  if (st.hover && !st.objects[st.hover]) st.hover = null;
  rebuildEdges();
  relate();
  if (!st.fitted || st.refit) fit();
  window.JarvisSphere.stats.nodes = want.length;
  kick(true);
}

// The camera backs off far enough to show every visible part (on the first picture and after a
// group opens or closes); a part CJ focused keeps the camera on it. The move is eased.
// How far back the camera must be to show every visible part (and room for its label) in this
// window, from the start view's direction.
function fitDistance() {
  const half = Math.tan(st.camera.fov * Math.PI / 360), aspect = Math.max(0.5, st.camera.aspect);
  // the share of the half-height and half-width not under the top bar, the rail or the legend
  const useY = Math.max(0.5, (st.h / 2 - 120) / (st.h / 2)), useX = Math.max(0.5, (st.w / 2 - 150) / (st.w / 2));
  let need = 0;
  st.visible.forEach(function (id) {
    const t = st.objects[id].target;
    need = Math.max(need, (Math.abs(t.y) + 1.2) / (half * useY) + t.z, (Math.abs(t.x) + 2.4) / (half * aspect * useX) + t.z);
  });
  return Math.max(26, Math.min(90, need));
}
function fit() {
  const to = { theta: st.goal.theta, phi: st.goal.phi, r: fitDistance(),
               target: (!st.focus || st.focus === st.ix.root) ? new THREE.Vector3() : st.goal.target.clone() };
  if (!st.fitted && st.restored) { st.fitted = true; st.refit = false; return; }  // the remembered view wins
  moveCamera(to, !st.fitted);
  st.fitted = true;
  st.refit = false;
}

function makeObject(n) {
  const g3 = new THREE.Group();
  const mat = new THREE.MeshStandardMaterial({ roughness: 0.48, metalness: 0.08 });
  const body = new THREE.Mesh(st.geo, mat);
  body.renderOrder = 2;
  const hit = new THREE.Mesh(st.hitGeo, new THREE.MeshBasicMaterial({ transparent: true, opacity: 0, depthWrite: false }));
  const sprite = function (map, order) {
    const s = new THREE.Sprite(new THREE.SpriteMaterial({ map: map, transparent: true, depthWrite: false }));
    s.renderOrder = order;
    return s;
  };
  const halo = sprite(st.tex.glow, 0), ring = sprite(st.tex.ring, 3), ring2 = sprite(st.tex.thin, 3), icon = sprite(iconTexture(iconKind(n)), 4);
  g3.add(halo); g3.add(body); g3.add(ring); g3.add(ring2); g3.add(icon); g3.add(hit);
  st.scene.add(g3);
  hit.userData.id = n.id;
  body.userData.id = n.id;
  const label = document.createElement("div");
  label.className = "s-label";
  const nameRow = document.createElement("span");
  nameRow.className = "s-name";
  const name = document.createElement("span");
  const sub = document.createElement("span");
  sub.className = "s-sub";
  nameRow.appendChild(name);
  label.appendChild(nameRow);
  label.appendChild(sub);
  let chevron = null, badge = null;
  if (n.group) {  // a group: the same design everywhere: outer ring, count badge, open/close chevron
    chevron = document.createElement("span");  // drawn by CSS: points down when closed, up when open
    chevron.className = "s-chev";
    nameRow.appendChild(chevron);
    badge = document.createElement("span");
    badge.className = "s-badge";
    labelLayer.appendChild(badge);
  }
  labelLayer.appendChild(label);
  return { group3: g3, body: body, halo: halo, ring: ring, ring2: ring2, icon: icon, hit: hit, label: label, name: name, sub: sub,
           chevron: chevron, badge: badge, node: n, target: new THREE.Vector3(), phase: Math.random() * Math.PI * 2,
           flashUntil: 0, uw: 0, uh: 0, lw: 0, lh: 0, dim: 1, base: new THREE.Color(), emis: new THREE.Color() };
}

function dropObject(o) {
  st.scene.remove(o.group3);
  ["body", "hit", "halo", "ring", "ring2", "icon"].forEach(function (k) { o[k].material.dispose(); });
  if (o.label.parentNode) o.label.parentNode.removeChild(o.label);
  if (o.badge && o.badge.parentNode) o.badge.parentNode.removeChild(o.badge);
}

// How each state looks. body: how much of the state colour the opaque body takes (the rest is the
// page colour, so idle and off bodies are dark with a bright rim); glow: the outer glow's strength.
const BODY = { running: 0.92, idle: 0.3, off: 0.22, paused: 0.8, failed: 0.9, unmounted: 0.12 };
const GLOW = { running: 0.85, idle: 0.22, off: 0.0, paused: 0.45, failed: 0.95, unmounted: 0.0 };
const RIM = { running: 1, idle: 0.95, off: 0.55, paused: 1, failed: 1, unmounted: 0.85 };
function styleObject(o) {
  const n = o.node, v = n.visual, c = st.colors;
  const size = n.kind === "root" ? SIZE.root : n.group ? SIZE.group : SIZE.node;
  o.size = size;
  o.body.scale.setScalar(size);
  o.hit.scale.setScalar(Math.max(size * 1.7, 0.7));
  const color = new THREE.Color(c[v] || c.off);
  o.stateColor = color;
  o.base.copy(st.bg).lerp(color, n.kind === "root" ? 0.95 : BODY[v]);
  o.emis.copy(color).multiplyScalar(v === "running" || v === "failed" || n.kind === "root" ? 0.28 : 0.06);
  o.body.material.color.copy(o.base);
  o.body.material.emissive.copy(o.emis);
  o.halo.material.color.copy(color);
  o.halo.material.blending = st.light ? THREE.NormalBlending : THREE.AdditiveBlending;
  o.baseHalo = n.kind === "root" ? 1.0 : GLOW[v];
  if (st.light) o.baseHalo *= 0.6;
  o.halo.material.opacity = o.baseHalo;
  o.halo.material.needsUpdate = true;
  o.halo.scale.setScalar(size * 1.0 * 2 / GLOW_RIM);  // the glow's inner edge sits on the rim
  o.breathes = (v === "running" || v === "failed" || n.kind === "root");
  const rimColor = n.group ? new THREE.Color(c[n.worst] || c.off) : color;
  o.ring.material.map = v === "unmounted" ? st.tex.dashed : st.tex.ring;
  o.ring.material.color.copy(rimColor);
  o.ring.material.opacity = RIM[v];
  o.ring.material.needsUpdate = true;
  o.ring.scale.setScalar(size * 1.04 * 2 / RING_AT);
  o.ring2.visible = !!n.group;
  o.ring2.material.color.copy(rimColor);
  o.ring2.material.opacity = 0.55;
  o.ring2.scale.setScalar(size * 1.42 * 2 / RING_AT);
  // the icon is dark on a bright body and light on a dark one
  const lum = 0.2126 * o.base.r + 0.7152 * o.base.g + 0.0722 * o.base.b;
  o.icon.material.color.set(lum > 0.45 ? (st.light ? "#ffffff" : c.bg) : c.text);
  o.icon.material.opacity = v === "off" || v === "unmounted" ? 0.55 : 0.9;
  o.icon.scale.setScalar(size * 1.0);
  o.name.textContent = n.label;
  o.sub.textContent = n.group ? core.countsText(n.counts) : "";
  if (o.badge) { o.badge.textContent = String(n.size || 0); o.badge.className = "s-badge sb-" + (n.worst || "off"); }
  if (o.chevron) o.chevron.className = "s-chev" + (st.open[n.id] ? " s-open" : "");
  o.label.className = "s-label ls-" + v + (n.group ? " s-group" : "") + (n.kind === "root" ? " s-root" : "");
  o.uw = 0;  // measured again on the next frame
}
function restyleAll() {
  st.scene.fog.color.copy(st.bg);
  st.guideMat.color.set(st.colors.guide);
  st.orbitMat.color.set(st.colors.running);
  styleMark();
  Object.keys(st.objects).forEach(function (id) { styleObject(st.objects[id]); });
}

// ---------------------------------------------------------------- edges: tapered, slightly curved ribbons
function rebuildEdges() {
  st.edgePairs = [];
  st.edgeAt = {};
  st.visible.forEach(function (id) {
    const n = st.ix.byId[id];
    const p = n.parent === null || n.parent === undefined ? null : core.visibleOf(st.ix, n.parent, st.open);
    if (p && p !== id && st.objects[p]) {
      st.edgeAt[p + "|" + id] = st.edgePairs.length;
      st.edgePairs.push([p, id]);
    }
  });
  (st.ix.extraEdges || []).forEach(function (pair) {
    const a = core.visibleOf(st.ix, pair[0], st.open), b = core.visibleOf(st.ix, pair[1], st.open);
    if (a && b && a !== b && st.objects[a] && st.objects[b] && st.edgeAt[a + "|" + b] === undefined) {
      st.edgeAt[a + "|" + b] = st.edgePairs.length;
      st.edgePairs.push([a,b]);
    }
  });
  const E = st.edgePairs.length, per = (SEG + 1) * 2;
  const geo = new THREE.BufferGeometry();
  geo.setAttribute("position", new THREE.BufferAttribute(new Float32Array(E * per * 3), 3));
  geo.setAttribute("color", new THREE.BufferAttribute(new Float32Array(E * per * 4), 4));
  const idx = [];
  for (let e = 0; e < E; e++) {
    for (let i = 0; i < SEG; i++) {
      const k = e * per + i * 2;
      idx.push(k, k + 1, k + 2, k + 1, k + 3, k + 2);
    }
  }
  geo.setIndex(idx);
  st.edgeMesh.geometry.dispose();
  st.edgeMesh.geometry = geo;
}
function v3(o) { return [o.group3.position.x, o.group3.position.y, o.group3.position.z]; }
// The one curve of edge e (a = parent, b = child), as drawn.
function curveOf(e) {
  const pr = st.edgePairs[e], a = v3(st.objects[pr[0]]), b = v3(st.objects[pr[1]]);
  return { a: a, b: b, c: core.control(a, b) };
}
// Where on edge e particles and flashes light it now: [{t, k (0-1), color}].
function edgeLights(now) {
  const out = {};
  st.pulses.forEach(function (p) {
    if (p.edge >= 0) (out[p.edge] = out[p.edge] || []).push({ t: p.t, k: 1, color: st.colors[p.kind] });
  });
  st.flashes.forEach(function (f) {
    const k = Math.max(0, Math.min(1, (f.until - now) / MOTION.flashMs));
    for (let i = 0; i + 1 < f.path.length; i++) {
      const e = edgeIndex(f.path[i], f.path[i + 1]);
      if (e) (out[e.i] = out[e.i] || []).push({ t: -1, k: k, color: st.colors[f.kind] });
    }
  });
  return out;
}
function edgeIndex(from, to) {
  if (st.edgeAt[from + "|" + to] !== undefined) return { i: st.edgeAt[from + "|" + to], reversed: false };
  if (st.edgeAt[to + "|" + from] !== undefined) return { i: st.edgeAt[to + "|" + from], reversed: true };
  return null;
}
const _p = new THREE.Vector3(), _t = new THREE.Vector3(), _v = new THREE.Vector3(), _s = new THREE.Vector3();
const _c = new THREE.Color();
function writeEdges(now) {
  const geo = st.edgeMesh.geometry, pos = geo.getAttribute("position"), col = geo.getAttribute("color");
  if (!pos || !st.edgePairs) return;
  const lights = edgeLights(now), base = new THREE.Color(st.colors.line), camPosV = st.camera.position;
  const W0 = 0.085, W1 = 0.03;  // half-widths at the parent end and the child end (tapered)
  st.edgePairs.forEach(function (pr, e) {
    const cu = curveOf(e), oa = st.objects[pr[0]], ob = st.objects[pr[1]];
    const touches = st.related ? (st.related.edge[e] ? 1 : 0) : -1;
    const dim = touches === -1 ? 1 : touches ? 1.9 : 0.25;
    const glows = lights[e] || [];
    for (let i = 0; i <= SEG; i++) {
      const t = i / SEG, P = core.bezier(cu.a, cu.c, cu.b, t), u = 1 - t;
      let near = 0;
      glows.forEach(function (g) { near = Math.max(near, g.t < 0 ? g.k : Math.exp(-Math.pow((t - g.t) / 0.12, 2)) * g.k); });
      _p.set(P[0], P[1], P[2]);
      _t.set(2 * u * (cu.c[0] - cu.a[0]) + 2 * t * (cu.b[0] - cu.c[0]), 2 * u * (cu.c[1] - cu.a[1]) + 2 * t * (cu.b[1] - cu.c[1]),
             2 * u * (cu.c[2] - cu.a[2]) + 2 * t * (cu.b[2] - cu.c[2])).normalize();
      _v.copy(camPosV).sub(_p);
      const dist = _v.length();
      _s.crossVectors(_t, _v.normalize()).normalize().multiplyScalar((W0 + (W1 - W0) * t) * (1 + 1.4 * near));
      const k = (e * (SEG + 1) + i) * 2;
      pos.setXYZ(k, _p.x + _s.x, _p.y + _s.y, _p.z + _s.z);
      pos.setXYZ(k + 1, _p.x - _s.x, _p.y - _s.y, _p.z - _s.z);
      // depth: further lines fade; the ends fade into the rims
      const fade = Math.max(0.3, Math.min(1, 1 - (dist - st.cam.r) / (st.cam.r * 0.9)));
      const ends = Math.min(1, Math.min(t, 1 - t) * 9 + 0.15);
      let a = (st.light ? 0.5 : 0.36) * fade * ends * dim * (touches === 1 ? 1 : Math.min(oa.dim, ob.dim));
      _c.copy(base);
      glows.forEach(function (g) {
        const k = g.t < 0 ? g.k : Math.exp(-Math.pow((t - g.t) / 0.12, 2)) * g.k;
        if (k > 0.01) { _c.lerp(new THREE.Color(g.color), Math.min(1, k)); a = Math.max(a, Math.min(1, 0.3 + k * 0.9)); }
      });
      if (touches === 1) _c.lerp(new THREE.Color(st.colors.running), 0.5);
      col.setXYZW(k, _c.r, _c.g, _c.b, a);
      col.setXYZW(k + 1, _c.r, _c.g, _c.b, a);
    }
  });
  pos.needsUpdate = true;
  col.needsUpdate = true;
}

// ---------------------------------------------------------------- particles: the exact edge path, rim to rim, steady on screen
function project(P) {
  _p.set(P[0], P[1], P[2]).project(st.camera);
  return { x: (_p.x + 1) / 2 * st.w, y: (1 - _p.y) / 2 * st.h, z: _p.z };
}
// The screen points of one hop (edge e) from its leaving rim to its arriving rim, in travel order.
function hop(e, reversed) {
  const cu = curveOf(e), pr = st.edgePairs[e];
  const ra = st.objects[pr[0]].size * 1.1, rb = st.objects[pr[1]].size * 1.1;
  const rr = core.rimRange(cu.a, cu.c, cu.b, ra, rb), ts = [], pts = [];
  for (let i = 0; i <= 40; i++) {
    const f = i / 40, t = reversed ? rr[1] + (rr[0] - rr[1]) * f : rr[0] + (rr[1] - rr[0]) * f;
    ts.push(t);
    pts.push(project(core.bezier(cu.a, cu.c, cu.b, t)));
  }
  return { cu: cu, ts: ts, pts: pts, acc: core.arcTable(pts) };
}
// Move one particle on by dt ms. Returns false once it has arrived.
function routeLength(path) {
  let total = 0;
  for (let i = 0; i + 1 < path.length; i++) {
    const ei = edgeIndex(path[i], path[i + 1]);
    if (ei) { const h = hop(ei.i, ei.reversed); total += h.acc[h.acc.length - 1]; }
  }
  return total;
}
function advance(p, dt) {
  if (p.held) { p.seg = 0; p.dist = routeLength(p.path) * p.held; } else p.dist += MOTION.speedPx * dt / 1000;
  while (p.seg < p.path.length - 1) {
    const ei = edgeIndex(p.path[p.seg], p.path[p.seg + 1]);
    if (!ei) return false;
    const h = hop(ei.i, ei.reversed), total = h.acc[h.acc.length - 1];
    if (p.dist <= total) {
      const at = core.atLength(h.acc, p.dist), i = Math.floor(at), f = at - i;
      const t = h.ts[Math.min(i, 40)] + (h.ts[Math.min(i + 1, 40)] - h.ts[Math.min(i, 40)]) * f;
      p.edge = ei.i;
      p.t = t;
      p.world = core.bezier(h.cu.a, h.cu.c, h.cu.b, t);
      return true;
    }
    p.dist -= total;
    p.seg += 1;
  }
  return false;
}
function stepPulses(dt) {
  let moving = false;
  st.pulses = st.pulses.filter(function (p) {
    if (!advance(p, dt)) {
      if (p.sprite) { st.scene.remove(p.sprite); p.sprite.material.dispose(); }
      return false;
    }
    if (!p.sprite) {
      p.sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: st.tex.spark, color: st.colors[p.kind], transparent: true,
                                                             depthWrite: false, blending: st.light ? THREE.NormalBlending : THREE.AdditiveBlending }));
      p.sprite.renderOrder = 5;
      st.scene.add(p.sprite);
    }
    p.sprite.position.set(p.world[0], p.world[1], p.world[2]);
    p.sprite.scale.setScalar(1.25 * (st.cam.r / 34) ** 0.6);
    if (!p.held) moving = true;  // a held still (a #pulse= link) costs no frames
    return true;
  });
  return moving;
}

// ---------------------------------------------------------------- hover focus: what is related stays bright
function relate() {
  const id = st.hover;
  if (!id || !st.ix || !st.objects[id]) { st.related = null; return; }
  const nodes = {}, edge = {};
  nodes[id] = true;
  (st.edgePairs || []).forEach(function (pr, e) {
    if (pr[0] === id || pr[1] === id) { edge[e] = true; nodes[pr[0]] = nodes[pr[1]] = true; }
  });
  st.related = { nodes: nodes, edge: edge };
}

// ---------------------------------------------------------------- camera, pointer and keys
function camPos(c) {
  return new THREE.Vector3(c.target.x + c.r * Math.sin(c.phi) * Math.sin(c.theta), c.target.y + c.r * Math.cos(c.phi),
                           c.target.z + c.r * Math.sin(c.phi) * Math.cos(c.theta));
}
function ease(u) { return u < 0.5 ? 4 * u * u * u : 1 - Math.pow(-2 * u + 2, 3) / 2; }
// An eased camera move (focus, open or close a group, recenter); instant with reduced motion.
function moveCamera(to, instant) {
  st.goal.theta = to.theta; st.goal.phi = to.phi; st.goal.r = to.r; st.goal.target.copy(to.target);
  if (instant || !MOTION.tweenMs) {
    st.tween = null;
    st.cam.theta = to.theta; st.cam.phi = to.phi; st.cam.r = to.r; st.cam.target.copy(to.target);
  } else {
    st.tween = { from: { theta: st.cam.theta, phi: st.cam.phi, r: st.cam.r, target: st.cam.target.clone() }, t0: performance.now() };
  }
  saveView();
  kick(true);
}
function focusOn(id, instant) {
  const o = st.objects[id];
  if (!o) return;
  st.focus = id;
  moveCamera({ theta: st.goal.theta, phi: st.goal.phi, r: id === st.ix.root ? 34 : Math.max(11, Math.min(st.goal.r, 18)),
               target: o.target.clone() }, instant);
}
// The command palette's "Show": open every closed group above the part, then fly to it.
function show(id) {
  if (!st.ix || !st.ix.byId[id]) return;
  let cur = st.ix.byId[id].parent, changed = false, guard = 0;
  while (cur && cur !== st.ix.root && guard++ < 64) {
    if (st.ix.byId[cur] && st.ix.byId[cur].group && !st.open[cur]) {
      st.open[cur] = true;
      changed = true;
      api.post("/api/sphere/layout", { group: cur, open: true });
    }
    cur = st.ix.byId[cur] ? st.ix.byId[cur].parent : null;
  }
  if (changed) rebuild();
  focusOn(id);
}
function recenter() {
  st.focus = null;
  moveCamera({ theta: START.theta, phi: START.phi, r: fitDistance(), target: new THREE.Vector3() });
}
let saveTimer = null;
function saveView() {
  clearTimeout(saveTimer);
  saveTimer = setTimeout(function () {
    const g = st.goal, v = core.cleanView({ theta: g.theta, phi: g.phi, r: g.r, tx: g.target.x, ty: g.target.y, tz: g.target.z });
    if (v && window.JarvisStore) window.JarvisStore(VIEW_KEY, JSON.stringify(v));
  }, 500);
}
function restoreView() {
  if (HASH.node || HASH.selftest) return;  // a link that names a view starts from it
  let v = null;
  try { v = core.cleanView(JSON.parse((window.JarvisStore && window.JarvisStore(VIEW_KEY)) || "null")); } catch (e) { v = null; }
  if (!v) return;
  ["cam", "goal"].forEach(function (k) {
    st[k].theta = v.theta; st[k].phi = v.phi; st[k].r = v.r; st[k].target.set(v.tx, v.ty, v.tz);
  });
  st.restored = true;
}

function pick(ev) {
  const r = renderer.domElement.getBoundingClientRect();
  const p = new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1, -((ev.clientY - r.top) / r.height) * 2 + 1);
  st.raycaster.setFromCamera(p, st.camera);
  const hits = st.raycaster.intersectObjects(Object.keys(st.objects).map(function (k) { return st.objects[k].hit; }), false);
  return hits.length ? hits[0].object.userData.id : null;
}

function turn(dTheta, dPhi) {
  st.tween = null;
  st.goal.theta += dTheta;
  st.goal.phi = Math.max(0.2, Math.min(Math.PI - 0.2, st.goal.phi + dPhi));
  if (!MOTION.ease) { st.cam.theta = st.goal.theta; st.cam.phi = st.goal.phi; }
  saveView();
  kick(true);
}
function zoom(f) {
  st.tween = null;
  st.goal.r = Math.max(6, Math.min(90, st.goal.r * f));
  if (!MOTION.ease) st.cam.r = st.goal.r;
  saveView();
  kick(true);
}

function bindPointer() {
  const cv = renderer.domElement;
  let down = null;
  cv.addEventListener("pointerdown", function (ev) {
    cv.setPointerCapture(ev.pointerId);
    const id = pick(ev);
    down = { x: ev.clientX, y: ev.clientY, theta: st.goal.theta, phi: st.goal.phi, id: id, moved: false };
    if (st.editing && id && id !== st.ix.root) {
      const o = st.objects[id];
      const normal = new THREE.Vector3();
      st.camera.getWorldDirection(normal);
      st.drag = { id: id, plane: new THREE.Plane().setFromNormalAndCoplanarPoint(normal, o.group3.position.clone()) };
    }
    kick(true);
  });
  cv.addEventListener("pointermove", function (ev) {
    if (down) {
      const dx = ev.clientX - down.x, dy = ev.clientY - down.y;
      if (Math.abs(dx) + Math.abs(dy) > 4) down.moved = true;
      if (st.drag) {
        const r = cv.getBoundingClientRect();
        st.raycaster.setFromCamera(new THREE.Vector2(((ev.clientX - r.left) / r.width) * 2 - 1,
                                                     -((ev.clientY - r.top) / r.height) * 2 + 1), st.camera);
        const at = new THREE.Vector3();
        if (st.raycaster.ray.intersectPlane(st.drag.plane, at)) {
          const o = st.objects[st.drag.id];
          o.group3.position.copy(at);
          o.target.copy(at);
          kick(true);
        }
      } else if (down.moved) {
        st.tween = null;
        st.goal.theta = down.theta - dx * 0.006;
        st.goal.phi = Math.max(0.2, Math.min(Math.PI - 0.2, down.phi - dy * 0.006));
        if (!MOTION.ease) { st.cam.theta = st.goal.theta; st.cam.phi = st.goal.phi; }
        saveView();
        kick(true);
      }
      return;
    }
    const id = pick(ev);
    if (st.kfocus && id !== st.kfocus) st.kfocus = null;  // the pointer takes over from the keyboard focus
    if (id !== st.hover) { st.hover = id; relate(); showTip(id, ev); kick(true); }
    else if (id) showTip(id, ev);
    cv.style.cursor = id ? (st.editing && id !== st.ix.root ? "grab" : "pointer") : "default";
  });
  cv.addEventListener("pointerup", function () {
    const d = down;
    down = null;
    if (st.drag) {
      const id = st.drag.id, o = st.objects[id];
      st.drag = null;
      if (d && d.moved) { dropAt(id, o); return; }
    }
    if (d && !d.moved && d.id) {
      const n = st.ix.byId[d.id];
      if (n.group && !st.editing) toggleGroup(d.id);
      focusOn(d.id);
    }
  });
  cv.addEventListener("dblclick", function (ev) {
    const id = pick(ev);
    if (id && window.JarvisOverlay) window.JarvisOverlay.open(id);
    else if (!id) recenter();  // double-click on empty space: back to the start view
  });
  cv.addEventListener("pointerleave", function () { st.hover = null; relate(); showTip(null); kick(true); });
  cv.addEventListener("wheel", function (ev) {
    ev.preventDefault();
    zoom(ev.deltaY > 0 ? 1.1 : 0.9);
  }, { passive: false });
}

// Keys while the 3D view has focus: arrows turn it, + and - zoom, R or Home recenters.
// A109C (P34-05): Tab and Shift+Tab move a keyboard focus from part to part, in the order the network
// lists them; past the last (or before the first) part, Tab leaves the 3D view as usual. The focused
// part gets a visible ring, its own label (always shown, like a hover) and the tooltip, and its name
// is said to a screen reader. Enter opens or closes a group, or opens a part's details; Escape lets go.
function tipWords(id) {
  const n = st.ix.byId[id];
  return n.label + ", " + (n.group ? core.countsText(n.counts) : core.WORD[n.visual]);
}
function setKFocus(id) {
  st.kfocus = id && st.objects[id] ? id : null;
  st.hover = st.kfocus;
  relate();
  if (st.live) st.live.textContent = st.kfocus ? tipWords(st.kfocus) : "";
  const sp = st.kfocus && st.objects[st.kfocus].screen;
  showTip(st.kfocus, sp ? { clientX: sp.x, clientY: sp.y } : null);
  kick(true);
}
function bindKeys() {
  renderer.domElement.addEventListener("blur", function () { if (st.kfocus) setKFocus(null); });
  renderer.domElement.addEventListener("keydown", function (ev) {
    const k = ev.key;
    if (k === "Tab" && !ev.altKey && !ev.ctrlKey && !ev.metaKey) {
      const list = st.visible || [], i = list.indexOf(st.kfocus), next = i + (ev.shiftKey ? -1 : 1);
      if (i === -1 && ev.shiftKey) return;  // Shift+Tab from the view itself: leave as usual
      if (next < 0 || next >= list.length) { setKFocus(null); return; }  // past the ends: leave the view
      setKFocus(list[next]);
      ev.preventDefault();
      return;
    }
    if (k === "Enter" && st.kfocus) {
      if (st.ix.byId[st.kfocus].group && !st.editing) toggleGroup(st.kfocus);
      else if (window.JarvisOverlay) window.JarvisOverlay.open(st.kfocus);
      ev.preventDefault();
      return;
    }
    if (k === "Escape" && st.kfocus) { setKFocus(null); ev.preventDefault(); return; }
    if (k === "ArrowLeft") turn(-0.12, 0);
    else if (k === "ArrowRight") turn(0.12, 0);
    else if (k === "ArrowUp") turn(0, -0.08);
    else if (k === "ArrowDown") turn(0, 0.08);
    else if (k === "+" || k === "=") zoom(0.9);
    else if (k === "-" || k === "_") zoom(1.1);
    else if (k === "r" || k === "R" || k === "Home") recenter();
    else return;
    ev.preventDefault();
  });
}

function dropAt(id, o) {
  const at = [core.snap(o.group3.position.x), core.snap(o.group3.position.y), core.snap(o.group3.position.z)];
  o.target.set(at[0], at[1], at[2]);
  o.group3.position.copy(o.target);
  st.saved[id] = at;
  kick(true);
  api.post("/api/sphere/layout", { node: id, x: at[0], y: at[1], z: at[2] }).then(function (r) {
    if (!r.ok && window.UI) window.UI.toast((r.data && r.data.error) || "The new place wasn't saved.", true);
  });
}

function toggleGroup(id) {
  const open = !st.open[id];
  if (open) st.open[id] = true; else delete st.open[id];
  st.refit = true;
  rebuild();
  api.post("/api/sphere/layout", { group: id, open: open });
}

function setEditing(on) {
  st.editing = !!on;
  const b = document.getElementById("sphere-edit"), r = document.getElementById("sphere-reset");
  if (b) { b.setAttribute("aria-pressed", st.editing ? "true" : "false"); b.textContent = st.editing ? "Done" : "Edit layout"; }
  if (r) r.hidden = !st.editing;
  stage.classList.toggle("s-editing", st.editing);
  note(st.editing ? EDIT_NOTE : "");
}

function resetLayout() {
  const go = function () {
    api.post("/api/sphere/layout", { reset: true }).then(function (r) {
      if (r.ok) { st.saved = {}; rebuild(); }
      if (window.UI) window.UI.toast(r.ok ? "Every part is back in its own place." : ((r.data && r.data.error) || "Not reset."), !r.ok);
    });
  };
  if (window.UI) window.UI.confirm({ title: "Reset the layout?", text: "Every part you moved goes back to its own place.",
                                     ok: "Reset layout", danger: true }).then(function (yes) { if (yes) go(); });
  else go();
}

function clock(ts) {
  if (!ts) return "none seen yet";
  const d = new Date(ts);
  return isNaN(d.getTime()) ? String(ts) : d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
}
function showTip(id, ev) {
  const tip = document.getElementById("sphere-tip");
  if (!tip) return;
  if (!id) { tip.hidden = true; return; }
  const n = st.ix.byId[id];
  tip.textContent = "";
  const head = document.createElement("strong");
  head.textContent = n.label;
  const state = document.createElement("span");
  state.className = "tip-state ts-" + n.visual;
  state.textContent = n.group ? core.countsText(n.counts) : core.WORD[n.visual];
  const when = document.createElement("span");
  when.className = "tip-when";
  when.textContent = "Last event: " + clock(st.lastEvent[id]);
  const how = document.createElement("span");
  how.className = "tip-how";
  how.textContent = n.group ? (st.open[id] ? "Click to close" : "Click to open") : "Double-click for details";
  [head, state, when, how].forEach(function (x) { tip.appendChild(x); });
  tip.hidden = false;
  if (ev) {
    const r = stage.getBoundingClientRect();
    tip.style.transform = "translate(" + Math.round(ev.clientX - r.left + 16) + "px," + Math.round(ev.clientY - r.top + 16) + "px)";
  }
}

// ---------------------------------------------------------------- the frame loop and its budget
// kick(true): CJ did something or something changed: full speed for core.IDLE_MS. kick(false): just
// make sure a frame comes (it may be a slow one).
function kick(active) {
  if (!renderer) return;
  if (active) {
    st.activeUntil = performance.now() + core.IDLE_MS;
    if (st.lowTimer) { clearTimeout(st.lowTimer); st.lowTimer = null; st.scheduled = false; }  // resume at once
  }
  schedule();
}
function schedule() {
  if (st.scheduled) return;
  if (document.hidden) { setMode("paused"); return; }  // a hidden or minimised window draws nothing
  st.scheduled = true;
  const timed = HASH.selftest === "1";
  if (st.mode === "low" && performance.now() >= st.activeUntil) {
    st.lowTimer = setTimeout(function () {
      st.lowTimer = null;
      if (timed) nextTimed(frame); else window.requestAnimationFrame(frame);
    }, 1000 / core.LOW_FPS);
  } else if (timed) {
    nextTimed(frame);
  } else {
    window.requestAnimationFrame(frame);
  }
}
// A109C (P34-02): under the test's headless virtual time, requestAnimationFrame barely ticks (3 frames
// in 9 s were seen), so how far the picture had moved at a fixed time varied run to run. The self-test
// page (#selftest=1 only) drives the same frame() from a 16 ms timer, which virtual time does advance.
function nextTimed(fn) { setTimeout(function () { fn(performance.now()); }, 16); }
function setMode(m) {
  st.mode = m;
  if (window.JarvisSphere && window.JarvisSphere.stats) {
    window.JarvisSphere.stats.mode = m;
    window.JarvisSphere.stats.paused = m === "paused" || m === "still";
  }
}

function frame(ts) {
  st.scheduled = false;
  if (document.hidden) { setMode("paused"); st.lastFrame = 0; return; }
  const t0 = performance.now(), dt = st.lastFrame ? Math.min(100, t0 - st.lastFrame) : 16;
  st.lastFrame = t0;
  let moving = false;
  // the camera: an eased move (tween), else it follows CJ's drag and wheel smoothly
  if (st.tween) {
    const u = Math.min(1, (t0 - st.tween.t0) / MOTION.tweenMs), e = ease(u), f = st.tween.from;
    st.cam.theta = f.theta + (st.goal.theta - f.theta) * e;
    st.cam.phi = f.phi + (st.goal.phi - f.phi) * e;
    st.cam.r = f.r + (st.goal.r - f.r) * e;
    st.cam.target.lerpVectors(f.target, st.goal.target, e);
    moving = true;
    if (u >= 1) st.tween = null;
  } else {
    ["theta", "phi", "r"].forEach(function (k) {
      const d = st.goal[k] - st.cam[k];
      if (Math.abs(d) > 1e-3) { st.cam[k] += MOTION.ease ? d * 0.2 : d; moving = true; } else st.cam[k] = st.goal[k];
    });
    if (st.cam.target.distanceTo(st.goal.target) > 1e-3) { st.cam.target.lerp(st.goal.target, MOTION.ease ? 0.2 : 1); moving = true; }
    else st.cam.target.copy(st.goal.target);  // A109C: arrive exactly, so a settled picture is the same every time
  }
  st.camera.position.copy(camPos(st.cam));
  st.camera.lookAt(st.cam.target);
  st.scene.fog.near = st.cam.r * 0.75;
  st.scene.fog.far = st.cam.r * 2.4;
  // nodes ease to their places; running and failed ones breathe (the glow only); hover dims the rest
  let breathing = false;
  Object.keys(st.objects).forEach(function (id) {
    const o = st.objects[id];
    if (!st.drag || st.drag.id !== id) {
      const d = o.group3.position.distanceTo(o.target);
      if (d > 1e-3) { o.group3.position.lerp(o.target, MOTION.ease ? 0.16 : 1); moving = true; }
      else if (d > 0) o.group3.position.copy(o.target);  // A109C: arrive exactly (a steady settled picture)
    }
    const want = st.related ? (st.related.nodes[id] ? 1 : 0.28) : 1;
    if (Math.abs(o.dim - want) > 0.01) { o.dim += (want - o.dim) * (MOTION.ease ? 0.25 : 1); moving = true; } else o.dim = want;
    let k = 1;
    if (MOTION.breathe && o.breathes) {
      breathing = true;
      k = 1 + 0.12 * Math.sin(ts / (o.node.visual === "failed" ? 380 : 1100) + o.phase);
    }
    const flash = o.flashUntil > t0 ? 1 : 0;
    if (flash) moving = true;
    o.body.material.color.copy(o.base).lerp(st.bg, (1 - o.dim) * 0.7);
    o.ring.material.opacity = RIM[o.node.visual] * (0.3 + 0.7 * o.dim);
    o.halo.material.opacity = Math.min(1, (o.baseHalo * (MOTION.breathe ? k : 1) + flash * 0.6) * o.dim);
    o.halo.scale.setScalar(o.size * 2 / GLOW_RIM);
    // the icon sits just in front of the body, facing the camera
    // (far enough out that the flat sprite is never cut by the round body when the node is off-centre)
    o.icon.position.copy(st.camera.position).sub(o.group3.position).normalize().multiplyScalar(o.size * 1.3);
  });
  if (stepPulses(dt)) moving = true;
  st.flashes = st.flashes.filter(function (f) { return f.until > t0; });
  if (st.flashes.length) moving = true;
  writeEdges(t0);
  // v1.1.28 (D137): the D turns slowly, only on frames drawn anyway (it never keeps the loop running by itself)
  if (st.mark && st.mark.visible) st.mark.rotation.y = MOTION.breathe ? 0.34 * Math.sin(t0 / 7000) : 0;
  renderer.render(st.scene, st.camera);
  placeAllLabels();
  const tipId = st.kfocus || (HASH.hover && st.hover === HASH.hover ? st.hover : null);
  if (tipId && st.objects[tipId]) {
    const sp = st.objects[tipId].screen;
    if (sp) showTip(tipId, { clientX: sp.x, clientY: sp.y });
  }
  // frame time, for the Health tab and the 80-node check
  st.frames.push(performance.now() - t0);
  window.JarvisSphere.stats.frames += 1;  // v1.1.28: frames drawn (the centerpiece measurement)
  if (st.frames.length >= 30) {
    const ms = st.frames.reduce(function (a, b) { return a + b; }, 0) / st.frames.length;
    window.JarvisSphere.stats.frameMs = Math.round(ms * 100) / 100;
    window.JarvisSphere.stats.triangles = renderer.info.render.triangles;  // v1.1.28: the cost of the last frame
    window.JarvisSphere.stats.calls = renderer.info.render.calls;
    if (st.lastTs) window.JarvisSphere.stats.fps = Math.round(30000 / (ts - st.lastTs));
    st.lastTs = ts;
    st.frames = [];
  }
  const again = moving || st.drag || (breathing && !document.hidden);
  const mode = core.frameMode({ hidden: document.hidden, moving: !!(moving || st.drag), now: t0, activeUntil: st.activeUntil,
                                breathing: breathing });
  setMode(mode);
  // A109C (P34-02): settled = nothing moved for SETTLE_FRAMES frames in a row, or the loop is stopping
  // with nothing moving. <html data-sphere-settled="1"> says so; the self-test runs on that frame.
  st.calm = moving || st.drag ? 0 : st.calm + 1;
  const settled = st.calm >= SETTLE_FRAMES || (st.calm > 0 && mode !== "smooth" && mode !== "low");
  if (settled !== st.settled) {
    st.settled = settled;
    document.documentElement.setAttribute("data-sphere-settled", settled ? "1" : "0");
    window.JarvisSphere.stats.settled = settled;
  }
  if (settled && st.selfTestWanted) {
    st.selfTestWanted = false;
    const out = document.createElement("pre");
    out.id = "sphere-selftest";
    out.hidden = true;
    out.textContent = JSON.stringify(selfTest());
    document.body.appendChild(out);
  }
  if (mode === "smooth" || mode === "low") schedule(); else { st.lastTs = 0; st.lastFrame = 0; }
}

// ---------------------------------------------------------------- labels: below the node, never on a node or another label
function placeAllLabels() {
  const items = [], discs = [], fov = st.camera.fov * Math.PI / 180;
  const scale = Math.max(1, Math.min(1.3, Math.pow(34 / st.cam.r, 0.35)));
  Object.keys(st.objects).forEach(function (id) {
    const o = st.objects[id], sp = project(v3(o));
    const dist = st.camera.position.distanceTo(o.group3.position);
    const ppu = st.h / (2 * dist * Math.tan(fov / 2));
    const r = o.size * (o.node.group ? 1.5 : 1.14) * ppu;
    o.screen = { x: sp.x, y: sp.y, r: r, behind: sp.z > 1, dist: dist };
    if (o.screen.behind) return;
    discs.push({ id: id, x: sp.x, y: sp.y, r: r });
    if (o.badge) {
      o.badgeAt = { x: sp.x + r * 0.72, y: sp.y - r * 0.72 };
      discs.push({ id: id + "#badge", x: o.badgeAt.x, y: o.badgeAt.y, r: 10 });
    }
    if (!o.uw) { o.uw = o.label.offsetWidth || 80; o.uh = o.label.offsetHeight || 20; }  // once per text change
    o.lscale = scale;
    o.lw = o.uw * scale;
    o.lh = o.uh * scale;
    items.push({ id: id, x: sp.x, y: sp.y, r: r, w: o.lw, h: o.lh, priority: core.priority(o.node, st.hover, st.focus) });
  });
  const placed = core.placeLabelsAvoid(items, discs, { pad: 3, gap: 6, view: { w: st.w, h: Math.max(100, st.h - 90) } });
  st.placed = placed;
  st.boxes = [];
  st.discs = discs;
  Object.keys(st.objects).forEach(function (id) {
    const o = st.objects[id], at = placed[id];
    const fade = o.screen && !o.screen.behind ? Math.max(0.45, Math.min(1, 1 - (o.screen.dist - st.cam.r) / (st.cam.r * 0.9))) : 0;
    if (o.badge) {
      o.badge.style.visibility = o.screen && !o.screen.behind ? "visible" : "hidden";
      if (o.badgeAt) o.badge.style.transform = "translate(" + Math.round(o.badgeAt.x - 9) + "px," + Math.round(o.badgeAt.y - 9) + "px)";
      o.badge.style.opacity = String(fade * (0.35 + 0.65 * o.dim));
    }
    if (!at) { o.label.style.visibility = "hidden"; return; }
    o.label.style.visibility = "visible";
    o.label.style.opacity = String(fade * (0.3 + 0.7 * o.dim));
    o.label.style.transform = "translate(" + Math.round(at.x - o.lw / 2) + "px," + Math.round(at.y - o.lh / 2) + "px) scale(" + o.lscale + ")";
    st.boxes.push({ id: id, l: at.x - o.lw / 2, r: at.x + o.lw / 2, t: at.y - o.lh / 2, b: at.y + o.lh / 2 });
  });
  if (st.kfocus && !st.objects[st.kfocus]) st.kfocus = null;
  const kf = st.kfocus && st.objects[st.kfocus];
  if (st.ring) {
    const on = !!(kf && kf.screen && !kf.screen.behind);
    st.ring.hidden = !on;
    if (on) {
      const d = Math.round(kf.screen.r * 2 + 12);
      st.ring.style.width = st.ring.style.height = d + "px";
      st.ring.style.transform = "translate(" + Math.round(kf.screen.x - d / 2) + "px," + Math.round(kf.screen.y - d / 2) + "px)";
    }
  }
}

// ---------------------------------------------------------------- A109 self-test (used by 40_TESTS through #selftest=1)
// Labels: the boxes really placed this frame, checked against each other and every node's disc.
// Particles: one made-up particle walks the longest drawn route; every sampled position must lie on
// the curve of the edge it is on (the same function the line is drawn with), and it must arrive.
// A109C: it runs on the first settled frame (P34-02) and names every label shown and hidden, and which
// of Jarvis and the groups (which must always show, P34-01) took a fallback spot (their tier). The
// particle is ALSO checked against the line's real geometry, independently of the curve function:
// it must lie inside the drawn ribbon (the vertex buffer the GPU draws), and that ribbon's centre
// line must run from node centre to node centre along an independently computed curve.
// #reveal=1: every hidden label must show, with the tooltip, when its part is hovered (P34-05).
// #keys=1: Tab walks every part with the focus ring, label and tooltip; past the end Tab leaves.
function isMust(id) {
  const n = st.ix.byId[String(id).split("#")[0]];
  return !!n && (n.kind === "root" || !!n.group);
}
function nameOf(id) { return st.ix.byId[id].label; }
function lerp3(a, b, t) { return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t]; }
function ribbonOf(e) {  // the drawn ribbon of edge e, read back from the vertex buffer: [[sideA, sideB], ...]
  const pos = st.edgeMesh.geometry.getAttribute("position"), out = [];
  for (let i = 0; i <= SEG; i++) {
    const k = (e * (SEG + 1) + i) * 2;
    out.push([[pos.getX(k), pos.getY(k), pos.getZ(k)], [pos.getX(k + 1), pos.getY(k + 1), pos.getZ(k + 1)]]);
  }
  return out;
}
function inTriangle(p, a, b, c) {
  const s = function (u, v, w) { return (u.x - w.x) * (v.y - w.y) - (v.x - w.x) * (u.y - w.y); };
  const d1 = s(p, a, b), d2 = s(p, b, c), d3 = s(p, c, a);
  return !((d1 < 0 || d2 < 0 || d3 < 0) && (d1 > 0 || d2 > 0 || d3 > 0));
}
function segDist(p, a, b) {
  const dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy;
  const t = L ? Math.max(0, Math.min(1, ((p.x - a.x) * dx + (p.y - a.y) * dy) / L)) : 0;
  return Math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy);
}
function offRibbonPx(rib, pt) {  // 0 inside the drawn ribbon on screen, else the distance to it
  let best = Infinity;
  for (let i = 0; i + 1 < rib.length; i++) {
    const a = project(rib[i][0]), b = project(rib[i][1]), c = project(rib[i + 1][1]), d = project(rib[i + 1][0]);
    if (inTriangle(pt, a, b, c) || inTriangle(pt, a, c, d)) return 0;
    best = Math.min(best, segDist(pt, a, b), segDist(pt, b, c), segDist(pt, c, d), segDist(pt, d, a));
  }
  return best;
}
function centreLineError(e) {  // world units between the ribbon's centre line and an independent curve
  const rib = ribbonOf(e), pr = st.edgePairs[e], a = v3(st.objects[pr[0]]), b = v3(st.objects[pr[1]]);
  const c = core.control(a, b);
  let worst = 0;
  rib.forEach(function (sides, i) {
    const t = i / SEG, m = lerp3(sides[0], sides[1], 0.5), q = lerp3(lerp3(a, c, t), lerp3(c, b, t), t);  // de Casteljau
    worst = Math.max(worst, Math.hypot(m[0] - q[0], m[1] - q[1], m[2] - q[2]));
  });
  const m0 = lerp3(rib[0][0], rib[0][1], 0.5), m1 = lerp3(rib[SEG][0], rib[SEG][1], 0.5);
  worst = Math.max(worst, Math.hypot(m0[0] - a[0], m0[1] - a[1], m0[2] - a[2]), Math.hypot(m1[0] - b[0], m1[1] - b[1], m1[2] - b[2]));
  return worst;
}
function tipNames(id) {
  const tip = document.getElementById("sphere-tip");
  return !!tip && !tip.hidden && tip.textContent.indexOf(nameOf(id)) === 0;
}
function selfTest() {
  placeAllLabels();
  const clash = core.labelClashes(st.boxes, st.discs);
  const mustBoxes = st.boxes.filter(function (b) { return isMust(b.id); });
  const leafBoxes = st.boxes.filter(function (b) { return !isMust(b.id); });
  const onView = function (id) {
    const sc = st.objects[id].screen;
    return sc && !sc.behind && sc.x >= 0 && sc.y >= 0 && sc.x <= st.w && sc.y <= Math.max(100, st.h - 90);
  };
  const shown = st.visible.filter(function (id) { return !!st.placed[id]; });
  const hidden = st.visible.filter(function (id) { return !st.placed[id]; });
  const tiers = {};
  st.visible.filter(isMust).forEach(function (id) { tiers[nameOf(id)] = st.placed[id] ? st.placed[id].tier : null; });
  const out = { nodes: st.visible.length, labels: st.boxes.length, pairs: clash.pairs, onNodes: clash.onNodes,
                open: Object.keys(st.open).sort(), settled: st.settled, calm: st.calm,
                leafOnNodes: core.labelClashes(leafBoxes, st.discs).onNodes,
                mustOnMust: core.labelClashes(mustBoxes, st.discs.filter(function (d) { return isMust(d.id); })).onNodes,
                shown: shown.map(nameOf).sort(), hidden: hidden.map(nameOf).sort(), tiers: tiers,
                mustHidden: st.visible.filter(function (id) { return isMust(id) && !st.placed[id]; }).map(nameOf).sort(),
                mustOffView: st.visible.filter(function (id) { return isMust(id) && !onView(id); }).map(nameOf).sort(),
                leaves: st.visible.filter(function (id) { return !isMust(id); }).length,
                leafLabels: shown.filter(function (id) { return !isMust(id); }).length };
  let best = null;
  st.visible.forEach(function (a) {
    st.visible.forEach(function (b) {
      if (a >= b) return;
      const r = core.route(st.ix, st.open, a, b);
      if (r && (!best || r.length > best.length)) best = r;
    });
  });
  if (best) {
    const p = { path: best, kind: "data", seg: 0, dist: 0, edge: -1, t: 0 };
    let n = 0, worst = 0, arrived = false, offRibbon = 0, centre = 0;
    const ribbons = {};
    for (let step = 0; step < 4000; step++) {
      if (!advance(p, 16)) { arrived = p.seg >= p.path.length - 1; break; }
      const cu = curveOf(p.edge), dense = [];
      for (let i = 0; i <= 200; i++) dense.push(project(core.bezier(cu.a, cu.c, cu.b, i / 200)));
      worst = Math.max(worst, core.offPath(project(p.world), dense));
      if (!ribbons[p.edge]) { ribbons[p.edge] = ribbonOf(p.edge); centre = Math.max(centre, centreLineError(p.edge)); }
      offRibbon = Math.max(offRibbon, offRibbonPx(ribbons[p.edge], project(p.world)));
      n++;
    }
    out.particle = { hops: best.length - 1, samples: n, maxOffPx: Math.round(worst * 1000) / 1000, arrived: arrived,
                     maxOffRibbonPx: Math.round(offRibbon * 1000) / 1000, centreLineErr: centre,
                     edges: Object.keys(ribbons).length };
  }
  if (HASH.reveal === "1") {  // P34-05: hover shows a hidden label (and the tooltip names it)
    const prev = st.hover, res = [];
    hidden.forEach(function (id) {
      if (!onView(id)) return;
      st.hover = id;
      placeAllLabels();
      showTip(id, null);
      res.push({ name: nameOf(id), label: !!st.placed[id], tip: tipNames(id),
                 mustStill: st.visible.filter(isMust).every(function (m) { return !!st.placed[m]; }),
                 pairs: core.labelClashes(st.boxes, []).pairs });
    });
    st.hover = prev;
    showTip(null);
    placeAllLabels();
    out.reveal = res;
  }
  if (HASH.keys === "1") {  // P34-05: keyboard focus, one part at a time
    const cv = renderer.domElement;
    const press = function (key, shift) {
      const ev = new KeyboardEvent("keydown", { key: key, shiftKey: !!shift, bubbles: true, cancelable: true });
      cv.dispatchEvent(ev);
      placeAllLabels();
      return ev.defaultPrevented;
    };
    const steps = [];
    for (let i = 0; i < st.visible.length; i++) {
      const prevented = press("Tab"), id = st.kfocus;
      steps.push({ name: id ? nameOf(id) : null, prevented: prevented, label: !!(id && st.placed[id]), ring: !st.ring.hidden,
                   tip: !!id && tipNames(id), said: st.live.textContent });
    }
    const leftPrevented = press("Tab");
    const keys = { order: st.visible.map(nameOf), steps: steps, leaves: !leftPrevented && st.kfocus === null && st.ring.hidden };
    press("Tab");
    press("Tab");
    press("Tab", true);
    keys.back = st.kfocus ? nameOf(st.kfocus) : null;
    press("Escape");
    keys.escaped = st.kfocus === null && st.ring.hidden;
    out.keys = keys;
    placeAllLabels();
  }
  out.mode = st.mode;
  out.centerpiece = st.centerpiece;  // v1.1.28 (D137)
  out.camR = Math.round(st.cam.r * 100) / 100;
  out.fitR = Math.round(fitDistance() * 100) / 100;
  return out;
}

// ---------------------------------------------------------------- start (last, so every constant is defined)
try {
  renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: "high-performance" });
} catch (e) {
  renderer = null;
}
if (!renderer || !stage) {
  note("This browser can't draw the 3D view. The Board tab lists everything.");
  window.JarvisSphere = { available: false };
} else {
  start();
}
