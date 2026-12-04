// Reads bench.db with sql.js, in the browser, and draws the three views:
// pass rate per skill across periods, each skill's cases, and the periods.
// No build step: plain JS, sql.js from a pinned CDN URL, its WASM fetched
// from the same version with an SRI check.
"use strict";

// The same version as sql-wasm.js in index.html.
const WASM = { url: "https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/sql-wasm.wasm", integrity: "sha384-6ZuuATBQILaZsPJlJK3qnWdqkbq+uewAZt7SZG+qToG8hZJu8u88xg2ipZi99uOA" };
const REPO = "https://github.com/jackey8616/skills";
const SVG = "http://www.w3.org/2000/svg";

const $ = (id) => document.getElementById(id);
const pct = (v) => (v == null ? "–" : Math.round(v * 100) + "%");

function rows(db, sql, params) {
  const st = db.prepare(sql);
  if (params) st.bind(params);
  const out = [];
  while (st.step()) out.push(st.getAsObject());
  st.free();
  return out;
}

function el(tag, attrs, text) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  if (text != null) e.textContent = text;
  return e;
}

function svgEl(tag, attrs) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs || {})) e.setAttribute(k, v);
  return e;
}

function shortDate(iso) {
  return iso.slice(0, 10);
}

function periodLabel(p) {
  return `#${p.id} ${shortDate(p.started_at)}`;
}

// Tooltip
const tip = () => $("tip");
function showTip(evt, lines) {
  const t = tip();
  t.replaceChildren(...lines.map((l, i) => el(i === 0 ? "strong" : "div", {}, l)));
  t.hidden = false;
  const x = Math.min(evt.clientX + 12, window.innerWidth - t.offsetWidth - 8);
  const y = Math.max(evt.clientY - t.offsetHeight - 12, 8);
  t.style.left = x + "px";
  t.style.top = y + "px";
}
function hideTip() {
  tip().hidden = true;
}

function skillChart(periods, points) {
  // points: Map period_id -> rate. Periods with no rate for the skill are gaps.
  const W = 240, H = 110, L = 30, R = 8, T = 8, B = 18;
  const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
  const x = (i) => (periods.length === 1 ? (L + W - R) / 2 : L + (i * (W - L - R)) / (periods.length - 1));
  const y = (v) => T + (1 - v) * (H - T - B);
  for (const v of [0, 0.5, 1]) {
    svg.append(svgEl("line", { class: "gridline", x1: L, x2: W - R, y1: y(v), y2: y(v) }));
    const t = svgEl("text", { x: L - 4, y: y(v) + 3, "text-anchor": "end" });
    t.textContent = pct(v);
    svg.append(t);
  }
  if (periods.length) {
    for (const [i, p] of [[0, periods[0]], [periods.length - 1, periods[periods.length - 1]]]) {
      const t = svgEl("text", { x: x(i), y: H - 4, "text-anchor": periods.length === 1 ? "middle" : i === 0 ? "start" : "end" });
      t.textContent = shortDate(p.started_at);
      svg.append(t);
      if (periods.length === 1) break;
    }
  }
  let d = "";
  let pen = false;
  periods.forEach((p, i) => {
    const v = points.get(p.id);
    if (v == null) { pen = false; return; }
    d += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
    pen = true;
  });
  if (d) svg.append(svgEl("path", { class: "line", d }));
  periods.forEach((p, i) => {
    const v = points.get(p.id);
    if (v == null) return;
    svg.append(svgEl("circle", { class: "pt" + (p.partial ? " partial" : ""), cx: x(i), cy: y(v), r: 4 }));
    const hit = svgEl("circle", { class: "hit", cx: x(i), cy: y(v), r: 10 });
    const lines = [`${pct(v)} pass rate`, periodLabel(p), p.model, p.partial ? "partial period" : ""].filter(Boolean);
    hit.addEventListener("mousemove", (e) => showTip(e, lines));
    hit.addEventListener("mouseleave", hideTip);
    svg.append(hit);
  });
  const desc = periods.filter((p) => points.get(p.id) != null).map((p) => `${periodLabel(p)}: ${pct(points.get(p.id))}`).join("; ");
  svg.setAttribute("aria-label", "Pass rate by period. " + desc);
  return svg;
}

