// The benchmark dashboard, until its own piece: an empty page that says there
// is no data yet. It reads bench.db in the browser and counts its benchmark
// runs, so the page says how many are recorded once there are some; the
// charts and tables that show them, the complete rate first and then the
// follow rate, come later.
"use strict";

// The same version as sql-wasm.js in index.html.
const WASM = { url: "https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/sql-wasm.wasm", integrity: "sha384-6ZuuATBQILaZsPJlJK3qnWdqkbq+uewAZt7SZG+qToG8hZJu8u88xg2ipZi99uOA" };

// What the page says, given how many benchmark runs bench.db holds, or null
// when it holds no benchmark_runs table at all.
function statusText(count) {
  if (!count) return "No data yet: no benchmark run is recorded.";
  return `No data shown yet: ${count} benchmark run${count === 1 ? " is" : "s are"} recorded, and the dashboard that shows them is still to come.`;
}

// The number of benchmark runs in a sql.js database, null without the table.
function countRuns(db) {
  try {
    const r = db.exec("SELECT count(*) FROM benchmark_runs");
    return r.length ? Number(r[0].values[0][0]) : 0;
  } catch (e) {
    return null;
  }
}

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

async function main() {
  const status = document.getElementById("status");
  try {
    status.textContent = statusText(countRuns(await load()));
  } catch (e) {
    status.textContent = "Couldn't load the database: " + e.message;
  }
}

// In a browser, fill the page in; under node, export the helpers for site/app.test.js.
if (typeof document !== "undefined") main();
else if (typeof module !== "undefined") module.exports = { statusText, countRuns };
