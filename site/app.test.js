// Offline tests of the dashboard, run by hand or by bench.test.sh: node site/app.test.js
// The page is built as an HTML string from the database, so these read what it
// shows, its figures and the points its charts are drawn from, and compare them
// with SQL queries: on the committed bench.db, and on made-up databases with
// bench.py's own schema. Python's sqlite3 stands in for sql.js, behind the same
// exec, so nothing is fetched.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const app = require("./app.js");
const { statusText, countRuns, loadData, renderPage, skillCard, latestRuns, compareBlocks, esc } = app;

const ROOT = path.join(__dirname, "..");
const COMMITTED = path.join(__dirname, "bench.db");

let passed = 0;
let failed = 0;
function test(name, fn) {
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
function run(id, model, { vendor = "claude", partial = 0, commit = "c".repeat(40), cli = "2.1.314 (Claude Code)" } = {}) {
  return `INSERT INTO benchmark_runs VALUES (${id}, '2026-12-0${id}T00:00:00Z', '${vendor}', '${model}', '${cli}', '${commit}', ${partial}, 'claude plugin eval', 'judge', 3, 10, 100, 50, 10, 60.0);`;
}
// A complete rate row: a side's, without the skill unless arm says with.
const complete = (id, skill, c, runs, reached, errors, arm = "without", cost = [1, 0, 1, 1.0]) =>
  `INSERT INTO complete_results VALUES (${id}, '${skill}', '${c}', '${arm}', ${runs}, ${reached}, ${errors}, ${cost.join(", ")}, ${runs - errors}, ${runs - errors});`;
const follow = (id, skill, c, runs, passes, errors, score) =>
  `INSERT INTO follow_results VALUES (${id}, '${skill}', '${c}', ${runs}, ${passes}, ${errors}, ${score == null ? "NULL" : score}, 1, 0, 1, 1.0, ${runs - errors}, ${runs - errors});`;
const grader = (id, skill, c, g, pos, runs, passes, weight = 1) =>
  `INSERT INTO graders VALUES (${id}, '${skill}', '${c}', '${g}', ${pos}, ${weight}, ${runs}, ${passes}, 'regex', '{}', 'what ${g} checks', NULL);`;

const pageOf = (file) => renderPage(loadData(pyDb(file)));

// The figure cells of a page: { figure, run, skill, case, grader, partial, text }.
function cells(html) {
  const out = [];
  const re = /<td class="fig[^"]*"((?: data-[a-z]+="[^"]*")+)>([\s\S]*?)<\/td>/g;
  for (let m; (m = re.exec(html));) {
    const a = {};
    for (const [, k, v] of m[1].matchAll(/data-([a-z]+)="([^"]*)"/g)) a[k] = v;
    out.push({ ...a, text: m[2].replace(/<[^>]*>/g, " ").replace(/\s+/g, " ").trim() });
  }
  return out;
}
const cellOf = (cs, o) => {
  const hit = cs.filter((c) => Object.entries(o).every(([k, v]) => c[k] === String(v)));
  assert.equal(hit.length, 1, `one cell for ${JSON.stringify(o)}, found ${hit.length}`);
  return hit[0];
};
const pct = (n, d) => (d > 0 ? `${Math.round((n / d) * 100)}%` : "–");
// A complete rate side's text in a cell, and the gap's text, as the page writes them.
const sideText = (name, reached, runs, errors) => `${name} ${pct(reached, runs - errors)} ${reached} reached / ${runs} runs · ${errors} errored`;
const NOT_MEASURED_WITH = "With the skill not measured";
const gapPts = (v) => { const n = Math.round(v * 100); return n > 0 ? `+${n} pts` : n < 0 ? `\u2212${-n} pts` : "0 pts"; };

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

// ---- The committed bench.db ------------------------------------------------------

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
  .map(([id, vendor, model, partial, sha]) => [String(id), { vendor, model, partial, commit: sha.slice(0, 7) }]));
const VENDOR = { claude: "Claude Code", codex: "Codex" };
const mark = (id) => (RUNS.get(String(id)).partial ? " partial" : "");
const detail = (kind, id, skill, c) => `detail-${kind}-${RUNS.get(String(id)).commit}-${skill}-${c}`;
const labels = () => [...new Set([...RUNS.values()].map((r) => `${r.model} (${VENDOR[r.vendor]})`))];
// complete_results, and what a complete rate cell or gap row shows from it:
// a run's case, or its skill with c "", each side and the gap, the mean over
// the shared cases, those with a run that didn't error on both sides.
const COMPLETE = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, arm, runs, reached, errors FROM complete_results")
  .map(([id, skill, c, arm, runs, reached, errors]) => ({ id, skill, c, arm, runs, reached, errors }));
const completeRows = (id, skill, c) => COMPLETE.filter((r) => r.id === Number(id) && r.skill === skill && (!c || r.c === c));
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
  const value = diffs.length ? gapPts(diffs.reduce((a, b) => a + b, 0) / diffs.length) : "–";
  return `${value}${rs.some((r) => r.errors > 0) ? " errors" : ""}${cases.length > 1 ? ` over ${diffs.length} of ${cases.length} cases` : ""}`;
}
function completeText(id, skill, c) {
  const rs = completeRows(id, skill, c);
  const side = (arm, name) => {
    const m = rs.filter((r) => r.arm === arm);
    return m.length ? sideText(name, sum(m, "reached"), sum(m, "runs"), sum(m, "errors")) : `${name} not measured`;
  };
  return `${side("with", "With the skill")} ${side("without", "Without the skill")} Gap ${gapOf(rs)}${mark(id)}`;
}

