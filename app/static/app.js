// CPG 252 demo frontend. Rendering only: every number shown arrives from the backend,
// which takes it from an existing tested function or a committed report. The only
// arithmetic here is drawing (pixel coordinates, min/max per pixel column for traces).
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const state = { cfg: null, loaded: {} };
const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fmt = (v, d = 3) => (v === null || v === undefined || Number.isNaN(v)) ? "—" : (typeof v === "number" ? v.toFixed(d) : esc(v));

async function api(url, opts) {
  const r = await fetch(url, opts);
  return r.json();
}

// ---------- shared pieces ----------
function sourcesBlock(j) {
  const items = (j.sources || []).map((s) => {
    if (s.kind === "code" || s.kind === "report") {
      return `<li><b>${s.kind}</b> <span class="mono">${esc(s.path)}</span> @ <span class="mono">${esc(s.commit)}</span>${s.modified ? ' <span class="badge fail">modified in working copy</span>' : ""}</li>`;
    }
    return `<li><b>data</b> <span class="mono">${esc(s.path)}</span> ${s.sha256 ? `sha256 <span class="mono">${esc(s.sha256)}…</span> (manifest.csv)` : `<i>${esc(s.note || "")}</i>`}</li>`;
  }).join("");
  return `<details class="card sources" open><summary>Where these numbers came from (HEAD <span class="mono">${esc(j.head || "")}</span>)</summary><ul>${items}</ul></details>`;
}
function unavailable(list) {
  if (!list || !list.length) return "";
  return `<div class="banner info"><b>Not available from existing code (not computed here):</b><ul class="unavail">${list.map((u) => `<li>${esc(u)}</li>`).join("")}</ul></div>`;
}
function provBadge(p) {
  return p === "real" ? '<span class="badge real">REAL</span>' : '<span class="badge synthetic">SYNTHETIC</span>';
}
function errorCard(j) { return `<div class="banner warn"><b>Refused / error:</b> ${esc(j.error)}</div>${sourcesBlock(j)}`; }
function kv(rows) { return `<table class="kv">${rows.map(([k, v]) => `<tr><td>${esc(k)}</td><td>${v}</td></tr>`).join("")}</table>`; }

// Draw a canvas whenever it has a size (screens loaded while hidden have width 0).
function whenSized(c, draw) {
  new ResizeObserver(() => { if (c.clientWidth > 0) draw(); }).observe(c);
}

// ---------- trace plot (rendering only) ----------
function plotTrace(trace, fs, opts = {}) {
  const c = document.createElement("canvas");
  const H = opts.height || 150, lanes = opts.windows ? 2 : 0, laneH = 9;
  c.style.height = (H + lanes * (laneH + 3) + 18) + "px";
  whenSized(c, () => {
    const W = c.clientWidth * devicePixelRatio, Ht = c.clientHeight * devicePixelRatio;
    c.width = W; c.height = Ht;
    const g = c.getContext("2d"); g.scale(devicePixelRatio, devicePixelRatio);
    const w = c.clientWidth, n = trace.length, dur = n / fs;
    let lo = Infinity, hi = -Infinity;
    for (const v of trace) { if (v < lo) lo = v; if (v > hi) hi = v; }
    if (hi === lo) { hi += 1; lo -= 1; }
    const y = (v) => 4 + (H - 8) * (1 - (v - lo) / (hi - lo));
    const xs = (t) => (t / dur) * w;
    if (opts.holds) {
      g.fillStyle = css("--bad") + "33";
      for (const [a, b] of opts.holds) g.fillRect(xs(a), 0, Math.max(1, xs(b) - xs(a)), H);
    }
    g.strokeStyle = css("--trace"); g.lineWidth = 1; g.beginPath();
    for (let px = 0; px < w; px++) {
      const i0 = Math.floor((px / w) * n), i1 = Math.max(i0 + 1, Math.floor(((px + 1) / w) * n));
      let mn = Infinity, mx = -Infinity;
      for (let i = i0; i < i1 && i < n; i++) { const v = trace[i]; if (v < mn) mn = v; if (v > mx) mx = v; }
      g.moveTo(px + 0.5, y(mx)); g.lineTo(px + 0.5, y(mn));
    }
    g.stroke();
    if (opts.windows) {
      opts.windows.forEach((win, k) => {
        const top = H + 3 + (k % 2) * (laneH + 3);
        const col = win.calibration ? css("--calib") : (win.scored ? css("--scored") : css("--excluded"));
        g.fillStyle = col + (win.scored || win.calibration ? "cc" : "66");
        g.fillRect(xs(win.t0), top, Math.max(2, xs(win.t0 + opts.winS) - xs(win.t0) - 1), laneH);
        if (!win.scored) { g.strokeStyle = css("--bad"); g.beginPath(); g.moveTo(xs(win.t0), top); g.lineTo(xs(win.t0 + opts.winS), top + laneH); g.stroke(); }
      });
    }
    g.fillStyle = css("--muted"); g.font = "11px system-ui";
    const yAxis = H + lanes * (laneH + 3) + 14;
    for (let k = 0; k <= 4; k++) { const t = (dur * k) / 4; g.fillText(t.toFixed(0) + " s", Math.min(w - 30, xs(t)), yAxis); }
  });
  return c;
}

