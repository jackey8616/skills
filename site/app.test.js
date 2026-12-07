// Offline tests of the dashboard's empty page, run by hand: node site/app.test.js
// Until the dashboard's own piece, site/ shows an empty page saying there is
// no data yet: this checks what it says, from the committed bench.db's count
// of benchmark runs, and that index.html shows nothing else.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const { execFileSync } = require("node:child_process");
const { statusText, countRuns } = require("./app.js");

let passed = 0;
let failed = 0;
function test(name, fn) {
  try {
    fn();
    passed++;
    console.log(`  ok   ${name}`);
  } catch (e) {
    failed++;
    console.log(`  FAIL ${name}\n       ${e.message.split("\n").join("\n       ")}`);
  }
}

// A stand-in for a sql.js database: its exec's result, or a throw for no table.
const fakeDb = (count) => ({
  exec(sql) {
    assert.equal(sql, "SELECT count(*) FROM benchmark_runs");
    if (count === null) throw new Error("no such table: benchmark_runs");
    return [{ columns: ["count(*)"], values: [[count]] }];
  },
});

test("no benchmark run: the page says there is no data yet", () => {
  assert.equal(statusText(countRuns(fakeDb(0))), "No data yet: no benchmark run is recorded.");
});
test("a database with no benchmark_runs table says the same", () => {
  assert.equal(countRuns(fakeDb(null)), null);
  assert.match(statusText(countRuns(fakeDb(null))), /^No data yet/);
});
test("benchmark runs recorded: the page counts them and still shows no data", () => {
  assert.match(statusText(countRuns(fakeDb(1))), /^No data shown yet: 1 benchmark run is recorded/);
  assert.match(statusText(countRuns(fakeDb(3))), /^No data shown yet: 3 benchmark runs are recorded/);
});
test("on the committed bench.db, the page says how many benchmark runs it holds and shows none", () => {
  const count = Number(execFileSync("python3", ["-c",
    "import sqlite3, sys; print(sqlite3.connect(sys.argv[1]).execute('select count(*) from benchmark_runs').fetchone()[0])",
    path.join(__dirname, "bench.db")]).toString().trim());
  const text = statusText(count);
  assert.match(text, /^No data/);
  if (count) assert.match(text, new RegExp(`\\b${count} benchmark runs? (is|are) recorded`));
});
test("index.html shows only the heading and the status line, which app.js fills in", () => {
  const html = fs.readFileSync(path.join(__dirname, "index.html"), "utf8");
  assert.match(html, /<p id="status"[^>]*>/);
  assert.doesNotMatch(html, /<section|<table|<select/);
});

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
