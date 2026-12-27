// Offline tests of the dashboard, run by hand or by bench.test.sh: node site/app.test.js
// The page is built as an HTML string from the database, so these read what it
// shows, its figures and the points its charts are drawn from, and compare them
// with SQL queries: on the legacy copy of bench.db and of copies of it with a
// model benchmarked again, and on made-up databases with bench.py's own schema.
// Python's sqlite3 stands in for sql.js, behind the same exec, so nothing is
// fetched.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const app = require("./app.js");
const { statusText, countRuns, loadData, renderPage, skillCard, latestRuns, compareBlocks, esc } = app;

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

const pageOf = (file) => renderPage(loadData(pyDb(file)));
const cardSkills = (html) => [...html.matchAll(/<a class="card" href="([^"]+)" data-skill="([^"]+)"/g)].map((m) => ({ skill: m[2], href: m[1] }));

// The figure cells of a page: { figure, run, skill, case, side, grader, partial, colspan, text }.
function cells(html) {
  const out = [];
  const re = /<td class="fig[^"]*"((?: [a-z-]+="[^"]*")+)>([\s\S]*?)<\/td>/g;
  for (let m; (m = re.exec(html));) {
    const a = {};
    for (const [, k, v] of m[1].matchAll(/ data-([a-z]+)="([^"]*)"/g)) a[k] = v;
    const span = m[1].match(/ colspan="(\d+)"/);
    if (span) a.colspan = span[1];
    out.push({ ...a, text: textOf(m[2]) });
  }
  return out;
}
const textOf = (html) => html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim();
// The cells of each list by run, built once: the legacy tests look up a cell
// for each of thousands of rows, on each database they run on.
const byRun = new WeakMap();
const cellOf = (cs, o) => {
  if (!byRun.has(cs)) {
    const m = new Map();
    for (const c of cs) {
      if (!m.has(c.run)) m.set(c.run, []);
      m.get(c.run).push(c);
    }
    byRun.set(cs, m);
  }
  const pool = "run" in o ? byRun.get(cs).get(String(o.run)) || [] : cs;
  const hit = pool.filter((c) => Object.entries(o).every(([k, v]) => c[k] === String(v)));
  assert.equal(hit.length, 1, `one cell for ${JSON.stringify(o)}, found ${hit.length}`);
  return hit[0];
};
const pct = (n, d) => (d > 0 ? `${Math.round((n / d) * 100)}%` : "–");
// A gap as the page writes it: ▲ or ▼ and its points, = when they round to 0.
const gapPp = (v) => { const n = Math.round(v * 100); return n > 0 ? `▲ ${n} pp` : n < 0 ? `▼ ${-n} pp` : "="; };
// A run's two complete rate cells in a row, Skill then No skill, as text.
const sidesOf = (cs, o) => ["with", "without"].map((side) => cellOf(cs, { figure: "complete", ...o, side }).text);
// The complete rate section of a page, and the place of one skill in it.
const sectionOf = (html, kind) => html.match(new RegExp(`<section id="${kind}">[\\s\\S]*?</section>`))[0];
const placeOf = (html, kind, skill) => {
  const places = sectionOf(html, kind).split('<div class="skill-block" ').slice(1);
  const hit = places.filter((x) => x.startsWith(`data-skill="${skill}"`));
  assert.equal(hit.length, 1, `${kind}: one place for ${skill}`);
  return hit[0];
};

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
// commit and their cells, and its runs. RUNS is every run, as the status line
// counts them and the runs table lists them at their commit; SHOWN the ids of
// the runs the rate sections, a case's detail, the skill cards and the Partial
// report show: at each commit, each model's latest run there, picked as
// latestRuns picks it, its highest id not partial, else its highest id.
function legacy(src, label) {
  const COMMITTED = legacyCopy(src);
  const committed = loadData(pyDb(COMMITTED));
  // The page opens at the newest commit; each run shows at its own. The cells
  // and detail rows are read from the page at every commit.
  const page = renderPage(committed);
  const SHAS = query(COMMITTED, "SELECT commit_sha FROM benchmark_runs GROUP BY commit_sha ORDER BY min(id)").map((r) => r[0]);
  const pages = SHAS.map((sha) => renderPage(committed, sha));
  const all = pages.join("\n");
  const cs = cells(all);
  const pageAt = (id) => pages[SHAS.indexOf(query(COMMITTED, `SELECT commit_sha FROM benchmark_runs WHERE id = ${id}`)[0][0])];
  const RUNS = new Map(query(COMMITTED, "SELECT id, vendor, model, partial, commit_sha FROM benchmark_runs")
    .map(([id, vendor, model, partial, sha]) => [String(id), { vendor, model, partial, commit: sha }]));
  const SHOWN = new Set(query(COMMITTED, `SELECT COALESCE(max(CASE WHEN partial = 0 THEN id END), max(id)) FROM benchmark_runs
    GROUP BY commit_sha, vendor, model`).map((r) => r[0]));
  const mark = (id) => (RUNS.get(String(id)).partial ? " partial" : "");
  const detail = (kind, id, skill, c) => `detail-${kind}-${RUNS.get(String(id)).commit}-${skill}-${c}`;
  const labels = () => [...new Set([...RUNS.values()].map((r) => `${r.model} (${VENDOR[r.vendor]})`))];
  // complete_results, and what a complete rate cell shows from it: a run's
  // case, or its skill with c "", each side's rate, and under the Skill side's
  // the gap, the mean over the shared cases, those with a run that didn't error
  // on both sides.
  const COMPLETE = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors FROM complete_results")
    .map(([id, skill, c, arm, runs, reached, errors]) => ({ id, skill, c, arm, runs, reached, errors }));
  const completeRows = (id, skill, c) => COMPLETE.filter((r) => r.id === Number(id) && r.skill === skill && (!c || r.c === c));
  const completeText = (id, skill, c) => sidesText(completeRows(id, skill, c));
  // A detail row's cell for a run, and for the complete rate a side: its text,
  // tags and the partial mark left out. The rows are read once, by id.
  const statRows = new Map([...all.matchAll(/<tr class="detail stat-row[^"]*" id="([^"]+)" hidden>([\s\S]*?)<\/tr>/g)].reverse().map((m) => [m[1], m[2]]));
  function statCell(rid, run, side = null) {
    const row = statRows.get(rid);
    assert.ok(row, rid);
    const cell = row.match(new RegExp(`<td class="stat[^"]*" data-run="${run}"${side ? ` data-side="${side}"` : ""}>([\\s\\S]*?)</td>`));
    assert.ok(cell, `${rid}, run ${run}${side ? `, ${side}` : ""}`);
    return cell[1].replace(/<span class="partial-mark"[^>]*>partial<\/span>/g, "").replace(/<br>/g, " | ").replace(/<span class="sub">/g, " ").replace(/<[^>]*>/g, "");
  }
  // The committed page at 4898a79, and at 04ac86b.
  const AT = SHAS.find((x) => x.startsWith("4898a79"));
  const BEFORE = SHAS.find((x) => x.startsWith("04ac86b"));
  return { label, SOURCE: src, COMMITTED, committed, page, SHAS, pages, all, cs, pageAt, RUNS, SHOWN, mark, detail, labels, completeRows, completeText, statCell, AT, BEFORE };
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
  if (!measured) return "not measured";
  const value = diffs.length ? gapPp(diffs.reduce((a, b) => a + b, 0) / diffs.length) : "–";
  return `${value}${rs.some((r) => r.errors > 0) ? " errors" : ""}`;
}
// [Skill, No skill] of a run's complete_results rows: each side's rate, the
// gap under the Skill side's, and no partial mark: the column header carries it.
function sidesText(rs) {
  const rate = (arm) => {
    const m = rs.filter((r) => r.arm === arm);
    return m.length ? pct(sum(m, "reached"), sum(m, "runs") - sum(m, "errors")) : "not measured";
  };
  return [`${rate("with")} ${gapOf(rs)}`, rate("without")];
}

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
  const at = (id) => page.indexOf(`<section id="${id}">`);
  assert.ok(at("skills") >= 0 && at("skills") < at("complete") && at("complete") < at("follow") && at("follow") < at("runs"));
}, LEGACY);
// A run's column header in a rate section: its model, and the vendor under it
// with the partial badge beside it; then the band's id and CLI version.
const cliOf = (cli, vendor) => cli.replace(` (${VENDOR[vendor]})`, "");
const reEsc = (x) => String(x).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
// The runs table's headers, each [its text, its data-fields], and the list they are.
const runHeaders = (html) => [...html.match(/<table class="runs"><thead>([\s\S]*?)<\/thead>/)[1]
  .matchAll(/<th scope="col" data-fields="([^"]*)">([^<]*)<\/th>/g)].map((m) => [m[2], m[1]]);