// ---------- 1 Signal ----------
async function loadSignal() {
  const el = $("#signal"); el.innerHTML = "<p class='muted'>Loading…</p>";
  const ds = $("#ds").value;
  const q = ds === "gdf" ? `file=${encodeURIComponent($("#gdf").value)}` : `subject=${$("#subj").value}`;
  const j = await api(`/api/signal?dataset=${ds}&${q}`);
  if (!j.ok) { el.innerHTML = errorCard(j); return; }
  el.innerHTML = `<h2>Signal ${provBadge("real")}</h2>
    <p class="muted">Real recordings: raw files hashed in manifest.csv (see sources).</p>${(j.notes || []).map((n) => `<p class="muted">${esc(n)}</p>`).join("")}${unavailable(j.unavailable)}<div id="sigTraces"></div>`;
  const box = $("#sigTraces");
  for (const t of j.traces) {
    const card = document.createElement("div"); card.className = "card";
    card.innerHTML = `<div class="row"><b>${esc(t.label)}</b><span class="muted">sample rate ${fmt(t.fs, 0)} Hz · duration ${t.duration_s !== null && t.duration_s !== undefined ? fmt(t.duration_s, 1) + " s" : "—"} · ${t.n_samples.toLocaleString()} samples</span></div>`;
    card.appendChild(plotTrace(t.trace, t.fs, { height: ds === "sam40" ? 60 : 150 }));
    box.appendChild(card);
  }
  if (ds === "gdf") box.insertAdjacentHTML("beforeend", gdfQuality(j));
  el.insertAdjacentHTML("beforeend", sourcesBlock(j));
  const btn = $("#runGate"); if (btn) btn.onclick = async () => {
    btn.disabled = true; btn.textContent = "Running load_gdf.load_recording…";
    await api(`/api/gate?file=${encodeURIComponent($("#gdf").value)}`, { method: "POST" });
    loadSignal();
  };
}
function gdfQuality(j) {
  const r = j.quality_report;
  if (!r) return `<div class="card"><button id="runGate">Run gate (load_gdf.load_recording)</button></div>`;
  const gate = r.passed ? '<span class="badge pass">PASSED</span>' : '<span class="badge fail">REFUSED</span>';
  const segs = r.segments.map((s) => `<tr><td>${fmt(s.start_s, 0)}–${fmt(s.end_s, 0)} s</td><td>${(s.held_fraction * 100).toFixed(1)}%</td><td>${s.rail_fraction !== undefined ? (s.rail_fraction * 100).toFixed(2) + "%" : "—"}</td></tr>`).join("");
  return `<div class="card"><h3>Quality report (reports/gdf_quality) ${gate}</h3>
    ${kv([["Held-sample fraction, overall", `<b>${(r.held_fraction_overall * 100).toFixed(1)}%</b> (${fmt(r.held_fraction_overall, 4)}) against the ${(r.held_threshold * 100).toFixed(0)}% threshold`],
          ["Effective sample rate", `${fmt(r.effective_sample_rate_hz, 1)} Hz of ${r.header_fs}`],
          ["Duration", `${fmt(r.duration_s, 1)} s (${r.samples.toLocaleString()} samples)`],
          ["Rail saturation, overall (reported, not gated)", r.rail_fraction_overall !== undefined ? `${(r.rail_fraction_overall * 100).toFixed(2)}% (${r.rail_low_count} at ${r.rail_values[0]}, ${r.rail_high_count} at ${r.rail_values[1]})` : "—"],
          ["Windows", r.window_count]])}
    <h3>Per 10 s segment</h3><table><tr><th>Segment</th><th>Held</th><th>Rail</th></tr>${segs}</table></div>`;
}

