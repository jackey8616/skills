'use strict';
// sketch.js against made-up glyphs (every ASCII character a square 500 units
// wide, the space 250, é too) and the stand-in rough.js, from the home
// SKETCH_DIAGRAM_HOME names. Run by sketch.test.sh.
const assert = require('assert');
const fs = require('fs');
const os = require('os');
const path = require('path');

const { Sketch } = require(path.join(__dirname, '..', 'scripts', 'sketch.js'));

let pass = 0;
let fail = 0;
function t(name, fn) {
  try {
    fn();
    pass++;
    console.log(`  ok   ${name}`);
  } catch (e) {
    fail++;
    console.log(`  FAIL ${name} — got: ${e.message.split('\n')[0]}`);
  }
}
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'sketch-test-'));
const quiet = (fn) => {
  const log = console.log;
  const lines = [];
  console.log = (s) => lines.push(String(s));
  const code = process.exitCode;
  try { return { r: fn(), lines }; } finally { console.log = log; process.exitCode = code; }
};
const render = (d, name = 'out.svg') => {
  const file = path.join(tmp, name);
  const { r, lines } = quiet(() => d.render(file));
  return { ...r, lines, svg: fs.readFileSync(file, 'utf8'), file };
};
const kinds = (problems) => problems.map((p) => p.split(':')[0]);

console.log('text');
t('width: 500 units a character at 16 px is 8 px; the space 4', () => {
  const d = new Sketch();
  assert.strictEqual(d.width('ab', 16), 16);
  assert.strictEqual(d.width('a b', 20), 25);
});
t('width: ✓ ○ → are drawn as strokes, 0.75, 0.7 and 1 em', () => {
  const d = new Sketch();
  assert.strictEqual(d.width('✓○→', 20), 15 + 14 + 20);
});
t('a character the font lacks stops the script, naming it and its code point', () => {
  const d = new Sketch();
  assert.throws(() => d.text('naïve', 0, 0), /no glyph for "ï" \(U\+00EF\), in "naïve"/);
});
t('centered text needs a width', () => {
  const d = new Sketch();
  assert.throws(() => d.text('x', 0, 0, { align: 'center' }), /centered text needs w/);
});
t('right-aligned text ends at x', () => {
  const d = new Sketch();
  const s = d.text('abcd', 200, 0, { align: 'right' });
  assert.deepStrictEqual([s.box.x, s.box.w], [168, 32]);
});

console.log('shapes');
t('box: 52 high, its text 20 px and 24 px of padding each side', () => {
  const d = new Sketch();
  const b = d.box('abcd', { x: 30, y: 30, role: 'script' });
  assert.deepStrictEqual([b.w, b.h, b.stroke, b.fill], [40 + 48, 52, '#099268', '#c3fae8']);
});
t('box: cx centers it', () => {
  const d = new Sketch();
  const b = d.box('abcd', { cx: 200, y: 30 });
  assert.strictEqual(b.cx, 200);
});
t('card: 64 high with one line, 86 with two, as wide as its widest line and padding', () => {
  const d = new Sketch();
  const one = d.card('ab', ['abcdefghij'], { x: 30, y: 30 });
  const two = d.card('ab', ['a', 'abcdefghijkl'], { x: 30, y: 200 });
  assert.deepStrictEqual([one.h, one.w, two.h, two.w], [64, 80 + 48, 86, 96 + 48]);
});
t('card: a line given as [text, color] takes the color', () => {
  const d = new Sketch();
  d.card('ab', [['cd', '#6741d9']], { x: 30, y: 30 });
  assert.strictEqual(d.items.find((i) => i.str === 'cd').color, '#6741d9');
});
t('card with no lines is a box', () => {
  const d = new Sketch();
  assert.strictEqual(d.card('ab', [], { x: 30, y: 30 }).kind, 'box');
});
t('an unknown role is refused, naming the roles', () => {
  const d = new Sketch();
  assert.throws(() => d.box('a', { x: 0, y: 0, role: 'robot' }), /no role "robot"; the roles are script, model, person, data, warn, plain/);
});
t('below: 56 under a shape, or the gap given', () => {
  const d = new Sketch();
  const b = d.box('a', { x: 30, y: 30 });
  assert.deepStrictEqual([d.below(b), d.below(b, 10)], [138, 92]);
});
t('frame: content starts under its title and lines; close() pads 24 under the last shape', () => {
  const d = new Sketch();
  const f = d.frame({ x: 30, y: 100, w: 300, title: 'paths', lines: ['one', 'two'] });
  assert.strictEqual(f.inner, 100 + 44 + 40 + 26);
  const b = d.box('a', { x: 60, y: f.inner });
  d.close(f, b);
  assert.strictEqual(f.bottom, b.bottom + 24);
  assert.ok(f.dashed);
});

