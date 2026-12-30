// Fur Hours demo app: all state in localStorage (a real deployment keeps the ledger on a server).
"use strict";
(async () => {
  const $ = s => document.querySelector(s);
  const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const KEY = "furhours-v2";
  const TASKS = {
    story: { label: "Write this pet's story", min: 25, prompt: "This pet's story (25+ words, its own details, no contact info)",
      open: p => V.features(p).log_desc_words < Math.log1p(80) },
    post: { label: "Write a social post asking people to share", min: 12, prompt: "A short post for Facebook/Instagram (12+ words, its own details, no contact info)",
      open: p => true },
  };
  const key = (id, task) => id + ":" + task;
  const fresh = () => ({ pledges: [{ name: "Demo sponsor", total: 200, rate: 5, spent: 0 }], done: [], ledger: {}, queue: [] });
  let S = JSON.parse(localStorage.getItem(KEY) || "null") || fresh();
  S.queue = S.queue || [];
  S.pilot = S.pilot || [];
  const PILOT = new URLSearchParams(location.search).has("pilot");
  function pay(pet, text, task) {
    const p = S.pledges.find(p => p.total - p.spent >= p.rate);
    if (p) { p.spent += p.rate; S.ledger[pet.shelter] = (S.ledger[pet.shelter] || 0) + p.rate; }
    S.done.push({ id: pet.PetID, task: arguments[2], text });
    save();
    return p;
  }
  const save = () => localStorage.setItem(KEY, JSON.stringify(S));

  const [pets] = await Promise.all([fetch("data/pets.json").then(r => r.json()), V.load()]);
  const info = V.info();
  $("#model-info").textContent = `${info.target}, held-out AUC ${info.validation.auc.toFixed(2)}` +
    (info.synthetic ? " (SYNTHETIC stand-in data)" : "");

  function poolLeft() { return S.pledges.reduce((a, p) => a + p.total - p.spent, 0); }
  function currentRate() { const p = S.pledges.find(p => p.total - p.spent >= p.rate); return p ? p.rate : 0; }

  function show(view) {
    document.querySelectorAll("main > section").forEach(s => s.hidden = s.id !== "view-" + view);
    document.querySelectorAll("nav button").forEach(b => b.classList.toggle("on", b.dataset.view === view));
    if (view === "tasks") renderTasks();
    if (view === "sponsor") renderPledges();
    if (view === "ledger") renderLedger();
  }
  document.body.addEventListener("click", e => { const v = e.target.dataset?.view; if (v) show(v); });

  function renderTasks() {
    $("#pool-left").textContent = "RM " + poolLeft().toFixed(0);
    $("#pool-total").textContent = "RM " + S.pledges.reduce((a, p) => a + p.total, 0).toFixed(0);
    $("#rate").textContent = currentRate() ? "RM " + currentRate() : "nothing (pool empty)";
    const rows = [];
    for (const p of pets) {
      const tasks = Object.entries(TASKS).filter(([k, t]) => t.open(p) &&
        !S.done.some(d => key(d.id, d.task) === key(p.PetID, k)) && !S.queue.some(q => key(q.id, q.task) === key(p.PetID, k)));
      if (tasks.length) rows.push({ p, tasks, chance: 100 * V.predict(p) });
    }
    rows.sort((a, b) => a.chance - b.chance);  // pets most likely to wait longest first
    $("#task-list").innerHTML = rows.slice(0, 12).map(({ p, tasks, chance }) => `
      <article class="task">
        <div><b>${esc(p.Name || "Unnamed")}</b> · ${p.Type === "1" ? "dog" : "cat"}, ${esc(p.Age)} months · ${esc(p.shelter)}</div>
        <div class="muted">Likely to wait more than a month: <b>${(100 - chance).toFixed(0)}%</b> (model estimate)</div>
        ${tasks.map(([k, t]) => `<button data-pet="${esc(p.PetID)}" data-task="${k}">${esc(t.label)} · RM ${currentRate()}</button>`).join(" ")}
      </article>`).join("") || "<p>No open tasks.</p>";
    document.querySelectorAll("[data-pet]").forEach(b => b.onclick = () => openTask(b.dataset.pet, b.dataset.task));
  }

  let openedAt = 0, cur = null, curTask = "story";
  function openTask(id, task) {
    cur = pets.find(p => p.PetID === id); curTask = task;
    $("label[for=task-text]").textContent = TASKS[task].prompt;
    openedAt = Date.now();
    $("#task-pet").innerHTML = `<h2>${esc(cur.Name || "Unnamed")}</h2>
      <p>${cur.Type === "1" ? "Dog" : "Cat"} · ${cur.Gender === "1" ? "male" : cur.Gender === "2" ? "female" : "group"} ·
        ${esc(cur.Age)} months · colours: ${esc((cur.colours || []).join(", "))} · vaccinated: ${["", "yes", "no", "not sure"][cur.Vaccinated]}</p>
      <p class="muted">Notes from the rescuer: ${esc(cur.notes || "–")}</p>
      <p class="muted">Current description: ${esc(cur.Description || "(none)")}</p>`;
    $("#pilot-label").hidden = true;
    $("#task-text").value = ""; $("#task-result").innerHTML = ""; $("#task-count").textContent = "0 words";
    show("task");
  }
  $("#task-text").addEventListener("input", e => $("#task-count").textContent = Q.words(e.target.value).length + " words");
  $("#task-submit").onclick = () => {
    const text = $("#task-text").value;
    const others = pets.filter(p => p !== cur).map(p => p.Description).filter(Boolean)
      .concat(S.done.map(d => d.text || ""), S.queue.map(q => q.text)).filter(Boolean);
    const [verdict, reasons] = Q.check(text, cur, others, (Date.now() - openedAt) / 1000, TASKS[curTask].min);
    if (PILOT) {
      S.pilot.push({ pet: cur.PetID, task: curTask, text, verdict, reasons, seconds: Math.round((Date.now() - openedAt) / 1000), self: "" });
      save(); $("#pilot-label").hidden = false; $("#pilot-thanks").textContent = "";
    }
    const why = reasons.map(r => `<li>${esc(Q.REASONS[r] || r)}</li>`).join("");
    if (verdict === "accept") {
      const p = pay(cur, text, curTask);
      $("#task-result").innerHTML = `<p class="ok">Accepted. ${p ? `RM ${p.rate} from ${esc(p.name)} goes to ${esc(cur.shelter)}.` : "Thank you! (The sponsor pool is empty.)"}</p>`;
    } else if (verdict === "review") {
      S.queue.push({ id: cur.PetID, task: curTask, text, reasons }); save();
      $("#task-result").innerHTML = `<p class="warn">Sent to a shelter volunteer for review. Payment waits for their check.</p><ul>${why}</ul>`;
    } else {
      $("#task-result").innerHTML = `<p class="bad">Not accepted.</p><ul>${why}</ul>`;
    }
  };

  function renderPledges() {
    $("#pledges").innerHTML = "<h3>Pledges</h3>" + S.pledges.map(p =>
      `<div>${esc(p.name)}: RM ${p.spent} paid of RM ${p.total} (RM ${p.rate} per task)</div>`).join("");
  }
  $("#pledge-form").onsubmit = e => {
    e.preventDefault();
    const total = +$("#pledge-total").value, rate = +$("#pledge-rate").value;
    if (!(total >= 10 && rate >= 1 && rate <= total)) return;
    S.pledges.push({ name: $("#pledge-name").value.slice(0, 60), total, rate, spent: 0 });
    save(); renderPledges();
  };

  function renderLedger() {
    $("#queue").innerHTML = S.queue.length ? S.queue.map((q, i) => {
      const pet = pets.find(p => p.PetID === q.id);
      return `<article class="task"><div><b>${esc(pet.Name || "Unnamed")}</b> · flagged: ${esc(q.reasons.map(r => Q.REASONS[r] || r).join(" "))}</div>
        <p>${esc(q.text)}</p><button data-ok="${i}">Approve (pays the shelter)</button> <button data-no="${i}">Reject</button></article>`;
    }).join("") : "<p class='muted'>Nothing waiting for review.</p>";
    document.querySelectorAll("[data-ok]").forEach(b => b.onclick = () => {
      const q = S.queue.splice(+b.dataset.ok, 1)[0]; pay(pets.find(p => p.PetID === q.id), q.text, q.task); renderLedger(); });
    document.querySelectorAll("[data-no]").forEach(b => b.onclick = () => {
      S.queue.splice(+b.dataset.no, 1); save(); renderLedger(); });
    const rows = Object.entries(S.ledger).sort((a, b) => b[1] - a[1]);
    $("#ledger").innerHTML = rows.length ? `<table><tr><th>Shelter</th><th>Owed (RM)</th></tr>${rows.map(([s, v]) =>
      `<tr><td>${esc(s)}</td><td>${v}</td></tr>`).join("")}</table>` : "<p>No accepted tasks yet.</p>";
  }
  $("#reset").onclick = () => { S = { ...fresh(), pilot: S.pilot }; save(); show("ledger"); };

  if (PILOT) {
    $("#pilot-bar").hidden = false;
    document.querySelectorAll("[data-honest]").forEach(b => b.onclick = () => {
      const last = S.pilot[S.pilot.length - 1]; if (!last) return;
      last.self = b.dataset.honest; save(); $("#pilot-thanks").textContent = "Thanks, noted.";
    });
    $("#pilot-copy").onclick = async () => {
      const out = JSON.stringify({ app: "fur-hours-pilot", v: 1, when: new Date().toISOString().slice(0, 10),
        ease: $("#pilot-ease").value, again: $("#pilot-again").value, note: $("#pilot-note").value.slice(0, 300),
        entries: S.pilot });
      try { await navigator.clipboard.writeText(out); $("#pilot-msg").textContent = `Copied ${S.pilot.length} entries: paste them into a message to the person who invited you.`; }
      catch { prompt("Copy this and send it to the person who invited you:", out); }
    };
  }
  show("tasks");
})();