function drawSkills(db, periods, pick) {
  const rates = rows(db, "SELECT period_id, skill, AVG(score) AS rate FROM results GROUP BY period_id, skill");
  const bySkill = new Map();
  for (const r of rates) {
    if (!bySkill.has(r.skill)) bySkill.set(r.skill, new Map());
    bySkill.get(r.skill).set(r.period_id, r.rate);
  }
  const grid = $("skills");
  grid.replaceChildren();
  const skills = [...bySkill.keys()].sort();
  for (const s of skills) {
    const pts = bySkill.get(s);
    const last = [...periods].reverse().find((p) => pts.get(p.id) != null);
    const card = el("button", { class: "card", type: "button", "aria-pressed": "false", "data-skill": s });
    card.append(el("div", { class: "name" }, s));
    card.append(el("div", { class: "latest" }, last ? `latest ${pct(pts.get(last.id))}, ${periodLabel(last)}` : "no periods"));
    card.append(skillChart(periods, pts));
    card.addEventListener("click", () => pick(s));
    grid.append(card);
  }
  return skills;
}

const TYPE_LABEL = { llm: "LLM judge", regex: "regex", tool_used: "tool use" };

function targetLabel(t) {
  if (t && typeof t === "object") return t.path ? `file ${t.path}` : JSON.stringify(t);
  return { trace: "the run's trace", last_message: "the final reply", files: "the files left behind" }[t] || String(t);
}

// What a grader checks, from its config, as the case defines it.
function describeCheck(g) {
  let cfg;
  try { cfg = JSON.parse(g.config || "null"); } catch (e) { cfg = null; }
  if (!cfg) return null;
  const box = el("div", { class: "gcheck" });
  let pattern = null;
  if (g.type === "regex") {
    box.append(`Checks that ${targetLabel(cfg.target)} ${cfg.match === "not_contains" ? "doesn't match" : "matches"} a pattern`);
    pattern = cfg.pattern;
  } else if (g.type === "llm") {
    box.append(`Judged on ${targetLabel(cfg.focus || "trace")}`);
  } else if (g.type === "tool_used") {
    const range = cfg.min === cfg.max ? `${cfg.min}` : `${cfg.min ?? 0} to ${cfg.max ?? "any"}`;
    box.append(`Checks that ${cfg.tool} is called ${range} time${range === "1" ? "" : "s"}${cfg.input_match ? " with input matching a pattern" : ""}`);
    pattern = cfg.input_match;
  } else {
    return null;
  }
  if (pattern) {
    const d = el("details");
    d.append(el("summary", {}, "pattern"), el("code", {}, pattern + (cfg.flags ? `  (flags ${cfg.flags})` : "")));
    box.append(d);
  }
  return box;
}

function runsText(r) {
  return `${r.passes}/${r.runs} runs all passed${r.errors ? `, ${r.errors} errored` : ""}`;
}

