"use strict";
// CPG 252 demo session entry. Draws only: every value comes from the server (app/server.py),
// which calls the existing pipeline. Fields are built from the CSV headers of data/raw/own/.

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[c]));
const fmt = (x, d = 2) => (x === null || x === undefined || Number.isNaN(x)) ? "–" : Number(x).toFixed(d);

let F = null;          // /api/form
let REVIEW = null;     // code of a saved session shown read-only
let RESULT = null;     // last results
let reached = 1;

// task_a.csv columns shown with the screening questions (step 2); the rest go to step 3
const SCREENING = ["caffeine_2h", "caffeine_when", "exercise_2h", "smoker", "last_smoked", "sleep_hours", "colour_difficulty"];
const LABEL = {
  caffeine_2h: "Caffeine in the last 2 h", caffeine_when: "Caffeine: when (or missing)",
  exercise_2h: "Heavy exercise in the last 2 h", smoker: "Smoker", last_smoked: "Last smoked (or missing)",
  sleep_hours: "Sleep last night, hours (or missing)", colour_difficulty: "Colour difficulty",
  total_subtractions: "Total subtractions", restarts: "Restarts",
  restart_steps: "Steps before each restart (; between)", final_step: "Steps after the last restart",
  restart_times: "Restart times, m:ss (; between; blank if none)", task_order: "Task order (fixed)",
  stroop_errors: "Stroop errors (tally)", clock: "clock", cuff_start: "cuff start", shown: "shown",
  systolic: "systolic", diastolic: "diastolic", hr: "pulse", spo2: "SpO₂ %", status: "status",
  rating: "rating 0–10", time_asked: "time asked"};
const lab = c => LABEL[c] || c.replace(/_/g, " ");
const PHASE = {rest: "Rest", task_a: "Task A", recovery_a: "Recovery A", task_b: "Task B", recovery_b: "Recovery B",
  task_A: "Task A", task_B: "Task B", recovery_A: "Recovery A", recovery_B: "Recovery B"};

// --------------------------------------------------------------------------- form
function input(id, value = "", attrs = {}) {
  const el = document.createElement("input");
  el.id = id; el.value = value;
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  return el;
}
function select(id, options, value) {
  const el = document.createElement("select");
  el.id = id;
  for (const o of options) { const op = document.createElement("option"); op.value = o; op.textContent = o; el.append(op); }
  el.value = value ?? options[0];
  return el;
}
function field(col, el) {
  const l = document.createElement("label");
  l.append(document.createTextNode(lab(col)), el);
  return l;
}
function singleField(csv, col) {
  const id = `f-${csv}-${col}`;
  if (F.yes_no.includes(col)) return field(col, select(id, ["", "N", "Y", "missing"], ""));
  if (col === "task_order") return field(col, input(id, F.task_order, {readonly: "", disabled: ""}));
  if (["caffeine_when", "last_smoked"].includes(col)) return field(col, input(id, "missing"));
  const numeric = ["total_subtractions", "restarts", "final_step", "stroop_errors"].includes(col);
  return field(col, input(id, "", numeric ? {inputmode: "numeric"} : {}));
}

