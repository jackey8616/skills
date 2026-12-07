// The benchmark dashboard. Reads bench.db with sql.js, in the browser, and
// shows each benchmark run's two rates, kept apart and never as one figure:
// the complete rate, the share of runs that reached a case's outcome with no
// skill loaded, first; then the follow rate, how well the skill's graders say
// its instructions were followed. A rate leaves out the runs that errored, and
// the error count is shown beside it.
//
// The page, top to bottom: a card per skill charting both rates across every
// benchmark run, a line per model, a triangle for the complete rate and a
// square for the follow rate; the complete rate section and the follow rate
// section, which show the skill whose card is chosen, one at a time, since
// figures of different skills aren't comparable, each model's latest
// benchmark run side by side, whatever its vendor, when they ran at the same
// commit; and every benchmark run. A case opens into rows under it: for the
// follow rate each grader's passes, its description a dialog away; for the
// complete rate its outcome, reached, missed and errored; and for both its
// tokens and time per run, cached and in all.
//
// No build step: plain JS, sql.js from a pinned CDN URL, its WASM fetched from
// the same version with an SRI check. The page is built as one HTML string, so
// node can test what it shows (site/app.test.js) with no DOM.
"use strict";

// The same version as sql-wasm.js in index.html.
const WASM = { url: "https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/sql-wasm.wasm", integrity: "sha384-6ZuuATBQILaZsPJlJK3qnWdqkbq+uewAZt7SZG+qToG8hZJu8u88xg2ipZi99uOA" };

const VENDORS = { claude: "Claude Code", codex: "Codex" };
const REPO = "https://github.com/jackey8616/skills";

// A grader's file in the repo, at the commit its description was read from.
function graderUrl(commit, skill, caseName, grader) {
  const path = ["skills", skill, "tests", "evals", caseName, "graders", `${grader}.md`].map(encodeURIComponent).join("/");
  return `${REPO}/blob/${encodeURIComponent(commit)}/${path}`;
}
const vendorName = (v) => VENDORS[v] || v;

// ---- Reading the database ----------------------------------------------------

// The rows of a query, as objects in the columns' order. db is a sql.js
// Database, or anything with the same exec.
function rows(db, sql) {
  const r = db.exec(sql);
  if (!r.length) return [];
  const { columns, values } = r[0];
  return values.map((v) => Object.fromEntries(columns.map((c, i) => [c, v[i]])));
}

// The number of benchmark runs in a database, null without the table.
function countRuns(db) {
  try {
    const r = db.exec("SELECT count(*) FROM benchmark_runs");
    return r.length ? Number(r[0].values[0][0]) : 0;
  } catch (e) {
    return null;
  }
}

const RESULT_TABLES = ["complete_results", "follow_results", "graders"];

// Everything the page shows: { runs, complete, follow, graders, missing }.
// runs is null with no benchmark_runs table; missing names each result table
// the database lacks, whose rows are then [].
function loadData(db) {
  const tables = new Set(rows(db, "SELECT name FROM sqlite_master WHERE type = 'table'").map((r) => r.name));
  if (!tables.has("benchmark_runs")) return { runs: null, complete: [], follow: [], graders: [], missing: [] };
  const missing = RESULT_TABLES.filter((t) => !tables.has(t));
  const read = (t, order) => (tables.has(t) ? rows(db, `SELECT * FROM ${t} ORDER BY ${order}`) : []);
  return {
    runs: rows(db, "SELECT * FROM benchmark_runs ORDER BY id"),
    complete: read("complete_results", "benchmark_run_id, skill, case_name"),
    follow: read("follow_results", "benchmark_run_id, skill, case_name"),
    graders: read("graders", "benchmark_run_id, skill, case_name, position"),
    missing,
  };
}

// What the status line says.
function statusText(data) {
  const count = data && data.runs ? data.runs.length : 0;
  if (!count) return "No data yet: no benchmark run is recorded.";
  let text = `${count} benchmark run${count === 1 ? " is" : "s are"} recorded.`;
  if (data.missing && data.missing.length) {
    const names = data.missing.map((t) => `${t}`);
    text += ` The database has no ${names.join(", no ")} table${names.length === 1 ? "" : "s"}, so the figures it would hold aren't shown.`;
  }
  return text;
}

// ---- Figures -----------------------------------------------------------------

const modelKey = (run) => `${run.vendor}\u0000${run.model}`;
const modelLabel = (run) => `${run.model} (${vendorName(run.vendor)})`;

