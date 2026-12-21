// Offline tests of the dashboard, run by hand or by bench.test.sh: node site/app.test.js
// The page, and what its dialog shows, are built as HTML strings from the
// database, so these read their figures and where their dumbbells' marks sit,
// and compare them with SQL queries: on the legacy copy of bench.db and of
// copies of it with a model benchmarked again, and on made-up databases with
// bench.py's own schema.
// Python's sqlite3 stands in for sql.js, behind the same exec, so nothing is
// fetched.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const app = require("./app.js");
const { statusText, countRuns, loadData, renderPage, latestRuns, esc } = app;

const ROOT = path.join(__dirname, "..");
const STORED = path.join(__dirname, "bench.db");

let passed = 0;
let failed = 0;
// A test: run once, or, given databases (LEGACY below), once on each, given
// it, its name ending with the database it ran on.
function test(name, fn, on = null) {
  if (on) {
    for (const db of on) test(`${name} [${db.label}]`, () => fn(db));
    return;
  }
  try {
    fn();
    passed++;
    console.log(`  ok   ${name}`);
  } catch (e) {
    failed++;
    console.log(`  FAIL ${name}\n       ${String(e.stack || e.message).split("\n").slice(0, 6).join("\n       ")}`);
  }
}

// A database whose exec answers as sql.js's does: [] for no rows, else
// [{ columns, values }], and a throw for a missing table.
const PY_EXEC = `
import json, sqlite3, sys
c = sqlite3.connect(sys.argv[1])
try:
    cur = c.execute(sys.argv[2])
except sqlite3.Error as e:
    print(json.dumps({"error": str(e)})); sys.exit(0)
vals = [list(r) for r in cur.fetchall()]
cols = [d[0] for d in cur.description] if cur.description else []
print(json.dumps({"columns": cols, "values": vals}))
`;
function pyDb(file) {
  return {
    exec(sql) {
      const r = JSON.parse(execFileSync("python3", ["-c", PY_EXEC, file, sql], { maxBuffer: 256 * 1024 * 1024 }).toString());
      if (r.error) throw new Error(r.error);
      return r.values.length ? [r] : [];
    },
  };
}
const query = (file, sql) => pyDb(file).exec(sql).flatMap((r) => r.values);

// A made-up database: bench.py's schema, then the SQL given.
const TMP = fs.mkdtempSync(path.join(os.tmpdir(), "app-test-"));
let made = 0;
function madeDb(sql, { schema = true } = {}) {
  const file = path.join(TMP, `db${++made}.db`);
  const py = `
import sqlite3, sys
sys.path.insert(0, ${JSON.stringify(path.join(ROOT, "bench"))})
if ${schema ? "True" : "False"}:
    import bench
    bench.connect(sys.argv[1]).close()
c = sqlite3.connect(sys.argv[1]); c.executescript(sys.argv[2]); c.commit()
`;
  execFileSync("python3", ["-c", py, file, sql]);
  return file;
}
// A benchmark run: suites its suites hash, suitesPartial its suites_partial
// flag, both NULL, as in a past run, unless given.
function run(id, model, { vendor = "claude", partial = 0, commit = "c".repeat(40), hash = null, cli = "2.1.314 (Claude Code)", concurrency = null,
  suites = null, suitesPartial = null } = {}) {
  return `INSERT INTO benchmark_runs VALUES (${id}, '2026-12-0${id}T00:00:00Z', '${vendor}', '${model}', '${cli}', '${commit}', ${partial}, 'claude plugin eval', 'judge', 3, 10, 100, 50, 10, 60.0, ${hash ? `'${hash}'` : "NULL"}, ${concurrency ?? "NULL"}, ${suites ? `'${suites}'` : "NULL"}, ${suitesPartial ?? "NULL"});`;
}
// A complete rate row: a side's, without the skill unless arm says with; a
// control when control is 1, not one when 0, unmarked when null.
// A suite case's row when suite names the suite, its skill the suite's name too.
const complete = (id, skill, c, runs, reached, errors, arm = "without", cost = [1, 0, 1, 1.0], control = null, suite = null) =>
  `INSERT INTO complete_results VALUES (${id}, '${skill}', '${c}', '${arm}', ${runs}, ${reached}, ${errors}, ${cost.join(", ")}, ${runs - errors}, ${runs - errors}, ${control ?? "NULL"}, ${suite ? `'${suite}'` : "NULL"});`;
const suiteRow = (id, suite, c, runs, reached, errors, arm = "without", control = null) =>
  complete(id, suite, c, runs, reached, errors, arm, undefined, control, suite);
const follow = (id, skill, c, runs, passes, errors, score) =>
  `INSERT INTO follow_results VALUES (${id}, '${skill}', '${c}', ${runs}, ${passes}, ${errors}, ${score == null ? "NULL" : score}, 1, 0, 1, 1.0, ${runs - errors}, ${runs - errors});`;
const grader = (id, skill, c, g, pos, runs, passes, weight = 1) =>
  `INSERT INTO graders VALUES (${id}, '${skill}', '${c}', '${g}', ${pos}, ${weight}, ${runs}, ${passes}, 'regex', '{}', 'what ${g} checks', NULL);`;

// The skill most of the tests on bench.db's rows look at, and its cases: those
// that plant a fault, and its controls, as its post-check.sh files say.
const TFCR = "test-first-code-review";
const FAULTS = ["new-tests-never-run", "new-tests-skipped", "test-asserts-nothing", "test-passes-without-change", "test-uses-lower-case"];
const CONTROLS = ["feature-with-tests-meets", "minutes-fix-meets", "old-test-rewritten-as-asked", "tests-in-new-file-meets", "upper-case-meets"];

