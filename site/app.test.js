// Offline tests of the dashboard's period logic, run by hand: node site/app.test.js
// The layout itself is checked by hand in a browser; this covers the choices
// behind it: which period is shown, its change from the previous one of the
// same model, which period the 2x2s show, the grader summary, the charts' axis
// labels and their line per model, each model's label naming its vendor, the
// commit and per-vendor CLI versions the Models section offers and each model's
// period there, its scores with and without the skill, the Models table's means
// and their case counts, and the period picker's groups.
"use strict";
const assert = require("node:assert/strict");
const {
  sharedSets, entriesAt, pickerOptions, versionsAt, modelLabel, labelPeriods, withWithout, tokensText, judgeText, firstSentence, previousOf, baselineFor, shownPeriod, caseChange, axisLabel, periodLabel,
  modelsByFirst, modelsByNewest, latestForCompare, previousSameModel, pickerGroups, ratePath,
  meanOf, compareSkill, modelsTable,
} = require("./app.js");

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

const P = (id, ablation, day) => ({ id, ablation, started_at: `2026-12-${String(day).padStart(2, "0")}T00:00:00Z` });
// #1 with a baseline, #2 and #3 without, #4 with, #5 without: oldest first.
const cols = [P(1, "with-without", 4), P(2, "none", 4), P(3, "none", 5), P(4, "with-without", 6), P(5, "none", 7)];
const byId = (id) => cols.find((p) => p.id === id);

test("the shown period defaults to the skill's latest", () => {
  assert.equal(shownPeriod(cols, null).id, 5);
});
test("a picked period the skill has stays shown", () => {
  assert.equal(shownPeriod(cols, 2).id, 2);
});
test("a picked period the skill lacks falls back to the skill's latest", () => {
  assert.equal(shownPeriod(cols.slice(0, 3), 5).id, 3);
});
test("a skill with no periods shows none", () => {
  assert.equal(shownPeriod([], 1), null);
});

test("the 2x2s show the picked period when it ran with a baseline", () => {
  assert.equal(baselineFor(cols, byId(4)).id, 4);
  assert.equal(baselineFor(cols, byId(1)).id, 1);
});
test("else the latest period before it that did", () => {
  assert.equal(baselineFor(cols, byId(2)).id, 1);
  assert.equal(baselineFor(cols, byId(3)).id, 1);
  assert.equal(baselineFor(cols, byId(5)).id, 4);
});
test("never a later period, and none when no earlier one ran with a baseline", () => {
  const later = [P(1, "none", 4), P(2, "with-without", 5)];
  assert.equal(baselineFor(later, later[0]), null);
});

test("previousOf finds the nearest earlier period that holds", () => {
  assert.equal(previousOf(cols, byId(5), () => true).id, 4);
  assert.equal(previousOf(cols, byId(5), (p) => p.id !== 4).id, 3);
  assert.equal(previousOf(cols, byId(1), () => true), null);
});

const cell = new Map([
  ["1\u0000a", { score: 0.5 }],
  ["3\u0000a", { score: 0.75 }],
  ["5\u0000a", { score: 1 }],
  ["5\u0000b", { score: 0.5 }],
  ["4\u0000c", { score: null }],
  ["5\u0000c", { score: 0.5 }],
]);
test("a case's change is from its previous period with a result", () => {
  const ch = caseChange(cols, byId(5), "a", cell);
  assert.equal(ch.prev.id, 3);
  assert.equal(ch.d, 0.25);
  const ch3 = caseChange(cols, byId(3), "a", cell);
  assert.equal(ch3.prev.id, 1);
  assert.equal(ch3.d, 0.25);
});
test("no change for a case with no earlier result, or a missing score", () => {
  assert.equal(caseChange(cols, byId(5), "b", cell), null);
  assert.equal(caseChange(cols, byId(1), "a", cell), null);
  assert.equal(caseChange(cols, byId(5), "c", cell), null);
});