// A complete rate over rows of complete_results, pooled: reached / (runs - errors).
function completeFigure(rs) {
  const reached = rs.reduce((n, r) => n + r.reached, 0);
  const runs = rs.reduce((n, r) => n + r.runs, 0);
  const errors = rs.reduce((n, r) => n + r.errors, 0);
  return { reached, runs, errors, rate: runs - errors > 0 ? reached / (runs - errors) : null };
}

// A follow rate over rows of follow_results: the runs passing every grader,
// pooled, passes / (runs - errors), and the mean of the rows' scores.
function followFigure(rs) {
  const passes = rs.reduce((n, r) => n + r.passes, 0);
  const runs = rs.reduce((n, r) => n + r.runs, 0);
  const errors = rs.reduce((n, r) => n + r.errors, 0);
  const scores = rs.map((r) => r.score).filter((s) => s != null);
  return {
    passes, runs, errors,
    rate: runs - errors > 0 ? passes / (runs - errors) : null,
    score: scores.length ? scores.reduce((a, s) => a + s, 0) / scores.length : null,
  };
}

// Each model's latest benchmark run: its highest id not partial, else its
// newest partial one. In id order.
function latestRuns(runs) {
  const byModel = new Map();
  for (const r of runs) {
    if (!byModel.has(modelKey(r))) byModel.set(modelKey(r), []);
    byModel.get(modelKey(r)).push(r);
  }
  const out = [];
  for (const mine of byModel.values()) {
    const done = mine.filter((r) => !r.partial);
    out.push(done.length ? done[done.length - 1] : mine[mine.length - 1]);
  }
  return out.sort((a, b) => a.id - b.id);
}

// The shown runs in blocks of runs set side by side: the same commit, whatever
// the vendor or CLI version. Newest block first, its runs in id order.
function compareBlocks(shown) {
  const blocks = new Map();
  for (const r of shown) {
    const k = r.commit_sha;
    if (!blocks.has(k)) blocks.set(k, { commit: r.commit_sha, runs: [] });
    blocks.get(k).runs.push(r);
  }
  return [...blocks.values()].sort((a, b) => b.runs[b.runs.length - 1].id - a.runs[a.runs.length - 1].id);
}

const uniq = (xs) => [...new Set(xs)];
const skillsOf = (rs) => uniq(rs.map((r) => r.skill)).sort();
const casesOf = (rs, skill) => uniq(rs.filter((r) => r.skill === skill).map((r) => r.case_name)).sort();

// A skill card's chart: every benchmark run is a slot on the x-axis, in id
// order, and each model a line through its own runs. A run that didn't measure
// the skill, or whose rate has nothing to divide by, has no point, and breaks
// the line there. Returns { slots, series: [{ model, label, points, segments }] },
// points [{ run, slot, value, partial }], segments arrays of points to join.
function cardSeries(runs, resultRows, skill, figure) {
  const slots = [...runs].sort((a, b) => a.id - b.id);
  const models = uniq(slots.map(modelKey));
  const series = [];
  for (const m of models) {
    const points = [];
    const segments = [];
    let seg = [];
    slots.forEach((run, slot) => {
      if (modelKey(run) !== m) return;
      const rs = resultRows.filter((r) => r.benchmark_run_id === run.id && r.skill === skill);
      const f = rs.length ? figure(rs) : null;
      const value = f ? f.rate : null;
      if (value == null) {
        if (seg.length) segments.push(seg);
        seg = [];
        return;
      }
      const p = { run: run.id, slot, value, partial: !!run.partial,
        count: f.reached != null ? f.reached : f.passes, of: f.runs - f.errors, errors: f.errors };
      points.push(p);
      seg.push(p);
    });
    if (seg.length) segments.push(seg);
    const run = slots.find((r) => modelKey(r) === m);
    if (points.length) series.push({ model: m, label: modelLabel(run), points, segments });
  }
  return { slots, series };
}

// Both of a skill's charts, the complete rate first; complete is null for a
// skill no run measured with an outcome check.
function skillCard(data, skill) {
  const hasComplete = data.complete.some((r) => r.skill === skill);
  return {
    skill,
    complete: hasComplete ? cardSeries(data.runs, data.complete, skill, completeFigure) : null,
    follow: cardSeries(data.runs, data.follow, skill, followFigure),
  };
}

// ---- Rendering ---------------------------------------------------------------

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);
const slug = (s) => String(s).replace(/[^A-Za-z0-9_-]/g, "-");
const num = (v) => (v == null ? "–" : Number(v).toLocaleString("en-US"));
const PARTIAL = '<span class="partial-mark" title="A partial benchmark run: a run errored, or a case is short of its runs">partial</span>';