test("on the committed bench.db, the status line counts its benchmark runs", () => {
  const n = query(COMMITTED, "SELECT count(*) FROM benchmark_runs")[0][0];
  assert.equal(statusText(committed), `${n} benchmark run${n === 1 ? " is" : "s are"} recorded.`);
  assert.doesNotMatch(statusText(committed), /still to come/);
});
test("on the committed bench.db, every benchmark run is shown, the complete rate section before the follow rate", () => {
  const ids = query(COMMITTED, "SELECT id FROM benchmark_runs").map((r) => r[0]);
  assert.ok(ids.length >= 2);
  for (const id of ids) {
    assert.match(pageAt(id), new RegExp(`<tr data-run="${id}"`), `run ${id} in the runs table at its commit`);
    assert.ok(cs.some((c) => c.figure === "complete" && c.run === String(id)), `run ${id} in the complete rate`);
    assert.ok(cs.some((c) => c.figure === "follow" && c.run === String(id)), `run ${id} in the follow rate`);
  }
  const at = (id) => page.indexOf(`<section id="${id}">`);
  assert.ok(at("skills") >= 0 && at("skills") < at("complete") && at("complete") < at("follow") && at("follow") < at("runs"));
});
test("each benchmark run is labelled with its model, vendor, CLI version, commit and date, and every column is in the runs table", () => {
  for (const [id, vendor, model, cli, sha, date] of query(COMMITTED, "SELECT id, vendor, model, cli_version, commit_sha, started_at FROM benchmark_runs")) {
    assert.match(pageAt(id), new RegExp(`data-run="${id}"[^>]*><span class="model">${model} \\(${VENDOR[vendor]}\\)</span>${mark(id) ? '<span class="partial-mark"[^>]*>partial</span>' : ""}<span class="sub">#${id}, ${date.slice(0, 10)}, ${cli.replace(/[()]/g, "\\$&")}</span>`));
    assert.match(page, new RegExp(`<option value="${sha}"`));
  }
  const cols = query(COMMITTED, "SELECT name FROM pragma_table_info('benchmark_runs')").map((r) => r[0]);
  const head = page.match(/<table class="runs"><thead>([\s\S]*?)<\/thead>/)[1];
  const shown = [...head.matchAll(/<th scope="col" data-fields="([^"]*)">([^<]*)<\/th>/g)];
  assert.deepEqual(shown.map((m) => m[2]), ["#", "Started", "Model", "CLI", "Judge", "Runs per case", "Input", "Output", "Time"]);
  assert.deepEqual(shown.flatMap((m) => m[1].split(" ")).sort(), cols.filter((c) => c !== "commit_sha").sort(), "every column of benchmark_runs, each once, but the commit, the section's title");
});
test("the runs table writes each run as the rest of the page does: its time to the minute, tokens and time read, its commit in the title alone", () => {
  const file = madeDb([run(1, "a", { partial: 1, commit: "f".repeat(40) })].join("\n"));
  const html = pageOf(file);
  assert.match(html, /<section id="runs"><h2>Benchmark runs @ <code>fffffff<\/code><\/h2>/);
  const row = html.match(/<tr data-run="1" class="partial">([\s\S]*?)<\/tr>/)[1];
  const tds = [...row.matchAll(/<td>([\s\S]*?)<\/td>/g)].map((m) => m[1]);
  assert.deepEqual(tds, [
    "1",
    "2026-12-01 00:00 UTC",
    '<div class="run-model"><div>a<span class="sub">Claude Code</span></div><span class="partial-mark" title="A partial benchmark run: a run errored, or a case is short of its runs">partial</span></div>',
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
test("the committed runs: those recorded before the sides ran each case without the skill alone, those since ran each on both sides", () => {
  const arms = query(COMMITTED, "SELECT benchmark_run_id, group_concat(DISTINCT arm) FROM complete_results GROUP BY 1 ORDER BY 1");
  const before = arms.filter(([, a]) => a === "without").map(([id]) => id);
  assert.deepEqual(before, [1, 2, 3], "the runs recorded before the sides");
  for (const [id] of arms.filter(([, a]) => a !== "without")) {
    assert.ok(id > 3);
    assert.deepEqual(query(COMMITTED, `SELECT case_name FROM complete_results WHERE benchmark_run_id = ${id} GROUP BY 1 HAVING count(DISTINCT arm) < 2`), [],
      `run ${id}: every case on both sides`);
  }
});
test("each case with an outcome check: each side's reached, runs and errors and the gap, a past run's with-skill side and gap not measured", () => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name FROM complete_results GROUP BY 1, 2, 3");
  assert.ok(rs.length);
  for (const [id, skill, c] of rs) {
    assert.equal(cellOf(cs, { figure: "complete", run: id, skill, case: c }).text, completeText(id, skill, c));
  }
  assert.equal(cellOf(cs, { figure: "complete", run: 2, skill: "review-loop", case: "i18n-check-gets-fixed" }).text,
    "With the skill not measured Without the skill 100% 10 reached / 10 runs · 0 errored Gap not measured");
});
test("each skill's complete rate pools each side over its cases, sum(reached) / sum(runs - errors), and its gap is the shared cases' mean", () => {
  for (const [id, skill] of query(COMMITTED, "SELECT benchmark_run_id, skill FROM complete_results GROUP BY 1, 2")) {
    assert.equal(cellOf(cs, { figure: "complete", run: id, skill, case: "" }).text, completeText(id, skill, ""));
  }
});
test("each case shows its follow rate score and its runs passing every grader, as follow_results holds them", () => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, runs, passes, errors, score FROM follow_results");
  assert.ok(rs.length);
  for (const [id, skill, c, runs, passes, errors, score] of rs) {
    const cell = cellOf(cs, { figure: "follow", run: id, skill, case: c });
    assert.equal(cell.text, `${score == null ? "–" : `${Math.round(score * 100)}%`} score${mark(id)} ` +
      `${pct(passes, runs - errors)} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`);
  }
});
test("each skill's follow rate: the mean of its cases' scores, and its passes pooled", () => {
  for (const [id, skill, runs, passes, errors, score] of query(COMMITTED,
    "SELECT benchmark_run_id, skill, sum(runs), sum(passes), sum(errors), avg(score) FROM follow_results GROUP BY 1, 2")) {
    assert.equal(cellOf(cs, { figure: "follow", run: id, skill, case: "" }).text, `${score == null ? "–" : `${Math.round(score * 100)}%`} score${mark(id)} ` +
      `${pct(passes, runs - errors)} passed every grader: ${passes} passed / ${runs} runs · ${errors} errored`);
  }
});
test("a case's detail lists each grader's passes of its runs, as graders holds them, in position order", () => {
  const rs = query(COMMITTED, "SELECT benchmark_run_id, skill, case_name, grader, runs, passes FROM graders");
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
});
function uniqOrder(xs) { return [...new Set(xs)]; }
test("a case's detail is rows of the same table under the case, hidden until its button opens them: its graders, then its tokens and time per run, cached and in all", () => {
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
  assert.doesNotMatch(page, /<details>|<summary>|<table class="graders"/, "no table inside the table, so no header of its own");
});
test("on the committed bench.db, every id on the page is its own, and every id a case's button names is a row, at every commit", () => {
  for (const one of pages) {
    const ids = [...one.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
    assert.deepEqual(ids.filter((x, i) => ids.indexOf(x) !== i), [], "no id twice");
    for (const [, list] of one.matchAll(/aria-controls="([^"]+)"/g)) {
      for (const x of list.split(" ")) assert.ok(ids.includes(x), x);
    }
  }
});
test("token counts: as counted under a thousand, in Ktokens from a thousand, in Mtokens from a million, never 1000.0 Ktokens", () => {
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
// A detail row's cell for a run: its text, tags and the partial mark left out.
function statCell(rid, run) {
  const row = all.match(new RegExp(`<tr class="detail stat-row[^"]*" id="${rid}" hidden>([\\s\\S]*?)</tr>`));
  assert.ok(row, rid);
  const cell = row[1].match(new RegExp(`<td class="stat[^"]*" data-run="${run}">([\\s\\S]*?)</td>`));
  assert.ok(cell, `${rid}, run ${run}`);
  return cell[1].replace(/<span class="partial-mark"[^>]*>partial<\/span>/g, "").replace(/<br>/g, " | ").replace(/<[^>]*>/g, "");
}
const t = (v) => (v == null || Number.isNaN(v) ? "–" : v >= 999950 ? `${(v / 1e6).toFixed(2)} Mtokens` : v >= 1000 ? `${(v / 1e3).toFixed(1)} Ktokens` : `${v} tokens`);
const dur = (sec) => (sec < 120 ? `${Math.round(sec)} s` : `${Math.floor(sec / 60)} min ${Math.round(sec % 60)} s`);
test("a case's detail: its tokens and time per run, its share of input cached, and in all, as each case's row holds them, the complete rate's per side", () => {
  for (const kind of ["complete", "follow"]) {
    const table = `${kind}_results`;
    for (const [id, skill, c, runs, input, cached, out, secs, usage, timed, arm] of query(COMMITTED,
      `SELECT benchmark_run_id, skill, case_name, runs, input_tokens, cached_input_tokens, output_tokens, duration_seconds, usage_runs, timed_runs, ${kind === "complete" ? "arm" : "NULL"} FROM ${table}`)) {
      const base = detail(kind, id, skill, c);
      const side = arm ? `-${arm}` : "";
      const from = usage !== runs || timed !== runs ? ` | tokens over ${usage} runs, time over ${timed}` : "";
      const per = (v) => (v == null || !usage ? null : Math.round(v / usage));
      assert.equal(statCell(`${base}-per-run${side}`, id), `In ${t(per(input))} · Out ${t(per(out))} · ${dur(secs / timed)}${from}`);
      assert.equal(statCell(`${base}-cache${side}`, id), input && cached != null ? `${Math.round((cached / input) * 100)}% of input tokens` : "–");
      assert.equal(statCell(`${base}-cost${side}`, id), `In ${t(input)} (${t(cached)} cached) · Out ${t(out)} | ${dur(secs)} over ${runs} runs`);
      if (arm === "without" && !completeRows(id, skill, c).some((r) => r.arm === "with")) {
        for (const row of ["per-run", "cache", "cost"]) assert.equal(statCell(`${base}-${row}-with`, id), "not measured");
      }
    }
  }
  assert.match(all, /In \d\.\d\d Mtokens \(/, "some case past a million, in Mtokens");
  assert.match(all, /In \d{3}\.\d Ktokens \(/, "some case under a million, in Ktokens");
  assert.doesNotMatch(all, /\d,\d{3} tokens/, "no count past a thousand written out");
});
test("a complete rate case's detail starts with its outcome on each side, then the gap, as complete_results holds them", () => {
  const order = (b) => ["outcome-with", "outcome-without", "gap", "per-run-with", "per-run-without", "cache-with", "cache-without",
    "cost-with", "cost-without"].map((x) => `${b}-${x}`).join(" ");
  for (const [id, skill, c] of query(COMMITTED, "SELECT benchmark_run_id, skill, case_name FROM complete_results GROUP BY 1, 2, 3")) {
    const base = detail("complete", id, skill, c);
    const rs = completeRows(id, skill, c);
    for (const arm of ["with", "without"]) {
      const r = rs.find((x) => x.arm === arm);
      assert.equal(statCell(`${base}-outcome-${arm}`, id), r ? `${r.reached} reached · ${r.runs - r.reached - r.errors} missed · ${r.errors} errored` : "not measured");
    }
    assert.equal(statCell(`${base}-gap`, id), gapOf(rs).replace(" errors", "errors"));
    const ids = all.match(new RegExp(`aria-controls="([^"]*)">${c}</button>`, "g"));
    assert.ok(ids.some((m) => m.includes(`"${order(base)}"`)), `${base}: the rows in order`);
  }
  const file = madeDb([run(1, "a"), complete(1, "s", "c1", 10, 6, 2), complete(1, "s", "c1", 10, 9, 0, "with")].join("\n"));
  const html = pageOf(file);
  const row = (suffix) => html.match(new RegExp(`id="detail-complete-[^"]*-s-c1-${suffix}" hidden>([\\s\\S]*?)</tr>`))[1];
  assert.match(row("outcome-without"), /<td class="stat" data-run="1">6 reached · 2 missed · 2 errored<\/td>/);
  assert.match(row("outcome-with"), /<td class="stat" data-run="1">9 reached · 1 missed · 0 errored<\/td>/);
  assert.match(row("gap"), /<td class="stat" data-run="1">\+15 pts<span class="errors-mark"[^>]*>errors<\/span><\/td>/);
  assert.match(row("outcome-with"), /<th scope="row">Outcome, with the skill<\/th>/);
  assert.match(row("outcome-without"), /<th scope="row">Outcome, without the skill<\/th>/);
  assert.doesNotMatch(page, /detail-follow-[^"]*-outcome/, "the follow rate has no outcome");
});
test("the skill cards: cold-read has the follow rate alone, test-first-code-review both, a line per model, a point per run", () => {
  // A model's runs, a point each: each ran at a commit of its own.
  const runsOf = (label) => [...RUNS.entries()].filter(([, r]) => `${r.model} (${VENDOR[r.vendor]})` === label).map(([id]) => Number(id));
  const withRuns = query(COMMITTED, "SELECT DISTINCT benchmark_run_id FROM complete_results WHERE arm = 'with' ORDER BY 1").map((r) => r[0]);
  const cold = skillCard(committed, "cold-read");
  assert.equal(cold.complete, null);
  assert.deepEqual(cold.follow.series.map((s) => s.label), labels());
  for (const s of cold.follow.series) assert.deepEqual(s.points.map((p) => p.run), runsOf(s.label));
  const tfcr = skillCard(committed, "test-first-code-review");
  for (const chart of [tfcr.complete, tfcr.follow]) {
    assert.deepEqual(chart.series.map((s) => s.label), labels());
    for (const s of chart.series) assert.deepEqual(s.points.map((p) => p.run), runsOf(s.label));
  }
  assert.deepEqual(tfcr["complete-with"].series.flatMap((s) => s.points.map((p) => p.run)).sort(), withRuns,
    "a point with the skill for each run that measured that side");
  const [reached, scored] = query(COMMITTED, "SELECT sum(reached), sum(runs - errors) FROM complete_results WHERE benchmark_run_id = 2 AND skill = 'test-first-code-review'")[0];
  assert.equal(tfcr.complete.series[1].points[0].value, reached / scored);
  const [passes, fscored] = query(COMMITTED, "SELECT sum(passes), sum(runs - errors) FROM follow_results WHERE benchmark_run_id = 1 AND skill = 'test-first-code-review'")[0];
  assert.equal(tfcr.follow.series[0].points[0].value, passes / fscored);
  const card = page.match(/<a class="card" href="#complete-test-first-code-review"[\s\S]*?<\/a>/)[0];
  assert.equal((card.match(/<svg /g) || []).length, 1, "one chart holds both rates");
  assert.equal((card.match(/<path d="[^"]*" class="pt complete( partial)?"/g) || []).length, RUNS.size, "a triangle per model for the complete rate");
  assert.equal((card.match(/class="pt complete-with( partial)?"/g) || []).length, withRuns.length, "a downward triangle per run that measured the skill's side");
  assert.equal((card.match(/<rect [^>]*class="pt follow/g) || []).length, RUNS.size, "a square per model for the follow rate");
  assert.doesNotMatch(card, /<rect [^>]*class="pt complete"|<path d="[^"]*" class="pt follow"|<circle/);
  assert.doesNotMatch(card.replace(/<title>[\s\S]*?<\/title>|aria-label="[^"]*"|data-tip="[^"]*"/g, ""), /Complete rate|Follow rate/, "no rate named on the card itself");
  const [r2, s2, e2] = query(COMMITTED, "SELECT sum(reached), sum(runs - errors), sum(errors) FROM complete_results WHERE benchmark_run_id = 2 AND skill = 'test-first-code-review'")[0];
  assert.ok(card.includes(`class="pt complete" data-run="2" data-tip="Complete rate without the skill ${Math.round((r2 / s2) * 100)}%\nclaude-opus-5-5 (Claude Code), #2 @ 04ac86b\n${r2} reached / ${s2} runs scored · ${e2} errored"`),
    "a point's pop-up gives its rate and counts");
  const coldCard = page.match(/<a class="card" href="#follow-cold-read"[\s\S]*?<\/a>/)[0];
  assert.doesNotMatch(coldCard, /class="pt complete"/);
  assert.match(coldCard, /class="pt follow"/);
});
test("the key above the cards names each model's colour, then each rate's shape, the complete rate first, without the skill then with it", () => {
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
});
test("each skill's rows sit in a group of their own in both rate sections, one skill shown at a time, the chosen card's", () => {
  for (const kind of ["complete", "follow"]) {
    const section = page.match(new RegExp(`<section id="${kind}">[\\s\\S]*?</section>`))[0];
    assert.match(section, /<div class="filter" hidden><p class="filter-text"><\/p><p class="filter-note note" hidden><\/p><\/div>/);
    assert.doesNotMatch(section, /show-all|Show all/, "no view of every skill at once");
    const table = kind === "complete" ? "complete_results" : "follow_results";
    for (const [skill, n] of query(COMMITTED, `SELECT skill, count(DISTINCT case_name) FROM ${table} GROUP BY skill`)) {
      // A group runs to the next group, or to the section's end: a case's detail holds tables of its own.
      const group = section.split('<tbody data-skill="').find((g) => g.startsWith(`${skill}">`));
      assert.ok(group, `${kind}: a group for ${skill}`);
      assert.equal((group.match(/<tr class="case">/g) || []).length, n, `${kind}: every case of ${skill} in its group`);
      assert.match(group, new RegExp(`id="${kind}-${skill}"`));
    }
  }
});
test("a skill with no outcome check: the complete rate section says it is not applicable", () => {
  assert.equal(app.notShownText("complete"), "Not applicable: none of this skill's cases has an outcome check.");
  const none = query(COMMITTED, "SELECT DISTINCT skill FROM follow_results WHERE skill NOT IN (SELECT skill FROM complete_results)").map((r) => r[0]);
  assert.ok(none.includes("cold-read"));
  const complete = page.match(/<section id="complete">[\s\S]*?<\/section>/)[0];
  for (const s of none) assert.doesNotMatch(complete, new RegExp(`<tbody data-skill="${s}">`), `${s} has no rows to show there`);
});
test("every skill in follow_results has a card, and each card leads to its skill in the rate sections", () => {
  const skills = query(COMMITTED, "SELECT DISTINCT skill FROM follow_results").map((r) => r[0]);
  for (const s of skills) {
    const m = page.match(new RegExp(`<a class="card" href="#([^"]+)" data-skill="${s}"`));
    assert.ok(m, `a card for ${s}`);
    assert.ok(page.includes(` id="${m[1]}"`), `its target ${m[1]}`);
    assert.ok(page.includes(` id="follow-${s}"`), `${s} in the follow rate`);
  }
});

test("on the committed bench.db, skills-replay, since removed, has its card and its follow rate rows at 04ac86b and at 4898a79, as follow_results holds them", () => {
  for (const short of ["04ac86b", "4898a79"]) {
    const sha = SHAS.find((x) => x.startsWith(short));
    assert.ok(sha, `a commit ${short}`);
    const html = renderPage(committed, sha);
    assert.match(html, /<a class="card" href="#[^"]+" data-skill="skills-replay"/, `${short}: its card`);
    const follow = html.match(/<section id="follow">[\s\S]*?<\/section>/)[0];
    assert.match(follow, /<tbody data-skill="skills-replay">/, `${short}: its rows`);
    const shown = [...follow.matchAll(/<th scope="col" class="run" data-run="(\d+)"/g)].map((m) => m[1]);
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
});

// ---- Made-up databases -----------------------------------------------------------

test("a partial run is marked beside its model's name and each rate, never in a case's detail rows, and a rate with errors shows its error count", () => {
  const file = madeDb([
    run(1, "a", { partial: 1 }),
    complete(1, "s", "c1", 10, 6, 2), follow(1, "s", "c1", 3, 1, 1, 0.5), grader(1, "s", "c1", "g1", 0, 2, 1),
  ].join("\n"));
  const html = pageOf(file);
  const mine = cells(html).filter((c) => c.run === "1");
  assert.ok(mine.length >= 5);
  const rates = mine.filter((c) => c.figure !== "grader");
  for (const c of rates) assert.equal(c.partial, "1", `${c.figure} ${c.case} marked partial`);
  // The follow rate's mark right after its rate; the complete rate's, which
  // shows two sides and the gap, after all three.
  for (const c of rates.filter((x) => x.figure === "follow")) assert.match(c.text, /^\d+% score partial /, `${c.case}: the mark right after the rate`);
  for (const c of rates.filter((x) => x.figure === "complete")) assert.match(c.text, / Gap [^ ]+( [^ ]+)? partial$/, `${c.case}: the mark after the gap`);
  assert.equal(cellOf(cells(html), { figure: "complete", case: "c1" }).text,
    "With the skill not measured Without the skill 75% 6 reached / 10 runs · 2 errored Gap not measured partial");
  assert.equal(cellOf(cells(html), { figure: "follow", case: "c1" }).text, "50% score partial 50% passed every grader: 1 passed / 3 runs · 1 errored");
  assert.equal(cellOf(cells(html), { figure: "grader", grader: "g1" }).text, "1/2 passed", "no mark in a grader's row");
  assert.doesNotMatch(html.match(/<tr class="detail stat-row[\s\S]*?<\/tr>/g).join(""), /partial-mark/, "no mark in a case's stat rows");
  assert.match(html, /<th scope="col" class="run" data-run="1" data-partial="1"><span class="model">a \(Claude Code\)<\/span><span class="partial-mark"[^>]*>partial<\/span><span class="sub">/);
  assert.match(html, /<tr data-run="1" class="partial"><td>1<\/td>/);
  assert.match(html, /<path d="[^"]*" class="pt complete partial" data-run="1"/);
  assert.match(html, /<rect [^>]*class="pt follow partial" data-run="1"/);
});
test("a rate with nothing to divide by shows – with its error count", () => {
  const file = madeDb([run(1, "a"), complete(1, "s", "c1", 3, 0, 3), follow(1, "s", "c1", 3, 0, 3, null)].join("\n"));
  const c = cells(pageOf(file));
  assert.equal(cellOf(c, { figure: "complete", case: "c1" }).text,
    "With the skill not measured Without the skill – 0 reached / 3 runs · 3 errored Gap not measured");
  assert.equal(cellOf(c, { figure: "follow", case: "c1" }).text, "– score – passed every grader: 0 passed / 3 runs · 3 errored");
});
test("a new run's complete rate: each case and skill shows with, without and the gap, with minus without, in points", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 0), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 8, 0), complete(1, "s", "c2", 10, 5, 0, "with"),
    complete(1, "s", "c3", 10, 4, 0), complete(1, "s", "c3", 10, 4, 0, "with"),
  ].join("\n"));
  const c = cells(pageOf(file));
  const cell = (k) => cellOf(c, { figure: "complete", run: 1, skill: "s", case: k }).text;
  assert.equal(cell("c1"), `${sideText("With the skill", 9, 10, 0)} ${sideText("Without the skill", 6, 10, 0)} Gap +30 pts`);
  assert.equal(cell("c2"), `${sideText("With the skill", 5, 10, 0)} ${sideText("Without the skill", 8, 10, 0)} Gap −30 pts`);
  assert.equal(cell("c3"), `${sideText("With the skill", 4, 10, 0)} ${sideText("Without the skill", 4, 10, 0)} Gap 0 pts`);
  // The skill's row pools each side over its cases; its gap is the mean of its shared cases' gaps.
  assert.equal(cell(""), `${sideText("With the skill", 18, 30, 0)} ${sideText("Without the skill", 18, 30, 0)} Gap 0 pts over 3 of 3 cases`);
  assert.equal(gapPts(0.3), "+30 pts");
  assert.deepEqual(app.gapFigure(loadData(pyDb(file)).complete.filter((r) => r.case_name === "c1")),
    { measured: true, value: 0.9 - 0.6, errors: false, cases: 1, shared: 1 });
});
test("#140's fixture: a skill's gap is the mean over the cases both sides scored, with how many of its cases those were, and none with none", () => {
  // Ten runs a case a side: A scored on both, B unable without the skill, C
  // unable with it. Both sides scored 20 of 30 runs, yet their pooled rates,
  // 8/20 and 16/20, would give -40 points.
  const A = [complete(1, "s", "A", 10, 6, 0), complete(1, "s", "A", 10, 8, 0, "with")];
  const BC = [complete(1, "s", "B", 10, 0, 10), complete(1, "s", "B", 10, 0, 0, "with"),
    complete(1, "s", "C", 10, 10, 0), complete(1, "s", "C", 10, 0, 10, "with")];
  const page3 = pageOf(madeDb([run(1, "a"), ...A, ...BC].join("\n")));
  const cell = (html, k) => cellOf(cells(html), { figure: "complete", run: 1, skill: "s", case: k }).text;
  assert.equal(cell(page3, ""), `${sideText("With the skill", 8, 30, 10)} ${sideText("Without the skill", 16, 30, 10)} Gap +20 pts errors over 1 of 3 cases`);
  assert.match(page3, /Gap <b>\+20 pts<span class="errors-mark"[^>]*>errors<\/span><span class="shared"> over 1 of 3 cases<\/span><\/b>/);
  assert.equal(cell(page3, "A"), `${sideText("With the skill", 8, 10, 0)} ${sideText("Without the skill", 6, 10, 0)} Gap +20 pts`);
  for (const k of ["B", "C"]) assert.match(cell(page3, k), /Gap – errors$/, `${k}: no gap of its own`);
  // Without A no case is shared: no gap, where the pooled rates gave -100.
  const file = madeDb([run(1, "a"), ...BC].join("\n"));
  assert.equal(cell(pageOf(file), ""), `${sideText("With the skill", 0, 20, 10)} ${sideText("Without the skill", 10, 20, 10)} Gap – errors over 0 of 2 cases`);
  assert.deepEqual(app.gapFigure(loadData(pyDb(file)).complete), { measured: true, value: null, errors: true, cases: 2, shared: 0 });
  // Each shared case weighs alike, however many of its runs scored: +100
  // over one scored run and 0 over ten average to +50.
  const weights = madeDb([run(1, "a"), complete(1, "s", "D", 10, 0, 9), complete(1, "s", "D", 10, 1, 9, "with"),
    complete(1, "s", "E", 10, 5, 0), complete(1, "s", "E", 10, 5, 0, "with")].join("\n"));
  assert.equal(app.gapFigure(loadData(pyDb(weights)).complete).value, 0.5);
});
test("the gap: each side over its own runs that didn't error, marked when a side has errors, and none when a side has only errors", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2), complete(1, "s", "c1", 10, 9, 0, "with"),
    complete(1, "s", "c2", 10, 6, 0), complete(1, "s", "c2", 10, 0, 10, "with"),
    complete(1, "s", "c3", 3, 0, 3), complete(1, "s", "c3", 3, 0, 3, "with"),
  ].join("\n"));
  const html = pageOf(file);
  const c = cells(html);
  const cell = (k) => cellOf(c, { figure: "complete", run: 1, skill: "s", case: k }).text;
  // 9/10 with, 6/8 without: +15 points, the without side's two errors marked.
  assert.equal(cell("c1"), `${sideText("With the skill", 9, 10, 0)} ${sideText("Without the skill", 6, 10, 2)} Gap +15 pts errors`);
  assert.match(html, /Gap <b>\+15 pts<span class="errors-mark" title="[^"]+">errors<\/span><\/b>/);
  // A side whose every run errored has no rate: no gap, only –, and the mark.
  assert.equal(cell("c2"), `${sideText("With the skill", 0, 10, 10)} ${sideText("Without the skill", 6, 10, 0)} Gap – errors`);
  assert.equal(cell("c3"), `${sideText("With the skill", 0, 3, 3)} ${sideText("Without the skill", 0, 3, 3)} Gap – errors`);
  assert.doesNotMatch(cell("c2"), /pts/);
});
test("a run with no row with the skill, past or one that lost that side: the with-skill side and the gap not measured", () => {
  const [C, D, E] = ["c", "d", "e"].map((x) => x.repeat(40));
  const file = madeDb([
    run(1, "a", { commit: C }), run(2, "a", { partial: 1, commit: D }), run(3, "a", { commit: E }),
    complete(1, "s", "c1", 10, 6, 0),
    complete(2, "s", "c1", 10, 7, 0),
    complete(3, "s", "c1", 10, 7, 0), complete(3, "s", "c1", 10, 9, 0, "with"),
  ].join("\n"));
  const data = loadData(pyDb(file));
  for (const [id, commit, partial] of [[1, C, ""], [2, D, " partial"]]) {
    const c = cells(renderPage(data, commit));
    assert.equal(cellOf(c, { figure: "complete", run: id, case: "c1" }).text,
      `${NOT_MEASURED_WITH} ${sideText("Without the skill", id === 1 ? 6 : 7, 10, 0)} Gap not measured${partial}`);
  }
  const card = skillCard(data, "s");
  assert.deepEqual(card["complete-with"].series[0].points.map((p) => [p.run, p.value]), [[3, 0.9]]);
  assert.deepEqual(card.complete.series[0].points.map((p) => p.run), [1, 2, 3]);
});
test("a new run's case detail: each side's outcome, the gap, and each side's tokens and time", () => {
  const file = madeDb([
    run(1, "a"),
    complete(1, "s", "c1", 10, 6, 2, "without", [5000, 1000, 400, 300.0]),
    complete(1, "s", "c1", 10, 9, 0, "with", [2000000, 1500000, 900, 1200.0]),
  ].join("\n"));
  const html = pageOf(file);
  const row = (suffix) => html.match(new RegExp(`id="detail-complete-[^"]*-s-c1-${suffix}" hidden><th scope="row">([^<]*)</th>([\\s\\S]*?)</tr>`));
  const text = (suffix) => row(suffix)[2].replace(/<span class="errors-mark"[^>]*>errors<\/span>/, " errors").replace(/<br>/g, " | ").replace(/<[^>]*>/g, "");
  assert.equal(text("outcome-with"), "9 reached · 1 missed · 0 errored");
  assert.equal(text("outcome-without"), "6 reached · 2 missed · 2 errored");
  assert.equal(text("gap"), "+15 pts errors");
  assert.equal(row("gap")[1], "Gap, with minus without");
  assert.equal(text("per-run-with"), "In 200.0 Ktokens · Out 90 tokens · 2 min 0 s");
  assert.equal(text("per-run-without"), "In 625 tokens · Out 50 tokens · 38 s | tokens over 8 runs, time over 8");
  assert.equal(text("cache-with"), "75% of input tokens");
  assert.equal(text("cache-without"), "20% of input tokens");
  assert.equal(text("cost-with"), "In 2.00 Mtokens (1.50 Mtokens cached) · Out 900 tokens | 20 min 0 s over 10 runs");
  assert.equal(text("cost-without"), "In 5.0 Ktokens (1.0 Ktokens cached) · Out 400 tokens | 5 min 0 s over 10 runs");
  assert.equal(row("per-run-with")[1], "Per run, with the skill");
  assert.equal(row("cost-without")[1], "In all, without the skill");
  assert.match(html, /<tr class="detail stat-row cost-row" id="detail-complete-[^"]*-s-c1-cost-with" hidden>/);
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
  assert.ok(svg.includes('class="pt complete-with" data-run="3" data-tip="Complete rate with the skill 90%\nb (Claude Code), #3 @ ddddddd\n9 reached / 10 runs scored · 0 errored"'));
  assert.ok(svg.includes('class="pt complete" data-run="3" data-tip="Complete rate without the skill 40%\nb (Claude Code), #3 @ ddddddd\n4 reached / 10 runs scored · 0 errored"'));
  assert.doesNotMatch(svg, /data-rate="gap"|Gap/, "the gap is not charted");
  assert.match(svg, /aria-label="[^"]*Complete rate with the skill, a \(Claude Code\): ccccccc #1 80%, ddddddd #2 70% partial/);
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
  assert.deepEqual(card.follow.slots.map((s) => [s.commit[0], s.runs.map((r) => r.id)]), [["c", [1, 2]], ["d", [4, 5]], ["e", [6]], ["f", [7, 8]]],
    "a slot per commit, oldest first, each model's latest run at it: a's run 4 at d, not 3");
  const [a, b] = card.follow.series;
  assert.equal(a.label, "a (Claude Code)");
  assert.deepEqual(a.points.map((p) => [p.run, p.commit[0], p.slot]), [[1, "c", 0], [4, "d", 1], [7, "f", 3]]);
  assert.deepEqual(a.segments.map((s) => s.map((p) => p.run)), [[1, 4], [7]], "run 6 at e lacks the skill: a gap");
  assert.deepEqual(b.points.map((p) => [p.run, p.slot, p.partial]), [[2, 0, false], [5, 1, true], [8, 3, false]]);
  assert.deepEqual(b.segments.map((s) => s.map((p) => p.run)), [[2, 5, 8]], "b has no run at e: its line goes on past it");
  assert.deepEqual(a.points.map((p) => p.value), [1 / 3, 1 / 3, 1 / 3]);
  assert.deepEqual(card.complete.series.map((s) => s.points.map((p) => [p.run, p.value])), [[[1, 0.5], [4, 1]], [[5, 0.2]]]);
  const svg = pageOf(file).match(/<a class="card" href="#complete-s"[\s\S]*?<\/a>/)[0];
  assert.match(svg, /<text [^>]*>ccccccc<\/text>/);
  assert.match(svg, /<text [^>]*text-anchor="end">fffffff<\/text>/);
  assert.doesNotMatch(svg, />#\d+<\/text>/, "no run number on the axis");
  assert.match(svg, /<path d="[^"]*" class="pt complete partial" data-run="5"/);
  assert.match(svg, /<rect [^>]*class="pt follow partial" data-run="5"/);
  assert.match(svg, /<rect [^>]*class="pt follow" data-run="2"/);
  assert.match(svg, /<path d="[^"]*" class="pt complete" data-run="1"/);
  assert.doesNotMatch(svg, /data-run="3"/, "a's earlier run at d isn't charted");
  // Two models at one commit sit a little apart.
  const xOf = (id) => Number(svg.match(new RegExp(`<rect x="([\\d.]+)"[^>]*class="pt follow[^"]*" data-run="${id}"`))[1]);
  assert.ok(xOf(2) - xOf(1) > 0 && xOf(2) - xOf(1) < 12, `${xOf(1)} ${xOf(2)}`);
  assert.match(svg, /data-tip="Follow rate \d+%\nb \(Claude Code\), #5 @ ddddddd, partial\n/);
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
  assert.deepEqual(app.commitsOf(data.runs).map((b) => [b.commit[0], b.runs.map((r) => r.id)]), [["d", [3, 6]], ["e", [5]], ["c", [1, 2, 4]]]);
  const runsIn = (html, kind) => [...html.match(new RegExp(`<section id="${kind}">[\\s\\S]*?</section>`))[0].matchAll(/<th scope="col" class="run" data-run="(\d+)"/g)].map((m) => m[1]);
  const rowsIn = (html) => [...html.match(/<table class="runs">[\s\S]*?<\/table>/)[0].matchAll(/<tr data-run="(\d+)"/g)].map((m) => m[1]);
  // By default the newest commit; the menu between the cards and the complete rate.
  const first = renderPage(data);
  const menu = first.match(/<div class="commit-pick">[\s\S]*?<\/div>/)[0];
  assert.deepEqual([...menu.matchAll(/<option value="(\w)\w*"( selected)?>([^<]*)<\/option>/g)].map((m) => [m[1], !!m[2], m[3]]), [
    ["d", true, "ddddddd · 2026-12-06 · 2 benchmark runs"], ["e", false, "eeeeeee · 2026-12-05 · 1 benchmark run"], ["c", false, "ccccccc · 2026-12-04 · 3 benchmark runs"],
  ]);
  assert.match(menu, new RegExp(`<a href="https://github.com/jackey8616/skills/commit/${"d".repeat(40)}">View on GitHub</a>`));
  const at = (id) => first.indexOf(id);
  assert.ok(at('<section id="skills">') < at('class="commit-pick"') && at('class="commit-pick"') < at('<section id="complete">'));
  assert.deepEqual(runsIn(first, "follow"), ["3", "6"]);
  assert.deepEqual(rowsIn(first), ["6", "3"], "the runs table: the runs at the commit");
  for (const [id, title] of [["complete", "Complete rate"], ["follow", "Follow rate"], ["runs", "Benchmark runs"]]) {
    assert.match(first, new RegExp(`<section id="${id}"><h2>${title} @ <code>ddddddd</code></h2>`));
  }
  // Another commit: each model's latest run at it, a's run 1 though its run 6 is newer.
  const c = renderPage(data, "c".repeat(40));
  assert.match(c, /<option value="c{40}" selected>/);
  assert.deepEqual(runsIn(c, "follow"), ["1", "2", "4"]);
  assert.deepEqual(rowsIn(c), ["4", "2", "1"]);
  assert.match(c, /<section id="follow"><h2>Follow rate @ <code>ccccccc<\/code><\/h2>/);
  for (const [id, cli] of [["1", "2.1.314 (Claude Code)"], ["2", "2.1.400 (Claude Code)"], ["4", "0.1.0"]]) {
    assert.match(c, new RegExp(`data-run="${id}"><span class="model">[^<]*</span><span class="sub">#${id}, [0-9-]+, ${cli.replace(/[()]/g, "\\$&")}</span>`));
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
const cardSkills = (html) => [...html.matchAll(/<a class="card" href="([^"]+)" data-skill="([^"]+)"/g)].map((m) => ({ skill: m[2], href: m[1] }));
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
  assert.match(cellOf(ec, { figure: "complete", run: 1, skill: "gone", case: "g1" }).text, /Without the skill 40%/);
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

test("on the committed bench.db, the Partial report lists each partial shown run's cases that errored or fell short, as the result tables hold them", () => {
  // Each partial run is shown at its own commit, beside the other runs there.
  const partial = query(COMMITTED, "SELECT id FROM benchmark_runs WHERE partial = 1 ORDER BY id").map((r) => r[0]);
  assert.ok(partial.includes(3));
  const commitOf = (id) => query(COMMITTED, `SELECT commit_sha FROM benchmark_runs WHERE id = ${id}`)[0][0];
  for (const id of partial) {
    const report = app.partialReport(committed, app.blockAt(committed, commitOf(id)));
    const { run, items } = report.find((p) => p.run.id === id);
    const others = query(COMMITTED, `SELECT id FROM benchmark_runs WHERE commit_sha = '${commitOf(id)}' AND id != ${id}`).map((r) => r[0]);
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
    assert.ok(items.length > 0, `partial run ${id} has cases that explain it`);
  }
  const three = pageAt(3);
  const section = three.match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  const at = (id) => three.indexOf(`<section id="${id}">`);
  assert.ok(at("follow") < at("partial") && at("partial") < at("runs"), "after the follow rate, before the runs table");
  const [skill, c, runs, errors, usage] = query(COMMITTED, "SELECT skill, case_name, runs, errors, usage_runs FROM follow_results WHERE benchmark_run_id = 3 AND errors > 0 ORDER BY skill, case_name LIMIT 1")[0];
  assert.ok(section.includes(`<tr data-rate="follow" data-skill="${skill}" data-case="${c}"><td>Follow rate</td><td>${skill}</td><td>${c}</td>` +
    `<td>${runs} of 3</td><td>${errors}</td><td>${usage} of ${runs}</td></tr>`));
});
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
  assert.match(outer, /^<section id="partial"><h2>Partial report @ <code>ccccccc<\/code><\/h2><p class="note">[^<]*<\/p><div class="scroll"><table class="partial-runs"><thead><tr><th scope="col">#<\/th><th scope="col">Model<\/th><th scope="col">Cases short<\/th><\/tr><\/thead>/);
  assert.deepEqual([...outer.matchAll(/<tr class="partial-row" data-run="(\d+)"><td>\d+<\/td><th scope="row"><button type="button" class="case-toggle" aria-expanded="false" aria-controls="partial-run-(\d+)">[\s\S]*?<\/th><td>(\d+)<\/td><\/tr><tr class="detail" id="partial-run-(\d+)" hidden><td colspan="3">/g)]
    .map((r) => [r[1], r[2], r[3], r[4]]), [["2", "2", "2", "2"], ["4", "4", "1", "4"]]);
  assert.match(outer, /<span class="run-model"><span>e<span class="sub">Claude Code<\/span><\/span><span class="partial-mark"[^>]*>partial<\/span><\/span>/);
  assert.match(outer, /id="partial-run-4" hidden><td colspan="3"><table class="partial-cases">[\s\S]*?<td>Complete rate<\/td><td>s<\/td><td>c1<span class="sub" data-side="without">Without the skill<\/span><\/td><td>10 of 10<\/td><td>1<\/td>/);
  assert.doesNotMatch(outer, /data-run="3"/, "a partial run at another commit isn't reported");
  const atD = renderPage(data, "d".repeat(40)).match(/<section id="partial">[\s\S]*?<\/section>/)[0];
  assert.match(atD, /<h2>Partial report @ <code>ddddddd<\/code><\/h2>/);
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
test("in Traditional Chinese the committed bench.db's page has the same figures, in Chinese, and no English of its own", () => {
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
    assert.equal(cellOf(zcs, { figure: "complete", run: id, skill, case: c }).text,
      `載入 skill 未量測 不載入 skill ${pct(reached, runs - errors)} 達成 ${reached} / 共 ${runs} 次 · 出錯 ${errors} 差距 未量測${mark(id) ? " 不完整" : ""}`);
    for (const w of ["<th scope=\"row\">結果（載入 skill）</th>", "<th scope=\"row\">差距（載入減不載入）</th>", "<th scope=\"row\">每次 run（不載入 skill）</th>"]) {
      assert.ok(zh.includes(w), w);
    }
    assert.ok(zh.includes(`達成\u00a0${reached} / 共\u00a0${runs}\u00a0次 · 出錯\u00a0${errors}`), "a count kept on the line of its label");
    for (const w of ["<h2>完成率 @ <code>04ac86b</code></h2>", "<h2>遵循率 @ <code>04ac86b</code></h2>", ">在 GitHub 上查看</a>", "\u00a0筆 benchmark run</option>", "<th scope=\"col\">Skill 與 case</th>", ">詳情</button>", "<th scope=\"row\">每次 run</th>",
      "<th scope=\"row\">總計</th>", ">開始時間</th>", "<h2>Benchmark run 紀錄 @ <code>04ac86b</code></h2>", ">關閉</button>", "<h2>不完整報告 @ <code>04ac86b</code></h2>", "<th scope=\"col\">回報 token 的 run</th>"]) assert.ok(zh.includes(w), w);
    const words = wordsOf(zh, committed);
    for (const w of ["reached", "missed", "errored", "passed", "score", "not run", "Per run", "Cached", "In all", "Outcome",
      "Skill and case", "all cases", "Details", "Close", "Commit is", "Started", "Model", "Judge", "Runs per case", "Input",
      "Output", "Time", "Complete rate", "Follow rate", "partial", "through", "over", "cached", "benchmark runs,", " min ", " s "]) {
      assert.ok(!words.includes(w), `"${w}" left in English`);
    }
    assert.equal(statusText(committed), `已記錄 ${RUNS.size} 次 benchmark run。`);
    assert.equal(app.notShownText("complete"), "不適用：這個 skill 沒有任何 case 具備 outcome check。");
    assert.equal(app.tokens(1234567), "1.23 Mtokens", "token units as written in English");
  } finally {
    app.setLang("en");
  }
  assert.equal(renderPage(committed), page, "back in English, the page is as it was");
});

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

fs.rmSync(TMP, { recursive: true, force: true });
console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