function drawCases(db, periods, skill) {
  const res = rows(db, "SELECT period_id, case_name, runs, passes, errors, score FROM results WHERE skill = ? ORDER BY case_name", [skill]);
  const cases = [...new Set(res.map((r) => r.case_name))].sort();
  const cell = new Map(res.map((r) => [r.period_id + "\u0000" + r.case_name, r]));
  const cols = periods.filter((p) => res.some((r) => r.period_id === p.id));
  let graders = [];
  try {
    graders = rows(db, "SELECT * FROM graders WHERE skill = ? ORDER BY position", [skill]);
  } catch (e) {
    // A database written before graders were recorded has no such table.
  }

  const table = $("cases");
  table.replaceChildren();
  const head = el("tr");
  head.append(el("th", { scope: "col" }, "Case"));
  for (const p of cols) {
    const th = el("th", { scope: "col", class: "num", title: `${p.model}, ${p.started_at}` }, periodLabel(p));
    if (p.partial) th.append(" ", el("span", { class: "tag" }, "partial"));
    head.append(th);
  }
  table.appendChild(el("thead")).append(head);
  const body = table.appendChild(el("tbody"));
  const trs = new Map();
  const select = (c) => {
    for (const [name, tr] of trs) tr.setAttribute("aria-selected", String(name === c));
    drawCase(c);
  };
  for (const c of cases) {
    const tr = el("tr", { class: "case", tabindex: "0", "aria-selected": "false" });
    tr.append(el("th", { scope: "row" }, c));
    for (const p of cols) {
      const r = cell.get(p.id + "\u0000" + c);
      const td = el("td", { class: "cell" });
      if (r) {
        td.append(pct(r.score), el("br"), el("span", { class: "runs" }, runsText(r)));
      } else {
        td.textContent = "–";
        td.title = "no result in this period";
      }
      tr.append(td);
    }
    tr.addEventListener("click", () => {
      select(c);
      // Stacked on a narrow screen, the details sit below the table.
      if (matchMedia("(max-width: 760px)").matches) $("case-detail").scrollIntoView({ behavior: "smooth", block: "start" });
    });
    tr.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") { e.preventDefault(); select(c); }
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault();
        const i = cases.indexOf(c) + (e.key === "ArrowDown" ? 1 : -1);
        if (i >= 0 && i < cases.length) { trs.get(cases[i]).focus(); select(cases[i]); }
      }
    });
    trs.set(c, tr);
    body.append(tr);
  }
  const mean = el("tr");
  mean.append(el("th", { scope: "row" }, "Skill pass rate"));
  for (const p of cols) {
    const s = res.filter((r) => r.period_id === p.id && r.score != null);
    mean.append(el("td", { class: "cell" }, s.length ? pct(s.reduce((a, r) => a + r.score, 0) / s.length) : "–"));
  }
  body.append(mean);

  function drawCase(c) {
    const panel = $("case-detail");
    panel.replaceChildren();
    const latest = cols[cols.length - 1];
    const caseDir = `skills/${skill}/tests/evals/${c}`;
    const h = el("div", { class: "detail-head" });
    h.append(el("h3", {}, c));
    if (latest) h.append(el("a", { href: `${REPO}/tree/${latest.commit_sha}/${caseDir}`, title: `${caseDir} at ${latest.commit_sha.slice(0, 12)}` }, "case source"));
    panel.append(h);
    const mine = graders.filter((g) => g.case_name === c);
    const summary = el("dl", { class: "summary" });
    for (const p of cols) {
      const r = cell.get(p.id + "\u0000" + c);
      summary.append(el("dt", {}, periodLabel(p)));
      summary.append(el("dd", {}, r ? `${pct(r.score)} score, ${runsText(r)}` : "no result"));
    }
    panel.append(summary);
    if (!mine.length) {
      panel.append(el("p", { class: "note" }, "No grader results recorded for this case."));
      return;
    }
    // A grader's own fields come from its latest row: the case may have changed it since.
    const byName = new Map();
    for (const p of cols) for (const g of mine) if (g.period_id === p.id) byName.set(g.grader, g);
    const names = [...byName.values()].sort((x, y) => x.position - y.position).map((g) => g.grader);
    const gcell = new Map(mine.map((g) => [g.period_id + "\u0000" + g.grader, g]));
    const t = el("table", { class: "graders" });
    const hr = el("tr");
    hr.append(el("th", { scope: "col" }, "Grader"));
    for (const p of cols) hr.append(el("th", { scope: "col", class: "num" }, periodLabel(p)));
    t.appendChild(el("thead")).append(hr);
    const tb = t.appendChild(el("tbody"));
    for (const n of names) {
      const def = byName.get(n);
      const tr = el("tr");
      const th = el("th", { scope: "row", class: "grader" });
      const line = el("div", { class: "gname" });
      line.append(el("span", {}, n), " ", el("span", { class: "tag" }, TYPE_LABEL[def.type] || def.type || "grader"));
      if (def.weight != null && def.weight !== 1) line.append(" ", el("span", { class: "tag" }, `weight ${def.weight}`));
      const src = cols.length ? gcell.get(latest.id + "\u0000" + n) && latest : null;
      if (src) line.append(" ", el("a", { href: `${REPO}/blob/${src.commit_sha}/${caseDir}/graders/${n}.md`, class: "src" }, "source"));
      th.append(line);
      // Hard-wrapped lines join; blank lines stay paragraph breaks.
      if (def.description) th.append(el("p", { class: "gdesc" }, def.description.replace(/([^\n])\n(?!\n)/g, "$1 ")));
      const check = describeCheck(def);
      if (check) th.append(check);
      tr.append(th);
      for (const p of cols) {
        const g = gcell.get(p.id + "\u0000" + n);
        const td = el("td", { class: "cell" });
        if (g) {
          const count = el("div", { class: g.passes < g.runs ? "missed" : "" }, `${g.passes}/${g.runs} runs`);
          td.append(count);
          if (g.votes) {
            const v = el("div", { class: "votes", title: "The LLM judge's votes, P pass or F fail, for each run in order" });
            v.append("votes ");
            g.votes.split(" ").forEach((w, i) => {
              if (i) v.append(" ");
              const ok = (w.match(/P/g) || []).length > w.length / 2;
              v.append(el("span", { class: "vote" + (ok ? "" : " fail") }, w));
            });
            td.append(v);
          }
        } else {
          td.textContent = "–";
        }
        tr.append(td);
      }
      tb.append(tr);
    }
    panel.append(el("p", { class: "note" }, "How many of the period's runs passed each grader; bold, it missed in at least one run. An LLM judge votes several times a run and the majority decides."));
    panel.appendChild(el("div", { class: "scroll" })).append(t);
  }

  // Open the case that lost the most in the latest period, else the first.
  const last = cols[cols.length - 1];
  const worst = last ? cases.map((c) => cell.get(last.id + "\u0000" + c)).filter(Boolean).sort((x, y) => (x.score ?? 1) - (y.score ?? 1))[0] : null;
  if (cases.length) select(worst ? worst.case_name : cases[0]);
  else $("case-detail").replaceChildren();
}

