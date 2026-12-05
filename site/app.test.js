// Offline tests of the dashboard's period logic, run by hand: node site/app.test.js
// The layout itself is checked by hand in a browser; this covers the choices
// behind it: which period is shown, its change from the previous one of the
// same model, which period the 2x2s show, the grader summary, the charts' axis
// labels and their line per model, a model's latest period in the Models
// section, its commit and CLI flag, and the period picker's groups by model.
"use strict";
const assert = require("node:assert/strict");
const {
  compareAt, firstSentence, previousOf, baselineFor, shownPeriod, caseChange, axisLabel, periodLabel,
  modelsByFirst, modelsByNewest, latestForCompare, periodDiffers, previousSameModel, pickerGroups, ratePath,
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

test("periods that match in commit and CLI version raise no flag", () => {
  assert.deepEqual(periodDiffers(mid(4), mid(5)), []);
});
test("a different commit or claude --version is flagged, each as itself", () => {
  const a = M(1, S, 4, { commit_sha: "b9dc07a", claude_version: "2.1.337 (Claude Code)" });
  const b = M(2, O, 5, { commit_sha: "3f4c0ff", claude_version: "2.1.337 (Claude Code)" });
  const c = M(3, O, 5, { commit_sha: "b9dc07a", claude_version: "2.1.336 (Claude Code)" });
  assert.deepEqual(periodDiffers(a, b), [{ what: "commit", value: "b9dc07a", ref: "3f4c0ff" }]);
  assert.deepEqual(periodDiffers(c, a), [{ what: "cli", value: "2.1.336 (Claude Code)", ref: "2.1.337 (Claude Code)" }]);
  assert.deepEqual(periodDiffers(b, c).map((f) => f.what), ["commit", "cli"]);
});
test("CLI versions compare as strings, as the periods table holds them", () => {
  assert.equal(periodDiffers(M(1, S, 4, { claude_version: "2.1.337" }), M(2, O, 4)).length, 1);
});
const flagsOf = (r) => new Map(r.entries.map((e) => [e.model, periodDiffers(e.period, r.ref).map((f) => f.what)]));
test("the Models section compares at the newest commit two models ran", () => {
  // Sonnet ran a later commit alone; Sonnet and Opus share "b", the newest shared.
  const ps = [M(1, S, 3, { commit_sha: "a" }), M(2, O, 4, { commit_sha: "b" }), M(3, S, 4, { commit_sha: "b" }), M(4, S, 5, { commit_sha: "c" })];
  const r = compareAt(ps, [S, O]);
  assert.equal(r.commit, "b");
  assert.deepEqual(r.entries.map((e) => [e.model, e.period.id]), [[S, 3], [O, 2]]);
  assert.equal(r.ref.id, 3);
  assert.deepEqual([...flagsOf(r).values()], [[], []]);
});
test("at that commit, a model's latest complete period, else its newest partial one", () => {
  const ps = [M(1, S, 4, { commit_sha: "b" }), M(2, O, 4, { commit_sha: "b", partial: 1 }), M(3, S, 5, { commit_sha: "b", partial: 1 })];
  const r = compareAt(ps, [S, O]);
  assert.deepEqual(r.entries.map((e) => [e.period.id, e.partial]), [[1, false], [2, true]]);
});
test("a model with no period at that commit takes its latest, flagged against the commit's", () => {
  const ps = [M(1, H, 3, { commit_sha: "a", claude_version: "2.1.336 (Claude Code)" }), M(2, S, 4, { commit_sha: "b" }), M(3, O, 5, { commit_sha: "b" })];
  const r = compareAt(ps, [O, S, H]);
  assert.equal(r.commit, "b");
  assert.equal(r.ref.id, 3);
  const f = flagsOf(r);
  assert.deepEqual(f.get(O), []);
  assert.deepEqual(f.get(S), []);
  assert.deepEqual(f.get(H), ["commit", "cli"]);
});
test("with no commit two models ran, each model's latest, flagged against the newest", () => {
  const ps = [M(1, S, 4, { commit_sha: "a" }), M(2, O, 5, { commit_sha: "b", claude_version: "2.1.338 (Claude Code)" })];
  const r = compareAt(ps, [O, S]);
  assert.equal(r.commit, null);
  assert.equal(r.ref.id, 2);
  assert.deepEqual(flagsOf(r).get(S), ["commit", "cli"]);
  assert.deepEqual(flagsOf(r).get(O), []);
});
test("a model with no period at all has nothing to compare", () => {
  assert.deepEqual(compareAt(mixed, [S, H]).entries.map((e) => e.model), [S]);
});
test("on bench.db's periods, #4 and #5 at b9dc07a", () => {
  const ps = [M(1, S, 4, { commit_sha: "3f4c0ff" }), M(2, S, 4, { commit_sha: "b46dd81" }), M(3, O, 4, { commit_sha: "49e95e2" }), M(4, S, 5, { commit_sha: "b9dc07a" }), M(5, O, 5, { commit_sha: "b9dc07a" })];
  const r = compareAt(ps, [O, S]);
  assert.equal(r.commit, "b9dc07a");
  assert.deepEqual(r.entries.map((e) => e.period.id), [5, 4]);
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

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