const RUN_HEADERS = ["#", "Started", "Model", "Source commit", "CLI", "Judge", "Runs per case", "Input", "Output", "Time"];
function headOf(html, kind, id, { model, vendor, cli, partial }) {
  const span = kind === "complete" ? ' colspan="2"' : "";
  const thead = (html.includes("<section") ? sectionOf(html, kind) : html).match(/<thead>[\s\S]*?<\/thead>/g).join("");
  assert.match(thead, new RegExp(`<th scope="colgroup"${span} class="run" data-run="${id}"${partial ? ' data-partial="1"' : ""}><span class="model">${reEsc(model)}</span>` +
    `<span class="vendor">${VENDOR[vendor]}${partial ? '<span class="partial-mark"[^>]*>partial</span>' : ""}</span></th>`), `${kind}: run ${id}'s model and vendor`);
  assert.match(thead, new RegExp(`<th scope="colgroup"${span} class="run-id" data-run="${id}">#${id} · ${reEsc(cliOf(cli, vendor))}</th>`), `${kind}: run ${id}'s id and CLI version`);
  return thead;
}
test("each run the page shows is headed in both rate sections with its model, its vendor and the partial badge beside it, then its id and CLI version, and no date; every column is in the runs table", ({ SOURCE, COMMITTED, page, pageAt, SHOWN }) => {
  for (const [id, vendor, model, cli, sha, partial] of query(COMMITTED, "SELECT id, vendor, model, cli_version, commit_sha, partial FROM benchmark_runs")) {
    // A run hidden behind its model's later run at its commit has no header there.
    for (const kind of SHOWN.has(id) ? ["complete", "follow"] : []) {
      const thead = headOf(pageAt(id), kind, id, { model, vendor, cli, partial });
      assert.doesNotMatch(thead, /\d{4}-\d\d-\d\d/, `${kind}: no date in the header`);
      assert.doesNotMatch(thead, /\(Claude Code\)/, `${kind}: the CLI version without its vendor`);
    }
    assert.match(page, new RegExp(`<option value="${sha}"`));
  }
  // On the legacy copy and on the database it copies, its concurrency column among them.
  for (const [file, html] of [[COMMITTED, page], [SOURCE, renderPage(loadData(pyDb(SOURCE)))]]) {
    const cols = query(file, "SELECT name FROM pragma_table_info('benchmark_runs')").map((r) => r[0]);
    const shown = runHeaders(html);
    assert.deepEqual(shown.map((m) => m[0]), RUN_HEADERS);
    // With no suite row, the suites hash and flag aren't shown: the table is as it was before suites.
    assert.deepEqual(shown.flatMap((m) => m[1].split(" ")).sort(), cols.filter((c) => !["skills_hash", "suites_hash", "suites_partial"].includes(c)).sort(),
      "every column of benchmark_runs, each once, but the skills hash, the section's title, and, with no suite row, the suites hash and flag");
  }
  assert.ok(query(SOURCE, "SELECT name FROM pragma_table_info('benchmark_runs')").some((r) => r[0] === "concurrency"));
}, LEGACY);
test("the runs table's Time cell: a run's concurrency on a second line beneath its duration, in English and Traditional Chinese, and none for a run that has none; the header as it was", () => {
  const file = madeDb([run(1, "a"), run(2, "b", { concurrency: 4 }), run(3, "c", { concurrency: 1 })].join("\n"));
  const timeOf = (html, id) => [...html.match(new RegExp(`<tr data-run="${id}"[^>]*>([\\s\\S]*?)</tr>`))[1].matchAll(/<td>([\s\S]*?)<\/td>/g)].pop()[1];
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
    assert.deepEqual(runHeaders(zh).map((m) => m[0]), runHeaders(en).map((m) => (m[0] === "Time" ? "時間" : null)).map((h, i) => h ?? runHeaders(zh)[i][0]));
    assert.deepEqual(runHeaders(zh).map((m) => m[1]), runHeaders(en).map((m) => m[1]), "the same columns");
  } finally { app.setLang("en"); }
});
test("the runs table writes each run as the rest of the page does: its time to the minute, tokens and time read, its source commit linked in the row", () => {
  const file = madeDb([run(1, "a", { partial: 1, commit: "f".repeat(40) })].join("\n"));
  const html = pageOf(file);
  assert.match(html, /<section id="runs"><h2>Benchmark runs @ <code[^>]*>Legacy commit fffffff<\/code><\/h2>/);
  const row = html.match(/<tr data-run="1" class="partial">([\s\S]*?)<\/tr>/)[1];
  const tds = [...row.matchAll(/<td>([\s\S]*?)<\/td>/g)].map((m) => m[1]);
  assert.deepEqual(tds, [
    "1",
    "2026-12-01 00:00 UTC",
    '<div class="run-model"><div>a<span class="sub">Claude Code</span></div><span class="partial-mark" title="A partial benchmark run: a run errored, or a case is short of its runs">partial</span></div>',
    `<a href="https://github.com/jackey8616/skills/commit/${"f".repeat(40)}" title="${"f".repeat(40)}">fffffff</a>`,
    "2.1.314 (Claude Code)",
    'judge<span class="sub">through claude plugin eval</span>',
    '10 complete<span class="sub">3 follow</span>',
    '100 tokens<span class="sub">50 tokens cached</span>',
    "10 tokens",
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
test("each case with an outcome check: a Skill and a No skill cell per run the page shows, each side's rate, the gap under the Skill side's, a past run's Skill side and gap not measured", ({ COMMITTED, cs, completeText, SHOWN }) => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name FROM complete_results GROUP BY 1, 2, 3").filter(([id]) => SHOWN.has(id));
  assert.ok(rs.length);
  for (const [id, skill, c] of rs) {
    assert.deepEqual(sidesOf(cs, { run: id, skill, case: c }), completeText(id, skill, c), `run ${id} ${skill} ${c}`);
  }
  assert.deepEqual(sidesOf(cs, { run: 2, skill: "review-loop", case: "i18n-check-gets-fixed" }), ["not measured not measured", "100%"]);
  assert.ok(!cs.some((c) => c.figure === "complete" && (c.partial || /partial/.test(c.text))), "no partial mark in a complete rate cell");
}, LEGACY);
test("each skill's All cases row pools each side over its cases, sum(reached) / sum(runs - errors), and its gap is the shared cases' mean; every figure its runs share in the summary line", ({ COMMITTED, SHAS, pages, cs, completeText, SHOWN }) => {
  for (const [id, skill] of query(COMMITTED, "SELECT benchmark_run_id, skill FROM complete_results GROUP BY 1, 2").filter(([id]) => SHOWN.has(id))) {
    assert.deepEqual(sidesOf(cs, { run: id, skill, case: "" }), completeText(id, skill, ""), `run ${id} ${skill}`);
  }
  const ofShown = `c.benchmark_run_id IN (${[...SHOWN].join(", ")})`;
  for (const sha of SHAS) {
    const html = pages[SHAS.indexOf(sha)];
    for (const [skill, n] of query(COMMITTED, `SELECT skill, count(DISTINCT case_name) FROM complete_results c JOIN benchmark_runs r ON r.id = c.benchmark_run_id WHERE r.commit_sha = '${sha}' AND ${ofShown} GROUP BY 1`)) {
      // Every committed run shown at a commit has the same runs, cases and errors.
      const per = query(COMMITTED, `SELECT c.benchmark_run_id, sum(CASE WHEN arm = 'with' THEN runs END), sum(CASE WHEN arm = 'without' THEN runs END), sum(errors) FROM complete_results c
        JOIN benchmark_runs r ON r.id = c.benchmark_run_id WHERE r.commit_sha = '${sha}' AND c.skill = '${skill}' AND ${ofShown} GROUP BY 1`);
      const [, w, wo, e] = per[0];
      assert.ok(per.every((x) => x[1] === w && x[2] === wo && x[3] === e), `${skill} at ${sha.slice(0, 7)}: its runs share each figure`);
      const line = placeOf(html, "complete", skill).match(/<p class="summary">([^<]*)<\/p>/)[1];
      const runs = w == null ? `${wo} runs without skill` : `${w} runs with skill, ${wo} without`;
      assert.equal(line, `Per model · ${w == null ? "" : `${n}/${n} comparable cases · `}${runs} · ${e} errors`, `${skill} at ${sha.slice(0, 7)}`);
    }
  }
}, LEGACY);
test("each case shows its follow rate score and its runs passing every grader, as follow_results holds them", ({ COMMITTED, cs, mark, SHOWN }) => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, runs, passes, errors, score FROM follow_results").filter(([id]) => SHOWN.has(id));
  assert.ok(rs.length);
  for (const [id, skill, c, runs, passes, errors, score] of rs) {
    const cell = cellOf(cs, { figure: "follow", run: id, skill, case: c });
    assert.equal(cell.text, `${score == null ? "–" : `${Math.round(score * 100)}%`} score${mark(id)} ` +
      `${pct(passes, runs - errors)} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`);
  }
}, LEGACY);
test("each skill's follow rate: the mean of its cases' scores, and its passes pooled", ({ COMMITTED, cs, mark, SHOWN }) => {
  for (const [id, skill, runs, passes, errors, score] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, sum(runs), sum(passes), sum(errors), avg(score) FROM follow_results GROUP BY 1, 2").filter(([id]) => SHOWN.has(id))) {
    assert.equal(cellOf(cs, { figure: "follow", run: id, skill, case: "" }).text, `${score == null ? "–" : `${Math.round(score * 100)}%`} score${mark(id)} ` +
      `${pct(passes, runs - errors)} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`);
  }
}, LEGACY);
test("a case's detail lists each grader's passes of its runs, as graders holds them, in position order", ({ COMMITTED, page, all, cs, pageAt, SHOWN }) => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, grader, runs, passes FROM graders").filter(([id]) => SHOWN.has(id));
  assert.ok(rs.length);
  for (const [id, skill, c, g, runs, passes] of rs) {
    assert.equal(cellOf(cs, { figure: "grader", run: id, skill, case: c, grader: g }).text, `${passes}/${runs} passed`);
  }
  const [skill, c] = query(COMMITTED, "SELECT skill, case_name FROM graders GROUP BY 1, 2 HAVING count(DISTINCT grader) > 2 LIMIT 1")[0];
  const order = query(COMMITTED, `SELECT grader FROM graders WHERE skill = '${skill}' AND case_name = '${c}' GROUP BY grader ORDER BY min(position)`).map((r) => r[0]);
  const shown = uniqOrder(cs.filter((x) => x.figure === "grader" && x.skill === skill && x.case === c).map((x) => x.grader));
  assert.deepEqual(shown, order);
  const [desc] = query(COMMITTED, `SELECT description FROM graders WHERE skill = '${skill}' AND case_name = '${c}' AND grader = '${order[0]}' LIMIT 1`)[0];
  assert.ok(new RegExp(`data-grader="${order[0]}" data-type="[a-z_]+"[^>]*>Details</button><div class="desc" hidden>`).test(all) &&
    all.includes(`>Details</button><div class="desc" hidden>${esc(desc)}</div>`),
    "the grader's description is behind its Details button, hidden in the row");
  assert.doesNotMatch(page, /<p class="desc">/, "no description shown in a row");
  const [sha] = query(COMMITTED, `SELECT commit_sha FROM benchmark_runs ORDER BY id LIMIT 1`)[0];
  assert.ok(pageAt(1).includes(`data-commit="${sha.slice(0, 7)}" data-url="https://github.com/jackey8616/skills/blob/${sha}/skills/${skill}/tests/evals/${c}/graders/${order[0]}.md"`),
    "the Details button links the grader's file at the commit its description was read from");
  assert.ok(fs.existsSync(path.join(ROOT, "skills", skill, "tests", "evals", c, "graders", `${order[0]}.md`)), "that file is where the link says");
  assert.match(page, /<dialog id="grader-dialog" aria-labelledby="grader-dialog-title">/);
}, LEGACY);
function uniqOrder(xs) { return [...new Set(xs)]; }
test("a case's detail is rows of the same table under the case, hidden until its button opens them: its graders, then its tokens and time per run, cached and in all", ({ COMMITTED, page, pageAt, RUNS, detail }) => {
  const [skill, c] = query(COMMITTED, "SELECT skill, case_name FROM graders WHERE benchmark_run_id = 1 GROUP BY 1, 2 LIMIT 1")[0];
  const id = detail("follow", 1, skill, c);
  const n = query(COMMITTED, `SELECT count(DISTINCT grader) FROM graders WHERE skill = '${skill}' AND case_name = '${c}'`)[0][0];
  const ids = [...Array(n).keys()].map((i) => `${id}-${i}`).concat(`${id}-per-run`, `${id}-cache`, `${id}-cost`).join(" ");
  const one = pageAt(1);
  const at = one.indexOf(`<button type="button" class="case-toggle" aria-expanded="false" aria-controls="${ids}">${c}</button></th>`);
  assert.ok(at > 0, "the case's button names each detail row");
  const after = one.slice(at).split('<tr class="case">')[0];
  const rows = [...after.matchAll(/<tr class="detail([^"]*)" id="([^"]+)" hidden>/g)].map((m) => [m[1], m[2]]);
  assert.deepEqual(rows.map((r) => r[1]), ids.split(" "), "the rows follow the case, graders first and the cost last");
  assert.ok(rows.slice(0, n).every((r) => r[0] === " grader-row"));
  assert.deepEqual(rows.slice(n).map((r) => r[0]), [" stat-row", " stat-row", " stat-row cost-row"]);
  const runsShown = [...RUNS.values()].filter((r) => r.commit === RUNS.get("1").commit).length;
  for (const [, rid] of rows) {
    const row = after.match(new RegExp(`id="${rid}" hidden>([\\s\\S]*?)</tr>`))[1];
    assert.equal((row.match(/<td /g) || []).length, runsShown, `${rid}: a cell under each run's column`);
  }
  assert.doesNotMatch(sectionOf(page, "follow"), /<details>|<summary>|<table class="graders"/, "no table inside the table, so no header of its own");
}, LEGACY);
test("on the legacy copy of bench.db, every id on the page is its own, and every id a case's button names is a row, at every commit", ({ pages }) => {
  for (const one of pages) {
    const ids = [...one.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
    assert.deepEqual(ids.filter((x, i) => ids.indexOf(x) !== i), [], "no id twice");
    for (const [, list] of one.matchAll(/aria-controls="([^"]+)"/g)) {
      for (const x of list.split(" ")) assert.ok(ids.includes(x), x);
    }
  }
}, LEGACY);
test("the follow rate's token counts: as counted under a thousand, in Ktokens from a thousand, in Mtokens from a million, never 1000.0 Ktokens", () => {
  const { tokens } = app;
  assert.equal(tokens(null), "–");
  assert.equal(tokens(0), "0 tokens");
  assert.equal(tokens(999), "999 tokens");
  assert.equal(tokens(1000), "1.0 Ktokens");
  assert.equal(tokens(6350), "6.3 Ktokens");
  assert.equal(tokens(410114), "410.1 Ktokens");
  assert.equal(tokens(999949), "999.9 Ktokens");
  assert.equal(tokens(999950), "1.00 Mtokens");
  assert.equal(tokens(1234567), "1.23 Mtokens");
});
test("the complete rate's token counts per run: as counted under a thousand, then k, then M where the follow rate's switch to Mtokens", () => {
  const { tokensShort } = app;
  assert.equal(tokensShort(null), "–");
  assert.equal(tokensShort(879), "879");
  assert.equal(tokensShort(999), "999");
  assert.equal(tokensShort(1000), "1.0k");
  assert.equal(tokensShort(312300), "312.3k");
  assert.equal(tokensShort(999949), "999.9k");
  assert.equal(tokensShort(999950), "1.00M");
  assert.equal(tokensShort(1234567), "1.23M");
});
const t = (v) => (v == null || Number.isNaN(v) ? "–" : v >= 999950 ? `${(v / 1e6).toFixed(2)} Mtokens` : v >= 1000 ? `${(v / 1e3).toFixed(1)} Ktokens` : `${v} tokens`);
const k = (v) => (v == null || Number.isNaN(v) ? "–" : v >= 999950 ? `${(v / 1e6).toFixed(2)}M` : v >= 1000 ? `${(v / 1e3).toFixed(1)}k` : `${v}`);
const dur = (sec) => (sec < 120 ? `${Math.round(sec)} s` : `${Math.floor(sec / 60)} min ${Math.round(sec % 60)} s`);
const COMPLETE_DETAIL = ["outcome", "runs", "reached", "missed", "errored", "resources", "time", "input", "output", "cache"];
test("a follow rate case's detail: its tokens and time per run, its share of input cached, and in all, as each case's row holds them", ({ COMMITTED, pages, all, detail, statCell, SHOWN }) => {
  for (const [id, skill, c, runs, input, cached, out, secs, usage, timed] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, case_name, runs, input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs FROM follow_results").filter(([id]) => SHOWN.has(id))) {
    const base = detail("follow", id, skill, c);
    const from = usage !== runs || timed !== runs ? ` | tokens over ${usage} runs, time over ${timed}` : "";
    const per = (v) => (v == null || !usage ? null : Math.round(v / usage));
    assert.equal(statCell(`${base}-per-run`, id), `In ${t(per(input))} · Out ${t(per(out))} · ${dur(secs / timed)}${from}`);
    assert.equal(statCell(`${base}-cache`, id), input && cached != null ? `${Math.round((cached / input) * 100)}% of input tokens` : "–");
    assert.equal(statCell(`${base}-cost`, id), `In ${t(input)} (${t(cached)} cached) · Out ${t(out)} | ${dur(secs)} over ${runs} runs`);
  }
  const follow = pages.map((x) => sectionOf(x, "follow")).join("");
  assert.match(follow, /In \d\.\d\d Mtokens \(/, "some case past a million, in Mtokens");
  assert.match(follow, /In \d{3}\.\d Ktokens \(/, "some case under a million, in Ktokens");
  assert.doesNotMatch(all, /\d,\d{3} tokens/, "no count past a thousand written out");
}, LEGACY);
test("a complete rate case's detail: outcome counts, then resources per run, a figure per side under the two columns of each run the page shows, as complete_results holds them", ({ COMMITTED, page, pages, all, detail, completeRows, statCell, SHOWN }) => {
  for (const [id, skill, c, arm, runs, reached, errors, input, cached, out, secs, usage, timed] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors, input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs FROM complete_results").filter(([id]) => SHOWN.has(id))) {
    const base = detail("complete", id, skill, c);
    const cell = (row) => statCell(`${base}-${row}`, id, arm);
    assert.equal(cell("runs"), String(runs));
    assert.equal(cell("reached"), String(reached));
    assert.equal(cell("missed"), String(runs - reached - errors));
    assert.equal(cell("errored"), String(errors));
    const over = (n) => (n > 0 && n !== runs ? ` over ${n} of ${runs} runs` : "");
    const per = (v) => (v == null || !usage ? null : Math.round(v / usage));
    assert.equal(cell("time"), `${dur(secs / timed)}${over(timed)}`);
    assert.equal(cell("input"), `${k(per(input))}${over(usage)}`);
    assert.equal(cell("output"), `${k(per(out))}${over(usage)}`);
    assert.equal(cell("cache"), input && cached != null ? `${Math.round((cached / input) * 100)}%` : "–");
    if (arm === "without" && !completeRows(id, skill, c).some((r) => r.arm === "with")) {
      for (const row of COMPLETE_DETAIL.filter((x) => x !== "outcome" && x !== "resources")) assert.equal(statCell(`${base}-${row}`, id, "with"), "not measured");
    }
    const ids = all.match(new RegExp(`aria-controls="([^"]*)">${c}</button>`, "g"));
    assert.ok(ids.some((m) => m.includes(`"${COMPLETE_DETAIL.map((x) => `${base}-${x}`).join(" ")}"`)), `${base}: the rows in order`);
  }
  const complete = pages.map((x) => sectionOf(x, "complete")).join("");
  assert.match(complete, /<tr class="detail group-row" id="[^"]*-outcome" hidden><th colspan="11">Outcome counts<\/th><\/tr>/, "the groups' headings span the row");
  assert.match(complete, /<tr class="detail group-row" id="[^"]*-resources" hidden><th colspan="11">Resources per run<\/th><\/tr>/);
  for (const label of ["Runs", "Reached", "Missed", "Errored", "Time per run", "Input tokens", "Output tokens", "Cached input · % of input"]) {
    assert.ok(complete.includes(`hidden><th scope="row">${label}</th>`), label);
  }
  assert.match(complete, /<td class="stat" data-run="\d+" data-side="with">\d{3}\.\dk<\/td>/, "a count under a million, in k");
  assert.doesNotMatch(complete, /\d,\d{3}</, "no count past a thousand written out");
  assert.doesNotMatch(sectionOf(page, "follow"), /group-row|Outcome counts/, "the follow rate has no outcome counts");
}, LEGACY);
test("the skill cards: cold-read has the follow rate alone, test-first-code-review both, a line per model, a point per run the page shows", ({ COMMITTED, committed, page, RUNS, SHOWN, labels }) => {
  // A model's runs the page shows, a point each: its latest at each commit.
  const runsOf = (label) => [...RUNS.entries()].filter(([id, r]) => SHOWN.has(Number(id)) && `${r.model} (${VENDOR[r.vendor]})` === label).map(([id]) => Number(id));
  const withRuns = query(COMMITTED, "SELECT DISTINCT benchmark_run_id FROM complete_results WHERE arm = 'with' ORDER BY 1").map((r) => r[0]).filter((id) => SHOWN.has(id));
  const cold = skillCard(committed, "cold-read");
  assert.equal(cold.complete, null);
  assert.deepEqual(cold.follow.series.map((s) => s.label), labels());
  for (const s of cold.follow.series) assert.deepEqual(s.points.map((p) => p.run), runsOf(s.label));
  const tfcr = skillCard(committed, "test-first-code-review");
  for (const chart of [tfcr.complete, tfcr.follow]) {
    assert.deepEqual(chart.series.map((s) => s.label), labels());
    for (const s of chart.series) assert.deepEqual(s.points.map((p) => p.run), runsOf(s.label));
  }
  assert.deepEqual(tfcr["complete-with"].series.flatMap((s) => s.points.map((p) => p.run)).sort((a, b) => a - b), withRuns,
    "a point with the skill for each run that measured that side");
  const [reached, scored] = query(COMMITTED, "SELECT sum(reached), sum(runs - errors) FROM complete_results WHERE benchmark_run_id = 2 AND skill = 'test-first-code-review'")[0];
  assert.equal(tfcr.complete.series[1].points[0].value, reached / scored);
  const [passes, fscored] = query(COMMITTED, "SELECT sum(passes), sum(runs - errors) FROM follow_results WHERE benchmark_run_id = 1 AND skill = 'test-first-code-review'")[0];
  assert.equal(tfcr.follow.series[0].points[0].value, passes / fscored);
  const card = page.match(/<a class="card" href="#complete-test-first-code-review"[\s\S]*?<\/a>/)[0];
  assert.equal((card.match(/<svg /g) || []).length, 1, "one chart holds both rates");
  assert.equal((card.match(/<path d="[^"]*" class="pt complete( partial)?"/g) || []).length, SHOWN.size, "a triangle per run shown for the complete rate");
  assert.equal((card.match(/class="pt complete-with( partial)?"/g) || []).length, withRuns.length, "a downward triangle per run that measured the skill's side");
  assert.equal((card.match(/<rect [^>]*class="pt follow/g) || []).length, SHOWN.size, "a square per run shown for the follow rate");
  assert.doesNotMatch(card, /<rect [^>]*class="pt complete"|<path d="[^"]*" class="pt follow"|<circle/);
  assert.doesNotMatch(card.replace(/<title>[\s\S]*?<\/title>|aria-label="[^"]*"|data-tip="[^"]*"/g, ""), /Complete rate|Follow rate/, "no rate named on the card itself");
  const [r2, s2, e2] = query(COMMITTED, "SELECT sum(reached), sum(runs - errors), sum(errors) FROM complete_results WHERE benchmark_run_id = 2 AND skill = 'test-first-code-review'")[0];
  assert.ok(card.includes(`class="pt complete" data-run="2" data-tip="Complete rate without the skill ${Math.round((r2 / s2) * 100)}%\nclaude-opus-5-5 (Claude Code), #2 @ Legacy commit 04ac86b\n${r2} reached / ${s2} runs scored · ${e2} errored\nLegacy commit ${RUNS.get("2").commit}"`),
    "a point's pop-up gives its rate and counts");
  const coldCard = page.match(/<a class="card" href="#follow-cold-read"[\s\S]*?<\/a>/)[0];
  assert.doesNotMatch(coldCard, /class="pt complete"/);
  assert.match(coldCard, /class="pt follow"/);
}, LEGACY);
test("the key above the cards names each model's colour, then each rate's shape, the complete rate first, without the skill then with it", ({ page }) => {
  const keys = page.match(/<section id="skills">[\s\S]*?<div class="cards">/)[0];
  assert.match(keys, /claude-sonnet-5-5 \(Claude Code\)[\s\S]*claude-opus-5-5 \(Claude Code\)/);
  const complete = keys.indexOf('data-rate="complete"');
  const withSkill = keys.indexOf('data-rate="complete-with"');
  const follow = keys.indexOf('data-rate="follow"');
  assert.ok(complete > 0 && complete < withSkill && withSkill < follow);
  assert.match(keys.slice(complete, withSkill), /<path d="M6\.0,1\.5[^"]*" class="pt"\/><\/svg> Complete rate without the skill<\/span>/,
    "an upward triangle for the complete rate without the skill");
  assert.match(keys.slice(withSkill, follow), /<path d="M6\.0,10\.5[^"]*" class="pt"\/><\/svg> Complete rate with the skill<\/span>/,
    "a downward triangle for it with the skill");
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  assert.match(css, /svg g\[data-rate="complete-with"\] \.line \{ stroke-dasharray: [^}]+\}/, "its line dashed");
  assert.match(keys.slice(follow), /<rect [^>]*class="pt"\/><\/svg> Follow rate<\/span>/, "a square for the follow rate");
}, LEGACY);
test("each rate section has a place per skill with a card, one shown at a time, the chosen card's, its heading over its table, and no filter text", ({ COMMITTED, committed, page, SHAS }) => {
  const skills = cardSkills(page).map((c) => c.skill);
  for (const kind of ["complete", "follow"]) {
    const section = sectionOf(page, kind);
    const places = [...section.matchAll(/<div class="skill-block" data-skill="([^"]+)"( hidden)?>/g)].map((m) => [m[1], !m[2]]);
    assert.deepEqual(places.map((x) => x[0]), skills, `${kind}: a place per card, in the cards' order`);
    assert.deepEqual(places.filter((x) => x[1]).map((x) => x[0]), [skills[0]], `${kind}: the first card's shown until one is chosen`);
    assert.doesNotMatch(section, /class="filter|show-all|Show all/, "no filter text, and no view of every skill at once");
    const table = kind === "complete" ? "complete_results" : "follow_results";
    const sha = SHAS[SHAS.length - 1];
    for (const [skill, n] of query(COMMITTED, `SELECT skill, count(DISTINCT case_name) FROM ${table} t JOIN benchmark_runs r ON r.id = t.benchmark_run_id WHERE r.commit_sha = '${sha}' GROUP BY skill`)) {
      const place = placeOf(page, kind, skill);
      assert.match(place, new RegExp(`^data-skill="${skill}"( hidden)?><div class="skill-head"><h3 id="${kind}-${skill}"><span class="name">${skill}</span>`), `${kind}: ${skill}'s heading first`);
      assert.equal((place.match(/<tbody data-skill="/g) || []).length, 1, `${kind}: ${skill}'s rows in a group of their own`);
      assert.equal((place.match(/<tr class="case">/g) || []).length, n, `${kind}: every case of ${skill} in its group`);
      assert.match(place, /<tbody data-skill="[^"]+"><tr class="skill"><th scope="row">All cases<\/th>/, `${kind}: All cases first`);
    }
  }
  const chosen = renderPage(committed, undefined, "test-first-code-review");
  for (const kind of ["complete", "follow"]) {
    assert.deepEqual([...sectionOf(chosen, kind).matchAll(/<div class="skill-block" data-skill="([^"]+)">/g)].map((m) => m[1]), ["test-first-code-review"],
      `${kind}: the skill chosen shown, every other hidden`);
  }
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  assert.match(css, /\.skill-block\[hidden\] \{ display: none; \}/);
  assert.doesNotMatch(fs.readFileSync(path.join(__dirname, "app.js"), "utf8"), /filter-text/, "the heading takes the filter text's place");
}, LEGACY);
// The skill the tests at 4898a79 and at 04ac86b show.
const TFCR = "test-first-code-review";
test("at 4898a79, the complete rate table's header names runs #4 to #8: each model, its vendor, its id and CLI version, the partial badge in #7's header and in no cell", ({ COMMITTED, committed, AT }) => {
  const html = renderPage(committed, AT, TFCR);
  const place = placeOf(html, "complete", TFCR);
  const ids = [...place.matchAll(/<th scope="colgroup" colspan="2" class="run" data-run="(\d+)"/g)].map((m) => Number(m[1]));
  assert.deepEqual(ids.sort(), [4, 5, 6, 7, 8]);
  for (const [id, vendor, model, cli, partial] of query(COMMITTED, "SELECT id, vendor, model, cli_version, partial FROM benchmark_runs WHERE id BETWEEN 4 AND 8")) {
    headOf(place, "complete", id, { model, vendor, cli, partial });
  }
  assert.ok(place.includes('class="run-id" data-run="4">#4 · 2.1.314</th>'));
  assert.ok(place.includes('class="run-id" data-run="7">#7 · codex-cli 0.166.0</th>'));
  assert.match(place, /<tr class="band"><th scope="row">Run ID · CLI version<\/th>/);
  assert.match(place, /<tr class="sides"><th scope="row">Complete rate<\/th>(<th scope="col" class="side" data-run="\d" data-side="with">Skill<\/th><th scope="col" class="side" data-run="\d" data-side="without">No skill<\/th>){5}<\/tr>/,
    "a Skill and a No skill column per run");
  const thead = place.match(/<thead>[\s\S]*?<\/thead>/)[0];
  assert.equal((thead.match(/partial-mark/g) || []).length, 1, "one partial badge in the header");
  assert.match(thead, /data-run="7" data-partial="1"><span class="model">gpt-6\.2-astra<\/span><span class="vendor">Codex<span class="partial-mark"/, "beside #7's vendor");
  assert.doesNotMatch(place.slice(place.indexOf("</thead>")), /partial/, "in no complete rate cell");
}, LEGACY);
test("at 4898a79, the complete rate cells: the Skill side's rate with the gap under it, the No skill side's rate", ({ committed, AT }) => {
  const c = cells(placeOf(renderPage(committed, AT, TFCR), "complete", TFCR));
  for (const [id, row, skill, gap, without] of [
    [4, "", "96%", "▲ 46 pp", "50%"],
    [4, "new-tests-never-run", "70%", "▲ 70 pp", "0%"],
    [4, "feature-with-tests-meets", "100%", "=", "100%"],
    [6, "old-test-rewritten-as-asked", "80%", "▼ 20 pp", "100%"],
  ]) {
    assert.deepEqual(sidesOf(c, { run: id, skill: TFCR, case: row }), [`${skill} ${gap}`, without], `#${id} ${row || "All cases"}`);
  }
  const html = renderPage(committed, AT, TFCR);
  assert.match(html, /data-run="4" data-skill="test-first-code-review" data-case="" data-side="with"><b class="rate">96%<\/b><span class="gap"><span class="gap-mark up"[^>]*>▲<\/span> 46 pp<\/span><\/td>/,
    "the Skill rate in bold, the gap under it, its ▲ marked up");
  assert.match(html, /data-run="6" data-skill="test-first-code-review" data-case="old-test-rewritten-as-asked" data-side="with"><b class="rate">80%<\/b><span class="gap"><span class="gap-mark down"[^>]*>▼<\/span> 20 pp<\/span>/);
  assert.match(html, /data-case="feature-with-tests-meets" data-side="with"><b class="rate">100%<\/b><span class="gap"><span class="gap-mark even"[^>]*>=<\/span><\/span>/, "= alone");
  assert.match(html, /data-run="4" data-skill="test-first-code-review" data-case="" data-side="without"><span class="rate">50%<\/span><\/td>/, "the No skill rate in regular weight");
  const css = fs.readFileSync(path.join(__dirname, "style.css"), "utf8");
  assert.match(css, /\.gap-mark\.up \{ color: var\(--gap-up\); \}/);
  assert.match(css, /\.gap-mark\.down \{ color: var\(--gap-down\); \}/);
  assert.equal((css.match(/--gap-up: #[0-9a-f]{6};/g) || []).length, 2, "a green for light and dark");
  assert.equal((css.match(/--gap-down: #[0-9a-f]{6};/g) || []).length, 2, "a red for light and dark");
}, LEGACY);
test("at 4898a79, the skill heading: the name in bold, the UTC day its runs started, and the summary line of the figures every model shares", ({ COMMITTED, committed, AT }) => {
  const place = placeOf(renderPage(committed, AT, TFCR), "complete", TFCR);
  assert.match(place, /^data-skill="test-first-code-review"><div class="skill-head"><h3 id="complete-test-first-code-review"><span class="name">test-first-code-review<\/span> <span class="date">December 7, 2026<\/span><\/h3>/);
  assert.deepEqual(query(COMMITTED, `SELECT DISTINCT substr(started_at, 1, 10) FROM benchmark_runs WHERE commit_sha = '${AT}'`), [["2026-12-07"]]);
  assert.match(place, /<p class="summary">Per model · 10\/10 comparable cases · 100 runs with skill, 100 without · 0 errors<\/p><\/div>/);
  const all = cells(place).filter((x) => x.case === "");
  assert.ok(all.length === 10 && all.every((x) => !/runs|errors|over/.test(x.text)), "no shared figure in the All cases row");
}, LEGACY);
test("at 4898a79, run #4's feature-with-tests-meets opens into its outcome counts and its resources per run, a figure per side", ({ committed, AT, detail }) => {
  const html = renderPage(committed, AT, TFCR);
  const base = detail("complete", 4, TFCR, "feature-with-tests-meets");
  const cell = (row, side) => {
    const r = html.match(new RegExp(`id="${base}-${row}" hidden><th scope="row">([^<]*)</th>([\\s\\S]*?)</tr>`));
    return [r[1], textOf(r[2].match(new RegExp(`<td class="stat" data-run="4" data-side="${side}">([\\s\\S]*?)</td>`))[1])];
  };
  for (const [row, label, skill, without] of [
    ["runs", "Runs", "10", "10"], ["reached", "Reached", "10", "10"], ["missed", "Missed", "0", "0"], ["errored", "Errored", "0", "0"],
    ["time", "Time per run", "47 s", "11 s"], ["input", "Input tokens", "312.3k", "64.1k"], ["output", "Output tokens", "8.7k", "1.4k"],
    ["cache", "Cached input · % of input", "92%", "86%"],
  ]) {
    assert.deepEqual([cell(row, "with"), cell(row, "without")], [[label, skill], [label, without]], row);
  }
}, LEGACY);
test("the complete rate section holds no In all row, no reached / runs text, no gap row, no pts and no Ktokens, at any commit", ({ pages }) => {
  for (const html of pages) {
    const section = sectionOf(html, "complete");
    assert.doesNotMatch(section, />In all</);
    assert.doesNotMatch(section, /reached \/ \d+ runs/);
    assert.doesNotMatch(section, /Gap, with minus without/);
    assert.doesNotMatch(section, /pts/);
    assert.doesNotMatch(section, /Ktokens|Mtokens/);
  }
}, LEGACY);
test("at 04ac86b, runs #1 to #3 show not measured in their Skill column, in the case rows and the detail rows, and for their gap", ({ committed, BEFORE }) => {
  const html = renderPage(committed, BEFORE, TFCR);
  const place = placeOf(html, "complete", TFCR);
  const c = cells(place);
  for (const id of [1, 2, 3]) {
    const mine = c.filter((x) => x.run === String(id) && x.side === "with");
    assert.equal(mine.length, 11, `run ${id}: All cases and ten cases`);
    for (const x of mine) assert.equal(x.text, "not measured not measured", `run ${id} ${x.case}: the rate and the gap`);
    assert.match(place, new RegExp(`data-run="${id}" data-skill="${TFCR}" data-case="" data-side="with"><span class="rate">not measured</span><span class="gap none">not measured</span></td>`));
    for (const [, row] of place.matchAll(/<tr class="detail stat-row[^"]*" id="[^"]*" hidden>([\s\S]*?)<\/tr>/g)) {
      assert.match(row, new RegExp(`<td class="stat none" data-run="${id}" data-side="with">not measured</td><td class="stat" data-run="${id}" data-side="without">`));
    }
  }
  assert.match(place, /<p class="summary">Per model · 100 runs without skill · 0 errors<\/p>/, "the line where no model has a with-skill side");
}, LEGACY);
test("at 4898a79, the follow rate section heads its runs as the complete rate does, its skill heading has the name and the day and no summary line, and its first row is All cases", ({ COMMITTED, committed, AT }) => {
  const html = renderPage(committed, AT, TFCR);
  const place = placeOf(html, "follow", TFCR);
  for (const [id, vendor, model, cli, partial] of query(COMMITTED, "SELECT id, vendor, model, cli_version, partial FROM benchmark_runs WHERE id BETWEEN 4 AND 8")) {
    headOf(place, "follow", id, { model, vendor, cli, partial });
  }
  assert.match(place, /<tr class="band"><th scope="row">Run ID · CLI version<\/th>/);
  assert.doesNotMatch(place, /<tr class="sides">|No skill/, "no sides");
  assert.match(place, /^data-skill="test-first-code-review"><div class="skill-head"><h3 id="follow-test-first-code-review"><span class="name">test-first-code-review<\/span> <span class="date">December 7, 2026<\/span><\/h3><\/div>/,
    "the name and the day, no summary line");
  assert.match(place, /<tbody data-skill="test-first-code-review"><tr class="skill"><th scope="row">All cases<\/th><td class="fig" data-figure="follow"/);
}, LEGACY);
test("with test-first-code-review chosen, its name is once above the complete rate table, in the heading the card links to; with cold-read chosen at 4898a79, its name and the note, no table", ({ committed, AT }) => {
  const html = renderPage(committed, AT, TFCR);
  const section = sectionOf(html, "complete");
  const shown = section.match(/<div class="skill-block" data-skill="test-first-code-review">([\s\S]*?)<table/)[1];
  assert.equal(textOf(shown).split("test-first-code-review").length - 1, 1, "the name once above the table");
  assert.match(shown, /<h3 id="complete-test-first-code-review">/);
  assert.match(html, /<a class="card" href="#complete-test-first-code-review" data-skill="test-first-code-review">/);
  const cold = renderPage(committed, AT, "cold-read");
  const place = placeOf(cold, "complete", "cold-read");
  assert.equal(place, `data-skill="cold-read"><div class="skill-head"><h3 id="complete-cold-read"><span class="name">cold-read</span> <span class="date">December 7, 2026</span></h3></div>` +
    `<p class="note">${app.notShownText("complete")}</p></div>`);
  assert.equal(app.notShownText("complete"), "Not applicable: none of this skill's cases has an outcome check.");
  assert.match(cold, /<a class="card" href="#follow-cold-read" data-skill="cold-read">/);
  assert.match(placeOf(cold, "follow", "cold-read"), /<table class="rates follow">/);
}, LEGACY);
test("a skill with no outcome check: no rows in the complete rate section, at any commit", ({ COMMITTED, committed, SHAS }) => {
  const none = query(COMMITTED, "SELECT DISTINCT skill FROM follow_results WHERE skill NOT IN (SELECT skill FROM complete_results)").map((r) => r[0]);
  assert.ok(none.includes("cold-read"));
  for (const sha of SHAS) {
    const skills = query(COMMITTED, `SELECT DISTINCT f.skill FROM follow_results f JOIN benchmark_runs r ON r.id=f.benchmark_run_id WHERE r.commit_sha='${sha}'`).flat();
    for (const s of none.filter((s) => skills.includes(s))) {
      const html = renderPage(committed, sha, s);
      assert.doesNotMatch(placeOf(html, "complete", s), /<table|<tbody/, `${s} has no rows to show there`);
    }
  }
}, LEGACY);
test("every skill in follow_results has a card, and each card leads to its skill in the rate sections", ({ COMMITTED, committed, SHAS }) => {
  for (const sha of SHAS) {
    const skills = query(COMMITTED, `SELECT DISTINCT f.skill FROM follow_results f JOIN benchmark_runs r ON r.id=f.benchmark_run_id WHERE r.commit_sha='${sha}'`).flat();
    for (const s of skills) {
      const html = renderPage(committed, sha, s);
      const m = html.match(new RegExp(`<a class="card" href="#([^"]+)" data-skill="${s}"`));
      assert.ok(m, `a card for ${s} at ${sha}`);
      assert.ok(html.includes(` id="${m[1]}"`), `its target ${m[1]}`);
      assert.ok(html.includes(` id="follow-${s}"`), `${s} in the follow rate`);
    }
  }
}, LEGACY);

test("on the legacy copy of bench.db, skills-replay, since removed, has its card and its follow rate rows at 04ac86b and at 4898a79, as follow_results holds them", ({ COMMITTED, committed, SHAS, mark }) => {
  for (const short of ["04ac86b", "4898a79"]) {
    const sha = SHAS.find((x) => x.startsWith(short));
    assert.ok(sha, `a commit ${short}`);
    const html = renderPage(committed, sha);
    assert.match(html, /<a class="card" href="#[^"]+" data-skill="skills-replay"/, `${short}: its card`);
    const follow = html.match(/<section id="follow">[\s\S]*?<\/section>/)[0];
    assert.match(follow, /<tbody data-skill="skills-replay">/, `${short}: its rows`);
    const shown = [...follow.matchAll(/<th scope="colgroup" class="run" data-run="(\d+)"/g)].map((m) => m[1]);
    const rows = query(COMMITTED, `SELECT f.benchmark_run_id, f.case_name, f.runs, f.passes, f.errors, f.score FROM follow_results f JOIN benchmark_runs r ON r.id = f.benchmark_run_id WHERE f.skill = 'skills-replay' AND r.commit_sha = '${sha}'`);
    const mine = rows.filter(([id]) => shown.includes(String(id)));
    assert.ok(mine.length > 0, `${short}: rows of the runs shown`);
    const fc = cells(follow);
    for (const [id, c, runs, passes, errors, score] of mine) {
      const cell = cellOf(fc, { figure: "follow", run: id, skill: "skills-replay", case: c });
      assert.ok(cell.text.startsWith(`${Math.round(score * 100)}% score${mark(id)}`), `${short} run ${id} ${c}: ${cell.text}`);
      assert.ok(cell.text.includes(`${passes} passed / ${runs} runs · ${errors} errored`), `${short} run ${id} ${c}: ${cell.text}`);
    }
  }
}, LEGACY);

// ---- Made-up databases -----------------------------------------------------------

test("a partial run is marked beside its vendor in each rate's header and beside each follow rate, never in a complete rate cell or a case's detail rows", () => {
  const file = madeDb([
    run(1, "a", { partial: 1 }),
    complete(1, "s", "c1", 10, 6, 2), follow(1, "s", "c1", 3, 1, 1, 0.5), grader(1, "s", "c1", "g1", 0, 2, 1),
  ].join("\n"));
  const html = pageOf(file);
  const mine = cells(html).filter((c) => c.run === "1");
  assert.ok(mine.length >= 6);
  for (const c of mine.filter((x) => x.figure === "follow")) {
    assert.equal(c.partial, "1", `follow ${c.case} marked partial`);
    assert.match(c.text, /^\d+% score partial /, `${c.case}: the mark right after the rate`);
  }
  for (const c of mine.filter((x) => x.figure === "complete")) {
    assert.equal(c.partial, undefined, `complete ${c.case} ${c.side}: no mark`);
    assert.doesNotMatch(c.text, /partial/);
  }
  assert.deepEqual(sidesOf(cells(html), { case: "c1" }), ["not measured not measured", "75%"]);
  assert.equal(cellOf(cells(html), { figure: "follow", case: "c1" }).text, "50% score partial 50% passed every grader: 1 passed / 3 runs · 1 errored");
  assert.equal(cellOf(cells(html), { figure: "grader", grader: "g1" }).text, "1/2 passed", "no mark in a grader's row");
  assert.doesNotMatch(html.match(/<tr class="detail stat-row[\s\S]*?<\/tr>/g).join(""), /partial-mark/, "no mark in a case's stat rows");
  for (const kind of ["complete", "follow"]) headOf(html, kind, 1, { model: "a", vendor: "claude", cli: "2.1.314 (Claude Code)", partial: 1 });
  assert.match(html, /<tr data-run="1" class="partial"><td>1<\/td>/);
  assert.match(html, /<path d="[^"]*" class="pt complete partial" data-run="1"/);
  assert.match(html, /<rect [^>]*class="pt follow partial" data-run="1"/);
});
test("a rate with nothing to divide by shows –, its errors in the Errored row", () => {
  const file = madeDb([run(1, "a"), complete(1, "s", "c1", 3, 0, 3), follow(1, "s", "c1", 3, 0, 3, null)].join("\n"));
  const html = pageOf(file);
  const c = cells(html);
  assert.deepEqual(sidesOf(c, { case: "c1" }), ["not measured not measured", "–"]);
  assert.equal(cellOf(c, { figure: "follow", case: "c1" }).text, "– score – passed every grader: 0 passed / 3 runs · 3 errored");
  assert.match(html, /-s-c1-errored" hidden><th scope="row">Errored<\/th><td class="stat none" data-run="1" data-side="with">not measured<\/td><td class="stat" data-run="1" data-side="without">3<\/td>/);
});
test("a new run's complete rate: each case and the skill's All cases show each side's rate and the gap, with minus without, ▲ or ▼ and its points, = when they round to 0", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 0), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 8, 0), complete(1, "s", "c2", 10, 5, 0, "with"),
    complete(1, "s", "c3", 10, 4, 0), complete(1, "s", "c3", 10, 4, 0, "with"),
  ].join("\n"));
  const html = pageOf(file);
  const c = cells(html);
  const sides = (k) => sidesOf(c, { run: 1, skill: "s", case: k });
  assert.deepEqual(sides("c1"), ["90% ▲ 30 pp", "60%"]);
  assert.deepEqual(sides("c2"), ["50% ▼ 30 pp", "80%"]);
  assert.deepEqual(sides("c3"), ["40% =", "40%"]);
  // The skill's row pools each side over its cases; its gap is the mean of its shared cases' gaps.
  assert.deepEqual(sides(""), ["60% =", "60%"]);
  assert.match(html, /<p class="summary">Per model · 3\/3 comparable cases · 30 runs with skill, 30 without · 0 errors<\/p>/);
  assert.equal(gapPp(0.3), "▲ 30 pp");
  assert.equal(gapPp(-0.004), "=");
  assert.deepEqual(app.gapFigure(loadData(pyDb(file)).complete.filter((r) => r.case_name === "c1")),
    { measured: true, value: 0.9 - 0.6, errors: false, cases: 1, shared: 1 });
  assert.equal(textOf(app.points(-0.004)), "=");
  assert.equal(textOf(app.points(0.005)), "▲ 1 pp");
  assert.equal(textOf(app.points(-0.2)), "▼ 20 pp");
});
test("#140's fixture: a skill's gap is the mean over the cases both sides scored, with how many of its cases those were, and none with none", () => {
  // Ten runs a case a side: A scored on both, B unable without the skill, C
  // unable with it. Both sides scored 20 of 30 runs, yet their pooled rates,
  // 8/20 and 16/20, would give -40 points.
  const A = [complete(1, "s", "A", 10, 6, 0), complete(1, "s", "A", 10, 8, 0, "with")];
  const BC = [complete(1, "s", "B", 10, 0, 10), complete(1, "s", "B", 10, 0, 0, "with"),
    complete(1, "s", "C", 10, 10, 0), complete(1, "s", "C", 10, 0, 10, "with")];
  const page3 = pageOf(madeDb([run(1, "a"), ...A, ...BC].join("\n")));
  const sides = (html, k) => sidesOf(cells(html), { run: 1, skill: "s", case: k });
  assert.deepEqual(sides(page3, ""), ["40% ▲ 20 pp errors", "80%"]);
  assert.match(page3, /<span class="gap"><span class="gap-mark up"[^>]*>▲<\/span> 20 pp<span class="errors-mark"[^>]*>errors<\/span><\/span><\/td>/);
  assert.match(page3, /<p class="summary">Per model · 1\/3 comparable cases · 30 runs with skill, 30 without · 20 errors<\/p>/,
    "how many of its cases both sides scored, in the summary line its one run shares");
  assert.deepEqual(sides(page3, "A"), ["80% ▲ 20 pp", "60%"]);
  for (const k of ["B", "C"]) assert.match(sides(page3, k)[0], / – errors$/, `${k}: no gap of its own`);
  // Without A no case is shared: no gap, where the pooled rates gave -100.
  const file = madeDb([run(1, "a"), ...BC].join("\n"));
  assert.deepEqual(sides(pageOf(file), ""), ["0% – errors", "100%"]);
  assert.match(pageOf(file), /<p class="summary">Per model · 0\/2 comparable cases · 20 runs with skill, 20 without · 20 errors<\/p>/);
  assert.deepEqual(app.gapFigure(loadData(pyDb(file)).complete), { measured: true, value: null, errors: true, cases: 2, shared: 0 });
  // Each shared case weighs alike, however many of its runs scored: +100
  // over one scored run and 0 over ten average to +50.
  const weights = madeDb([run(1, "a"), complete(1, "s", "D", 10, 0, 9), complete(1, "s", "D", 10, 1, 9, "with"),
    complete(1, "s", "E", 10, 5, 0), complete(1, "s", "E", 10, 5, 0, "with")].join("\n"));
  assert.equal(app.gapFigure(loadData(pyDb(weights)).complete).value, 0.5);
});
test("the gap: each side over its own runs that didn't error, the errors mark beside it when a side has errors and their count in the Errored row, and none when a side has only errors", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 6, 0), complete(1, "s", "c2", 10, 0, 10, "with"),
    complete(1, "s", "c3", 3, 0, 3), complete(1, "s", "c3", 3, 0, 3, "with"),
  ].join("\n"));
  const html = pageOf(file);
  const c = cells(html);
  const sides = (k) => sidesOf(c, { run: 1, skill: "s", case: k });
  // 9/10 with, 6/8 without: +15 points, the without side's two errors marked.
  assert.deepEqual(sides("c1"), ["90% ▲ 15 pp errors", "75%"]);
  assert.match(html, /data-case="c1" data-side="with"><b class="rate">90%<\/b><span class="gap"><span class="gap-mark up"[^>]*>▲<\/span> 15 pp<span class="errors-mark" title="[^"]+">errors<\/span><\/span><\/td>/);
  const errored = (k) => html.match(new RegExp(`-s-${k}-errored" hidden><th scope="row">Errored</th>([\\s\\S]*?)</tr>`))[1];
  assert.equal(errored("c1"), '<td class="stat" data-run="1" data-side="with">0</td><td class="stat" data-run="1" data-side="without">2</td>');
  assert.equal(errored("c2"), '<td class="stat" data-run="1" data-side="with">10</td><td class="stat" data-run="1" data-side="without">0</td>');
  // A side whose every run errored has no rate: no gap, only –, and the mark.
  assert.deepEqual(sides("c2"), ["– – errors", "60%"]);
  assert.deepEqual(sides("c3"), ["– – errors", "–"]);
  assert.doesNotMatch(sides("c2")[0], /pp/);
});
test("a run with no row with the skill, past or one that lost that side: its Skill column and its gap not measured, its No skill column as recorded", () => {
  const [C, D, E] = ["c", "d", "e"].map((x) => x.repeat(40));
  const file = madeDb([
    run(1, "a", { commit: C }), run(2, "a", { partial: 1, commit: D }), run(3, "a", { commit: E }),
    complete(1, "s", "c1", 10, 6, 0),
    complete(2, "s", "c1", 10, 7, 0),
    complete(3, "s", "c1", 10, 7, 0), complete(3, "s", "c1", 10, 9, 0, "with"),
  ].join("\n"));
  const data = loadData(pyDb(file));
  for (const [id, commit] of [[1, C], [2, D]]) {
    const html = renderPage(data, commit);
    const c = cells(html);
    for (const k of ["", "c1"]) assert.deepEqual(sidesOf(c, { run: id, case: k }), ["not measured not measured", id === 1 ? "60%" : "70%"]);
    assert.match(html, new RegExp(`-s-c1-reached" hidden><th scope="row">Reached</th><td class="stat none" data-run="${id}" data-side="with">not measured</td><td class="stat" data-run="${id}" data-side="without">${id === 1 ? 6 : 7}</td>`));
  }
  const card = skillCard(data, "s");
  assert.deepEqual(card["complete-with"].series[0].points.map((p) => [p.run, p.value]), [[3, 0.9]]);
  assert.deepEqual(card.complete.series[0].points.map((p) => p.run), [1, 2, 3]);
});
test("a new run's case detail: each side's outcome counts, then its time, tokens and cached share per run, over how many runs when fewer reported them", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2, "without", [5000, 1000, 400, 300.0]),
    complete(1, "s", "c1", 10, 9, 0, "with", [2000000, 1500000, 900, 1200.0]),
  ].join("\n"));
  const html = pageOf(file);
  const row = (suffix) => html.match(new RegExp(`id="detail-complete-[^"]*-s-c1-${suffix}" hidden><th scope="row">([^<]*)</th>([\\s\\S]*?)</tr>`));
  const side = (suffix, arm) => textOf(row(suffix)[2].match(new RegExp(`data-side="${arm}">([\\s\\S]*?)</td>`))[1]);
  for (const [suffix, label, w, wo] of [
    ["runs", "Runs", "10", "10"], ["reached", "Reached", "9", "6"], ["missed", "Missed", "1", "2"], ["errored", "Errored", "0", "2"],
    ["time", "Time per run", "2 min 0 s", "38 s over 8 of 10 runs"],
    ["input", "Input tokens", "200.0k", "625 over 8 of 10 runs"],
    ["output", "Output tokens", "90", "50 over 8 of 10 runs"],
    ["cache", "Cached input · % of input", "75%", "20%"],
  ]) {
    assert.equal(row(suffix)[1], label);
    assert.deepEqual([side(suffix, "with"), side(suffix, "without")], [w, wo], suffix);
  }
  assert.match(html, /<td class="stat" data-run="1" data-side="without">38 s<span class="sub">over 8 of 10 runs<\/span><\/td>/);
  assert.match(html, /<tr class="detail stat-row end-row" id="detail-complete-[^"]*-s-c1-cache" hidden>/);
  assert.match(html, /<tr class="detail group-row" id="detail-complete-[^"]*-s-c1-outcome" hidden><th colspan="3">Outcome counts<\/th><\/tr>/);
  const big = pageOf(madeDb([run(1, "a"), complete(1, "s", "c1", 10, 9, 0, "with", [12345670, 0, 8790, 1.0]), complete(1, "s", "c1", 10, 9, 0)].join("\n")));
  assert.match(big, /data-side="with">1\.23M<\/td>/, "a million or more per run in M");
  assert.match(big, /data-side="with">879<\/td>/, "under a thousand as counted");
});
test("the summary line: a figure every model shares in it, one that differs in each model's All cases row, in the cell of the side it counts, and no line when none is shared", () => {
  // Two models at one commit, differing in comparable cases alone: each has
  // ten runs that errored with the skill, run 1 five in each case, run 2 all
  // ten in c2, which then has no run with the skill to compare.
  const comparable = madeDb([run(1, "a"), run(2, "b"),
    complete(1, "s", "c1", 10, 5, 5, "with"), complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c2", 10, 5, 5, "with"), complete(1, "s", "c2", 10, 5, 0),
    complete(2, "s", "c1", 10, 10, 0, "with"), complete(2, "s", "c1", 10, 5, 0), complete(2, "s", "c2", 10, 0, 10, "with"), complete(2, "s", "c2", 10, 5, 0),
  ].join("\n"));
  let html = pageOf(comparable);
  assert.match(html, /<p class="summary">Per model · 20 runs with skill, 20 without · 10 errors<\/p>/, "not the comparable cases");
  let c = cells(html);
  assert.deepEqual(sidesOf(c, { run: 1, case: "" }), ["100% ▲ 50 pp errors over 2 of 2 cases", "50%"]);
  assert.deepEqual(sidesOf(c, { run: 2, case: "" }), ["100% ▲ 50 pp errors over 1 of 2 cases", "50%"]);
  assert.match(html, /<b class="rate">100%<\/b><span class="gap">[^]*?<\/span><span class="sub">over 1 of 2 cases<\/span><\/td>/, "under the gap");
  // Every figure differing: comparable cases, each side's runs and the errors.
  const every = madeDb([run(1, "a"), run(2, "b"),
    complete(1, "s", "c1", 10, 9, 1, "with"), complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c2", 10, 9, 0, "with"), complete(1, "s", "c2", 10, 5, 0),
    complete(2, "s", "c1", 5, 4, 0, "with"), complete(2, "s", "c1", 5, 4, 0), complete(2, "s", "c2", 5, 0, 5, "with"), complete(2, "s", "c2", 5, 0, 3),
  ].join("\n"));
  html = pageOf(every);
  assert.doesNotMatch(html, /class="summary"/, "no summary line");
  c = cells(html);
  assert.deepEqual(sidesOf(c, { run: 1, case: "" }), ["95% ▲ 45 pp errors over 2 of 2 cases 20 runs 1 error", "50% 20 runs 0 errors"]);
  assert.deepEqual(sidesOf(c, { run: 2, case: "" }), ["80% = errors over 1 of 2 cases 10 runs 5 errors", "57% 10 runs 3 errors"]);
  // The same errors, runs and cases, differing in errors alone: each side's count in its own cell.
  const errors = madeDb([run(1, "a"), run(2, "b"),
    complete(1, "s", "c1", 10, 9, 0, "with"), complete(1, "s", "c1", 10, 5, 0),
    complete(2, "s", "c1", 10, 8, 1, "with"), complete(2, "s", "c1", 10, 5, 2),
  ].join("\n"));
  html = pageOf(errors);
  assert.match(html, /<p class="summary">Per model · 1\/1 comparable cases · 10 runs with skill, 10 without<\/p>/);
  c = cells(html);
  assert.deepEqual(sidesOf(c, { run: 2, case: "" }), ["89% ▲ 26 pp errors 1 error", "63% 2 errors"]);
  assert.deepEqual(sidesOf(c, { run: 1, case: "c1" }), ["90% ▲ 40 pp", "50%"], "a case's row carries none of them");
});
test("a run at the commit that lacks a case, or the skill, has one cell across its Skill and No skill columns, not run, in the case's row and its detail rows", () => {
  const file = madeDb([run(1, "a"), run(2, "b"), run(3, "c"),
    complete(1, "s", "c1", 10, 9, 0, "with"), complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c2", 10, 9, 0, "with"), complete(1, "s", "c2", 10, 5, 0),
    complete(2, "s", "c1", 10, 9, 0, "with"), complete(2, "s", "c1", 10, 5, 0),
    follow(3, "s", "c1", 3, 3, 0, 1),
  ].join("\n"));
  const html = pageOf(file);
  const c = cells(html);
  assert.deepEqual(c.filter((x) => x.figure === "complete" && x.run === "2" && x.case === "c2").map((x) => [x.side, x.colspan, x.text]), [[undefined, "2", "not run"]]);
  for (const k of ["", "c1", "c2"]) {
    assert.deepEqual(c.filter((x) => x.figure === "complete" && x.run === "3" && x.case === k).map((x) => [x.side, x.colspan, x.text]), [[undefined, "2", "not run"]], `run 3 lacks the skill: ${k}`);
  }
  for (const row of COMPLETE_DETAIL.filter((x) => x !== "outcome" && x !== "resources")) {
    const r = html.match(new RegExp(`id="detail-complete-[^"]*-s-c2-${row}" hidden>([\\s\\S]*?)</tr>`))[1];
    assert.match(r, /<td class="stat none" data-run="2" colspan="2">not run<\/td><td class="stat none" data-run="3" colspan="2">not run<\/td>$/, row);
  }
});
test("a skill card charts both complete rates, told apart: an upward triangle without the skill, a downward one on a dashed line with it", () => {
  const [C, D] = ["c", "d"].map((x) => x.repeat(40));
  const file = madeDb([
    run(1, "a", { commit: C }), run(2, "a", { partial: 1, commit: D }), run(3, "b", { commit: D }),
    complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c1", 10, 8, 0, "with"),
    complete(2, "s", "c1", 10, 6, 0), complete(2, "s", "c1", 10, 7, 0, "with"),
    complete(3, "s", "c1", 10, 4, 0), complete(3, "s", "c1", 10, 9, 0, "with"),
    ...[1, 2, 3].map((id) => follow(id, "s", "c1", 3, 3, 0, 1)),
  ].join("\n"));
  const data = loadData(pyDb(file));
  const card = skillCard(data, "s");
  assert.deepEqual(card.complete.series.map((s) => s.points.map((p) => [p.run, p.value])), [[[1, 0.5], [2, 0.6]], [[3, 0.4]]]);
  assert.deepEqual(card["complete-with"].series.map((s) => s.points.map((p) => [p.run, p.value])), [[[1, 0.8], [2, 0.7]], [[3, 0.9]]]);
  const svg = pageOf(file).match(/<a class="card" href="#complete-s"[\s\S]*?<\/a>/)[0];
  assert.equal((svg.match(/<svg /g) || []).length, 1, "one chart");
  const up = [...svg.matchAll(/<path d="M[\d.]+,([\d.]+)L[\d.]+,([\d.]+)[^"]*" class="pt complete( partial)?" data-run="(\d)"/g)];
  const down = [...svg.matchAll(/<path d="M[\d.]+,([\d.]+)L[\d.]+,([\d.]+)[^"]*" class="pt complete-with( partial)?" data-run="(\d)"/g)];
  assert.deepEqual(up.map((m) => m[4]).sort(), ["1", "2", "3"]);
  assert.deepEqual(down.map((m) => m[4]).sort(), ["1", "2", "3"]);
  assert.ok(up.every((m) => Number(m[1]) < Number(m[2])), "the apex above the base: upward");
  assert.ok(down.every((m) => Number(m[1]) > Number(m[2])), "the apex below the base: downward");
  assert.deepEqual(down.map((m) => [m[4], !!m[3]]).sort(), [["1", false], ["2", true], ["3", false]], "a partial run hollow on both");
  assert.match(svg, /<g style="--c: [^"]+" data-model="a \(Claude Code\)" data-rate="complete-with"><path class="line" d="M/,
    "a line per model with the skill, in its group the stylesheet dashes");
  assert.match(svg, /data-rate="complete"><path class="line" d="M/);
  assert.ok(svg.includes('class="pt complete-with" data-run="3" data-tip="Complete rate with the skill 90%\nb (Claude Code), #3 @ Legacy commit ddddddd\n9 reached / 10 runs scored · 0 errored\nLegacy commit dddddddddddddddddddddddddddddddddddddddd"'));
  assert.ok(svg.includes('class="pt complete" data-run="3" data-tip="Complete rate without the skill 40%\nb (Claude Code), #3 @ Legacy commit ddddddd\n4 reached / 10 runs scored · 0 errored\nLegacy commit dddddddddddddddddddddddddddddddddddddddd"'));
  assert.doesNotMatch(svg, /data-rate="gap"|Gap/, "the gap is not charted");
  assert.match(svg, /aria-label="[^"]*Complete rate with the skill, a \(Claude Code\): Legacy commit ccccccc #1 80%, Legacy commit ddddddd #2 70% partial/);
});
test("a card's chart: a slot per commit, oldest first, a line per model through its latest run at each, a partial run hollow, a run without the skill a gap", () => {
  const [C, D, E, F] = ["c", "d", "e", "f"].map((x) => x.repeat(40));
  const file = madeDb([
    run(1, "a", { commit: C }), run(2, "b", { commit: C }), run(3, "a", { commit: D }), run(4, "a", { commit: D }),
    run(5, "b", { partial: 1, commit: D }), run(6, "a", { commit: E }), run(7, "a", { commit: F }), run(8, "b", { commit: F }),
    complete(1, "s", "c1", 10, 5, 0), complete(4, "s", "c1", 10, 8, 2), complete(5, "s", "c1", 10, 2, 0),
    ...[1, 2, 3, 4, 5, 7, 8].map((id) => follow(id, "s", "c1", 3, id % 3, 0, 0.5)),
    follow(6, "other", "c1", 3, 3, 0, 1),
  ].join("\n"));
  const data = loadData(pyDb(file));
  const card = skillCard(data, "s");
  assert.deepEqual(card.follow.slots.map((s) => [s.version[0], s.runs.map((r) => r.id)]), [["c", [1, 2]], ["d", [4, 5]], ["e", [6]], ["f", [7, 8]]],
    "a slot per commit, oldest first, each model's latest run at it: a's run 4 at d, not 3");
  const [a, b] = card.follow.series;
  assert.equal(a.label, "a (Claude Code)");
  assert.deepEqual(a.points.map((p) => [p.run, p.version[0], p.slot]), [[1, "c", 0], [4, "d", 1], [7, "f", 3]]);
  assert.deepEqual(a.segments.map((s) => s.map((p) => p.run)), [[1, 4], [7]], "run 6 at e lacks the skill: a gap");
  assert.deepEqual(b.points.map((p) => [p.run, p.slot, p.partial]), [[2, 0, false], [5, 1, true], [8, 3, false]]);
  assert.deepEqual(b.segments.map((s) => s.map((p) => p.run)), [[2, 5, 8]], "b has no run at e: its line goes on past it");
  assert.deepEqual(a.points.map((p) => p.value), [1 / 3, 1 / 3, 1 / 3]);
  assert.deepEqual(card.complete.series.map((s) => s.points.map((p) => [p.run, p.value])), [[[1, 0.5], [4, 1]], [[5, 0.2]]]);
  const svg = pageOf(file).match(/<a class="card" href="#complete-s"[\s\S]*?<\/a>/)[0];
  assert.match(svg, /<text [^>]*>Legacy commit ccccccc<\/text>/);
  assert.match(svg, /<text [^>]*text-anchor="end">Legacy commit fffffff<\/text>/);
  assert.doesNotMatch(svg, />#\d+<\/text>/, "no run number on the axis");
  assert.match(svg, /<path d="[^"]*" class="pt complete partial" data-run="5"/);
  assert.match(svg, /<rect [^>]*class="pt follow partial" data-run="5"/);
  assert.match(svg, /<rect [^>]*class="pt follow" data-run="2"/);
  assert.match(svg, /<path d="[^"]*" class="pt complete" data-run="1"/);
  assert.doesNotMatch(svg, /data-run="3"/, "a's earlier run at d isn't charted");
  // Two models at one commit sit a little apart.
  const xOf = (id) => Number(svg.match(new RegExp(`<rect x="([\\d.]+)"[^>]*class="pt follow[^"]*" data-run="${id}"`))[1]);
  assert.ok(xOf(2) - xOf(1) > 0 && xOf(2) - xOf(1) < 12, `${xOf(1)} ${xOf(2)}`);
  assert.match(svg, /data-tip="Follow rate \d+%\nb \(Claude Code\), #5 @ Legacy commit ddddddd, partial\n/);
  assert.equal(skillCard(data, "other").complete, null);
});
test("the rate sections show each model's latest run: its highest id not partial, else its newest partial", () => {
  const file = madeDb([
    run(1, "a"), run(2, "a"), run(3, "a", { partial: 1 }), run(4, "b", { partial: 1 }), run(5, "b", { partial: 1 }),
    ...[1, 2, 3, 4, 5].map((id) => follow(id, "s", "c1", 3, 3, 0, 1)),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(latestRuns(data.runs).map((r) => r.id), [2, 5]);
  const shown = [...new Set(cells(renderPage(data)).filter((c) => c.figure === "follow").map((c) => c.run))];
  assert.deepEqual(shown, ["2", "5"]);
});
test("the commit menu: every commit, newest first; the sections at the one chosen, each model's latest run at it side by side, whatever its vendor or CLI version", () => {
  const file = madeDb([
    run(1, "a"), run(2, "b", { cli: "2.1.400 (Claude Code)" }), run(3, "c", { commit: "d".repeat(40) }),
    run(4, "gpt", { vendor: "codex", cli: "0.1.0" }), run(5, "gpt2", { vendor: "codex", cli: "0.1.0", commit: "e".repeat(40) }),
    run(6, "a", { commit: "d".repeat(40) }),
    ...[1, 2, 3, 4, 5, 6].map((id) => follow(id, "s", "c1", 3, 3, 0, 1)),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(app.versionsOf(data.runs).map((b) => [b.version[0], b.runs.map((r) => r.id)]), [["d", [3, 6]], ["e", [5]], ["c", [1, 2, 4]]]);
  const runsIn = (html, kind) => [...new Set([...sectionOf(html, kind).matchAll(/<th scope="colgroup"[^>]* class="run" data-run="(\d+)"/g)].map((m) => m[1]))];
  const rowsIn = (html) => [...html.match(/<table class="runs">[\s\S]*?<\/table>/)[0].matchAll(/<tr data-run="(\d+)"/g)].map((m) => m[1]);
  // By default the newest commit; the menu between the cards and the complete rate.
  const first = renderPage(data);
  const menu = first.match(/<div class="version-pick">[\s\S]*?<\/div>/)[0];
  assert.deepEqual([...menu.matchAll(/<option value="(\w)\w*" title="[^"]*"( selected)?>([^<]*)<\/option>/g)].map((m) => [m[1], !!m[2], m[3]]), [
    ["d", true, "Legacy commit ddddddd · 2026-12-06 · 2 benchmark runs"], ["e", false, "Legacy commit eeeeeee · 2026-12-05 · 1 benchmark run"], ["c", false, "Legacy commit ccccccc · 2026-12-04 · 3 benchmark runs"],
  ]);
  assert.ok(menu.includes(`<summary>Full version ID</summary><code>Legacy commit ${"d".repeat(40)}</code>`));
  const at = (id) => first.indexOf(id);
  assert.ok(at('<section id="skills">') < at('class="version-pick"') && at('class="version-pick"') < at('<section id="complete">'));
  assert.deepEqual(runsIn(first, "follow"), ["3", "6"]);
  assert.deepEqual(rowsIn(first), ["6", "3"], "the runs table: the runs at the commit");
  for (const [id, title] of [["complete", "Complete rate"], ["follow", "Follow rate"], ["runs", "Benchmark runs"]]) {
    assert.match(first, new RegExp(`<section id="${id}"><h2>${title} @ <code[^>]*>Legacy commit ddddddd</code></h2>`));
  }
  // Another commit: each model's latest run at it, a's run 1 though its run 6 is newer.
  const c = renderPage(data, "c".repeat(40));
  assert.match(c, /<option value="c{40}" title="[^"]*" selected>/);
  assert.deepEqual(runsIn(c, "follow"), ["1", "2", "4"]);
  assert.deepEqual(rowsIn(c), ["4", "2", "1"]);
  assert.match(c, /<section id="follow"><h2>Follow rate @ <code[^>]*>Legacy commit ccccccc<\/code><\/h2>/);
  for (const [id, cli] of [["1", "2.1.314"], ["2", "2.1.400"], ["4", "0.1.0"]]) {
    assert.ok(c.includes(`class="run-id" data-run="${id}">#${id} · ${cli}</th>`), `run ${id}: its CLI version, whatever it is`);
  }
  assert.equal(renderPage(data, "f".repeat(40)), first, "a commit no run is at: the newest");
  const ids = [...c.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
  assert.deepEqual(ids.filter((x, i) => ids.indexOf(x) !== i), [], "every id its own");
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
const groupsIn = (html, kind) => [...html.match(new RegExp(`<section id="${kind}">[\\s\\S]*?</section>`))[0].matchAll(/<tbody data-skill="([^"]+)">/g)].map((m) => m[1]);
test("a skill no run at the commit chosen measured has no card and no row in either table; an earlier commit that measured it shows both", () => {
  const data = hidden();
  const later = renderPage(data, "b".repeat(40));
  assert.deepEqual(cardSkills(later).map((c) => c.skill), ["kept", "partly"]);
  assert.deepEqual(groupsIn(later, "follow"), ["kept", "partly"]);
  assert.deepEqual(groupsIn(later, "complete"), []);
  assert.doesNotMatch(later, /gone/);
  assert.equal(renderPage(data), later, "the newest commit by default");
  const earlier = renderPage(data, "a".repeat(40));
  assert.deepEqual(cardSkills(earlier).map((c) => c.skill), ["gone", "kept"]);
  assert.deepEqual(groupsIn(earlier, "follow"), ["gone", "kept"]);
  assert.deepEqual(groupsIn(earlier, "complete"), ["gone"]);
  // Its card still charts its whole history: a point per run that measured it.
  const series = skillCard(data, "gone").follow.series;
  assert.deepEqual(series.flatMap((x) => x.points.map((pt) => pt.run)).sort(), [1, 2]);
  assert.equal(skillCard(data, "gone").follow.slots.length, 2, "a slot per commit, the later one too");
  const ec = cells(earlier);
  assert.equal(cellOf(ec, { figure: "follow", run: 2, skill: "gone", case: "g1" }).text.split(" ")[0], "50%");
  assert.equal(cellOf(ec, { figure: "complete", run: 1, skill: "gone", case: "g1", side: "without" }).text, "40%");
});
test("the rate sections show the skill the address names, else the one shown before, else the first card's, never a skill with no card at the commit chosen", () => {
  const data = hidden();
  const later = cardSkills(renderPage(data, "b".repeat(40)));
  const earlier = cardSkills(renderPage(data, "a".repeat(40)));
  const gone = earlier.find((c) => c.skill === "gone");
  assert.equal(app.skillShown(earlier, gone.href, null), "gone", "a link to it at a commit that measured it");
  assert.equal(app.skillShown(later, gone.href, null), "kept", "a link to it at a later commit: the first card's");
  assert.equal(app.skillShown(later, gone.href, "gone"), "kept", "chosen, then the commit changed: the first card's");
  assert.equal(app.skillShown(later, "", "partly"), "partly", "a skill with a card stays when the commit changes");
  assert.equal(app.skillShown(later, later[1].href, "kept"), "partly", "the address first");
  assert.equal(app.skillShown([], gone.href, "gone"), null);
});
test("a skill one run at a commit lacks and another there measured: its card and row show, not run in the cell of the run that lacks it", () => {
  const data = hidden();
  const later = renderPage(data, "b".repeat(40));
  assert.ok(cardSkills(later).some((c) => c.skill === "partly"));
  assert.ok(groupsIn(later, "follow").includes("partly"));
  const lc = cells(later);
  assert.equal(cellOf(lc, { figure: "follow", run: 3, skill: "partly", case: "" }).text.split(" ")[0], "75%");
  assert.equal(cellOf(lc, { figure: "follow", run: 4, skill: "partly", case: "" }).text, "not run");
  assert.equal(cellOf(lc, { figure: "follow", run: 4, skill: "partly", case: "p1" }).text, "not run");
});
test("a grader's weight is shown only when not 1, and its type as stored", () => {
  const file = madeDb([run(1, "a"), follow(1, "s", "c1", 3, 3, 0, 1), grader(1, "s", "c1", "g1", 0, 3, 3), grader(1, "s", "c1", "g2", 1, 3, 2, 2)].join("\n"));
  const html = pageOf(file);
  assert.match(html, /<div class="grader-head"><code>g1<\/code><span class="chip">regex<\/span><button type="button" class="grader-details"/);
  assert.match(html, /<code>g2<\/code><span class="chip">regex<\/span><span class="chip">weight 2<\/span><button type="button" class="grader-details"/);
});
test("text from the database is escaped", () => {
  const file = madeDb([run(1, "a"), follow(1, "s", "c<b>", 3, 3, 0, 1)].join("\n"));
  const html = pageOf(file);
  assert.ok(html.includes("c&lt;b&gt;") && !html.includes("c<b>"));
});

// ---- index.html --------------------------------------------------------------------

test("index.html holds the status line and the container app.js fills in, and loads sql.js pinned with SRI", () => {
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  assert.match(html, /<p id="status"[^>]*>/);
  assert.match(html, /<div id="page"><\/div>/);
  assert.match(html, /<script src="https:\/\/cdn\.jsdelivr\.net\/npm\/sql\.js@[0-9.]+\/dist\/sql-wasm\.js" integrity="sha384-[A-Za-z0-9+/=]+" crossorigin="anonymous"><\/script>/);
});

// ---- The Partial report ----------------------------------------------------------

test("on the legacy copy of bench.db, the Partial report lists each partial shown run's cases that errored or fell short, as the result tables hold them", ({ COMMITTED, committed, pageAt, SHOWN }) => {
  // Each partial run the page shows is reported at its own commit, beside the
  // other runs shown there; one hidden behind its model's later run is not.
  const partial = query(COMMITTED, "SELECT id FROM benchmark_runs WHERE partial = 1 ORDER BY id").map((r) => r[0]).filter((id) => SHOWN.has(id));
  assert.ok(partial.includes(3));
  const commitOf = (id) => query(COMMITTED, `SELECT commit_sha FROM benchmark_runs WHERE id = ${id}`)[0][0];
  for (const id of partial) {
    const report = app.partialReport(committed, app.blockAt(committed, commitOf(id)));
    assert.deepEqual(report.map((p) => p.run.id), partial.filter((x) => commitOf(x) === commitOf(id)), `the partial runs shown at ${commitOf(id).slice(0, 7)}`);
    const { run, items } = report.find((p) => p.run.id === id);
    const others = query(COMMITTED, `SELECT id FROM benchmark_runs WHERE commit_sha = '${commitOf(id)}' AND id != ${id}`).map((r) => r[0]).filter((x) => SHOWN.has(x));
    const want = [];
    for (const kind of ["complete", "follow"]) {
      const arm = kind === "complete" ? "arm" : "NULL";
      const of = run[`${kind}_runs_per_case`];
      for (const [skill, c, side, runs, errors, usage] of query(COMMITTED, `SELECT skill, case_name, ${arm}, runs, errors, usage_runs FROM ${kind}_results
        WHERE benchmark_run_id = ${id} AND (errors > 0 OR runs < ${of})`)) {
        want.push({ kind, skill, case: c, arm: side, runs, of, errors, usage, missing: false });
      }
      // A case's side another run at the commit has and this one lacks.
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
    // nothing is shown with the note that says so, under its own row.
    if (want.length) assert.ok(items.length > 0, `partial run ${id} has cases that explain it`);
    else {
      assert.ok(pageAt(id).includes(`<tr class="detail" id="partial-run-${id}" hidden><td colspan="3"><p class="note">${app.t("partialReport.unexplained")}</p></td></tr>`),
        `partial run ${id}, which no case explains, has the note that says so`);
    }
  }
  const three = pageAt(3);
  const section = three.match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  const at = (id) => three.indexOf(`<section id="${id}">`);
  assert.ok(at("follow") < at("partial") && at("partial") < at("runs"), "after the follow rate, before the runs table");
  const [skill, c, runs, errors, usage] = query(COMMITTED, "SELECT skill, case_name, runs, errors, usage_runs FROM follow_results WHERE benchmark_run_id = 3 AND errors > 0 ORDER BY skill, case_name LIMIT 1")[0];
  assert.ok(section.includes(`<tr data-rate="follow" data-skill="${skill}" data-case="${c}"><td>Follow rate</td><td>${skill}</td><td>${c}</td>` +
    `<td>${runs} of 3</td><td>${errors}</td><td>${usage} of ${runs}</td></tr>`));
}, LEGACY);
test("the Partial report: a case another run at the commit has and it lacks, a partial run no case explains, and none with no partial run shown", () => {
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
  assert.match(html, /<td>Follow rate<\/td><td>s<\/td><td>c2<\/td><td colspan="3">not in this run<\/td>/);
  assert.match(html, /<td>Follow rate<\/td><td>s<\/td><td>c1<\/td><td>2 of 3<\/td><td>0<\/td><td>2 of 2<\/td>/);
  // Two partial runs at the commit shown, a row each in the outer table, the
  // commit in the title, their cases in a table of their own under each row,
  // hidden until its button opens it.
  const outer = html.match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  assert.match(outer, /^<section id="partial"><h2>Partial report @ <code[^>]*>Legacy commit ccccccc<\/code><\/h2><p class="note">[^<]*<\/p><div class="scroll"><table class="partial-runs"><thead><tr><th scope="col">#<\/th><th scope="col">Model<\/th><th scope="col">Cases short<\/th><\/tr><\/thead>/);
  assert.deepEqual([...outer.matchAll(/<tr class="partial-row" data-run="(\d+)"><td>\d+<\/td><th scope="row"><button type="button" class="case-toggle" aria-expanded="false" aria-controls="partial-run-(\d+)">[\s\S]*?<\/th><td>(\d+)<\/td><\/tr><tr class="detail" id="partial-run-(\d+)" hidden><td colspan="3">/g)]
    .map((r) => [r[1], r[2], r[3], r[4]]), [["2", "2", "2", "2"], ["4", "4", "1", "4"]]);
  assert.match(outer, /<span class="run-model"><span>e<span class="sub">Claude Code<\/span><\/span><span class="partial-mark"[^>]*>partial<\/span><\/span>/);
  assert.match(outer, /id="partial-run-4" hidden><td colspan="3"><table class="partial-cases">[\s\S]*?<td>Complete rate<\/td><td>s<\/td><td>c1<span class="sub" data-side="without">Without the skill<\/span><\/td><td>10 of 10<\/td><td>1<\/td>/);
  assert.doesNotMatch(outer, /data-run="3"/, "a partial run at another commit isn't reported");
  const atD = renderPage(data, "d".repeat(40)).match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  assert.match(atD, /<h2>Partial report @ <code[^>]*>Legacy commit ddddddd<\/code><\/h2>/);
  assert.match(atD, /id="partial-run-3" hidden><td colspan="3"><p class="note">None of its cases explains it/);
  const whole = madeDb([run(1, "a"), follow(1, "s", "c1", 3, 3, 0, 1)].join("\n"));
  assert.doesNotMatch(pageOf(whole), /id="partial"/, "no section when no shown run is partial");
  const later = madeDb([run(1, "a", { partial: 1 }), run(2, "a"), follow(1, "s", "c1", 3, 1, 2, 1), follow(2, "s", "c1", 3, 3, 0, 1)].join("\n"));
  assert.doesNotMatch(pageOf(later), /id="partial"/, "an earlier partial run the sections don't show isn't reported");
});
test("the Partial report names a complete rate case's side: one that errored or fell short, and one another run at the commit has and it lacks", () => {
  const file = madeDb([
    run(1, "a"), run(2, "b", { partial: 1 }),
    complete(1, "s", "c1", 10, 5, 0), complete(1, "s", "c1", 10, 8, 0, "with"),
    complete(2, "s", "c1", 10, 5, 2),
  ].join("\n"));
  const data = loadData(pyDb(file));
  assert.deepEqual(app.partialReport(data, app.blockAt(data)).map((p) => [p.run.id, p.items.map((i) => [i.case, i.arm, i.runs, i.errors, i.missing])]),
    [[2, [["c1", "with", 0, 0, true], ["c1", "without", 10, 2, false]]]], "the side with the skill first, as the sections show them");
  const outer = renderPage(data).match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  assert.match(outer, /<td>c1<span class="sub" data-side="with">With the skill<\/span><\/td><td colspan="3">not in this run<\/td>/);
  assert.match(outer, /<td>c1<span class="sub" data-side="without">Without the skill<\/span><\/td><td>10 of 10<\/td><td>2<\/td>/);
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
  let text = html.replace(/<div class="desc" hidden>[\s\S]*?<\/div>/g, "");
  const attrs = [...text.matchAll(/ (?:title|aria-label|data-tip)="([^"]*)"/g)].map((m) => m[1]);
  text = `${text.replace(/<[^>]*>/g, " ")} ${attrs.join(" ")}`;
  for (const n of [...names].sort((x, y) => y.length - x.length)) text = text.split(n).join(" ");
  return text;
}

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
  for (const k of ["complete", "follow"]) for (const p of ["rate", "lede", "notShown"]) assert.ok(`${p}.${k}` in en);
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
test("in Traditional Chinese the legacy copy of bench.db's page has the same figures, in Chinese, and no English of its own", ({ COMMITTED, committed, page, SHAS, cs, RUNS, detail, AT, BEFORE }) => {
  app.setLang("zh-TW");
  try {
    const zh = SHAS.map((sha) => renderPage(committed, sha)).join("\n");
    const zcs = cells(zh);
    assert.equal(zcs.length, cs.length, "the same cells");
    for (let i = 0; i < cs.length; i++) {
      const { text: a, ...ka } = cs[i];
      const { text: b, ...kb } = zcs[i];
      assert.deepEqual(kb, ka);
      assert.deepEqual(b.match(/\d+(\.\d+)?%?/g), a.match(/\d+(\.\d+)?%?/g), `${a} / ${b}: the same figures`);
    }
    const [id, skill, c, runs, reached, errors] = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, runs, reached, errors FROM complete_results ORDER BY benchmark_run_id LIMIT 1")[0];
    assert.deepEqual(sidesOf(zcs, { run: id, skill, case: c }), ["未量測 未量測", pct(reached, runs - errors)]);
    const at = renderPage(committed, AT, TFCR);
    assert.deepEqual(sidesOf(cells(at), { run: 4, skill: TFCR, case: "" }), ["96% ▲ 46 百分點", "50%"]);
    assert.deepEqual(sidesOf(cells(at), { run: 4, skill: TFCR, case: "feature-with-tests-meets" }), ["100% =", "100%"]);
    const place = placeOf(at, "complete", TFCR);
    assert.match(place, /<h3 id="complete-test-first-code-review"><span class="name">test-first-code-review<\/span> <span class="date">2026 年 12 月 7 日<\/span><\/h3>/);
    assert.ok(place.includes("<p class=\"summary\">每個模型 · 可比較的 case 10/10 · 有 skill 100 次 run、無 skill 100 次 · 出錯 0 次</p>"));
    assert.match(placeOf(at, "follow", TFCR), /<span class="date">2026 年 12 月 7 日<\/span><\/h3><\/div>/);
    assert.match(placeOf(renderPage(committed, BEFORE, TFCR), "complete", TFCR), /<p class="summary">每個模型 · 無 skill 100 次 run · 出錯 0 次<\/p>/);
    const base = detail("complete", 4, TFCR, "feature-with-tests-meets");
    assert.match(at, new RegExp(`id="${base}-input" hidden><th scope="row">輸入 token</th><td class="stat" data-run="4" data-side="with">312\\.3k</td><td class="stat" data-run="4" data-side="without">64\\.1k</td>`));
    for (const w of ["<h2>完成率 @ <code title=\"舊版 commit 04ac86b2d533c0183655d72224affd996e5c4c90\">舊版 commit 04ac86b</code></h2>", "<h2>完成率 @ <code title=\"舊版 commit 4898a7975f108a00a85c9c1a63570013632330b7\">舊版 commit 4898a79</code></h2>", "<h2>遵循率 @ <code title=\"舊版 commit 04ac86b2d533c0183655d72224affd996e5c4c90\">舊版 commit 04ac86b</code></h2>", ">完整版本識別碼</summary>", " 筆 benchmark run</option>",
      "<th scope=\"col\">Skill 與 case</th>", "<th scope=\"row\">Run 編號 · CLI 版本</th>", "<th scope=\"row\">完成率</th>", "data-side=\"with\">有 skill</th>", "data-side=\"without\">無 skill</th>",
      "<th scope=\"row\">所有 case</th>", "<th colspan=\"7\">結果次數</th>", "<th colspan=\"7\">每次 run 的資源</th>", "<th scope=\"row\">Run 數</th>", "<th scope=\"row\">達成</th>",
      "<th scope=\"row\">未達成</th>", "<th scope=\"row\">出錯</th>", "<th scope=\"row\">每次 run 的時間</th>", "<th scope=\"row\">輸出 token</th>", "<th scope=\"row\">快取輸入 · 占輸入的 %</th>",
      ">詳情</button>", "<th scope=\"row\">每次 run</th>", "<th scope=\"row\">總計</th>", ">開始時間</th>", "<h2>Benchmark run 紀錄 @ <code title=\"舊版 commit 04ac86b2d533c0183655d72224affd996e5c4c90\">舊版 commit 04ac86b</code></h2>", ">關閉</button>",
      "<h2>不完整報告 @ <code title=\"舊版 commit 04ac86b2d533c0183655d72224affd996e5c4c90\">舊版 commit 04ac86b</code></h2>", "<th scope=\"col\">回報 token 的 run</th>"]) assert.ok(zh.includes(w) || at.includes(w), w);
    for (const words of [wordsOf(zh, committed), wordsOf(at, committed)]) {
      for (const w of ["reached", "missed", "errored", "passed", "score", "not run", "Per run", "Cached", "In all", "Outcome",
        "Skill and case", "all cases", "All cases", "Details", "Close", "Commit is", "Started", "Model", "Judge", "Runs per case", "Input",
        "Output", "Time", "Complete rate", "Follow rate", "partial", "through", "over", "cached", "benchmark runs,", " min ", " s ",
        "Run ID", "CLI version", "No skill", "Reached", "Missed", "Errored", "Resources", "comparable", "Per model", " pp", "December",
        "not measured", " errors", " runs"]) {
        assert.ok(!words.includes(w), `"${w}" left in English`);
      }
    }
    assert.equal(statusText(committed), `已記錄 ${RUNS.size} 次 benchmark run。`);
    assert.equal(app.notShownText("complete"), "不適用：這個 skill 沒有任何 case 具備 outcome check。");
    assert.equal(app.tokens(1234567), "1.23 Mtokens", "token units as written in English");
    assert.equal(app.tokensShort(1234567), "1.23M");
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
  // All cases counts the rows that aren't controls (acceptance criterion 1).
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
    const section = sectionOf(html, "follow");
    assert.deepEqual(uniqOrder(cells(section).map((r) => Number(r.run))), expected);
    const measured = renderPage(data, key, TFCR);
    const figures = cells(measured);
    for (const id of expected) {
      assert.deepEqual(sidesOf(figures, { run: id, skill: TFCR, case: "" }), completeText(id, TFCR));
    }
    const runs = sectionOf(html, "runs");
    const groupRuns = data.runs.filter((r) => r.skills_hash === hash);
    assert.deepEqual([...runs.matchAll(/<tr data-run="(\d+)"/g)].map((m) => Number(m[1])), groupRuns.map((r) => r.id).reverse());
    for (const r of groupRuns) assert.ok(runs.includes(`/commit/${r.commit_sha}`));
    // The shown runs share one skills/ tree, so each grader links to it at the
    // commit of one of them, by its full sha: not every commit has a link.
    const shownCommits = new Set(groupRuns.filter((r) => expected.includes(r.id)).map((r) => r.commit_sha));
    const linked = [...measured.matchAll(new RegExp(` data-url="[^"]*/blob/([^/"]*)/skills/${TFCR}/[^"]*"`, "g"))].map((m) => m[1]);
    assert.ok(linked.length > 0, `${key}: ${TFCR}'s graders have links`);
    for (const sha of linked) assert.ok(shownCommits.has(sha), `${key}: a grader link at ${sha}, the commit of a run shown there`);
  }
  const chart = skillCard(data, TFCR);
  for (const series of [chart.complete, chart["complete-with"], chart.follow].filter(Boolean)) {
    assert.deepEqual(series.slots.map((slot) => slot.version), groups.map(([hash]) => `sk-${hash}`));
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
  const html = renderPage(data, `sk-${H}`);
  assert.ok(html.includes(`data-url="https://github.com/jackey8616/skills/blob/${"2".repeat(40)}/skills/s/tests/evals/one/graders/01-check.md"`));
  assert.deepEqual(sidesOf(cells(html), { run: 2, skill: "s", case: "one" }), ["20% =", "20%"]);
  assert.deepEqual(sidesOf(cells(html), { run: 5, skill: "s", case: "one" }), ["50% =", "50%"]);
  assert.deepEqual(app.partialReport(data, block).map((r) => [r.run.id, r.items.map((i) => [i.case, i.missing])]), [[5, [["missing", true]]]]);
  const chart = skillCard(data, "s");
  assert.deepEqual(chart.follow.slots.map((s) => s.version), [`sk-${H}`, `sk-${J}`, "8".repeat(40), "9".repeat(40)]);
  assert.deepEqual(chart.follow.series[0].points.map((p) => [p.run, p.slot]), [[2, 0], [7, 1], [8, 2], [9, 3]]);
  assert.ok(html.includes(`@ sk-${H.slice(0, 7)}`));
  assert.ok(html.includes(`\nsk-${H}`), "chart pop-ups carry the full identity");
  assert.ok(html.includes(`<option value="sk-${J}"`), "full IDs distinguish equal display prefixes");
  const other = renderPage(data, `sk-${J}`);
  const ids = (page) => [...page.matchAll(/ id="(detail-[^"]+)"/g)].map((m) => m[1]);
  assert.ok(ids(html).every((id) => !ids(other).includes(id)), "detail IDs do not collide on shortened hashes");
  app.setLang("zh-TW");
  try {
    const zh = renderPage(data, `sk-${H}`);
    assert.ok(zh.includes("Skills 版本") && zh.includes("完整版本識別碼") && zh.includes("來源 commit"));
    assert.ok(zh.includes("舊版 commit 8888888"));
    assert.ok(zh.includes(`sk-${H.slice(0, 7)}`));
    for (const english of ["Skills version", "Full version ID", "Source commit", "Legacy commit", "By skills version"])
      assert.ok(!textOf(zh).includes(english), english);
    assert.deepEqual(cells(zh).map(({ text, ...rest }) => rest), cells(html).map(({ text, ...rest }) => rest));
  } finally { app.setLang("en"); }
});

// ---- Controls --------------------------------------------------------------------

// The committed database's skills versions, and test-first-code-review's
// controls, as its post-check.sh files say.
const OLDER = "sk-dcffebf5843a2f7f970f9a968cfb0313316a1fc3";
const NEWER = "sk-f5ccaedb163ad22da8f4807e68edeeba41bb1178";
const FAULTS = ["new-tests-never-run", "new-tests-skipped", "test-asserts-nothing", "test-passes-without-change", "test-uses-lower-case"];
const CONTROLS = ["feature-with-tests-meets", "minutes-fix-meets", "old-test-rewritten-as-asked", "tests-in-new-file-meets", "upper-case-meets"];
// The rows of a skill's complete rate table, in order: each row's label, the
// All cases row's, the Controls row's, or a case's, with "+control" after a
// control's.
const tableRows = (place) => [...place.matchAll(/<tr class="(skill|case[^"]*)"><th scope="row">([\s\S]*?)<\/th>/g)].map((m) => {
  const label = textOf(m[2]);
  return m[1] === "case control" ? `${label.replace(/ control$/, "")}+control` : label;
});
// A copy of bench.db with complete_results' control dropped, as before the migration.
function unmarkedCopy(src) {
  const file = path.join(TMP, `unmarked${++made}.db`);
  execFileSync("python3", ["-c", `import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst)
dst.execute("ALTER TABLE complete_results DROP COLUMN control"); dst.commit()
src.close(); dst.close()`, src, file]);
  return file;
}

test("the shipped database: test-first-code-review's All cases, gap, summary line and card count its five fault cases alone", () => {
  const data = loadData(pyDb(STORED));
  // [run, with, without, gap], as issue #161's tables give them.
  const want = {
    [NEWER]: [[9, 74, 0, 74], [10, 56, 0, 56], [11, 60, 0, 60], [12, 96, 0, 96], [13, 100, 0, 100], [14, 88, 0, 88], [15, 86, 0, 86]],
    [OLDER]: [[4, 92, 0, 92], [5, 100, 0, 100], [6, 86, 4, 82], [7, 58, 0, 58], [8, 82, 0, 82]],
  };
  const card = skillCard(data, TFCR);
  for (const [version, rows] of Object.entries(want)) {
    const html = renderPage(data, version, TFCR);
    assert.deepEqual(app.blockAt(data, version).runs.map((r) => r.id), rows.map(([id]) => id));
    for (const [id, w, wo, gap] of rows) {
      assert.deepEqual(sidesOf(cells(html), { run: id, skill: TFCR, case: "" }), [`${w}% ▲ ${gap} pp`, `${wo}%`], `run ${id}`);
      const slot = card.complete.slots.findIndex((s) => s.version === version);
      const point = (series) => series.series.flatMap((l) => l.points).find((p) => p.run === id);
      assert.equal(slot >= 0 && point(card["complete-with"]).slot, slot);
      assert.equal(Math.round(point(card["complete-with"]).value * 100), w, `run ${id}'s card point with the skill`);
      assert.equal(Math.round(point(card.complete).value * 100), wo, `run ${id}'s card point without it`);
      assert.deepEqual([point(card["complete-with"]).of, point(card.complete).of], [50, 50], "over the fault cases' runs");
    }
    const place = placeOf(html, "complete", TFCR);
    assert.ok(place.includes('<p class="summary">Per model · 5/5 comparable cases · 50 runs with skill, 50 without · 0 errors</p>'), version);
  }
});

test("the shipped database: test-first-code-review's Controls row after All cases, each side's rate and false alarms, no gap; each control's own row after the fault cases", () => {
  const data = loadData(pyDb(STORED));
  const ROWS = Object.fromEntries(query(STORED, `SELECT benchmark_run_id, case_name, arm, runs, reached, errors FROM complete_results
    WHERE skill = '${TFCR}' AND control = 1`).map(([id, c, arm, runs, reached, errors]) => [`${id}/${c}/${arm}`, { runs, reached, errors }]));
  for (const version of [NEWER, OLDER]) {
    const html = renderPage(data, version, TFCR);
    const place = placeOf(html, "complete", TFCR);
    assert.deepEqual(tableRows(place), ["All cases", "Controls", ...FAULTS, ...CONTROLS.map((c) => `${c}+control`)], version);
    assert.ok(place.includes(`</tr><tr class="case controls"><th scope="row"><button type="button" class="case-toggle"`), "Controls right after All cases");
    for (const run of app.blockAt(data, version).runs) {
      const id = run.id;
      // The pooled row: 2 of 50 false alarms with the skill in runs 14 and 6, none elsewhere.
      const alarms = id === 14 || id === 6 ? 2 : 0;
      assert.deepEqual(sidesOf(cells(html), { figure: "controls", run: id, skill: TFCR, case: "" }),
        [`${pct(50 - alarms, 50)} ${alarms} of 50 false alarms`, "100% 0 of 50 false alarms"], `run ${id}'s Controls row`);
      for (const c of CONTROLS) {
        const [w, wo] = ["with", "without"].map((arm) => ROWS[`${id}/${c}/${arm}`]);
        const text = sidesOf(cells(html), { run: id, skill: TFCR, case: c, control: 1 });
        assert.deepEqual(text, [w, wo].map((r) => `${pct(r.reached, r.runs - r.errors)} ${r.runs - r.errors - r.reached} of ${r.runs - r.errors} false alarms`), `run ${id}, ${c}`);
        for (const t of text) assert.doesNotMatch(t, / pp|=/, "no gap");
      }
    }
    // Run 14's misses, one each in two controls.
    if (version === NEWER) {
      for (const c of ["tests-in-new-file-meets", "upper-case-meets"]) {
        assert.equal(sidesOf(cells(html), { run: 14, skill: TFCR, case: c, control: 1 })[0], "90% 1 of 10 false alarms");
      }
    }
    // The Controls row opens into its pooled outcome counts alone; a control's own row as a case's does.
    const pooledId = `detail-complete-${version}-${TFCR}--controls`;
    for (const k of ["outcome", "runs", "reached", "missed", "errored"]) assert.ok(place.includes(`id="${pooledId}-${k}" hidden>`), k);
    for (const k of ["resources", "time", "input"]) assert.ok(!place.includes(`id="${pooledId}-${k}"`), k);
    const runId = app.blockAt(data, version).runs[0].id;
    assert.match(place, new RegExp(`id="${pooledId}-runs" hidden><th scope="row">Runs</th><td class="stat" data-run="${runId}" data-side="with">50</td><td class="stat" data-run="${runId}" data-side="without">50</td>`));
    const own = `detail-complete-${version}-${TFCR}-upper-case-meets`;
    for (const k of ["runs", "errored", "time", "input", "cache"]) assert.ok(place.includes(`id="${own}-${k}" hidden>`), k);
    assert.match(place, new RegExp(`aria-controls="[^"]*">upper-case-meets</button><span class="chip">control</span></th>`));
  }
});

test("the shipped database in Traditional Chinese: controls shown, and no English of its own", () => {
  const data = loadData(pyDb(STORED));
  app.setLang("zh-TW");
  try {
    for (const version of [NEWER, OLDER]) {
      const html = renderPage(data, version, TFCR);
      const place = placeOf(html, "complete", TFCR);
      assert.deepEqual(tableRows(place).slice(0, 2), ["所有 case", "對照組"]);
      assert.ok(place.includes('<span class="chip">對照</span>'));
      assert.ok(place.includes('<p class="summary">每個模型 · 可比較的 case 5/5 · 有 skill 50\u00a0次 run、無 skill 50\u00a0次 · 出錯 0\u00a0次</p>'));
      const run = app.blockAt(data, version).runs[0].id;
      assert.deepEqual(sidesOf(cells(html), { figure: "controls", run, skill: TFCR, case: "" })[1], "100% 50 次中誤報 0 次", "text, its spaces made plain");
      const words = wordsOf(html, data);
      for (const w of ["Controls", "control", "false alarm", "All cases", "comparable", "Per model", " pp", "not measured", " errors", " runs", " of "]) {
        assert.ok(!words.includes(w), `"${w}" left in English`);
      }
    }
  } finally {
    app.setLang("en");
  }
});

test("the shipped database with its marks dropped: review-loop's table and the follow rate section render the same, and every card's follow series", () => {
  const marked = loadData(pyDb(STORED));
  const unmarked = loadData(pyDb(unmarkedCopy(STORED)));
  assert.ok(marked.complete.some((r) => r.control === 1) && unmarked.complete.every((r) => r.control === undefined));
  for (const version of [NEWER, OLDER]) {
    const [a, b] = [marked, unmarked].map((d) => renderPage(d, version, "review-loop"));
    assert.equal(placeOf(a, "complete", "review-loop"), placeOf(b, "complete", "review-loop"), version);
    assert.equal(sectionOf(a, "follow"), sectionOf(b, "follow"), version);
    // Unmarked, test-first-code-review's All cases counts every row, and has no Controls row.
    const tfcr = placeOf(renderPage(unmarked, version, TFCR), "complete", TFCR);
    assert.ok(!tfcr.includes("Controls") && !tfcr.includes('class="chip"'));
  }
  for (const skill of app.blockAt(marked, NEWER).skills) {
    assert.deepEqual(skillCard(marked, skill).follow, skillCard(unmarked, skill).follow, skill);
  }
});

test("a control side with runs that errored: the errors mark beside its false alarms, which leave them out; its errors in its Errored row", () => {
  const H = "a".repeat(40);
  const data = loadData(pyDb(madeDb([
    run(1, "m", { hash: H }),
    complete(1, "s", "fault", 10, 9, 0, "with", undefined, 0), complete(1, "s", "fault", 10, 2, 0, "without", undefined, 0),
    complete(1, "s", "ctl", 10, 8, 1, "with", undefined, 1), complete(1, "s", "ctl", 10, 10, 0, "without", undefined, 1),
  ].join("\n"))));
  const html = renderPage(data, `sk-${H}`, "s");
  assert.deepEqual(sidesOf(cells(html), { run: 1, skill: "s", case: "" }), ["90% ▲ 70 pp", "20%"], "All cases: the fault case alone, no errors mark");
  assert.deepEqual(sidesOf(cells(html), { figure: "controls", run: 1, skill: "s", case: "" }), ["89% 1 of 9 false alarms errors", "100% 0 of 10 false alarms"]);
  assert.deepEqual(sidesOf(cells(html), { run: 1, skill: "s", case: "ctl", control: 1 }), ["89% 1 of 9 false alarms errors", "100% 0 of 10 false alarms"]);
  const place = placeOf(html, "complete", "s");
  assert.ok(place.includes('<p class="summary">Per model · 1/1 comparable cases · 10 runs with skill, 10 without · 0 errors</p>'), "the summary line leaves the control's errors out");
  const mark = '<span class="errors-mark" title="A side has runs that errored, left out of its rate">errors</span>';
  assert.ok(place.includes(`1 of 9 false alarms${mark}</span>`));
  for (const id of [`detail-complete-sk-${H}-s--controls`, `detail-complete-sk-${H}-s-ctl`]) {
    assert.match(place, new RegExp(`id="${id}-errored" hidden><th scope="row">Errored</th><td class="stat" data-run="1" data-side="with">1</td><td class="stat" data-run="1" data-side="without">0</td>`), id);
  }
});

test("a skills version whose outcome cases are all controls: not measured in All cases and the summary line, no card point there, its control rows as usual", () => {
  const H = "a".repeat(40), J = "b".repeat(40);
  const data = loadData(pyDb(madeDb([
    run(1, "m", { hash: H }), run(2, "m", { hash: J }),
    complete(1, "s", "fault", 10, 9, 0, "with", undefined, 0), complete(1, "s", "fault", 10, 2, 0, "without", undefined, 0),
    complete(1, "s", "ctl", 10, 10, 0, "with", undefined, 1), complete(1, "s", "ctl", 10, 10, 0, "without", undefined, 1),
    complete(2, "s", "ctl", 10, 9, 0, "with", undefined, 1), complete(2, "s", "ctl", 10, 10, 0, "without", undefined, 1),
    follow(1, "s", "fault", 3, 3, 0, 1), follow(2, "s", "ctl", 3, 3, 0, 1),
  ].join("\n"))));
  const html = renderPage(data, `sk-${J}`, "s");
  const place = placeOf(html, "complete", "s");
  assert.deepEqual(sidesOf(cells(html), { run: 2, skill: "s", case: "" }), ["not measured", "not measured"]);
  assert.ok(!place.includes("not run"), "the run ran: not not run");
  assert.ok(place.includes('<p class="summary">Per model · not measured</p>'), place.match(/<p class="summary">.*?<\/p>/));
  assert.deepEqual(tableRows(place), ["All cases", "Controls", "ctl+control"]);
  assert.deepEqual(sidesOf(cells(html), { figure: "controls", run: 2, skill: "s", case: "" }), ["90% 1 of 10 false alarms", "100% 0 of 10 false alarms"]);
  assert.deepEqual(sidesOf(cells(html), { run: 2, skill: "s", case: "ctl", control: 1 }), ["90% 1 of 10 false alarms", "100% 0 of 10 false alarms"]);
  const card = skillCard(data, "s");
  for (const k of ["complete", "complete-with"]) {
    assert.deepEqual(card[k].slots.map((s) => s.version), [`sk-${H}`, `sk-${J}`]);
    assert.deepEqual(card[k].series.flatMap((l) => l.points.map((p) => p.run)), [1], `${k}: run 1's point alone`);
  }
  assert.deepEqual(card.follow.series.flatMap((l) => l.points.map((p) => p.run)), [1, 2], "the follow rate counts controls as any case");
  assert.match(html, /<a class="card" href="#complete-s" data-skill="s">/);
  app.setLang("zh-TW");
  try {
    const zh = placeOf(renderPage(data, `sk-${J}`, "s"), "complete", "s");
    assert.ok(zh.includes('<p class="summary">每個模型 · 未量測</p>'));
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
  const page = renderPage(none, `sk-${H}`);
  assert.equal(renderPage(marked, `sk-${H}`), page);
  assert.equal(renderPage(zero, `sk-${H}`), page);
  assert.ok(!page.includes("Controls"));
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
const suiteSectionOf = (html, id) => (html.match(new RegExp(`<section id="${id}">[\\s\\S]*?</section>`)) || [""])[0];
const SKILL_SECTIONS = ["skills", "complete", "follow", "runs"];

test("suite rows are kept apart at load: no suite in the skill report's cards, tables or picker, and its figures its skills' rows alone", () => {
  const data = loadData(pyDb(suiteDb()));
  assert.ok(data.complete.every((r) => r.suite == null) && data.complete.length > 0);
  assert.deepEqual([...new Set(data.suites.map((r) => r.suite))].sort(), ["flow", "pair"]);
  const html = renderPage(data);
  assert.deepEqual(cardSkills(html).map((c) => c.skill), ["s"], "a card for the skill alone");
  for (const id of SKILL_SECTIONS) {
    assert.doesNotMatch(suiteSectionOf(html, id), /flow|pair|turns|ctl/, `${id}: no suite or suite case`);
  }
  assert.deepEqual(app.blockAt(data).skills, ["s"]);
  assert.deepEqual(optionsOf(html, "version"), [`sk-${SH}`], "the skill picker: the skills version alone");
  assert.equal(skillCard(data, "flow").complete, null, "no skill card series of a suite");
  const cs = cells(sectionOf(html, "complete"));
  assert.ok(cs.every((c) => c.skill === "s"));
  // Every run's All cases: 90% with the skill, 30% without, as its skill's rows say.
  for (const id of [3, 4, 5]) assert.deepEqual(sidesOf(cs, { run: id, skill: "s", case: "" }), ["90% ▲ 60 pp", "30%"]);
});

test("a change in suites_hash alone adds no slot to a skill card and no entry to the skill picker", () => {
  const data = loadData(pyDb(suiteDb()));
  assert.equal(new Set(data.runs.map((r) => r.suites_hash)).size, 3);
  const card = skillCard(data, "s");
  for (const series of [card.complete, card["complete-with"], card.follow]) {
    assert.deepEqual(series.slots.map((x) => x.version), [`sk-${SH}`], "one slot, the skills version");
  }
  assert.deepEqual(app.versionsOf(data.runs).map((b) => b.version), [`sk-${SH}`]);
  assert.deepEqual(optionsOf(renderPage(data), "version"), [`sk-${SH}`]);
});

test("a run whose only shortfall is a suite case: not partial in the skill report, not passed over, no badge, not in its partial list; named in the suite area's", () => {
  const data = loadData(pyDb(suiteDb()));
  const html = renderPage(data);
  assert.deepEqual(app.blockAt(data).runs.map((r) => r.id), [3, 4, 5], "run 3 shown for model a, not the older run 1");
  for (const kind of ["complete", "follow"]) {
    assert.doesNotMatch(sectionOf(html, kind), /data-partial|partial-mark/, `${kind}: no partial badge`);
    headOf(html, kind, 3, { model: "a", vendor: "claude", cli: "2.1.314 (Claude Code)", partial: 0 });
  }
  assert.ok(!html.includes('<section id="partial">'), "no skill partial report");
  assert.deepEqual(app.partialReport(data, app.blockAt(data)), []);
  assert.doesNotMatch(suiteSectionOf(html, "skills"), /class="pt [^"]*partial/, "no hollow point on a skill card");
  const listed = suiteSectionOf(html, "suite-partial");
  assert.match(listed, /<h2>Suite partial report @ <code[^>]*>sk-ddddddd · su-2222222<\/code><\/h2>/);
  assert.deepEqual([...listed.matchAll(/<tr class="partial-row" data-run="(\d+)"/g)].map((m) => m[1]), ["3"]);
  assert.match(listed, /<tr data-rate="complete" data-skill="flow" data-case="turns"><td>Complete rate<\/td><td>flow<\/td><td>turns<span class="sub" data-side="with">With the skill<\/span><\/td><td>2 of 10<\/td>/);
  assert.equal([...listed.matchAll(/<tr data-rate=/g)].length, 1, "the short case alone");
  assert.match(listed, /<th scope="col">Suite<\/th>/);
  // The suite area's own badge on run 3, and the runs table's Suites column with it.
  assert.match(suiteSectionOf(html, "suite-complete"), /data-run="3" data-partial="1">/);
  const row = html.match(/<tr data-run="3">([\s\S]*?)<\/tr>/)[1];
  assert.match(row, /<td><code title="2{40}">su-2222222<\/code><span class="partial-mark"/);
});

test("with no suite row the suite area is hidden and the page as it was: the same as a database without the suite columns", () => {
  const file = suiteDb({ suiteRows: false });
  const html = pageOf(file);
  for (const id of ["suites", "suite-complete", "suite-partial"]) assert.ok(!html.includes(`id="${id}"`), id);
  assert.ok(!html.includes('id="suite-version"'));
  const before = path.join(TMP, `nosuite${++made}.db`);
  execFileSync("python3", ["-c", `import sqlite3, sys
src = sqlite3.connect(sys.argv[1]); dst = sqlite3.connect(sys.argv[2]); src.backup(dst); src.close()
for t, c in [("benchmark_runs", "suites_hash"), ("benchmark_runs", "suites_partial"), ("complete_results", "suite")]:
    dst.execute(f"ALTER TABLE {t} DROP COLUMN {c}")
dst.commit(); dst.close()`, file, before]);
  assert.equal(html, pageOf(before));
  assert.deepEqual(runHeaders(html).map((m) => m[0]), RUN_HEADERS, "no Suites column");
});

test("the suite area: a card per suite by suites version with the set and without any skill, its table with the gap, All cases and Controls rows, and its picker of the pairs with suite rows, in both languages", () => {
  const data = loadData(pyDb(suiteDb()));
  for (const lang of ["en", "zh-TW"]) {
    app.setLang(lang);
    try {
      const L = lang === "en"
        ? { title: "Suites", rate: "Suite complete rate", set: "Set", none: "No skill", head: "Suite and case", all: "All cases", controls: "Controls",
          picker: "Suites version", withSet: "Complete rate with the whole set", without: "Complete rate without any skill", gap: (n) => `▲ ${n} pp`, runs: (n) => `${n} runs` }
        : { title: "Suites", rate: "Suite 完成率", set: "整組", none: "無 skill", head: "Suite 與 case", all: "所有 case", controls: "對照組",
          picker: "Suites 版本", withSet: "完成率（載入整組 skill）", without: "完成率（不載入任何 skill）", gap: (n) => `▲ ${n} 百分點`, runs: (n) => `${n} 次 run` };
      const html = renderPage(data);
      const area = html.slice(html.indexOf('<section id="suites">'));
      assert.ok(html.indexOf('<section id="suites">') > html.indexOf('<section id="follow">'), "after the skill report");
      assert.ok(html.indexOf('<section id="suites">') < html.indexOf('<section id="runs">'));
      // A card per suite, each charting both pairs, a line per model on each side.
      const cardsHtml = suiteSectionOf(html, "suites");
      assert.match(cardsHtml, new RegExp(`<h2>${L.title}</h2>`));
      const cardList = [...cardsHtml.matchAll(/<a class="card suite" href="([^"]+)" data-suite="([^"]+)"/g)].map((m) => [m[2], m[1]]);
      assert.deepEqual(cardList, [["flow", "#suite-flow"], ["pair", "#suite-pair"]]);
      assert.ok(cardsHtml.includes(L.withSet) && cardsHtml.includes(L.without), "the key names both lines");
      assert.ok(!cardsHtml.includes('data-rate="follow"'), "no follow rate");
      const view = app.suiteView(data);
      const card = skillCard(view, "flow");
      assert.deepEqual(card.complete.slots.map((x) => x.version), [`sk-${SH}/su-${S1}`, `sk-${SH}/su-${S2}`]);
      const pts = (series) => series.series.map((x) => [x.label, x.points.map((p) => [p.run, Math.round(p.value * 100), p.partial])]);
      assert.deepEqual(pts(card["complete-with"]), [["a (Claude Code)", [[1, 60, false], [3, 100, true]]], ["b (Codex)", [[2, 70, false], [4, 80, false]]]]);
      assert.deepEqual(pts(card.complete), [["a (Claude Code)", [[1, 50, false], [3, 40, true]]], ["b (Codex)", [[2, 50, false], [4, 50, false]]]]);
      // Its picker: the pairs with suite rows, newest first, not S3's.
      assert.deepEqual(optionsOf(area, "suite-version"), [`sk-${SH}/su-${S2}`, `sk-${SH}/su-${S1}`]);
      assert.match(area, new RegExp(`<label>${L.picker} <select id="suite-version">`));
      // The chosen suite's table at the newest pair: runs 3 and 4, a Set and a No skill column each.
      const table = suiteSectionOf(html, "suite-complete");
      assert.match(table, new RegExp(`<h2>${L.rate} @ <code[^>]*>sk-ddddddd · su-2222222</code></h2>`));
      assert.match(table, new RegExp(`<th scope="col">${L.head}</th>`));
      const flowPlace = table.split('<div class="skill-block" ').find((x) => x.startsWith('data-skill="flow"'));
      assert.equal([...flowPlace.matchAll(new RegExp(`data-side="with">${L.set}</th>`, "g"))].length, 2);
      assert.equal([...flowPlace.matchAll(new RegExp(`data-side="without">${L.none}</th>`, "g"))].length, 2);
      assert.ok(!flowPlace.split(">")[0].includes("hidden"), "the first suite shown");
      assert.ok(table.includes('<div class="skill-block" data-skill="pair" hidden>'));
      const cs = cells(flowPlace);
      // Run 3's set side is short, 2 runs to run 4's 10: each All cases cell says its own.
      assert.deepEqual(sidesOf(cs, { run: 3, skill: "flow", case: "" }), [`100% ${L.gap(60)} ${L.runs(2)}`, "40%"]);
      assert.deepEqual(sidesOf(cs, { run: 4, skill: "flow", case: "" }), [`80% ${L.gap(30)} ${L.runs(10)}`, "50%"]);
      assert.deepEqual(sidesOf(cs, { run: 3, skill: "flow", case: "turns" }), [`100% ${L.gap(60)}`, "40%"]);
      // All cases first, then Controls, then the case, then the control's own row, kept out of the gap.
      const rowsAt = [`>${L.all}</th>`, `>${L.controls}</button>`, ">turns</button>", ">ctl</button>"].map((x) => flowPlace.indexOf(x));
      assert.ok(rowsAt.every((x, i) => x > 0 && (i === 0 || x > rowsAt[i - 1])), `row order ${rowsAt}`);
      const ctl = cellOf(cs, { figure: "controls", run: 3, skill: "flow", case: "", side: "with" });
      assert.match(ctl.text, /^90% /);
      assert.ok(!/pp|百分點/.test(ctl.text), "no gap on Controls");
      assert.ok(![...html.matchAll(/data-url="([^"]*)"/g)].some((m) => /flow|pair/.test(m[1])), "no grader link points at a suite case");
      // Another pair chosen: the older one, runs 1 and 2, and pair's table shown when chosen.
      const older = renderPage(data, undefined, undefined, `sk-${SH}/su-${S1}`, "pair");
      const olderTable = suiteSectionOf(older, "suite-complete");
      assert.match(olderTable, /su-1111111<\/code><\/h2>/);
      assert.ok(olderTable.includes('<div class="skill-block" data-skill="pair">'));
      assert.deepEqual(sidesOf(cells(olderTable), { run: 1, skill: "pair", case: "" }), [`70% ${L.gap(10)}`, "60%"]);
      assert.ok(!older.includes('<section id="suite-partial">'), "no suite run partial at S1");
    } finally { app.setLang("en"); }
  }
});

fs.rmSync(TMP, { recursive: true, force: true });
console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
