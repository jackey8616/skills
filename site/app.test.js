// Offline tests of the dashboard's period logic, run by hand: node site/app.test.js
// The layout itself is checked by hand in a browser; this covers the choices
// behind it: which period is shown, its change from the previous one, which
// period the 2x2s show, the grader summary, and the charts' axis labels.
"use strict";
const assert = require("node:assert/strict");
const { firstSentence, previousOf, baselineFor, shownPeriod, caseChange, axisLabel, periodLabel } = require("./app.js");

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

console.log(`\n${passed} passed, ${failed} failed`);
process.exit(failed ? 1 : 0);