// ---------- 2 Preprocessing ----------
async function loadPre() {
  const el = $("#pre"); el.innerHTML = "<p class='muted'>Loading…</p>";
  const ds = $("#ds").value;
  const q = ds === "gdf" ? `file=${encodeURIComponent($("#gdf").value)}` : `subject=${$("#subj").value}`;
  const j = await api(`/api/preprocess?dataset=${ds}&${q}`);
  if (!j.ok) { el.innerHTML = errorCard(j); return; }
  let html = `<h2>Preprocessing ${provBadge("real")}</h2>`;
  if (j.geometry) html += `<p class="muted">Geometry from src/preprocess.py: windows ${j.geometry.WIN_S} s, step ${j.geometry.STEP_S} s, at ${j.geometry.TARGET_FS} Hz. Calibration stretch: first ${j.geometry.CALIB_S} s of the first rest recording (baseline_bandpower.CALIB_S).</p>`;
  html += `<p class="legend"><span><i class="sw" style="background:var(--calib)"></i>calibration window</span><span><i class="sw" style="background:var(--excluded)"></i>excluded (overlaps the calibration stretch)</span><span><i class="sw" style="background:var(--scored)"></i>scored</span></p>`;
  html += unavailable(j.unavailable);
  if (j.refused) html += `<div class="banner warn"><b>Gate refused:</b> held-sample fraction ${(j.refused.held_fraction_overall * 100).toFixed(1)}% (${fmt(j.refused.held_fraction_overall, 4)}) exceeds ${(j.refused.held_threshold * 100).toFixed(0)}%. No windows.</div>`;
  (j.notes || []).forEach((n) => html += `<p class="muted">${esc(n)}</p>`);
  el.innerHTML = html + `<div id="preTraces"></div>`;
  const box = $("#preTraces");
  if (j.traces && j.windows && ds === "eegmat") {
    j.traces.forEach((t) => {
      const wins = j.windows.t_start.map((t0, k) => ({ t0, phase: j.windows.phase[k], calibration: j.windows.calibration[k], scored: j.windows.scored[k] })).filter((w) => w.phase === t.phase);
      const card = document.createElement("div"); card.className = "card";
      card.innerHTML = `<b>${esc(t.label)}</b> <span class="muted">200 Hz after the 0.5 Hz high-pass · window flags from evaluation.scored_split, drawn in two lanes because windows overlap by 50%</span>`;
      card.appendChild(plotTrace(t.trace, t.fs, { windows: wins, winS: j.geometry.WIN_S }));
      box.appendChild(card);
    });
  } else if (j.traces && j.windows && ds === "sam40") {
    j.traces.forEach((t, k) => {
      const calib = j.windows.calibration[k], scored = j.windows.scored[k];
      const tag = calib ? '<span class="badge" style="background:var(--calib);color:#000">calibration (excluded)</span>' : (scored ? '<span class="badge" style="background:var(--scored);color:#fff">scored</span>' : '<span class="badge fail">excluded</span>');
      const card = document.createElement("div"); card.className = "card";
      card.innerHTML = `<b>${esc(t.label)}</b> ${tag}`;
      card.appendChild(plotTrace(t.trace, t.fs, { height: 50 }));
      box.appendChild(card);
    });
  }
  el.insertAdjacentHTML("beforeend", sourcesBlock(j));
}