function duration(s) {
  if (s == null) return "–";
  if (s < 120) return `${Math.round(s)} s`;
  return `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`;
}

function runLabel(run) {
  return `#${run.id} ${run.model} (${vendorName(run.vendor)}), ${String(run.started_at).slice(0, 10)}, ` +
    `commit ${String(run.commit_sha).slice(0, 7)}, ${run.cli_version}`;
}

// Model colours: --model-1 to --model-8 in style.css, in the order of each
// model's first benchmark run; a ninth on folds into the secondary text colour.
function colorsOf(runs) {
  const models = uniq([...runs].sort((a, b) => a.id - b.id).map(modelKey));
  return new Map(models.map((m, i) => [m, i < 8 ? `var(--model-${i + 1})` : "var(--text-secondary)"]));
}

function runHeader(run) {
  return `<th scope="col" class="run" data-run="${run.id}"${run.partial ? ' data-partial="1"' : ""}>` +
    `<span class="model">${esc(modelLabel(run))}</span>${run.partial ? PARTIAL : ""}` +
    `<span class="sub">#${run.id}, ${esc(String(run.started_at).slice(0, 10))}, ${esc(run.cli_version)}</span></th>`;
}

const attrs = (o) => Object.entries(o).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("");

function completeCell(run, skill, caseName, rs) {
  const a = attrs({ figure: "complete", run: run.id, skill, case: caseName }) + (run.partial ? ' data-partial="1"' : "");
  if (!rs.length) return `<td class="fig none"${a}>not run</td>`;
  const f = completeFigure(rs);
  return `<td class="fig"${a}><b>${pct(f.rate)}</b>${run.partial ? PARTIAL : ""}` +
    `<span class="sub">${f.reached} reached / ${f.runs} runs · ${f.errors} errored</span></td>`;
}

function followCell(run, skill, caseName, rs) {
  const a = attrs({ figure: "follow", run: run.id, skill, case: caseName }) + (run.partial ? ' data-partial="1"' : "");
  if (!rs.length) return `<td class="fig none"${a}>not run</td>`;
  const f = followFigure(rs);
  return `<td class="fig"${a}><b>${pct(f.score)}</b> score${run.partial ? PARTIAL : ""}<span class="sub">${pct(f.rate)} passed every grader: ` +
    `${f.passes} passed / ${f.runs} runs · ${f.errors} errored</span></td>`;
}

// A case's tokens and duration in each run, from its row of `rs`.
// A token count: in millions from a million, as "1.23 Mtokens", in
// thousands from a thousand, as "410.1 Ktokens", else as counted. A count that
// would round up to "1000.0 Ktokens" is written in millions.
function tokens(v) {
  if (v == null) return "–";
  if (v >= 999950) return `${(v / 1e6).toFixed(2)} Mtokens`;
  if (v >= 1000) return `${(v / 1e3).toFixed(1)} Ktokens`;
  return `${num(v)} tokens`;
}

// The rows that close a case's detail, a cell per run under that run's
// column: for the complete rate first its outcome, reached, missed and
// errored; then its tokens and time per run, the share of its input tokens
// that were cached, and its tokens and time in all. A per-run figure divides
// by the runs that reported it, usage_runs or timed_runs, so a run that
// reported none doesn't make the others look cheaper.
function statRows(kind, runs, rs, id) {
  const row = (suffix, label, cell, cls = "") => {
    const cells = runs.map((run) => {
      const r = rs.find((x) => x.benchmark_run_id === run.id);
      if (!r) return '<td class="stat none">not run</td>';
      return `<td class="stat" data-run="${run.id}">${cell(r)}</td>`;
    });
    return `<tr class="detail stat-row${cls}" id="${id}-${suffix}" hidden><th scope="row">${label}</th>${cells.join("")}</tr>`;
  };
  const per = (v, n) => (v == null || !n ? null : v / n);
  const rows = [];
  if (kind === "complete") {
    rows.push(row("outcome", "Outcome", (r) =>
      `${r.reached} reached · ${r.runs - r.reached - r.errors} missed · ${r.errors} errored`));
  }
  rows.push(row("per-run", "Per run", (r) => {
    const from = r.usage_runs !== r.runs || r.timed_runs !== r.runs
      ? `<br>tokens over ${r.usage_runs} runs, time over ${r.timed_runs}` : "";
    const inTok = per(r.input_tokens, r.usage_runs);
    const outTok = per(r.output_tokens, r.usage_runs);
    return `In ${tokens(inTok == null ? null : Math.round(inTok))} · Out ${tokens(outTok == null ? null : Math.round(outTok))}` +
      ` · ${duration(per(r.duration_seconds, r.timed_runs))}${from}`;
  }));
  rows.push(row("cache", "Cached input", (r) =>
    (r.input_tokens && r.cached_input_tokens != null ? `${pct(r.cached_input_tokens / r.input_tokens)} of input tokens` : "–")));
  rows.push(row("cost", "In all", (r) =>
    `In ${tokens(r.input_tokens)} (${tokens(r.cached_input_tokens)} cached) · Out ${tokens(r.output_tokens)}<br>` +
    `${duration(r.duration_seconds)} over ${r.runs} runs`, " cost-row"));
  return rows;
}