function buildForm() {
  const H = F.headers;
  // screening (task_a) and task A (rest of task_a)
  for (const c of H.task_a) {
    if (c === "subject") continue;
    (SCREENING.includes(c) ? $("#screening") : $("#task-a")).append(singleField("task_a", c));
  }
  for (const c of H.task_b) if (c !== "subject") $("#task-b").append(singleField("task_b", c));
  // vitals: one row per reading, one input per column of vitals.csv
  const vc = H.vitals.filter(c => !["subject", "reading"].includes(c));
  const t = $("#vitals");
  t.innerHTML = `<tr><th>reading</th>${vc.map(c => `<th>${esc(lab(c))}</th>`).join("")}</tr>`;
  for (const r of F.readings) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td class="rd">${esc(r)}</td>`;
    const cuff = F.cuff.includes(r);
    for (const c of vc) {
      const td = document.createElement("td");
      const id = `v-${r}-${c}`;
      let el;
      if (c === "status") el = select(id, F.statuses, "ok");
      else if (c === "clock") el = input(id, F.sheet_clock[r] || "", {placeholder: "m:ss"});
      else el = input(id, "", ["cuff_start", "shown"].includes(c) ? {placeholder: "m:ss"} : {inputmode: "decimal"});
      if (!cuff && ["cuff_start", "shown", "systolic", "diastolic"].includes(c)) { el.disabled = true; el.dataset.na = "1"; }
      el.setAttribute("aria-label", `${r} ${lab(c)}`);
      td.append(el); tr.append(td);
    }
    t.append(tr);
  }
  // ratings: one row per phase
  const rc = H.ratings.filter(c => !["subject", "phase"].includes(c));
  const rt = $("#ratings");
  rt.innerHTML = `<tr><th>phase</th>${rc.map(c => `<th>${esc(lab(c))}</th>`).join("")}</tr>`;
  for (const p of F.rating_phases) {
    const tr = document.createElement("tr");
    tr.innerHTML = `<td class="rd">${esc(PHASE[p] || p)}</td>`;
    for (const c of rc) {
      const td = document.createElement("td");
      const el = c === "rating" ? input(`r-${p}-${c}`, "", {type: "number", min: F.rating_scale[0], max: F.rating_scale[1], step: 1})
        : input(`r-${p}-${c}`, c === "time_asked" ? (F.rating_asked[p] || "") : "", {placeholder: "m:ss"});
      el.setAttribute("aria-label", `${p} ${lab(c)}`);
      td.append(el); tr.append(td);
    }
    rt.append(tr);
  }
}

function collect() {
  const H = F.headers, val = id => { const el = document.getElementById(id); return el && !el.dataset.na ? el.value.trim() : ""; };
  const one = csv => [Object.fromEntries(H[csv].filter(c => c !== "subject").map(c => [c, c === "task_order" ? F.task_order : val(`f-${csv}-${c}`)]))];
  return {
    vitals: F.readings.map(r => Object.fromEntries(H.vitals.filter(c => c !== "subject").map(c => [c, c === "reading" ? r : val(`v-${r}-${c}`)]))),
    ratings: F.rating_phases.map(p => Object.fromEntries(H.ratings.filter(c => c !== "subject").map(c => [c, c === "phase" ? p : val(`r-${p}-${c}`)]))),
    task_a: one("task_a"), task_b: one("task_b")};
}

// --------------------------------------------------------------------------- navigation
function show(n) {
  reached = Math.max(reached, n);
  $$("section.step").forEach(s => s.hidden = +s.dataset.step !== n);
  $$("#stepper li").forEach(li => { const k = +li.dataset.step; li.classList.toggle("on", k === n); li.classList.toggle("done", k < n); });
  window.scrollTo(0, 0);
}
function wireNav() {
  $$("section.step").forEach(s => {
    const n = +s.dataset.step;
    $$(".back", s).forEach(b => b.onclick = () => show(n - 1));
    $$(".next", s).forEach(b => { if (b.id !== "to-confirm") b.onclick = () => show(n + 1); });
  });
  $$("#stepper li").forEach(li => li.onclick = () => { const k = +li.dataset.step; if (REVIEW || k <= reached) show(k); });
  $("#to-confirm").onclick = confirmStep;
  $("#save").onclick = save;
}

// --------------------------------------------------------------------------- confirm & save
function msgs(list, cls) { return list.map(m => `<div class="msg ${cls}">${esc(m)}</div>`).join(""); }

function summaryHtml(code, session, rows) {
  const H = F.headers;
  const table = (cols, rs) => `<div class="tablewrap"><table class="data"><tr>${cols.map(c => `<th>${esc(lab(c))}</th>`).join("")}</tr>`
    + rs.map(r => `<tr>${cols.map(c => `<td>${esc(r[c])}</td>`).join("")}</tr>`).join("") + `</table></div>`;
  return `<h3>Session</h3>` + table(["code", "date", "start time", "recording"], [{code, date: session.date, "start time": session.start_time, recording: session.recording}])
    + `<h3>Screening and Task A (task_a.csv)</h3>` + table(H.task_a.filter(c => c !== "subject"), rows.task_a)
    + `<h3>Task B (task_b.csv)</h3>` + table(H.task_b.filter(c => c !== "subject"), rows.task_b)
    + `<h3>Vitals (vitals.csv)</h3>` + table(H.vitals.filter(c => c !== "subject"), rows.vitals)
    + `<h3>Ratings (ratings.csv)</h3>` + table(H.ratings.filter(c => c !== "subject"), rows.ratings)
    + (session.notes ? `<h3>Notes</h3><p>${esc(session.notes)}</p>` : "");
}

async function confirmStep() {
  const code = $("#f-code").value.trim(), rows = collect(), file = $("#f-gdf").files[0];
  show(4);
  $("#checks").innerHTML = `<div class="msg">Checking…</div>`;
  const j = await (await fetch("/api/validate", {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({code, rows})})).json();
  const errs = [...j.errors];
  if (!file) errs.push("Step 1: choose the session's .gdf file.");
  $("#checks").innerHTML = (errs.length ? msgs(errs, "err") : `<div class="msg ok">All checks passed (bp/vitals.py, load_gdf readers, ratings 0–10).</div>`) + msgs(j.warnings, "warn");
  $("#summary").innerHTML = summaryHtml(code, {date: $("#f-date").value, start_time: $("#f-start").value,
    notes: $("#f-notes").value, recording: file ? `${(file.size / 1e6).toFixed(2)} MB .gdf (stored as ${code}.gdf)` : "none"}, rows);
  $("#save").disabled = errs.length > 0;
}

async function save() {
  const code = $("#f-code").value.trim();
  $("#save").disabled = true;
  const fd = new FormData();
  fd.append("code", code);
  fd.append("payload", JSON.stringify({rows: collect(), session: {date: $("#f-date").value, start_time: $("#f-start").value, notes: $("#f-notes").value}}));
  fd.append("gdf", $("#f-gdf").files[0]);
  const j = await (await fetch("/api/save", {method: "POST", body: fd})).json();
  if (!j.ok) { $("#checks").innerHTML = msgs(j.errors, "err"); $("#save").disabled = false; return; }
  $$("input, select, textarea").forEach(el => el.disabled = true);
  show(5);
  $("#res-code").textContent = code;
  $("#runsteps").innerHTML = `<li class="ok"><span class="mark">✓</span>1 · Save: ${esc(code)}.gdf, SHA-256 ${esc(j.gdf_sha256)}</li>`
    + `<li class="wait"><span class="mark">…</span>2–4 · Quality gates, windows and frozen models: running (about 1–2 minutes)</li>`;
  $("#results").innerHTML = "";
  const r = await (await fetch(`/api/run/${code}`, {method: "POST"})).json();
  if (!r.ok) { $("#runsteps").innerHTML += msgs(r.errors, "err"); return; }
  renderResults(r);
}

// --------------------------------------------------------------------------- results
function renderSteps(res) {
  $("#runsteps").innerHTML = res.steps.map(s => `<li class="${s.ok ? "ok" : "bad"}"><span class="mark">${s.ok ? "✓" : "✗"}</span>`
    + `${s.n} · ${esc(s.name)}: ${s.ok ? "pass" : "FAIL"}<ul class="lines">${s.lines.map(l => `<li>${esc(l)}</li>`).join("")}</ul></li>`).join("")
    + (res.steps.length < 4 && res.steps.some(s => !s.ok) ? `<li class="bad"><span class="mark">■</span>Stopped: no prediction was made.</li>` : "");
}

function timelineSvg(res) {
  const models = res.models, W = 1100, L = 150, R = 16, top = 26, ph = 66, gap = 16;
  const tEnd = Math.max(...res.windows.map(w => w.t_start_s + 25), ...res.phases.map(p => p.end_s));
  const x = t => L + (W - L - R) * t / tEnd;
  const H = top + models.length * (ph + gap) + 24;
  let s = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Stress probability per window and model">`;
  for (const p of res.phases) {
    const rec = p.phase.startsWith("recovery"), task = p.phase.startsWith("task");
    if (rec || task) s += `<rect class="${rec ? "band-rec" : "band-task"}" x="${x(p.start_s)}" y="${top - 4}" width="${x(p.end_s) - x(p.start_s)}" height="${H - top - 20}"/>`;
    s += `<text class="lab" x="${(x(p.start_s) + x(p.end_s)) / 2}" y="${top - 10}" text-anchor="middle">${esc(PHASE[p.phase] || p.phase)}${rec ? " · not scored" : ""}</text>`;
  }
  models.forEach((m, i) => {
    const y0 = top + i * (ph + gap), y = p => y0 + ph * (1 - p);
    s += `<text class="mname" x="${L - 10}" y="${y0 + ph / 2 + 4}" text-anchor="end">${esc(m)}</text>`;
    s += `<line class="grid" x1="${L}" x2="${W - R}" y1="${y(0)}" y2="${y(0)}"/><line class="grid" x1="${L}" x2="${W - R}" y1="${y(1)}" y2="${y(1)}"/>`;
    s += `<line class="half" x1="${L}" x2="${W - R}" y1="${y(0.5)}" y2="${y(0.5)}"/>`;
    s += `<text class="lab" x="${L - 4}" y="${y(1) + 4}" text-anchor="end" font-size="10">1</text><text class="lab" x="${L - 4}" y="${y(0) + 2}" text-anchor="end">0</text>`;
    const pts = res.windows.filter(w => w[`p_task_${m}`] !== null && w[`p_task_${m}`] !== undefined);
    const byPhase = {};
    pts.forEach(w => (byPhase[w.phase] = byPhase[w.phase] || []).push(w));
    for (const ws of Object.values(byPhase))
      if (ws.length > 1) s += `<polyline class="line" points="${ws.map(w => `${x(w.t_start_s + 12.5)},${y(w[`p_task_${m}`])}`).join(" ")}"/>`;
    for (const w of pts) {
      const cx = x(w.t_start_s + 12.5), cy = y(w[`p_task_${m}`]);
      s += `<circle class="dot" cx="${cx}" cy="${cy}" r="4"/><circle class="hit" cx="${cx}" cy="${cy}" r="9" data-tip="${esc(`${res.model_names[m]} · ${PHASE[w.phase] || w.phase} · window at ${w.t_start_s.toFixed(1)} s · P(task) ${fmt(w[`p_task_${m}`])}`)}"/>`;
    }
  });
  const yAx = top + models.length * (ph + gap) + 4;
  for (let t = 0; t <= tEnd; t += 120) s += `<text class="lab" x="${x(t)}" y="${yAx + 10}" text-anchor="middle">${Math.round(t / 60)} min</text>`;
  return s + `</svg>`;
}