// ---------- 3 Features ----------
async function loadFeat(row) {
  const el = $("#feat"); el.innerHTML = "<p class='muted'>Loading…</p>";
  const ds = $("#ds").value;
  const j = await api(`/api/features?dataset=${ds}&subject=${$("#subj").value}${row !== undefined ? `&row=${row}` : ""}`);
  if (!j.ok) { el.innerHTML = `<h2>Features</h2>` + errorCard(j); return; }
  const w = j.window;
  const status = w.calibration ? "calibration window (not scored)" : (w.scored ? "scored" : "excluded (overlaps calibration stretch)");
  const opts = j.rows.map((r) => `<option value="${r}" ${r === j.row ? "selected" : ""}>row ${r}</option>`).join("");
  const bp = j.band_power;
  const maxRel = 1;
  const bars = bp.names.map((n, k) => n.startsWith("rel_")
    ? `<tr><td>${n}</td><td class="mono">${fmt(bp.raw[k], 4)}</td><td><div style="background:var(--band);height:10px;width:${(bp.raw[k] / maxRel) * 240}px"></div></td><td class="mono">${fmt(bp.calibrated[k], 4)}</td></tr>`
    : `<tr><td>${n}</td><td class="mono">${fmt(bp.raw[k], 4)}</td><td></td><td class="mono">${fmt(bp.calibrated[k], 4)}</td></tr>`).join("");
  el.innerHTML = `<h2>Features ${provBadge("real")}</h2>
    <div class="row"><label>Window <select id="rowSel">${opts}</select></label>
      <span class="muted">t_start ${fmt(w.t_start, 1)} s · phase ${w.phase} · ${status}</span></div>
    <div class="card"><h3>Band power (baseline_bandpower.band_features, Welch 2 s)</h3>
      <table><tr><th>Feature</th><th>Value</th><th></th><th>Calibration-normalised (baseline_normalise)</th></tr>${bars}</table></div>
    <div class="card"><h3>REVE (frozen, reve-base)</h3>
      ${kv([["Pooled embedding dimension", `${j.reve.pooled_dim} (column count of the committed embedding file)`],
            ["Flat embedding dimension", `${j.reve.flat_dim}`],
            ["Patch count", j.reve.patches !== null ? `${j.reve.patches} patches × ${j.reve.patch_dim} dims <span class="badge" style="background:var(--calib);color:#000">READ FROM LOG, NOT COMPUTED</span><br><span class="muted">${esc(j.reve.patches_source)}</span>` : "not available"],
            ["Extraction log line", `<span class="mono">${esc(j.reve.log_line || "")}</span>`]])}
      ${j.reve.vector ? "" : `<p class="muted">${esc(j.reve.vector_note)}</p>`}
      <div id="vec"></div></div>
    ${(j.notes || []).map((n) => `<p class="muted">${esc(n)}</p>`).join("")}`;
  if (j.reve.vector) {
    const c = document.createElement("canvas"); c.style.height = "70px"; $("#vec").appendChild(c);
    const v = j.reve.vector;
    whenSized(c, () => {
      c.width = c.clientWidth * devicePixelRatio; c.height = 70 * devicePixelRatio;
      const g = c.getContext("2d"); g.scale(devicePixelRatio, devicePixelRatio);
      const w = c.clientWidth; let lo = Math.min(...v), hi = Math.max(...v);
      g.fillStyle = css("--reve");
      v.forEach((x, k) => { const y0 = 35, y1 = 35 - (x / Math.max(Math.abs(lo), Math.abs(hi))) * 33; g.fillRect((k / v.length) * w, Math.min(y0, y1), Math.max(1, w / v.length), Math.abs(y1 - y0)); });
    });
    $("#vec").insertAdjacentHTML("afterbegin", `<p class="muted">This window's pooled embedding (calibration mode), ${v.length} values, from the committed file:</p>`);
  }
  el.insertAdjacentHTML("beforeend", sourcesBlock(j));
  $("#rowSel").onchange = (e) => loadFeat(+e.target.value);
}