test("the summary is the description's first sentence", () => {
  assert.equal(firstSentence("The run says x. Then it does y."), "The run says x.");
});
test("hard-wrapped lines join", () => {
  assert.equal(firstSentence("The run\nsays x. More."), "The run says x.");
});
test("e.g. and file names don't end the sentence", () => {
  assert.equal(firstSentence("It edits calc.py, e.g. Fixes it. Next."), "It edits calc.py, e.g. Fixes it.");
});
test("a sentence may end in a quote or a backtick follows", () => {
  assert.equal(firstSentence("It says hi. `x` is next."), "It says hi.");
});
test("with no full stop, the first paragraph", () => {
  assert.equal(firstSentence("No stop here\n\nSecond paragraph."), "No stop here");
});
test("a one-sentence description is itself", () => {
  assert.equal(firstSentence("The run says x."), "The run says x.");
});

test("the charts' axis labels are period numbers; the date stays in the period's label", () => {
  assert.equal(axisLabel(P(12, "none", 15)), "#12");
  assert.equal(periodLabel(P(12, "none", 15)), "#12 2026-12-15");
});

// Periods on two models, as site/bench.db holds them: #1, #2 and #4 on Sonnet,
// #3 and #5 on Opus, oldest first.
const M = (id, model, day, more) => ({ ...P(id, "none", day), model, commit_sha: "a", claude_version: "2.1.337 (Claude Code)", partial: 0, ...more });
const S = "claude-sonnet-5-5", O = "claude-opus-5-5", H = "claude-haiku-5-5";
const mixed = [M(1, S, 4), M(2, S, 4), M(3, O, 4), M(4, S, 5), M(5, O, 5)];
const mid = (id) => mixed.find((p) => p.id === id);

test("models in the order of their first period, for colours, and of their newest, for the picker", () => {
  assert.deepEqual(modelsByFirst(mixed), [S, O]);
  assert.deepEqual(modelsByNewest(mixed), [O, S]);
  assert.deepEqual(modelsByNewest(mixed.slice(0, 4)), [S, O]);
});

test("the Models section takes a model's latest complete period over a newer partial one", () => {
  const ps = [M(1, S, 4), M(2, O, 4), M(3, S, 5), M(4, S, 6, { partial: 1 }), M(5, O, 7)];
  const e = latestForCompare(ps, S);
  assert.equal(e.period.id, 3);
  assert.equal(e.partial, false);
  assert.equal(latestForCompare(ps, O).period.id, 5);
});
test("with only partial periods, the model's newest, marked partial", () => {
  const ps = [M(1, S, 4, { partial: 1 }), M(2, O, 4), M(3, S, 5, { partial: 1 })];
  const e = latestForCompare(ps, S);
  assert.equal(e.period.id, 3);
  assert.equal(e.partial, true);
});
test("a model with no period there has none to compare", () => {
  assert.equal(latestForCompare(mixed, H), null);
});

test("a case's change is from the previous period of the same model", () => {
  const cell5 = new Map([3, 4, 5].map((id) => [`${id}\u0000a`, { score: id / 10 }]));
  const ch = caseChange(mixed, mid(5), "a", cell5);
  assert.equal(ch.prev.id, 3);
  assert.ok(Math.abs(ch.d - 0.2) < 1e-9);
  assert.equal(caseChange(mixed, mid(4), "a", cell5), null);
});
test("none when the model has no earlier period, though another model has", () => {
  const cell3 = new Map([1, 2, 3].map((id) => [`${id}\u0000a`, { score: 0.5 }]));
  assert.equal(caseChange(mixed, mid(3), "a", cell3), null);
  assert.equal(previousSameModel(mixed, mid(3), () => true), null);
});
test("the previous period of the same model may be a partial one", () => {
  const ps = [M(1, S, 4), M(2, O, 4), M(3, S, 5, { partial: 1 }), M(4, O, 5), M(5, S, 6)];
  assert.equal(previousSameModel(ps, ps[4], () => true).id, 3);
});