// A chip: a grader's type, or its weight when not 1.
const chip = (text) => `<span class="chip">${esc(text)}</span>`;

// A case's graders, in position order, a row each under the case, each run's
// passes under that run's column.
function graderRows(runs, graders, skill, caseName, id) {
  const mine = graders.filter((g) => g.skill === skill && g.case_name === caseName && runs.some((r) => r.id === g.benchmark_run_id));
  if (!mine.length) return [`<tr class="detail" id="${id}-none" hidden><td class="note" colspan="${runs.length + 1}">No grader recorded.</td></tr>`];
  const names = uniq([...mine].sort((a, b) => a.position - b.position || (a.grader < b.grader ? -1 : 1)).map((g) => g.grader));
  return names.map((name, i) => {
    const g0 = mine.find((g) => g.grader === name);
    const chips = chip(g0.type == null ? "type –" : g0.type) + (g0.weight !== 1 ? chip(`weight ${g0.weight}`) : "");
    const cells = runs.map((run) => {
      const g = mine.find((x) => x.grader === name && x.benchmark_run_id === run.id);
      const a = attrs({ figure: "grader", run: run.id, skill, case: caseName, grader: name }) + (run.partial ? ' data-partial="1"' : "");
      return g ? `<td class="fig"${a}>${g.passes}/${g.runs} passed</td>` : `<td class="fig none"${a}>not run</td>`;
    });
    // The description is long prose for whoever maintains the case: it stays
    // out of the row, and its button shows it in a dialog.
    const at = runs.find((r) => r.id === g0.benchmark_run_id);
    const details = g0.description
      ? `<button type="button" class="grader-details" aria-haspopup="dialog"${attrs({
        skill, case: caseName, grader: name, type: g0.type == null ? "–" : g0.type,
        commit: String(at.commit_sha).slice(0, 7), url: graderUrl(at.commit_sha, skill, caseName, name),
      })}>Details</button>` +
        `<div class="desc" hidden>${esc(g0.description)}</div>`
      : "";
    return `<tr class="detail grader-row" id="${id}-${i}" hidden><th scope="row"><div class="grader-head"><code>${esc(name)}</code>${chips}${details}</div></th>${cells.join("")}</tr>`;
  });
}

// One block's table of a rate: a row per skill, every case under it.
function rateTable(kind, block, data, anchors) {
  const runs = block.runs;
  const rs = kind === "complete" ? data.complete : data.follow;
  const all = kind === "complete" ? skillsOf(data.complete) : uniq([...skillsOf(data.follow), ...skillsOf(data.complete)]).sort();
  const cell = kind === "complete" ? completeCell : followCell;
  const mineOf = (run, skill, c) => rs.filter((r) => r.benchmark_run_id === run.id && r.skill === skill && (c === "" || r.case_name === c));
  const shownRs = rs.filter((r) => runs.some((run) => run.id === r.benchmark_run_id));
  const body = all.map((skill) => {
    const id = `${kind}-${slug(skill)}`;
    const idAttr = anchors.has(id) ? "" : ` id="${id}"`;
    anchors.add(id);
    const skillRow = `<tr class="skill"><th scope="row"${idAttr}>${esc(skill)} <span class="sub">all cases</span></th>` +
      `${runs.map((run) => cell(run, skill, "", mineOf(run, skill, ""))).join("")}</tr>`;
    const caseRows = casesOf(shownRs, skill).map((c) => {
      const caseRs = shownRs.filter((r) => r.skill === skill && r.case_name === c);
      // The case's detail is rows of the same table under it, shown by the
      // case's button: each grader's, under the run columns above, then its
      // outcome for the complete rate, and last its tokens and time. Its ids
      // name the block's commit: the same case is in every block.
      const id = `detail-${kind}-${String(block.commit).slice(0, 7)}-${slug(skill)}-${slug(c)}`;
      const rows = [...(kind === "follow" ? graderRows(runs, data.graders, skill, c, id) : []), ...statRows(kind, runs, caseRs, id)];
      const ids = rows.map((r) => r.match(/ id="([^"]+)"/)[1]).join(" ");
      return `<tr class="case"><th scope="row"><button type="button" class="case-toggle" aria-expanded="false" aria-controls="${ids}">` +
        `${esc(c)}</button></th>${runs.map((run) => cell(run, skill, c, mineOf(run, skill, c))).join("")}</tr>${rows.join("")}`;
    });
    return `<tbody data-skill="${esc(skill)}">${skillRow}${caseRows.join("")}</tbody>`;
  });
  if (!body.length) return '<p class="note">None recorded.</p>';
  const head = `<tr><th scope="col">Skill and case</th>${runs.map(runHeader).join("")}</tr>`;
  return `<table class="rates ${kind}"><thead>${head}</thead>${body.join("")}</table>`;
}

