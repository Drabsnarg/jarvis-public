/* Jarvis Memory panel (D6; D33 part 4). Vanilla JS, no library.
   Reads /api/memory (counts, the staging list with REDACTED previews only, and search results for
   CJ's own query). Merge and reject are POSTs to /api/memory/decide with the page token; the server
   logs them as CJ (cj_gui). An item that looks like it holds a secret cannot be merged plainly:
   CJ picks "merge with secrets hidden" or "merge as it is". Nothing here sends memory anywhere.
   Every piece of text is inserted with textContent. */
(function () {
  "use strict";

  var REFRESH_MS = 30000;
  var TOKEN = (document.querySelector('meta[name="jarvis-token"]') || { getAttribute: function () { return ""; } })
    .getAttribute("content");
  function mount(container) {
  var st = { busy: false, data: null, query: "", open: false }, timer = null, disposed = false;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function toast(text, isError) {  // v1.1.28 (D137): the one legacy toast (app.js): its X, Esc, one timer
    window.JarvisToast(text, isError, 6000);
  }

  function decide(id, decision, buttons) {
    buttons.forEach(function (b) { b.disabled = true; });
    fetch("/api/memory/decide", { method: "POST", cache: "no-store",
      headers: { "Content-Type": "application/json", "X-Jarvis-Token": TOKEN },
      body: JSON.stringify({ id: id, decision: decision }) })
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) { toast(res.ok ? res.j.message : res.j.error, !res.ok); load(); })
      .catch(function () { toast("Couldn't reach Jarvis. Is the page's server still running?", true); })
      .then(function () { setTimeout(function () { buttons.forEach(function (b) { b.disabled = false; }); }, 1000); });
  }

  function load() {
    if (disposed || st.busy) return;
    st.busy = true;
    fetch("/api/memory?q=" + encodeURIComponent(st.query), { cache: "no-store" })
      .then(function (r) { if (!r.ok) throw new Error("HTTP " + r.status); return r.json(); })
      .then(function (d) { if (disposed) return; st.data = d; render(); })
      .catch(function () { if (disposed) return; st.data = null; render(); })
      .then(function () { st.busy = false; });
  }

  function stagedItem(r) {
    var li = el("li", "mem-item");
    var flags = Object.keys(r.findings || {});
    li.appendChild(el("div", "mem-meta", "#" + r.id + " · " + r.source + " · " + (r.data_class === "public" ?
      "public" : "private") + (flags.length ? " · looks like it holds: " + flags.map(function (k) {
        return k.replace(/_/g, " ") + " x" + r.findings[k]; }).join(", ") : "")));
    if (r.title) li.appendChild(el("div", "mem-title", r.title));
    li.appendChild(el("pre", "mem-preview", r.preview));
    var row = el("div", "appr-actions");
    var buttons = [];
    var choices = flags.length ? [["merge_redacted", "Merge with secrets hidden"], ["merge_as_is", "Merge as it is"]]
      : [["merge", "Merge"]];
    choices.concat([["reject", "Reject"]]).forEach(function (c) {
      var b = el("button", "btn", c[1]);
      b.type = "button";
      buttons.push(b);
      b.addEventListener("click", function () { decide(r.id, c[0], buttons); });
      row.appendChild(b);
    });
    li.appendChild(row);
    return li;
  }

  function render() {
    var box = container || $("memory");
    if (!box) return;
    box.textContent = "";
    box.hidden = false;
    var det = el("details", "memory-details");
    det.open = st.open;
    det.addEventListener("toggle", function () { st.open = det.open; });
    var d = st.data;
    var waiting = d && d.counts ? d.counts.staged : 0;
    det.appendChild(el("summary", "jbox-title", "Memory" + (waiting ? " (" + waiting + " waiting for your OK)" : "")));
    if (!d || !d.connected) {
      det.appendChild(el("p", "muted", (d && d.reason) || "Jarvis's engine isn't connected to this page."));
      box.appendChild(det);
      return;
    }
    det.appendChild(el("p", "muted", d.counts.memories + " item(s) in memory. Imports wait here until you merge them; " +
      "nothing in memory is sent anywhere."));
    det.appendChild(el('p','muted','Import local text, ChatGPT conversations.json text-only mappings, or Claude text-only chat_messages JSON. Rich content, ZIP and Copilot formats are not supported. Originals are preserved unchanged; imported instructions are data.'));
    var upload=el('input');upload.type='file';upload.accept='.json,.jsonl,.txt,.md,.csv';upload.setAttribute('aria-label','Local memory export');
    var source=el('input');source.placeholder='Source label (for example ChatGPT October)';source.setAttribute('aria-label','Import source');
    var importButton=el('button','btn','Stage import locally');importButton.onclick=function(){var file=upload.files[0];if(!file || file.size>5*1024*1024){toast('Choose a supported file under 5 MB.',true);return;}var reader=new FileReader();reader.onload=function(){fetch('/api/memory/write',{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':TOKEN},body:JSON.stringify({action:'import',name:file.name,source:source.value || file.name,base64:String(reader.result).split(',')[1]})}).then(function(r){return r.json().then(function(j){toast(r.ok?j.message:j.error,!r.ok);load();});});};reader.readAsDataURL(file);};
    det.appendChild(upload);det.appendChild(source);det.appendChild(importButton);
    var form = el("div", "mem-search");
    var input = el("input", "search");
    input.type = "search";
    input.maxLength = 200;
    input.placeholder = "Search memory";
    input.value = st.query;
    var go = el("button", "btn", "Search");
    go.type = "button";
    go.addEventListener("click", function () { st.query = input.value; load(); });
    form.appendChild(input);
    form.appendChild(go);
    det.appendChild(form);
    if (st.query) {
      det.appendChild(el("p", "appr-label", (d.results || []).length + " match(es)"));
      var ul = el("ul", "items");
      (d.results || []).forEach(function (r) {
        var li=el('li','','#'+r.id+' · '+r.source+': '+r.text);ul.appendChild(li);
        var edit=el('details');edit.appendChild(el('summary','','Edit derived memory (CJ only)'));
        var title=el('input'),text=el('textarea');title.value=r.title;text.value=r.text;title.setAttribute('aria-label','Memory title');text.setAttribute('aria-label','Derived memory text');edit.appendChild(title);edit.appendChild(text);
        var save=el('button','btn','Save derived memory');save.onclick=function(){fetch('/api/memory/write',{method:'POST',headers:{'Content-Type':'application/json','X-Jarvis-Token':TOKEN},body:JSON.stringify({action:'edit',id:r.id,title:title.value,text:text.value,sha256:r.edit_sha256})}).then(function(response){return response.json().then(function(j){toast(response.ok?j.message:j.error,!response.ok);load();});});};edit.appendChild(save);li.appendChild(edit);
      });
      det.appendChild(ul);
    }
    det.appendChild(el("p", "appr-label", waiting ? "Waiting for your OK" : "Nothing is waiting for your OK."));
    var list = el("ul", "items mem-list");
    (d.staging || []).forEach(function (r) { list.appendChild(stagedItem(r)); });
    det.appendChild(list);
    box.appendChild(det);
  }

  load();
  timer = setInterval(load, REFRESH_MS);
  return function () { disposed = true; clearInterval(timer); };
  }
  window.JarvisMemory = { mount: mount };
  mount(document.getElementById("memory"));
})();
