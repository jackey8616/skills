// The benchmark dashboard. Reads bench.db with sql.js, in the browser, and
// shows each benchmark run's two rates, kept apart and never as one figure:
// the complete rate, the share of runs that reached a case's outcome, first,
// on each of a case's two sides, with the skill and without it, and the gap
// between them, with minus without, in percentage points, a skill's the mean
// of its cases' over those both sides scored, with their count, its controls
// left out; then the follow
// rate, how well the skill's graders say its instructions were followed. A
// rate leaves out the runs that errored. The follow rate's error count is shown
// beside it; the complete rate's is in a case's Errored row and, summed over a
// skill's cases, in the summary line, or in each model's All cases row when
// models differ in it, and an errors mark sits beside a gap with a side that
// has any. A benchmark run recorded before the sides were has no row with the
// skill: its with-skill side and gap are not measured. A run without a case,
// or the skill, has one cell across both sides of it: not run.
//
// The page, top to bottom: a card per skill charting the rates across every
// benchmark run, a line per model, a triangle for the complete rate without
// the skill, a downward triangle on a dashed line for it with the skill, and a
// square for the follow rate; the menu of skills versions, which decides what the
// cards above it show as well as the sections below it: only the skills some
// benchmark run at the version chosen measured, in either rate, have a card or
// a heading, each card still charting its skill's whole history; the complete rate
// section and the follow rate section, which show the skill whose card is
// chosen, else the first card's, one at a time, since
// figures of different skills aren't comparable, each model's latest
// benchmark run side by side, whatever its vendor, when they ran at the same
// skills version; and every benchmark run. Each section heads its runs alike: a column
// group per run, its model, its vendor and the partial badge beside it, then a
// band of each run's id and CLI version; and the skill shown alike: its name and
// the day its runs started over its table, whose first row is All cases.
//
// The complete rate gives each run a Skill and a No skill column, the gap
// under the Skill side's rate, ▲ or ▼ and its points in pp, = when it rounds to
// 0; over the table, a summary line of the figures every model shares, its
// comparable cases, each side's runs and its errors, and one that differs
// between them in each model's All cases row instead. A case opens into rows
// under it, a figure per side: its outcome counts, runs, reached, missed and
// errored; then its resources per run, time, input and output tokens, as 312.3k
// or 1.23M, and the share of its input cached.
//
// A control, a complete_results row bench.py marked control = 1, is a case
// whose right outcome needs no skill: its post-check.sh says so
// (docs/writing-cases.md). Its rows stay out of the skill's gap, its All cases
// row, its summary line and its card's complete rate points, and are shown
// apart: a Controls row right after All cases, each side's rate over the
// skill's controls pooled and its false alarms, the runs that missed a
// control of those that didn't error, with no gap, opening into its pooled
// outcome counts; and after the other cases, each control's own row, marked
// control, alike, opening as a case's does. An errors mark sits beside false
// alarms with runs that errored. A row with no mark, from a database before
// the column or a run whose skills tree wasn't there to read, is not a
// control. A run whose rows of a skill are all controls ran it: its All cases
// row and summary line say not measured, not not run. The follow rate counts
// controls as any case. The follow rate's case opens
// into each grader's passes, its description a dialog away, then its tokens and
// time per run, cached and in all, in Ktokens and Mtokens.
//
// A suite, a set of skills measured together (suites/<name>/tests/evals/),
// has complete_results rows of its own, their suite its name. They are kept
// apart at load: the skill report above reads only the rows with no suite,
// and its runs' partial flag, so a suite never counts in a skill's card, its
// All cases row or its gap, and a change under suites/ alone adds no version
// to its picker. With any suite row, the suite area follows the skill
// report's partial report, mirroring its complete rate part: a card per suite
// charting each model across suites versions, each the pair of a run's skills
// and suites hashes, a line with the whole set and one without any skill; the
// chosen suite's complete rate table, as a skill's, its All cases and Controls
// rows included; its own menu of versions, only those some run recorded suite
// rows at; and its own partial report, read from the runs' suites_partial. It
// has no follow rate: a suite has no graders. With no suite row, the page has
// no suite area and the runs table no Suites column.
//
// No build step: plain JS, sql.js from a pinned CDN URL, its WASM fetched from
// the same version with an SRI check. The page is built as one HTML string, so
// node can test what it shows (site/app.test.js) with no DOM.
"use strict";

// The same version as sql-wasm.js in index.html.
const WASM = { url: "https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/sql-wasm.wasm", integrity: "sha384-6ZuuATBQILaZsPJlJK3qnWdqkbq+uewAZt7SZG+qToG8hZJu8u88xg2ipZi99uOA" };

const VENDORS = { claude: "Claude Code", codex: "Codex" };

// The page's words, from i18n.js, in the language setLang chose: English
// until it is called. t(key, ...figures) is a key's string, or its function
// of the figures. The strings are the page's own, written as HTML: what the
// database holds is escaped before it is handed to one.
const I18N = typeof window !== "undefined" && window.I18N ? window.I18N : require("./i18n.js");
let LANG = I18N.DEFAULT_LANG;
function setLang(lang) { LANG = I18N.STRINGS[lang] ? lang : I18N.DEFAULT_LANG; return LANG; }
function t(key, ...args) {
  const v = key in I18N.STRINGS[LANG] ? I18N.STRINGS[LANG][key] : I18N.STRINGS[I18N.DEFAULT_LANG][key];
  if (v === undefined) throw new Error(`no string ${key}`);
  return typeof v === "function" ? v(...args) : v;
}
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

// Everything the page shows: { runs, complete, suites, follow, graders,
// missing }. runs is null with no benchmark_runs table; missing names each
// result table the database lacks, whose rows are then []. complete holds the
// complete_results rows of skills, those whose suite is NULL (every row, in a
// database without the column), suites the others, the suite area's.
function loadData(db) {
  const tables = new Set(rows(db, "SELECT name FROM sqlite_master WHERE type = 'table'").map((r) => r.name));
  if (!tables.has("benchmark_runs")) return { runs: null, complete: [], suites: [], follow: [], graders: [], missing: [] };
  const missing = RESULT_TABLES.filter((t) => !tables.has(t));
  const read = (t, order) => (tables.has(t) ? rows(db, `SELECT * FROM ${t} ORDER BY ${order}`) : []);
  const complete = read("complete_results", "benchmark_run_id, skill, case_name");
  return {
    runs: rows(db, "SELECT * FROM benchmark_runs ORDER BY id"),
    complete: complete.filter((r) => r.suite == null),
    suites: complete.filter((r) => r.suite != null),
    follow: read("follow_results", "benchmark_run_id, skill, case_name"),
    graders: read("graders", "benchmark_run_id, skill, case_name, position"),
    missing,
  };
}

