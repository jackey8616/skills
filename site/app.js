// Reads bench.db with sql.js, in the browser, and draws the four views: mean
// score per skill across periods, a line per model, the models side by side,
// each skill's cases, and the periods.
//
// Two questions, kept apart. Whether the skill was followed: a case's score,
// from its graders, in the runs with the skill only. Whether using the skill
// makes the result better: for a case with an outcome check, how many runs of
// each arm, with the skill and without it, reached the task's outcome, with
// each arm's tokens and time beside it. No without score is shown for any
// skill: a run without the skill can't follow it, so its graders' verdicts
// answer neither question.
// No build step: plain JS, sql.js from a pinned CDN URL, its WASM fetched
// from the same version with an SRI check.
"use strict";

// The same version as sql-wasm.js in index.html.
const WASM = { url: "https://cdn.jsdelivr.net/npm/sql.js@1.13.0/dist/sql-wasm.wasm", integrity: "sha384-6ZuuATBQILaZsPJlJK3qnWdqkbq+uewAZt7SZG+qToG8hZJu8u88xg2ipZi99uOA" };
const REPO = "https://github.com/jackey8616/skills";
const SVG = "http://www.w3.org/2000/svg";
// Below this width the case detail sits under the cases table; the same as style.css.
const STACKED = "(max-width: 1100px)";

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

// The vendor whose CLI ran a period: its `vendor` column; a period recorded
// before the column existed was Claude Code's.
const VENDORS = { claude: "Claude Code", codex: "Codex" };
const vendorOf = (p) => p.vendor || "claude";
const vendorName = (v) => VENDORS[v] || v;

// A model's label names its vendor, so a model reads as "gpt-6 (Codex)".
function modelLabel(p) {
  return `${p.model_id ?? p.model} (${vendorName(vendorOf(p))})`;
}