const V7 = "2.1.337 (Claude Code)", V8 = "2.1.338 (Claude Code)";
const X1 = "codex-cli 0.166.0", X2 = "codex-cli 0.167.0", G = "gpt-6.2-sol";
const pairsOf = (ps) => sharedSets(ps).map((p) => [p.commit, p.clis.claude, p.models, p.last.id]);
test("the Models picker offers each commit and CLI version two models ran, newest first", () => {
  // "a" twice, Sonnet and Opus; "b" Sonnet alone; "c" all three.
  const ps = [M(1, S, 3, { commit_sha: "a" }), M(2, O, 3, { commit_sha: "a" }), M(3, S, 4, { commit_sha: "b" }),
    M(4, H, 5, { commit_sha: "c" }), M(5, O, 5, { commit_sha: "c" }), M(6, S, 6, { commit_sha: "c" })];
  assert.deepEqual(pairsOf(ps), [["c", V7, [S, O, H], 6], ["a", V7, [O, S], 2]]);
});
test("the same commit on another claude --version is another set", () => {
  const ps = [M(1, S, 3, { commit_sha: "a" }), M(2, O, 3, { commit_sha: "a" }),
    M(3, O, 4, { commit_sha: "b" }), M(4, S, 5, { commit_sha: "b", claude_version: V8 })];
  assert.deepEqual(pairsOf(ps), [["a", V7, [O, S], 2]]);
});
test("the pickers offer every commit and every CLI version of each vendor, each newest first", () => {
  const ps = [M(1, S, 3, { commit_sha: "a", claude_version: "2.1.336" }), M(2, O, 4, { commit_sha: "b" }),
    M(3, S, 5, { commit_sha: "a" }), M(4, H, 6, { commit_sha: "c", claude_version: "2.1.336" }),
    M(5, G, 7, { commit_sha: "c", vendor: "codex", claude_version: X1 })];
  const o = pickerOptions(ps);
  assert.deepEqual(o.commits.map((c) => [c.commit, c.last.id]), [["c", 5], ["a", 3], ["b", 2]]);
  assert.deepEqual(Object.keys(o.clis), ["claude", "codex"]);
  assert.deepEqual(o.clis.claude.map((c) => [c.cli, c.last.id]), [["2.1.336", 4], [V7, 3]]);
  assert.deepEqual(o.clis.codex.map((c) => [c.cli, c.last.id]), [[X1, 5]]);
});
test("CLI versions compare as strings, as the periods table holds them", () => {
  assert.deepEqual(sharedSets([M(1, S, 3, { claude_version: "2.1.337" }), M(2, O, 4)]), []);
});
test("no commit two models ran offers nothing", () => {
  assert.deepEqual(sharedSets([M(1, S, 4, { commit_sha: "a" }), M(2, O, 5, { commit_sha: "b" })]), []);
  assert.deepEqual(sharedSets(mixed.filter((p) => p.model === S)), []);
});
const at = (commit, cli = V7, codex) => ({ commit, clis: { claude: cli, ...(codex ? { codex } : {}) } });
test("at a set, a model's latest complete period, else its newest partial one", () => {
  const ps = [M(1, S, 4, { commit_sha: "b" }), M(2, O, 4, { commit_sha: "b", partial: 1 }), M(3, S, 5, { commit_sha: "b", partial: 1 })];
  assert.deepEqual(entriesAt(ps, [S, O], at("b")).map((e) => [e.model, e.period.id, e.partial]), [[S, 1, false], [O, 2, true]]);
});
test("a model with no period at the set has none, never another commit's or CLI's", () => {
  const ps = [M(1, H, 3, { commit_sha: "b", claude_version: V8 }), M(2, S, 4, { commit_sha: "b" }), M(3, O, 5, { commit_sha: "b" }), M(4, H, 6, { commit_sha: "c" })];
  assert.deepEqual(entriesAt(ps, [O, S, H], at("b")).map((e) => [e.model, e.period.id]), [[O, 3], [S, 2]]);
});
test("on bench.db's periods, the set offered is b9dc07a on 2.1.337: #5 and #4", () => {
  const V6 = "2.1.336 (Claude Code)";
  const ps = [M(1, S, 4, { commit_sha: "3f4c0ff", claude_version: V6 }), M(2, S, 4, { commit_sha: "b46dd81", claude_version: V6 }),
    M(3, O, 4, { commit_sha: "49e95e2", claude_version: V6 }), M(4, S, 5, { commit_sha: "b9dc07a" }), M(5, O, 5, { commit_sha: "b9dc07a" })];
  const sets = sharedSets(ps);
  assert.deepEqual(sets.map((p) => [p.commit, p.clis]), [["b9dc07a", { claude: V7 }]]);
  assert.deepEqual(entriesAt(ps, [O, S], sets[0]).map((e) => e.period.id), [5, 4]);
});