// What the status line says.
function statusText(data) {
  const count = data && data.runs ? data.runs.length : 0;
  if (!count) return t("status.none");
  let text = t("status.count", count);
  if (data.missing && data.missing.length) text += t("status.missing", data.missing);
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

// A complete_results row of a control, marked so by bench.py or migrate.py;
// one with no mark is not one.
const isControl = (r) => r.control === 1;
const counted = (rs) => rs.filter((r) => !isControl(r));
const controlsOf = (rs) => rs.filter(isControl);

// A complete rate case's two sides, the arm of its rows, in the order the page
// shows them. A row with no arm, from a database recorded before the sides,
// is without the skill.
const SIDES = ["with", "without"];
const armOf = (r) => (r.arm == null ? "without" : r.arm);
const sideRows = (rs, arm) => rs.filter((r) => armOf(r) === arm);

// The gap over rows of complete_results of both sides, of one case or of a
// skill's cases: { measured, value, errors, cases, shared }. A case's gap is
// its with-skill rate minus its without-skill one, each over its own runs that
// didn't error; value is the mean of those gaps, each case weighted alike,
// over the shared cases, those with a run that didn't error on both sides,
// null when none is. cases counts the cases with a row; shared, the shared
// ones. measured is false when no case has a row on both sides; errors,
// whether any side has a run that errored.
function gapFigure(rs) {
  const byCase = new Map();
  for (const r of rs) {
    const key = `${r.skill}\u0000${r.case_name}`;
    if (!byCase.has(key)) byCase.set(key, []);
    byCase.get(key).push(r);
  }
  const diffs = [];
  let measured = false;
  for (const mine of byCase.values()) {
    const withRs = sideRows(mine, "with");
    const withoutRs = sideRows(mine, "without");
    if (!withRs.length || !withoutRs.length) continue;
    measured = true;
    const w = completeFigure(withRs);
    const wo = completeFigure(withoutRs);
    if (w.rate != null && wo.rate != null) diffs.push(w.rate - wo.rate);
  }
  return {
    measured,
    value: diffs.length ? diffs.reduce((a, b) => a + b, 0) / diffs.length : null,
    errors: rs.some((r) => r.errors > 0),
    cases: byCase.size,
    shared: diffs.length,
  };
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

// The shown runs in blocks of runs set side by side: the same version, whatever
// the vendor or CLI version. Newest block first, its runs in id order.
function compareBlocks(shown) {
  const blocks = new Map();
  for (const r of shown) {
    const k = versionKey(r);
    if (!blocks.has(k)) blocks.set(k, { version: k, runs: [] });
    blocks.get(k).runs.push(r);
  }
  return [...blocks.values()].sort((a, b) => b.runs[b.runs.length - 1].id - a.runs[a.runs.length - 1].id);
}

// The skills versions benchmark runs were recorded at, newest first: each with every
// run at it, in id order.
const versionsOf = (runs) => compareBlocks(runs);

const uniq = (xs) => [...new Set(xs)];
const skillsOf = (rs) => uniq(rs.map((r) => r.skill)).sort();

// The runs the rate sections show at `version`: each model's latest run at it,
// and the skills the page shows there: those any run at it, not only the
// latest, has rows of in either rate. With no version given, or one no run is
// at, the newest version's.
function blockAt(data, version) {
  const all = versionsOf(data.runs);
  const at = all.find((b) => b.version === version) || all[0];
  const ids = new Set(at.runs.map((r) => r.id));
  const measured = (rs) => rs.filter((r) => ids.has(r.benchmark_run_id));
  const skills = uniq([...skillsOf(measured(data.follow)), ...skillsOf(measured(data.complete))]).sort();
  return { version: at.version, runs: latestRuns(at.runs), skills };
}
const casesOf = (rs, skill) => uniq(rs.filter((r) => r.skill === skill).map((r) => r.case_name)).sort();

// A skill card's chart: every skills version runs were recorded at is a slot on the
// x-axis, oldest first, and each model a line through its runs: at each
// skills version, its latest run there, as the sections below pick it. A model with no
// run at a skills version skips it; a run that didn't measure the skill, or whose rate
// has nothing to divide by, has no point and breaks the line there. Returns
// { slots: [{ version, runs }], series: [{ model, label, points, segments }] },
// points [{ run, version, slot, value, partial }], segments arrays of points to join.
function cardSeries(runs, resultRows, skill, figure) {
  const slots = versionsOf(runs).reverse().map((b) => ({ version: b.version, runs: latestRuns(b.runs) }));
  const models = uniq([...runs].sort((a, b) => a.id - b.id).map(modelKey));
  const series = [];
  for (const m of models) {
    const points = [];
    const segments = [];
    let seg = [];
    slots.forEach(({ version, runs: at }, slot) => {
      const run = at.find((r) => modelKey(r) === m);
      if (!run) return;
      const rs = resultRows.filter((r) => r.benchmark_run_id === run.id && r.skill === skill);
      const f = rs.length ? figure(rs) : null;
      const value = f ? f.rate : null;
      if (value == null) {
        if (seg.length) segments.push(seg);
        seg = [];
        return;
      }
      const p = { run: run.id, version, slot, value, partial: !!run.partial,
        count: f.reached != null ? f.reached : f.passes, of: f.runs - f.errors, errors: f.errors };
      points.push(p);
      seg.push(p);
    });
    if (seg.length) segments.push(seg);
    const run = runs.find((r) => modelKey(r) === m);
    if (points.length) series.push({ model: m, label: modelLabel(run), points, segments });
  }
  return { slots, series };
}

// A skill's charts, the complete rate first, without the skill then with it,
// each over its cases that aren't controls; complete is null for a skill no
// run measured with an outcome check but its controls, and "complete-with"
// for one no run measured with the skill. A run whose rows of the skill are
// all controls has no point.
function skillCard(data, skill) {
  const rows = counted(data.complete);
  const mine = rows.filter((r) => r.skill === skill);
  const hasWith = sideRows(mine, "with").length > 0;
  return {
    skill,
    complete: mine.length ? cardSeries(data.runs, sideRows(rows, "without"), skill, completeFigure) : null,
    "complete-with": hasWith ? cardSeries(data.runs, sideRows(rows, "with"), skill, completeFigure) : null,
    follow: cardSeries(data.runs, data.follow, skill, followFigure),
  };
}

// ---- Rendering ---------------------------------------------------------------

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);
const slug = (s) => String(s).replace(/[^A-Za-z0-9_-]/g, "-");
const num = (v) => (v == null ? "–" : Number(v).toLocaleString("en-US"));
const partialMark = () => `<span class="partial-mark" title="${esc(t("partial.title"))}">${esc(t("partial"))}</span>`;

function duration(s) {
  if (s == null) return "–";
  if (s < 120) return t("dur.s", Math.round(s));
  return t("dur.min", Math.floor(s / 60), Math.round(s % 60));
}

// Model colours: --model-1 to --model-8 in style.css, in the order of each
// model's first benchmark run; a ninth on folds into the secondary text colour.
function colorsOf(runs) {
  const models = uniq([...runs].sort((a, b) => a.id - b.id).map(modelKey));
  return new Map(models.map((m, i) => [m, i < 8 ? `var(--model-${i + 1})` : "var(--text-secondary)"]));
}

// A run's CLI version without its vendor in brackets, which the column header
// writes under the model: "2.1.314", not "2.1.314 (Claude Code)".
function cliOf(run) {
  const v = run.cli_version == null ? "–" : String(run.cli_version);
  const suffix = ` (${vendorName(run.vendor)})`;
  return v.endsWith(suffix) ? v.slice(0, -suffix.length) : v;
}

// A rate table's columns: a group per run, of two for the complete rate, a
// Skill and a No skill column, of one for the follow rate.
const sidesOf = (kind) => (kind === "complete" ? SIDES.length : 1);

// A rate table's column header, alike in both sections: each run's model in
// bold with its vendor under it, the partial badge beside the vendor; then a
// band of each run's id and CLI version; and for the complete rate each side's
// column, Skill then No skill.
function headRows(kind, runs, area = null) {
  const span = sidesOf(kind) > 1 ? ` colspan="${sidesOf(kind)}"` : "";
  const model = runs.map((run) => `<th scope="colgroup"${span} class="run" data-run="${run.id}"${run.partial ? ' data-partial="1"' : ""}>` +
    `<span class="model">${esc(run.model ?? "–")}</span><span class="vendor">${esc(vendorName(run.vendor))}${run.partial ? partialMark() : ""}</span></th>`);
  const band = runs.map((run) => `<th scope="colgroup"${span} class="run-id" data-run="${run.id}">${t("table.runId", run.id, esc(cliOf(run)))}</th>`);
  const rows = [
    `<tr class="models"><th scope="col">${t(area ? "suite.table.suiteAndCase" : "table.skillAndCase")}</th>${model.join("")}</tr>`,
    `<tr class="band"><th scope="row">${t("table.runIdCli")}</th>${band.join("")}</tr>`,
  ];
  if (kind === "complete") {
    rows.push(`<tr class="sides"><th scope="row">${t("rate.complete")}</th>${runs.map((run) =>
      SIDES.map((arm) => `<th scope="col" class="side" data-run="${run.id}" data-side="${arm}">${t(`${area ? "suite." : ""}column.${arm}`)}</th>`).join("")).join("")}</tr>`);
  }
  return rows.join("");
}

// A rate table, its columns grouped by run, scrolling sideways inside its
// section when its runs don't fit the page.
function rateTable(kind, runs, body, area = null) {
  const cols = `<colgroup><col></colgroup>${runs.map(() => `<colgroup span="${sidesOf(kind)}"></colgroup>`).join("")}`;
  return `<div class="scroll"><table class="rates ${kind}">${cols}<thead>${headRows(kind, runs, area)}</thead>${body}</table></div>`;
}

const attrs = (o) => Object.entries(o).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("");

// Beside a gap one of whose sides has runs that errored, left out of its rate.
const errorsMark = () => `<span class="errors-mark" title="${esc(t("gap.errorsTitle"))}">${esc(t("gap.errors"))}</span>`;

// A gap in percentage points: a green ▲ before them when the skill's side is
// higher, a red ▼ when it is lower, as ▲ 46 pp and ▼ 20 pp; = alone when they
// round to 0.
function points(v) {
  if (v == null) return "–";
  const n = Math.round(v * 100);
  if (n === 0) return `<span class="gap-mark even" title="${esc(t("gap.evenTitle"))}">=</span>`;
  const up = n > 0;
  return `<span class="gap-mark ${up ? "up" : "down"}" title="${esc(t(up ? "gap.upTitle" : "gap.downTitle"))}">${up ? "▲" : "▼"}</span> ${t("gap.pp", Math.abs(n))}`;
}

// A gap as the page writes it: its points and its errors mark, – with no
// shared case, or not measured with no case measured on both sides.
function gapText(g) {
  if (!g.measured) return t("notMeasured");
  const mark = g.errors ? errorsMark() : "";
  if (g.value == null) return `<span title="${esc(t("gap.noRate"))}">–</span>${mark}`;
  return `${points(g.value)}${mark}`;
}

// What a skill's summary line counts in one run's rows of it: its comparable
// cases, those both sides scored, of the cases it has, null when no case has
// both sides; each side's runs, null without the side; and its errors over
// both sides.
function summaryFigures(rs) {
  const g = gapFigure(rs);
  const runsOn = (arm) => (sideRows(rs, arm).length ? completeFigure(sideRows(rs, arm)).runs : null);
  return {
    comparable: g.measured ? `${g.shared}/${g.cases}` : null, shared: g.shared, cases: g.cases,
    with: runsOn("with"), without: runsOn("without"), errors: completeFigure(rs).errors,
  };
}

// The summary line under a skill's complete rate heading, and the figures it
// leaves to each run's All cases row: a figure every run shown with rows of
// the skill shares is in the line, after "Per model"; one that differs between
// them is in each run's cells instead, own's flag for it set. rs are the
// skill's rows that aren't controls; ran, whether the runs have any row of
// it, controls included. line is "" when no figure is shared, or none is
// measured, and says not measured when the runs ran the skill's controls alone.
function skillSummary(runs, rs, ran = false) {
  const figs = runs.map((run) => rs.filter((r) => r.benchmark_run_id === run.id)).filter((m) => m.length).map(summaryFigures);
  const same = (k) => figs.every((f) => f[k] === figs[0][k]);
  const own = { comparable: !same("comparable"), with: !same("with"), without: !same("without"), errors: !same("errors") };
  const f = figs[0];
  const parts = [];
  if (!f) return { line: ran ? [t("summary.perModel"), t("notMeasured")].join(" · ") : "", own };
  if (!own.comparable && f.comparable != null) parts.push(t("summary.comparable", f.shared, f.cases));
  const w = !own.with && f.with != null;
  const wo = !own.without && f.without != null;
  if (w && wo) parts.push(t("summary.runs", f.with, f.without));
  else if (w) parts.push(t("summary.runsWith", f.with));
  else if (wo) parts.push(t("summary.runsWithout", f.without));
  if (!own.errors) parts.push(t("summary.errors", f.errors));
  return { line: parts.length ? [t("summary.perModel"), ...parts].join(" · ") : "", own };
}

// A run's two complete rate cells in a row, Skill then No skill: each side's
// rate, the Skill side's in bold with the gap under it, and, in the All cases
// row, the figures the summary line leaves to each run (`own`, from
// skillSummary): over how many of its cases the gap is, each side's runs and
// its errors, each in the cell of the side it counts. A run without the case,
// or the skill, has one cell across both, not run; a side it has no row of is
// not measured, and the gap with it. ran: the run has rows of the skill, its
// controls, that rs leaves out: with none in rs, each side is not measured.
function completeCells(run, skill, caseName, rs, own = null, ran = false) {
  const a = (side) => attrs({ figure: "complete", run: run.id, skill, case: caseName, ...(side ? { side } : {}) });
  if (!rs.length && ran) return SIDES.map((arm) => `<td class="fig none"${a(arm)}><span class="rate">${t("notMeasured")}</span></td>`).join("");
  if (!rs.length) return `<td class="fig none"${a(null)} colspan="${SIDES.length}">${t("notRun")}</td>`;
  const sub = (text) => `<span class="sub">${text}</span>`;
  const g = gapFigure(rs);
  return SIDES.map((arm) => {
    const mine = sideRows(rs, arm);
    const gap = arm === "with" ? `<span class="gap${g.measured && g.value != null ? "" : " none"}">${gapText(g)}</span>` : "";
    if (!mine.length) return `<td class="fig none"${a(arm)}><span class="rate">${t("notMeasured")}</span>${gap}</td>`;
    const f = completeFigure(mine);
    let body = arm === "with" ? `<b class="rate">${pct(f.rate)}</b>${gap}` : `<span class="rate">${pct(f.rate)}</span>`;
    if (own) {
      if (arm === "with" && own.comparable && g.measured) body += sub(t("gap.shared", g.shared, g.cases));
      if (own[arm]) body += sub(t("cell.runs", f.runs));
      if (own.errors) body += sub(t("cell.errors", f.errors));
    }
    return `<td class="fig"${a(arm)}>${body}</td>`;
  }).join("");
}

// A run's two cells of a control, or of a skill's controls pooled
// (caseName "", figure controls), Skill then No skill: each side's rate, the
// Skill side's in bold, and under it its false alarms, the runs that missed of
// those that didn't error, with the errors mark beside them when a run
// errored; no gap. Not run and not measured as completeCells has them.
function controlCells(run, skill, caseName, rs) {
  const a = (side) => attrs({ figure: caseName ? "complete" : "controls", run: run.id, skill, case: caseName,
    ...(caseName ? { control: 1 } : {}), ...(side ? { side } : {}) });
  if (!rs.length) return `<td class="fig none"${a(null)} colspan="${SIDES.length}">${t("notRun")}</td>`;
  return SIDES.map((arm) => {
    const mine = sideRows(rs, arm);
    if (!mine.length) return `<td class="fig none"${a(arm)}><span class="rate">${t("notMeasured")}</span></td>`;
    const f = completeFigure(mine);
    const rate = arm === "with" ? `<b class="rate">${pct(f.rate)}</b>` : `<span class="rate">${pct(f.rate)}</span>`;
    const alarms = `<span class="sub false-alarms">${t("control.falseAlarms", f.runs - f.errors - f.reached, f.runs - f.errors)}${f.errors ? errorsMark() : ""}</span>`;
    return `<td class="fig"${a(arm)}>${rate}${alarms}</td>`;
  }).join("");
}

// A run's rows of a skill's controls, pooled: a row per side, its runs,
// reached and errors summed over the controls, for the Controls row's detail.
function pooledControls(rs) {
  const out = new Map();
  for (const r of rs) {
    const key = `${r.benchmark_run_id}\u0000${armOf(r)}`;
    if (!out.has(key)) out.set(key, { benchmark_run_id: r.benchmark_run_id, arm: armOf(r), runs: 0, reached: 0, errors: 0 });
    const p = out.get(key);
    p.runs += r.runs; p.reached += r.reached; p.errors += r.errors;
  }
  return [...out.values()];
}

function followCell(run, skill, caseName, rs) {
  const a = attrs({ figure: "follow", run: run.id, skill, case: caseName }) + (run.partial ? ' data-partial="1"' : "");
  if (!rs.length) return `<td class="fig none"${a}>${t("notRun")}</td>`;
  const f = followFigure(rs);
  return `<td class="fig"${a}><b>${pct(f.score)}</b> ${t("follow.score")}${run.partial ? partialMark() : ""}` +
    `<span class="sub">${t("follow.sub", pct(f.rate), f.passes, f.runs, f.errors)}</span></td>`;
}

// A token count: in millions from a million, as "1.23 Mtokens", in
// thousands from a thousand, as "410.1 Ktokens", else as counted. A count that
// would round up to "1000.0 Ktokens" is written in millions.
function tokens(v) {
  if (v == null) return "–";
  if (v >= 999950) return `${(v / 1e6).toFixed(2)} Mtokens`;
  if (v >= 1000) return `${(v / 1e3).toFixed(1)} Ktokens`;
  return `${num(v)} tokens`;
}

// A token count as the complete rate's detail writes it, switching where
// tokens() does, the unit shortened: "879", "312.3k", "1.23M".
function tokensShort(v) {
  if (v == null) return "–";
  if (v >= 999950) return t("tokens.M", (v / 1e6).toFixed(2));
  if (v >= 1000) return t("tokens.k", (v / 1e3).toFixed(1));
  return num(v);
}

// A figure per run divides by the runs that reported it, usage_runs or
// timed_runs, so a run that reported none doesn't make the others look cheaper.
const perRunOf = (v, n) => (v == null || !n ? null : v / n);

// The rows that close a follow rate case's detail, a cell per run under that
// run's column: its tokens and time per run, the share of its input tokens
// that were cached, and its tokens and time in all.
function followStatRows(runs, rs, id) {
  const row = (suffix, label, cell, cls = "") => {
    const cells = runs.map((run) => {
      const r = rs.find((x) => x.benchmark_run_id === run.id);
      if (!r) return `<td class="stat none">${t("notRun")}</td>`;
      return `<td class="stat" data-run="${run.id}">${cell(r)}</td>`;
    });
    return `<tr class="detail stat-row${cls}" id="${id}-${suffix}" hidden><th scope="row">${label}</th>${cells.join("")}</tr>`;
  };
  const perRun = (r) => {
    const from = r.usage_runs !== r.runs || r.timed_runs !== r.runs ? `<br>${t("stat.reportedBy", r.usage_runs, r.timed_runs)}` : "";
    const inTok = perRunOf(r.input_tokens, r.usage_runs);
    const outTok = perRunOf(r.output_tokens, r.usage_runs);
    return t("stat.perRunValue", tokens(inTok == null ? null : Math.round(inTok)), tokens(outTok == null ? null : Math.round(outTok)),
      duration(perRunOf(r.duration_seconds, r.timed_runs))) + from;
  };
  const cache = (r) =>
    (r.input_tokens && r.cached_input_tokens != null ? t("stat.cacheValue", pct(r.cached_input_tokens / r.input_tokens)) : "–");
  const cost = (r) =>
    `${t("stat.costTokens", tokens(r.input_tokens), tokens(r.cached_input_tokens), tokens(r.output_tokens))}<br>` +
    t("stat.costTime", duration(r.duration_seconds), r.runs);
  return [row("per-run", t("stat.perRun"), perRun), row("cache", t("stat.cache"), cache), row("cost", t("stat.cost"), cost, " cost-row")];
}

// The rows that close a complete rate case's detail, a cell per side under
// each run's two columns, in two groups: its outcome counts, runs, reached,
// missed (runs less reached and errored) and errored; then its resources per
// run, time, input and output tokens, and the share of its input that was
// cached. A per-run figure that fewer runs reported than ran says over how
// many. A run without the case has one cell across both columns, not run; a
// side it has no row of, not measured. outcomeOnly: the outcome counts alone,
// as the Controls row's pooled rows have.
function completeStatRows(runs, rs, id, outcomeOnly = false) {
  const group = (suffix, label) =>
    `<tr class="detail group-row" id="${id}-${suffix}" hidden><th colspan="${1 + SIDES.length * runs.length}">${label}</th></tr>`;
  const row = (suffix, label, cell, cls = "") => {
    const cells = runs.map((run) => {
      const mine = rs.filter((x) => x.benchmark_run_id === run.id);
      if (!mine.length) return `<td class="stat none" data-run="${run.id}" colspan="${SIDES.length}">${t("notRun")}</td>`;
      return SIDES.map((arm) => {
        const r = sideRows(mine, arm)[0];
        return r ? `<td class="stat" data-run="${run.id}" data-side="${arm}">${cell(r)}</td>`
          : `<td class="stat none" data-run="${run.id}" data-side="${arm}">${t("notMeasured")}</td>`;
      }).join("");
    });
    return `<tr class="detail stat-row${cls}" id="${id}-${suffix}" hidden><th scope="row">${label}</th>${cells.join("")}</tr>`;
  };
  const over = (n, of) => (n > 0 && n !== of ? `<span class="sub">${t("stat.over", n, of)}</span>` : "");
  const tok = (k) => (r) => {
    const v = perRunOf(r[k], r.usage_runs);
    return tokensShort(v == null ? null : Math.round(v)) + over(r.usage_runs, r.runs);
  };
  const outcome = [
    group("outcome", t("stat.outcomeCounts")),
    row("runs", t("stat.runs"), (r) => num(r.runs)),
    row("reached", t("stat.reached"), (r) => num(r.reached)),
    row("missed", t("stat.missed"), (r) => num(r.runs - r.reached - r.errors)),
    row("errored", t("stat.errored"), (r) => num(r.errors), outcomeOnly ? " end-row" : ""),
  ];
  if (outcomeOnly) return outcome;
  return [
    ...outcome,
    group("resources", t("stat.resources")),
    row("time", t("stat.time"), (r) => duration(perRunOf(r.duration_seconds, r.timed_runs)) + over(r.timed_runs, r.runs)),
    row("input", t("stat.inputTokens"), tok("input_tokens")),
    row("output", t("stat.outputTokens"), tok("output_tokens")),
    row("cache", t("stat.cachedShare"), (r) => (r.input_tokens && r.cached_input_tokens != null ? pct(r.cached_input_tokens / r.input_tokens) : "–"), " end-row"),
  ];
}

// A chip: a grader's type, or its weight when not 1.
const chip = (text) => `<span class="chip">${esc(text)}</span>`;

// A case's graders, in position order, a row each under the case, each run's
// passes under that run's column.
function graderRows(runs, graders, skill, caseName, id) {
  const mine = graders.filter((g) => g.skill === skill && g.case_name === caseName && runs.some((r) => r.id === g.benchmark_run_id));
  if (!mine.length) return [`<tr class="detail" id="${id}-none" hidden><td class="note" colspan="${runs.length + 1}">${t("grader.none")}</td></tr>`];
  const names = uniq([...mine].sort((a, b) => a.position - b.position || (a.grader < b.grader ? -1 : 1)).map((g) => g.grader));
  return names.map((name, i) => {
    const g0 = mine.find((g) => g.grader === name);
    const chips = chip(g0.type == null ? t("grader.type", "–") : g0.type) + (g0.weight !== 1 ? chip(t("grader.weight", g0.weight)) : "");
    const cells = runs.map((run) => {
      const g = mine.find((x) => x.grader === name && x.benchmark_run_id === run.id);
      const a = attrs({ figure: "grader", run: run.id, skill, case: caseName, grader: name }) + (run.partial ? ' data-partial="1"' : "");
      return g ? `<td class="fig"${a}>${t("grader.passed", g.passes, g.runs)}</td>` : `<td class="fig none"${a}>${t("notRun")}</td>`;
    });
    // The description is long prose for whoever maintains the case: it stays
    // out of the row, and its button shows it in a dialog.
    const at = runs.find((r) => r.id === g0.benchmark_run_id);
    const details = g0.description
      ? `<button type="button" class="grader-details" aria-haspopup="dialog"${attrs({
        skill, case: caseName, grader: name, type: g0.type == null ? "–" : g0.type,
        commit: String(at.commit_sha).slice(0, 7), url: graderUrl(at.commit_sha, skill, caseName, name),
      })}>${t("grader.details")}</button>` +
        `<div class="desc" hidden>${esc(g0.description)}</div>`
      : "";
    return `<tr class="detail grader-row" id="${id}-${i}" hidden><th scope="row"><div class="grader-head"><code>${esc(name)}</code>${chips}${details}</div></th>${cells.join("")}</tr>`;
  });
}

// A case's row, its name the button that shows or hides its detail rows,
// which follow it in the same table. Their ids name the block's skills version: the
// same case may appear at every skills version. label is the button's HTML,
// the case's name unless given; after is what follows the button, a
// control's chip; cls the row's class.
function caseRow(c, cells, rows, { label = esc(c), after = "", cls = "case" } = {}) {
  const ids = rows.map((r) => r.match(/ id="([^"]+)"/)[1]).join(" ");
  return `<tr class="${cls}"><th scope="row"><button type="button" class="case-toggle" aria-expanded="false" aria-controls="${ids}">` +
    `${label}</button>${after}</th>${cells}</tr>${rows.join("")}`;
}
const detailId = (kind, block, skill, c) => `detail-${kind}-${slug(block.version)}-${slug(skill)}-${slug(c)}`;

// The UTC day the runs shown started, the first ten characters of their
// started_at, or the span of days when they started on different ones; ""
// with none recorded.
function daysOf(runs) {
  const days = uniq(runs.map((r) => String(r.started_at ?? "").slice(0, 10)).filter((d) => /^\d{4}-\d\d-\d\d$/.test(d))).sort();
  if (!days.length) return "";
  const [a, b] = [days[0], days[days.length - 1]].map((d) => d.split("-").map(Number));
  return days.length === 1 ? t("date.day", a[0], a[1], a[2]) : t("date.range", a, b);
}

// What a rate section says under a skill it has no figures of: a skill with
// no case with an outcome check has no complete rate.
function notShownText(kind) {
  return t(`notShown.${kind}`);
}

// A skill's place in a rate section: its heading, the skill's name, the day its
// runs started and, for the complete rate, the summary line under them; then
// its table: All cases, then each case and its detail. In the complete rate,
// All cases and the summary line count the cases that aren't controls; a
// skill with controls among the runs shown has a Controls row after All
// cases, and its controls' own rows after its other cases. With no figures of the
// skill among the runs shown, as a skill with no outcome check has in the
// complete rate, the note that says so in place of the table. The heading
// carries the id the skill's card links to. The section shows one skill at a
// time: every other skill's place is hidden, `shown` the one shown until a
// card is chosen. area "suite": a suite's place in the suite area, its ids
// and headers its own.
function skillBlock(kind, skill, block, data, shown, area = null) {
  const idKind = area || kind;
  const runs = block.runs;
  const rs = (kind === "complete" ? data.complete : data.follow).filter((r) => r.skill === skill && runs.some((run) => run.id === r.benchmark_run_id));
  const mineOf = (run, c, from = rs) => from.filter((r) => r.benchmark_run_id === run.id && (c === "" || r.case_name === c));
  // The complete rate's rows apart: those its figures count, and its controls.
  const measured = kind === "complete" ? counted(rs) : rs;
  const controls = kind === "complete" ? controlsOf(rs) : [];
  const summary = kind === "complete" ? skillSummary(runs, measured, rs.length > 0) : { line: "", own: null };
  const date = daysOf(runs);
  const head = `<div class="skill-head"><h3 id="${idKind}-${slug(skill)}"><span class="name">${esc(skill)}</span>` +
    `${date ? ` <span class="date">${date}</span>` : ""}</h3>${summary.line ? `<p class="summary">${summary.line}</p>` : ""}</div>`;
  let body;
  if (!rs.length) body = `<p class="note">${notShownText(kind)}</p>`;
  else {
    const cellsOf = (c, own = null) => runs.map((run) => (kind === "complete"
      ? completeCells(run, skill, c, mineOf(run, c, measured), own, c === "" && mineOf(run, c).length > 0)
      : followCell(run, skill, c, mineOf(run, c)))).join("");
    const all = `<tr class="skill"><th scope="row">${t("table.allCases")}</th>${cellsOf("", summary.own)}</tr>`;
    const cases = casesOf(measured, skill).map((c) => {
      const id = detailId(idKind, block, skill, c);
      const caseRs = measured.filter((r) => r.case_name === c);
      const rows = kind === "complete" ? completeStatRows(runs, caseRs, id)
        : [...graderRows(runs, data.graders, skill, c, id), ...followStatRows(runs, caseRs, id)];
      return caseRow(c, cellsOf(c), rows);
    });
    let pooled = "";
    if (controls.length) {
      // A case name never starts with -, so this id is no case's.
      const id = `${detailId(idKind, block, skill, "")}-controls`;
      const cells = runs.map((run) => controlCells(run, skill, "", mineOf(run, "", controls))).join("");
      pooled = caseRow("", cells, completeStatRows(runs, pooledControls(controls), id, true),
        { label: t("table.controls"), cls: "case controls" });
    }
    const own = casesOf(controls, skill).map((c) => {
      const id = detailId(idKind, block, skill, c);
      const caseRs = controls.filter((r) => r.case_name === c);
      const cells = runs.map((run) => controlCells(run, skill, c, mineOf(run, c, controls))).join("");
      return caseRow(c, cells, completeStatRows(runs, caseRs, id), { after: chip(t("chip.control")), cls: "case control" });
    });
    body = rateTable(kind, runs, `<tbody data-skill="${esc(skill)}">${all}${pooled}${cases.join("")}${own.join("")}</tbody>`, area);
  }
  return `<div class="skill-block" data-skill="${esc(skill)}"${skill === shown ? "" : " hidden"}>${head}${body}</div>`;
}

// Full grouping keys distinguish content versions from legacy source commits.
// A run in the suite area (suiteView) carries its suites version, the pair of
// its skills version and its suites hash, as "<skills version>/su-<hash>".
const PAIR = Symbol("suites version");
const skillsKey = (run) => run.skills_hash ? `sk-${run.skills_hash}` : String(run.commit_sha);
const versionKey = (run) => run[PAIR] ?? skillsKey(run);
const pairKey = (run) => `${skillsKey(run)}/su-${run.suites_hash ?? "none"}`;
function versionLabel(version, full = false) {
  const v = String(version);
  const at = v.indexOf("/su-");
  if (at >= 0) return t("version.pair", versionLabel(v.slice(0, at), full), `su-${full ? v.slice(at + 4) : v.slice(at + 4, at + 11)}`);
  return v.startsWith("sk-") ? (full ? v : `sk-${v.slice(3, 10)}`) : t("version.legacy", full ? v : v.slice(0, 7));
}
// A version under a chart's axis: a suites version shortened further, as
// sk-abcd/su-1234, so the first and last fit side by side.
function axisLabel(version) {
  const v = String(version);
  const at = v.indexOf("/su-");
  if (at < 0) return versionLabel(v);
  const sk = v.slice(0, at);
  return `${sk.startsWith("sk-") ? sk.slice(0, 7) : sk.slice(0, 4)}/su-${v.slice(at + 4, at + 8)}`;
}
const titleAt = (title, version) => t("section.at", title,
  `<code title="${esc(versionLabel(version, true))}">${esc(versionLabel(version))}</code>`);

// A rate section: a place per skill measured at the block's skills version, in either
// rate, `shown` the one not hidden.
function rateSection(kind, data, block, shown) {
  const title = titleAt(t(`rate.${kind}`), block.version);
  const lede = t(`lede.${kind}`);
  const places = block.skills.map((skill) => skillBlock(kind, skill, block, data, shown)).join("");
  return `<section id="${kind}"><h2>${title}</h2><p class="note">${lede}</p>${places || `<p class="note">${t("table.none")}</p>`}</section>`;
}

// Each rate's marker on a skill card, the complete rate first: a triangle for
// the complete rate without the skill, a downward triangle on a dashed line
// for it with the skill, a square for the follow rate. The key above the
// cards names them, as it names each model's colour.
const RATES = [
  { rate: "complete", shape: "triangle" },
  { rate: "complete-with", shape: "triangle-down" },
  { rate: "follow", shape: "square" },
];
const rateName = (r) => r.name ?? t(r.rate === "complete" ? "rate.complete-without" : `rate.${r.rate}`);
// A suite card's lines, named for a set: with the whole set, without any skill.
const suiteRates = () => [
  { rate: "complete", shape: "triangle", name: t("suite.rate.without") },
  { rate: "complete-with", shape: "triangle-down", name: t("suite.rate.with") },
];

// A marker's SVG at (cx, cy): a triangle, up or down, or a square, about 9 units across.
function marker(shape, cx, cy, attrs) {
  if (shape === "triangle-down") {
    return `<path d="M${cx.toFixed(1)},${(cy + 5).toFixed(1)}L${(cx + 5).toFixed(1)},${(cy - 4).toFixed(1)}` +
      `L${(cx - 5).toFixed(1)},${(cy - 4).toFixed(1)}Z"${attrs}`;
  }
  if (shape === "triangle") {
    return `<path d="M${cx.toFixed(1)},${(cy - 5).toFixed(1)}L${(cx + 5).toFixed(1)},${(cy + 4).toFixed(1)}` +
      `L${(cx - 5).toFixed(1)},${(cy + 4).toFixed(1)}Z"${attrs}`;
  }
  return `<rect x="${(cx - 4).toFixed(1)}" y="${(cy - 4).toFixed(1)}" width="8" height="8"${attrs}`;
}

// A skill card's chart: a slot per skills version, and for each rate the card has, a
// line per model in the model's colour, its points in the rate's shape, hollow
// for a partial run, the models at one skills version set a little apart. layers: [{ rate, name, shape, series }], the
// complete rate first; each series is cardSeries' result, all on the same slots.
// suite: a suite card's, by suites version.
function chartSvg(layers, colors, suite = false) {
  const W = 260, H = 120, L = 32, R = 10, T = 10, B = 18;
  const slots = layers[0].series.slots;
  const n = slots.length;
  const L2 = L + 8, R2 = R + 8;
  const x = (i) => (n <= 1 ? (L + W - R) / 2 : L2 + (i * (W - L2 - R2)) / (n - 1));
  const order = [...colors.keys()];
  const dodge = (m) => (order.indexOf(m) - (order.length - 1) / 2) * 9;
  const short = (version) => esc(versionLabel(version));
  const axis = (version) => esc(axisLabel(version));
  const y = (v) => T + (1 - v) * (H - T - B);
  let s = "";
  for (const v of [0, 0.5, 1]) {
    s += `<line class="gridline" x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}"/>`;
    s += `<text x="${L - 6}" y="${y(v) + 3}" text-anchor="end">${pct(v)}</text>`;
  }
  if (n) {
    s += `<text x="${n === 1 ? x(0) : L}" y="${H - 4}" text-anchor="${n === 1 ? "middle" : "start"}">${axis(slots[0].version)}</text>`;
    if (n > 1) s += `<text x="${W - R}" y="${H - 4}" text-anchor="end">${axis(slots[n - 1].version)}</text>`;
  }
  const desc = [];
  // Drawn follow rate first, so the complete rate's triangles sit on top.
  for (const layer of [...layers].reverse()) {
    for (const line of layer.series.series) {
      s += `<g style="--c: ${colors.get(line.model)}" data-model="${esc(line.label)}" data-rate="${layer.rate}">`;
      for (const seg of line.segments) {
        if (seg.length > 1) s += `<path class="line" d="${seg.map((p, i) => `${i ? "L" : "M"}${(x(p.slot) + dodge(line.model)).toFixed(1)},${y(p.value).toFixed(1)}`).join("")}"/>`;
      }
      // The complete rate with the skill is told apart by its downward triangles
      // and its dashed line (style.css, by the group's data-rate).
      for (const p of line.points) {
        const tip = pointTip(layer, line, p);
        s += marker(layer.shape, x(p.slot) + dodge(line.model), y(p.value),
          ` class="pt ${layer.rate}${p.partial ? " partial" : ""}" data-run="${p.run}" data-tip="${esc(tip)}"><title>${esc(tip)}</title></${layer.shape === "square" ? "rect" : "path"}>`);
      }
      s += "</g>";
    }
  }
  for (const layer of layers) {
    for (const line of layer.series.series) {
      desc.push(`${rateName(layer)}, ${line.label}: ${line.points.map((p) => `${short(p.version)} #${p.run} ${pct(p.value)}${p.partial ? ` ${t("chart.partial")}` : ""}`).join(", ")}`);
    }
  }
  return `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(t(suite ? "suite.chart.label" : "chart.label", desc.join(". ")))}">${s}</svg>`;
}

// What a point's pop-up says: the rate, the model and run, and the rate's
// counts, as the rate sections write them.
function pointTip(layer, line, p) {
  const what = t(layer.rate === "follow" ? "tip.passed" : "tip.reached");
  return `${rateName(layer)} ${pct(p.value)}\n${line.label}, #${p.run} @ ${versionLabel(p.version)}${p.partial ? `, ${t("chart.partial")}` : ""}\n` +
    t("tip.counts", p.count, what, p.of, p.errors) + `\n${versionLabel(p.version, true)}`;
}

// The key above the cards: each model's colour, then each rate's shape, the
// complete rate first, without the skill then with it.
function cardKey(data, colors, rates = RATES) {
  const models = [...colors].map(([m, c]) => {
    const run = data.runs.find((r) => modelKey(r) === m);
    return `<span class="key"><span class="sw" style="--c: ${c}" aria-hidden="true"></span> ${esc(modelLabel(run))}</span>`;
  });
  const shapes = rates.map((r) => `<span class="key" data-rate="${r.rate}"><svg class="shape" viewBox="0 0 12 12" aria-hidden="true">` +
    `${marker(r.shape, 6, r.shape === "triangle-down" ? 5.5 : 6.5, ` class="pt"/>`)}</svg> ${esc(rateName(r))}</span>`);
  return `<div class="keys">${models.join("")}</div><div class="keys">${shapes.join("")}</div>`;
}

// A card per skill measured at the block's skills version, each charting its whole
// history.
function cardsSection(data, block) {
  const colors = colorsOf(data.runs);
  const skills = block.skills;
  const cards = skills.map((skill) => {
    const card = skillCard(data, skill);
    const layers = RATES.filter((r) => card[r.rate]).map((r) => ({ ...r, series: card[r.rate] }));
    const target = data.complete.some((r) => r.skill === skill) ? `complete-${slug(skill)}` : `follow-${slug(skill)}`;
    return `<a class="card" href="#${target}" data-skill="${esc(skill)}"><div class="name">${esc(skill)}</div>${chartSvg(layers, colors)}</a>`;
  }).join("");
  return `<section id="skills"><h2>${t("skills.title")}</h2><p class="note">${t("skills.note")}</p>${cardKey(data, colors)}<div class="cards">${cards}</div></section>`;
}

// The Partial report: for each partial run among those the rate sections
// show, what the database says went short. A case of either rate whose runs
// errored or fell short of the run's runs per case, and one that another run
// at the same skills version has and it lacks. Why a run errored isn't recorded
// (bench.py keeps no run's output), nor that the cases changed while it ran:
// a partial run none of its cases explains says so. Returns
// [{ run, items: [{ kind, skill, case, arm, runs, of, errors, usage, missing }] }];
// a complete rate item is a case's side, its arm with or without, a follow
// rate item's arm null.
function partialReport(data, block) {
  const out = [];
  for (const run of block.runs.filter((r) => r.partial)) {
    const items = [];
    for (const kind of ["complete", "follow"]) {
      const rs = kind === "complete" ? data.complete : data.follow;
      const armIn = (r) => (kind === "complete" ? armOf(r) : null);
      const of = run[`${kind}_runs_per_case`] ?? null;
      const mine = rs.filter((r) => r.benchmark_run_id === run.id);
      for (const r of mine) {
        if (r.errors > 0 || (of != null && r.runs < of)) {
          items.push({ kind, skill: r.skill, case: r.case_name, arm: armIn(r), runs: r.runs, of, errors: r.errors, usage: r.usage_runs ?? null, missing: false });
        }
      }
      const key = (r) => `${r.skill}\u0000${r.case_name}\u0000${armIn(r) ?? ""}`;
      const have = new Set(mine.map(key));
      const others = rs.filter((r) => r.benchmark_run_id !== run.id && block.runs.some((b) => b.id === r.benchmark_run_id));
      for (const k of uniq(others.map(key))) {
        if (have.has(k)) continue;
        const [skill, c, arm] = k.split("\u0000");
        items.push({ kind, skill, case: c, arm: arm || null, runs: 0, of, errors: 0, usage: null, missing: true });
      }
    }
    const order = (i) => `${i.kind === "complete" ? 0 : 1}\u0000${i.skill}\u0000${i.case}\u0000${SIDES.indexOf(i.arm)}`;
    items.sort((x, y) => (order(x) < order(y) ? -1 : order(x) > order(y) ? 1 : 0));
    out.push({ run, items });
  }
  return out;
}

// area "suite": the suite area's, of its runs' suites_partial flag.
function partialSection(data, block, area = null) {
  const report = partialReport(data, block);
  const pre = area ? "suite-" : "";
  const key = (k) => t(area && `suite.${k}` in I18N.STRINGS[I18N.DEFAULT_LANG] ? `suite.${k}` : k);
  if (!report.length) return "";
  // A row per partial run, its button showing the cases it fell short on in a
  // table of their own under it, as a case's button shows its detail rows.
  const cols = ["rate", "skill", "case", "runs", "errored", "tokens"];
  const rows = report.map(({ run, items }) => {
    const id = `${pre}partial-run-${run.id}`;
    const inner = items.length
      ? `<table class="partial-cases"><thead><tr>${cols.map((k) => `<th scope="col">${key(`partialReport.col.${k}`)}</th>`).join("")}</tr></thead><tbody>` +
        items.map((i) => `<tr data-rate="${i.kind}" data-skill="${esc(i.skill)}" data-case="${esc(i.case)}">` +
          `<td>${t(`rate.${i.kind}`)}</td><td>${esc(i.skill)}</td><td>${esc(i.case)}${i.arm ? `<span class="sub" data-side="${i.arm}">${t(`side.${i.arm}`)}</span>` : ""}</td>` +
          (i.missing
            ? `<td colspan="3">${t("partialReport.missing")}</td>`
            : `<td>${t("partialReport.runs", i.runs, i.of ?? "–")}</td><td>${i.errors}</td><td>${t("partialReport.runs", i.usage ?? "–", i.runs)}</td>`) +
          "</tr>").join("") + "</tbody></table>"
      : `<p class="note">${t("partialReport.unexplained")}</p>`;
    return `<tr class="partial-row" data-run="${run.id}"><td>${run.id}</td>` +
      `<th scope="row"><button type="button" class="case-toggle" aria-expanded="false" aria-controls="${id}">` +
      `<span class="run-model"><span>${esc(run.model ?? "–")}<span class="sub">${esc(vendorName(run.vendor))}</span></span>${partialMark()}</span></button></th>` +
      `<td>${items.length}</td></tr>` +
      `<tr class="detail" id="${id}" hidden><td colspan="3">${inner}</td></tr>`;
  });
  const head = ["#", t("runs.model"), t("partialReport.col.short")].map((h) => `<th scope="col">${h}</th>`).join("");
  const title = titleAt(key("partialReport.title"), block.version);
  const tables = [`<div class="scroll"><table class="partial-runs"><thead><tr>${head}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`];
  return `<section id="${pre}partial"><h2>${title}</h2><p class="note">${key("partialReport.note")}</p>${tables.join("")}</section>`;
}

// The runs table's columns: each its heading, the benchmark_runs columns it
// shows, and how it writes them. A column shows when the database has any of
// its fields; a field none of them names is shown as stored, after them.
const when = (v) => (v == null ? "–" : String(v).replace(/^(\d{4}-\d\d-\d\d)T(\d\d:\d\d).*$/, "$1 $2 UTC"));
const RUN_COLUMNS = [
  { head: () => "#", fields: ["id"], cell: (r) => esc(r.id) },
  { head: () => t("runs.started"), fields: ["started_at"], cell: (r) => esc(when(r.started_at)) },
  { head: () => t("runs.model"), fields: ["model", "vendor", "partial"],
    // The partial mark beside the model and its vendor, centred on both lines.
    cell: (r) => `<div class="run-model"><div>${esc(r.model ?? "–")}` +
      `${r.vendor == null ? "" : `<span class="sub">${esc(vendorName(r.vendor))}</span>`}</div>${r.partial ? partialMark() : ""}</div>` },
  { head: () => t("runs.commit"), fields: ["commit_sha"],
    cell: (r) => `<a href="${REPO}/commit/${encodeURIComponent(r.commit_sha)}" title="${esc(r.commit_sha)}">${esc(String(r.commit_sha).slice(0, 7))}</a>` },
  { head: () => t("runs.cli"), fields: ["cli_version"], cell: (r) => esc(r.cli_version == null ? "–" : r.cli_version) },
  { head: () => t("runs.judge"), fields: ["judge_model", "judge_transport"],
    cell: (r) => (r.judge_model == null ? "–" : `${esc(r.judge_model)}${r.judge_transport ? `<span class="sub">${t("runs.through", esc(r.judge_transport))}</span>` : ""}`) },
  { head: () => t("runs.perCase"), fields: ["complete_runs_per_case", "follow_runs_per_case"],
    cell: (r) => `${t("runs.complete", esc(r.complete_runs_per_case ?? "–"))}<span class="sub">${t("runs.follow", esc(r.follow_runs_per_case ?? "–"))}</span>` },
  { head: () => t("runs.input"), fields: ["input_tokens", "cached_input_tokens"],
    cell: (r) => `${tokens(r.input_tokens)}${r.cached_input_tokens == null ? "" : `<span class="sub">${t("runs.cached", tokens(r.cached_input_tokens))}</span>`}` },
  { head: () => t("runs.output"), fields: ["output_tokens"], cell: (r) => tokens(r.output_tokens) },
  // Its time, and beneath it the most runs it had alive at once, for a run that recorded it.
  { head: () => t("runs.time"), fields: ["duration_seconds", "concurrency"],
    cell: (r) => `${duration(r.duration_seconds)}${r.concurrency == null ? "" : `<span class="sub">${t("runs.concurrency", esc(r.concurrency))}</span>`}` },
];

// A run's suites hash, with the partial mark of its suites_partial, after
// its source commit: shown only when some run recorded suite rows.
const SUITES_COLUMN = { head: () => t("runs.suites"), fields: ["suites_hash", "suites_partial"],
  cell: (r) => (r.suites_hash == null ? "–" : `<code title="${esc(r.suites_hash)}">su-${esc(String(r.suites_hash).slice(0, 7))}</code>`) +
    (r.suites_partial ? partialMark() : "") };

function runsSection(data, version) {
  const have = data.runs.length ? Object.keys(data.runs[0]) : [];
  // The version is the section's title: every run in it is at that one.
  const named = new Set([...RUN_COLUMNS.flatMap((c) => c.fields), ...SUITES_COLUMN.fields, "skills_hash"]);
  const withSuites = (data.suites || []).length > 0;
  const columns = [
    ...RUN_COLUMNS.flatMap((c) => (withSuites && c.fields.includes("commit_sha") ? [c, SUITES_COLUMN] : [c]))
      .filter((c) => c.fields.some((f) => have.includes(f))),
    ...have.filter((f) => !named.has(f)).map((f) => ({ head: () => f, fields: [f], cell: (r) => esc(r[f] == null ? "–" : r[f]) })),
  ];
  const head = `<tr>${columns.map((c) => `<th scope="col" data-fields="${c.fields.join(" ")}">${esc(c.head())}</th>`).join("")}</tr>`;
  const body = data.runs.filter((r) => versionKey(r) === version).reverse().map((r) => `<tr data-run="${r.id}"${r.partial ? ' class="partial"' : ""}>` +
    columns.map((c) => `<td>${c.cell(r)}</td>`).join("") + "</tr>").join("");
  return `<section id="runs"><h2>${titleAt(t("runs.title"), version)}</h2><div class="scroll"><table class="runs"><thead>${head}</thead><tbody>${body}</tbody></table></div></section>`;
}

// The menu of skills versions the sections below it show, newest first: each with the
// day of its latest run and how many runs are at it, with the full ID available.
// area "suite": the suite area's, of suites versions.
function versionPicker(data, version, area = null) {
  const options = versionsOf(data.runs).map((b) => {
    const last = b.runs[b.runs.length - 1];
    return `<option value="${esc(b.version)}" title="${esc(versionLabel(b.version, true))}"${b.version === version ? " selected" : ""}>` +
      `${esc(t("version.option", versionLabel(b.version), String(last.started_at ?? "").slice(0, 10), b.runs.length))}</option>`;
  }).join("");
  return `<div class="version-pick"><label>${t(area ? "suite.version.label" : "version.label")} <select id="${area ? "suite-version" : "version"}">${options}</select></label>` +
    `<details><summary>${t("version.full")}</summary><code>${esc(versionLabel(version, true))}</code></details></div>`;
}

// The suite area's data, read as the skill report's is: its runs those with
// suite rows, each at its suites version, partial its suites_partial; its
// complete rows the suite rows, each suite's name in skill; no follow rate.
function suiteView(data) {
  const ids = new Set(data.suites.map((r) => r.benchmark_run_id));
  const runs = data.runs.filter((r) => ids.has(r.id)).map((r) => ({ ...r, partial: r.suites_partial ? 1 : 0, [PAIR]: pairKey(r) }));
  return { runs, complete: data.suites, suites: [], follow: [], graders: [], missing: [] };
}

// A card per suite measured at the block's suites version, each charting its
// whole history: without any skill, then with the whole set.
function suiteCardsSection(view, block, colors) {
  const cards = block.skills.map((suite) => {
    const card = skillCard(view, suite);
    let layers = suiteRates().filter((r) => card[r.rate]).map((r) => ({ ...r, series: card[r.rate] }));
    // A suite whose runs measured its controls alone: its slots, no line.
    if (!layers.length) layers = [{ ...suiteRates()[0], series: cardSeries(view.runs, [], suite, completeFigure) }];
    return `<a class="card suite" href="#suite-${slug(suite)}" data-suite="${esc(suite)}"><div class="name">${esc(suite)}</div>${chartSvg(layers, colors, true)}</a>`;
  }).join("");
  return `<section id="suites"><h2>${t("suites.title")}</h2><p class="note">${t("suites.note")}</p>` +
    `${cardKey(view, colors, suiteRates())}<div class="cards">${cards}</div></section>`;
}

// The suite area, or "" with no suite row: its cards, its menu of suites
// versions, the newest unless `version` names another, the complete rate of
// `suite`, else the first card's, and its partial report.
function suiteArea(data, version, suite) {
  if (!data.suites || !data.suites.length) return "";
  const view = suiteView(data);
  const block = blockAt(view, version);
  const shown = block.skills.includes(suite) ? suite : block.skills[0];
  // Each model in the colour it has in the skill report.
  const models = new Set(view.runs.map(modelKey));
  const colors = new Map([...colorsOf(data.runs)].filter(([m]) => models.has(m)));
  const places = block.skills.map((s) => skillBlock("complete", s, block, view, shown, "suite")).join("");
  return [
    suiteCardsSection(view, block, colors),
    versionPicker(view, block.version, "suite"),
    `<section id="suite-complete"><h2>${titleAt(t("suite.rate.title"), block.version)}</h2><p class="note">${t("suite.lede")}</p>${places}</section>`,
    partialSection(view, block, "suite"),
  ].join("");
}

// The whole page below the header, or "" with no benchmark run: the cards of
// the skills measured at one version, the newest unless `version` names another,
// each across every run, then the sections at that version, showing `skill`
// when it has a card there, else the first card's; then the suite area, at
// `suiteVersion`, showing `suite`, as suiteArea has them.
function renderPage(data, version, skill, suiteVersion, suite) {
  if (!data || !data.runs || !data.runs.length) return "";
  const block = blockAt(data, version);
  const shown = block.skills.includes(skill) ? skill : block.skills[0];
  return [
    cardsSection(data, block),
    versionPicker(data, block.version),
    rateSection("complete", data, block, shown),
    rateSection("follow", data, block, shown),
    partialSection(data, block),
    suiteArea(data, suiteVersion, suite),
    runsSection(data, block.version),
    graderDialogHtml(),
  ].join("");
}

// The dialog a grader's Details button opens, with its description.
const graderDialogHtml = () => '<dialog id="grader-dialog" aria-labelledby="grader-dialog-title">' +
  '<h3 id="grader-dialog-title"></h3><p class="dialog-meta"></p><div class="dialog-desc"></div>' +
  `<form method="dialog"><a class="dialog-file" target="_blank" rel="noopener"></a><button type="submit">${t("dialog.close")}</button></form></dialog>`;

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

// Each area's cards and the sections they choose what to show in.
const AREAS = { skills: ["complete", "follow"], suites: ["suite-complete"] };
const nameOf = (card) => card.dataset.skill ?? card.dataset.suite;

// Shows only `skill` in the rate sections of `area`, the skill report's or
// the suite area's, its heading and its table or note, and marks its card
// chosen.
function select(skill, area = "skills") {
  for (const card of document.querySelectorAll(`#${area} .card`)) {
    card.classList.toggle("selected", nameOf(card) === skill);
    if (nameOf(card) === skill) card.setAttribute("aria-current", "true");
    else card.removeAttribute("aria-current");
  }
  for (const kind of AREAS[area]) {
    for (const place of document.getElementById(kind)?.querySelectorAll(".skill-block") || []) place.hidden = place.dataset.skill !== skill;
  }
}

// Which skill the rate sections show, given the cards on the page, each
// { skill, href }: the card the address `hash` names, else `before`, the skill
// shown until now, else the first card's. A skill with no card at the version
// chosen is passed over, so the page stays on something measured there. null
// with no card.
function skillShown(cards, hash, before) {
  const named = hash ? cards.find((c) => c.href === hash) : undefined;
  if (named) return named.skill;
  if (before && cards.some((c) => c.skill === before)) return before;
  return cards.length ? cards[0].skill : null;
}

const cardsOnPage = (area = "skills") => [...document.querySelectorAll(`#${area} .card`)].map((c) => ({ skill: nameOf(c), href: c.getAttribute("href") }));

// The rate sections show one skill at a time: at first the one the page's
// address names, so a link to a skill opens on it, else the first card's; then
// the card chosen. Choosing a card puts its link in the address, for sharing,
// and leaves the page where it is; a click meant to open the link elsewhere,
// with a modifier key held, is left to the browser.
function cards(root) {
  root.addEventListener("click", (e) => {
    const card = e.target.closest && e.target.closest(".card");
    if (!card || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    e.preventDefault();
    history.replaceState(null, "", card.getAttribute("href"));
    select(nameOf(card), card.closest("#suites") ? "suites" : "skills");
  });
  // The address naming a skill, on opening the page or edited after: its
  // card chosen and its section brought into view.
  const follow = (area) => {
    const named = cardsOnPage(area).find((c) => location.hash && c.href === location.hash);
    if (named) {
      select(named.skill, area);
      document.getElementById(location.hash.slice(1))?.scrollIntoView();
    }
    return named;
  };
  window.addEventListener("hashchange", () => { follow("skills"); follow("suites"); });
  for (const area of Object.keys(AREAS)) {
    if (follow(area)) continue;
    const skill = skillShown(cardsOnPage(area), location.hash, null);
    if (skill) select(skill, area);
  }
}

// A grader's Details button opens the dialog with its name, its case and type,
// its description, and a link to its file in the repo at the run's commit; the dialog closes on Close, Escape or a click outside it.
function graderDialog(root) {
  // The dialog is part of the page, made again when the language changes: it
  // is looked up on each click.
  root.addEventListener("click", (e) => {
    const dialog = document.getElementById("grader-dialog");
    if (!dialog) return;
    if (e.target === dialog) { dialog.close(); return; }
    const b = e.target.closest && e.target.closest(".grader-details");
    if (!b) return;
    dialog.querySelector("#grader-dialog-title").textContent = b.dataset.grader;
    dialog.querySelector(".dialog-meta").textContent = `${b.dataset.skill} / ${b.dataset.case} · ${b.dataset.type}`;
    dialog.querySelector(".dialog-desc").textContent = b.nextElementSibling.textContent;
    const file = dialog.querySelector(".dialog-file");
    file.href = b.dataset.url;
    file.textContent = t("dialog.file", b.dataset.commit);
    dialog.showModal();
  });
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

// The header's words in the page's language: each element marked
// data-i18n, the line naming the database and the source with their links
// kept, the language menu, and the document's own language and title.
function header() {
  document.documentElement.lang = LANG;
  document.title = t("page.title");
  for (const el of document.querySelectorAll("[data-i18n]")) el.textContent = t(el.dataset.i18n);
  const from = document.getElementById("read-from");
  const links = { db: '<a href="bench.db">bench.db</a>', repo: `<a href="${REPO}">jackey8616/skills</a>` };
  from.innerHTML = esc(t("page.readFrom")).replace(/\{(db|repo)\}/g, (_, k) => links[k]);
  const menu = document.getElementById("lang");
  menu.replaceChildren(...I18N.LANGS.map((l) => Object.assign(document.createElement("option"),
    { value: l, textContent: I18N.STRINGS[l]["lang.name"], selected: l === LANG })));
}

// The skills version the sections show, and the suites version the suite
// area shows; the newest until one is chosen.
let VERSION;
let SUITE_VERSION;

// Fills the page in for `data` in the page's language at VERSION. When the
// language or the skills version changes, the cases open stay, and so does the skill
// shown, unless the version chosen has no card of it: then the one the address
// names, else the first card's.
function render(data) {
  const shown = Object.fromEntries(Object.keys(AREAS).map((area) => [area, document.querySelector(`#${area} .card.selected`)]));
  const open = [...document.querySelectorAll('.case-toggle[aria-expanded="true"]')].map((b) => b.getAttribute("aria-controls"));
  header();
  document.getElementById("status").textContent = statusText(data);
  document.getElementById("page").innerHTML = renderPage(data, VERSION, undefined, SUITE_VERSION);
  for (const area of Object.keys(AREAS)) {
    const skill = shown[area] ? skillShown(cardsOnPage(area), location.hash, nameOf(shown[area])) : null;
    if (skill) select(skill, area);
  }
  for (const b of document.querySelectorAll(".case-toggle")) {
    if (!open.includes(b.getAttribute("aria-controls"))) continue;
    b.setAttribute("aria-expanded", "true");
    for (const id of b.getAttribute("aria-controls").split(" ")) document.getElementById(id).hidden = false;
  }
}

async function main() {
  let stored = null;
  try { stored = localStorage.getItem("lang"); } catch (e) { /* storage blocked: the browser's language decides */ }
  setLang(I18N.pickLang(location.search, stored, navigator.languages || [navigator.language]));
  header();
  const page = document.getElementById("page");
  try {
    const data = loadData(await load());
    render(data);
    cards(page);
    popups(page);
    graderDialog(page);
    caseToggles(page);
    const again = () => render(data);
    document.getElementById("lang").addEventListener("change", (e) => {
      setLang(e.target.value);
      try { localStorage.setItem("lang", LANG); } catch (err) { /* not kept: chosen again next visit */ }
      again();
    });
    // The version menu is part of the page, made again on each render.
    page.addEventListener("change", (e) => {
      if (e.target.id === "version") VERSION = e.target.value;
      else if (e.target.id === "suite-version") SUITE_VERSION = e.target.value;
      else return;
      again();
    });
  } catch (e) {
    document.getElementById("status").textContent = t("status.error", e.message);
  }
}

// In a browser, fill the page in; under node, export the helpers for site/app.test.js.
if (typeof document !== "undefined") main();
else if (typeof module !== "undefined") {
  module.exports = {
    setLang, t, notShownText, tokens, tokensShort, statusText, countRuns, loadData, rows, completeFigure, gapFigure, points, followFigure, latestRuns, compareBlocks, versionsOf, blockAt,
    cardSeries, skillCard, partialReport, renderPage, skillShown, versionKey, versionLabel, esc, suiteView,
  };
}