function blockHeading(block, blocks) {
  let html = `<h3>Commit <code>${esc(String(block.commit).slice(0, 7))}</code></h3>`;
  if (blocks.length > 1 && block.runs.length === 1) {
    html += `<p class="note alone">${esc(modelLabel(block.runs[0]))} is not set beside the other models: ` +
      "no other model's latest run shares its commit, and a different commit can change the cases.</p>";
  }
  return html;
}

function rateSection(kind, data, blocks) {
  const title = kind === "complete" ? "Complete rate" : "Follow rate";
  const lede = kind === "complete"
    ? "Runs that reached the case's outcome with no skill loaded, of the runs that didn't error. Only cases with an outcome check have one."
    : "The mean score of the case's graders, and runs that passed every grader, of the runs that didn't error. Open a case for its graders.";
  const anchors = new Set();
  const inner = blocks.map((b) => `<div class="block">${blockHeading(b, blocks)}${rateTable(kind, b, data, anchors)}</div>`).join("");
  // Filled in when a skill card is chosen: which skill the section shows, or
  // that it has none of that skill's figures. The section shows one skill at a
  // time: figures of different skills aren't comparable.
  const filter = '<div class="filter" hidden><p class="filter-text"></p><p class="filter-note note" hidden></p></div>';
  return `<section id="${kind}"><h2>${title}</h2><p class="note">${lede}</p>${filter}${inner}</section>`;
}

// Each rate's marker on a skill card, the complete rate first: a triangle for
// the complete rate, a square for the follow rate. The key above the cards
// names them, as it names each model's colour.
const RATES = [
  { rate: "complete", name: "Complete rate", shape: "triangle" },
  { rate: "follow", name: "Follow rate", shape: "square" },
];

// A marker's SVG at (cx, cy): a triangle or a square, about 9 units across.
function marker(shape, cx, cy, attrs) {
  if (shape === "triangle") {
    return `<path d="M${cx.toFixed(1)},${(cy - 5).toFixed(1)}L${(cx + 5).toFixed(1)},${(cy + 4).toFixed(1)}` +
      `L${(cx - 5).toFixed(1)},${(cy + 4).toFixed(1)}Z"${attrs}`;
  }
  return `<rect x="${(cx - 4).toFixed(1)}" y="${(cy - 4).toFixed(1)}" width="8" height="8"${attrs}`;
}