// Codex periods beside Claude Code's: the vendor column, codex --version in claude_version.
test("a period's model is labelled with its vendor; a period from before the vendor column is Claude Code's", () => {
  assert.equal(modelLabel({ model: G, vendor: "codex" }), "gpt-6.2-sol (Codex)");
  assert.equal(modelLabel({ model: S, vendor: "claude" }), "claude-sonnet-5-5 (Claude Code)");
  assert.equal(modelLabel({ model: S }), "claude-sonnet-5-5 (Claude Code)");
  const [old, codex] = labelPeriods([{ id: 1, model: S }, { id: 2, model: G, vendor: "codex" }]);
  assert.deepEqual([old.model, old.model_id, old.vendor], ["claude-sonnet-5-5 (Claude Code)", S, "claude"]);
  assert.deepEqual([codex.model, codex.model_id, codex.vendor], ["gpt-6.2-sol (Codex)", G, "codex"]);
  // Labelling twice changes nothing.
  assert.equal(labelPeriods([codex])[0].model, "gpt-6.2-sol (Codex)");
});
test("the Models section compares a Claude Code model and a Codex model at one commit, each on its own CLI version", () => {
  const ps = labelPeriods([M(1, S, 4, { commit_sha: "a" }), M(2, G, 5, { commit_sha: "a", vendor: "codex", claude_version: X1 }),
    M(3, S, 3, { commit_sha: "z" })]);
  const sets = sharedSets(ps);
  assert.deepEqual(sets.map((x) => [x.commit, x.clis, x.models, x.last.id]),
    [["a", { codex: X1, claude: V7 }, ["gpt-6.2-sol (Codex)", "claude-sonnet-5-5 (Claude Code)"], 2]]);
  assert.deepEqual(entriesAt(ps, sets[0].models, sets[0]).map((e) => [e.model, e.period.id]),
    [["gpt-6.2-sol (Codex)", 2], ["claude-sonnet-5-5 (Claude Code)", 1]]);
  assert.deepEqual(versionsAt(ps, "a"), { codex: [X1], claude: [V7] });
});
test("a vendor with two CLI versions at one commit offers a set for each", () => {
  const ps = labelPeriods([M(1, S, 3, { commit_sha: "a" }), M(2, G, 4, { commit_sha: "a", vendor: "codex", claude_version: X1 }),
    M(3, G, 5, { commit_sha: "a", vendor: "codex", claude_version: X2 }), M(4, O, 6, { commit_sha: "a" })]);
  assert.deepEqual(sharedSets(ps).map((x) => [x.clis.codex, x.clis.claude, x.models.length, x.last.id]),
    [[X2, V7, 3, 4], [X1, V7, 3, 4]]);
  const older = entriesAt(ps, sharedSets(ps)[1].models, at("a", V7, X1)).map((e) => e.period.id);
  assert.deepEqual(older, [4, 2, 1]);
});
test("a commit where one vendor ran two models still compares them, as before", () => {
  const ps = labelPeriods([M(1, S, 3, { commit_sha: "a" }), M(2, O, 4, { commit_sha: "a" }),
    M(3, G, 5, { commit_sha: "b", vendor: "codex", claude_version: X1 })]);
  assert.deepEqual(sharedSets(ps).map((x) => [x.commit, x.clis]), [["a", { claude: V7 }]]);
});
test("each model's score with the skill, and beside it without, – when it ran no baseline", () => {
  assert.deepEqual(withWithout(0.8, 0.55, { ablation: "with-without" }), { with: "80%", without: "55% without" });
  assert.deepEqual(withWithout(0.8, null, { ablation: "none" }), { with: "80%", without: "– without" });
  assert.deepEqual(withWithout(0.8, 0.3, { ablation: "none" }), { with: "80%", without: "– without" });
  assert.deepEqual(withWithout(null, null, { ablation: "with-without" }), { with: "–", without: "– without" });
});
test("the periods table's judge and tokens, – for a period recorded before them", () => {
  assert.equal(judgeText({ judge_model: "claude-haiku-5-5", judge_transport: "claude-cli" }), "claude-haiku-5-5 (claude-cli)");
  assert.equal(judgeText({}), "–");
  assert.equal(tokensText({ input_tokens: 604000, output_tokens: 20004 }), "604K in, 20K out");
  assert.equal(tokensText({ input_tokens: 25000000, output_tokens: 1500000 }), "25M in, 1.5M out");
  assert.equal(tokensText({ cost_usd: 1.5 }), "–");
});