function drawPeriods(db) {
  const ps = rows(db, `SELECT p.*, (SELECT COUNT(*) FROM results r WHERE r.period_id = p.id) AS cases,
    (SELECT AVG(score) FROM results r WHERE r.period_id = p.id) AS mean FROM periods p ORDER BY p.started_at DESC, p.id DESC`);
  const table = $("periods");
  table.replaceChildren();
  const head = el("tr");
  for (const [h, n] of [["#"], ["Date (UTC)"], ["Model"], ["claude --version"], ["Commit"], ["Runs / case", 1], ["Cases", 1], ["Mean score", 1], ["Cost", 1], ["Duration", 1], ["Status"]]) {
    head.append(el("th", { scope: "col", class: n ? "num" : "" }, h));
  }
  table.appendChild(el("thead")).append(head);
  const body = table.appendChild(el("tbody"));
  for (const p of ps) {
    const tr = el("tr");
    tr.append(el("td", {}, p.id));
    tr.append(el("td", {}, p.started_at.replace("T", " ").replace(/\.\d+Z$/, "")));
    tr.append(el("td", {}, p.model));
    tr.append(el("td", {}, p.claude_version));
    const c = el("td");
    c.append(el("a", { href: `${REPO}/commit/${p.commit_sha}`, title: p.commit_sha }, p.commit_sha.slice(0, 12)));
    tr.append(c);
    tr.append(el("td", { class: "num" }, p.runs_per_case));
    tr.append(el("td", { class: "num" }, p.cases));
    tr.append(el("td", { class: "num" }, pct(p.mean)));
    tr.append(el("td", { class: "num" }, p.cost_usd == null ? "–" : "$" + p.cost_usd.toFixed(2)));
    tr.append(el("td", { class: "num" }, p.duration_seconds == null ? "–" : Math.round(p.duration_seconds / 60) + " min"));
    const st = el("td");
    st.append(p.partial ? el("span", { class: "tag" }, "partial") : "complete");
    tr.append(st);
    body.append(tr);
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
  const status = $("status");
  let db;
  try {
    db = await load();
  } catch (e) {
    status.textContent = "Couldn't load the database: " + e.message;
    return;
  }
  const periods = rows(db, "SELECT * FROM periods ORDER BY started_at, id");
  $("periods-section").hidden = false;
  drawPeriods(db);
  if (!periods.length) {
    status.textContent = "No periods recorded yet. Run one with python3 bench/bench.py period --model <id>.";
    return;
  }
  const complete = periods.filter((p) => !p.partial).length;
  status.textContent = `${periods.length} period${periods.length === 1 ? "" : "s"}, ${complete} complete, ` +
    `from ${shortDate(periods[0].started_at)} to ${shortDate(periods[periods.length - 1].started_at)}.`;

  const select = $("skill-pick");
  const pick = (s) => {
    select.value = s;
    for (const c of document.querySelectorAll(".card")) c.setAttribute("aria-pressed", String(c.dataset.skill === s));
    drawCases(db, periods, s);
    const h = "#" + encodeURIComponent(s);
    if (location.hash !== h) history.replaceState(null, "", h);
  };
  const skills = drawSkills(db, periods, (s) => { pick(s); $("cases-section").scrollIntoView({ behavior: "smooth" }); });
  select.replaceChildren(...skills.map((s) => el("option", { value: s }, s)));
  select.addEventListener("change", () => pick(select.value));
  $("skills-section").hidden = false;
  $("cases-section").hidden = false;
  const want = decodeURIComponent(location.hash.slice(1));
  pick(skills.includes(want) ? want : skills[0]);
}

main();