// The periods as the page shows them: `model` is the model's label, its
// vendor named; `model_id` the model as recorded; `vendor` filled in.
function labelPeriods(periods) {
  return periods.map((p) => ({ ...p, vendor: vendorOf(p), model_id: p.model_id ?? p.model, model: modelLabel(p) }));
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

const signed = (d) => (d == null ? "" : `${d >= 0 ? "+" : "−"}${Math.abs(Math.round(d * 100))} pts`);

// Model colours: --model-1 to --model-8 in style.css, one a model in the order
// of each model's first period, so a model keeps its colour as periods are added.
// A ninth model and on fold into the secondary text colour, never a cycled hue.
const MODEL_SLOTS = 8;
const modelColor = (i) => (i < MODEL_SLOTS ? `var(--model-${i + 1})` : "var(--text-secondary)");

// The models of `periods`, oldest first, in the order of each one's first period.
function modelsByFirst(periods) {
  return [...new Set(periods.map((p) => p.model))];
}

// The models of `periods`, oldest first, ordered by each one's newest period, newest first.
function modelsByNewest(periods) {
  return modelsByFirst([...periods].reverse());
}

// The period of `model` the Models section compares: its latest complete one
// among `cols`, oldest first; with none complete, its newest partial one, marked
// partial. null when the model has no period there.
function latestForCompare(cols, model) {
  const mine = cols.filter((p) => p.model === model);
  if (!mine.length) return null;
  const complete = [...mine].reverse().find((p) => !p.partial);
  return complete ? { period: complete, partial: false } : { period: mine[mine.length - 1], partial: true };
}

// Each vendor's CLI versions at `commit` among `periods`, oldest first, each
// vendor's newest first by its newest period there: { vendor: [cli, ...] }.
function versionsAt(periods, commit) {
  const out = {};
  for (let i = periods.length - 1; i >= 0; i--) {
    const p = periods[i];
    if (p.commit_sha !== commit) continue;
    const v = vendorOf(p);
    if (!out[v]) out[v] = [];
    if (!out[v].includes(p.claude_version)) out[v].push(p.claude_version);
  }
  return out;
}

// Whether period `p` ran at `set`: its commit, on its vendor's CLI version there.
const atSet = (p, set) => p.commit_sha === set.commit && set.clis[vendorOf(p)] === p.claude_version;

// What the Models section can compare: a commit, and for each vendor that ran
// there one of its CLI versions, with two or more models among them; newest
// first by each set's newest period. Two vendors never share a CLI version, so
// each is matched at its own. periods: oldest first. Returns
// [{ commit, clis: { vendor: cli }, models, last }], models in the order of
// their newest period there, newest first; last, the set's newest period.
function sharedSets(periods) {
  const out = [];
  const commits = [];
  for (let i = periods.length - 1; i >= 0; i--) if (!commits.includes(periods[i].commit_sha)) commits.push(periods[i].commit_sha);
  for (const commit of commits) {
    const versions = versionsAt(periods, commit);
    // Every way to pick one CLI version for each vendor that ran here.
    let combos = [{}];
    for (const [v, clis] of Object.entries(versions)) combos = combos.flatMap((c) => clis.map((cli) => ({ ...c, [v]: cli })));
    for (const clis of combos) {
      const set = { commit, clis };
      const there = periods.filter((p) => atSet(p, set));
      const models = modelsByNewest(there);
      if (models.length >= 2) out.push({ commit, clis, models, last: there[there.length - 1] });
    }
  }
  return out.sort((a, b) => (a.last.started_at < b.last.started_at ? 1 : a.last.started_at > b.last.started_at ? -1 : b.last.id - a.last.id));
}

// What the Models section's pickers offer: every commit among `periods`,
// oldest first, and every CLI version of each vendor, each newest first by its
// newest period. Returns { commits: [{ commit, last }], clis: { vendor: [{ cli, last }] } }.
function pickerOptions(periods) {
  const newest = (ps, key) => {
    const seen = new Map();
    for (let i = ps.length - 1; i >= 0; i--) if (!seen.has(key(ps[i]))) seen.set(key(ps[i]), ps[i]);
    return [...seen];
  };
  const clis = {};
  for (const v of [...new Set(periods.map(vendorOf))]) {
    clis[v] = newest(periods.filter((p) => vendorOf(p) === v), (p) => p.claude_version).map(([cli, last]) => ({ cli, last }));
  }
  return { commits: newest(periods, (p) => p.commit_sha).map(([commit, last]) => ({ commit, last })), clis };
}

// Each model's period at `set` among `cols`, oldest first: its latest complete
// one there, else its newest partial one, marked partial. A model with no
// period there has none. Returns [{ model, period, partial }].
function entriesAt(cols, models, set) {
  const same = cols.filter((p) => atSet(p, set));
  return models.map((m) => ({ model: m, ...latestForCompare(same, m) })).filter((e) => e.period);
}

// The mean score's path through the periods with a value, joined across those
// without one: x(i) is the period's place on the shared axis.
function ratePath(periods, values, x, y) {
  let d = "";
  periods.forEach((p, i) => {
    const v = values.get(p.id);
    if (v == null) return;
    d += `${d ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
  });
  return d;
}

// One skill's chart: every period on one axis, in date order, and a line per
// model through its own periods, in the model's colour.
// points: Map period_id -> mean score with the skill; colorOf: model -> colour.
function skillChart(periods, points, colorOf) {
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
      t.textContent = axisLabel(p);
      svg.append(t);
      if (periods.length === 1) break;
    }
  }
  // Each model's values only, on the shared axis.
  const only = (values, m) => new Map(periods.filter((p) => p.model === m && values.has(p.id)).map((p) => [p.id, values.get(p.id)]));
  const models = modelsByFirst(periods.filter((p) => points.has(p.id)));
  const groups = new Map();
  for (const m of models) {
    const g = svgEl("g", { style: `--c: ${colorOf(m)}` });
    const d = ratePath(periods, only(points, m), x, y);
    if (d) g.append(svgEl("path", { class: "line", d }));
    groups.set(m, g);
    svg.append(g);
  }
  periods.forEach((p, i) => {
    const g = groups.get(p.model);
    const v = points.get(p.id);
    if (v == null) return;
    g.append(svgEl("circle", { class: "pt" + (p.partial ? " partial" : ""), cx: x(i), cy: y(v), r: 4 }));
    const hit = svgEl("circle", { class: "hit", cx: x(i), cy: y(v), r: 10 });
    const lines = [`${pct(v)} with the skill`, periodLabel(p), p.model, p.partial ? "partial period" : ""].filter(Boolean);
    hit.addEventListener("mousemove", (e) => showTip(e, lines));
    hit.addEventListener("mouseleave", hideTip);
    svg.append(hit);
  });
  const desc = models.map((m) => `${m}: ` + periods.filter((p) => p.model === m && points.get(p.id) != null)
    .map((p) => `${periodLabel(p)} ${pct(points.get(p.id))}`).join("; ")).join(". ");
  svg.setAttribute("aria-label", "Mean score with the skill by period, a line per model. " + desc);
  return svg;
}

// A model's colour swatch, for a key or a line naming the model.
function swatch(color) {
  return el("span", { class: "sw", style: `--c: ${color}`, "aria-hidden": "true" });
}

// The mean of the non-null values of `key` in `rs`, or null.
function meanOf(rs, key) {
  const v = rs.map((r) => r[key]).filter((s) => s != null);
  return v.length ? v.reduce((a, s) => a + s, 0) / v.length : null;
}

// One arm of a case, from its `arms` row: { runs, reached, errors, scored,
// rate, inPerRun, outPerRun, secondsPerRun }, its rate over the runs scored
// (an errored run left out), and its tokens and time per run: over the runs
// that reported them, usage_runs and timed_runs, so a run that errored with
// none doesn't make each look cheaper, and over every run in a row from
// before those columns; null
// for no row, or a case with no outcome check (reached null).
function armOutcome(a) {
  if (!a || a.reached == null) return null;
  const errors = a.outcome_errors || 0;
  const scored = a.runs - errors;
  const per = (v, n) => { n = n == null ? a.runs : n; return v == null || !n ? null : v / n; };
  return { runs: a.runs, reached: a.reached, errors, scored, rate: scored ? a.reached / scored : null,
    inPerRun: per(a.input_tokens, a.usage_runs), outPerRun: per(a.output_tokens, a.usage_runs),
    secondsPerRun: per(a.duration_seconds, a.timed_runs) };
}

// The outcome comparison of `skill` in period `periodId`: a row per case with an
// outcome check, { case_name, with, without }, each arm's armOutcome, `without`
// null for a case that ran no baseline. arms: every row of the arms table.
function outcomeRows(arms, periodId, skill) {
  const mine = arms.filter((a) => a.period_id === periodId && a.skill === skill);
  const arm = (c, name) => armOutcome(mine.find((a) => a.case_name === c && a.arm === name));
  return [...new Set(mine.map((a) => a.case_name))].sort()
    .map((c) => ({ case_name: c, with: arm(c, "with"), without: arm(c, "without") }))
    .filter((r) => r.with || r.without);
}

// Both arms' outcome over a skill's outcome rows, on the cases that ran in both
// when any did (so the two rates rest on the same cases), else with the skill
// alone: { cases, with: { reached, scored, rate }, without: { ... } | null }; null
// with no rows.
function outcomeTotals(rows) {
  if (!rows.length) return null;
  const paired = rows.filter((r) => r.with && r.without);
  const on = paired.length ? paired : rows.filter((r) => r.with);
  const sum = (key) => {
    const reached = on.reduce((n, r) => n + r[key].reached, 0);
    const scored = on.reduce((n, r) => n + r[key].scored, 0);
    return { reached, scored, rate: scored ? reached / scored : null };
  };
  return { cases: on.length, with: on.length ? sum("with") : null, without: paired.length ? sum("without") : null };
}

// An arm's outcome as the tables show it: rate, then reached of scored, and its errors.
function outcomeText(o) {
  if (!o) return "–";
  return `${pct(o.rate)} ${o.reached}/${o.scored}${o.errors ? `, ${o.errors} errored` : ""}`;
}

// An arm's tokens and time per run, for beside its outcome.
function costText(o) {
  if (!o) return "–";
  const tok = o.inPerRun == null ? "– tokens" : `${mtok(o.inPerRun)} in, ${mtok(o.outPerRun)} out`;
  const sec = o.secondsPerRun == null ? "–" : o.secondsPerRun >= 120 ? `${Math.round(o.secondsPerRun / 60)} min` : `${Math.round(o.secondsPerRun)} s`;
  return `${tok}, ${sec} a run`;
}

// The outcome table of one skill in one period: a row per case with an outcome
// check, each arm's outcome and, beside it, its tokens and time per run; a last
// row over every case.
function outcomeTable(rows, caption) {
  const t = el("table", { class: "outcome" });
  t.append(el("caption", {}, caption));
  const h = el("tr");
  h.append(el("th", { scope: "col" }, "Case"),
    el("th", { scope: "col", class: "num", title: "Runs with the skill whose outcome check passed, of the runs scored" }, "Outcome with the skill"),
    el("th", { scope: "col", class: "num", title: "Runs without the skill, sent the request in plain words, whose outcome check passed" }, "Without"),
    el("th", { scope: "col", class: "num" }, "Difference"),
    el("th", { scope: "col", class: "num" }, "Cost with the skill"),
    el("th", { scope: "col", class: "num" }, "Cost without"));
  t.appendChild(el("thead")).append(h);
  const b = t.appendChild(el("tbody"));
  const diff = (w, wo) => {
    const td = el("td", { class: "cell" });
    if (w && wo && w.rate != null && wo.rate != null) td.append(el("span", { class: "delta" + deltaClass(w.rate - wo.rate), title: "with the skill minus without it" }, signed(w.rate - wo.rate)));
    else td.textContent = "–";
    return td;
  };
  for (const r of rows) {
    const tr = el("tr");
    tr.append(el("th", { scope: "row" }, r.case_name), el("td", { class: "cell" }, outcomeText(r.with)),
      el("td", { class: "cell", title: r.without ? "" : "No baseline ran for this case in this period" }, outcomeText(r.without)),
      diff(r.with, r.without), el("td", { class: "cell" }, costText(r.with)), el("td", { class: "cell" }, costText(r.without)));
    b.append(tr);
  }
  const tot = outcomeTotals(rows);
  if (tot && rows.length > 1) {
    const tr = el("tr", { class: "total" });
    tr.append(el("th", { scope: "row", title: tot.without ? "The cases that ran in both arms" : "The cases with an outcome check" },
      `All ${tot.cases} case${tot.cases === 1 ? "" : "s"}`),
      el("td", { class: "cell" }, tot.with ? `${pct(tot.with.rate)} ${tot.with.reached}/${tot.with.scored}` : "–"),
      el("td", { class: "cell" }, tot.without ? `${pct(tot.without.rate)} ${tot.without.reached}/${tot.without.scored}` : "–"),
      diff(tot.with, tot.without), el("td"), el("td"));
    b.append(tr);
  }
  return t;
}

// results: every row of the results table; colorOf: model -> colour.
function drawSkills(results, periods, colorOf, pick) {
  const by = new Map();
  for (const r of results) {
    const k = r.skill + "\u0000" + r.period_id;
    if (!by.has(k)) by.set(k, []);
    by.get(k).push(r);
  }
  const bySkill = new Map();
  for (const [k, rs] of by) {
    const [skill, id] = k.split("\u0000");
    if (!bySkill.has(skill)) bySkill.set(skill, new Map());
    bySkill.get(skill).set(Number(id), meanOf(rs, "score"));
  }
  const grid = $("skills");
  grid.replaceChildren();
  const skills = [...bySkill.keys()].sort();
  for (const s of skills) {
    const pts = bySkill.get(s);
    const card = el("button", { class: "card", type: "button", "aria-pressed": "false", "data-skill": s });
    card.append(el("div", { class: "name" }, s));
    const ran = periods.filter((p) => pts.get(p.id) != null);
    // The section's key names each model's colour; a point's tooltip, its score and period.
    if (!ran.length) card.append(el("div", { class: "latest" }, "no periods"));
    card.append(skillChart(periods, pts, colorOf));
    card.addEventListener("click", () => pick(s));
    grid.append(card);
  }
  return skills;
}

// The skills section's key: a line per model.
function drawKey(models, colorOf) {
  const key = $("skills-key");
  key.replaceChildren();
  for (const m of models) {
    const k = el("span", { class: "key" });
    k.append(swatch(colorOf(m)), ` ${m}`);
    key.append(k);
  }
}

// The Models section: each model's latest period side by side, a skill at a time.
// results: every row of the results table; periods oldest first.
function drawModels(results, periods, colorOf, arms) {
  const box = $("models");
  box.replaceChildren();
  const all = modelsByNewest(periods.filter((p) => results.some((r) => r.period_id === p.id)));
  if (all.length < 2) {
    box.append(el("p", { class: "note" }, all.length
      ? `Only one model, ${all[0]}, has periods so far, so there is no other model to compare it with. ` +
        "Run a period on another with python3 bench/bench.py period --model <id> [--vendor codex]."
      : "No period has results yet."));
    return;
  }
  const ran = new Set(results.map((r) => r.period_id));
  const shown = periods.filter((p) => ran.has(p.id));
  const sets = sharedSets(shown);
  if (!sets.length) {
    box.append(el("p", { class: "note" }, "No two models have run at the same commit, each on one CLI version of its vendor, yet, so there is nothing to compare. " +
      "Run a period on another model at the commit of the latest one."));
    return;
  }
  // A commit picker, and a CLI version picker for each vendor, any
  // combination of them; by default the newest set two or more models ran.
  const { commits, clis } = pickerOptions(shown);
  const bar = el("div", { class: "pair-pick" });
  const commitPick = el("select", { "aria-label": "Commit" });
  commits.forEach((c, i) => commitPick.append(el("option", { value: c.commit },
    `${c.commit.slice(0, 12)}, ${shortDate(c.last.started_at)}${i === 0 ? " (latest)" : ""}`)));
  commitPick.value = sets[0].commit;
  const commitLink = el("a", { class: "pair-commit" }, "commit");
  const lc = el("label", {}, "Commit ");
  lc.append(commitPick);
  bar.append(lc, " ", commitLink);
  const cliPicks = {};
  for (const [v, list] of Object.entries(clis)) {
    const pick = el("select", { "aria-label": `${vendorName(v)} version` });
    list.forEach((c, i) => pick.append(el("option", { value: c.cli }, `${c.cli}${i === 0 ? " (latest)" : ""}`)));
    pick.value = sets[0].clis[v] ?? list[0].cli;
    cliPicks[v] = pick;
    const lv = el("label", {}, `${vendorName(v)} `);
    lv.append(pick);
    bar.append(" ", lv);
  }
  const who = el("p", { class: "note pair-who", role: "status" });
  const holder = el("div", { class: "scroll" });
  box.append(bar, who, holder);
  const draw = () => {
    const set = { commit: commitPick.value, clis: Object.fromEntries(Object.entries(cliPicks).map(([v, s]) => [v, s.value])) };
    commitLink.href = `${REPO}/commit/${set.commit}`;
    commitLink.title = set.commit;
    const there = modelsByNewest(shown.filter((p) => atSet(p, set)));
    who.textContent = there.length >= 2 ? `Ran here: ${there.join(", ")}.`
      : there.length === 1 ? `Only ${there[0]} ran at this commit on these CLI versions, so there is nothing to compare.`
        : "No model ran at this commit on these CLI versions. Pick another combination.";
    // Fewer than two models there: the line above says so, and no table repeats it.
    holder.replaceChildren(...(there.length >= 2 ? [modelsTable(results, periods, colorOf, all, set, arms)] : []));
  };
  commitPick.addEventListener("change", draw);
  for (const pick of Object.values(cliPicks)) pick.addEventListener("change", draw);
  draw();
}

// What a skill's row in the Models table can compare, from each compared model's
// results for the skill. entries: [{ model, period, rows }], rows the period's
// results for the skill, each { case_name, score }. Means are of case scores,
// with the skill, never of runs, and each rests only on cases scored in every
// figure it is set against, so a partial period can't reverse a ranking:
// - expected: the cases any compared period has, the row's case count;
// - shared: the cases every compared model scored, and per model its mean on
//   them (null when there are none);
// - per model, `with`: how many of the row's cases it scored.
function compareSkill(entries) {
  const scored = (rs) => new Set(rs.filter((r) => r.score != null).map((r) => r.case_name));
  const meanOn = (rs, cases) => meanOf(rs.filter((r) => cases.has(r.case_name)), "score");
  const expected = new Set(entries.flatMap((e) => e.rows.map((r) => r.case_name))).size;
  const withSets = entries.map((e) => scored(e.rows));
  const shared = new Set(withSets.length ? [...withSets[0]].filter((c) => withSets.every((w) => w.has(c))) : []);
  const models = entries.map((e, i) => ({
    model: e.model,
    shared: shared.size ? meanOn(e.rows, shared) : null,
    with: withSets[i].size,
  }));
  return { expected, shared: shared.size, models };
}

// The Models table at one commit and set of CLI versions: a row a skill, each
// model's mean score there with the skill on the cases every compared model
// scored, each figure's case count, for a skill with outcome checks each arm's
// outcome, and the skill's cases folded under it. arms: every row of the arms
// table, none for a database from before it.
function modelsTable(results, periods, colorOf, all, set, arms = []) {
  const cell = new Map(results.map((r) => [r.period_id + "\u0000" + r.skill + "\u0000" + r.case_name, r]));
  const t = el("table", { class: "models" });
  const head = el("tr");
  head.append(el("th", { scope: "col" }, "Skill: mean score"));
  for (const m of all) {
    const th = el("th", { scope: "col", class: "num" });
    th.append(swatch(colorOf(m)), " " + m);
    head.append(th);
  }
  t.appendChild(el("thead")).append(head);
  const skills = [...new Set(results.map((r) => r.skill))].sort();
  for (const s of skills) {
    const body = t.appendChild(el("tbody"));
    const ids = new Set(results.filter((r) => r.skill === s).map((r) => r.period_id));
    const cols = periods.filter((p) => ids.has(p.id));
    const entries = entriesAt(cols, all, set);
    const { commit } = set;
    const cli = Object.values(set.clis).join(", ");
    // One row a skill: each model's mean score and the period it comes from;
    // the skill's name unfolds its cases.
    const hr = el("tr", { class: "skill-head" });
    const name = el("th", { scope: "row" });
    hr.append(name);
    if (entries.length < 2) {
      const ran = modelsByFirst(cols);
      name.textContent = s;
      hr.append(el("td", { colspan: String(all.length), class: "note-cell" }, ran.length === 1
        ? `Only ${ran[0]} has run ${s}'s cases, so there is no other model to compare.`
        : `Fewer than two models ran ${s}'s cases at this commit on these CLI versions.`));
      body.append(hr);
      continue;
    }
    name.title = `At commit ${commit.slice(0, 12)}, ${cli}`;
    const byModel = new Map(entries.map((e) => [e.model, e]));
    const rowsOf = (e) => results.filter((r) => r.period_id === e.period.id && r.skill === s);
    const scoreCell = (score, title) => {
      const td = el("td", { class: "cell" }, pct(score));
      if (title) td.title = title;
      return td;
    };
    const cmp = compareSkill(entries.map((e) => ({ model: e.model, period: e.period, rows: rowsOf(e) })));
    const cmpOf = new Map(cmp.models.map((c) => [c.model, c]));
    const of = (n) => `${n}/${cmp.expected}`;
    for (const m of all) {
      const e = byModel.get(m);
      if (!e) { hr.append(el("td", { class: "cell period-cell", title: `No period at commit ${commit.slice(0, 12)}, ${cli}` }, "–")); continue; }
      const c = cmpOf.get(m);
      // The main figure: the mean score with the skill on the cases every compared model scored.
      const td = el("td", { class: "cell" });
      td.append(cmp.shared
        ? el("span", { title: `Mean score with the skill on the ${of(cmp.shared)} cases every compared model scored` }, pct(c.shared))
        : el("span", { class: "unavailable", title: "No case was scored with the skill by every compared model" }, "unavailable"),
      el("span", { class: "count" }, ` ${of(cmp.shared)} shared`));
      // Its own coverage: the cases it scored, of the row's.
      td.append(el("div", { class: "scored", title: "Cases scored with the skill in this period, of the row's cases" }, `scored ${of(c.with)}`));
      // The outcome, for a skill whose cases have outcome checks: each arm's,
      // on the cases that ran in both.
      const tot = outcomeTotals(outcomeRows(arms, e.period.id, s));
      if (tot) {
        td.append(el("div", { class: "outcome-line", title: "Runs that reached the task's outcome, by its outcome check, of the runs scored, " +
          (tot.without ? "with the skill and without it, on the cases that ran in both" : "with the skill; this period ran no baseline") },
          `outcome ${tot.with ? pct(tot.with.rate) : "–"} with · ${tot.without ? pct(tot.without.rate) : "–"} without, ${tot.cases} case${tot.cases === 1 ? "" : "s"}`));
      }
      const sub = el("div", { class: "period-cell" }, periodLabel(e.period));
      if (e.partial) sub.append(" ", el("span", { class: "tag", title: "No complete period of this model ran this skill; its newest partial one is shown" }, "partial"));
      td.append(sub);
      hr.append(td);
    }
    body.append(hr);
    // Every case any compared period has, folded until the skill is opened.
    const cases = [...new Set(entries.flatMap((e) => rowsOf(e).map((r) => r.case_name)))].sort();
    const toggle = el("button", { type: "button", class: "fold", "aria-expanded": "false" });
    toggle.append(el("span", { class: "chev", "aria-hidden": "true" }, "▸"), ` ${s} `,
      el("span", { class: "ncases" }, `${cases.length} case${cases.length === 1 ? "" : "s"}`));
    name.append(toggle);
    const caseRows = [];
    for (const c of cases) {
      const tr = el("tr", { class: "case-row" });
      tr.hidden = true;
      tr.append(el("th", { scope: "row", class: "case-name" }, c));
      for (const m of all) {
        const e = byModel.get(m);
        const r = e && cell.get(e.period.id + "\u0000" + s + "\u0000" + c);
        if (!r) { tr.append(el("td", { class: "cell", title: e ? `No result in ${periodLabel(e.period)}` : "" }, "–")); continue; }
        tr.append(scoreCell(r.score, `${r.passes}/${r.runs} runs all passed, ${periodLabel(e.period)}`));
      }
      caseRows.push(tr);
      body.append(tr);
    }
    toggle.addEventListener("click", () => {
      const open = toggle.getAttribute("aria-expanded") !== "true";
      toggle.setAttribute("aria-expanded", String(open));
      for (const tr of caseRows) tr.hidden = !open;
    });
  }
  return t;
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