test("the picker groups periods by model, the model with the newest period first", () => {
  const g = pickerGroups(mixed);
  assert.deepEqual(g.map((x) => x.model), [O, S]);
  assert.deepEqual(g.map((x) => x.periods.map((p) => p.id)), [[5, 3], [4, 2, 1]]);
});

test("a model's line joins its own periods across the other model's", () => {
  const x = (i) => i * 10, y = (v) => v * 100;
  const sonnet = new Map([[1, 0.5], [2, 0.6], [4, 0.7]]);
  assert.equal(ratePath(mixed, sonnet, x, y), "M0.0,50.0L10.0,60.0L30.0,70.0");
  assert.equal(ratePath(mixed, new Map([[3, 0.4]]), x, y), "M20.0,40.0");
  assert.equal(ratePath(mixed, new Map(), x, y), "");
});

// Issue #119's fixture: two periods at one commit, Claude complete and Codex
// partial; case A scored with the skill by both, B by Claude alone with it and
// by Codex only without it.
const W = { commit_sha: "fixture", started_at: "2026-12-05", ablation: "with-without" };
const demoPeriods = labelPeriods([
  { ...W, id: 1, model: "Claude", vendor: "claude", claude_version: "a", partial: false },
  { ...W, id: 2, model: "Codex", vendor: "codex", claude_version: "b", partial: true },
]);
const demoRows = [[1, "A", 0.8, 0.8], [1, "B", 0, 0], [2, "A", 0.6, null], [2, "B", null, 1]]
  .map(([period_id, case_name, score, score_without]) => ({ period_id, skill: "demo", case_name, score, score_without, passes: 1, runs: 3 }));
const demoSet = { commit: "fixture", clis: { claude: "a", codex: "b" } };