const pageOf = (file) => renderPage(loadData(pyDb(file)));
const textOf = (html) => html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
const attrsOf = (s) => Object.fromEntries([...s.matchAll(/ data-([a-z]+)="([^"]*)"/g)].map((m) => [m[1], m[2]]));

// The rows of a page's or a dialog's tables of dumbbells and of scores, in
// order: what each says of itself in its data-, its name, whether it is marked
// partial, is a button and is the one the dialog is on, each side's rate, the
// gap, its score and passes, and its dumbbell: where the ring, the dot and the
// line sit, in percent, the line from its left end with its width, and whether
// the line is the red one.
function rowsOf(html) {
  return [...html.matchAll(/<div role="row" class="row([^"]*)"([^>]*)>([\s\S]*?)<\/div>/g)].map(([, cls, a, body]) => {
    const cell = (re) => { const m = body.match(re); return m ? textOf(m[1]) : null; };
    const at = (mark) => { const m = body.match(new RegExp(`class="${mark}" style="left:([\\d.]+)%`)); return m ? Number(m[1]) : null; };
    const line = body.match(/class="line( down)?" style="left:([\d.]+)%;width:([\d.]+)%"/);
    return {
      ...attrsOf(a), cls: cls.trim(), name: textOf(body.split(/<span class="plot"|<span role="cell"/)[0]).replace(/ (partial|不完整)$/, ""),
      partial: body.includes("partial-mark"), button: body.includes("<button"), now: / now( |$)/.test(cls), body,
      without: cell(/<span role="cell" class="rate[^"]*" data-side="without">([\s\S]*?)<\/span>/),
      with: cell(/<span role="cell" class="rate[^"]*" data-side="with">([\s\S]*?)<\/span>/),
      gap: cell(/<span role="cell" class="gap">([\s\S]*?)(?:<svg class="chevron"|$)/),
      none: cell(/<span role="cell" aria-colspan="\d" class="rate none not-run">([\s\S]*?)<\/span>/),
      score: cell(/<span role="cell" class="rate"><b>([\s\S]*?)<\/b>/), passes: cell(/<span role="cell" class="small">([\s\S]*?)<\/span>/),
      ring: at("ring"), dot: at("dot"), line: line && [Number(line[2]), Number(line[3])], down: !!(line && line[1]),
    };
  });
}
// The figures of a page: a card's row per model, figure complete, and a cell of
// the follow rate per skill and model, figure follow, each with its run, its
// skill and its text.
const figuresOf = (html) => [
  ...rowsOf(html).filter((r) => r.figure === "complete"),
  ...[...html.matchAll(/<td( class="none")?((?: data-[a-z]+="[^"]*")+)>([\s\S]*?)<\/td>/g)].map((m) => ({ ...attrsOf(m[2]), text: textOf(m[3]), tint: Number((m[3].match(/--tint:(\d+)%/) || [0, 0])[1]) }))
    .filter((c) => c.figure === "follow"),
];
const only = (list, o) => {
  const hit = list.filter((c) => Object.entries(o).every(([k, v]) => c[k] === String(v)));
  assert.equal(hit.length, 1, `one for ${JSON.stringify(o)}, found ${hit.length}`);
  return hit[0];
};
// The dialog on a view of `data`, each kept: the legacy tests look at the same
// ones for thousands of rows. area "suite" is the suite area's.
const dialogs = new WeakMap();
function dialog(data, kind, run, skill, c = "", area = null) {
  if (!dialogs.has(data)) dialogs.set(data, new Map());
  const key = JSON.stringify([app.t("lang.name"), kind, run, skill, c, area]);
  if (!dialogs.get(data).has(key)) dialogs.get(data).set(key, app.detailHtml(data, { kind, run, skill, case: c, area }));
  return dialogs.get(data).get(key);
}
// Its two sides: the list of cases, and the case chosen.
const listOf = (html) => html.split('<div class="one">')[0];
const oneOf = (html) => html.split('<div class="one">')[1];
const rowLists = new Map();
const listRows = (html) => { if (!rowLists.has(html)) rowLists.set(html, rowsOf(listOf(html))); return rowLists.get(html); };
const caseIn = (html, c) => only(listRows(html), { case: c });
// The chosen case's own table: { heading: { label: [without the skill, with it] } }.
function statsOf(html) {
  const out = {};
  let group;
  for (const [, heading, label, tds] of html.matchAll(/<tr class="group"><th colspan="3" scope="colgroup">([^<]*)<\/th><\/tr>|<tr><th scope="row">([^<]*)<\/th>((?:<td[^>]*>[\s\S]*?<\/td>){2})<\/tr>/g)) {
    if (heading != null) group = out[heading] = {};
    else group[label] = ["without", "with"].map((s) => textOf(tds.match(new RegExp(`<td data-side="${s}"[^>]*>([\\s\\S]*?)</td>`))[1]));
  }
  return out;
}
const pct = (n, d) => (d > 0 ? `${Math.round((n / d) * 100)}%` : "–");
// A gap as the page writes it: ▲ or ▼ and its points, = when they round to 0.
const gapPp = (v) => { const n = Math.round(v * 100); return n > 0 ? `▲ ${n} pp` : n < 0 ? `▼ ${-n} pp` : "="; };
// A row's figures: the rate with the skill and the gap, then the rate without it.
const sidesOf = (row) => [`${row.with} ${row.gap}`, row.without];
// A section of a page, and a skill's card in it.
const sectionOf = (html, kind) => (html.match(new RegExp(`<section id="${kind}">[\\s\\S]*?</section>`)) || [""])[0];
const cardsOf = (html) => [...html.matchAll(/<article class="card" id="([^"]+)" data-skill="([^"]+)">[\s\S]*?<\/article>/g)].map((m) => ({ id: m[1], skill: m[2], html: m[0] }));
const cardOf = (html, skill) => only(cardsOf(html), { skill }).html;
// The skills with a row in the follow rate.
const followSkills = (html) => [...sectionOf(html, "follow").matchAll(/<tr id="([^"]+)" data-skill="([^"]+)">/g)].map((m) => m[2]);
const uniqOrder = (xs) => [...new Set(xs)];

// ---- No data -------------------------------------------------------------------

test("a database with no benchmark_runs table says there is no data yet, and shows nothing", () => {
  const db = pyDb(madeDb("CREATE TABLE other (x);", { schema: false }));
  assert.equal(countRuns(db), null);
  const data = loadData(db);
  assert.equal(statusText(data), "No data yet: no benchmark run is recorded.");
  assert.equal(renderPage(data), "");
});
test("a benchmark_runs table with no row says the same", () => {
  const db = pyDb(madeDb(""));
  assert.equal(countRuns(db), 0);
  const data = loadData(db);
  assert.equal(statusText(data), "No data yet: no benchmark run is recorded.");
  assert.equal(renderPage(data), "");
});
test("benchmark runs with no result tables: the runs are shown, and the missing tables named", () => {
  const file = madeDb(`CREATE TABLE benchmark_runs (id INTEGER PRIMARY KEY, started_at TEXT, vendor TEXT, model TEXT,
    cli_version TEXT, commit_sha TEXT, partial INTEGER);
    INSERT INTO benchmark_runs VALUES (1, '2026-12-01T00:00:00Z', 'claude', 'm', '2.1.314 (Claude Code)', 'abc', 0);`, { schema: false });
  const data = loadData(pyDb(file));
  assert.match(statusText(data), /^1 benchmark run is recorded\. The database has no complete_results, no follow_results, no graders tables/);
  const html = renderPage(data);
  assert.match(html, /<section id="runs">[\s\S]*<tr data-run="1"/);
  const one = loadData(pyDb(madeDb(`${run(1, "m")} DROP TABLE graders;`)));
  assert.match(statusText(one), /no graders table,/);
});

// ---- Legacy compatibility using a copy of bench.db ------------------------------------------------------

// Preserve coverage of the pre-migration dashboard on a legacy copy of real rows:
// the database without its skills_hash column, so a version is its commit, and
// without complete_results' control, so no row is a control. The shipped,
// migrated database is tested separately below for merged versions and controls.
function legacyCopy(src) {
  const file = path.join(TMP, `legacy${++made}.db`);
  execFileSync("python3", ["-c", `import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst)
dst.execute("ALTER TABLE benchmark_runs DROP COLUMN skills_hash")
dst.execute("ALTER TABLE complete_results DROP COLUMN control"); dst.commit()
src.close(); dst.close()`, src, file]);
  return file;
}
// A copy of bench.db with its newest run's model benchmarked again at that
// run's commit, the newest, as re-running it before bench.db is committed
// records it: the run's rows in benchmark_runs, complete_results,
// follow_results and graders copied as the next id, partial as given, nothing
// else changed. Returns { file, from, to }, the ids copied from and to.
function rerun(partial) {
  const file = path.join(TMP, `rerun${++made}.db`);
  const [from, to] = JSON.parse(execFileSync("python3", ["-c", `import json, sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst); src.close()
old, new = dst.execute("SELECT max(id), max(id) + 1 FROM benchmark_runs").fetchone()
for table, key in [("benchmark_runs", "id"), ("complete_results", "benchmark_run_id"), ("follow_results", "benchmark_run_id"), ("graders", "benchmark_run_id")]:
    cols = [r[1] for r in dst.execute(f"PRAGMA table_info({table})")]
    change = {key: str(new), **({"partial": sys.argv[3]} if table == "benchmark_runs" else {})}
    values = ", ".join(change.get(c, c) for c in cols)
    dst.execute(f"INSERT INTO {table} ({', '.join(cols)}) SELECT {values} FROM {table} WHERE {key} = ?", (old,))
dst.commit(); dst.close()
print(json.dumps([old, new]))`, STORED, file, String(partial)]).toString());
  return { file, from, to };
}

// What the legacy tests read of a database's legacy copy: its page at each
// commit and their figures, and its runs. RUNS is every run, as the status line
// counts them and the runs table lists them at their commit; SHOWN the ids of
// the runs the rate sections and the dialog show: at each commit, each model's
// latest run there, picked as latestRuns picks it, its highest id not partial,
// else its highest id.
function legacy(src, label) {
  const COMMITTED = legacyCopy(src);
  const committed = loadData(pyDb(COMMITTED));
  // The page opens at the newest commit; each run shows at its own. The
  // figures are read from the page at every commit.
  const page = renderPage(committed);
  const SHAS = query(COMMITTED, "SELECT commit_sha FROM benchmark_runs GROUP BY commit_sha ORDER BY min(id)").map((r) => r[0]);
  const pages = SHAS.map((sha) => renderPage(committed, sha));
  const cs = figuresOf(pages.join("\n"));
  const pageAt = (id) => pages[SHAS.indexOf(query(COMMITTED, `SELECT commit_sha FROM benchmark_runs WHERE id = ${id}`)[0][0])];
  const RUNS = new Map(query(COMMITTED, "SELECT id, vendor, model, partial, commit_sha FROM benchmark_runs")
    .map(([id, vendor, model, partial, sha]) => [String(id), { vendor, model, partial, commit: sha }]));
  const SHOWN = new Set(query(COMMITTED, `SELECT COALESCE(max(CASE WHEN partial = 0 THEN id END), max(id)) FROM benchmark_runs
    GROUP BY commit_sha, vendor, model`).map((r) => r[0]));
  // complete_results, and what a complete rate row shows from it: a run's case,
  // or its skill with c "", each side's rate, and the gap, the mean over the
  // shared cases, those with a run that didn't error on both sides.
  const COMPLETE = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors FROM complete_results")
    .map(([id, skill, c, arm, runs, reached, errors]) => ({ id, skill, c, arm, runs, reached, errors }));
  const completeRows = (id, skill, c) => COMPLETE.filter((r) => r.id === Number(id) && r.skill === skill && (!c || r.c === c));
  const completeText = (id, skill, c) => sidesText(completeRows(id, skill, c));
  // The commits 4898a79, and 04ac86b.
  const AT = SHAS.find((x) => x.startsWith("4898a79"));
  const BEFORE = SHAS.find((x) => x.startsWith("04ac86b"));
  return { label, SOURCE: src, COMMITTED, committed, page, SHAS, pages, cs, pageAt, RUNS, SHOWN, completeRows, completeText, AT, BEFORE };
}
const VENDOR = { claude: "Claude Code", codex: "Codex" };
const sum = (rs, k) => rs.reduce((n, r) => n + r[k], 0);
function gapOf(rs) {
  const cases = [...new Set(rs.map((r) => r.c))];
  const diffs = [];
  let measured = false;
  for (const k of cases) {
    const [w, wo] = ["with", "without"].map((arm) => rs.filter((r) => r.c === k && r.arm === arm));
    if (!w.length || !wo.length) continue;
    measured = true;
    const [sw, swo] = [w, wo].map((x) => sum(x, "runs") - sum(x, "errors"));
    if (sw > 0 && swo > 0) diffs.push(sum(w, "reached") / sw - sum(wo, "reached") / swo);
  }
  if (!measured) return `–${rs.some((r) => r.errors > 0) ? " errors" : ""}`;
  const value = diffs.length ? gapPp(diffs.reduce((a, b) => a + b, 0) / diffs.length) : "–";
  return `${value}${rs.some((r) => r.errors > 0) ? " errors" : ""}${diffs.length && diffs.length < cases.length ? ` over ${diffs.length} of ${cases.length} cases` : ""}`;
}
// A run's complete_results rows as sidesOf reads them: the rate with the skill
// and the gap, then the rate without it.
function sidesText(rs) {
  const rate = (arm) => {
    const m = rs.filter((r) => r.arm === arm);
    return m.length ? pct(sum(m, "reached"), sum(m, "runs") - sum(m, "errors")) : "not measured";
  };
  return [`${rate("with")} ${gapOf(rs)}`, rate("without")];
}
// follow_results' counts as a score's cell and a case's row write them.
const passesOf = (passes, runs, errors) => `${passes}/${runs - errors}${errors ? ` · ${errors} errored` : ""}`;
const scoreOf = (score) => (score == null ? "–" : `${Math.round(score * 100)}%`);

// Each test of the legacy copy runs on the legacy copy of each of these:
// bench.db; a copy where the newest run's model is benchmarked again at its
// commit, the newest, so the page shows the run again in the earlier one's
// place; and a copy where the run again is partial, so the page hides it
// behind the earlier one. Each test's name ends with the database it ran on.
const AGAIN = rerun(0);
const AGAIN_PARTIAL = rerun(1);
const LEGACY = [
  legacy(STORED, "bench.db"),
  legacy(AGAIN.file, `bench.db with run ${AGAIN.from} benchmarked again as run ${AGAIN.to}`),
  legacy(AGAIN_PARTIAL.file, `bench.db with run ${AGAIN_PARTIAL.from} benchmarked again as run ${AGAIN_PARTIAL.to}, partial`),
];
test("each copy of bench.db the legacy tests also run on: its newest run's rows copied as the next id, at the newest commit, partial as given and nothing else changed; the runs the tests take as shown leave out one more there", () => {
  const hidden = (L) => [...L.RUNS.keys()].map(Number).filter((id) => !L.SHOWN.has(id));
  const [newest, newestSha, vendor, model] = query(STORED, "SELECT id, commit_sha, vendor, model FROM benchmark_runs ORDER BY id DESC LIMIT 1")[0];
  for (const [copy, partial, L] of [[AGAIN, 0, LEGACY[1]], [AGAIN_PARTIAL, 1, LEGACY[2]]]) {
    assert.deepEqual([copy.from, copy.to], [newest, newest + 1]);
    for (const [table, key] of [["benchmark_runs", "id"], ["complete_results", "benchmark_run_id"], ["follow_results", "benchmark_run_id"], ["graders", "benchmark_run_id"]]) {
      const cols = query(copy.file, `SELECT name FROM pragma_table_info('${table}')`).map((r) => r[0]).filter((c) => c !== key && c !== "partial");
      const rows = (file, id) => query(file, `SELECT ${cols.join(", ")} FROM ${table} WHERE ${key} = ${id} ORDER BY ${cols.join(", ")}`);
      assert.ok(rows(STORED, newest).length > 0, `${table}: run ${newest} has rows`);
      assert.deepEqual(rows(copy.file, copy.to), rows(STORED, newest), `${table}: run ${copy.to}'s rows are run ${newest}'s`);
      const others = (file) => query(file, `SELECT * FROM ${table} WHERE ${key} != ${copy.to} ORDER BY rowid`);
      assert.deepEqual(others(copy.file), others(STORED), `${table}: every other row as it is in bench.db`);
    }
    assert.deepEqual(query(copy.file, `SELECT commit_sha, partial FROM benchmark_runs WHERE id = ${copy.to}`)[0], [newestSha, partial]);
    // SHOWN holds the model's latest run at the commit, its highest id not
    // partial, else its highest id, and none of its other runs there: with the
    // copy, one fewer than on bench.db. That the page hides the same runs is
    // the runs table and rate sections test's, below, to check.
    const mine = query(copy.file, `SELECT id, partial FROM benchmark_runs WHERE commit_sha = '${newestSha}' AND vendor = '${vendor}' AND model = '${model}' ORDER BY id`);
    const done = mine.filter(([, p]) => !p);
    const latest = (done.length ? done : mine).at(-1)[0];
    const want = [...new Set([...hidden(LEGACY[0]), ...mine.map(([id]) => id).filter((id) => id !== latest)])].sort((a, b) => a - b);
    assert.deepEqual(hidden(L), want, `${L.label}: run ${latest} shown, its model's other runs at the commit hidden`);
    assert.equal(hidden(L).length, hidden(LEGACY[0]).length + 1, `${L.label}: one run more hidden than on bench.db`);
  }
});

test("on the legacy copy of bench.db, the status line counts its benchmark runs", ({ COMMITTED, committed }) => {
  const n = query(COMMITTED, "SELECT count(*) FROM benchmark_runs")[0][0];
  assert.equal(statusText(committed), `${n} benchmark run${n === 1 ? " is" : "s are"} recorded.`);
  assert.doesNotMatch(statusText(committed), /still to come/);
}, LEGACY);
test("on the legacy copy of bench.db, every benchmark run is in the runs table at its commit, and each run the page shows there in both rate sections, the complete rate section before the follow rate", ({ COMMITTED, page, cs, pageAt, SHOWN }) => {
  const ids = query(COMMITTED, "SELECT id FROM benchmark_runs").map((r) => r[0]);
  assert.ok(ids.length >= 2);
  for (const id of ids) {
    assert.match(pageAt(id), new RegExp(`<tr data-run="${id}"`), `run ${id} in the runs table at its commit`);
    // A model's earlier run at a commit is hidden there, in the later one's place.
    const shown = SHOWN.has(id);
    assert.equal(cs.some((c) => c.figure === "complete" && c.run === String(id)), shown, `run ${id} ${shown ? "in" : "not in"} the complete rate`);
    assert.equal(cs.some((c) => c.figure === "follow" && c.run === String(id)), shown, `run ${id} ${shown ? "in" : "not in"} the follow rate`);
  }
  const at = ['<div class="version-pick">', ...["complete", "follow", "runs"].map((id) => `<section id="${id}">`)].map((x) => page.indexOf(x));
  assert.ok(at.every((x, i) => x >= 0 && (i === 0 || x > at[i - 1])), `the menu of versions over what it decides: ${at}`);
}, LEGACY);
// The runs table's headers, each [its text, its data-fields], and the list they are.
const runHeaders = (html) => [...html.match(/<table class="runs"><thead>([\s\S]*?)<\/thead>/)[1]
  .matchAll(/<th scope="col"(?: class="num")? data-fields="([^"]*)">([^<]*)<\/th>/g)].map((m) => [m[2], m[1]]);
const RUN_HEADERS = ["#", "Started (UTC)", "Model", "Cases short", "Source commit", "CLI", "Judge", "Runs per case", "Input", "Output", "Time"];
// The CLI and its version as the dialog names them: its vendor before a
// version that doesn't name its CLI.
const cliOf = (cli, vendor) => { const v = cli.replace(` (${VENDOR[vendor]})`, ""); return /^\d/.test(v) ? `${VENDOR[vendor]} ${v}` : v; };
const headOf = (html) => textOf(html.match(/<div class="detail-head"><div>([\s\S]*?)<\/p><\/div>/)[1].replace(/<option value="\d+"(?: disabled)?>[^<]*<\/option>/g, ""));
const DAY = (started) => new Date(started).toLocaleDateString("en-US", { timeZone: "UTC", year: "numeric", month: "long", day: "numeric" });
test("each run the page shows is headed in both rate sections with its model and the partial badge beside it, and in the dialog with its CLI version, its id and the day it started; every column is in the runs table", ({ SOURCE, COMMITTED, committed, page, pageAt, SHOWN }) => {
  for (const [id, vendor, model, cli, sha, partial, started] of query(COMMITTED, "SELECT id, vendor, model, cli_version, commit_sha, partial, started_at FROM benchmark_runs")) {
    assert.match(page, new RegExp(`<option value="${sha}"`));
    // A run hidden behind its model's later run at its commit has no row there.
    if (!SHOWN.has(id)) continue;
    for (const r of figuresOf(pageAt(id)).filter((c) => c.figure === "complete" && c.run === String(id))) {
      assert.deepEqual([r.name, r.partial], [model, !!partial], `run ${id}'s row in ${r.skill}'s card`);
    }
    const th = sectionOf(pageAt(id), "follow").match(new RegExp(`<th scope="col" data-run="${id}">([\\s\\S]*?)</th>`))[1];
    assert.equal(textOf(th), `${model} ${VENDOR[vendor]}${partial ? " partial" : ""}`, `run ${id}'s column in the follow rate`);
    for (const kind of ["complete", "follow"]) {
      assert.equal(headOf(dialog(committed, kind, id, TFCR)), `${TFCR} ${model}${partial ? " partial" : ""} ${cliOf(cli, vendor)} · Run #${id} · ${DAY(started)}`);
    }
  }
  // On the legacy copy and on the database it copies, its concurrency column among them.
  for (const [file, html] of [[COMMITTED, page], [SOURCE, renderPage(loadData(pyDb(SOURCE)))]]) {
    const cols = query(file, "SELECT name FROM pragma_table_info('benchmark_runs')").map((r) => r[0]);
    const shown = runHeaders(html);
    assert.deepEqual(shown.map((m) => m[0]), RUN_HEADERS);
    // With no suite row, the suites hash and flag aren't shown: the table is as it was before suites.
    assert.deepEqual(shown.flatMap((m) => m[1].split(" ")).sort(), cols.filter((c) => !["skills_hash", "suites_hash", "suites_partial"].includes(c)).sort(),
      "every column of benchmark_runs, each once, but the skills hash, the menu's, and, with no suite row, the suites hash and flag");
  }
  assert.ok(query(SOURCE, "SELECT name FROM pragma_table_info('benchmark_runs')").some((r) => r[0] === "concurrency"));
}, LEGACY);
test("the runs table's Time cell: a run's concurrency on a second line beneath its duration, in English and Traditional Chinese, and none for a run that has none; the header as it was", () => {
  const file = madeDb([run(1, "a"), run(2, "b", { concurrency: 4 }), run(3, "c", { concurrency: 1 })].join("\n"));
  const timeOf = (html, id) => [...html.match(new RegExp(`<tr data-run="${id}"[^>]*>([\\s\\S]*?)</tr>`))[1].matchAll(/<td class="num">([\s\S]*?)<\/td>/g)].pop()[1];
  const en = pageOf(file);
  assert.equal(timeOf(en, 2), '60 s<span class="sub">4 runs at once</span>');
  assert.equal(timeOf(en, 3), '60 s<span class="sub">1 run at once</span>', "one run, singular");
  assert.equal(timeOf(en, 1), "60 s");
  assert.deepEqual(runHeaders(en).map((m) => m[0]), RUN_HEADERS);
  assert.deepEqual(runHeaders(en).pop(), ["Time", "duration_seconds concurrency"]);
  app.setLang("zh-TW");
  try {
    const zh = pageOf(file);
    assert.equal(timeOf(zh, 2), '60 秒<span class="sub">同時 4 次 run</span>');
    assert.equal(timeOf(zh, 3), '60 秒<span class="sub">同時 1 次 run</span>');
    assert.equal(timeOf(zh, 1), "60 秒");
    assert.equal(runHeaders(zh).pop()[0], "時間");
    assert.deepEqual(runHeaders(zh).map((m) => m[1]), runHeaders(en).map((m) => m[1]), "the same columns");
  } finally { app.setLang("en"); }
});
test("the runs table writes each run as the rest of the page does: its start to the minute, its cases short, its source commit linked in the row, tokens and time read", () => {
  const file = madeDb([run(1, "a", { partial: 1, commit: "f".repeat(40) }), "UPDATE benchmark_runs SET input_tokens = 97580000, cached_input_tokens = 85350000, output_tokens = 675800;"].join("\n"));
  const html = pageOf(file);
  assert.match(html, /<section id="runs"><h2>Benchmark runs<\/h2><div class="panel scroll"><table class="runs">/);
  const row = html.match(/<tr data-run="1" class="partial">([\s\S]*?)<\/tr>/)[1];
  const tds = [...row.matchAll(/<td(?: class="num")?>([\s\S]*?)<\/td>/g)].map((m) => m[1]);
  assert.deepEqual(tds, [
    "1",
    "2026-12-01 00:00",
    '<div class="run-model"><div>a<span class="sub">Claude Code</span></div><span class="partial-mark" title="A partial benchmark run: a run errored, or a case is short of its runs">partial</span></div>',
    `<span title="${esc(app.t("short.unexplained"))}">0</span>`,
    `<a href="https://github.com/jackey8616/skills/commit/${"f".repeat(40)}" title="${"f".repeat(40)}">fffffff</a>`,
    "2.1.314 (Claude Code)",
    'judge<span class="sub">through claude plugin eval</span>',
    '10 complete<span class="sub">3 follow</span>',
    '97.58M<span class="sub">85.35M cached</span>',
    "675.8k",
    "60 s",
  ]);
  const extra = pageOf(madeDb(`${run(2, "b")} ALTER TABLE benchmark_runs ADD COLUMN note TEXT; UPDATE benchmark_runs SET note = 'x<y';`));
  assert.match(extra, /<th scope="col" data-fields="note">note<\/th><\/tr>/, "a column the table doesn't name, shown as stored, last");
  assert.match(extra, /<td>x&lt;y<\/td><\/tr>/);
});
test("the committed runs: those recorded before the sides ran each case without the skill alone, those since ran each on both sides", ({ COMMITTED }) => {
  const arms = query(COMMITTED, "SELECT benchmark_run_id, group_concat(DISTINCT arm) FROM complete_results GROUP BY 1 ORDER BY 1");
  const before = arms.filter(([, a]) => a === "without").map(([id]) => id);
  assert.deepEqual(before, [1, 2, 3], "the runs recorded before the sides");
  for (const [id] of arms.filter(([, a]) => a !== "without")) {
    assert.ok(id > 3);
    assert.deepEqual(query(COMMITTED, `SELECT case_name FROM complete_results WHERE benchmark_run_id = ${id} GROUP BY 1 HAVING count(DISTINCT arm) < 2`), [],
      `run ${id}: every case on both sides`);
  }
}, LEGACY);
test("each case with an outcome check: a row in the dialog of each run the page shows, each side's rate and the gap, a past run's skill side not measured and its gap –", ({ COMMITTED, committed, completeText, SHOWN }) => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name FROM complete_results GROUP BY 1, 2, 3").filter(([id]) => SHOWN.has(id));
  assert.ok(rs.length);
  for (const [id, skill, c] of rs) {
    assert.deepEqual(sidesOf(caseIn(dialog(committed, "complete", id, skill), c)), completeText(id, skill, c), `run ${id} ${skill} ${c}`);
  }
  assert.deepEqual(sidesOf(caseIn(dialog(committed, "complete", 2, "review-loop"), "i18n-check-gets-fixed")), ["not measured –", "100%"]);
}, LEGACY);
test("each skill's row in its card, and All cases in the dialog it opens, pool each side over its cases, sum(reached) / sum(runs - errors), and the gap is the shared cases' mean; the card says how many cases and runs", ({ COMMITTED, committed, SHAS, pages, cs, completeText, SHOWN }) => {
  for (const [id, skill] of query(COMMITTED, "SELECT benchmark_run_id, skill FROM complete_results GROUP BY 1, 2").filter(([id]) => SHOWN.has(id))) {
    const want = completeText(id, skill, "");
    assert.deepEqual(sidesOf(only(cs, { figure: "complete", run: id, skill })), want, `run ${id} ${skill}`);
    assert.deepEqual(sidesOf(caseIn(dialog(committed, "complete", id, skill), "")), want, `run ${id} ${skill}, in the dialog`);
  }
  const ofShown = `c.benchmark_run_id IN (${[...SHOWN].join(", ")})`;
  for (const [skill, sha, n, least, most] of query(COMMITTED, `SELECT skill, commit_sha, count(DISTINCT case_name), min(runs), max(runs) FROM complete_results c
    JOIN benchmark_runs r ON r.id = c.benchmark_run_id WHERE ${ofShown} GROUP BY 1, 2`)) {
    assert.equal(least, most, "every committed run has the same runs a side");
    const card = cardOf(pages[SHAS.indexOf(sha)], skill);
    assert.ok(card.includes(`<h3>${skill}</h3><span class="meta">${n} cases, ${most} runs per side</span>`), `${skill} at ${sha.slice(0, 7)}`);
  }
}, LEGACY);
test("each case shows its follow rate score and its runs passing every grader, as follow_results holds them", ({ COMMITTED, committed, SHOWN }) => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, runs, passes, errors, score FROM follow_results").filter(([id]) => SHOWN.has(id));
  assert.ok(rs.length);
  for (const [id, skill, c, runs, passes, errors, score] of rs) {
    const row = caseIn(dialog(committed, "follow", id, skill), c);
    assert.deepEqual([row.score, row.passes], [scoreOf(score), passesOf(passes, runs, errors)], `run ${id} ${skill} ${c}`);
  }
}, LEGACY);
test("each skill's follow rate: the mean of its cases' scores, and its passes pooled", ({ COMMITTED, committed, cs, SHOWN }) => {
  for (const [id, skill, runs, passes, errors, score] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, sum(runs), sum(passes), sum(errors), avg(score) FROM follow_results GROUP BY 1, 2").filter(([id]) => SHOWN.has(id))) {
    assert.equal(only(cs, { figure: "follow", run: id, skill }).text, `${scoreOf(score)} ${passesOf(passes, runs, errors)}`);
    const row = caseIn(dialog(committed, "follow", id, skill), "");
    assert.deepEqual([row.score, row.passes], [scoreOf(score), passesOf(passes, runs, errors)], "and All cases in the dialog");
  }
}, LEGACY);
// A grader's row in the dialog: its name, what it opens to, and its line's text.
const gradersOf = (html) => [...oneOf(html).matchAll(/<(details|div) class="grader" data-grader="([^"]+)">([\s\S]*?)<\/(?:details|div)>(?=<details|<div class="grader"|<\/div>|$)/g)]
  .map((m) => ({ grader: m[2], opens: m[1] === "details", html: m[0], line: textOf(m[3].split('<div class="desc">')[0]) }));
test("a case's detail lists each grader's passes of its runs, as graders holds them, in position order", ({ COMMITTED, committed, page, SHOWN }) => {
  const cases = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name FROM graders GROUP BY 1, 2, 3").filter(([id]) => SHOWN.has(id));
  assert.ok(cases.length);
  const ALL = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, grader, runs, passes, type, weight FROM graders ORDER BY position, grader");
  for (const [id, skill, c] of cases) {
    const want = ALL.filter((g) => g[0] === id && g[1] === skill && g[2] === c)
      .map(([, , , g, runs, passes, type, weight]) => [g, `${g} ${type}${weight === 1 ? "" : ` weight ${weight}`} ${passes}/${runs} passed`]);
    assert.deepEqual(gradersOf(dialog(committed, "follow", id, skill, c)).map((g) => [g.grader, g.line]), want, `run ${id} ${skill} ${c}`);
  }
  const [skill, c] = query(COMMITTED, "SELECT skill, case_name FROM graders WHERE benchmark_run_id = 1 GROUP BY 1, 2 HAVING count(DISTINCT grader) > 2 LIMIT 1")[0];
  const [first, desc, sha] = query(COMMITTED, `SELECT grader, description, commit_sha FROM graders g JOIN benchmark_runs r ON r.id = g.benchmark_run_id
    WHERE benchmark_run_id = 1 AND skill = '${skill}' AND case_name = '${c}' ORDER BY position LIMIT 1`)[0];
  const row = gradersOf(app.detailHtml(committed, { kind: "follow", run: 1, skill, case: c }))[0];
  assert.ok(row.html.startsWith(`<details class="grader" data-grader="${first}"><summary class="grader-line">`), "closed until it is chosen");
  assert.ok(row.html.includes(`</summary><div class="desc">${esc(desc)}</div>`), "the grader's description is what it opens to");
  assert.ok(row.html.includes(`<a href="https://github.com/jackey8616/skills/blob/${sha}/skills/${skill}/tests/evals/${c}/graders/${first}.md" target="_blank" rel="noopener">View the grader file at ${sha.slice(0, 7)} ↗</a>`),
    "with a link to the grader's file at the commit its description was read from");
  assert.ok(fs.existsSync(path.join(ROOT, "skills", skill, "tests", "evals", c, "graders", `${first}.md`)), "that file is where the link says");
  assert.ok(!page.includes(esc(desc)), "no description on the page itself");
}, LEGACY);
test("the page holds no case, grader or resource of its own: every detail is in the one dialog, empty until a row, a cell or a count opens it, and each of them opens on what it names, at any commit", ({ committed, pages }) => {
  for (const one of pages) {
    assert.equal((one.match(/<dialog /g) || []).length, 1);
    assert.ok(one.endsWith('<dialog id="detail" aria-labelledby="detail-title"></dialog>'));
    assert.doesNotMatch(one, /data-case=|data-pick=|class="grader"|class="stats"|Outcome counts|Per run/);
    const opens = [...one.matchAll(/<button type="button"[^>]*aria-haspopup="dialog"([^>]*)>/g)].map((m) => attrsOf(m[1]));
    assert.ok(opens.length > 5);
    for (const { open, skill, run } of opens) {
      const html = app.detailHtml(committed, { kind: open, skill, run });
      assert.ok(html.includes(`· Run #${run} ·`) && html.includes(`<h3 id="detail-title">${open === "short" ? "Cases short" : skill}</h3>`), `${open} ${skill} ${run}`);
    }
    // A row that can't open has no button: a run that has no row of the skill.
    // The button has a chevron at the row's end, which says it opens.
    for (const r of rowsOf(one).filter((x) => x.figure)) assert.deepEqual([r.button, r.body.includes('class="chevron"')], [r.none === null, r.none === null], `${r.skill}, run ${r.run}`);
  }
}, LEGACY);
test("on the legacy copy of bench.db, every id on the page is its own, with the dialog filled too, at every commit", ({ committed, pages, SHOWN }) => {
  const idsOf = (html) => [...html.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
  for (const one of pages) {
    const run = Number(figuresOf(one)[0].run);
    assert.ok(SHOWN.has(run));
    for (const inside of ["", dialog(committed, "complete", run, TFCR), dialog(committed, "follow", run, TFCR, FAULTS[0])]) {
      const ids = idsOf(one + inside);
      assert.deepEqual(ids.filter((x, i) => ids.indexOf(x) !== i), [], "no id twice");
      assert.ok(ids.includes("detail"));
    }
  }
}, LEGACY);
test("the token counts: as counted under a thousand, then k, then M from where k would round up to 1000.0", () => {
  const { tokensShort } = app;
  assert.equal(tokensShort(null), "–");
  assert.equal(tokensShort(0), "0");
  assert.equal(tokensShort(879), "879");
  assert.equal(tokensShort(999), "999");
  assert.equal(tokensShort(1000), "1.0k");
  assert.equal(tokensShort(6350), "6.3k");
  assert.equal(tokensShort(312300), "312.3k");
  assert.equal(tokensShort(999949), "999.9k");
  assert.equal(tokensShort(999950), "1.00M");
  assert.equal(tokensShort(1234567), "1.23M");
});
const k = (v) => (v == null || Number.isNaN(v) ? "–" : v >= 999950 ? `${(v / 1e6).toFixed(2)}M` : v >= 1000 ? `${(v / 1e3).toFixed(1)}k` : `${v}`);
const dur = (sec) => (sec < 120 ? `${Math.round(sec)} s` : `${Math.floor(sec / 60)} min ${Math.round(sec % 60)} s`);
const perRunLine = (html) => textOf(oneOf(html).match(/<p class="per-run">([\s\S]*?)<\/p>/)[1]);
test("a follow rate case's detail: its tokens and time per run and its share of input cached, as each case's row holds them, and its skill's over all its cases", ({ COMMITTED, committed, SHOWN }) => {
  const want = (runs, input, cached, out, secs, usage, timed) => {
    const per = (v) => (v == null || !usage ? null : Math.round(v / usage));
    const share = input && cached != null ? ` (${Math.round((cached / input) * 100)}% cached)` : "";
    return `Per run: In ${k(per(input))}${share} · Out ${k(per(out))} · ${timed ? dur(secs / timed) : "–"}` +
      (usage !== runs || timed !== runs ? ` · tokens over ${usage} runs, time over ${timed}` : "");
  };
  const cols = "runs, input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs";
  for (const [id, skill, c, ...figures] of query(COMMITTED, `SELECT benchmark_run_id, skill, case_name, ${cols} FROM follow_results`).filter(([id]) => SHOWN.has(id))) {
    assert.equal(perRunLine(dialog(committed, "follow", id, skill, c)), want(...figures), `run ${id} ${skill} ${c}`);
  }
  for (const [id, skill, ...figures] of query(COMMITTED, `SELECT benchmark_run_id, skill, ${cols.split(", ").map((x) => `sum(${x})`).join(", ")} FROM follow_results GROUP BY 1, 2`).filter(([id]) => SHOWN.has(id))) {
    assert.equal(perRunLine(dialog(committed, "follow", id, skill)), want(...figures), `run ${id} ${skill}`);
  }
}, LEGACY);
const OUTCOME = ["Runs", "Reached", "Missed", "Errored"];
const RESOURCES = ["Time per run", "Input tokens", "Output tokens", "Cached input · % of input"];
test("a complete rate case's detail: outcome counts, then resources per run, a figure per side, without the skill then with it, as complete_results holds them", ({ COMMITTED, committed, completeRows, SHOWN }) => {
  for (const [id, skill, c, arm, runs, reached, errors, input, cached, out, secs, usage, timed] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors, input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs FROM complete_results").filter(([id]) => SHOWN.has(id))) {
    const html = dialog(committed, "complete", id, skill, c);
    const stats = statsOf(html);
    assert.deepEqual(Object.entries(stats).map(([g, rows]) => [g, Object.keys(rows)]), [["Outcome counts", OUTCOME], ["Resources per run", RESOURCES]]);
    const side = (rows) => Object.values(rows).map((x) => x[arm === "with" ? 1 : 0]);
    assert.deepEqual(side(stats["Outcome counts"]), [runs, reached, runs - reached - errors, errors].map(String), `run ${id} ${skill} ${c} ${arm}`);
    const over = (n) => (n > 0 && n !== runs ? ` over ${n} of ${runs} runs` : "");
    const per = (v) => (v == null || !usage ? null : Math.round(v / usage));
    assert.deepEqual(side(stats["Resources per run"]), [`${dur(secs / timed)}${over(timed)}`, `${k(per(input))}${over(usage)}`, `${k(per(out))}${over(usage)}`,
      input && cached != null ? `${Math.round((cached / input) * 100)}%` : "–"]);
    if (arm === "without" && !completeRows(id, skill, c).some((r) => r.arm === "with")) {
      for (const rows of Object.values(stats)) for (const x of Object.values(rows)) assert.equal(x[1], "not measured");
    }
    assert.match(html, /<table class="stats"><thead><tr><td><\/td><th scope="col">No skill<\/th><th scope="col">Skill<\/th><\/tr><\/thead>/);
    assert.doesNotMatch(dialog(committed, "follow", id, skill, c), /class="stats"|Outcome counts/, "the follow rate has no outcome counts");
  }
}, LEGACY);
test("the skill cards: cold-read has the follow rate alone, test-first-code-review both, a row per model the page shows, by vendor and Claude's largest model first", ({ RUNS, SHAS, pages, SHOWN }) => {
  const ORDER = ["claude-fable-5-2", "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"];
  pages.forEach((html, i) => {
    const mine = [...RUNS.entries()].filter(([id, r]) => SHOWN.has(Number(id)) && r.commit === SHAS[i]).map(([id, r]) => ({ id, ...r }));
    const want = [...ORDER.map((m) => mine.find((r) => r.model === m)).filter(Boolean), ...mine.filter((r) => r.vendor === "codex").sort((a, b) => a.id - b.id)].map((r) => r.id);
    assert.equal(want.length, mine.length);
    const card = rowsOf(cardOf(html, TFCR)).filter((r) => r.figure);
    assert.deepEqual(card.map((r) => r.run), want);
    assert.deepEqual(uniqOrder(figuresOf(html).filter((c) => c.figure === "follow").map((c) => c.run)), want, "the follow rate's columns in the same order");
    // A space before the first of another vendor.
    const vendors = card.map((r) => RUNS.get(r.run).vendor);
    assert.deepEqual(card.map((r) => r.cls.includes("apart")), vendors.map((v, j) => j > 0 && v !== vendors[j - 1]));
    assert.ok(!cardsOf(html).some((c) => c.skill === "cold-read") && followSkills(html).includes("cold-read") && followSkills(html).includes(TFCR));
  });
}, LEGACY);
test("the key above the cards names each mark, without the skill then with it, then both at the same rate; the follow rate's its tints, 100% to the lowest", ({ page }) => {
  const keys = [...sectionOf(page, "complete").match(/<div class="keys">([\s\S]*?)<\/div><\/div>/)[1].matchAll(/<span class="marks" aria-hidden="true">((?:<span class="\w+"><\/span>)+)<\/span>([^<]+)<\/span>/g)]
    .map((m) => [[...m[1].matchAll(/class="(\w+)"/g)].map((x) => x[1]), m[2]]);
  assert.deepEqual(keys, [[["ring"], "No skill"], [["dot"], "Skill"], [["ring", "dot"], "Same rate"]]);
  assert.match(sectionOf(page, "follow"), /<span class="key">100%<span class="swatches" aria-hidden="true">(<span class="swatch" style="--tint:\d+%"><\/span>){5}<\/span>\d+%<\/span>/);
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  assert.match(css, /\.ring \{[^}]*border: 2px solid var\(--text-secondary\); \}/, "a ring");
  assert.match(css, /\.dot \{[^}]*background: var\(--series-1\); \}/, "a dot in the accent colour");
}, LEGACY);
test("each rate section has each skill measured at the commit once, by name, under an id a link can name, and its dialog a row per case, All cases first", ({ COMMITTED, committed, page, SHAS, SHOWN }) => {
  const sha = SHAS[SHAS.length - 1];
  for (const kind of ["complete", "follow"]) {
    const want = query(COMMITTED, `SELECT t.skill, count(DISTINCT case_name), max(t.benchmark_run_id) FROM ${kind}_results t JOIN benchmark_runs r ON r.id = t.benchmark_run_id
      WHERE r.commit_sha = '${sha}' AND r.id IN (${[...SHOWN].join(", ")}) GROUP BY 1 ORDER BY 1`);
    assert.deepEqual(kind === "complete" ? cardsOf(page).map((c) => c.skill) : followSkills(page), want.map((r) => r[0]), `${kind}: every skill once, by name`);
    for (const [skill, n, id] of want) {
      assert.equal(page.split(` id="${kind}-${skill}"`).length, 2, `${kind}: a link to ${skill}`);
      const cases = listRows(dialog(committed, kind, id, skill)).filter((r) => r.case != null);
      assert.equal(cases.length, n + 1, `${kind}: every case of ${skill} and All cases`);
      assert.deepEqual([cases[0].case, cases[0].name], ["", "All cases"], `${kind}: All cases first`);
      assert.ok(cases.every((r) => r.button), "each a button that chooses it");
    }
  }
}, LEGACY);
test("at 4898a79, the complete rate card's rows are runs #4 to #8, a model each, the partial badge in #7's row alone; the dialog says each run's id and CLI version", ({ COMMITTED, committed, AT }) => {
  const rows = rowsOf(cardOf(renderPage(committed, AT), TFCR));
  assert.deepEqual(rows.map((r) => [r.run, r.name, r.partial]), [[undefined, "Model", false], ["8", "claude-fable-5-2", false], ["5", "claude-opus-5-5", false],
    ["6", "claude-sonnet-5-5", false], ["4", "claude-haiku-5-5", false], ["7", "gpt-6.2-astra", true]]);
  assert.equal(textOf(rows[0].body), "Model 0% 50% 100% No skill Skill Gap", "the head: the model, the track's scale, each side and the gap");
  for (const [id, vendor, model, cli, partial] of query(COMMITTED, "SELECT id, vendor, model, cli_version, partial FROM benchmark_runs WHERE id BETWEEN 4 AND 8")) {
    assert.equal(headOf(dialog(committed, "complete", id, TFCR)), `${TFCR} ${model}${partial ? " partial" : ""} ${cliOf(cli, vendor)} · Run #${id} · December 7, 2026`);
  }
  assert.ok(dialog(committed, "complete", 4, TFCR).includes("<p class=\"small\">Claude Code 2.1.314 · Run #4 · December 7, 2026</p>"));
  assert.ok(dialog(committed, "complete", 7, TFCR).includes("<p class=\"small\">codex-cli 0.166.0 · Run #7 · December 7, 2026</p>"));
  // The dialog's menu of models: the page's, in its order, the run's chosen.
  assert.deepEqual([...dialog(committed, "complete", 7, TFCR).matchAll(/<option value="(\d+)"( selected)?( disabled)?>([^<]*)<\/option>/g)].map((m) => [m[1], !!m[2], !!m[3], m[4]]),
    [["8", false, false, "claude-fable-5-2"], ["5", false, false, "claude-opus-5-5"], ["6", false, false, "claude-sonnet-5-5"], ["4", false, false, "claude-haiku-5-5"], ["7", true, false, "gpt-6.2-astra"]]);
}, LEGACY);
test("at 4898a79, the complete rate rows: the rate without the skill, the rate with it in bold, then the gap, green when up, red when down", ({ committed, AT }) => {
  for (const [id, c, skill, gap, without] of [
    [4, "", "96%", "▲ 46 pp", "50%"],
    [4, "new-tests-never-run", "70%", "▲ 70 pp", "0%"],
    [4, "feature-with-tests-meets", "100%", "=", "100%"],
    [6, "old-test-rewritten-as-asked", "80%", "▼ 20 pp", "100%"],
  ]) {
    assert.deepEqual(sidesOf(caseIn(dialog(committed, "complete", id, TFCR), c)), [`${skill} ${gap}`, without], `#${id} ${c || "All cases"}`);
  }
  const row = only(rowsOf(cardOf(renderPage(committed, AT), TFCR)), { run: 4 });
  assert.deepEqual(sidesOf(row), ["96% ▲ 46 pp", "50%"]);
  assert.match(row.body, /<span role="cell" class="rate" data-side="without">50%<\/span><span role="cell" class="rate" data-side="with"><b>96%<\/b><\/span><span role="cell" class="gap"><span class="gap-mark up"[^>]*>▲<\/span> 46 pp<\/span>/,
    "the rate with the skill in bold alone, the gap's ▲ marked up");
  assert.match(caseIn(dialog(committed, "complete", 6, TFCR), "old-test-rewritten-as-asked").body, /<span class="gap-mark down"[^>]*>▼<\/span> 20 pp/);
  assert.match(caseIn(dialog(committed, "complete", 4, TFCR), "feature-with-tests-meets").body, /<span role="cell" class="gap"><span class="gap-mark even"[^>]*>=<\/span><\/span>/, "= alone");
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  assert.match(css, /\.gap-mark\.up \{ color: var\(--gap-up\); \}/);
  assert.match(css, /\.gap-mark\.down[^{]*\{ color: var\(--gap-down\); \}/);
  assert.equal((css.match(/--gap-up: #[0-9a-f]{6};/g) || []).length, 2, "a green for light and dark");
  assert.equal((css.match(/--gap-down: #[0-9a-f]{6};/g) || []).length, 2, "a red for light and dark");
}, LEGACY);
test("at 4898a79, the skill's card: its name, then the cases its rates are over and the runs a side of one had", ({ committed, AT }) => {
  const card = cardOf(renderPage(committed, AT), TFCR);
  assert.ok(card.startsWith(`<article class="card" id="complete-${TFCR}" data-skill="${TFCR}"><div class="card-head"><h3>${TFCR}</h3><span class="meta">10 cases, 10 runs per side</span></div>`));
  assert.deepEqual(statsOf(dialog(committed, "complete", 4, TFCR)), { "Outcome counts": { Runs: ["100", "100"], Reached: ["50", "96"], Missed: ["50", "4"], Errored: ["0", "0"] } },
    "All cases' own counts, in the dialog");
}, LEGACY);
test("at 4898a79, run #4's feature-with-tests-meets opens into its outcome counts and its resources per run, a figure per side", ({ committed }) => {
  assert.deepEqual(statsOf(dialog(committed, "complete", 4, TFCR, "feature-with-tests-meets")), {
    "Outcome counts": { Runs: ["10", "10"], Reached: ["10", "10"], Missed: ["0", "0"], Errored: ["0", "0"] },
    "Resources per run": { "Time per run": ["11 s", "47 s"], "Input tokens": ["64.1k", "312.3k"], "Output tokens": ["1.4k", "8.7k"], "Cached input · % of input": ["86%", "92%"] },
  });
}, LEGACY);
test("the complete rate section holds no In all row, no reached / runs text, no gap row, no pts and no Ktokens, at any commit", ({ committed, pages, SHOWN }) => {
  // Nor does its dialog, where a case's figures now are.
  const own = [...SHOWN].map((id) => dialog(committed, "complete", id, TFCR) + dialog(committed, "complete", id, TFCR, FAULTS[0]));
  for (const section of [...pages.map((html) => sectionOf(html, "complete")), ...own]) {
    assert.ok(section.includes(TFCR));
    assert.doesNotMatch(section, />In all</);
    assert.doesNotMatch(section, /reached \/ \d+ runs/);
    assert.doesNotMatch(section, /Gap, with minus without/);
    assert.doesNotMatch(section, /pts/);
    assert.doesNotMatch(section, /Ktokens|Mtokens/);
  }
}, LEGACY);
test("at 04ac86b, runs #1 to #3 show not measured for the side with the skill, in the cards, the case rows and the counts, a ring with no dot and – for their gap", ({ committed, BEFORE }) => {
  const card = rowsOf(cardOf(renderPage(committed, BEFORE), TFCR));
  for (const id of [1, 2, 3]) {
    const rows = [only(card, { run: id }), ...listRows(dialog(committed, "complete", id, TFCR)).filter((r) => r.case != null)];
    assert.equal(rows.length, 12, `run ${id}: its card row, All cases and ten cases`);
    for (const r of rows) {
      assert.deepEqual([r.with, r.gap, r.dot, r.line], ["not measured", "–", null, null], `run ${id} ${r.case}`);
      assert.match(r.without, /^\d+%$/);
      assert.equal(typeof r.ring, "number");
    }
    for (const c of ["", FAULTS[0]]) {
      for (const [group, stats] of Object.entries(statsOf(dialog(committed, "complete", id, TFCR, c)))) {
        for (const [label, [without, withSkill]] of Object.entries(stats)) assert.ok(withSkill === "not measured" && without !== withSkill, `run ${id} ${group} ${label}`);
      }
    }
  }
}, LEGACY);
test("at 4898a79, the follow rate names its columns as the complete rate does its rows, and its dialog has no sides, its first row All cases", ({ committed, AT }) => {
  const heads = [...sectionOf(renderPage(committed, AT), "follow").matchAll(/<th scope="col" data-run="(\d+)"><span class="model">([^<]*)<\/span><span class="vendor">([\s\S]*?)<\/span><\/th>/g)];
  assert.deepEqual(heads.map((m) => [m[1], m[2], textOf(m[3])]), [["8", "claude-fable-5-2", "Claude Code"], ["5", "claude-opus-5-5", "Claude Code"], ["6", "claude-sonnet-5-5", "Claude Code"],
    ["4", "claude-haiku-5-5", "Claude Code"], ["7", "gpt-6.2-astra", "Codex partial"]]);
  const html = dialog(committed, "follow", 4, TFCR);
  assert.doesNotMatch(html, /No skill|class="plot"/, "no sides");
  assert.deepEqual(listRows(html).slice(0, 2).map((r) => textOf(r.body).split(" ").slice(0, 2).join(" ")), ["Case Score", "All cases"]);
}, LEGACY);
test("a skill with no outcome check is named under the cards, with why, and has its follow rate row", ({ committed, AT }) => {
  const html = renderPage(committed, AT);
  assert.ok(sectionOf(html, "complete").endsWith('<p class="note left-out">cold-read, deepen, distill-loop, mine-deviation, setup-annotation-guard and skills-replay have no outcome check, so they have no complete rate.</p></section>'));
  assert.ok(html.includes('<tr id="follow-cold-read" data-skill="cold-read">'));
  assert.equal(app.t("complete.leftOut", ["a"]), "a has no outcome check, so it has no complete rate.");
  assert.equal(app.t("complete.leftOut", ["a", "b"]), "a and b have no outcome check, so they have no complete rate.");
}, LEGACY);
test("a skill with no outcome check: no card in the complete rate section, at any commit", ({ COMMITTED, SHAS, pages }) => {
  const none = query(COMMITTED, "SELECT DISTINCT skill FROM follow_results WHERE skill NOT IN (SELECT skill FROM complete_results)").map((r) => r[0]);
  assert.ok(none.includes("cold-read"));
  SHAS.forEach((sha, i) => {
    const skills = query(COMMITTED, `SELECT DISTINCT f.skill FROM follow_results f JOIN benchmark_runs r ON r.id=f.benchmark_run_id WHERE r.commit_sha='${sha}'`).flat();
    for (const s of none.filter((s) => skills.includes(s))) {
      assert.ok(!cardsOf(pages[i]).some((c) => c.skill === s), s);
      assert.match(sectionOf(pages[i], "complete").match(/<p class="note left-out">([^<]*)<\/p>/)[1], new RegExp(`(^|, | and )${s}(,| and | have )`), `${s} named as left out`);
    }
  });
}, LEGACY);
test("every skill in follow_results has a row in the follow rate, a cell per run that measured it, each opening its own dialog", ({ COMMITTED, committed, SHAS, pages, SHOWN }) => {
  SHAS.forEach((sha, i) => {
    const want = query(COMMITTED, `SELECT DISTINCT f.skill, r.id FROM follow_results f JOIN benchmark_runs r ON r.id=f.benchmark_run_id WHERE r.commit_sha='${sha}'`).filter(([, id]) => SHOWN.has(id));
    const buttons = [...sectionOf(pages[i], "follow").matchAll(/<button type="button" class="cell" aria-haspopup="dialog" data-open="follow" data-skill="([^"]+)" data-run="(\d+)"/g)].map((m) => [m[1], Number(m[2])]);
    assert.deepEqual(buttons.map(String).sort(), want.map(String).sort());
    for (const [skill, id] of want) assert.match(dialog(committed, "follow", id, skill), new RegExp(`<h3 id="detail-title">${skill}</h3>`));
  });
}, LEGACY);

test("on the legacy copy of bench.db, skills-replay, since removed, has its follow rate row at 04ac86b and at 4898a79, as follow_results holds them", ({ COMMITTED, committed, SHAS, pages, SHOWN }) => {
  for (const short of ["04ac86b", "4898a79"]) {
    const sha = SHAS.find((x) => x.startsWith(short));
    assert.ok(sha, `a commit ${short}`);
    assert.ok(followSkills(pages[SHAS.indexOf(sha)]).includes("skills-replay"), `${short}: its row`);
    const mine = query(COMMITTED, `SELECT f.benchmark_run_id, f.case_name, f.runs, f.passes, f.errors, f.score FROM follow_results f JOIN benchmark_runs r ON r.id = f.benchmark_run_id WHERE f.skill = 'skills-replay' AND r.commit_sha = '${sha}'`)
      .filter(([id]) => SHOWN.has(id));
    assert.ok(mine.length > 0, `${short}: rows of the runs shown`);
    for (const [id, c, runs, passes, errors, score] of mine) {
      const row = caseIn(dialog(committed, "follow", id, "skills-replay"), c);
      assert.deepEqual([row.score, row.passes], [scoreOf(score), passesOf(passes, runs, errors)], `${short} run ${id} ${c}`);
    }
  }
}, LEGACY);

// ---- Made-up databases -----------------------------------------------------------

// The dialog on run `id` of a page's data, its case "" All cases.
const openAt = (data, kind, id, skill, c = "") => app.detailHtml(data, { kind, run: id, skill, case: c });

test("a partial run is marked beside its model in a card, its vendor in the follow rate and its name in the dialog, never beside a rate, in a case's rows or its counts", () => {
  const data = loadData(pyDb(madeDb([
    run(1, "a", { partial: 1 }),
    complete(1, "s", "c1", 10, 6, 2), follow(1, "s", "c1", 3, 1, 1, 0.5), grader(1, "s", "c1", "g1", 0, 2, 1),
  ].join("\n"))));
  const html = renderPage(data);
  const mine = figuresOf(html);
  assert.equal(mine.length, 2);
  assert.deepEqual([mine[0].name, mine[0].partial, ...sidesOf(mine[0])], ["a", true, "not measured – errors", "75%"]);
  assert.equal(mine[1].text, "50% 1/2 · 1 errored");
  assert.match(sectionOf(html, "follow"), /<span class="vendor">Claude Code<span class="partial-mark"[^>]*>partial<\/span><\/span>/);
  assert.match(html, /<tr data-run="1" class="partial"><td>1<\/td>/);
  for (const kind of ["complete", "follow"]) {
    const [head, body] = openAt(data, kind, 1, "s", "c1").split('<div class="detail-body">');
    assert.equal((head.match(/partial-mark/g) || []).length, 1, kind);
    assert.ok(rowsOf(listOf(body)).every((r) => !r.partial) && !/partial-mark/.test((body.match(/<table class="stats">[\s\S]*?<\/table>|<p class="graders-head">[\s\S]*/) || [""])[0]), kind);
  }
});
test("a rate with nothing to divide by shows –, no ring or dot, its errors in the Errored row", () => {
  const data = loadData(pyDb(madeDb([run(1, "a"), complete(1, "s", "c1", 3, 0, 3), follow(1, "s", "c1", 3, 0, 3, null)].join("\n"))));
  const [row, cell] = figuresOf(renderPage(data));
  assert.deepEqual([...sidesOf(row), row.ring, row.dot], ["not measured – errors", "–", null, null]);
  assert.match(row.body, /<span title="A side wasn(?:'|&#39;)t measured">–<\/span><span class="errors-mark" title="[^"]+">errors<\/span><\/span>/, "the mark beside the dash");
  assert.deepEqual([cell.text, cell.tint], ["– 0/0 · 3 errored", 0], "no score, so no tint");
  assert.deepEqual(statsOf(openAt(data, "complete", 1, "s", "c1"))["Outcome counts"].Errored, ["3", "not measured"]);
});
test("a new run's complete rate: each case and the skill's All cases show each side's rate and the gap, with minus without, ▲ or ▼ and its points, = when they round to 0", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 0), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 8, 0), complete(1, "s", "c2", 10, 5, 0, "with"),
    complete(1, "s", "c3", 10, 4, 0), complete(1, "s", "c3", 10, 4, 0, "with"),
  ].join("\n"));
  const data = loadData(pyDb(file));
  const html = openAt(data, "complete", 1, "s");
  const sides = (c) => sidesOf(caseIn(html, c));
  assert.deepEqual(sides("c1"), ["90% ▲ 30 pp", "60%"]);
  assert.deepEqual(sides("c2"), ["50% ▼ 30 pp", "80%"]);
  assert.deepEqual(sides("c3"), ["40% =", "40%"]);
  // The skill's row pools each side over its cases; its gap is the mean of its shared cases' gaps.
  assert.deepEqual(sides(""), ["60% =", "60%"]);
  assert.deepEqual(sidesOf(only(figuresOf(renderPage(data)), { run: 1 })), ["60% =", "60%"]);
  assert.equal(gapPp(0.3), "▲ 30 pp");
  assert.equal(gapPp(-0.004), "=");
  assert.deepEqual(app.gapFigure(data.complete.filter((r) => r.case_name === "c1")),
    { measured: true, value: 0.9 - 0.6, errors: false, cases: 1, shared: 1 });
  assert.equal(textOf(app.points(-0.004)), "=");
  assert.equal(textOf(app.points(0.005)), "▲ 1 pp");
  assert.equal(textOf(app.points(-0.2)), "▼ 20 pp");
});
test("a dumbbell: a ring at the rate without the skill, a dot at the rate with it, a line from the lower to the higher, red when the dot is the lower, none when they are the same", () => {
  const data = loadData(pyDb(madeDb([
    run(1, "a"), run(2, "b"),
    complete(1, "s", "up", 40, 2, 0), complete(1, "s", "up", 40, 40, 0, "with"),
    complete(1, "s", "down", 10, 9, 0), complete(1, "s", "down", 10, 7, 0, "with"),
    complete(1, "s", "same", 8, 3, 0), complete(1, "s", "same", 8, 3, 0, "with"),
    complete(1, "s", "old", 10, 0, 0), complete(1, "s", "none", 2, 0, 2), complete(1, "s", "none", 2, 1, 0, "with"),
    complete(2, "s", "up", 10, 1, 0),
  ].join("\n"))));
  const html = openAt(data, "complete", 1, "s");
  const marks = (c) => { const r = caseIn(html, c); return [r.ring, r.dot, r.line, r.down]; };
  assert.deepEqual(marks("up"), [5, 100, [5, 95], false]);
  assert.deepEqual(marks("down"), [90, 70, [70, 20], true]);
  assert.deepEqual(marks("same"), [37.5, 37.5, null, false]);
  assert.deepEqual(marks("old"), [0, null, null, false], "the side with the skill not measured: the ring alone");
  assert.deepEqual(marks("none"), [null, 50, null, false], "a side whose every run errored has no mark");
  // The dot is drawn after the ring, so it shows inside it at the same rate.
  assert.match(caseIn(html, "same").body, /class="ring"[^>]*><\/span><span class="dot"/);
  assert.match(caseIn(html, "same").body, /<span class="plot" aria-hidden="true">/, "the rates beside it are what is read out");
  // The same case in every model, this run's row marked.
  const every = rowsOf(oneOf(openAt(data, "complete", 1, "s", "up"))).slice(1);
  assert.deepEqual(every.map((r) => [r.name, r.now, r.ring, r.dot]), [["a", true, 5, 100], ["b", false, 10, null]]);
});
test("#140's fixture: a skill's gap is the mean over the cases both sides scored, with how many of its cases those were, and none with none", () => {
  // Ten runs a case a side: A scored on both, B unable without the skill, C
  // unable with it. Both sides scored 20 of 30 runs, yet their pooled rates,
  // 8/20 and 16/20, would give -40 points.
  const A = [complete(1, "s", "A", 10, 6, 0), complete(1, "s", "A", 10, 8, 0, "with")];
  const BC = [complete(1, "s", "B", 10, 0, 10), complete(1, "s", "B", 10, 0, 0, "with"),
    complete(1, "s", "C", 10, 10, 0), complete(1, "s", "C", 10, 0, 10, "with")];
  const three = loadData(pyDb(madeDb([run(1, "a"), ...A, ...BC].join("\n"))));
  const card = only(figuresOf(renderPage(three)), { run: 1 });
  assert.deepEqual(sidesOf(card), ["40% ▲ 20 pp errors over 1 of 3 cases", "80%"]);
  assert.match(card.body, /<span class="gap-mark up"[^>]*>▲<\/span> 20 pp<span class="errors-mark"[^>]*>errors<\/span><span class="sub">over 1 of 3 cases<\/span><\/span>/);
  const sides = (data, c) => sidesOf(caseIn(openAt(data, "complete", 1, "s"), c));
  assert.deepEqual(sides(three, ""), sidesOf(card));
  assert.deepEqual(sides(three, "A"), ["80% ▲ 20 pp", "60%"]);
  for (const c of ["B", "C"]) assert.match(sides(three, c)[0], / – errors$/, `${c}: no gap of its own`);
  // Without A no case is shared: no gap, where the pooled rates gave -100.
  const two = loadData(pyDb(madeDb([run(1, "a"), ...BC].join("\n"))));
  assert.deepEqual(sides(two, ""), ["0% – errors", "100%"]);
  assert.deepEqual(app.gapFigure(two.complete), { measured: true, value: null, errors: true, cases: 2, shared: 0 });
  // Each shared case weighs alike, however many of its runs scored: +100
  // over one scored run and 0 over ten average to +50.
  const weights = madeDb([run(1, "a"), complete(1, "s", "D", 10, 0, 9), complete(1, "s", "D", 10, 1, 9, "with"),
    complete(1, "s", "E", 10, 5, 0), complete(1, "s", "E", 10, 5, 0, "with")].join("\n"));
  assert.equal(app.gapFigure(loadData(pyDb(weights)).complete).value, 0.5);
});
test("the gap: each side over its own runs that didn't error, the errors mark beside it when a side has errors and their count in the Errored row, and none when a side has only errors", () => {
  const data = loadData(pyDb(madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 6, 0), complete(1, "s", "c2", 10, 0, 10, "with"),
    complete(1, "s", "c3", 3, 0, 3), complete(1, "s", "c3", 3, 0, 3, "with"),
  ].join("\n"))));
  const html = openAt(data, "complete", 1, "s");
  const sides = (c) => sidesOf(caseIn(html, c));
  // 9/10 with, 6/8 without: +15 points, the without side's two errors marked.
  assert.deepEqual(sides("c1"), ["90% ▲ 15 pp errors", "75%"]);
  assert.match(caseIn(html, "c1").body, /<span class="gap-mark up"[^>]*>▲<\/span> 15 pp<span class="errors-mark" title="[^"]+">errors<\/span><\/span>/);
  const errored = (c) => statsOf(openAt(data, "complete", 1, "s", c))["Outcome counts"].Errored;
  assert.deepEqual(errored("c1"), ["2", "0"]);
  assert.deepEqual(errored("c2"), ["0", "10"]);
  assert.deepEqual(errored(""), ["5", "13"], "every case's, in All cases");
  // A side whose every run errored has no rate: no gap, only –, and the mark.
  assert.deepEqual(sides("c2"), ["– – errors", "60%"]);
  assert.deepEqual(sides("c3"), ["– – errors", "–"]);
  assert.doesNotMatch(sides("c2")[0], /pp/);
});
test("a run with no row with the skill, past or one that lost that side: that side not measured and its gap –, the side without it as recorded, there and in the rates by version", () => {
  const [C, D, E] = ["c", "d", "e"].map((x) => x.repeat(40));
  const data = loadData(pyDb(madeDb([
    run(1, "a", { commit: C }), run(2, "a", { partial: 1, commit: D }), run(3, "a", { commit: E }),
    complete(1, "s", "c1", 10, 6, 0),
    complete(2, "s", "c1", 10, 7, 0),
    complete(3, "s", "c1", 10, 7, 0), complete(3, "s", "c1", 10, 9, 0, "with"),
  ].join("\n"))));
  for (const [id, commit, rate] of [[1, C, "60%"], [2, D, "70%"]]) {
    assert.deepEqual(sidesOf(only(figuresOf(renderPage(data, commit)), { run: id })), ["not measured –", rate]);
    const html = openAt(data, "complete", id, "s");
    for (const c of ["", "c1"]) assert.deepEqual(sidesOf(caseIn(html, c)), ["not measured –", rate]);
    assert.deepEqual(statsOf(openAt(data, "complete", id, "s", "c1"))["Outcome counts"].Reached, [id === 1 ? "6" : "7", "not measured"]);
    assert.match(openAt(data, "complete", id, "s", "c1"), /<td data-side="with" class="none">not measured<\/td>/);
    assert.deepEqual(rowsOf(oneOf(html)).slice(1).map((r) => [r.now, ...sidesOf(r)]),
      [[false, "90% ▲ 20 pp", "70%"], [id === 2, "not measured –", "70%"], [id === 1, "not measured –", "60%"]]);
  }
});
test("a new run's case detail: each side's outcome counts, then its time, tokens and cached share per run, over how many runs when fewer reported them", () => {
  const data = loadData(pyDb(madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2, "without", [5000, 1000, 400, 300.0]),
    complete(1, "s", "c1", 10, 9, 0, "with", [2000000, 1500000, 900, 1200.0]),
  ].join("\n"))));
  const html = openAt(data, "complete", 1, "s", "c1");
  assert.deepEqual(statsOf(html), {
    "Outcome counts": { Runs: ["10", "10"], Reached: ["6", "9"], Missed: ["2", "1"], Errored: ["2", "0"] },
    "Resources per run": {
      "Time per run": ["38 s over 8 of 10 runs", "2 min 0 s"], "Input tokens": ["625 over 8 of 10 runs", "200.0k"],
      "Output tokens": ["50 over 8 of 10 runs", "90"], "Cached input · % of input": ["20%", "75%"],
    },
  });
  assert.match(html, /<td data-side="without">38 s<span class="sub">over 8 of 10 runs<\/span><\/td>/);
  assert.match(html, /<div class="one"><h4>c1<\/h4>/, "headed by the case");
  app.setLang("zh-TW");
  try {
    assert.deepEqual(statsOf(openAt(data, "complete", 1, "s", "c1"))["每次 run 的資源"]["每次 run 的時間"], ["38 秒 依 8/10 次 run", "2 分 0 秒"]);
  } finally { app.setLang("en"); }
  const big = loadData(pyDb(madeDb([run(1, "a"), complete(1, "s", "c1", 10, 9, 0, "with", [12345670, 0, 8790, 1.0]), complete(1, "s", "c1", 10, 9, 0)].join("\n"))));
  const resources = statsOf(openAt(big, "complete", 1, "s", "c1"))["Resources per run"];
  assert.equal(resources["Input tokens"][1], "1.23M", "a million or more per run in M");
  assert.equal(resources["Output tokens"][1], "879", "under a thousand as counted");
});
test("a card's cases and runs: one figure where every side of a case had as many runs, a range where they differ, and over how many of its cases a model's gap is when not over them all", () => {
  const meta = (html) => html.match(/<span class="meta">([^<]*)<\/span>/)[1];
  // Two models at one commit, differing in comparable cases alone: run 2's
  // every run with the skill errored in c2, which then has none to compare.
  const comparable = pageOf(madeDb([run(1, "a"), run(2, "b"),
    complete(1, "s", "c1", 10, 5, 5, "with"), complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c2", 10, 5, 5, "with"), complete(1, "s", "c2", 10, 5, 0),
    complete(2, "s", "c1", 10, 10, 0, "with"), complete(2, "s", "c1", 10, 5, 0), complete(2, "s", "c2", 10, 0, 10, "with"), complete(2, "s", "c2", 10, 5, 0),
  ].join("\n")));
  assert.equal(meta(comparable), "2 cases, 10 runs per side");
  assert.deepEqual(sidesOf(only(figuresOf(comparable), { run: 1 })), ["100% ▲ 50 pp errors", "50%"]);
  assert.deepEqual(sidesOf(only(figuresOf(comparable), { run: 2 })), ["100% ▲ 50 pp errors over 1 of 2 cases", "50%"]);
  const differ = pageOf(madeDb([run(1, "a"), run(2, "b"), complete(1, "s", "c1", 10, 9, 1, "with"), complete(1, "s", "c1", 10, 5, 0), complete(2, "s", "c1", 5, 4, 0, "with"), complete(2, "s", "c1", 4, 4, 0)].join("\n")));
  assert.equal(meta(differ), "1 case, 4 to 10 runs per side");
  assert.equal(meta(pageOf(madeDb([run(1, "a"), complete(1, "s", "c1", 1, 1, 0)].join("\n")))), "1 case, 1 run per side");
});
test("a row's pop-up: the skill and the model, each side's rate and its counts, and the run with its errors", () => {
  const html = pageOf(madeDb([run(1, "a"), run(2, "b"),
    complete(1, "s", "c1", 40, 2, 0), complete(1, "s", "c1", 40, 37, 3, "with"), complete(2, "s", "c1", 10, 5, 0),
  ].join("\n")));
  const rows = figuresOf(html);
  assert.equal(only(rows, { run: 1 }).tip, "s, a\nNo skill 5% (2 of 40), skill 100% (37 of 37)\nRun #1, 3 errored");
  assert.equal(only(rows, { run: 2 }).tip, "s, b\nNo skill 50% (5 of 10), skill not measured\nRun #2, 0 errored");
});
test("where runs errored, or a side lacks a case, the gap can differ from the distance between the marks, even in sign: the row's pop-up and All cases say what it is, in both languages, and neither does where they agree", () => {
  // One case both sides scored, up 14 points, and two that one side alone did,
  // which put the skill's pooled rate the lower.
  const data = loadData(pyDb(madeDb([run(1, "a"), run(2, "b"), run(3, "c"), run(4, "d"),
    complete(1, "s", "c1", 7, 5, 0), complete(1, "s", "c1", 7, 6, 0, "with"), complete(1, "s", "c2", 7, 7, 0), complete(1, "s", "c2", 7, 0, 7, "with"),
    complete(1, "s", "c3", 7, 0, 7), complete(1, "s", "c3", 7, 0, 0, "with"),
    complete(2, "s", "c1", 7, 5, 0), complete(2, "s", "c1", 7, 6, 0, "with"),
    complete(3, "s", "c2", 7, 7, 0), complete(3, "s", "c2", 7, 0, 7, "with"), complete(3, "s", "c3", 7, 0, 7), complete(3, "s", "c3", 7, 0, 0, "with"),
    // Each side measured, over a case of its own.
    complete(4, "s", "c1", 7, 6, 0), complete(4, "s", "c2", 7, 1, 0, "with"),
  ].join("\n"))));
  const NOTES = {
    en: ["The gap is the mean over the 1 case both sides scored, not the difference of the two rates", null, "No case was scored on both sides", "No case was scored on both sides"],
    "zh-TW": ["差距是兩側都有成績的 1 個 case 各自差距的平均，不是兩個比率相減", null, "沒有一個 case 兩側都有成績", "沒有一個 case 兩側都有成績"],
  };
  for (const [lang, notes] of Object.entries(NOTES)) {
    app.setLang(lang);
    try {
      const rows = figuresOf(renderPage(data));
      const one = only(rows, { run: 1 });
      assert.ok(one.down && one.gap.startsWith("▲ 14 "), "the line down, the gap up");
      const apart = only(rows, { run: 4 });
      assert.deepEqual([apart.without, apart.with, apart.gap], ["86%", "14%", "–"]);
      assert.ok(apart.body.includes(`<span title="${notes[3]}">–</span>`), "the dash's title says the same");
      notes.forEach((note, i) => {
        const lines = only(rows, { run: i + 1 }).tip.split("\n");
        assert.deepEqual([lines.length, lines[2]], note ? [4, note] : [3, lines[2]], `run ${i + 1}'s pop-up`);
        const all = oneOf(openAt(data, "complete", i + 1, "s"));
        assert.equal((all.match(/<\/table><p class="note">([^<]*)<\/p>/) || [null, null])[1], note, `run ${i + 1}'s All cases`);
      });
    } finally { app.setLang("en"); }
  }
});
test("a run at the commit that lacks a case, or the skill, has one cell across the rates and the gap, not run, no marks, and in a card no button", () => {
  const data = loadData(pyDb(madeDb([run(1, "a"), run(2, "b"), run(3, "c"),
    complete(1, "s", "c1", 10, 9, 0, "with"), complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c2", 10, 9, 0, "with"), complete(1, "s", "c2", 10, 5, 0),
    complete(2, "s", "c1", 10, 9, 0, "with"), complete(2, "s", "c1", 10, 5, 0),
    follow(3, "s", "c1", 3, 3, 0, 1),
  ].join("\n"))));
  const bare = (r) => [r.none, r.without, r.with, r.gap, r.ring, r.dot];
  const NOT_RUN = ["not run", null, null, null, null, null];
  const lacks = only(rowsOf(renderPage(data)), { figure: "complete", run: 3 });
  assert.deepEqual([...bare(lacks), lacks.button, lacks.cls, lacks.tip], [...NOT_RUN, false, "", undefined]);
  assert.match(lacks.body, /<span role="cell" aria-colspan="3" class="rate none not-run">not run<\/span>$/);
  // The cases are those any run there has: one this run lacks is listed too.
  const two = openAt(data, "complete", 2, "s", "c2");
  assert.deepEqual(bare(caseIn(two, "c2")), NOT_RUN);
  assert.ok(caseIn(two, "c2").now, "and can be chosen");
  assert.ok(oneOf(two).includes(`<p class="note">This model didn't run it.</p>`));
  assert.doesNotMatch(two, /class="stats"/);
  assert.deepEqual(rowsOf(oneOf(two)).slice(1).map((r) => [r.name, r.none]), [["a", null], ["b", "not run"], ["c", "not run"]], "beside the models that did");
  // A model with no row of the skill can't be chosen in the menu.
  assert.match(two, /<option value="3" disabled>c<\/option>/);
});
test("the dialog's rates by version: a row per version the model ran the skill at, newest first, its latest run there, this one's marked, a partial run marked", () => {
  const [C, D, E, F] = ["c", "d", "e", "f"].map((x) => x.repeat(40));
  const data = loadData(pyDb(madeDb([
    run(1, "a", { commit: C }), run(2, "b", { commit: C }), run(3, "a", { commit: D }), run(4, "a", { commit: D }),
    run(5, "b", { partial: 1, commit: D }), run(6, "a", { commit: E }), run(7, "a", { commit: F }), run(8, "b", { commit: F }),
    complete(1, "s", "c1", 10, 5, 0), complete(4, "s", "c1", 10, 8, 2), complete(4, "s", "c1", 10, 9, 0, "with"), complete(5, "s", "c1", 10, 2, 0),
    ...[1, 2, 3, 4, 5, 7, 8].map((id) => follow(id, "s", "c1", 3, id % 3, 0, 0.5)),
    follow(6, "other", "c1", 3, 3, 0, 1),
  ].join("\n"))));
  const by = (kind, id) => {
    const html = oneOf(openAt(data, kind, id, "s"));
    assert.ok(html.includes("<h4>By skills version</h4>"));
    return rowsOf(html).slice(1);
  };
  // a: run 4 at d, not 3; run 6 at e lacks the skill, so e has no row.
  assert.deepEqual(by("follow", 4).map((r) => [r.name, r.now, r.passes]),
    [["Legacy commit fffffff Dec 7", false, "1/3"], ["Legacy commit ddddddd Dec 4", true, "1/3"], ["Legacy commit ccccccc Dec 1", false, "1/3"]]);
  assert.deepEqual(by("complete", 4).map((r) => [r.name, r.now, ...sidesOf(r)]),
    [["Legacy commit ddddddd Dec 4", true, "90% ▼ 10 pp errors", "100%"], ["Legacy commit ccccccc Dec 1", false, "not measured –", "50%"]]);
  // b: no run at e, a partial one at d.
  assert.deepEqual(by("follow", 8).map((r) => [r.name, r.partial]), [["Legacy commit fffffff Dec 8", false], ["Legacy commit ddddddd Dec 5", true], ["Legacy commit ccccccc Dec 2", false]]);
  assert.match(oneOf(openAt(data, "follow", 8, "s")), new RegExp(`<code title="Legacy commit ${D}">Legacy commit ddddddd</code>`), "the full version at hand");
});
test("the models' order: Claude's by tier, the largest first, then one of no known tier, then Codex's, each by run id, then another vendor's", () => {
  const runs = [["gpt-b", "codex"], ["claude-haiku-5", "claude"], ["zeta", "other"], ["claude-new-1", "claude"], ["claude-opus-5", "claude"], ["gpt-a", "codex"], ["claude-opus-4", "claude"], ["claude-fable-5", "claude"], ["claude-sonnet-5", "claude"]]
    .map(([model, vendor], i) => ({ id: i + 1, model, vendor }));
  assert.deepEqual(app.inOrder(runs).map((r) => r.model), ["claude-fable-5", "claude-opus-5", "claude-opus-4", "claude-sonnet-5", "claude-haiku-5", "claude-new-1", "gpt-b", "gpt-a", "zeta"]);
  assert.equal(runs[0].model, "gpt-b", "the runs given left as they were");
  // Two vendors' runs of one name are told apart by their vendor.
  const html = pageOf(madeDb([run(1, "m"), run(2, "m", { vendor: "codex", cli: "0.1.0" }), run(3, "n"), ...[1, 2, 3].map((id) => complete(id, "s", "c", 10, 5, 0))].join("\n")));
  assert.deepEqual(figuresOf(html).map((r) => r.name), ["m (Claude Code)", "n", "m (Codex)"]);
});
test("a score's tint: none at 100%, the most at the lowest score shown, or at 92% when none is lower", () => {
  const tints = (...scores) => {
    const html = pageOf(madeDb([run(1, "a"), ...scores.map((x, i) => follow(1, `s${i}`, "c", 3, 3, 0, x))].join("\n")));
    return [figuresOf(html).map((c) => c.tint), html.match(/<\/span>(\d+)%<\/span><\/div>/)[1]];
  };
  assert.deepEqual(tints(1, 0.99, 0.96, 0.92), [[0, 5, 20, 40], "92"]);
  assert.deepEqual(tints(1, 0.98), [[0, 10], "92"], "a page of near misses isn't tinted as one of failures");
  assert.deepEqual(tints(1, 0.75, 0.5), [[0, 20, 40], "50"]);
});
test("the case a follow rate cell opens on: the first by name that a run didn't pass, one left out by an error included, else All cases; one chosen that the skill hasn't shows All cases", () => {
  const data = loadData(pyDb(madeDb([run(1, "a"), run(2, "b"), run(3, "c"),
    follow(1, "s", "a1", 3, 3, 0, 1), follow(1, "s", "b1", 3, 2, 0, 0.9), follow(1, "s", "c1", 3, 0, 0, 0.1),
    follow(2, "s", "a1", 3, 3, 0, 1), follow(3, "s", "a1", 3, 2, 1, 1), follow(3, "s", "b1", 3, 3, 0, 1),
  ].join("\n"))));
  const [one, two, three] = data.runs;
  assert.equal(app.firstMissed(data, one, "s"), "b1");
  assert.equal(app.firstMissed(data, two, "s"), "");
  assert.equal(app.firstMissed(data, three, "s"), "a1");
  const chosen = (c) => rowsOf(listOf(openAt(data, "follow", 1, "s", c))).filter((r) => r.now).map((r) => r.case);
  assert.deepEqual([chosen("b1"), chosen(""), chosen("gone")], [["b1"], [""], [""]]);
  assert.match(caseIn(openAt(data, "follow", 1, "s", "b1"), "b1").body, /<button type="button" data-pick="b1" aria-current="true">/);
  // Another run is asked about the same case: one it lacks says so.
  assert.deepEqual(rowsOf(listOf(openAt(data, "follow", 2, "s", "b1"))).filter((r) => r.now).map((r) => [r.case, r.none]), [["b1", "not run"]]);
  assert.equal(app.detailHtml(data, { kind: "follow", run: 9, skill: "s" }), "", "no such run");
});
test("the rate sections show each model's latest run: its highest id not partial, else its newest partial", () => {
  const file = madeDb([
    run(1, "a"), run(2, "a"), run(3, "a", { partial: 1 }), run(4, "b", { partial: 1 }), run(5, "b", { partial: 1 }),
    ...[1, 2, 3, 4, 5].flatMap((id) => [follow(id, "s", "c1", 3, 3, 0, 1), complete(id, "s", "c1", 10, 5, 0)]),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(latestRuns(data.runs).map((r) => r.id), [2, 5]);
  const figures = figuresOf(renderPage(data));
  for (const kind of ["complete", "follow"]) assert.deepEqual(figures.filter((c) => c.figure === kind).map((c) => c.run), ["2", "5"], kind);
});
test("the commit menu: every commit, newest first; the page at the one chosen, each model's latest run at it side by side, whatever its vendor or CLI version", () => {
  const file = madeDb([
    run(1, "a"), run(2, "b", { cli: "2.1.400 (Claude Code)" }), run(3, "c", { commit: "d".repeat(40) }),
    run(4, "gpt", { vendor: "codex", cli: "0.1.0" }), run(5, "gpt2", { vendor: "codex", cli: "0.1.0", commit: "e".repeat(40) }),
    run(6, "a", { commit: "d".repeat(40) }),
    ...[1, 2, 3, 4, 5, 6].map((id) => follow(id, "s", "c1", 3, 3, 0, 1)),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(app.versionsOf(data.runs).map((b) => [b.version[0], b.runs.map((r) => r.id)]), [["d", [3, 6]], ["e", [5]], ["c", [1, 2, 4]]]);
  const runsIn = (html) => figuresOf(html).map((c) => c.run);
  const rowsIn = (html) => [...html.match(/<table class="runs">[\s\S]*?<\/table>/)[0].matchAll(/<tr data-run="(\d+)"/g)].map((m) => m[1]);
  // By default the newest commit; the menu over everything it decides.
  const first = renderPage(data);
  const menu = first.match(/^<div class="version-pick">[\s\S]*?<\/div>/)[0];
  assert.deepEqual([...menu.matchAll(/<option value="(\w)\w*" title="[^"]*"( selected)?>([^<]*)<\/option>/g)].map((m) => [m[1], !!m[2], m[3]]), [
    ["d", true, "Legacy commit ddddddd · 2026-12-06 · 2 benchmark runs"], ["e", false, "Legacy commit eeeeeee · 2026-12-05 · 1 benchmark run"], ["c", false, "Legacy commit ccccccc · 2026-12-04 · 3 benchmark runs"],
  ]);
  assert.ok(menu.includes(`<summary>Full version ID</summary><code>Legacy commit ${"d".repeat(40)}</code>`));
  assert.deepEqual(runsIn(first), ["3", "6"]);
  assert.deepEqual(rowsIn(first), ["6", "3"], "the runs table: the runs at the commit");
  // Another commit: each model's latest run at it, a's run 1 though its run 6 is newer.
  const c = renderPage(data, "c".repeat(40));
  assert.match(c, /<option value="c{40}" title="[^"]*" selected>/);
  assert.deepEqual(runsIn(c), ["1", "2", "4"]);
  assert.deepEqual(rowsIn(c), ["4", "2", "1"]);
  for (const [id, cli] of [[1, "Claude Code 2.1.314"], [2, "Claude Code 2.1.400"], [4, "Codex 0.1.0"]]) {
    assert.ok(openAt(data, "follow", id, "s").includes(`<p class="small">${cli} · Run #${id} · December ${id}, 2026</p>`), `run ${id}: its CLI version, whatever it is`);
  }
  assert.equal(renderPage(data, "f".repeat(40)), first, "a commit no run is at: the newest");
});
// A skill measured at an older commit and by no run at a later one, and one
// measured by one run at a commit and not by the other run there.
const hidden = () => loadData(pyDb(madeDb([
  run(1, "a", { commit: "a".repeat(40) }), run(2, "b", { commit: "a".repeat(40) }),
  run(3, "a", { commit: "b".repeat(40) }), run(4, "b", { commit: "b".repeat(40) }),
  follow(1, "gone", "g1", 3, 3, 0, 1), follow(1, "kept", "k1", 3, 3, 0, 1), complete(1, "gone", "g1", 10, 4, 0),
  follow(2, "gone", "g1", 3, 2, 0, 0.5), follow(2, "kept", "k1", 3, 3, 0, 1),
  follow(3, "kept", "k1", 3, 3, 0, 1), follow(3, "partly", "p1", 3, 1, 0, 0.75),
  follow(4, "kept", "k1", 3, 3, 0, 1),
].join("\n"))));
test("a skill no run at the commit chosen measured is nowhere on the page; an earlier commit that measured it shows its card and its row", () => {
  const data = hidden();
  const later = renderPage(data, "b".repeat(40));
  assert.deepEqual([cardsOf(later).map((c) => c.skill), followSkills(later)], [[], ["kept", "partly"]]);
  assert.doesNotMatch(later, /gone/);
  assert.equal(renderPage(data), later, "the newest commit by default");
  const earlier = renderPage(data, "a".repeat(40));
  assert.deepEqual([cardsOf(earlier).map((c) => c.skill), followSkills(earlier)], [["gone"], ["gone", "kept"]]);
  const figures = figuresOf(earlier);
  assert.equal(only(figures, { figure: "follow", run: 2, skill: "gone" }).text, "50% 2/3");
  assert.deepEqual(sidesOf(only(figures, { figure: "complete", run: 1, skill: "gone" })), ["not measured –", "40%"]);
  // No version of its own after: its dialog's rates by version are the earlier one's alone.
  assert.equal(rowsOf(oneOf(openAt(data, "follow", 2, "gone"))).slice(1).length, 1);
});
test("a page with no complete rate rows at the commit chosen has no card and no key there, only the skills left out; one with no follow rate rows the same", () => {
  const data = hidden();
  const later = sectionOf(renderPage(data, "b".repeat(40)), "complete");
  assert.doesNotMatch(later, /class="cards"|class="keys"/);
  assert.match(later, /<p class="note left-out">kept and partly have no outcome check, so they have no complete rate\.<\/p>/);
  const none = sectionOf(pageOf(madeDb([run(1, "a"), complete(1, "s", "c1", 10, 5, 0)].join("\n"))), "follow");
  assert.doesNotMatch(none, /<table|class="keys"/);
  assert.match(none, /<p class="note left-out">s has no follow rate recorded\.<\/p>/);
});
test("a skill one run at a commit lacks and another there measured: its row shows, not run in the cell of the run that lacks it", () => {
  const data = hidden();
  const later = renderPage(data, "b".repeat(40));
  assert.ok(followSkills(later).includes("partly"));
  assert.equal(only(figuresOf(later), { figure: "follow", run: 3, skill: "partly" }).text, "75% 1/3");
  assert.equal(only(figuresOf(later), { figure: "follow", run: 4, skill: "partly" }).text, "not run");
  assert.ok(later.includes('<td class="none" data-figure="follow" data-skill="partly" data-run="4">not run</td>'), "no button to open");
  const html = openAt(data, "follow", 4, "partly");
  assert.deepEqual(listRows(html).slice(1).map((r) => [r.case, r.none]), [["", "not run"], ["p1", "not run"]]);
});
test("a grader's weight is shown only when not 1, its type as stored, and its passes in red when a run didn't pass it", () => {
  const data = loadData(pyDb(madeDb([run(1, "a"), follow(1, "s", "c1", 3, 3, 0, 1), grader(1, "s", "c1", "g1", 0, 3, 3), grader(1, "s", "c1", "g2", 1, 3, 2, 2),
    "UPDATE graders SET description = NULL WHERE grader = 'g1';"].join("\n"))));
  const html = openAt(data, "follow", 1, "s", "c1");
  assert.ok(html.includes('<div class="grader" data-grader="g1"><div class="grader-line"><code>g1</code><span class="chip">regex</span><span class="passes">3/3 passed</span></div></div>'),
    "one with no description recorded doesn't open");
  assert.ok(html.includes('<code>g2</code><span class="chip">regex</span><span class="chip">weight 2</span><span class="passes some">2/3 passed</span></summary>'));
});
test("text from the database is escaped", () => {
  const data = loadData(pyDb(madeDb([run(1, "a<i>"), follow(1, "s", "c<b>", 3, 3, 0, 1), complete(1, "s<u>", "c<b>", 10, 5, 0), grader(1, "s", "c<b>", "g", 0, 3, 3),
    "UPDATE graders SET description = 'is <em>so</em>';"].join("\n"))));
  const all = [renderPage(data), openAt(data, "follow", 1, "s", "c<b>"), openAt(data, "complete", 1, "s<u>", "c<b>")];
  for (const html of all) assert.doesNotMatch(html, /<i>|c<b>|<u>|<em>/);
  assert.ok(all[0].includes("a&lt;i&gt;") && all[0].includes('id="complete-s-u-"') && all[1].includes("c&lt;b&gt;") && all[1].includes("is &lt;em&gt;so&lt;/em&gt;"));
});

// ---- What the page does ------------------------------------------------------------

// As much of a browser's document as details() and popups() use, to run them
// with no browser: elements read from the HTML they are given, found by one
// compound selector, their events going up to the root, a dialog that opens
// and closes. A click by pointer lands where style.css says one would.
class El {
  constructor(tag, attrs = {}, parent = null) { Object.assign(this, { tag, attrs, parent, children: [], text: "", open: false, handlers: {}, style: {}, scrollTop: 0, offsetTop: 0 }); }
  get id() { return this.attrs.id; }
  get dataset() { return Object.fromEntries(Object.entries(this.attrs).filter(([k]) => k.startsWith("data-")).map(([k, v]) => [k.slice(5), v])); }
  get textContent() { return this.text + this.children.map((c) => c.textContent).join(""); }
  set textContent(v) { this.children = []; this.text = v; }
  set innerHTML(html) {
    const plain = (v) => v.replace(/&(amp|lt|gt|quot|#39);/g, (_, k) => ({ amp: "&", lt: "<", gt: ">", quot: '"', "#39": "'" }[k]));
    this.children = [];
    let at = this;
    for (const [, close, tag, a, self, text] of html.matchAll(/<(\/?)([a-z][a-z0-9]*)((?:\s+[\w-]+(?:="[^"]*")?)*)\s*(\/?)>|([^<]+)/gi)) {
      if (text != null) { const t = new El("#text", {}, at); t.text = plain(text); at.children.push(t); } else if (close) { assert.equal(at.tag, tag, "tags closed in order"); at = at.parent; } else {
        const el = new El(tag, Object.fromEntries([...a.matchAll(/([\w-]+)(?:="([^"]*)")?/g)].map((m) => [m[1], plain(m[2] ?? "")])), at);
        at.children.push(el);
        if (!self) at = el;
      }
    }
    assert.equal(at, this, "every tag closed");
  }
  matches(sel) {
    return [...sel.matchAll(/([#.]?)([\w-]+)|\[([\w-]+)(?:="([^"]*)")?\]/g)].every(([, mark, name, attr, value]) =>
      (attr ? attr in this.attrs && (value == null || this.attrs[attr] === value)
        : mark === "#" ? this.id === name : mark === "." ? (this.attrs.class || "").split(" ").includes(name) : this.tag === name));
  }
  closest(sel) { return this.matches(sel) ? this : this.parent && this.parent.closest(sel); }
  all() { return this.children.flatMap((c) => [c, ...c.all()]); }
  querySelector(sel) { return this.all().find((e) => e.matches(sel)) || null; }
  querySelectorAll(sel) { return this.all().filter((e) => e.matches(sel)); }
  append(...els) { for (const e of els) { e.parent = this; this.children.push(e); } }
  replaceChildren(...els) { this.children = []; this.append(...els); }
  focus() { document.activeElement = this; }
  scrollIntoView() { this.scrolled = true; }
  showModal() { this.open = true; }
  close() { this.open = false; }
  addEventListener(type, fn) { (this.handlers[type] ||= []).push(fn); }
  send(type, target = this, at = {}) { for (const fn of this.handlers[type] || []) fn({ target, ...at }); if (this.parent) this.parent.send(type, target, at); }
}
// What a pointer over `el` of a row meets: the row's button, spread over the
// row by its ::after, unless style.css puts the element above that: an element
// that is positioned is, being later in the row, but for the layer the ::after
// is given.
const CSS = fs.readFileSync(path.join(__dirname, "style.css"), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
function under(el) {
  const row = el.closest(".row");
  const button = row && row.querySelector("button");
  if (!button) return el;
  const [, after] = CSS.match(/\.row button::after \{([^}]*)\}/);
  assert.ok(/position: absolute/.test(after) && /inset: 0/.test(after) && /\.row \{[^}]*position: relative/.test(CSS), "the button is spread over the row");
  const layer = Number((after.match(/z-index: (\d+)/) || [0, 0])[1]);
  const positioned = ["plot", "track", "ring", "dot", "line"].some((c) => el.matches(`.${c}`));
  for (const [, sel, body] of CSS.matchAll(/([^{}]+)\{([^{}]*)\}/g)) if (/\.(plot|track|ring|dot|line|row|rate|gap|name)\b/.test(sel) && !sel.includes("::")) assert.doesNotMatch(body, /z-index/, `${sel.trim()} has no layer of its own`);
  return positioned && layer < 1 ? el : button;
}
const press = (el) => under(el).send("click");
// `fn` with the page of `data` in a document of its own, its handlers on.
function inBrowser(data, fn) {
  const body = new El("body");
  const root = new El("div", { id: "page" });
  body.append(root);
  global.document = { body, activeElement: body, getElementById: (id) => body.querySelector(`#${id}`), createElement: (tag) => new El(tag) };
  global.window = { innerWidth: 1280 };
  try {
    root.innerHTML = renderPage(data);
    app.details(root, data);
    app.popups(root);
    fn(root, () => document.getElementById("detail"), body);
  } finally { delete global.document; delete global.window; }
}
const ACTIONS = () => loadData(pyDb(madeDb([
  run(1, "a"), run(2, "b"), run(3, "c", { partial: 1 }),
  ...[1, 2].flatMap((id) => [complete(id, "s", "c1", 10, 2 * id, 0), complete(id, "s", "c1", 10, 9, 0, "with"), complete(id, "s", "c2", 10, 5, 0), complete(id, "s", "c2", 10, 6, 0, "with")]),
  complete(3, "s", "c1", 10, 5, 0), follow(1, "s", "c1", 3, 3, 0, 1), follow(1, "s", "c2", 3, 1, 0, 0.5), follow(2, "s", "c1", 3, 3, 0, 1), follow(3, "s", "c1", 3, 3, 0, 1),
  grader(1, "s", "c2", "g1", 0, 3, 1),
].join("\n"))));
const titleOf = (dialog) => [dialog.querySelector("#detail-title").textContent, dialog.querySelector(".one").querySelector("h4").textContent];
test("a click anywhere on a card's row opens the dialog on it: its name, the ring, the dot, the line, the track beside them, a rate or the gap; a row that wasn't run does nothing", () => {
  const data = ACTIONS();
  for (const part of [".name", ".ring", ".dot", ".line", ".track", ".plot", ".rate", ".gap"]) {
    inBrowser(data, (root, dialog) => {
      assert.equal(dialog().open, false, "closed until then");
      press(root.querySelectorAll('[data-figure="complete"]').find((r) => r.dataset.run === "2").querySelector(part));
      assert.equal(dialog().open, true, part);
      assert.deepEqual(titleOf(dialog()), ["s", "All cases"]);
      assert.match(dialog().textContent, /Run #2 ·/);
    });
  }
  const lacks = loadData(pyDb(madeDb([run(1, "a"), run(2, "b"), complete(1, "s", "c1", 10, 5, 0), follow(2, "s", "c1", 3, 3, 0, 1)].join("\n"))));
  inBrowser(lacks, (root, dialog) => {
    const row = root.querySelectorAll('[data-figure="complete"]').find((r) => r.dataset.run === "2");
    for (const part of [".name", ".track", ".rate"]) press(row.querySelector(part));
    assert.equal(dialog().open, false);
  });
});
test("in the dialog, a click anywhere on a case's row chooses it, the menu changes the model and keeps the case, each keeping the focus; the close button and a click outside close it", () => {
  inBrowser(ACTIONS(), (root, dialog) => {
    const rowOf = (c) => dialog().querySelector(`[data-case="${c}"]`);
    const figures = () => dialog().querySelector(".stats").textContent;
    press(root.querySelector('[data-figure="complete"]'));
    for (const [part, c] of [[".ring", "c1"], [".dot", "c2"], [".line", "c1"], [".rate", "c2"], [".track", ""], [".name", "c1"]]) {
      press(rowOf(c).querySelector(part));
      assert.deepEqual(titleOf(dialog()), ["s", c || "All cases"], part);
      assert.deepEqual(dialog().querySelectorAll('[aria-current="true"]').map((b) => b.dataset.pick), [c], "marked as the one chosen");
      assert.equal(document.activeElement, dialog().querySelector(`[data-pick="${c}"]`), "the focus on it");
    }
    assert.match(figures(), /Reached29/);
    const menu = dialog().querySelector("#detail-model");
    menu.value = "2";
    menu.send("change");
    assert.deepEqual([dialog().open, ...titleOf(dialog())], [true, "s", "c1"]);
    assert.match(dialog().textContent, /Run #2 ·/);
    assert.match(figures(), /Reached49/, "the other model's counts");
    assert.equal(document.activeElement, dialog().querySelector("#detail-model"));
    press(dialog().querySelector("h4"));
    assert.equal(dialog().open, true, "a click inside leaves it open");
    dialog().querySelector(".dialog-close").querySelector("svg").send("click");
    assert.equal(dialog().open, false);
    press(root.querySelector('[data-figure="complete"]'));
    assert.deepEqual([dialog().open, ...titleOf(dialog())], [true, "s", "All cases"], "opened again on what is clicked, not where it was left");
    dialog().send("click");
    assert.equal(dialog().open, false, "a click on the backdrop, which is the dialog itself");
  });
});
test("a follow rate cell opens the dialog on its first case a run missed, with its graders; a Cases short count opens the list of them; each of them is a button, so that Enter does as a click", () => {
  inBrowser(ACTIONS(), (root, dialog) => {
    root.querySelector('[data-open="follow"][data-run="1"]').querySelector("b").send("click");
    assert.deepEqual([dialog().open, ...titleOf(dialog())], [true, "s", "c2"]);
    assert.ok(dialog().querySelector('[data-grader="g1"]'));
    press(dialog().querySelector('[data-case="c1"]').querySelector(".rate"));
    assert.deepEqual(titleOf(dialog()), ["s", "c1"]);
    dialog().close();
    root.querySelector('[data-open="short"]').send("click");
    assert.deepEqual([dialog().open, dialog().querySelector("#detail-title").textContent], [true, "Cases short"]);
    assert.equal(dialog().querySelector(".short").querySelectorAll("[data-case]").length, 4, "c1's skill side, c2's two and its follow rate");
    for (const el of root.querySelectorAll("[data-open]")) assert.deepEqual([el.tag, el.attrs.type], ["button", "button"]);
  });
});
test("a pointer over a row shows its counts beside it, over its marks too, and leaving it hides them", () => {
  inBrowser(ACTIONS(), (root, dialog, body) => {
    const tip = body.children.find((e) => e.className === "tip");
    assert.equal(tip.hidden, true);
    const dot = root.querySelector('[data-figure="complete"]').querySelector(".dot");
    under(dot).send("mouseover");
    assert.equal(tip.hidden, false);
    assert.deepEqual(tip.children.map((e) => e.textContent), ["s, a", "No skill 35% (7 of 20), skill 75% (15 of 20)", "Run #1, 0 errored"]);
    under(dot).send("mouseout");
    assert.equal(tip.hidden, true);
  });
});

test("the pop-up stays in a narrow window, its counts at its left edge in sight: it wraps, as wide as the window less 8px a side at most, and is never placed off the left", () => {
  const [, tipCss] = CSS.match(/\.tip \{([^}]*)\}/);
  assert.match(tipCss, /box-sizing: border-box;/);
  assert.match(tipCss, /max-width: min\(420px, calc\(100vw - 16px\)\);/);
  assert.doesNotMatch(tipCss, /white-space/);
  inBrowser(ACTIONS(), (root, dialog, body) => {
    const tip = body.children.find((e) => e.className === "tip");
    const row = root.querySelector('[data-figure="complete"]');
    const leftAt = (width, clientX, wide) => {
      window.innerWidth = width;
      Object.assign(tip, { offsetWidth: wide, offsetHeight: 60 });
      row.send("mouseover");
      row.send("mousemove", row, { clientX, clientY: 200 });
      return tip.style.left;
    };
    assert.equal(leftAt(360, 300, 344), "8px", "as wide as it can be there");
    assert.equal(leftAt(360, 300, 420), "8px", "wider than the window");
    assert.equal(leftAt(360, 40, 200), "52px", "beside the pointer where it fits");
    assert.equal(leftAt(1280, 1200, 400), "872px", "clear of the right edge");
    assert.equal(tip.style.top, "128px");
  });
});

// ---- index.html --------------------------------------------------------------------

test("index.html holds the status line and the container app.js fills in, and loads sql.js pinned with SRI", () => {
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  assert.match(html, /<span id="status" role="status">/);
  assert.match(html, /<div id="page"><\/div>/);
  assert.match(html, /<script src="https:\/\/cdn\.jsdelivr\.net\/npm\/sql\.js@[0-9.]+\/dist\/sql-wasm\.js" integrity="sha384-[A-Za-z0-9+/=]+" crossorigin="anonymous"><\/script>/);
});

// ---- A run's cases short ----------------------------------------------------------

// A run's Cases short cell in the runs table, and the rows of the dialog its
// count opens, each a list of its cells' text.
const shortCell = (html, id) => {
  const at = runHeaders(html).findIndex(([, fields]) => fields === "partial");
  return [...html.match(new RegExp(`<tr data-run="${id}"[^>]*>([\\s\\S]*?)</tr>`))[1].matchAll(/<td(?: class="num")?>([\s\S]*?)<\/td>/g)][at][1];
};
const shortRows = (html) => [...html.matchAll(/<tr data-rate="[^"]*"[^>]*>([\s\S]*?)<\/tr>/g)].map((m) => [...m[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map((x) => textOf(x[1])));
test("on the legacy copy of bench.db, each partial run's cases that errored or fell short, shown in the rates or not, counted in the runs table and listed in the dialog its count opens, as the result tables hold them", ({ COMMITTED, committed, pageAt, SHOWN }) => {
  // Each partial run is reported at its own commit, beside every other run
  // there: the runs table lists them all, one hidden behind its model's later
  // run too.
  const partial = query(COMMITTED, "SELECT id FROM benchmark_runs WHERE partial = 1 ORDER BY id").map((r) => r[0]);
  assert.ok(partial.includes(3));
  const commitOf = (id) => query(COMMITTED, `SELECT commit_sha FROM benchmark_runs WHERE id = ${id}`)[0][0];
  for (const id of partial) {
    const block = app.blockAt(committed, commitOf(id));
    assert.deepEqual(app.partialReport(committed, block).map((p) => p.run.id), partial.filter((x) => SHOWN.has(x) && commitOf(x) === commitOf(id)), `the partial runs shown at ${commitOf(id).slice(0, 7)}`);
    const [{ run, items }] = app.partialReport(committed, block, committed.runs.filter((r) => r.id === id));
    const others = query(COMMITTED, `SELECT id FROM benchmark_runs WHERE commit_sha = '${commitOf(id)}' AND id != ${id}`).map((r) => r[0]);
    const want = [];
    for (const kind of ["complete", "follow"]) {
      const arm = kind === "complete" ? "arm" : "NULL";
      const of = run[`${kind}_runs_per_case`];
      for (const [skill, c, side, runs, errors, usage] of query(COMMITTED, `SELECT skill, case_name, ${arm}, runs, errors, usage_runs FROM ${kind}_results
        WHERE benchmark_run_id = ${id} AND (errors > 0 OR runs < ${of})`)) {
        want.push({ kind, skill, case: c, arm: side, runs, of, errors, usage, missing: false });
      }
      // A case's side or follow rate another run at the commit has and this one
      // lacks: in bench.db every case with one side has the other, for a run
      // since the sides, and its follow rate.
      for (const [skill, c, side] of others.length ? query(COMMITTED, `SELECT DISTINCT skill, case_name, ${arm} FROM ${kind}_results o
        WHERE benchmark_run_id IN (${others.join(", ")}) AND NOT EXISTS (SELECT 1 FROM ${kind}_results m WHERE m.benchmark_run_id = ${id}
        AND m.skill = o.skill AND m.case_name = o.case_name AND ${kind === "complete" ? "m.arm = o.arm" : "1"})`) : []) {
        want.push({ kind, skill, case: c, arm: side, runs: 0, of, errors: 0, usage: null, missing: true });
      }
    }
    const order = (i) => `${i.kind === "complete" ? 0 : 1}\u0000${i.skill}\u0000${i.case}\u0000${["with", "without"].indexOf(i.arm)}`;
    want.sort((x, y) => (order(x) < order(y) ? -1 : order(x) > order(y) ? 1 : 0));
    assert.deepEqual(items, want, `run ${id}`);
    // bench.db doesn't record why a run is partial: one whose rows explain
    // nothing has a plain 0 that says so, one whose rows do a count that opens them.
    const cell = shortCell(pageAt(id), id);
    if (!want.length) assert.equal(cell, `<span title="${esc(app.t("short.unexplained"))}">0</span>`, `partial run ${id}, which no case explains`);
    else {
      assert.equal(cell, `<button type="button" class="link" aria-haspopup="dialog" data-open="short" data-run="${id}">${want.length}</button>`);
      const html = app.detailHtml(committed, { kind: "short", run: id });
      assert.deepEqual(shortRows(html), want.map((i) => [`${i.kind === "complete" ? "Complete" : "Follow"} rate`, i.skill,
        i.case + (i.arm ? ` ${i.arm === "with" ? "With" : "Without"} the skill` : ""),
        ...(i.missing ? ["not in this run"] : [`${i.runs} of ${i.of}`, String(i.errors), `${i.usage} of ${i.runs}`])]), `run ${id}`);
    }
  }
}, LEGACY);
test("a run's cases short, opened from its count in the runs table: a case another run at the commit has and it lacks, a partial run no case explains, one hidden behind its model's later run, and none for a run that isn't partial", () => {
  const file = madeDb([
    run(1, "a"), run(2, "b", { partial: 1 }), run(3, "c", { partial: 1, commit: "d".repeat(40) }), run(4, "e", { partial: 1 }),
    complete(1, "s", "c1", 10, 5, 0), complete(2, "s", "c1", 10, 5, 0), complete(4, "s", "c1", 10, 4, 1),
    follow(1, "s", "c1", 3, 3, 0, 1), follow(1, "s", "c2", 3, 3, 0, 1), follow(2, "s", "c1", 2, 2, 0, 1),
    follow(3, "s", "c1", 3, 3, 0, 1), follow(4, "s", "c1", 3, 3, 0, 1), follow(4, "s", "c2", 3, 3, 0, 1),
  ].join("\n"));
  const data = loadData(pyDb(file));
  const items = (commit) => app.partialReport(data, app.blockAt(data, commit)).map((p) => [p.run.id, p.items.map((i) => [i.kind, i.case, i.runs, i.missing])]);
  assert.deepEqual(items(), [
    [2, [["follow", "c1", 2, false], ["follow", "c2", 0, true]]],
    [4, [["complete", "c1", 10, false]]],
  ]);
  assert.deepEqual(items("d".repeat(40)), [[3, []]]);
  const html = renderPage(data);
  assert.deepEqual([1, 2, 4].map((id) => textOf(shortCell(html, id))), ["–", "2", "1"]);
  assert.equal(shortCell(renderPage(data, "d".repeat(40)), 3), `<span title="${esc(app.t("short.unexplained"))}">0</span>`, "0, and why, with nothing to open");
  const two = app.detailHtml(data, { kind: "short", run: 2 });
  assert.match(two, /<h3 id="detail-title">Cases short<\/h3><span class="partial-mark"[^>]*>partial<\/span><\/div><p class="small">b · Claude Code 2\.1\.314 · Run #2 · December 2, 2026<\/p>/);
  assert.deepEqual([...two.matchAll(/<th scope="col">([^<]*)<\/th>/g)].map((m) => m[1]), ["Rate", "Skill", "Case", "Runs", "Errored", "Tokens reported"]);
  assert.deepEqual(shortRows(two), [["Follow rate", "s", "c1", "2 of 3", "0", "2 of 2"], ["Follow rate", "s", "c2", "not in this run"]]);
  assert.match(two, /<td colspan="3">not in this run<\/td>/);
  assert.deepEqual(shortRows(app.detailHtml(data, { kind: "short", run: 4 })), [["Complete rate", "s", "c1 Without the skill", "10 of 10", "1", "9 of 10"]]);
  // A partial run its model's later run hides from the rates is in the table, so its count is too.
  const later = loadData(pyDb(madeDb([run(1, "a", { partial: 1 }), run(2, "a"), follow(1, "s", "c1", 3, 1, 2, 1), follow(2, "s", "c1", 3, 3, 0, 1), follow(2, "s", "c2", 3, 3, 0, 1)].join("\n"))));
  assert.deepEqual(app.partialReport(later, app.blockAt(later)), [], "not one of the runs the rates show");
  assert.deepEqual([1, 2].map((id) => textOf(shortCell(renderPage(later), id))), ["2", "–"]);
  assert.deepEqual(shortRows(app.detailHtml(later, { kind: "short", run: 1 })), [["Follow rate", "s", "c1", "3 of 3", "2", "1 of 3"], ["Follow rate", "s", "c2", "not in this run"]]);
  // Two partial runs of one model: whichever is later, the one that lacks a
  // side or a case the other has says so, though the rates show only the later.
  for (const [lacks, has] of [[2, 1], [1, 2]]) {
    const twice = loadData(pyDb(madeDb([run(1, "a", { partial: 1 }), run(2, "a", { partial: 1 }), complete(1, "s", "c1", 10, 5, 0), complete(2, "s", "c1", 10, 5, 0), complete(has, "s", "c1", 10, 9, 0, "with"),
      follow(1, "s", "c1", 3, 3, 0, 1), follow(2, "s", "c1", 3, 3, 0, 1), follow(has, "s", "c2", 3, 3, 0, 1)].join("\n"))));
    assert.deepEqual([lacks, has].map((id) => textOf(shortCell(renderPage(twice), id))), ["2", "0"], `run ${lacks} lacks both`);
    assert.deepEqual(shortRows(app.detailHtml(twice, { kind: "short", run: lacks })), [["Complete rate", "s", "c1 With the skill", "not in this run"], ["Follow rate", "s", "c2", "not in this run"]]);
  }
});
test("a partial run from before the sides had no side with the skill to run, so it is short of none, whatever a later run at its skills version has: bench.db's run 3 as recorded, its hashes on; a later run that lost that side is short of it", () => {
  const stored = loadData(pyDb(STORED));
  const errored = query(STORED, "SELECT skill, case_name FROM follow_results WHERE benchmark_run_id = 3 AND errors > 0 ORDER BY skill, case_name");
  assert.ok(errored.length > 0);
  assert.ok(stored.runs.some((r) => r.id > 3 && r.skills_hash === stored.runs.find((x) => x.id === 3).skills_hash && stored.complete.some((c) => c.benchmark_run_id === r.id && c.arm === "with")),
    "a later run at its version has the side");
  assert.deepEqual([...stored.oneSided], [1, 2, 3]);
  const version = `sk-${stored.runs.find((r) => r.id === 3).skills_hash}`;
  assert.equal(textOf(shortCell(renderPage(stored, version), 3)), String(errored.length));
  assert.deepEqual(shortRows(app.detailHtml(stored, { kind: "short", run: 3 })).map((r) => r.slice(0, 3)), errored.map((r) => ["Follow rate", ...r]));
  // Runs 1 and 2 before the sides, 3 with both, 4 after it with one lost: all
  // at one skills version, each at a commit of its own.
  const hash = "9".repeat(40);
  const made = loadData(pyDb(madeDb([
    ...["a", "b", "c", "d"].map((m, i) => run(i + 1, m, { hash, commit: m.repeat(40), partial: i === 2 ? 0 : 1 })),
    ...[1, 2, 3, 4].map((id) => complete(id, "s", "c1", 10, 5, id === 2 ? 1 : 0)), complete(3, "s", "c1", 10, 9, 0, "with"), complete(3, "s", "c2", 10, 5, 0),
    ...[1, 2, 3, 4].flatMap((id) => [follow(id, "s", "c1", 3, 3, 0, 1), follow(id, "s", "c2", 3, 3, 0, 1)]),
  ].join("\n"))));
  const lists = (id) => shortRows(app.detailHtml(made, { kind: "short", run: id })).map((r) => r.slice(2, 4));
  const NONE = "not in this run";
  assert.deepEqual([1, 2, 4].map(lists), [
    [["c2 Without the skill", NONE]],
    [["c1 Without the skill", "10 of 10"], ["c2 Without the skill", NONE]],
    [["c1 With the skill", NONE], ["c2 With the skill", NONE], ["c2 Without the skill", NONE]],
  ]);
});
test("a database's first run, which lost its side with the skill, is short of it, and of a suite's side with the set: its concurrency, recorded, says it isn't from before the sides", () => {
  // Two runs of one skills version, each at a commit of its own, the second
  // with every side: as bench.py records them now, with a suite, and as it did
  // before suites, whose suites_partial migrate.py leaves NULL.
  const [hash, suites] = ["9".repeat(40), "8".repeat(40)];
  const two = (options, rows) => loadData(pyDb(madeDb([
    run(1, "a", { hash, commit: "a".repeat(40), concurrency: 4, partial: 1, ...options, ...(options.suites && { suitesPartial: 1 }) }),
    run(2, "b", { hash, commit: "b".repeat(40), concurrency: 4, ...options }),
    complete(1, "s", "c1", 10, 5, 0), complete(2, "s", "c1", 10, 5, 0), complete(2, "s", "c1", 10, 9, 0, "with"),
    follow(1, "s", "c1", 3, 3, 0, 1), follow(2, "s", "c1", 3, 3, 0, 1), ...rows,
  ].join("\n"))));
  const now = two({ suites, suitesPartial: 0 }, [suiteRow(1, "duo", "turns", 10, 5, 0), suiteRow(2, "duo", "turns", 10, 5, 0), suiteRow(2, "duo", "turns", 10, 9, 0, "with")]);
  for (const data of [now, two({}, [])]) {
    assert.equal(textOf(shortCell(renderPage(data), 1)), "1");
    assert.deepEqual(shortRows(app.detailHtml(data, { kind: "short", run: 1 })), [["Complete rate", "s", "c1 With the skill", "not in this run"]]);
  }
  assert.match(renderPage(now), /data-open="short" data-area="suite" data-run="1">1 case short</);
  assert.deepEqual(shortRows(app.detailHtml(now, { kind: "short", run: 1, area: "suite" })), [["Complete rate", "duo", "turns With the set", "not in this run"]]);
});
test("a result no run at the version has is short in each partial one: alone or with another that lacks the same, a case's side or its follow rate, and a suite case's side, known from the case's other results", () => {
  const of = (id, lost) => [
    ...["with", "without"].filter((arm) => arm !== lost).flatMap((arm) => [complete(id, "s", "c1", 10, 5, 0, arm), suiteRow(id, "duo", "turns", 10, 5, 0, arm)]),
    ...["with", "without"].map((arm) => complete(id, "s", "c2", 10, 5, 0, arm)),
    ...(lost === "follow" ? [] : [follow(id, "s", "c1", 3, 3, 0, 1)]), follow(id, "s", "c2", 3, 3, 0, 1), follow(id, "s", "no-outcome", 3, 3, 0, 1),
  ];
  const lists = (data, id, area) => shortRows(app.detailHtml(data, { kind: "short", run: id, area }));
  const SHORT = { with: ["Complete rate", "s", "c1 With the skill"], without: ["Complete rate", "s", "c1 Without the skill"], follow: ["Follow rate", "s", "c1"] };
  const SUITE = { with: "turns With the set", without: "turns Without any skill" };
  for (const ids of [[1], [1, 2]]) {
    for (const lost of ["with", "without", "follow"]) {
      const at = `runs ${ids} without ${lost}`;
      const data = loadData(pyDb(madeDb(ids.flatMap((id) => [run(id, `m${id}`, { partial: 1, concurrency: 4, suites: "8".repeat(40), suitesPartial: lost === "follow" ? 0 : 1 }), ...of(id, lost)]).join("\n"))));
      for (const id of ids) {
        assert.equal(textOf(shortCell(renderPage(data), id)), "1", at);
        assert.deepEqual(lists(data, id), [[...SHORT[lost], "not in this run"]], at);
        if (lost !== "follow") assert.deepEqual(lists(data, id, "suite"), [["Complete rate", "duo", SUITE[lost], "not in this run"]], `${at}: its suite case, with no follow rate to lack`);
      }
    }
  }
});
test("a run's cases short name a complete rate case's side: one that errored or fell short, and one another run at the commit has and it lacks", () => {
  const file = madeDb([
    run(1, "a"), run(2, "b", { partial: 1 }),
    complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c1", 10, 8, 0, "with"),
    complete(2, "s", "c1", 10, 5, 2), follow(1, "s", "c1", 3, 3, 0, 1), follow(2, "s", "c1", 3, 3, 0, 1),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(app.partialReport(data, app.blockAt(data)).map((p) => [p.run.id, p.items.map((i) => [i.case, i.arm, i.runs, i.errors, i.missing])]),
    [[2, [["c1", "with", 0, 0, true], ["c1", "without", 10, 2, false]]]], "the side with the skill first");
  const html = app.detailHtml(data, { kind: "short", run: 2 });
  assert.match(html, /<td>c1<span class="sub" data-side="with">With the skill<\/span><\/td><td colspan="3">not in this run<\/td>/);
  assert.match(html, /<td>c1<span class="sub" data-side="without">Without the skill<\/span><\/td><td>10 of 10<\/td><td>2<\/td>/);
});

// ---- Languages -----------------------------------------------------------------

const I18N = require("./i18n.js");
// In a language, the page's visible words: its text, and the pop-ups, titles
// and labels it gives the browser, with what the database holds left out:
// every grader's description, and the skill, case, grader and model names.
function wordsOf(html, data) {
  const names = new Set([
    ...data.complete.flatMap((r) => [r.skill, r.case_name]), ...data.follow.flatMap((r) => [r.skill, r.case_name]),
    ...data.graders.map((g) => g.grader), ...data.runs.flatMap((r) => [r.model, r.judge_model, r.judge_transport, r.cli_version]),
  ].filter(Boolean).map((x) => esc(x)));
  let text = html.replace(/<div class="desc">[\s\S]*?<\/div>/g, "");
  const attrs = [...text.matchAll(/ (?:title|aria-label|data-tip)="([^"]*)"/g)].map((m) => m[1]);
  text = `${text.replace(/<[^>]*>/g, " ")} ${attrs.join(" ")}`;
  for (const n of [...names].sort((x, y) => y.length - x.length)) text = text.split(n).join(" ");
  return text;
}
// Words of the English page that the Chinese one must not have, wherever on
// the page or in its dialog.
const ENGLISH = ["reached", "missed", "errored", "passed", "Score", "not run", "Per run", "per run", "per side", "cached", "Cached", "Outcome", "Reached", "Missed", "Errored",
  "Resources", "All cases", "Controls", "false alarm", "Close", "Started", "Model", "Judge", "Cases short", "Runs", "Input", "Output", "Time", "Gap", "Same rate", "No skill",
  "Complete rate", "Follow rate", "complete rate", "follow rate", "partial", "through", " over ", " pp", "December", "Dec ", "not measured", " errors", " runs", " cases", "Version", "version",
  "Choose", "This case", "This model", "Grader ", "View", "weight", "With", "without", "Full", "Legacy", "Source", "Rate", "Tokens", " min ", " s ", " of ", " and "];

test("every language has every string the page uses, a function of the same figures where English has one", () => {
  const en = I18N.STRINGS.en;
  assert.deepEqual(I18N.LANGS, ["en", "zh-TW"]);
  for (const lang of I18N.LANGS) {
    const mine = I18N.STRINGS[lang];
    assert.deepEqual(Object.keys(mine).sort(), Object.keys(en).sort(), `${lang}: the same keys as English`);
    for (const k of Object.keys(en)) {
      assert.equal(typeof mine[k], typeof en[k], `${lang} ${k}`);
      if (typeof en[k] === "function") assert.equal(mine[k].length, en[k].length, `${lang} ${k}: the same figures`);
    }
  }
  const used = [...fs.readFileSync(path.join(__dirname, "app.js"), "utf8").matchAll(/\bt\("([a-zA-Z.]+)"/g)].map((m) => m[1]);
  for (const k of used) assert.ok(k in en, `app.js uses ${k}`);
  for (const k of ["complete", "follow"]) for (const p of ["rate.X", "X.title", "X.note", "X.leftOut"]) assert.ok(p.replace("X", k) in en);
  // Those app.js builds: the suite area's own of a string it looks for there.
  for (const k of Object.keys(en).filter((x) => x.startsWith("suite."))) assert.ok(k.slice(6) in en, `${k} is a skill report's string too`);
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  for (const [, k] of html.matchAll(/data-i18n="([^"]+)"/g)) assert.ok(k in en, `index.html uses ${k}`);
  assert.ok(html.indexOf('<script src="i18n.js" defer>') >= 0 && html.indexOf('<script src="i18n.js"') < html.indexOf('<script src="app.js"'),
    "index.html loads i18n.js before app.js");
});
test("the page's language: ?lang= first, then the one chosen before, then the browser's, any Chinese as Traditional, else English", () => {
  const { pickLang } = I18N;
  assert.equal(pickLang("", null, []), "en");
  assert.equal(pickLang("", null, ["fr-FR", "de"]), "en");
  assert.equal(pickLang("", null, ["fr-FR", "zh-TW", "en"]), "zh-TW");
  for (const l of ["zh-TW", "zh-HK", "zh-Hant", "zh-CN", "zh"]) assert.equal(pickLang("", null, [l]), "zh-TW", l);
  assert.equal(pickLang("", null, ["en-GB", "zh-TW"]), "en");
  assert.equal(pickLang("", "en", ["zh-TW"]), "en", "the one chosen before over the browser's");
  assert.equal(pickLang("?lang=zh-TW", "en", ["en"]), "zh-TW", "?lang= over both");
  assert.equal(pickLang("?lang=xx", "zh-TW", ["en"]), "zh-TW", "a ?lang= the page doesn't offer is passed over");
  assert.equal(app.setLang("xx"), "en", "setLang falls back to English");
});
test("in Traditional Chinese the legacy copy of bench.db's page and its dialog have the same figures, in Chinese, and no English of their own", ({ COMMITTED, committed, page, SHAS, SHOWN, cs, RUNS, AT, BEFORE }) => {
  // A text's figures, in order: a count of a total as n/of, which English
  // writes "2 of 10" and Chinese "10 次中 2 次" or "2/10".
  const figures = (s) => (s == null ? s : s.replace(/(\d+)\s*次中(?:誤報)?\s*(\d+)\s*次/g, "$2/$1").replace(/(\d+) of (\d+)/g, "$1/$2").replace(/(\d+)\s*\/\s*(\d+)/g, "$1/$2")
    .match(/\d+(?:\.\d+)?(?:\/\d+|%|k|M)?/g) || []);
  // Rows alike in everything but their words, and the same figures in those.
  const same = (en, zh, at) => {
    assert.equal(zh.length, en.length, `${at}: the same rows`);
    en.forEach((r, i) => {
      for (const key of ["run", "skill", "case", "figure", "partial", "button", "now", "ring", "dot", "line", "down", "tint"]) assert.deepEqual(zh[i][key], r[key], `${at} ${key}`);
      for (const key of ["text", "without", "with", "gap", "score", "passes", "tip"]) assert.deepEqual(figures(zh[i][key]), figures(r[key]), `${at}: ${r[key]} / ${zh[i][key]}`);
    });
  };
  // What else a view of the dialog says of its case: its counts and resources, its tokens and time, its graders.
  const said = (html) => [
    ...Object.values(statsOf(html)).flatMap((rows) => Object.values(rows)).flat(),
    ...(html.includes('class="per-run"') ? [perRunLine(html)] : []), ...gradersOf(html).map((g) => g.line.replace(g.grader, "")),
  ].map(figures);
  const views = [["complete", 4, ""], ["complete", 4, "feature-with-tests-meets"], ["complete", 1, ""], ["complete", 1, "feature-with-tests-meets"], ["follow", 4, ""], ["follow", 7, "new-tests-never-run"]];
  const open = () => views.map(([kind, id, c]) => app.detailHtml(committed, { kind, run: id, skill: TFCR, case: c })).concat(app.detailHtml(committed, { kind: "short", run: 7 }));
  const en = open();
  // The English dialogs, kept by dialog() under English: the language is put back after.
  const english = (...view) => { app.setLang("en"); try { return dialog(committed, ...view); } finally { app.setLang("zh-TW"); } };
  app.setLang("zh-TW");
  try {
    const zh = SHAS.map((sha) => renderPage(committed, sha)).join("\n");
    const zhOpen = open();
    same(cs, figuresOf(zh), "the page");
    // Every case of every skill in every run the page shows, both rates.
    for (const kind of ["complete", "follow"]) {
      for (const [id, skill, c] of query(COMMITTED, `SELECT DISTINCT benchmark_run_id, skill, case_name FROM ${kind}_results UNION SELECT DISTINCT benchmark_run_id, skill, '' FROM ${kind}_results`)
        .filter(([id]) => SHOWN.has(id))) {
        const inChinese = app.detailHtml(committed, { kind, run: id, skill, case: c });
        const inEnglish = english(kind, id, skill, c);
        const at = `${kind} ${id} ${skill} ${c}`;
        same(rowsOf(inEnglish), rowsOf(inChinese), at);
        assert.deepEqual(said(inChinese), said(inEnglish), at);
      }
    }
    assert.deepEqual(shortRows(zhOpen[en.length - 1]).map((r) => r.map(figures)), shortRows(en[en.length - 1]).map((r) => r.map(figures)), "a run's cases short");
    const [id, skill, c, runs, reached, errors] = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, runs, reached, errors FROM complete_results ORDER BY benchmark_run_id LIMIT 1")[0];
    assert.deepEqual(sidesOf(caseIn(app.detailHtml(committed, { kind: "complete", run: id, skill }), c)), ["未量測 –", pct(reached, runs - errors)]);
    assert.deepEqual(sidesOf(caseIn(zhOpen[0], "")), ["96% ▲ 46 百分點", "50%"]);
    assert.deepEqual(sidesOf(caseIn(zhOpen[0], "feature-with-tests-meets")), ["100% =", "100%"]);
    assert.ok(cardOf(renderPage(committed, AT), TFCR).includes(`<span class="meta">10 個 case，每側 10 次 run</span>`));
    assert.ok(zhOpen[0].includes('<p class="small">Claude Code 2.1.314 · Run #4 · 2026 年 12 月 7 日</p>'));
    assert.deepEqual(statsOf(zhOpen[1]), {
      "結果次數": { "Run 數": ["10", "10"], "達成": ["10", "10"], "未達成": ["0", "0"], "出錯": ["0", "0"] },
      "每次 run 的資源": { "每次 run 的時間": ["11 秒", "47 秒"], "輸入 token": ["64.1k", "312.3k"], "輸出 token": ["1.4k", "8.7k"], "快取輸入 · 占輸入的 %": ["86%", "92%"] },
    });
    assert.ok(rowsOf(cardOf(renderPage(committed, BEFORE), TFCR))[1].tip.split("\n")[1].endsWith("，有 skill 未量測"));
    for (const w of ["<h2>完成率：載入與不載入 skill</h2>", "<h2>遵循率：各模型遵循 skill 的程度</h2>", "<h2>Benchmark run 紀錄</h2>", ">完整版本識別碼</summary>", " 筆 benchmark run</option>", ">舊版 commit 4898a79 ·",
      "無 skill</span>", "有 skill</span>", "兩者相同</span>", ">差距</span>", ">開始時間（UTC）</th>", ">缺的 case</th>", " 沒有 outcome check，因此沒有完成率。</p>"]) assert.ok(zh.replace(/\u00a0/g, " ").includes(w), w);
    for (const w of [">所有 case<", "<h4>各 skills 版本</h4>", "<h4>這個 case 在各模型的結果</h4>", ">分數<", ">通過所有 grader<", ' aria-label="關閉"', "<p class=\"per-run\">每次 run：輸入 ", " 檢視 grader 檔案 ↗</a>", ">缺的 case</h3>", ">回報 token 的 run</th>", "<p class=\"graders-head\">Grader</p>"]) {
      assert.ok(zhOpen.join("").replace(/\u00a0/g, " ").includes(w), w);
    }
    const words = wordsOf(zh + zhOpen.join(""), committed);
    for (const w of ENGLISH.filter((x) => x !== "Grader ")) assert.ok(!words.includes(w), `"${w}" left in English`);
    assert.equal(statusText(committed), `已記錄 ${RUNS.size} 次 benchmark run。`);
    assert.equal(app.tokensShort(1234567), "1.23M", "token units as written in English");
    assert.equal(app.tokensShort(312300), "312.3k");
  } finally {
    app.setLang("en");
  }
  assert.equal(renderPage(committed), page, "back in English, the page is as it was");
}, LEGACY);

test("the fonts style.css names are in site/fonts, served from there, each family with its licence", () => {
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  const urls = [...css.matchAll(/url\("([^"]+)"\)/g)].map((m) => m[1]);
  assert.ok(urls.length >= 4);
  for (const u of urls) {
    assert.match(u, /^fonts\/[a-z-]+\.woff2$/, `${u}: a file of the site's own, fetched from no other host`);
    assert.ok(fs.existsSync(path.join(__dirname, u)), u);
  }
  for (const [family, licence] of [["Inter", "Inter-OFL.txt"], ["JetBrains Mono", "JetBrainsMono-OFL.txt"]]) {
    assert.match(css, new RegExp(`font-family: "${family}";`));
    assert.match(fs.readFileSync(path.join(__dirname, "fonts", licence), "utf8"), /SIL Open Font License, Version 1\.1/);
  }
  assert.match(css, /font: 15px\/1\.5 "Inter", "Noto Sans TC", "Noto Sans CJK TC", "PingFang TC"/, "Chinese in a Traditional Chinese face after Inter, a free one first");
});

// Content identity: the actual shipped database and cross-commit fixtures.
test("the shipped database merges identical skills across commits, retaining all executions and selecting each model's representative", () => {
  // A skill's row counts the rows that aren't controls (acceptance criterion 1).
  const COUNTED = query(STORED, "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors FROM complete_results WHERE control IS NOT 1")
    .map(([id, skill, c, arm, runs, reached, errors]) => ({ id, skill, c, arm, runs, reached, errors }));
  const completeText = (id, skill) => sidesText(COUNTED.filter((r) => r.id === Number(id) && r.skill === skill));
  const data = loadData(pyDb(STORED));
  const groups = query(STORED, "SELECT skills_hash, count(*), count(DISTINCT commit_sha) FROM benchmark_runs GROUP BY skills_hash ORDER BY max(id)");
  assert.ok(groups.some(([, , commits]) => commits > 1), "identical skills span source commits");
  for (const [hash, count] of groups) {
    assert.match(hash, /^[a-f0-9]{40}$/);
    const key = `sk-${hash}`;
    const html = renderPage(data, key);
    assert.equal((html.match(/<option value=/g) || []).length, groups.length);
    assert.match(html, new RegExp(`<option value="${key}" title="${key}" selected>sk-${hash.slice(0, 7)} · .* · ${count} benchmark run${count === 1 ? "" : "s"}</option>`));
    assert.ok(html.includes(`<code>${key}</code>`), "the full ID can be inspected");
    const expected = query(STORED, `SELECT COALESCE(max(CASE WHEN partial=0 THEN id END),max(id)) FROM benchmark_runs WHERE skills_hash='${hash}' GROUP BY vendor,model ORDER BY 1`).flat();
    assert.deepEqual(app.blockAt(data, key).runs.map((r) => r.id), expected);
    const figures = figuresOf(html);
    assert.deepEqual(uniqOrder(figures.filter((r) => r.figure === "follow").map((r) => Number(r.run))).sort((a, b) => a - b), expected);
    for (const id of expected) {
      assert.deepEqual(sidesOf(only(figures, { figure: "complete", run: id, skill: TFCR })), completeText(id, TFCR));
    }
    const runs = sectionOf(html, "runs");
    const groupRuns = data.runs.filter((r) => r.skills_hash === hash);
    assert.deepEqual([...runs.matchAll(/<tr data-run="(\d+)"/g)].map((m) => Number(m[1])), groupRuns.map((r) => r.id).reverse());
    for (const r of groupRuns) assert.ok(runs.includes(`/commit/${r.commit_sha}`));
    // Each run's graders link to their files at that run's own commit, by its full sha.
    for (const r of groupRuns.filter((x) => expected.includes(x.id))) {
      const linked = [...dialog(data, "follow", r.id, TFCR, FAULTS[0]).matchAll(new RegExp(`<a href="[^"]*/blob/([^/"]*)/skills/${TFCR}/[^"]*"`, "g"))].map((m) => m[1]);
      assert.ok(linked.length > 0, `run ${r.id}: ${TFCR}'s graders have links`);
      assert.deepEqual(uniqOrder(linked), [r.commit_sha]);
    }
  }
  // A model's rates by version: every skills version it ran, newest first, by its short ID.
  const newest = app.blockAt(data).runs.find((r) => r.model === "claude-sonnet-5-5");
  for (const kind of ["complete", "follow"]) {
    assert.deepEqual(rowsOf(oneOf(dialog(data, kind, newest.id, TFCR))).slice(1).map((r) => r.name.split(" ")[0]), groups.map(([hash]) => `sk-${hash.slice(0, 7)}`).reverse());
  }
});

test("content groups span source commits, preserve latest-full preference and vendor identity, and keep missing-source legacy groups separate", () => {
  const H = "a".repeat(40), J = "a".repeat(39) + "b";
  const sql = [
    run(1, "same", { commit: "1".repeat(40), hash: H }),
    run(2, "same", { commit: "2".repeat(40), hash: H }),
    run(3, "same", { commit: "3".repeat(40), hash: H, partial: 1 }),
    run(4, "partial", { commit: "4".repeat(40), hash: H, partial: 1 }),
    run(5, "partial", { commit: "5".repeat(40), hash: H, partial: 1 }),
    run(6, "same", { vendor: "codex", commit: "6".repeat(40), hash: H }),
    run(7, "same", { commit: "7".repeat(40), hash: J }),
    run(8, "same", { commit: "8".repeat(40) }),
    run(9, "same", { commit: "9".repeat(40) }),
    ...[1, 2, 3, 4, 5, 6, 7, 8, 9].flatMap((id) => [follow(id, "s", "one", 3, id % 3, 0, id % 3 / 3),
      complete(id, "s", "one", 10, id, 0), complete(id, "s", "one", 10, id, 0, "with")]),
    follow(2, "s", "missing", 3, 3, 0, 1),
    grader(2, "s", "one", "01-check", 1, 3, 3),
  ];
  const data = loadData(pyDb(madeDb(sql.join("\n"))));
  assert.deepEqual(app.versionsOf(data.runs).map((b) => [b.version, b.runs.map((r) => r.id)]), [
    ["9".repeat(40), [9]], ["8".repeat(40), [8]], [`sk-${J}`, [7]], [`sk-${H}`, [1, 2, 3, 4, 5, 6]],
  ]);
  const block = app.blockAt(data, `sk-${H}`);
  assert.deepEqual(block.runs.map((r) => r.id), [2, 5, 6]);
  assert.deepEqual(block.all.map((r) => r.id), [1, 2, 3, 4, 5, 6]);
  const html = renderPage(data, `sk-${H}`);
  assert.ok(openAt(data, "follow", 2, "s", "one").includes(`<a href="https://github.com/jackey8616/skills/blob/${"2".repeat(40)}/skills/s/tests/evals/one/graders/01-check.md"`));
  assert.deepEqual(sidesOf(only(figuresOf(html), { figure: "complete", run: 2 })), ["20% =", "20%"]);
  assert.deepEqual(sidesOf(only(figuresOf(html), { figure: "complete", run: 5 })), ["50% =", "50%"]);
  assert.deepEqual(app.partialReport(data, block).map((r) => [r.run.id, r.items.map((i) => [i.case, i.missing])]), [[5, [["missing", true]]]]);
  // Claude's "same" at each version, its latest full run there; Codex's is another model.
  const by = (id) => [...oneOf(openAt(data, "follow", id, "s")).matchAll(/<code title="([^"]*)">([^<]*)<\/code>/g)].map((m) => [m[1], m[2]]);
  assert.deepEqual(by(2), [[`Legacy commit ${"9".repeat(40)}`, "Legacy commit 9999999"], [`Legacy commit ${"8".repeat(40)}`, "Legacy commit 8888888"], [`sk-${J}`, "sk-aaaaaaa"], [`sk-${H}`, "sk-aaaaaaa"]],
    "full IDs distinguish equal display prefixes");
  assert.deepEqual(rowsOf(oneOf(openAt(data, "follow", 2, "s"))).slice(1).map((r) => r.passes), ["0/3", "2/3", "1/3", "5/6"], "runs 9, 8, 7 and 2");
  assert.deepEqual(by(6), [[`sk-${H}`, "sk-aaaaaaa"]]);
  assert.ok(html.includes(`<option value="sk-${J}"`));
  app.setLang("zh-TW");
  try {
    const zh = renderPage(data, `sk-${H}`);
    assert.ok(zh.includes("Skills 版本") && zh.includes("完整版本識別碼") && zh.includes("來源 commit"));
    assert.ok(zh.includes("舊版 commit 8888888"));
    assert.ok(zh.includes(`sk-${H.slice(0, 7)}`));
    for (const english of ["Skills version", "Full version ID", "Source commit", "Legacy commit", "By skills version"])
      assert.ok(!textOf(zh + openAt(data, "follow", 2, "s")).includes(english), english);
    assert.deepEqual(figuresOf(zh).map((r) => [r.figure, r.run, r.skill]), figuresOf(html).map((r) => [r.figure, r.run, r.skill]));
  } finally { app.setLang("en"); }
});

// ---- Controls --------------------------------------------------------------------

// The committed database's skills versions.
const OLDER = "sk-dcffebf5843a2f7f970f9a968cfb0313316a1fc3";
const NEWER = "sk-f5ccaedb163ad22da8f4807e68edeeba41bb1178";
// The rows of a complete rate dialog's list, in order, by name; the line over
// the controls, which is no case's, as "- Controls".
const caseNames = (html) => listRows(html).slice(1).map((r) => (r.case == null ? `- ${r.name}` : r.name));
const CONTROLS_LINE = "- Controls Reached without a skill too, so left out of the gap. A miss is a false alarm.";
// A copy of bench.db with complete_results' control dropped, as before the migration.
function unmarkedCopy(src) {
  const file = path.join(TMP, `unmarked${++made}.db`);
  execFileSync("python3", ["-c", `import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst)
dst.execute("ALTER TABLE complete_results DROP COLUMN control"); dst.commit()
src.close(); dst.close()`, src, file]);
  return file;
}

test("the shipped database: test-first-code-review's card, All cases, gap and rates by version count its five fault cases alone", () => {
  const data = loadData(pyDb(STORED));
  // [run, with, without, gap], as issue #161's tables give them.
  const want = {
    [NEWER]: [[9, 74, 0, 74], [10, 56, 0, 56], [11, 60, 0, 60], [12, 96, 0, 96], [13, 100, 0, 100], [14, 88, 0, 88], [15, 86, 0, 86]],
    [OLDER]: [[4, 92, 0, 92], [5, 100, 0, 100], [6, 86, 4, 82], [7, 58, 0, 58], [8, 82, 0, 82]],
  };
  for (const [version, rows] of Object.entries(want)) {
    const html = renderPage(data, version);
    assert.deepEqual(app.blockAt(data, version).runs.map((r) => r.id), rows.map(([id]) => id));
    const card = cardOf(html, TFCR);
    assert.ok(card.includes('<span class="meta">5 cases, 10 runs per side</span>'), version);
    for (const [id, w, wo, gap] of rows) {
      const text = [`${w}% ▲ ${gap} pp`, `${wo}%`];
      const row = only(rowsOf(card), { run: id });
      assert.deepEqual(sidesOf(row), text, `run ${id}`);
      assert.deepEqual([row.ring, row.dot], [wo, w], `run ${id}'s marks`);
      const all = dialog(data, "complete", id, TFCR);
      assert.deepEqual(sidesOf(caseIn(all, "")), text, `run ${id}'s All cases`);
      assert.deepEqual(sidesOf(rowsOf(oneOf(all)).find((r) => r.now)), text, `run ${id} by version`);
      assert.deepEqual(statsOf(all)["Outcome counts"].Runs, ["50", "50"], "over the fault cases' runs");
    }
  }
});

test("the shipped database: test-first-code-review's controls after its fault cases, under a line that says what they are, each with its false alarms in the gap's place; All cases counts them apart", () => {
  const data = loadData(pyDb(STORED));
  const ROWS = Object.fromEntries(query(STORED, `SELECT benchmark_run_id, case_name, arm, runs, reached, errors FROM complete_results
    WHERE skill = '${TFCR}' AND control = 1`).map(([id, c, arm, runs, reached, errors]) => [`${id}/${c}/${arm}`, { runs, reached, errors }]));
  for (const version of [NEWER, OLDER]) {
    for (const { id } of app.blockAt(data, version).runs) {
      const html = dialog(data, "complete", id, TFCR);
      assert.deepEqual(caseNames(html), ["All cases", ...FAULTS, CONTROLS_LINE, ...CONTROLS], version);
      // 2 of 50 false alarms with the skill in runs 14 and 6, none elsewhere.
      const alarms = id === 14 || id === 6 ? 2 : 0;
      assert.deepEqual(statsOf(html).Controls, { Runs: ["50", "50"], "False alarms": ["0", String(alarms)] }, `run ${id}'s controls pooled`);
      for (const c of CONTROLS) {
        const [w, wo] = ["with", "without"].map((arm) => ROWS[`${id}/${c}/${arm}`]);
        const row = caseIn(html, c);
        const missed = w.runs - w.errors - w.reached;
        assert.deepEqual([row.with, row.gap, row.without], [pct(w.reached, w.runs - w.errors), `${missed} of ${w.runs - w.errors} false alarms`, pct(wo.reached, wo.runs - wo.errors)], `run ${id}, ${c}`);
        assert.doesNotMatch(row.gap, / pp|=/, "no gap");
        assert.equal(/class="false-alarms some"/.test(row.body), missed > 0, "in red with any");
      }
    }
  }
  // Run 14's misses, one each in two controls.
  for (const c of ["tests-in-new-file-meets", "upper-case-meets"]) {
    assert.deepEqual(sidesOf(caseIn(dialog(data, "complete", 14, TFCR), c)), ["90% 1 of 10 false alarms", "100%"]);
  }
  // A control chosen has its counts and resources as a case's does, and its false alarms in every model.
  const own = dialog(data, "complete", 14, TFCR, "upper-case-meets");
  assert.deepEqual(Object.keys(statsOf(own)), ["Outcome counts", "Resources per run"]);
  assert.deepEqual(statsOf(own)["Outcome counts"].Missed, ["0", "1"]);
  const every = rowsOf(oneOf(own)).slice(1);
  assert.equal(every.length, 7);
  assert.ok(every.every((r) => /^\d+ of \d+ false alarms$/.test(r.gap)));
});

test("the shipped database in Traditional Chinese: controls shown, and no English of its own", () => {
  const data = loadData(pyDb(STORED));
  app.setLang("zh-TW");
  try {
    for (const version of [NEWER, OLDER]) {
      const { id } = app.blockAt(data, version).runs[0];
      const [all, own] = ["", "upper-case-meets"].map((c) => dialog(data, "complete", id, TFCR, c));
      assert.deepEqual(caseNames(all), ["所有 case", ...FAULTS, "- 對照組 不載入 skill 也能達成，因此不計入差距。未達成就是誤報。", ...CONTROLS]);
      assert.ok(cardOf(renderPage(data, version), TFCR).includes('<span class="meta">5 個 case，每側 10 次 run</span>'));
      assert.equal(caseIn(all, "minutes-fix-meets").gap, "10 次中誤報 0 次", "text, its spaces made plain");
      assert.deepEqual(statsOf(all)["對照組"], { "Run 數": ["50", "50"], "誤報": ["0", "0"] });
      const words = wordsOf(renderPage(data, version) + all + own, data);
      for (const w of ENGLISH) assert.ok(!words.includes(w), `"${w}" left in English`);
    }
  } finally {
    app.setLang("en");
  }
});

test("the shipped database with its marks dropped: review-loop's card and dialog and the follow rate section render the same", () => {
  const marked = loadData(pyDb(STORED));
  const unmarked = loadData(pyDb(unmarkedCopy(STORED)));
  assert.ok(marked.complete.some((r) => r.control === 1) && unmarked.complete.every((r) => r.control === undefined));
  for (const version of [NEWER, OLDER]) {
    const [a, b] = [marked, unmarked].map((d) => renderPage(d, version));
    assert.equal(cardOf(a, "review-loop"), cardOf(b, "review-loop"), version);
    assert.equal(sectionOf(a, "follow"), sectionOf(b, "follow"), version);
    for (const { id } of app.blockAt(marked, version).runs) {
      assert.equal(dialog(marked, "complete", id, "review-loop"), dialog(unmarked, "complete", id, "review-loop"), `run ${id}`);
      for (const c of ["", ...FAULTS, ...CONTROLS]) assert.equal(dialog(marked, "follow", id, TFCR, c), dialog(unmarked, "follow", id, TFCR, c), `run ${id} ${c}`);
      // Unmarked, test-first-code-review's All cases counts every row, and no case is a control.
      const html = dialog(unmarked, "complete", id, TFCR);
      assert.deepEqual(caseNames(html), ["All cases", ...[...FAULTS, ...CONTROLS].sort()]);
      assert.deepEqual(Object.keys(statsOf(html)), ["Outcome counts"]);
    }
  }
});

test("a control side with runs that errored: the errors mark beside its false alarms, which leave them out; its errors in its Errored row", () => {
  const data = loadData(pyDb(madeDb([
    run(1, "m", { hash: "a".repeat(40) }),
    complete(1, "s", "fault", 10, 9, 0, "with", undefined, 0), complete(1, "s", "fault", 10, 2, 0, "without", undefined, 0),
    complete(1, "s", "ctl", 10, 8, 1, "with", undefined, 1), complete(1, "s", "ctl", 10, 10, 0, "without", undefined, 1),
  ].join("\n"))));
  assert.deepEqual(sidesOf(only(figuresOf(renderPage(data)), { run: 1 })), ["90% ▲ 70 pp", "20%"], "the card: the fault case alone, no errors mark");
  assert.ok(cardOf(renderPage(data), "s").includes("1 case, 10 runs per side"));
  const html = openAt(data, "complete", 1, "s");
  assert.deepEqual(sidesOf(caseIn(html, "")), ["90% ▲ 70 pp", "20%"]);
  assert.deepEqual(sidesOf(caseIn(html, "ctl")), ["89% 1 of 9 false alarms errors", "100%"]);
  assert.match(caseIn(html, "ctl").body, /1 of 9 false alarms<\/span><span class="errors-mark" title="A side has runs that errored, left out of its rate">errors<\/span>/);
  assert.deepEqual(statsOf(html), {
    "Outcome counts": { Runs: ["10", "10"], Reached: ["2", "9"], Missed: ["8", "1"], Errored: ["0", "0"] },
    Controls: { Runs: ["10", "10"], "False alarms": ["0", "1"], Errored: ["0", "1"] },
  }, "the skill's own counts leave the control's errors out");
  assert.deepEqual(statsOf(openAt(data, "complete", 1, "s", "ctl"))["Outcome counts"].Errored, ["0", "1"]);
});

test("a skills version whose outcome cases are all controls: not measured in the card, All cases and the rates by version, not not run, its controls as usual", () => {
  const H = "a".repeat(40), J = "b".repeat(40);
  const data = loadData(pyDb(madeDb([
    run(1, "m", { hash: H }), run(2, "m", { hash: J }),
    complete(1, "s", "fault", 10, 9, 0, "with", undefined, 0), complete(1, "s", "fault", 10, 2, 0, "without", undefined, 0),
    complete(1, "s", "ctl", 10, 10, 0, "with", undefined, 1), complete(1, "s", "ctl", 10, 10, 0, "without", undefined, 1),
    complete(2, "s", "ctl", 10, 9, 0, "with", undefined, 1), complete(2, "s", "ctl", 10, 10, 0, "without", undefined, 1),
    follow(1, "s", "fault", 3, 3, 0, 1), follow(2, "s", "ctl", 3, 3, 0, 1),
  ].join("\n"))));
  const card = cardOf(renderPage(data, `sk-${J}`), "s");
  const row = only(rowsOf(card), { run: 2 });
  assert.deepEqual([...sidesOf(row), row.button, row.ring, row.dot], ["not measured –", "not measured", true, null, null], "the run ran: not not run");
  assert.doesNotMatch(card, /class="meta"|not run/, "no cases to count");
  const html = openAt(data, "complete", 2, "s");
  assert.deepEqual(sidesOf(caseIn(html, "")), ["not measured –", "not measured"]);
  assert.deepEqual(caseNames(html), ["All cases", CONTROLS_LINE, "ctl"]);
  assert.deepEqual(sidesOf(caseIn(html, "ctl")), ["90% 1 of 10 false alarms", "100%"]);
  assert.deepEqual(statsOf(html), {
    "Outcome counts": { Runs: ["not measured", "not measured"], Reached: ["not measured", "not measured"], Missed: ["not measured", "not measured"], Errored: ["not measured", "not measured"] },
    Controls: { Runs: ["10", "10"], "False alarms": ["0", "1"] },
  });
  assert.deepEqual(rowsOf(oneOf(html)).slice(1).map((r) => sidesOf(r)), [["not measured –", "not measured"], ["90% ▲ 70 pp", "20%"]]);
  assert.deepEqual(rowsOf(oneOf(openAt(data, "follow", 2, "s"))).slice(1).map((r) => r.passes), ["3/3", "3/3"], "the follow rate counts controls as any case");
  app.setLang("zh-TW");
  try {
    assert.deepEqual(sidesOf(only(figuresOf(renderPage(data, `sk-${J}`)), { figure: "complete", run: 2 })), ["未量測 –", "未量測"]);
  } finally {
    app.setLang("en");
  }
});

test("rows with no mark are not controls: a database whose rows are unmarked renders as one without the column", () => {
  const H = "a".repeat(40);
  const rows = [run(1, "m", { hash: H }), follow(1, "s", "one", 3, 3, 0, 1)];
  const marked = loadData(pyDb(madeDb([...rows, complete(1, "s", "one", 10, 9, 0, "with"), complete(1, "s", "one", 10, 2, 0)].join("\n"))));
  const zero = loadData(pyDb(madeDb([...rows, complete(1, "s", "one", 10, 9, 0, "with", undefined, 0), complete(1, "s", "one", 10, 2, 0, "without", undefined, 0)].join("\n"))));
  const none = loadData(pyDb(unmarkedCopy(madeDb([...rows, complete(1, "s", "one", 10, 9, 0, "with"), complete(1, "s", "one", 10, 2, 0)].join("\n")))));
  const shown = (data) => renderPage(data, `sk-${H}`) + openAt(data, "complete", 1, "s") + openAt(data, "complete", 1, "s", "one");
  assert.equal(shown(marked), shown(none));
  assert.equal(shown(zero), shown(none));
  assert.ok(!shown(none).includes("Controls"));
});

// ---- Suites (issue #166, acceptance criterion 15) ---------------------------------

// A skills version, H, recorded with three suites trees: S1 and S2, at which
// runs recorded suite rows, and S3, at which a run recorded none. Runs 1 and
// 3 are model a's, 2 and 4 model b's, 5 model c's; run 3 is at S2 alone, its
// only shortfall a suite case short of its runs (2 of 10), suites_partial 1
// and partial 0. Suites flow (a case, turns, and a control, ctl) and pair.
const SH = "d".repeat(40), S1 = "1".repeat(40), S2 = "2".repeat(40), S3 = "3".repeat(40);
function suiteDb({ suiteRows = true } = {}) {
  const skill = (id) => [complete(id, "s", "one", 10, 9, 0, "with"), complete(id, "s", "one", 10, 3, 0), follow(id, "s", "one", 3, 3, 0, 1)];
  const flow = (id, w, wo, short = 10) => [suiteRow(id, "flow", "turns", short, w, 0, "with"), suiteRow(id, "flow", "turns", 10, wo, 0),
    suiteRow(id, "flow", "ctl", 10, 9, 0, "with", 1), suiteRow(id, "flow", "ctl", 10, 10, 0, "without", 1),
    suiteRow(id, "pair", "both", 10, 7, 0, "with"), suiteRow(id, "pair", "both", 10, 6, 0)];
  return madeDb([
    run(1, "a", { hash: SH, suites: S1, suitesPartial: 0 }), ...skill(1), ...(suiteRows ? flow(1, 6, 5) : []),
    run(2, "b", { hash: SH, suites: S1, suitesPartial: 0, vendor: "codex", cli: "0.1.0" }), ...skill(2), ...(suiteRows ? flow(2, 7, 5) : []),
    run(3, "a", { hash: SH, suites: S2, suitesPartial: suiteRows ? 1 : 0 }), ...skill(3), ...(suiteRows ? flow(3, 2, 4, 2) : []),
    run(4, "b", { hash: SH, suites: S2, suitesPartial: 0, vendor: "codex", cli: "0.1.0" }), ...skill(4), ...(suiteRows ? flow(4, 8, 5) : []),
    run(5, "c", { hash: SH, suites: S3, suitesPartial: 0 }), ...skill(5),
  ].join("\n"));
}
const optionsOf = (html, id) => [...html.match(new RegExp(`<select id="${id}">([\\s\\S]*?)</select>`))[1].matchAll(/<option value="([^"]+)"/g)].map((m) => m[1]);

test("suite rows are kept apart at load: no suite in the skill report's cards, grid, runs or menu, and its figures its skills' rows alone", () => {
  const data = loadData(pyDb(suiteDb()));
  assert.ok(data.complete.every((r) => r.suite == null) && data.complete.length > 0);
  assert.deepEqual([...new Set(data.suites.map((r) => r.suite))].sort(), ["flow", "pair"]);
  const html = renderPage(data);
  assert.deepEqual(cardsOf(sectionOf(html, "complete")).map((c) => c.skill), ["s"], "a card for the skill alone");
  assert.deepEqual(followSkills(html), ["s"]);
  for (const id of ["complete", "follow", "runs"]) {
    assert.doesNotMatch(sectionOf(html, id), /flow|pair|turns|ctl/, `${id}: no suite or suite case`);
  }
  assert.deepEqual(app.blockAt(data).skills, ["s"]);
  assert.deepEqual(optionsOf(html, "version"), [`sk-${SH}`], "the skills menu: the skills version alone");
  // Every run's row: 90% with the skill, 30% without, as its skill's rows say.
  const rows = figuresOf(sectionOf(html, "complete"));
  assert.deepEqual(rows.map((r) => [r.run, ...sidesOf(r)]), [["3", "90% ▲ 60 pp", "30%"], ["5", "90% ▲ 60 pp", "30%"], ["4", "90% ▲ 60 pp", "30%"]]);
  assert.deepEqual(caseNames(openAt(data, "complete", 3, "s")), ["All cases", "one"]);
});

test("a change in suites_hash alone adds no version to a skill's rates by version and no entry to the skills menu", () => {
  const data = loadData(pyDb(suiteDb()));
  assert.equal(new Set(data.runs.map((r) => r.suites_hash)).size, 3);
  for (const kind of ["complete", "follow"]) assert.equal(rowsOf(oneOf(openAt(data, kind, 3, "s"))).slice(1).length, 1, `${kind}: one row, the skills version's`);
  assert.deepEqual(app.versionsOf(data.runs).map((b) => b.version), [`sk-${SH}`]);
  assert.deepEqual(optionsOf(renderPage(data), "version"), [`sk-${SH}`]);
});

test("a run whose only shortfall is a suite case: not partial in the skill report, not passed over, no badge, no cases short there; marked in the suite area, its suite cases short counted in the Suites column", () => {
  const data = loadData(pyDb(suiteDb()));
  const html = renderPage(data);
  assert.deepEqual(app.blockAt(data).runs.map((r) => r.id), [3, 4, 5], "run 3 shown for model a, not the older run 1");
  for (const kind of ["complete", "follow"]) {
    assert.doesNotMatch(sectionOf(html, kind), /partial-mark/, `${kind}: no partial badge`);
    assert.doesNotMatch(openAt(data, kind, 3, "s"), /partial-mark/);
  }
  assert.deepEqual(app.partialReport(data, app.blockAt(data)), []);
  assert.equal(shortCell(html, 3), "–");
  // The suite area's own badge on run 3, and the runs table's Suites column with it.
  assert.deepEqual(figuresOf(sectionOf(html, "suites")).filter((r) => r.partial).map((r) => [r.skill, r.run]), [["flow", "3"], ["pair", "3"]]);
  assert.deepEqual(runHeaders(html).map((m) => m[0]), [...RUN_HEADERS.slice(0, 5), "Suites", ...RUN_HEADERS.slice(5)]);
  const row = html.match(/<tr data-run="3">([\s\S]*?)<\/tr>/)[1];
  assert.match(row, /<td><code title="2{40}">su-2222222<\/code><span class="partial-mark"[^>]*>partial<\/span><span class="sub"><button type="button" class="link" aria-haspopup="dialog" data-open="short" data-area="suite" data-run="3">1 case short<\/button><\/span><\/td>/);
  assert.match(html.match(/<tr data-run="4">([\s\S]*?)<\/tr>/)[1], /<td><code title="2{40}">su-2222222<\/code><\/td>/, "none on a run whose suites are whole");
  const listed = app.detailHtml(data, { kind: "short", run: 3, area: "suite" });
  assert.match(listed, /<h3 id="detail-title">Suite cases short<\/h3>/);
  assert.match(listed, /<th scope="col">Suite<\/th>/);
  assert.deepEqual(shortRows(listed), [["Complete rate", "flow", "turns With the set", "2 of 10", "0", "2 of 2"]], "the short case alone");
});

test("a run that lost every suite result: each side of each suite case the other runs at its suites version have, counted short in the Suites column and listed, and no row of its own in the suite area", () => {
  const H = "a".repeat(40), U = "b".repeat(40);
  const data = loadData(pyDb(madeDb([run(1, "a", { hash: H }), run(2, "b", { hash: H }), ...[1, 2].map((id) => complete(id, "s", "one", 10, 9, 0)),
    complete(1, "duo", "turns", 10, 9, 0, "with"), complete(1, "duo", "turns", 10, 4, 0), "UPDATE complete_results SET suite = skill WHERE skill = 'duo';",
    `UPDATE benchmark_runs SET suites_hash = '${U}', suites_partial = (id = 2);`].join("\n"))));
  const html = renderPage(data);
  const row = html.match(/<tr data-run="2">([\s\S]*?)<\/tr>/)[1];
  assert.match(row, /<code title="b{40}">su-bbbbbbb<\/code><span class="partial-mark"[^>]*>partial<\/span><span class="sub"><button type="button" class="link" aria-haspopup="dialog" data-open="short" data-area="suite" data-run="2">2 cases short<\/button>/);
  assert.deepEqual(shortRows(app.detailHtml(data, { kind: "short", run: 2, area: "suite" })),
    [["Complete rate", "duo", "turns With the set", "not in this run"], ["Complete rate", "duo", "turns Without any skill", "not in this run"]]);
  assert.equal(shortCell(html, 2), "–", "no skill's case short");
  assert.deepEqual(rowsOf(cardOf(sectionOf(html, "suites"), "duo")).slice(1).map((r) => r.run), ["1"], "the card is of the runs with suite rows");
});

test("a click on a suite's row, its marks too, opens the dialog on the suite, whose cases and models are chosen as a skill's; its Cases short count opens its suite cases short", () => {
  inBrowser(loadData(pyDb(suiteDb())), (root, dialog) => {
    const area = root.querySelector("#suites");
    press(area.querySelector('[data-figure="complete"][data-skill="flow"]').querySelector(".ring"));
    assert.deepEqual([dialog().open, ...titleOf(dialog())], [true, "flow", "All cases"]);
    press(dialog().querySelector('[data-case="turns"]').querySelector(".dot"));
    assert.deepEqual(titleOf(dialog()), ["flow", "turns"]);
    const menu = dialog().querySelector("#detail-model");
    menu.value = "4";
    menu.send("change");
    assert.deepEqual(titleOf(dialog()), ["flow", "turns"]);
    assert.match(dialog().textContent, /Run #4 ·/);
    dialog().close();
    root.querySelector('[data-open="short"][data-area="suite"]').send("click");
    assert.deepEqual([dialog().open, dialog().querySelector("#detail-title").textContent], [true, "Suite cases short"]);
  });
});

test("with no suite row the suite area is hidden and the page as it was: the same as a database without the suite columns", () => {
  const file = suiteDb({ suiteRows: false });
  const html = pageOf(file);
  assert.ok(!html.includes('id="suites"') && !html.includes('id="suite-'));
  const before = path.join(TMP, `nosuite${++made}.db`);
  execFileSync("python3", ["-c", `import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst); src.close()
for t, c in [("benchmark_runs", "suites_hash"), ("benchmark_runs", "suites_partial"), ("complete_results", "suite")]:
    dst.execute(f"ALTER TABLE {t} DROP COLUMN {c}")
dst.commit(); dst.close()`, file, before]);
  assert.equal(html, pageOf(before));
  assert.deepEqual(runHeaders(html).map((m) => m[0]), RUN_HEADERS, "no Suites column");
});

test("the suite area: a card per suite with the set and without any skill, its dialog with the cases, the controls and the rates by suites version, and its menu of the pairs with suite rows, in both languages", () => {
  const data = loadData(pyDb(suiteDb()));
  for (const lang of ["en", "zh-TW"]) {
    app.setLang(lang);
    try {
      const L = lang === "en"
        ? { title: "Suites: with and without the whole set", set: "Set", none: "No skill", all: "All cases", controls: "- Controls", picker: "Suites version", by: "By suites version", gap: (n) => `▲ ${n} pp`,
          alarms: (n, of) => `${n} of ${of} false alarms`, tip: "flow, a\nNo skill 40% (4 of 10), set 100% (2 of 2)\nRun #3, 0 errored" }
        : { title: "Suites：載入整組與不載入 skill", set: "整組", none: "無 skill", all: "所有 case", controls: "- 對照組", picker: "Suites 版本", by: "各 suites 版本", gap: (n) => `▲ ${n} 百分點`,
          alarms: (n, of) => `${of} 次中誤報 ${n} 次`, tip: "flow, a\n無 skill 40%（10 次中 4 次），整組 100%（2 次中 2 次）\nRun #3，出錯 0 次" };
      const html = renderPage(data);
      const area = sectionOf(html, "suites");
      const at = ["follow", "suites", "runs"].map((id) => html.indexOf(`<section id="${id}">`));
      assert.ok(at[0] < at[1] && at[1] < at[2], "after the skill report, before the runs");
      assert.ok(area.includes(`<h2>${L.title}</h2>`));
      assert.deepEqual(cardsOf(area).map((c) => [c.skill, c.id]), [["flow", "suite-flow"], ["pair", "suite-pair"]]);
      assert.deepEqual([...area.match(/<div class="keys">([\s\S]*?)<\/div>/)[1].matchAll(/<\/span><\/span>([^<]+)<\/span>/g)].map((m) => m[1]).slice(0, 2), [L.none, L.set], "the key names both marks");
      assert.doesNotMatch(area, /data-open="follow"/, "no follow rate");
      // Its menu: the pairs with suite rows, newest first, not S3's.
      assert.deepEqual(optionsOf(area, "suite-version"), [`sk-${SH}/su-${S2}`, `sk-${SH}/su-${S1}`]);
      assert.match(area, new RegExp(`<label>${L.picker} <select id="suite-version">`));
      assert.ok(area.includes("sk-ddddddd · su-2222222 · 2026-12-04"));
      // The cards at the newest pair: runs 3 and 4, the control left out.
      const flow = rowsOf(cardOf(area, "flow"));
      assert.ok(textOf(flow[0].body).endsWith(`${L.none} ${L.set} ${lang === "en" ? "Gap" : "差距"}`));
      assert.deepEqual(flow.slice(1).map((r) => [r.run, ...sidesOf(r)]), [["3", `100% ${L.gap(60)}`, "40%"], ["4", `80% ${L.gap(30)}`, "50%"]]);
      assert.equal(flow[1].tip, L.tip);
      assert.match(flow[1].body, /<button type="button" aria-haspopup="dialog" data-open="complete" data-area="suite" data-skill="flow" data-run="3">/);
      // The dialog it opens: All cases, then the case, then the control, kept out of the gap.
      const three = dialog(data, "complete", 3, "flow", "", "suite");
      assert.ok(three.includes('<h3 id="detail-title">flow</h3>'));
      const names = caseNames(three);
      assert.deepEqual([names[0], names[1], names[2].slice(0, L.controls.length), names[3]], [L.all, "turns", L.controls, "ctl"]);
      assert.deepEqual(sidesOf(caseIn(three, "")), [`100% ${L.gap(60)}`, "40%"]);
      assert.deepEqual(sidesOf(caseIn(three, "ctl")), [`90% ${L.alarms(1, 10)}`, "100%"]);
      assert.deepEqual([...three.matchAll(/<th scope="col">([^<]*)<\/th>/g)].map((m) => m[1]), [L.none, L.set]);
      assert.ok(oneOf(three).includes(`<h4>${L.by}</h4>`));
      assert.deepEqual(rowsOf(oneOf(three)).slice(1).map((r) => [r.name.split(" 1")[0].split(" Dec")[0], r.partial, r.now, ...sidesOf(r)]),
        [["sk-ddddddd · su-2222222", true, true, `100% ${L.gap(60)}`, "40%"], ["sk-ddddddd · su-1111111", false, false, `60% ${L.gap(10)}`, "50%"]]);
      assert.equal(rowsOf(oneOf(dialog(data, "complete", 3, "flow", "turns", "suite"))).slice(1).length, 2, "the case in both models");
      // Another pair chosen: the older one, runs 1 and 2.
      const older = sectionOf(renderPage(data, undefined, `sk-${SH}/su-${S1}`), "suites");
      assert.deepEqual(rowsOf(cardOf(older, "pair")).slice(1).map((r) => [r.run, r.partial, ...sidesOf(r)]), [["1", false, `70% ${L.gap(10)}`, "60%"], ["2", false, `70% ${L.gap(10)}`, "60%"]]);
      if (lang === "zh-TW") {
        const words = wordsOf(area + three, { ...data, complete: [...data.complete, ...data.suites] });
        for (const w of ENGLISH) assert.ok(!words.includes(w), `"${w}" left in English`);
      }
    } finally { app.setLang("en"); }
  }
});

fs.rmSync(TMP, { recursive: true, force: true });
console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