const deltaClass = (d) => (d > 0.005 ? " up" : d < -0.005 ? " down" : "");

function runsText(r) {
  return `${r.passes}/${r.runs} runs all passed${r.errors ? `, ${r.errors} errored` : ""}`;
}

// A grader description's hard-wrapped lines joined; blank lines stay paragraph breaks.
const unwrap = (s) => s.replace(/([^\n])\n(?!\n)/g, "$1 ");

// The first sentence of a description: up to the first full stop, question or
// exclamation mark followed by a space and a capital, a quote or a backtick, or by
// the end, skipping "e.g." and "i.e."; else its first paragraph.
function firstSentence(text) {
  const para = unwrap(text).trim().split(/\n\s*\n/)[0];
  const re = /[.!?](?=\s+[A-Z`"'(\[]|\s*$)/g;
  let m;
  while ((m = re.exec(para))) {
    const before = para.slice(0, m.index + 1);
    if (/\b(e\.g|i\.e|etc|vs)\.$/i.test(before)) continue;
    return before;
  }
  return para;
}

// The period before `p` among `cols` in which `has(period)` holds.
function previousOf(cols, p, has) {
  for (let i = cols.indexOf(p) - 1; i >= 0; i--) if (has(cols[i])) return cols[i];
  return null;
}

// The period shown among a skill's `cols`: the picked one if the skill has it,
// else the skill's latest.
function shownPeriod(cols, pickedId) {
  return cols.find((p) => p.id === pickedId) || cols[cols.length - 1] || null;
}

// The previous period of the same model as `shown` among `cols` in which
// `has(period)` holds, partial or not; null when that model has none.
function previousSameModel(cols, shown, has) {
  return previousOf(cols, shown, (p) => p.model === shown.model && has(p));
}

// A case's change in score from the previous period of the same model with a
// result, or null. cell: Map "<period id>\0<case>" -> result row.
function caseChange(cols, shown, c, cell) {
  const key = (p) => p.id + "\u0000" + c;
  const r = cell.get(key(shown));
  const prev = previousSameModel(cols, shown, (p) => cell.has(key(p)));
  const pr = prev && cell.get(key(prev));
  if (!r || !pr || r.score == null || pr.score == null) return null;
  return { d: r.score - pr.score, prev };
}

// The period picker's option groups: one a model, ordered by each model's newest
// period, newest first, and each group's periods newest first.
// cols: a skill's periods, oldest first.
function pickerGroups(cols) {
  return modelsByNewest(cols).map((m) => ({ model: m, periods: [...cols].reverse().filter((p) => p.model === m) }));
}

// The x-axis label of a period on a skill's chart.
const axisLabel = (p) => `#${p.id}`;

function changeSpan(d, prev) {
  const s = el("span", { class: "delta" + deltaClass(d), title: `change from ${periodLabel(prev)}` }, signed(d));
  return s;
}

// What the outcome section says for `skill` in the period shown: the outcome
// table, or why there is none. rows: its outcomeRows; ever: whether any period of
// the skill has outcome rows; p: the period shown.
function outcomeNote(rows, ever, p) {
  if (rows.length) return null;
  if (!ever) return "This skill's cases have no outcome check, so they say whether the skill was followed, with the skill only: no run without it is compared.";
  return `${periodLabel(p)} has no outcome recorded for this skill: it was recorded before outcome checks were. Pick a later period to compare with the skill against without it.`;
}

// cols: the skill's periods, oldest first; shown: the one picked; arms: every row
// of the arms table.
function drawCases(db, skill, cols, shown, arms = []) {
  const res = rows(db, "SELECT * FROM results WHERE skill = ? ORDER BY case_name", [skill]);
  const cell = new Map(res.map((r) => [r.period_id + "\u0000" + r.case_name, r]));
  const cases = res.filter((r) => r.period_id === shown.id).map((r) => r.case_name).sort();
  let graders = [];
  try {
    graders = rows(db, "SELECT * FROM graders WHERE skill = ? ORDER BY position", [skill]);
  } catch (e) {
    // A database written before graders were recorded has no such table.
  }
  // Each case's outcome in the period shown, in each arm, for a skill with outcome checks.
  const outs = outcomeRows(arms, shown.id, skill);
  const outOf = new Map(outs.map((o) => [o.case_name, o]));

  const table = $("cases");
  table.replaceChildren();
  const head = el("tr");
  head.append(el("th", { scope: "col" }, "Case"), el("th", { scope: "col", class: "num", title: "Whether the skill was followed: the mean score of its graders, with the skill" }, "Score"),
    el("th", { scope: "col", class: "num", title: "Change in score from the case's previous period of the same model" }, "Change"),
    el("th", { scope: "col", class: "num", title: "Runs that passed every grader" }, "Runs all passed"));
  if (outs.length) head.append(el("th", { scope: "col", class: "num", title: "Runs with the skill that reached the task's outcome, of the runs scored" }, "Outcome"));
  table.appendChild(el("thead")).append(head);
  const body = table.appendChild(el("tbody"));
  const trs = new Map();
  const select = (c) => {
    for (const [name, tr] of trs) tr.setAttribute("aria-selected", String(name === c));
    drawCase(c);
  };
  for (const c of cases) {
    const r = cell.get(shown.id + "\u0000" + c);
    const tr = el("tr", { class: "case", tabindex: "0", "aria-selected": "false" });
    tr.append(el("th", { scope: "row" }, c));
    tr.append(el("td", { class: "cell" }, pct(r.score)));
    const ch = el("td", { class: "cell" });
    const change = caseChange(cols, shown, c, cell);
    if (change) ch.append(changeSpan(change.d, change.prev));
    else { ch.textContent = "–"; ch.title = `no earlier result on ${shown.model}`; }
    tr.append(ch);
    tr.append(el("td", { class: "cell" }, `${r.passes}/${r.runs}${r.errors ? `, ${r.errors} errored` : ""}`));
    if (outs.length) tr.append(el("td", { class: "cell" }, outcomeText(outOf.get(c)?.with)));
    tr.addEventListener("click", () => {
      select(c);
      // Stacked, the details sit below the table.
      if (matchMedia(STACKED).matches) $("case-detail").scrollIntoView({ behavior: "smooth", block: "start" });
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
  const rateOf = (p) => {
    const s = res.filter((r) => r.period_id === p.id && r.score != null);
    return s.length ? s.reduce((a, r) => a + r.score, 0) / s.length : null;
  };
  const mean = el("tr");
  const m = rateOf(shown);
  mean.append(el("th", { scope: "row" }, "Skill mean score"), el("td", { class: "cell" }, pct(m)));
  const mc = el("td", { class: "cell" });
  const prevPeriod = previousSameModel(cols, shown, (p) => rateOf(p) != null);
  if (prevPeriod && m != null) mc.append(changeSpan(m - rateOf(prevPeriod), prevPeriod));
  else { mc.textContent = "–"; mc.title = `no earlier period on ${shown.model}`; }
  mean.append(mc, el("td"));
  if (outs.length) mean.append(el("td"));
  body.append(mean);

  // In place of a without score: the outcome, with the skill and without it.
  const effectBox = $("effect");
  effectBox.replaceChildren();
  const note = outcomeNote(outs, arms.some((a) => a.skill === skill && a.reached != null), shown);
  effectBox.append(note ? el("p", { class: "note" }, note)
    : outcomeTable(outs, `Whether the task was done, by each case's outcome check, ${periodLabel(shown)} on ${shown.model}: ` +
      "runs that reached it, with the skill and without it, and each arm's tokens and time a run"));

  function drawCase(c) {
    const panel = $("case-detail");
    panel.replaceChildren();
    const caseDir = `skills/${skill}/tests/evals/${c}`;
    const h = el("div", { class: "detail-head" });
    h.append(el("h3", {}, c));
    h.append(el("a", { href: `${REPO}/tree/${shown.commit_sha}/${caseDir}`, title: `${caseDir} at ${shown.commit_sha.slice(0, 12)}` }, "case source"));
    panel.append(h);
    const r = cell.get(shown.id + "\u0000" + c);
    const change = caseChange(cols, shown, c, cell);
    const summary = el("dl", { class: "summary" });
    summary.append(el("dt", {}, periodLabel(shown)));
    const dd = el("dd", {}, `${pct(r.score)} score with the skill, ${runsText(r)}`);
    if (change) dd.append("; ", changeSpan(change.d, change.prev), ` from ${periodLabel(change.prev)}`);
    summary.append(dd);
    const o = outOf.get(c);
    if (o) {
      summary.append(el("dt", {}, "Outcome"), el("dd", {}, `with the skill ${outcomeText(o.with)}, ${costText(o.with)}; ` +
        `without it ${o.without ? `${outcomeText(o.without)}, ${costText(o.without)}` : "– (no baseline ran)"}`));
    }
    panel.append(summary);
    const mine = graders.filter((g) => g.case_name === c && g.period_id === shown.id).sort((x, y) => x.position - y.position);
    if (!mine.length) {
      panel.append(el("p", { class: "note" }, "No grader results recorded for this case in this period."));
      return;
    }
    const t = el("table", { class: "graders" });
    const hr = el("tr");
    hr.append(el("th", { scope: "col" }, "Grader"), el("th", { scope: "col", class: "num" }, "Runs passed"));
    t.appendChild(el("thead")).append(hr);
    const tb = t.appendChild(el("tbody"));
    for (const g of mine) {
      const tr = el("tr");
      const th = el("th", { scope: "row", class: "grader" });
      const line = el("div", { class: "gname" });
      line.append(el("span", {}, g.grader), " ", el("span", { class: "tag" }, TYPE_LABEL[g.type] || g.type || "grader"));
      if (g.weight != null && g.weight !== 1) line.append(" ", el("span", { class: "tag" }, `weight ${g.weight}`));
      line.append(" ", el("a", { href: `${REPO}/blob/${shown.commit_sha}/${caseDir}/graders/${g.grader}.md`, class: "src" }, "source"));
      th.append(line);
      const check = describeCheck(g);
      if (g.description) {
        const full = unwrap(g.description).trim();
        const first = firstSentence(g.description);
        th.append(el("p", { class: "gdesc" }, first));
        const fold = el("details", { class: "gmore" });
        fold.append(el("summary", {}, "more"));
        if (full !== first) fold.append(el("p", { class: "gdesc" }, full));
        if (check) fold.append(check);
        if (fold.children.length > 1) th.append(fold);
      } else if (check) {
        th.append(check);
      }
      tr.append(th);
      const td = el("td", { class: "cell" });
      td.append(el("div", { class: g.passes < g.runs ? "missed" : "" }, `${g.passes}/${g.runs} runs`));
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
      tr.append(td);
      tb.append(tr);
    }
    panel.append(el("p", { class: "note" }, "How many of the period's runs with the skill passed each grader; bold, it missed in at least one run. An LLM judge votes several times a run and the majority decides."));
    panel.appendChild(el("div", { class: "scroll" })).append(t);
  }

  // Open the case with the lowest score in the period shown, else the first.
  const worst = cases.map((c) => cell.get(shown.id + "\u0000" + c)).sort((x, y) => (x.score ?? 1) - (y.score ?? 1))[0];
  if (cases.length) select(worst ? worst.case_name : cases[0]);
  else $("case-detail").replaceChildren();
}

// The judge of a period's llm graders: its model and how it was reached; –
// for a period recorded before the judge was.
function judgeText(p) {
  return p.judge_model ? `${p.judge_model} (${p.judge_transport})` : "–";
}

// A period's token counts, in millions, or thousands below a million: all
// input, then output; – for a period recorded before they were, which has a
// cost in USD instead.
const mtok = (n) => (n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 0 : 1) + "M" : Math.round(n / 1e3) + "K");
function tokensText(p) {
  return p.input_tokens == null ? "–" : `${mtok(p.input_tokens)} in, ${mtok(p.output_tokens)} out`;
}
function tokensTitle(p) {
  return p.input_tokens == null ? "" : `${p.input_tokens} input tokens, ${p.cached_input_tokens} of them cached; ${p.output_tokens} output tokens`;
}

function drawPeriods(db) {
  const ps = rows(db, `SELECT p.*, (SELECT COUNT(*) FROM results r WHERE r.period_id = p.id) AS cases,
    (SELECT AVG(score) FROM results r WHERE r.period_id = p.id) AS mean FROM periods p ORDER BY p.started_at DESC, p.id DESC`);
  const table = $("periods");
  table.replaceChildren();
  const head = el("tr");
  for (const [h, n] of [["#"], ["Date (UTC)"], ["Vendor"], ["Model"], ["CLI --version"], ["Judge"], ["Commit"], ["Runs / case", 1], ["Cases", 1], ["Mean score", 1], ["Tokens", 1], ["Cost", 1], ["Duration", 1], ["Status"]]) {
    head.append(el("th", { scope: "col", class: n ? "num" : "" }, h));
  }
  table.appendChild(el("thead")).append(head);
  const body = table.appendChild(el("tbody"));
  for (const p of ps) {
    const tr = el("tr");
    tr.append(el("td", {}, p.id));
    tr.append(el("td", {}, p.started_at.replace("T", " ").replace(/\.\d+Z$/, "")));
    tr.append(el("td", {}, vendorName(vendorOf(p))));
    tr.append(el("td", {}, p.model));
    tr.append(el("td", {}, p.claude_version));
    tr.append(el("td", { title: p.judge_profile ? `profile ${p.judge_profile}` : "" }, judgeText(p)));
    const c = el("td");
    c.append(el("a", { href: `${REPO}/commit/${p.commit_sha}`, title: p.commit_sha }, p.commit_sha.slice(0, 12)));
    tr.append(c);
    tr.append(el("td", { class: "num", title: p.outcome_runs_per_case ? `${p.outcome_runs_per_case} for a case with an outcome check` : "" },
      p.outcome_runs_per_case && p.outcome_runs_per_case !== p.runs_per_case ? `${p.runs_per_case}, ${p.outcome_runs_per_case}` : p.runs_per_case));
    tr.append(el("td", { class: "num" }, p.cases));
    tr.append(el("td", { class: "num" }, pct(p.mean)));
    tr.append(el("td", { class: "num", title: tokensTitle(p) }, tokensText(p)));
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
  const periods = labelPeriods(rows(db, "SELECT * FROM periods ORDER BY started_at, id"));
  $("periods-section").hidden = false;
  drawPeriods(db);
  if (!periods.length) {
    status.textContent = "No periods recorded yet. Run one with python3 bench/bench.py period --model <id>.";
    return;
  }
  const complete = periods.filter((p) => !p.partial).length;
  const nModels = modelsByFirst(periods).length;
  status.textContent = `${periods.length} period${periods.length === 1 ? "" : "s"}, ${complete} complete, on ${nModels} model${nModels === 1 ? "" : "s"}, ` +
    `from ${shortDate(periods[0].started_at)} to ${shortDate(periods[periods.length - 1].started_at)}.`;

  const select = $("skill-pick");
  const periodSelect = $("period-pick");
  const idsBySkill = new Map();
  for (const r of rows(db, "SELECT DISTINCT skill, period_id FROM results")) {
    if (!idsBySkill.has(r.skill)) idsBySkill.set(r.skill, new Set());
    idsBySkill.get(r.skill).add(r.period_id);
  }
  // The skill shown, and the period picked; a picked period stays picked when
  // switching to a skill that has it.
  let skill = null;
  let picked = null;
  const draw = () => {
    const ids = idsBySkill.get(skill) || new Set();
    const cols = periods.filter((p) => ids.has(p.id));
    if (!cols.length) return;
    const shown = shownPeriod(cols, picked);
    picked = shown.id;
    periodSelect.replaceChildren(...pickerGroups(cols).map(({ model, periods: ps }) => {
      const g = el("optgroup", { label: model });
      g.append(...ps.map((p, i) => el("option", { value: String(p.id) }, periodLabel(p) + (i === 0 ? " (latest)" : "") + (p.partial ? ", partial" : ""))));
      return g;
    }));
    periodSelect.value = String(shown.id);
    drawCases(db, skill, cols, shown, arms);
  };
  const pick = (s) => {
    skill = s;
    select.value = s;
    for (const c of document.querySelectorAll(".card")) c.setAttribute("aria-pressed", String(c.dataset.skill === s));
    draw();
    const h = "#" + encodeURIComponent(s);
    if (location.hash !== h) history.replaceState(null, "", h);
  };
  const results = rows(db, "SELECT * FROM results");
  // A database from before outcome checks has no arms table: no outcome shown.
  let arms = [];
  try { arms = rows(db, "SELECT * FROM arms"); } catch (e) { arms = []; }
  const order = modelsByFirst(periods);
  const colorOf = (m) => modelColor(order.indexOf(m));
  drawKey(order, colorOf);
  const skills = drawSkills(results, periods, colorOf, (s) => { pick(s); $("cases-section").scrollIntoView({ behavior: "smooth" }); });
  drawModels(results, periods, colorOf, arms);
  select.replaceChildren(...skills.map((s) => el("option", { value: s }, s)));
  select.addEventListener("change", () => pick(select.value));
  periodSelect.addEventListener("change", () => { picked = Number(periodSelect.value); draw(); });
  $("skills-section").hidden = false;
  $("models-section").hidden = false;
  $("cases-section").hidden = false;
  const want = decodeURIComponent(location.hash.slice(1));
  pick(skills.includes(want) ? want : skills[0]);
}

// In a browser, draw the page; under node, export the pure functions, and modelsTable
// for a DOM stand-in, for site/app.test.js.
if (typeof document !== "undefined") main();
else if (typeof module !== "undefined") module.exports = {
  sharedSets, entriesAt, pickerOptions, versionsAt, modelLabel, labelPeriods, tokensText, judgeText,
  firstSentence, previousOf, shownPeriod, caseChange, axisLabel, periodLabel,
  modelsByFirst, modelsByNewest, latestForCompare, previousSameModel, pickerGroups, ratePath,
  meanOf, compareSkill, modelsTable, armOutcome, outcomeRows, outcomeTotals, outcomeText, costText, outcomeTable, outcomeNote,
};