// A DOM stand-in, enough for modelsTable: elements with children, attributes and text.
class FakeNode {
  constructor(tag) { this.tag = tag; this.children = []; this.attrs = {}; this.textContent = null; }
  append(...cs) { this.children.push(...cs); }
  appendChild(c) { this.children.push(c); return c; }
  setAttribute(k, v) { this.attrs[k] = v; }
  getAttribute(k) { return this.attrs[k]; }
  addEventListener() {}
  get text() { return (this.textContent ?? "") + this.children.map((c) => (typeof c === "string" ? c : c.text)).join(""); }
  find(pred) {
    if (pred(this)) return [this];
    return this.children.flatMap((c) => (typeof c === "string" ? [] : c.find(pred)));
  }
}
function renderModels(rows, periods, set) {
  globalThis.document = { createElement: (tag) => new FakeNode(tag) };
  try { return modelsTable(rows, periods, () => "#000", periods.map((p) => p.model), set); } finally { delete globalThis.document; }
}
// The rendered demo row: [header text, Claude's cell text, Codex's cell text].
function demoCells(rows = demoRows, periods = demoPeriods) {
  const t = renderModels(rows, periods, demoSet);
  const head = t.find((n) => n.tag === "thead")[0].text;
  const tds = t.find((n) => n.tag === "tr" && n.attrs.class === "skill-head")[0].children.filter((c) => c.tag === "td");
  return [head, ...tds.map((td) => td.text)];
}
const close = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test("#119 1: the Models table's header says mean score, not pass rate", () => {
  const [head] = demoCells();
  assert.match(head, /mean score/);
  assert.doesNotMatch(head, /pass rate/i);
});
test("#119 2: each model's main figure is its mean on the cases every model scored, with 1/2", () => {
  const [, claude, codex] = demoCells();
  assert.match(claude, /^80% 1\/2 shared/);
  assert.match(codex, /^60% 1\/2 shared/);
});
test("#119 3: with against without only on paired cases; Codex has none, and no figure or delta", () => {
  const [, claude, codex] = demoCells();
  assert.match(claude, /40% · 40% without · 2\/2 paired/);
  assert.match(codex, /with vs without unavailable · 0 paired/);
  assert.doesNotMatch(codex, /100%/);
  assert.doesNotMatch(codex, /pts/);
});
test("#119 4: each arm's own coverage is in the cell's text", () => {
  const [, claude, codex] = demoCells();
  assert.match(claude, /scored 2\/2 with · 2\/2 without/);
  assert.match(codex, /scored 1\/2 with · 1\/2 without/);
});
test("#119 5: no case every model scored gives the cross-model figure as unavailable, 0/N", () => {
  const rows = [{ case_name: "A", score: 0.5, score_without: null }];
  const other = [{ case_name: "B", score: 0.9, score_without: null }];
  const c = compareSkill([{ model: "x", period: { ablation: "none" }, rows }, { model: "y", period: { ablation: "none" }, rows: other }]);
  assert.equal(c.expected, 2);
  assert.equal(c.shared, 0);
  assert.deepEqual(c.models.map((m) => m.shared), [null, null]);
  const r = [[1, "A", 0.5, null], [2, "B", 0.9, null]].map(([period_id, case_name, score, score_without]) =>
    ({ period_id, skill: "demo", case_name, score, score_without }));
  const [, x, y] = demoCells(r);
  assert.match(x, /^unavailable 0\/2 shared/);
  assert.match(y, /^unavailable 0\/2 shared/);
});
test("#119 5: every case scored everywhere and in both arms gives meanOf's means, N/N", () => {
  const a = [{ case_name: "A", score: 0.8, score_without: 0.2 }, { case_name: "B", score: 0.4, score_without: 0.6 }, { case_name: "C", score: 1, score_without: 0 }];
  const b = [{ case_name: "A", score: 0.1, score_without: 0.3 }, { case_name: "B", score: 0.5, score_without: 0.7 }, { case_name: "C", score: 0.9, score_without: 0.4 }];
  const p = { ablation: "with-without" };
  const c = compareSkill([{ model: "x", period: p, rows: a }, { model: "y", period: p, rows: b }]);
  assert.equal(c.expected, 3);
  assert.equal(c.shared, 3);
  c.models.forEach((m, i) => {
    const rs = [a, b][i];
    close(m.shared, meanOf(rs, "score"));
    close(m.paired.with, meanOf(rs, "score"));
    close(m.paired.without, meanOf(rs, "score_without"));
    assert.deepEqual([m.with, m.without, m.paired.n], [3, 3, 3]);
  });
});
test("#119 6: a period run with --ablation none shows – for the without-skill arm", () => {
  const ps = demoPeriods.map((p) => (p.id === 2 ? { ...p, ablation: "none" } : p));
  const rows = demoRows.map((r) => (r.period_id === 2 ? { ...r, score_without: null, score: r.case_name === "B" ? 0.2 : r.score } : r));
  const [, claude, codex] = demoCells(rows, ps);
  assert.match(codex, /^40% 2\/2 shared/);
  assert.match(codex, /– without/);
  assert.match(codex, /scored 2\/2 with · – without/);
  assert.doesNotMatch(codex, /paired/);
  assert.match(claude, /^40% 2\/2 shared/);
  const c = compareSkill([{ model: "x", period: { ablation: "none" }, rows: [{ case_name: "A", score: 1, score_without: 0.5 }] }]);
  assert.deepEqual([c.models[0].without, c.models[0].paired], [null, null]);
});
test("#119 7: a case row keeps its scores and its runs-all-passed tooltip", () => {
  const t = renderModels(demoRows, demoPeriods, demoSet);
  const caseRows = t.find((n) => n.tag === "tr" && n.attrs.class === "case-row");
  assert.equal(caseRows.length, 2);
  const a = caseRows[0].children.filter((c) => c.tag === "td");
  assert.equal(a[0].text, "80% · 80% without");
  assert.equal(a[0].title, "1/3 runs all passed, #1 2026-12-05");
  assert.equal(a[1].text, "60% · – without");
});

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