// ---------- 4 Results ----------
const NAMES = { eegmat_binary: "EEGMAT binary", eegmat_three: "EEGMAT three-class", sam40_binary: "SAM 40 binary", sam40_tertiles_task: "SAM 40 tertiles (task only)" };
async function loadResults() {
  const el = $("#results"); el.innerHTML = "<p class='muted'>Loading…</p>";
  const j = await api("/api/results");
  if (!j.ok) { el.innerHTML = errorCard(j); return; }
  const cell = (m) => m ? `<b>${fmt(m.bal)}</b> ± ${fmt(m.bal_sd)} [${fmt(m.ci_lo)}–${fmt(m.ci_hi)}] / ${fmt(m.mf1)}` : "—";
  const rows = j.rows.map((r) => `<tr><td>${NAMES[r.condition]}</td><td class="mono">${fmt(r.chance)}</td><td>${cell(r.band_power)}</td><td>${cell(r.reve)}</td><td>${cell(r.eegnet)}</td></tr>`).join("");
  el.innerHTML = `<h2>Results ${provBadge("real")} <span class="muted" style="font-weight:400">committed, not recomputed</span></h2>
    ${(j.notes || []).map((n) => `<p class="muted">${esc(n)}</p>`).join("")}
    <div class="card"><table><tr><th>Condition</th><th>Chance</th><th>Band power</th><th>REVE pooled</th><th>EEGNet</th></tr>${rows}</table>
    <p class="muted">Balanced accuracy mean ± SD [95% CI] / macro-F1.</p></div>
    <div class="card"><p class="legend"><span><i class="sw" style="background:var(--band)"></i>band power</span><span><i class="sw" style="background:var(--reve)"></i>REVE</span><span><i class="sw" style="background:var(--eegnet)"></i>EEGNet</span><span><i class="sw" style="background:var(--chance)"></i>chance (dashed)</span></p><div id="resChart"></div></div>`;
  const c = document.createElement("canvas"); c.style.height = (j.rows.length * 70 + 30) + "px"; $("#resChart").appendChild(c);
  whenSized(c, () => {
    c.width = c.clientWidth * devicePixelRatio; c.height = c.clientHeight * devicePixelRatio;
    const g = c.getContext("2d"); g.scale(devicePixelRatio, devicePixelRatio);
    const L = 190, w = c.clientWidth - L - 20, x = (v) => L + v * w;
    g.font = "12px system-ui"; g.fillStyle = css("--muted");
    for (let t = 0; t <= 1.0001; t += 0.1) { g.fillText(t.toFixed(1), x(t) - 8, j.rows.length * 70 + 22); g.strokeStyle = css("--line"); g.beginPath(); g.moveTo(x(t), 0); g.lineTo(x(t), j.rows.length * 70); g.stroke(); }
    j.rows.forEach((r, i) => {
      const top = i * 70; g.fillStyle = css("--ink"); g.fillText(NAMES[r.condition], 4, top + 36);
      g.strokeStyle = css("--chance"); g.setLineDash([5, 4]); g.lineWidth = 2; g.beginPath(); g.moveTo(x(r.chance), top + 6); g.lineTo(x(r.chance), top + 64); g.stroke(); g.setLineDash([]);
      [["band_power", "--band"], ["reve", "--reve"], ["eegnet", "--eegnet"]].forEach(([k, col], m) => {
        const v = r[k]; if (!v) return; const y = top + 18 + m * 17;
        g.strokeStyle = css(col); g.fillStyle = css(col); g.lineWidth = 2;
        g.beginPath(); g.moveTo(x(v.ci_lo), y); g.lineTo(x(v.ci_hi), y); g.stroke();
        g.beginPath(); g.arc(x(v.bal), y, 4, 0, 7); g.fill();
      });
    });
  });
  el.insertAdjacentHTML("beforeend", sourcesBlock(j));
}