// A skill card's chart: a slot per benchmark run, and for each rate the card
// has, a line per model in the model's colour, its points in the rate's shape,
// hollow for a partial run. layers: [{ rate, name, shape, series }], the
// complete rate first; each series is cardSeries' result, all on the same slots.
function chartSvg(layers, colors) {
  const W = 260, H = 120, L = 32, R = 10, T = 10, B = 18;
  const slots = layers[0].series.slots;
  const n = slots.length;
  const x = (i) => (n <= 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (n - 1));
  const y = (v) => T + (1 - v) * (H - T - B);
  let s = "";
  for (const v of [0, 0.5, 1]) {
    s += `<line class="gridline" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>`;
    s += `<text x="${L - 6}" y="${y(v) + 3}" text-anchor="end">${pct(v)}</text>`;
  }
  if (n) {
    s += `<text x="${x(0)}" y="${H - 4}" text-anchor="${n === 1 ? "middle" : "start"}">#${slots[0].id}</text>`;
    if (n > 1) s += `<text x="${x(n - 1)}" y="${H - 4}" text-anchor="end">#${slots[n - 1].id}</text>`;
  }
  const desc = [];
  // Drawn follow rate first, so the complete rate's triangles sit on top.
  for (const layer of [...layers].reverse()) {
    for (const line of layer.series.series) {
      s += `<g style="--c: ${colors.get(line.model)}" data-model="${esc(line.label)}" data-rate="${layer.rate}">`;
      for (const seg of line.segments) {
        if (seg.length > 1) s += `<path class="line" d="${seg.map((p, i) => `${i ? "L" : "M"}${x(p.slot).toFixed(1)},${y(p.value).toFixed(1)}`).join("")}"/>`;
      }
      for (const p of line.points) {
        const tip = pointTip(layer, line, p);
        s += marker(layer.shape, x(p.slot), y(p.value),
          ` class="pt ${layer.rate}${p.partial ? " partial" : ""}" data-run="${p.run}" data-tip="${esc(tip)}"><title>${esc(tip)}</title></${layer.shape === "triangle" ? "path" : "rect"}>`);
      }
      s += "</g>";
    }
  }
  for (const layer of layers) {
    for (const line of layer.series.series) {
      desc.push(`${layer.name}, ${line.label}: ${line.points.map((p) => `#${p.run} ${pct(p.value)}${p.partial ? " partial" : ""}`).join(", ")}`);
    }
  }
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`By benchmark run, a line per model. ${desc.join(". ")}`)}">${s}</svg>`;
}

// What a point's pop-up says: the rate, the model and run, and the rate's
// counts, as the rate sections write them.
function pointTip(layer, line, p) {
  const what = layer.rate === "complete" ? "reached" : "passed every grader";
  return `${layer.name} ${pct(p.value)}\n${line.label}, #${p.run}${p.partial ? ", partial" : ""}\n` +
    `${p.count} ${what} / ${p.of} runs scored · ${p.errors} errored`;
}

// The key above the cards: each model's colour, then each rate's shape, the complete rate first.
function cardKey(data, colors) {
  const models = [...colors].map(([m, c]) => {
    const run = data.runs.find((r) => modelKey(r) === m);
    return `<span class="key"><span class="sw" style="--c: ${c}" aria-hidden="true"></span> ${esc(modelLabel(run))}</span>`;
  });
  const shapes = RATES.map((r) => `<span class="key" data-rate="${r.rate}"><svg class="shape" viewBox="0 0 12 12" aria-hidden="true">` +
    `${marker(r.shape, 6, 6.5, ` class="pt"/>`)}</svg> ${esc(r.name)}</span>`);
  return `<div class="keys">${models.join("")}</div><div class="keys">${shapes.join("")}</div>`;
}

function cardsSection(data) {
  const colors = colorsOf(data.runs);
  const skills = uniq([...skillsOf(data.follow), ...skillsOf(data.complete)]).sort();
  const cards = skills.map((skill) => {
    const card = skillCard(data, skill);
    const layers = RATES.filter((r) => card[r.rate]).map((r) => ({ ...r, series: card[r.rate] }));
    const target = card.complete ? `complete-${slug(skill)}` : `follow-${slug(skill)}`;
    return `<a class="card" href="#${target}" data-skill="${esc(skill)}"><div class="name">${esc(skill)}</div>${chartSvg(layers, colors)}</a>`;
  }).join("");
  return `<section id="skills"><h2>Skills</h2><p class="note">Each skill's rates across benchmark runs, oldest first, a line per model; ` +
    `a hollow point is a partial run. Choose a card to show its cases below.</p>${cardKey(data, colors)}<div class="cards">${cards}</div></section>`;
}