function renderResults(res) {
  RESULT = res;
  renderSteps(res);
  const foot = `<div class="footer"><p><strong>${esc(res.footer)}</strong></p>`
    + `<p>Code commit ${esc(res.commit)} · GDF SHA-256 <code>${esc(res.gdf_sha256)}</code> · run ${esc(res.utc)} UTC</p>`
    + (res.model_hashes ? `<details><summary>Frozen model files used (SHA-256 from manifest.csv)</summary><table class="data">`
      + `<tr><th>model</th><th>condition</th><th>file</th><th>SHA-256</th></tr>`
      + res.model_hashes.map(h => `<tr><td>${esc(h.model)}</td><td>${esc(h.condition)}</td><td><code>${esc(h.file)}</code></td><td><code>${esc(h.sha256)}</code></td></tr>`).join("")
      + `</table></details>` : "") + `</div>`;
  if (!res.windows) { $("#results").innerHTML = foot; return; }
  const sealed = (m, c) => { const s = (res.sealed[m] || {})[c]; return s ? `${fmt(s.balanced_accuracy, 3)} <span class="${s.passed_holm ? "pass" : "fail"}">${s.passed_holm ? "passed Holm" : "did not pass Holm"}</span> <span class="muted">(Holm p ${fmt(s.p_holm, 4)}, n = ${s.subjects})</span>` : "–"; };
  const ps = {}; res.phase_summary.forEach(r => (ps[r.model] = ps[r.model] || {})[r.phase] = r);
  const phases = ["rest", "task_A", "task_B"];
  const phaseTable = `<table class="data"><tr><th>Model</th>${phases.map(p => `<th>${PHASE[p] || p}: mean P(task) · label</th>`).join("")}<th>Sealed test, task vs rest (balanced accuracy)</th></tr>`
    + res.models.map(m => `<tr><td>${esc(res.model_names[m])}</td>${phases.map(p => { const r = (ps[m] || {})[p]; return `<td class="num">${r ? `${fmt(r.mean_p_task)} · ${r.predicted}` : `<span class="muted">not scored</span>`}</td>`; }).join("")}<td>${sealed(m, "own_binary")}</td></tr>`).join("") + `</table>`;
  const rated = {}; res.rated.forEach(r => (rated[r.model] = rated[r.model] || {})[r.task] = r);
  const own = Object.fromEntries(res.own_ratings.map(r => [r.phase, r]));
  const cell = r => r ? `${esc(r.predicted)} <span class="muted">(${["low", "moderate", "high"].filter(k => k in r.probabilities).map(k => `${k} ${fmt(r.probabilities[k])}`).join(", ")})</span>` : `<span class="muted">not scored</span>`;
  const ratedTable = `<table class="data"><tr><th>Model</th><th>Task A</th><th>Task B</th><th>Sealed test, three-level (balanced accuracy)</th></tr>`
    + res.models.map(m => `<tr><td>${esc(res.model_names[m])}</td><td>${cell((rated[m] || {}).task_A)}</td><td>${cell((rated[m] || {}).task_B)}</td><td>${sealed(m, "own_three")}</td></tr>`).join("")
    + `<tr><td><strong>Participant's own rating</strong></td>${["task_A", "task_B"].map(t => `<td>${own[t] ? `${own[t].rating} (${esc(own[t].band)})` : "–"}</td>`).join("")}<td></td></tr></table>`;
  $("#results").innerHTML =
    `<h3>Stress probability per window (task vs rest)</h3>`
    + `<div class="legend"><span><span class="sw" style="background:var(--series)"></span>P(task) per 25 s window (0–1; dashed line 0.5)</span>`
    + `<span><span class="sw" style="background:var(--task-band)"></span>task phase</span><span><span class="sw" style="background:var(--grey-band)"></span>recovery: greyed, not scored</span></div>`
    + `<div class="timeline">${timelineSvg(res)}</div>`
    + `<h3>Per phase</h3><p class="hint">Mean of the phase's window probabilities and the more probable label. Sealed-test results are read from <code>${esc(res.sealed_source)}</code>, not recomputed.</p>${phaseTable}`
    + `<h3>Self-rated stress (low / moderate / high)</h3><div class="banner">${esc(res.rated_banner)}</div>${ratedTable}`
    + `<div class="nav"><span></span><button id="download">Download (ZIP)</button></div>` + foot;
  $("#download").onclick = download;
  const tip = $("#tip");
  $$(".timeline .hit").forEach(c => {
    c.onmouseenter = e => { tip.textContent = c.dataset.tip; tip.hidden = false; };
    c.onmousemove = e => { tip.style.left = `${e.clientX + 12}px`; tip.style.top = `${e.clientY + 12}px`; };
    c.onmouseleave = () => tip.hidden = true;
  });
}

