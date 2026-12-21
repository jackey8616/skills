// The benchmark dashboard. Reads bench.db with sql.js, in the browser, and
// shows each benchmark run's two rates, kept apart and never as one figure:
// the complete rate, the share of runs that reached a case's outcome, on each
// of a case's two sides, with the skill and without it, and the gap between
// them, with minus without, in percentage points, a skill's the mean of its
// cases' over those both sides scored, its controls left out; then the follow
// rate, how well the skill's graders say its instructions were followed. A
// rate leaves out the runs that errored, and says so beside it: an errors mark
// by a gap with a side that has any, the count by a follow rate. A benchmark
// run recorded before the sides were has no row with the skill: that side is
// not measured. A run without the skill, or the case, says not run.
//
// The page, top to bottom: the menu of skills versions, which decides
// everything under it; the complete rate, a card per skill with an outcome
// check and in it a row per model, a dumbbell: a ring at the rate without the
// skill, a dot at the rate with it and a line between them, both rates and the
// gap written beside it; the follow rate, a row per skill and a column
// per model, each cell its mean score and the runs that passed every grader,
// tinted the more the lower the score; the suite area, below; and every
// benchmark run at the version, each partial one with how many of its cases
// went short. Both rates show each model's latest run at the version, whatever
// its vendor, its id or CLI version.
//
// The details are in one dialog, never in the page: a row, a cell and a count
// of cases short are each a button that opens it. For a rate it lists one
// model's cases of one skill, a menu to change the model, and beside them the
// case chosen: for the complete rate its outcome counts and its resources per
// run, a figure per side, and the same case in every model; for the follow
// rate its graders' passes, each opening to its description. All cases, the
// first row, shows the skill's pooled counts, or its tokens and time, and the
// model's rates at each version it was measured at. For a run's cases short it
// lists them.
//
// A control, a complete_results row bench.py marked control = 1, is a case
// whose right outcome needs no skill: its post-check.sh says so
// (docs/writing-cases.md). Its rows stay out of a card's rates and gap, and
// All cases'. The dialog lists them apart, under Controls, each with its false
// alarms with the skill, the runs that missed of those that didn't error, in
// the gap's place, and All cases counts both sides'. A row with no mark, from
// a database before the column or a run whose skills tree wasn't there to
// read, is not a control. A run whose rows of a skill are all controls ran it:
// its rates say not measured, not not run. The follow rate counts controls as
// any case.
//
// A suite, a set of skills measured together (suites/<name>/tests/evals/),
// has complete_results rows of its own, their suite its name. They are kept
// apart at load: the skill report above reads only the rows with no suite,
// and its runs' partial flag, so a suite never counts in a skill's card, and a
// change under suites/ alone adds no version to its menu. With any suite row,
// the suite area follows the follow rate: its own menu of versions, each the
// pair of a run's skills and suites hashes, only those some run recorded suite
// rows at, and a card per suite as a skill's, opening the same dialog. It has
// no follow rate: a suite has no graders. The runs table then has a Suites
// column, with how many suite cases went short, read from the runs'
// suites_partial. With no suite row, the page has neither.
//
// No build step: plain JS, sql.js from a pinned CDN URL, its WASM fetched from
// the same version with an SRI check. The page, and what the dialog shows, are
// each built as one HTML string, so node can test what they show
// (site/app.test.js) with no DOM.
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
// oneSided, missing }. runs is null with no benchmark_runs table; missing names
// each result table the database lacks, whose rows are then []. complete holds
// the complete_results rows of skills, those whose suite is NULL (every row,
// in a database without the column), suites the others, the suite area's.
// oneSided holds the ids of the runs from before the sides, whose evaluator
// ran each case without the skill alone: those before the first run with a row
// with the skill, but for one at the commit of a run that has such a row, and
// one whose concurrency is recorded, which bench.py does only since the sides.
function loadData(db) {
  const tables = new Set(rows(db, "SELECT name FROM sqlite_master WHERE type = 'table'").map((r) => r.name));
  if (!tables.has("benchmark_runs")) return { runs: null, complete: [], suites: [], follow: [], graders: [], oneSided: new Set(), missing: [] };
  const missing = RESULT_TABLES.filter((t) => !tables.has(t));
  const read = (t, order) => (tables.has(t) ? rows(db, `SELECT * FROM ${t} ORDER BY ${order}`) : []);
  const complete = read("complete_results", "benchmark_run_id, skill, case_name");
  const runs = rows(db, "SELECT * FROM benchmark_runs ORDER BY id");
  const sided = new Set(sideRows(complete, "with").map((r) => r.benchmark_run_id));
  const first = Math.min(...sided);
  const commits = new Set(runs.filter((r) => sided.has(r.id)).map((r) => r.commit_sha));
  return {
    runs,
    complete: complete.filter((r) => r.suite == null),
    suites: complete.filter((r) => r.suite != null),
    follow: read("follow_results", "benchmark_run_id, skill, case_name"),
    graders: read("graders", "benchmark_run_id, skill, case_name, position"),
    oneSided: new Set(runs.filter((r) => r.concurrency == null && r.id < first && !commits.has(r.commit_sha)).map((r) => r.id)),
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

// A complete rate case's two sides, the arm of its rows, in the order a gap
// takes one from the other. A row with no arm, from a database recorded before
// the sides, is without the skill.
const SIDES = ["with", "without"];
const armOf = (r) => (r.arm == null ? "without" : r.arm);
const sideRows = (rs, arm) => rs.filter((r) => armOf(r) === arm);

// The gap over rows of complete_results of both sides, of one case or of a
// skill's cases: { measured, value, errors, cases, shared }. A case's gap is
// its with-skill rate minus its without-skill one, each over its own runs that
// didn't error; value is the mean of those gaps, each case weighted alike,
// over the shared cases, those with a run that didn't error on both sides,
// null when none is. cases counts the cases with a row; shared, the shared
// ones. measured is false when a side has no row of any case; errors, whether
// any side has a run that errored.
function gapFigure(rs) {
  const byCase = new Map();
  for (const r of rs) {
    const key = `${r.skill}\u0000${r.case_name}`;
    if (!byCase.has(key)) byCase.set(key, []);
    byCase.get(key).push(r);
  }
  const diffs = [];
  for (const mine of byCase.values()) {
    const [w, wo] = SIDES.map((arm) => completeFigure(sideRows(mine, arm)).rate);
    if (w != null && wo != null) diffs.push(w - wo);
  }
  return {
    measured: SIDES.every((arm) => sideRows(rs, arm).length > 0),
    value: diffs.length ? diffs.reduce((a, b) => a + b, 0) / diffs.length : null,
    errors: rs.some((r) => r.errors > 0),
    cases: byCase.size,
    shared: diffs.length,
  };
}

// A follow rate over rows of follow_results: the runs, those that passed every
// grader and those that errored, pooled, and the mean of the rows' scores.
function followFigure(rs) {
  const passes = rs.reduce((n, r) => n + r.passes, 0);
  const runs = rs.reduce((n, r) => n + r.runs, 0);
  const errors = rs.reduce((n, r) => n + r.errors, 0);
  const scores = rs.map((r) => r.score).filter((s) => s != null);
  return {
    passes, runs, errors,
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

// The versions benchmark runs were recorded at, newest first: each with every
// run at it, in id order, whatever the vendor or CLI version.
function versionsOf(runs) {
  const blocks = new Map();
  for (const r of runs) {
    const k = versionKey(r);
    if (!blocks.has(k)) blocks.set(k, { version: k, runs: [] });
    blocks.get(k).runs.push(r);
  }
  return [...blocks.values()].sort((a, b) => b.runs[b.runs.length - 1].id - a.runs[a.runs.length - 1].id);
}

const uniq = (xs) => [...new Set(xs)];
const skillsOf = (rs) => uniq(rs.map((r) => r.skill)).sort();

// What the page shows at `version`: runs, each model's latest run at it, whose
// rates it shows; all, every run at it; and the skills any of all has rows of
// in either rate. With no version given, or one no run is at, the newest
// version's.
function blockAt(data, version) {
  const all = versionsOf(data.runs);
  const at = all.find((b) => b.version === version) || all[0];
  const ids = new Set(at.runs.map((r) => r.id));
  const measured = (rs) => rs.filter((r) => ids.has(r.benchmark_run_id));
  const skills = uniq([...skillsOf(measured(data.follow)), ...skillsOf(measured(data.complete))]).sort();
  return { version: at.version, runs: latestRuns(at.runs), all: at.runs, skills };
}
const casesOf = (rs, skill) => uniq(rs.filter((r) => r.skill === skill).map((r) => r.case_name)).sort();

// ---- Rendering ---------------------------------------------------------------

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (v) => (v == null ? "–" : `${Math.round(v * 100)}%`);
const slug = (s) => String(s).replace(/[^A-Za-z0-9_-]/g, "-");
const num = (v) => (v == null ? "–" : Number(v).toLocaleString("en-US"));
const attrs = (o) => Object.entries(o).filter(([, v]) => v != null).map(([k, v]) => ` data-${k}="${esc(v)}"`).join("");
const partialMark = () => `<span class="partial-mark" title="${esc(t("partial.title"))}">${esc(t("partial"))}</span>`;
const chip = (text) => `<span class="chip">${esc(text)}</span>`;

// A chevron, pointing right: a row that opens, or a grader's description to
// show, which style.css turns down once shown.
const CHEVRON = '<svg class="chevron" viewBox="0 0 12 12" aria-hidden="true"><path d="M4.5 2.5 8 6 4.5 9.5"/></svg>';

// A string of the suite area's own where it has one, suite.<key>, else the
// skill report's.
const inArea = (area, key) => (area && `suite.${key}` in I18N.STRINGS[I18N.DEFAULT_LANG] ? `suite.${key}` : key);

function duration(s) {
  if (s == null) return "–";
  if (s < 120) return t("dur.s", Math.round(s));
  return t("dur.min", Math.floor(s / 60), Math.round(s % 60));
}

// A token count, in thousands from a thousand and in millions from a million:
// "879", "312.3k", "1.23M". One that would round up to "1000.0k" is written in
// millions.
function tokensShort(v) {
  if (v == null) return "–";
  if (v >= 999950) return t("tokens.M", (v / 1e6).toFixed(2));
  if (v >= 1000) return t("tokens.k", (v / 1e3).toFixed(1));
  return num(v);
}

// A run's CLI and its version: "Claude Code 2.1.314", the vendor's name
// before a version that doesn't name its CLI; "codex-cli 0.177.1" as stored.
function cliText(run) {
  const v = run.cli_version == null ? "–" : String(run.cli_version);
  const vendor = vendorName(run.vendor);
  const suffix = ` (${vendor})`;
  const bare = v.endsWith(suffix) ? v.slice(0, -suffix.length) : v;
  return /^[a-z]/i.test(bare) ? bare : `${vendor} ${bare}`;
}

// The UTC day a run started, or with short its month and day alone; "" with
// none recorded.
function dayOf(run, short = false) {
  const m = String(run.started_at ?? "").match(/^(\d{4})-(\d\d)-(\d\d)/);
  return m ? t(short ? "date.short" : "date.day", ...m.slice(1).map(Number)) : "";
}

// The order the page lists runs' models in: by vendor, those of VENDORS first;
// Claude's by tier, the largest first; then by run id, as Codex's are.
const TIERS = ["fable", "opus", "sonnet", "haiku"];
function inOrder(runs) {
  const at = (list, i) => (i < 0 ? list.length : i);
  const vendors = Object.keys(VENDORS);
  const vendor = (r) => at(vendors, vendors.indexOf(r.vendor));
  const tier = (r) => at(TIERS, TIERS.findIndex((x) => String(r.model).includes(x)));
  const named = (a, b) => (a.vendor === b.vendor ? 0 : a.vendor < b.vendor ? -1 : 1);
  return [...runs].sort((a, b) => vendor(a) - vendor(b) || named(a, b) || tier(a) - tier(b) || a.id - b.id);
}

// A run's model as a list of `runs` names it, its vendor added when two
// vendors' runs there share the name.
const modelIn = (run, runs) => (runs.some((r) => r.model === run.model && r.vendor !== run.vendor) ? modelLabel(run) : String(run.model ?? "–"));

// The rows of a run, and of a skill, and of a case when it is given.
const rowsIn = (rs, run, skill, c = null) => rs.filter((r) => r.benchmark_run_id === run.id && r.skill === skill && (c == null || r.case_name === c));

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
const versionCode = (version) => `<code title="${esc(versionLabel(version, true))}">${esc(versionLabel(version))}</code>`;

// ---- The complete rate's rows

// Beside a gap one of whose sides has runs that errored, left out of its rate.
const errorsMark = () => `<span class="errors-mark" title="${esc(t("gap.errorsTitle"))}">${esc(t("gap.errors"))}</span>`;

// A gap in percentage points: a green ▲ before them when the skill's side is
// higher, a red ▼ when it is lower, as ▲ 46 pp and ▼ 20 pp; = alone when they
// round to 0.
function points(v) {
  const n = Math.round(v * 100);
  if (n === 0) return `<span class="gap-mark even" title="${esc(t("gap.evenTitle"))}">=</span>`;
  const up = n > 0;
  return `<span class="gap-mark ${up ? "up" : "down"}" title="${esc(t(up ? "gap.upTitle" : "gap.downTitle"))}">${up ? "▲" : "▼"}</span> ${t("gap.pp", Math.abs(n))}`;
}

// A gap as a row writes it: its points and its errors mark, – with no shared
// case or a side not measured; under it, over how many of its cases it is,
// when not over them all.
function gapText(g) {
  const mark = g.errors ? errorsMark() : "";
  if (!g.measured) return `<span title="${esc(t("gap.notMeasured"))}">–</span>${mark}`;
  if (g.value == null) return `<span title="${esc(t("gap.noRate"))}">–</span>${mark}`;
  return `${points(g.value)}${mark}${g.shared < g.cases ? `<span class="sub">${t("gap.shared", g.shared, g.cases)}</span>` : ""}`;
}

// Why the gap over `rs` isn't the distance between the dumbbell's marks, ""
// when it is, to half a point: each mark is a side's runs pooled, the gap the
// mean over the cases both sides scored, so runs that errored, or cases one
// side lacks, can part the two, even turn one's sign.
function gapNote(rs) {
  const g = gapFigure(rs);
  const [w, wo] = SIDES.map((arm) => completeFigure(sideRows(rs, arm)).rate);
  if (wo == null || w == null) return "";
  if (g.value == null) return t("gap.noRate");
  return Math.abs(g.value - (w - wo)) < 0.005 ? "" : t("gap.mean", g.shared);
}

// What a control's row has in the gap's place: its false alarms with the
// skill, the runs that missed of those that didn't error, in red with any,
// and the errors mark when a run of either side errored.
function alarmsText(rs) {
  const mark = rs.some((r) => r.errors > 0) ? errorsMark() : "";
  const mine = sideRows(rs, "with");
  if (!mine.length) return `<span title="${esc(t("gap.notMeasured"))}">–</span>${mark}`;
  const f = completeFigure(mine);
  const missed = f.runs - f.errors - f.reached;
  return `<span class="false-alarms${missed ? " some" : ""}">${t("control.falseAlarms", missed, f.runs - f.errors)}</span>${mark}`;
}

// A dumbbell on a 0 to 100% track: a ring at the rate without the skill, a dot
// at the rate with it and the line between them, red when the dot is the
// lower; an end with no rate left out, and the line with it. The rates are
// written beside it, so it is hidden from a screen reader.
function dumbbell(without, withSkill) {
  const x = (v) => (v * 100).toFixed(1);
  let s = "";
  if (without != null && withSkill != null && without !== withSkill) {
    const from = Math.min(without, withSkill);
    s += `<span class="line${withSkill < without ? " down" : ""}" style="left:${x(from)}%;width:${x(Math.max(without, withSkill) - from)}%"></span>`;
  }
  if (without != null) s += `<span class="ring" style="left:${x(without)}%"></span>`;
  if (withSkill != null) s += `<span class="dot" style="left:${x(withSkill)}%"></span>`;
  return `<span class="plot" aria-hidden="true"><span class="track">${s}</span></span>`;
}

// The cells of a complete rate row after its name: the dumbbell, each side's
// rate, without the skill then with it in bold, and the gap, or a control's
// false alarms. rs are the rows its figures are over; ran, whether the run has
// any row of the case or the skill, the controls rs leaves out included: with
// none it is not run, and a side rs has no row of is not measured.
function rateCells(rs, ran = rs.length > 0, control = false) {
  if (!ran) return `${dumbbell(null, null)}<span role="cell" aria-colspan="3" class="rate none not-run">${t("notRun")}</span>`;
  const figure = (arm) => (sideRows(rs, arm).length ? completeFigure(sideRows(rs, arm)) : null);
  const [wo, w] = [figure("without"), figure("with")];
  const cell = (side, f, text) => `<span role="cell" class="rate${f ? "" : " none"}"${attrs({ side })}>${f ? text : t("notMeasured")}</span>`;
  return dumbbell(wo && wo.rate, w && w.rate) + cell("without", wo, wo && pct(wo.rate)) + cell("with", w, w && `<b>${pct(w.rate)}</b>`) +
    `<span role="cell" class="gap">${control ? alarmsText(rs) : gapText(gapFigure(rs))}</span>`;
}

// The head of a table of dumbbells: what its rows are, the track's scale, each
// side and the gap.
function rateHead(first, area = null) {
  const col = (text, cls) => `<span role="columnheader" class="${cls}">${text}</span>`;
  const scale = [0, 50, 100].map((v) => `<span style="left:${v}%">${v}%</span>`).join("");
  return `<div role="row" class="row head">${col(first, "name")}<span class="plot" aria-hidden="true"><span class="scale">${scale}</span></span>` +
    `${col(t(inArea(area, "column.without")), "rate")}${col(t(inArea(area, "column.with")), "rate")}${col(t("column.gap"), "gap")}</div>`;
}

// A table of rows laid out on one grid, its columns style.css's by class: a
// table of dumbbells, or of figures alone.
const rowsTable = (cls, label, body) => `<div role="table" class="rows ${cls}" aria-label="${esc(label)}">${body}</div>`;

// ---- The complete rate

// What a row's pop-up says: the skill and the model, each side's rate and its
// counts, why the gap isn't their difference when it isn't, and the run with
// how many of its runs errored.
function rowTip(skill, run, rs, area) {
  const side = (arm) => {
    const mine = sideRows(rs, arm);
    if (!mine.length) return t("notMeasured");
    const f = completeFigure(mine);
    return t("tip.side", pct(f.rate), f.reached, f.runs - f.errors);
  };
  return [`${skill}, ${run.model}`, t(inArea(area, "tip.sides"), side("without"), side("with")), gapNote(rs), t("tip.run", run.id, completeFigure(rs).errors)].filter(Boolean).join("\n");
}

// A skill's card, or with area "suite" a suite's: its name, how many cases its
// rates are over and the runs each side of one had, and a row per model at the
// version, a space between vendors. A row is a button that opens the dialog on
// it, but for a run that has no row of the skill. The card's id is what a link
// to the skill names.
function rateCard(data, block, skill, area = null) {
  const runs = inOrder(block.runs);
  const mine = data.complete.filter((r) => r.skill === skill && runs.some((run) => run.id === r.benchmark_run_id));
  const measured = counted(mine);
  const cases = casesOf(measured, skill).length;
  const per = measured.map((r) => r.runs);
  const meta = cases ? `<span class="meta">${t("card.meta", cases, Math.min(...per), Math.max(...per))}</span>` : "";
  const rows = runs.map((run, i) => {
    const rs = rowsIn(measured, run, skill);
    const ran = rowsIn(mine, run, skill).length > 0;
    const name = esc(modelIn(run, runs));
    const button = ran ? `<button type="button" aria-haspopup="dialog"${attrs({ open: "complete", area, skill, run: run.id })}>${name}</button>` : name;
    return `<div role="row" class="row${ran ? " opens" : ""}${i && runs[i - 1].vendor !== run.vendor ? " apart" : ""}"` +
      `${attrs({ figure: "complete", skill, run: run.id, tip: ran ? rowTip(skill, run, rs, area) : null })}>` +
      `<span role="rowheader" class="name">${button}${run.partial ? partialMark() : ""}</span>${rateCells(rs, ran)}${ran ? CHEVRON : ""}</div>`;
  });
  return `<article class="card" id="${area || "complete"}-${slug(skill)}"${attrs({ skill })}><div class="card-head"><h3>${esc(skill)}</h3>${meta}</div>` +
    `${rowsTable("models", skill, rateHead(t("runs.model"), area) + rows.join(""))}</article>`;
}

// The key to a dumbbell's marks.
function rateKey(area = null) {
  const mark = (marks, text) => `<span class="key"><span class="marks" aria-hidden="true">${marks}</span>${text}</span>`;
  const [ring, dot] = ['<span class="ring"></span>', '<span class="dot"></span>'];
  return `<div class="keys">${mark(ring, t(inArea(area, "column.without")))}${mark(dot, t(inArea(area, "column.with")))}${mark(ring + dot, t("key.same"))}</div>`;
}

// A section's title, what it shows, and beside them its key.
const sectionHead = (title, note, key = "") => `<div class="section-head"><div><h2>${title}</h2><p class="note">${note}</p></div>${key}</div>`;

// The skills a result table has rows of from any run at the block's version,
// the runs a later one hides included.
const measuredIn = (rs, block) => skillsOf(rs.filter((r) => block.all.some((run) => run.id === r.benchmark_run_id)));

// Under a rate's skills, those of the page it has no figures of, and why.
function leftOut(key, block, shown) {
  const names = block.skills.filter((s) => !shown.includes(s)).map(esc);
  return names.length ? `<p class="note left-out">${t(key, names)}</p>` : "";
}

function completeSection(data, block) {
  const skills = measuredIn(data.complete, block);
  const cards = skills.map((skill) => rateCard(data, block, skill)).join("");
  return `<section id="complete">${sectionHead(t("complete.title"), t("complete.note"), skills.length ? rateKey() : "")}` +
    `${cards ? `<div class="cards">${cards}</div>` : ""}${leftOut("complete.leftOut", block, skills)}</section>`;
}

// ---- The follow rate

// The runs that passed every grader, of those that didn't error, and how many
// did when any did.
const passesText = (f) => t("follow.passes", f.passes, f.runs - f.errors, f.errors);

// How much a score's cell is tinted, in percent of the accent colour: none at
// 100%, TINT at `low`, the lowest score of the page or 92% when none is under
// it, so that a page of near misses doesn't look like one of failures.
const TINT = 40;
const TINT_LOW = 92;
const tintOf = (score, low) => Math.round(((100 - score) / (100 - low)) * TINT);

// A row per skill, a column per model: each cell the mean score of the skill's
// cases and under it the runs that passed every grader, a button that opens
// the dialog on it. A row's id is what a link to the skill names.
function followSection(data, block) {
  const runs = inOrder(block.runs);
  const skills = measuredIn(data.follow, block);
  const score = (f) => (f.score == null ? null : Math.round(f.score * 100));
  const figures = skills.map((skill) => runs.map((run) => {
    const rs = rowsIn(data.follow, run, skill);
    return rs.length ? followFigure(rs) : null;
  }));
  const low = Math.min(TINT_LOW, ...figures.flat().filter((f) => f && f.score != null).map(score));
  const swatches = [0, 1, 2, 3, 4].map((i) => `<span class="swatch" style="--tint:${(i * TINT) / 4}%"></span>`).join("");
  const key = `<div class="keys"><span class="key">100%<span class="swatches" aria-hidden="true">${swatches}</span>${low}%</span></div>`;
  const head = runs.map((run) => `<th scope="col"${attrs({ run: run.id })}><span class="model">${esc(run.model ?? "–")}</span>` +
    `<span class="vendor">${esc(vendorName(run.vendor))}${run.partial ? partialMark() : ""}</span></th>`).join("");
  const body = skills.map((skill, i) => `<tr id="follow-${slug(skill)}"${attrs({ skill })}><th scope="row">${esc(skill)}</th>${runs.map((run, j) => {
    const f = figures[i][j];
    const a = attrs({ figure: "follow", skill, run: run.id });
    if (!f) return `<td class="none"${a}>${t("notRun")}</td>`;
    const tint = f.score == null ? 0 : tintOf(score(f), low);
    return `<td${a}><button type="button" class="cell" aria-haspopup="dialog"${attrs({ open: "follow", skill, run: run.id })}${tint ? ` style="--tint:${tint}%"` : ""}>` +
      `<b>${pct(f.score)}</b><span class="small">${passesText(f)}</span></button></td>`;
  }).join("")}</tr>`).join("");
  return `<section id="follow">${sectionHead(t("follow.title"), t("follow.note"), skills.length ? key : "")}` +
    `${skills.length ? `<div class="panel scroll"><table class="grid"><thead><tr><th scope="col">${t("column.skill")}</th>${head}</tr></thead><tbody>${body}</tbody></table></div>` : ""}` +
    `${leftOut("follow.leftOut", block, skills)}</section>`;
}

// ---- The benchmark runs

// The cases a partial run went short on: for each partial run of `runs`, those
// the rates show unless given, what the database says of them. A case of
// either rate whose runs errored or fell short of the run's runs per case, and
// one it has no row of and should: bench.py runs every case at a version for
// the follow rate, a suite's aside, and one with an outcome check on both
// sides, so a row of a case in any run at the version, this one or another,
// shown or not, says what each has. A run from before the sides lacks no side
// with the skill: it had none to run. Why a run errored isn't recorded
// (bench.py keeps no run's output), nor that the cases changed while it ran: a
// partial run none of its cases explains has no item. Returns
// [{ run, items: [{ kind, skill, case, arm, runs, of, errors, usage, missing }] }];
// a complete rate item is a case's side, its arm with or without, a follow
// rate item's arm null.
function partialReport(data, block, runs = block.runs) {
  const out = [];
  const atVersion = (rs) => rs.filter((r) => block.all.some((b) => b.id === r.benchmark_run_id));
  const outcomes = atVersion(data.complete);
  const due = {
    complete: outcomes.flatMap((r) => SIDES.map((arm) => ({ ...r, arm }))),
    follow: [...atVersion(data.follow), ...outcomes.filter((r) => r.suite == null)],
  };
  for (const run of runs.filter((r) => r.partial)) {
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
      for (const k of uniq(due[kind].map(key))) {
        if (have.has(k)) continue;
        const [skill, c, arm] = k.split("\u0000");
        if (arm === "with" && data.oneSided.has(run.id)) continue;
        items.push({ kind, skill, case: c, arm: arm || null, runs: 0, of, errors: 0, usage: null, missing: true });
      }
    }
    const order = (i) => `${i.kind === "complete" ? 0 : 1}\u0000${i.skill}\u0000${i.case}\u0000${SIDES.indexOf(i.arm)}`;
    items.sort((x, y) => (order(x) < order(y) ? -1 : order(x) > order(y) ? 1 : 0));
    out.push({ run, items });
  }
  return out;
}

// How many cases a partial run went short on, a complete rate case's side
// counted as one, as the button that opens the dialog on them; 0, with why,
// when none explains it.
function shortCount(items, run, area = null) {
  const n = items.length;
  const text = area ? t("runs.suitesShort", n) : String(n);
  if (!n) return `<span title="${esc(t("short.unexplained"))}">${text}</span>`;
  return `<button type="button" class="link" aria-haspopup="dialog"${attrs({ open: "short", area, run: run.id })}>${text}</button>`;
}

// The runs table's columns: each its heading, the benchmark_runs columns it
// shows, and how it writes them, short being the run's cases short, null for a
// run that isn't partial. A column shows when the database has any of its
// fields; a field none of them names is shown as stored, after them.
const when = (v) => (v == null ? "–" : String(v).replace(/^(\d{4}-\d\d-\d\d)T(\d\d:\d\d).*$/, "$1 $2"));
const RUN_COLUMNS = [
  { head: () => "#", fields: ["id"], cell: (r) => esc(r.id) },
  { head: () => t("runs.started"), fields: ["started_at"], cell: (r) => esc(when(r.started_at)) },
  { head: () => t("runs.model"), fields: ["model", "vendor"],
    // The partial mark beside the model and its vendor, centred on both lines.
    cell: (r) => `<div class="run-model"><div>${esc(r.model ?? "–")}` +
      `${r.vendor == null ? "" : `<span class="sub">${esc(vendorName(r.vendor))}</span>`}</div>${r.partial ? partialMark() : ""}</div>` },
  { head: () => t("runs.short"), fields: ["partial"], cell: (r, short) => (short ? shortCount(short, r) : "–") },
  { head: () => t("runs.commit"), fields: ["commit_sha"],
    cell: (r) => `<a href="${REPO}/commit/${encodeURIComponent(r.commit_sha)}" title="${esc(r.commit_sha)}">${esc(String(r.commit_sha).slice(0, 7))}</a>` },
  { head: () => t("runs.cli"), fields: ["cli_version"], cell: (r) => esc(r.cli_version == null ? "–" : r.cli_version) },
  { head: () => t("runs.judge"), fields: ["judge_model", "judge_transport"],
    cell: (r) => (r.judge_model == null ? "–" : `${esc(r.judge_model)}${r.judge_transport ? `<span class="sub">${t("runs.through", esc(r.judge_transport))}</span>` : ""}`) },
  { head: () => t("runs.perCase"), fields: ["complete_runs_per_case", "follow_runs_per_case"],
    cell: (r) => `${t("runs.complete", esc(r.complete_runs_per_case ?? "–"))}<span class="sub">${t("runs.follow", esc(r.follow_runs_per_case ?? "–"))}</span>` },
  { head: () => t("runs.input"), fields: ["input_tokens", "cached_input_tokens"], num: true,
    cell: (r) => `${tokensShort(r.input_tokens)}${r.cached_input_tokens == null ? "" : `<span class="sub">${t("runs.cached", tokensShort(r.cached_input_tokens))}</span>`}` },
  { head: () => t("runs.output"), fields: ["output_tokens"], num: true, cell: (r) => tokensShort(r.output_tokens) },
  // Its time, and beneath it the most runs it had alive at once, for a run that recorded it.
  { head: () => t("runs.time"), fields: ["duration_seconds", "concurrency"], num: true,
    cell: (r) => `${duration(r.duration_seconds)}${r.concurrency == null ? "" : `<span class="sub">${t("runs.concurrency", esc(r.concurrency))}</span>`}` },
];

// A run's suites hash, with the partial mark of its suites_partial and its
// suite cases short, after its source commit: shown only when some run
// recorded suite rows.
const SUITES_COLUMN = { head: () => t("runs.suites"), fields: ["suites_hash", "suites_partial"],
  cell: (r, short, suiteShort) => (r.suites_hash == null ? "–" : `<code title="${esc(r.suites_hash)}">su-${esc(String(r.suites_hash).slice(0, 7))}</code>`) +
    (r.suites_partial ? partialMark() : "") + (suiteShort ? `<span class="sub">${shortCount(suiteShort, r, "suite")}</span>` : "") };

// A run's cases short, or in the suite area (suiteView with flagged) its suite
// cases short, each run at its own version there; null for one that isn't
// partial.
function shortOf(source, id) {
  const run = source.runs.find((r) => r.id === id);
  if (!run || !run.partial) return null;
  return partialReport(source, blockAt(source, versionKey(run)), [run])[0].items;
}

function runsSection(data, block) {
  const have = data.runs.length ? Object.keys(data.runs[0]) : [];
  // The version is the menu's: every run in the table is at that one.
  const named = new Set([...RUN_COLUMNS.flatMap((c) => c.fields), ...SUITES_COLUMN.fields, "skills_hash"]);
  const suites = data.suites.length ? suiteView(data, true) : null;
  const columns = [
    ...RUN_COLUMNS.flatMap((c) => (suites && c.fields.includes("commit_sha") ? [c, SUITES_COLUMN] : [c]))
      .filter((c) => c.fields.some((f) => have.includes(f))),
    ...have.filter((f) => !named.has(f)).map((f) => ({ head: () => f, fields: [f], cell: (r) => esc(r[f] == null ? "–" : r[f]) })),
  ];
  const cls = (c) => (c.num ? ' class="num"' : "");
  const head = `<tr>${columns.map((c) => `<th scope="col"${cls(c)} data-fields="${c.fields.join(" ")}">${esc(c.head())}</th>`).join("")}</tr>`;
  const body = [...block.all].reverse().map((r) => {
    const [short, suiteShort] = [shortOf(data, r.id), suites && shortOf(suites, r.id)];
    return `<tr data-run="${r.id}"${r.partial ? ' class="partial"' : ""}>${columns.map((c) => `<td${cls(c)}>${c.cell(r, short, suiteShort)}</td>`).join("")}</tr>`;
  }).join("");
  return `<section id="runs"><h2>${t("runs.title")}</h2><div class="panel scroll"><table class="runs"><thead>${head}</thead><tbody>${body}</tbody></table></div></section>`;
}

// ---- The menu of versions and the suite area

// The menu of skills versions the page shows, newest first: each with the day
// of its latest run and how many runs are at it, with the full ID available.
// area "suite": the suite area's, of suites versions.
function versionPicker(data, version, area = null) {
  const options = versionsOf(data.runs).map((b) => {
    const last = b.runs[b.runs.length - 1];
    return `<option value="${esc(b.version)}" title="${esc(versionLabel(b.version, true))}"${b.version === version ? " selected" : ""}>` +
      `${esc(t("version.option", versionLabel(b.version), String(last.started_at ?? "").slice(0, 10), b.runs.length))}</option>`;
  }).join("");
  return `<div class="version-pick"><label>${t(inArea(area, "version.label"))} <select id="${area ? "suite-version" : "version"}">${options}</select></label>` +
    `<details><summary>${t("version.full")}</summary><code>${esc(versionLabel(version, true))}</code></details></div>`;
}

// The suite area's data, read as the skill report's is: its runs those with
// suite rows, each at its suites version, partial its suites_partial; its
// complete rows the suite rows, each suite's name in skill; no follow rate.
// flagged: with the runs marked suites_partial that have no suite row too. One
// that lost every suite result has nothing to show in the cards, and every
// case to list as short. Suites came after the sides: none of its runs is from
// before them.
function suiteView(data, flagged = false) {
  const ids = new Set(data.suites.map((r) => r.benchmark_run_id));
  const runs = data.runs.filter((r) => ids.has(r.id) || (flagged && r.suites_partial)).map((r) => ({ ...r, partial: r.suites_partial ? 1 : 0, [PAIR]: pairKey(r) }));
  return { runs, complete: data.suites, suites: [], follow: [], graders: [], oneSided: new Set(), missing: [] };
}

// The suite area, or "" with no suite row: its menu of suites versions, the
// newest unless `version` names another, and a card per suite at it.
function suiteSection(data, version) {
  if (!data.suites.length) return "";
  const view = suiteView(data);
  const block = blockAt(view, version);
  return `<section id="suites">${sectionHead(t("suites.title"), t("suites.note"), rateKey("suite"))}${versionPicker(view, block.version, "suite")}` +
    `<div class="cards">${block.skills.map((suite) => rateCard(view, block, suite, "suite")).join("")}</div></section>`;
}

// The whole page below the header, or "" with no benchmark run: the menu of
// skills versions, both rates and the benchmark runs at the newest unless
// `version` names another, the suite area at `suiteVersion`, and the dialog,
// empty until something opens it.
function renderPage(data, version, suiteVersion) {
  if (!data || !data.runs || !data.runs.length) return "";
  const block = blockAt(data, version);
  return [
    versionPicker(data, block.version),
    completeSection(data, block),
    followSection(data, block),
    suiteSection(data, suiteVersion),
    runsSection(data, block),
    '<dialog id="detail" aria-labelledby="detail-title"></dialog>',
  ].join("");
}

// ---- The dialog --------------------------------------------------------------

const sumOf = (rs, k) => (rs.some((r) => r[k] != null) ? rs.reduce((n, r) => n + (r[k] ?? 0), 0) : null);

// A figure per run divides by the runs that reported it, usage_runs or
// timed_runs, so a run that reported none doesn't make the others look cheaper.
const perRunOf = (v, n) => (v == null || !n ? null : v / n);
const timePerRun = (rs) => duration(perRunOf(sumOf(rs, "duration_seconds"), sumOf(rs, "timed_runs")));
function tokensPerRun(rs, k) {
  const v = perRunOf(sumOf(rs, k), sumOf(rs, "usage_runs"));
  return tokensShort(v == null ? null : Math.round(v));
}

// A run at each version its model was measured at in `rs`, a skill's rows:
// its latest run there, as the page shows it, newest version first.
function historyOf(source, run, rs) {
  return versionsOf(source.runs).map((b) => latestRuns(b.runs).find((r) => modelKey(r) === modelKey(run)))
    .filter((r) => r && rs.some((x) => x.benchmark_run_id === r.id));
}
// A version in a run's history: its short ID, the day the run started and, for
// a partial run, its mark.
const versionName = (run) => `${versionCode(versionKey(run))} <span class="small">${dayOf(run, true)}</span>${run.partial ? partialMark() : ""}`;

// A row of the dialog's own tables: `name` its HTML, `cells` the rest; `now`,
// the one the dialog is on, tinted. pick, a case's name or "" for All cases,
// makes the row a button that chooses it.
function detailRow(name, cells, { now = false, pick = null, cls = "" } = {}) {
  const label = pick == null ? name : `<button type="button"${attrs({ pick })}${now ? ' aria-current="true"' : ""}>${name}</button>`;
  return `<div role="row" class="row${pick == null ? "" : " opens"}${now ? " now" : ""}${cls}"${attrs({ case: pick })}><span role="rowheader" class="name">${label}</span>${cells}</div>`;
}

// The complete rate's counts of one case, or of All cases, a figure per side,
// without the skill then with it. groups: [heading, the rows its figures are
// over, [[label, a side's rows to its figure], …]]. A side with no row is not
// measured.
function statsTable(groups, area) {
  const head = ["without", "with"].map((side) => `<th scope="col">${t(inArea(area, `column.${side}`))}</th>`).join("");
  const body = groups.map(([heading, rs, stats]) => `<tr class="group"><th colspan="3" scope="colgroup">${heading}</th></tr>` + stats.map(([label, cell]) =>
    `<tr><th scope="row">${label}</th>${["without", "with"].map((side) => {
      const mine = sideRows(rs, side);
      return `<td${attrs({ side })}${mine.length ? "" : ' class="none"'}>${mine.length ? cell(mine) : t("notMeasured")}</td>`;
    }).join("")}</tr>`).join("")).join("");
  return `<table class="stats"><thead><tr><td></td>${head}</tr></thead><tbody>${body}</tbody></table>`;
}
const missedOf = (rs) => sumOf(rs, "runs") - sumOf(rs, "reached") - sumOf(rs, "errors");
const outcomeStats = () => [
  [t("stat.runs"), (rs) => num(sumOf(rs, "runs"))],
  [t("stat.reached"), (rs) => num(sumOf(rs, "reached"))],
  [t("stat.missed"), (rs) => num(missedOf(rs))],
  [t("stat.errored"), (rs) => num(sumOf(rs, "errors"))],
];
// Time, tokens and the share of input cached, per run; a figure fewer runs
// reported than ran says over how many.
function resourceStats() {
  const over = (rs, k) => {
    const [n, of] = [sumOf(rs, k), sumOf(rs, "runs")];
    return n > 0 && n !== of ? `<span class="sub">${t("stat.over", n, of)}</span>` : "";
  };
  const tok = (k) => (rs) => tokensPerRun(rs, k) + over(rs, "usage_runs");
  return [
    [t("stat.time"), (rs) => timePerRun(rs) + over(rs, "timed_runs")],
    [t("stat.inputTokens"), tok("input_tokens")],
    [t("stat.outputTokens"), tok("output_tokens")],
    [t("stat.cachedShare"), (rs) => pct(cachedShare(rs))],
  ];
}
function cachedShare(rs) {
  const [input, cached] = [sumOf(rs, "input_tokens"), sumOf(rs, "cached_input_tokens")];
  return input && cached != null ? cached / input : null;
}

// The dialog's two sides for the complete rate of a skill, or a suite, in one
// run: its cases, All cases first and its controls apart, and the one chosen,
// "" being All cases. The cases are those any run shown at the version has, so
// one this run lacks is listed too, not run.
function completeDetail(source, block, view) {
  const { run, skill, area } = view;
  const runs = inOrder(block.runs);
  const ofSkill = source.complete.filter((r) => r.skill === skill);
  const shown = ofSkill.filter((r) => runs.some((x) => x.id === r.benchmark_run_id));
  const mine = rowsIn(ofSkill, run, skill);
  const names = { cases: casesOf(counted(shown), skill), controls: casesOf(controlsOf(shown), skill) };
  const chosen = [...names.cases, ...names.controls].includes(view.case) ? view.case : "";
  const caseRow = (c, control) => detailRow(esc(c), rateCells(mine.filter((r) => r.case_name === c), undefined, control), { pick: c, now: c === chosen });
  const list = [
    rateHead(t("column.case"), area),
    detailRow(t("table.allCases"), rateCells(counted(mine), mine.length > 0), { pick: "", now: chosen === "", cls: " all" }),
    ...names.cases.map((c) => caseRow(c, false)),
    ...(names.controls.length ? [`<div role="row" class="row group"><span role="rowheader" aria-colspan="4" class="name"><b>${t("table.controls")}</b> <span class="small">${t("control.note")}</span></span></div>`] : []),
    ...names.controls.map((c) => caseRow(c, true)),
  ].join("");
  const small = (label, head, rows) => `<h4>${label}</h4>${rowsTable("small-rows", label, rateHead(head, area) + rows.join(""))}`;
  let detail;
  if (chosen === "") {
    const [rs, controls] = [counted(mine), controlsOf(mine)];
    const groups = [[t("stat.outcomeCounts"), rs, outcomeStats()]];
    if (controls.length) {
      groups.push([t("table.controls"), controls, [
        [t("stat.runs"), (x) => num(sumOf(x, "runs"))],
        [t("stat.falseAlarms"), (x) => num(missedOf(x))],
        ...(sumOf(controls, "errors") ? [[t("stat.errored"), (x) => num(sumOf(x, "errors"))]] : []),
      ]]);
    }
    const versions = historyOf(source, run, ofSkill).map((r) => detailRow(versionName(r), rateCells(counted(rowsIn(ofSkill, r, skill)), true), { now: r.id === run.id }));
    const why = gapNote(rs);
    detail = statsTable(groups, area) + (why && `<p class="note">${why}</p>`) + small(t(inArea(area, "detail.byVersion")), t("column.version"), versions);
  } else {
    const control = names.controls.includes(chosen);
    const rs = mine.filter((r) => r.case_name === chosen);
    const models = runs.map((r) => detailRow(esc(modelIn(r, runs)), rateCells(rowsIn(ofSkill, r, skill, chosen), undefined, control), { now: r.id === run.id }));
    detail = (rs.length ? statsTable([[t("stat.outcomeCounts"), rs, outcomeStats()], [t("stat.resources"), rs, resourceStats()]], area) : `<p class="note">${t("detail.notRun")}</p>`) +
      small(t("detail.everyModel"), t("runs.model"), models);
  }
  return { list: rowsTable("cases", t("column.case"), list), title: chosen === "" ? t("table.allCases") : esc(chosen), detail };
}

// The follow rate's tokens and time per run over rows of follow_results; a
// figure fewer runs reported than ran says over how many.
function perRunText(rs) {
  const [runs, usage, timed] = ["runs", "usage_runs", "timed_runs"].map((k) => sumOf(rs, k));
  const share = cachedShare(rs);
  return t("follow.perRun", tokensPerRun(rs, "input_tokens"), share == null ? null : pct(share), tokensPerRun(rs, "output_tokens"), timePerRun(rs)) +
    (usage !== runs || timed !== runs ? ` · ${t("stat.reportedBy", usage ?? 0, timed ?? 0)}` : "");
}

// A case's graders in one run, in position order: each its type, its weight
// when not 1 and its passes, in red when a run didn't pass it, opening to its
// description and a link to its file in the repo at the run's commit.
function graderList(source, run, skill, caseName) {
  const mine = rowsIn(source.graders, run, skill, caseName).sort((a, b) => a.position - b.position || (a.grader < b.grader ? -1 : 1));
  if (!mine.length) return `<p class="note">${t("grader.none")}</p>`;
  const rows = mine.map((g) => {
    const chips = chip(g.type == null ? t("grader.type", "–") : g.type) + (g.weight !== 1 ? chip(t("grader.weight", g.weight)) : "");
    const line = `<code>${esc(g.grader)}</code>${chips}<span class="passes${g.passes < g.runs ? " some" : ""}">${t("grader.passed", g.passes, g.runs)}</span>`;
    const a = ` class="grader"${attrs({ grader: g.grader })}`;
    if (!g.description) return `<div${a}><div class="grader-line">${line}</div></div>`;
    return `<details${a}><summary class="grader-line">${CHEVRON}${line}</summary><div class="desc">${esc(g.description)}</div>` +
      `<a href="${esc(graderUrl(run.commit_sha, skill, caseName, g.grader))}" target="_blank" rel="noopener">${esc(t("grader.file", String(run.commit_sha).slice(0, 7)))}</a></details>`;
  });
  return `<p class="graders-head">${t("grader.title")}</p>${rows.join("")}`;
}

// The first case, by name, some run of the skill failed a grader of, or was
// left without a score by errors, "" with none: what a follow rate cell opens
// on, since that is what its tint says.
function firstMissed(source, run, skill) {
  const missed = rowsIn(source.follow, run, skill).filter((r) => r.passes < r.runs).map((r) => r.case_name).sort();
  return missed.length ? missed[0] : "";
}

// The dialog's two sides for the follow rate of a skill in one run, as
// completeDetail's: its cases with their scores, and the one chosen.
function followDetail(source, block, view) {
  const { run, skill } = view;
  const ofSkill = source.follow.filter((r) => r.skill === skill);
  const mine = rowsIn(ofSkill, run, skill);
  const names = casesOf(ofSkill.filter((r) => block.runs.some((x) => x.id === r.benchmark_run_id)), skill);
  const chosen = names.includes(view.case) ? view.case : "";
  const cells = (rs) => {
    if (!rs.length) return `<span role="cell" aria-colspan="2" class="rate none not-run">${t("notRun")}</span>`;
    const f = followFigure(rs);
    return `<span role="cell" class="rate"><b>${pct(f.score)}</b></span><span role="cell" class="small">${passesText(f)}</span>`;
  };
  const head = (first) => `<div role="row" class="row head"><span role="columnheader" class="name">${first}</span>` +
    `<span role="columnheader" class="rate">${t("follow.score")}</span><span role="columnheader">${t("follow.passed")}</span></div>`;
  const list = [
    head(t("column.case")),
    detailRow(t("table.allCases"), cells(mine), { pick: "", now: chosen === "", cls: " all" }),
    ...names.map((c) => detailRow(esc(c), cells(mine.filter((r) => r.case_name === c)), { pick: c, now: c === chosen })),
  ].join("");
  const rs = chosen === "" ? mine : mine.filter((r) => r.case_name === chosen);
  let detail = rs.length ? `<p class="per-run">${perRunText(rs)}</p>` : `<p class="note">${t("detail.notRun")}</p>`;
  if (chosen === "") {
    const label = t("detail.byVersion");
    const versions = historyOf(source, run, ofSkill).map((r) => detailRow(versionName(r), cells(rowsIn(ofSkill, r, skill)), { now: r.id === run.id }));
    detail += `<h4>${label}</h4>${rowsTable("small-rows scores", label, head(t("column.version")) + versions.join(""))}`;
  } else if (rs.length) detail += graderList(source, run, skill, chosen);
  return { list: rowsTable("cases scores", t("column.case"), list), title: chosen === "" ? t("table.allCases") : esc(chosen), detail };
}

// A partial run's cases short, a row for each side of one.
function shortTable(items, area) {
  const cols = ["rate", "skill", "case", "runs", "errored", "tokens"];
  const rows = items.map((i) => `<tr${attrs({ rate: i.kind, skill: i.skill, case: i.case })}>` +
    `<td>${t(`rate.${i.kind}`)}</td><td>${esc(i.skill)}</td><td>${esc(i.case)}${i.arm ? `<span class="sub"${attrs({ side: i.arm })}>${t(inArea(area, `side.${i.arm}`))}</span>` : ""}</td>` +
    (i.missing
      ? `<td colspan="3">${t("short.missing")}</td>`
      : `<td>${t("short.runs", i.runs, i.of ?? "–")}</td><td>${i.errors}</td><td>${t("short.runs", i.usage ?? "–", i.runs)}</td>`) + "</tr>").join("");
  const heads = { skill: inArea(area, "column.skill"), case: "column.case" };
  return `<div class="scroll"><table class="short"><thead><tr>${cols.map((k) => `<th scope="col">${t(heads[k] ?? `short.col.${k}`)}</th>`).join("")}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

// What the dialog shows for a view, as one HTML string: { kind, run, area,
// skill, case }, kind "complete" or "follow", a rate of a skill in a run, or
// "short", a run's cases short; run its id, which says the version too; area
// "suite" in the suite area, whose suite skill then names; case the one chosen
// in the list, All cases with none, or with one the skill hasn't.
function detailHtml(data, view) {
  const area = view.area || null;
  const source = area ? suiteView(data, view.kind === "short") : data;
  const run = source.runs.find((r) => r.id === Number(view.run));
  if (!run) return "";
  const block = blockAt(source, versionKey(run));
  const about = [cliText(run), t("detail.run", run.id), dayOf(run)].filter(Boolean);
  const mark = run.partial ? partialMark() : "";
  const frame = (title, meta, body) => `<div class="detail-head"><div><div class="detail-title">${title}</div><p class="small">${meta.map(esc).join(" · ")}</p></div>` +
    `<button type="button" class="dialog-close" aria-label="${esc(t("dialog.close"))}" title="${esc(t("dialog.close"))}">` +
    `<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2 2l8 8M10 2l-8 8"/></svg></button></div><div class="detail-body">${body}</div>`;
  if (view.kind === "short") {
    const body = `<p class="note">${t(inArea(area, "short.note"))}</p>${shortTable(shortOf(source, run.id) || [], area)}`;
    return frame(`<h3 id="detail-title">${t(inArea(area, "short.title"))}</h3>${mark}`, [String(run.model ?? "–"), ...about], body);
  }
  const rs = view.kind === "complete" ? source.complete : source.follow;
  const { list, title, detail } = (view.kind === "complete" ? completeDetail : followDetail)(source, block, { ...view, run, area });
  // The menu of the models shown at the version, those that didn't run the skill out of reach.
  const models = inOrder(block.runs).map((r) => `<option value="${r.id}"${r.id === run.id ? " selected" : ""}${rowsIn(rs, r, view.skill).length ? "" : " disabled"}>${esc(modelIn(r, block.runs))}</option>`).join("");
  return frame(`<h3 id="detail-title">${esc(view.skill)}</h3><select id="detail-model" aria-label="${esc(t("runs.model"))}">${models}</select>${mark}`, about,
    `<div class="two ${view.kind}"><div class="list">${list}</div><div class="one"><h4>${title}</h4>${detail}</div></div>`);
}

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

// The dialog: a button with data-open opens it on what its data says, a case's
// button in it (data-pick) or its menu of models changes what it shows, and
// its close button, Escape or a click outside it closes it. It is part of the
// page, made again when the language or a version changes: it is looked up on
// each event.
function details(root, data) {
  let view = null;
  const dialog = () => document.getElementById("detail");
  // Fills the dialog for the view, at the scroll it had, and puts the focus
  // back on what was used, made again with the rest.
  const show = (focus) => {
    const top = dialog().querySelector(".detail-body")?.scrollTop ?? 0;
    dialog().innerHTML = detailHtml(data, view);
    dialog().querySelector(".detail-body").scrollTop = top;
    if (focus) dialog().querySelector(focus)?.focus({ preventScroll: true });
  };
  root.addEventListener("click", (e) => {
    if (e.target === dialog() || e.target.closest(".dialog-close")) { dialog().close(); return; }
    const open = e.target.closest("[data-open]");
    if (open) {
      const { open: kind, area, skill, run } = open.dataset;
      view = { kind, area, skill, run: Number(run) };
      if (kind === "follow") view.case = firstMissed(data, data.runs.find((r) => r.id === view.run), skill);
      dialog().replaceChildren();
      show();
      dialog().showModal();
      return;
    }
    const pick = e.target.closest("[data-pick]");
    if (!pick) return;
    view.case = pick.dataset.pick;
    show('[data-pick][aria-current="true"]');
    // On a narrow screen the case chosen is under the list, out of sight.
    const [list, one] = [".list", ".one"].map((s) => dialog().querySelector(s));
    if (one.offsetTop > list.offsetTop) one.scrollIntoView({ block: "start" });
  });
  root.addEventListener("change", (e) => {
    if (e.target.id !== "detail-model") return;
    view.run = Number(e.target.value);
    show("#detail-model");
  });
}

// A pop-up beside the pointer over a row, with its counts.
function popups(root) {
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.hidden = true;
  document.body.append(tip);
  root.addEventListener("mouseover", (e) => {
    const row = e.target.closest && e.target.closest("[data-tip]");
    if (!row) return;
    const [head, ...rest] = row.dataset.tip.split("\n");
    const strong = document.createElement("strong");
    strong.textContent = head;
    tip.replaceChildren(strong, ...rest.map((l) => Object.assign(document.createElement("div"), { textContent: l })));
    tip.hidden = false;
  });
  root.addEventListener("mousemove", (e) => {
    if (tip.hidden) return;
    tip.style.left = `${Math.max(Math.min(e.clientX + 12, window.innerWidth - tip.offsetWidth - 8), 8)}px`;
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

// The skills version the page shows, and the suites version the suite area
// shows; the newest until one is chosen.
let VERSION;
let SUITE_VERSION;

// Fills the page in for `data` in the page's language at the versions chosen.
function render(data) {
  header();
  document.getElementById("status").textContent = statusText(data);
  document.getElementById("page").innerHTML = renderPage(data, VERSION, SUITE_VERSION);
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
    details(page, data);
    popups(page);
    // A link to a skill's card or row: the page wasn't there yet when the
    // browser looked for it.
    if (location.hash) document.getElementById(location.hash.slice(1))?.scrollIntoView();
    document.getElementById("lang").addEventListener("change", (e) => {
      setLang(e.target.value);
      try { localStorage.setItem("lang", LANG); } catch (err) { /* not kept: chosen again next visit */ }
      render(data);
    });
    // The version menus are part of the page, made again on each render.
    page.addEventListener("change", (e) => {
      if (e.target.id === "version") VERSION = e.target.value;
      else if (e.target.id === "suite-version") SUITE_VERSION = e.target.value;
      else return;
      render(data);
      document.getElementById(e.target.id)?.focus();
    });
  } catch (e) {
    document.getElementById("status").textContent = t("status.error", e.message);
  }
}

// In a browser, fill the page in; under node, export the helpers for site/app.test.js.
if (typeof document !== "undefined") main();
else if (typeof module !== "undefined") {
  module.exports = {
    setLang, t, tokensShort, statusText, countRuns, loadData, gapFigure, points, latestRuns, versionsOf, blockAt, inOrder, partialReport, firstMissed,
    renderPage, detailHtml, esc, details, popups,
  };
}