// The runs table's columns: each its heading, the benchmark_runs columns it
// shows, and how it writes them. A column shows when the database has any of
// its fields; a field none of them names is shown as stored, after them.
const when = (v) => (v == null ? "–" : String(v).replace(/^(\d{4}-\d\d-\d\d)T(\d\d:\d\d).*$/, "$1 $2 UTC"));
const RUN_COLUMNS = [
  { head: "#", fields: ["id"], cell: (r) => esc(r.id) },
  { head: "Started", fields: ["started_at"], cell: (r) => esc(when(r.started_at)) },
  { head: "Model", fields: ["model", "vendor", "partial"],
    // The partial mark beside the model and its vendor, centred on both lines.
    cell: (r) => `<div class="run-model"><div>${esc(r.model ?? "–")}` +
      `${r.vendor == null ? "" : `<span class="sub">${esc(vendorName(r.vendor))}</span>`}</div>${r.partial ? PARTIAL : ""}</div>` },
  { head: "CLI", fields: ["cli_version"], cell: (r) => esc(r.cli_version == null ? "–" : r.cli_version) },
  { head: "Commit", fields: ["commit_sha"], cell: (r) => (r.commit_sha == null ? "–"
    : `<a href="${REPO}/commit/${esc(r.commit_sha)}"><code>${esc(String(r.commit_sha).slice(0, 7))}</code></a>`) },
  { head: "Judge", fields: ["judge_model", "judge_transport"],
    cell: (r) => (r.judge_model == null ? "–" : `${esc(r.judge_model)}${r.judge_transport ? `<span class="sub">through ${esc(r.judge_transport)}</span>` : ""}`) },
  { head: "Runs per case", fields: ["complete_runs_per_case", "follow_runs_per_case"],
    cell: (r) => `${esc(r.complete_runs_per_case ?? "–")} complete<span class="sub">${esc(r.follow_runs_per_case ?? "–")} follow</span>` },
  { head: "Input", fields: ["input_tokens", "cached_input_tokens"],
    cell: (r) => `${tokens(r.input_tokens)}${r.cached_input_tokens == null ? "" : `<span class="sub">${tokens(r.cached_input_tokens)} cached</span>`}` },
  { head: "Output", fields: ["output_tokens"], cell: (r) => tokens(r.output_tokens) },
  { head: "Time", fields: ["duration_seconds"], cell: (r) => duration(r.duration_seconds) },
];

function runsSection(data) {
  const have = data.runs.length ? Object.keys(data.runs[0]) : [];
  const named = new Set(RUN_COLUMNS.flatMap((c) => c.fields));
  const columns = [
    ...RUN_COLUMNS.filter((c) => c.fields.some((f) => have.includes(f))),
    ...have.filter((f) => !named.has(f)).map((f) => ({ head: f, fields: [f], cell: (r) => esc(r[f] == null ? "–" : r[f]) })),
  ];
  const head = `<tr>${columns.map((c) => `<th scope="col" data-fields="${c.fields.join(" ")}">${esc(c.head)}</th>`).join("")}</tr>`;
  const body = [...data.runs].reverse().map((r) => `<tr data-run="${r.id}"${r.partial ? ' class="partial"' : ""}>` +
    columns.map((c) => `<td>${c.cell(r)}</td>`).join("") + "</tr>").join("");
  return `<section id="runs"><h2>Benchmark runs</h2><div class="scroll"><table class="runs"><thead>${head}</thead><tbody>${body}</tbody></table></div></section>`;
}

// The whole page below the header, or "" with no benchmark run.
function renderPage(data) {
  if (!data || !data.runs || !data.runs.length) return "";
  const blocks = compareBlocks(latestRuns(data.runs));
  return [
    cardsSection(data),
    rateSection("complete", data, blocks),
    rateSection("follow", data, blocks),
    runsSection(data),
    GRADER_DIALOG,
  ].join("");
}

// The dialog a grader's Details button opens, with its description.
const GRADER_DIALOG = '<dialog id="grader-dialog" aria-labelledby="grader-dialog-title">' +
  '<h3 id="grader-dialog-title"></h3><p class="dialog-meta"></p><div class="dialog-desc"></div>' +
  '<form method="dialog"><a class="dialog-file" target="_blank" rel="noopener"></a><button type="submit">Close</button></form></dialog>';

// ---- In the browser ----------------------------------------------------------

async function load() {
  const [SQL, buf] = await Promise.all([
    fetch(WASM.url, { integrity: WASM.integrity })
      .then((r) => { if (!r.ok) throw new Error(`sql-wasm.wasm: HTTP ${r.status}`); return r.arrayBuffer(); })
      .then((wasmBinary) => initSqlJs({ wasmBinary })),
    fetch("bench.db", { cache: "no-cache" })
      .then((r) => { if (!r.ok) throw new Error(`bench.db: HTTP ${r.status}`); return r.arrayBuffer(); }),
  ]);
  return new SQL.Database(new Uint8Array(buf));
}

// What a rate section says under a skill it has no figures of: a skill with
// no case with an outcome check has no complete rate.
function notShownText(kind) {
  return kind === "complete"
    ? "Not applicable: none of this skill's cases has an outcome check."
    : "No follow rate is recorded for this skill.";
}