// ---------- 5 BP ----------
async function loadBP(e) {
  if (e) e.preventDefault();
  const out = $("#bpOut"); out.innerHTML = "<p class='muted'>Running the BP pipeline (fusion refits model A in every fold; a few seconds)…</p>";
  const q = new URLSearchParams({ csv: $("#bpCsv").value, sheet_start_s: $("#a1").value, gdf_start_s: $("#a2").value, sheet_end_s: $("#a3").value, gdf_end_s: $("#a4").value });
  const j = await api(`/api/bp?${q}`);
  if (!j.ok) { out.innerHTML = errorCard(j); return; }
  const synth = j.provenance !== "real";
  const table = (rows, cols) => `<table><tr>${cols.map((c) => `<th>${c}</th>`).join("")}</tr>${rows.map((r) => `<tr>${cols.map((c) => `<td class="mono">${typeof r[c] === "number" ? fmt(r[c], Number.isInteger(r[c]) ? 0 : 2) : esc(r[c] ?? "—")}</td>`).join("")}</tr>`).join("")}</table>`;
  const ar = j.anchor_report;
  let html = `<h2>BP ${provBadge(j.provenance)}</h2>`;
  if (synth) html += `<div class="synth-hero"><div class="synth-title">SYNTHETIC DATA — NOT A RESULT</div><div class="synth-body">${esc(j.csv)} is not hashed in manifest.csv, so the provenance gate tags it synthetic. The window grid and the A/C cohort are synthetic too. Every number on this screen proves the code path only; the reporting functions refuse to produce an interval from it.</div></div>`;
  (j.notes || []).forEach((n) => html += `<p class="muted">${esc(n)}</p>`);
  html += `<div class="card"><h3>Two-anchor drift correction (sheet.anchor_report)</h3>${kv([["Scale (GDF s per sheet s)", fmt(ar.scale, 6)], ["Offset", `${fmt(ar.offset_s, 3)} s`], ["Drift over session", ar.drift_s === null ? "single anchor: offset only" : `${fmt(ar.drift_s, 3)} s (${fmt(ar.drift_ppm, 0)} ppm)`], ["Accepted (|drift| ≤ 2 s)", ar.accept ? '<span class="badge pass">yes</span>' : '<span class="badge fail">no</span>']])}</div>`;
  html += `<div class="card"><h3>Parsed readings (sheet.transcribe_sheet → covariates.validate_readings)</h3>${table(j.readings, ["checkpoint", "status", "cuff_start_s", "display_s", "reading_time_s", "systolic", "diastolic", "pulse", "map", "pp", "usable", "late", "is_repeat", "rpt_conflict", "rpt_unresolved"])}
    <h3>Status counts (covariates.reading_status_counts)</h3>${kv(Object.entries(j.status_counts).map(([k, v]) => [k, v]))}</div>`;
  html += `<div class="card"><h3>Baseline (compute_baselines) and covariates (compute_deltas)</h3>${table(j.baselines, ["subject", "session", "n_baseline", "map_base", "pp_base", "pulse_base", "baseline_spread_sbp", "baseline_single"])}<br>${table(j.deltas, ["checkpoint", "usable", "has_baseline", "d_map", "d_pp", "d_pulse"])}
    <p class="muted">Sessions with no usable baseline (excluded from B and C, counted): ${j.no_baseline_sessions.length}</p></div>`;
  html += `<div class="card"><h3>Observed vs unobserved windows (build_window_covariates; window grid ${provBadge(j.window_provenance)})</h3>
    <p>${j.n_observed} of ${j.n_windows} windows carry a BP observation (covariates.observed_only).</p>
    <p class="legend"><span><i class="sw" style="background:var(--scored)"></i>observed</span><span><i class="sw" style="background:var(--calib)"></i>unobserved: carries BL1/BL2 (near-zero by construction)</span><span><i class="sw" style="background:var(--excluded)"></i>unobserved: no fresh reading</span></p><div id="bpWin"></div></div>`;
  for (const [lab, cmp] of Object.entries(j.comparison)) {
    html += `<div class="card"><h3>A vs C, ${lab === "y_three" ? "three-class (self-rated)" : "binary task vs rest"} ${provBadge(cmp.provenance)} <span class="muted" style="font-weight:400">synthetic cohort of ${j.cohort_subjects} subjects, fusion.loso_compare</span></h3>
      <p><b>Selected α per fold</b> (${esc(cmp.alpha_convention)}): ${Object.entries(cmp.alpha_distribution).map(([a, n]) => `α=${a}: ${n}`).join(", ")}</p>
      <p class="muted">${esc(cmp.replication_note)}</p>
      ${table(cmp.per_subject, ["subject", "n_windows", "n_bp_observed", "b_identified", "alpha_eeg", "bal_acc_A", "bal_acc_C", "macro_f1_A", "macro_f1_C", "delta_CA"])}
      <div class="banner ${cmp.reporting_gate ? "synthetic" : "info"}"><b>Reporting path (fusion.paired_bootstrap_ci):</b> ${cmp.reporting_gate ? esc(cmp.reporting_gate) : "accepted"}</div></div>`;
  }
  out.innerHTML = html + sourcesBlock(j);
  // window timeline
  const c = document.createElement("canvas"); c.style.height = "40px"; $("#bpWin").appendChild(c);
  whenSized(c, () => {
    c.width = c.clientWidth * devicePixelRatio; c.height = 40 * devicePixelRatio;
    const g = c.getContext("2d"); g.scale(devicePixelRatio, devicePixelRatio);
    const end = j.windows[j.windows.length - 1].win_end_s, w = c.clientWidth;
    j.windows.forEach((r, k) => {
      g.fillStyle = r.bp_missing === 0 ? css("--scored") : (r.bl_carried ? css("--calib") : css("--excluded"));
      g.fillRect((r.win_start_s / end) * w, (k % 2) * 16, Math.max(2, ((r.win_end_s - r.win_start_s) / end) * w - 1), 13);
    });
  });
}