console.log('lines');
t('down: from 6 under a to 8 over b, at b.cx where a spans it', () => {
  const d = new Sketch();
  const a = d.box('aaaa', { cx: 100, y: 30 });
  const b = d.box('b', { cx: 100, y: 150 });
  assert.deepStrictEqual(d.down(a, b).points, [[100, 88], [100, 142]]);
});
t('split: one line down to the middle, an arrow along and down into each', () => {
  const d = new Sketch();
  const a = d.box('a', { cx: 200, y: 30 });
  const l = d.box('l', { cx: 100, y: 200 });
  const r = d.box('r', { cx: 300, y: 200 });
  const arrows = d.split(a, [l, r]);
  const y = 82 + (200 - 82) / 2;
  assert.deepStrictEqual(arrows.map((x) => x.points), [[[200, y], [100, y], [100, 192]], [[200, y], [300, y], [300, 192]]]);
  assert.ok(arrows.every((x) => x.head));
});
t('join: a line from each down and along, one arrow down into the target', () => {
  const d = new Sketch();
  const l = d.box('l', { cx: 100, y: 30 });
  const r = d.box('r', { cx: 300, y: 30 });
  const b = d.box('b', { cx: 200, y: 200 });
  const a = d.join([l, r], b, { y: 140 });
  assert.deepStrictEqual(a.points, [[200, 140], [200, 192]]);
  assert.strictEqual(d.items.filter((i) => i.kind === 'line' && !i.head).length, 2);
});
t('label: returns where the line stops and starts, 6 px either side', () => {
  const d = new Sketch();
  assert.deepStrictEqual(d.label('abcd', 100, 50), { left: 84 - 6, right: 116 + 6 });
});
t('tag: orange, ending in ○', () => {
  const d = new Sketch();
  const s = d.tag('#12', 30, 30);
  assert.deepStrictEqual([s.str, s.color], ['#12 ○', '#e8590c']);
});

console.log('checks');
function clean() {
  const d = new Sketch({ title: 'A & B' });
  const a = d.card('start', ['a line'], { cx: 200, y: 30, w: 200, role: 'person' });
  const f = d.frame({ x: 30, y: d.below(a, 64), w: 340, title: 'path' });
  const b = d.card('step', ['does it'], { cx: 200, y: f.inner, w: 200, role: 'script' });
  d.close(f, b);
  d.arrow([[200, a.bottom + 6], [200, f.top - 8]], { from: a, to: f });
  d.down(b, d.box('end', { cx: 200, y: d.below(f), role: 'data' }));
  d.legend(30, 520, [['script', 'script'], ['person', 'person']]);
  return d;
}
t('a clean layout has no problems', () => {
  assert.deepStrictEqual(clean().check(), []);
});
t('overflow: a line wider than its box', () => {
  const d = new Sketch();
  d.card('t', ['a line far too long for this box'], { x: 300, y: 30, w: 80 });
  assert.deepStrictEqual(kinds(d.check()), ['overflow']);
});
t('overlap: two boxes on each other', () => {
  const d = new Sketch();
  d.box('a', { x: 30, y: 30 });
  d.box('b', { x: 50, y: 40 });
  assert.ok(kinds(d.check()).includes('overlap'));
});
t('frame: a box across a frame\'s edge', () => {
  const d = new Sketch();
  const f = d.frame({ x: 30, y: 30, w: 200 });
  const b = d.box('a', { x: 200, y: 60 });
  d.close(f, b);
  assert.deepStrictEqual(kinds(d.check()), ['frame']);
});
t('text-over-box and text-overlap: a label on a box, two labels on each other', () => {
  const d = new Sketch();
  d.box('a', { x: 30, y: 30, w: 200 });
  d.text('stray', 40, 40);
  d.text('one', 300, 300);
  d.text('two', 305, 302);
  assert.deepStrictEqual(kinds(d.check()).sort(), ['text-over-box', 'text-overlap']);
});
t('line-through-box: an arrow across a box it doesn\'t join', () => {
  const d = new Sketch();
  const a = d.box('a', { cx: 100, y: 30 });
  d.box('in the way', { cx: 100, y: 150 });
  const c = d.box('c', { cx: 100, y: 300 });
  d.down(a, c);
  assert.deepStrictEqual(kinds(d.check()), ['line-through-box', 'line-through-text']);
});
t('line-through-text: an arrow across a label', () => {
  const d = new Sketch();
  d.text('label', 80, 100);
  d.arrow([[100, 50], [100, 200]]);
  assert.deepStrictEqual(kinds(d.check()), ['line-through-text']);
});
t('an arrow may touch the boxes it names in from and to, and their text', () => {
  const d = new Sketch();
  const a = d.box('a', { x: 30, y: 30 });
  const b = d.box('b', { x: 30, y: 200 });
  d.arrow([[50, 50], [50, 220]], { from: a, to: b });
  assert.deepStrictEqual(d.check(), []);
});
t('off-page: something above y = 0', () => {
  const d = new Sketch();
  d.box('a', { x: 30, y: -10 });
  assert.deepStrictEqual(kinds(d.check()), ['off-page']);
});