// Shows only `skill` in both rate sections and marks its card chosen.
function select(skill) {
  for (const card of document.querySelectorAll(".card")) {
    card.classList.toggle("selected", card.dataset.skill === skill);
    if (card.dataset.skill === skill) card.setAttribute("aria-current", "true");
    else card.removeAttribute("aria-current");
  }
  for (const kind of ["complete", "follow"]) {
    const section = document.getElementById(kind);
    const bodies = [...section.querySelectorAll(".rates > tbody[data-skill]")];
    for (const tb of bodies) tb.hidden = tb.dataset.skill !== skill;
    const has = bodies.some((tb) => tb.dataset.skill === skill);
    for (const t of section.querySelectorAll(".rates")) t.hidden = !has;
    const bar = section.querySelector(".filter");
    bar.hidden = false;
    bar.querySelector(".filter-text").textContent = skill;
    const note = bar.querySelector(".filter-note");
    note.hidden = has;
    note.textContent = has ? "" : notShownText(kind);
  }
}

// The rate sections show one skill at a time: at first the one the page's
// address names, so a link to a skill opens on it, else the first card's; then
// the card chosen, whose link the browser follows to it.
function cards() {
  const all = [...document.querySelectorAll(".card")];
  for (const card of all) card.addEventListener("click", () => select(card.dataset.skill));
  const named = all.find((c) => location.hash && c.getAttribute("href") === location.hash);
  if (named) {
    select(named.dataset.skill);
    document.getElementById(location.hash.slice(1))?.scrollIntoView();
  } else if (all.length) select(all[0].dataset.skill);
}

// A grader's Details button opens the dialog with its name, its case and type,
// its description, and a link to its file in the repo at the run's commit; the dialog closes on Close, Escape or a click outside it.
function graderDialog(root) {
  const dialog = document.getElementById("grader-dialog");
  if (!dialog) return;
  root.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest(".grader-details");
    if (!b) return;
    dialog.querySelector("#grader-dialog-title").textContent = b.dataset.grader;
    dialog.querySelector(".dialog-meta").textContent = `${b.dataset.skill} / ${b.dataset.case} · ${b.dataset.type}`;
    dialog.querySelector(".dialog-desc").textContent = b.nextElementSibling.textContent;
    const file = dialog.querySelector(".dialog-file");
    file.href = b.dataset.url;
    file.textContent = `View the grader file at ${b.dataset.commit} ↗`;
    dialog.showModal();
  });
  dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });
}

// A case's button shows or hides the detail rows under it.
function caseToggles(root) {
  root.addEventListener("click", (e) => {
    const b = e.target.closest && e.target.closest(".case-toggle");
    if (!b) return;
    const open = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", String(open));
    for (const id of b.getAttribute("aria-controls").split(" ")) document.getElementById(id).hidden = !open;
  });
}

// A pop-up beside the pointer over a chart's point, with its rate.
function popups(root) {
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.hidden = true;
  document.body.append(tip);
  root.addEventListener("mouseover", (e) => {
    const pt = e.target.closest && e.target.closest("[data-tip]");
    if (!pt) return;
    const [head, ...rest] = pt.dataset.tip.split("\n");
    const strong = document.createElement("strong");
    strong.textContent = head;
    tip.replaceChildren(strong, ...rest.map((l) => Object.assign(document.createElement("div"), { textContent: l })));
    tip.hidden = false;
  });
  root.addEventListener("mousemove", (e) => {
    if (tip.hidden) return;
    tip.style.left = `${Math.min(e.clientX + 12, window.innerWidth - tip.offsetWidth - 8)}px`;
    tip.style.top = `${Math.max(e.clientY - tip.offsetHeight - 12, 8)}px`;
  });
  root.addEventListener("mouseout", (e) => {
    if (e.target.closest && e.target.closest("[data-tip]")) tip.hidden = true;
  });
}

async function main() {
  const status = document.getElementById("status");
  try {
    const data = loadData(await load());
    status.textContent = statusText(data);
    document.getElementById("page").innerHTML = renderPage(data);
    cards();
    popups(document.getElementById("page"));
    graderDialog(document.getElementById("page"));
    caseToggles(document.getElementById("page"));
  } catch (e) {
    status.textContent = "Couldn't load the database: " + e.message;
  }
}

// In a browser, fill the page in; under node, export the helpers for site/app.test.js.
if (typeof document !== "undefined") main();
else if (typeof module !== "undefined") {
  module.exports = {
    notShownText, tokens, statusText, countRuns, loadData, rows, completeFigure, followFigure, latestRuns, compareBlocks,
    cardSeries, skillCard, renderPage, esc,
  };
}