// ---------- wiring ----------
const LOADERS = { signal: loadSignal, pre: loadPre, feat: () => loadFeat(), results: loadResults, bp: () => loadBP() };
function show(tab) {
  history.replaceState(null, "", "#" + tab);
  document.querySelectorAll("nav button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  document.querySelectorAll(".screen").forEach((s) => s.classList.toggle("active", s.id === tab));
  if (!state.loaded[tab]) { state.loaded[tab] = true; LOADERS[tab](); }
}
function fillSubjects() {
  const ds = $("#ds").value;
  $("#subjWrap").hidden = ds === "gdf"; $("#gdfWrap").hidden = ds !== "gdf";
  const subs = ds === "sam40" ? state.cfg.sam40_subjects : state.cfg.eegmat_subjects;
  const def = ds === "sam40" ? state.cfg.defaults.sam40_subject : state.cfg.defaults.subject;
  $("#subj").innerHTML = subs.map((s) => `<option ${s === def ? "selected" : ""}>${s}</option>`).join("");
}
function reload() { state.loaded = { results: state.loaded.results, bp: state.loaded.bp }; const cur = $("nav button.active").dataset.tab; state.loaded[cur] = false; show(cur); }

async function init() {
  state.cfg = await api("/api/config");
  const d = state.cfg.defaults;
  $("#head").textContent = `HEAD ${state.cfg.head}${state.cfg.head_modified ? " (working copy modified)" : ""}`;
  $("#gdf").innerHTML = state.cfg.gdf_files.map((f) => `<option ${f === d.gdf ? "selected" : ""}>${f}</option>`).join("");
  $("#ds").value = d.dataset; fillSubjects();
  $("#bpCsv").value = d.bp_csv; $("#a1").value = d.anchors.sheet_start_s; $("#a2").value = d.anchors.gdf_start_s; $("#a3").value = d.anchors.sheet_end_s; $("#a4").value = d.anchors.gdf_end_s;
  $("#ds").onchange = () => { fillSubjects(); reload(); };
  $("#subj").onchange = reload; $("#gdf").onchange = reload;
  $("#bpForm").onsubmit = (e) => { state.loaded.bp = true; loadBP(e); };
  document.querySelectorAll("nav button").forEach((b) => b.onclick = () => show(b.dataset.tab));
  if (state.cfg.demo) {
    $("#demoBar").hidden = false;
    for (const tab of ["signal", "pre", "feat", "results", "bp"]) { state.loaded[tab] = true; await LOADERS[tab](); }
  }
  const start = location.hash.slice(1);
  show(LOADERS[start] ? start : "signal");
}
init();