console.log('render');
t('writes the SVG: no <text>, a <use> per glyph, its title escaped, a white page', () => {
  const r = render(clean());
  assert.ok(!/<text[\s>]/.test(r.svg), 'a <text> element');
  assert.ok(/<use xlink:href="#g115" x="0"\/>/.test(r.svg), 'no <use> for "s"');
  assert.ok(r.svg.includes('<title id="t">A &amp; B</title>'));
  assert.ok(r.svg.includes(`<rect width="${r.width}" height="${r.height}" fill="#ffffff"/>`));
});
t('the page is the drawing and a 30 px margin past its right and bottom', () => {
  const d = new Sketch();
  d.box('abcd', { x: 30, y: 30 });
  const r = render(d);
  assert.deepStrictEqual([r.width, r.height], [30 + 88 + 30, 30 + 52 + 30]);
});
t('a frame is dashed, 10 8', () => {
  const r = render(clean());
  assert.ok(r.svg.includes('stroke-dasharray="10 8"'));
});
t('✓ ○ → are drawn as strokes, with no glyph for them', () => {
  const d = new Sketch();
  d.text('a ✓ ○ →', 30, 30);
  const r = render(d);
  assert.ok(!/#g(10003|9675|8594)"/.test(r.svg));
  assert.strictEqual((r.svg.match(/<path d="M /g) || []).length > 3, true);
});
t('prints its status line, and a PROBLEM line per problem, exit status 1', () => {
  const d = new Sketch();
  d.box('a', { x: 30, y: 30 });
  d.box('b', { x: 50, y: 40 });
  const log = console.log;
  const lines = [];
  console.log = (s) => lines.push(String(s));
  const before = process.exitCode;
  try { d.render(path.join(tmp, 'bad.svg')); } finally { console.log = log; }
  const code = process.exitCode;
  process.exitCode = before;
  assert.match(lines[0], /^SVG \S+bad\.svg \d+x\d+ items=4 problems=\d+$/);
  assert.ok(lines.slice(1).length >= 1 && lines.slice(1).every((l) => l.startsWith('PROBLEM ')));
  assert.ok(lines.includes('PROBLEM overlap: "a" and "b" overlap'));
  assert.strictEqual(code, 1);
});
t('a clean render prints problems=0 and leaves the exit status alone', () => {
  const r = render(clean());
  assert.match(r.lines[0], /problems=0$/);
  assert.strictEqual(r.lines.length, 1);
});
t('the same layout writes the same bytes', () => {
  assert.strictEqual(render(clean(), 'a.svg').svg, render(clean(), 'b.svg').svg);
});
t('a box added first leaves every other shape\'s strokes as they were', () => {
  const before = render(clean(), 'c.svg').svg.split('\n');
  const d = new Sketch({ title: 'A & B' });
  d.box('new', { x: 500, y: 30 });
  const a = d.card('start', ['a line'], { cx: 200, y: 30, w: 200, role: 'person' });
  const f = d.frame({ x: 30, y: d.below(a, 64), w: 340, title: 'path' });
  const b = d.card('step', ['does it'], { cx: 200, y: f.inner, w: 200, role: 'script' });
  d.close(f, b);
  d.arrow([[200, a.bottom + 6], [200, f.top - 8]], { from: a, to: f });
  d.down(b, d.box('end', { cx: 200, y: d.below(f), role: 'data' }));
  d.legend(30, 520, [['script', 'script'], ['person', 'person']]);
  const after = render(d, 'd.svg').svg.split('\n');
  const body = (lines) => lines.filter((l) => l.startsWith('<path') || l.startsWith('<g '));
  const missing = body(before).filter((l) => !after.includes(l));
  assert.deepStrictEqual(missing, []);
  assert.ok(body(after).length > body(before).length);
});
t('seed: another seed draws the same layout with other strokes', () => {
  const one = render(clean(), 'e.svg').svg;
  const d = clean();
  d.salt = '2';
  assert.notStrictEqual(render(d, 'f.svg').svg, one);
});
t('no glyphs.json: tells you to run setup.sh', () => {
  assert.throws(() => new Sketch({ home: path.join(tmp, 'nothing') }), /no .*glyphs\.json\. Run setup\.sh first\./);
});

console.log('example');
t('assets/example.js renders with no problems', () => {
  const out = path.join(tmp, 'example.svg');
  const { execFileSync } = require('child_process');
  const stdout = execFileSync('node', [path.join(__dirname, '..', 'assets', 'example.js'), out], { encoding: 'utf8' });
  assert.match(stdout, /^SVG \S+example\.svg \d+x\d+ items=\d+ problems=0\n$/);
});

fs.rmSync(tmp, { recursive: true, force: true });
console.log(`\n${pass} passed, ${fail} failed`);
process.exitCode = fail ? 1 : 0;