async function download() {
  const code = RESULT.code;
  const html = $("#results").innerHTML.replace(/<button id="download">[^<]*<\/button>/, "");
  const r = await fetch(`/api/download/${code}`, {method: "POST", headers: {"Content-Type": "application/json"},
    body: JSON.stringify({html: `<h2>Results ${esc(code)}</h2><ol class="runsteps">${$("#runsteps").innerHTML}</ol>${html}`})});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(await r.blob()); a.download = `${code}_demo.zip`; a.click();
}

// --------------------------------------------------------------------------- review a saved session
async function review(code, step) {
  const j = await (await fetch(`/api/session/${encodeURIComponent(code)}`)).json();
  if (!j.ok) { $("#review-banner").hidden = false; $("#review-banner").textContent = j.errors.join(" "); return; }
  REVIEW = code;
  const s = j.session;
  $("#review-banner").hidden = false;
  $("#review-banner").textContent = `Saved session ${code}, read-only. Recording stored as ${s.gdf} (SHA-256 ${s.gdf_sha256}).`;
  $("#f-code").value = code; $("#f-date").value = s.date; $("#f-start").value = s.start_time; $("#f-notes").value = s.notes;
  $("#gdf-label").innerHTML = `Recording <input value="${esc(s.gdf)} · ${(s.gdf_bytes / 1e6).toFixed(2)} MB" disabled>`;
  const set = (id, v) => { const el = document.getElementById(id); if (el && !el.dataset.na) el.value = v ?? ""; };
  for (const r of j.rows.vitals) for (const [c, v] of Object.entries(r)) set(`v-${r.reading}-${c}`, v);
  for (const r of j.rows.ratings) for (const [c, v] of Object.entries(r)) set(`r-${r.phase.trim().toLowerCase()}-${c}`, v);
  for (const n of ["task_a", "task_b"]) for (const r of j.rows[n]) for (const [c, v] of Object.entries(r)) if (c !== "subject") set(`f-${n}-${c}`, v);
  $$("input, select, textarea").forEach(el => el.disabled = true);
  $("#save").hidden = true; $("#to-confirm").onclick = () => show(4);
  $("#checks").innerHTML = `<div class="msg ok">Saved ${esc(s.saved_utc)} UTC.</div>`;
  $("#summary").innerHTML = summaryHtml(code, {...s, recording: s.gdf}, collect());
  if (j.results) { $("#res-code").textContent = code; renderResults(j.results); }
  show(step === "results" ? 5 : Math.min(5, Math.max(1, +step || 1)));
}

// --------------------------------------------------------------------------- start
(async function start() {
  F = await (await fetch("/api/form")).json();
  $("#demo-dir").textContent = F.demo_dir + "/";
  buildForm();
  wireNav();
  $("#f-code").value = F.next_code || "";
  $("#f-date").value = new Date().toISOString().slice(0, 10);
  const q = new URLSearchParams(location.search);
  if (q.get("session")) await review(q.get("session"), q.get("step"));
  else show(1);
})();
