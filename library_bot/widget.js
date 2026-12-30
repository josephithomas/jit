/* Titus Library chat widget: searches knowledge.json itself; uses data-api for AI answers when set. */
(function () {
  "use strict";
  var me = document.currentScript;
  var API = (me && me.dataset.api || "").replace(/\/$/, "");
  var KB = (me && me.dataset.kb) || "https://raw.githubusercontent.com/josephithomas/jit/main/library_bot/knowledge.json";
  var STOP = "a an and are about at be can do does for from how i in is it library me my of on or please tell the there this to titus what when where which who with you".split(" ");
  var items = null;

  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function words(s) {
    return (s.toLowerCase().match(/[\p{L}\p{M}\p{N}]+/gu) || [])
      .filter(function (w) { return STOP.indexOf(w) < 0; })
      .map(function (w) { w = w.length > 3 && w.endsWith("s") ? w.slice(0, -1) : w; return w === "timing" || w === "time" ? "hour" : w; });
  }
  function localAnswer(q) {
    var load = items ? Promise.resolve(items) : fetch(KB).then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (d) { items = d; return d; });
    return load.then(function (all) {
      var qs = words(q);
            if (!qs.length && /library/i.test(q)) {
        var home = all.filter(function (i) { return i.type === "page" && /\/library\.html$/.test(i.url); })[0];
        if (home) return { answer: home.content.slice(0, 500) + "…", sources: [home] };
      }
      var found = all.map(function (i) {
        var t = words(i.title), c = words(i.content), score = 0, matched = 0;
        qs.forEach(function (w) {
          var s = (t.indexOf(w) >= 0 ? 8 : 0) + Math.min(c.filter(function (x) { return x === w; }).length, 5);
          if (s) matched++;
          score += s;
        });
        return { i: i, s: matched * 2 >= qs.length ? score : 0 };
      }).filter(function (x) { return x.s; }).sort(function (a, b) { return b.s - a.s; }).slice(0, 4);
      if (!found.length) return { answer: "I could not find that on the library website. Please ask the library staff.", sources: [] };
      var text = found[0].i.content, at = Math.max(text.toLowerCase().indexOf(qs[0]) - 80, 0);
      return { answer: text.slice(at, at + 260) + "…", sources: found.map(function (x) { return x.i; }) };
    });
  }
  function ask(q) {
    if (!API) return localAnswer(q);
    var stop = new AbortController(), timer = setTimeout(function () { stop.abort(); }, 25000);
    return fetch(API + "/chat", { method: "POST", signal: stop.signal, headers: { "Content-Type": "application/json" }, body: JSON.stringify({ message: q }) })
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .catch(function () { return localAnswer(q); })
      .finally(function () { clearTimeout(timer); });
  }

  function init() {
    if (document.getElementById("tlib")) return;
    var css = el("style", "", "#tlib{font:14px/1.45 system-ui,sans-serif}#tlib *{box-sizing:border-box}" +
      "#tlib .fab{position:fixed;right:16px;bottom:calc(16px + env(safe-area-inset-bottom,0px));z-index:99999;background:#1a365d;color:#fff;border:0;border-radius:30px;padding:12px 18px;cursor:pointer}" +
      "#tlib .box{position:fixed;right:16px;bottom:76px;z-index:100000;width:360px;height:min(500px,calc(100dvh - 100px));background:#fff;color:#1e293b;display:none;flex-direction:column;border-radius:12px;box-shadow:0 8px 30px #0004;overflow:hidden}" +
      "#tlib .open{display:flex}#tlib header{background:#1a365d;color:#fff;padding:10px 14px;display:flex;justify-content:space-between}" +
      "#tlib header button{background:none;border:0;color:#fff;font-size:18px}#tlib .log{flex:1;overflow-y:auto;padding:10px;background:#f8fafc}" +
      "#tlib .m{margin:0 0 8px;padding:8px 11px;border-radius:10px;background:#e2e8f0;white-space:pre-wrap;overflow-wrap:anywhere}#tlib .u{background:#1a365d;color:#fff;margin-left:40px}" +
      "#tlib .m a{display:block;margin-top:5px;color:#1a4fa0}#tlib form{display:flex;border-top:1px solid #ddd}#tlib input{flex:1;min-width:0;border:0;padding:12px;font-size:16px}#tlib form button{border:0;background:#1a365d;color:#fff;padding:0 16px}" +
      "@media(max-width:480px){#tlib .box{inset:0;width:100%;height:100dvh;border-radius:0}}");
    var root = el("div"), fab = el("button", "fab", "📚 Library Help"), box = el("div", "box");
    var head = el("header"), close = el("button", "", "✕"), log = el("div", "log"), form = el("form"), input = el("input"), send = el("button", "", "Send");
    root.id = "tlib";
    input.placeholder = "Ask about the library…";
    input.maxLength = 500;
    log.setAttribute("aria-live", "polite");
    close.setAttribute("aria-label", "Close chat");
    head.append(el("b", "", "Titus Library Assistant"), close);
    form.append(input, send);
    box.append(head, log, form);
    root.append(css, fab, box);
    document.body.appendChild(root);

    function say(text, cls, sources) {
      var m = el("div", "m " + (cls || ""), text);
      (sources || []).forEach(function (s) {
        if (!/^https?:\/\//i.test(s.url)) return;
        var a = el("a", "", s.title + " ↗");
        a.href = s.url; a.target = "_blank"; a.rel = "noopener";
        m.appendChild(a);
      });
      log.appendChild(m);
      log.scrollTop = log.scrollHeight;
      return m;
    }
    say("Welcome! Ask me about anything on the library website.");
    fab.onclick = function () { box.classList.toggle("open"); input.focus(); };
    close.onclick = function () { box.classList.remove("open"); };
    form.onsubmit = function (e) {
      e.preventDefault();
      var q = input.value.trim();
      if (!q || send.disabled) return;
      input.value = "";
      say(q, "u");
      send.disabled = true;
      var typing = say("Typing…");
      ask(q).then(function (d) { say(d.answer, "", d.sources); })
        .catch(function () { say("Sorry, the library index could not be loaded. Please try again later."); })
        .finally(function () { typing.remove(); send.disabled = false; });
    };
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
