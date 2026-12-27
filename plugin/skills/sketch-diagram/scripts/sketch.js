'use strict';
// sketch.js: hand-drawn diagrams as one SVG. rough.js draws the strokes, and the
// text is Excalifont's glyphs drawn as outlines, so the SVG needs no font and
// looks the same wherever it's shown. Each shape's strokes are seeded from a
// hash of what it is and where it sits, so the same layout script writes the
// same bytes every time, and an edit redraws only the shapes it touches.
//
//   const { Sketch } = require('<skill>/scripts/sketch.js');
//   const d = new Sketch({ title: 'How an import runs' });
//   const a = d.card('fetch.py', ['pulls yesterday\'s rows'], { x: 30, y: 30, role: 'script' });
//   const b = d.box('the dashboard', { cx: a.cx, y: d.below(a), role: 'data' });
//   d.down(a, b);
//   d.render('import.svg');
//
// rough.js and the glyphs come from the directory setup.sh fills:
// $SKETCH_DIAGRAM_HOME, else ${XDG_CACHE_HOME:-~/.cache}/sketch-diagram.

const fs = require('fs');
const os = require('os');
const path = require('path');

const INK = '#1e1e1e';
const GREY = '#495057';
const ROLES = {
  script: ['#099268', '#c3fae8'], // a step a script or tool takes, no model
  model: ['#6741d9', '#e5dbff'],  // a step a model takes
  person: ['#1971c2', '#d0ebff'], // what a person does or decides
  data: ['#495057', '#f1f3f5'],   // what's kept: a file, a record, a page, a status
  warn: ['#e8590c', '#fff4e6'],   // what's open, risky or broken
  plain: ['#1e1e1e', '#ffffff'],
};
const OPEN = '#e8590c';
const DONE = '#2f9e44';
// drawn as strokes, not glyphs: their width, in ems
const SPECIAL = { '✓': 0.75, '○': 0.7, '→': 1.0 };
const GAP = 56;         // between two boxes in a column
const PAD = 24;         // each side of a box's widest line
const LINE = 22;        // between the lines under a card's title
const ARROW_START = 6;  // an arrow starts this far from its box
const ARROW_END = 8;    // and its head stops this far short of the next

function home() {
  if (process.env.SKETCH_DIAGRAM_HOME) return process.env.SKETCH_DIAGRAM_HOME;
  const cache = process.env.XDG_CACHE_HOME || path.join(os.homedir(), '.cache');
  return path.join(cache, 'sketch-diagram');
}

const round1 = (v) => Math.round(v * 10) / 10;
const fmt = (d) => d.replace(/-?\d+\.\d+/g, (v) => String(round1(+v)));
const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// A rectangle on the page: a box, a card, a frame, a chip or a swatch.
class Shape {
  constructor(kind, x, y, w, h, o) {
    Object.assign(this, { kind, x, y, w, h, stroke: o.stroke, fill: o.fill, dashed: !!o.dashed, strokeWidth: o.strokeWidth || 2, name: o.name || '' });
  }
  get left() { return this.x; }
  get right() { return this.x + this.w; }
  get top() { return this.y; }
  get bottom() { return this.y + this.h; }
  get cx() { return this.x + this.w / 2; }
  get cy() { return this.y + this.h / 2; }
}

class Sketch {
  // o.title: the SVG's accessible title. o.seed: mixed into every shape's seed;
  // change it to draw the same layout with other wobbles.
  // o.home: where setup.sh put rough.js and the glyphs.
  constructor(o = {}) {
    this.dir = o.home || home();
    const glyphFile = path.join(this.dir, 'glyphs.json');
    if (!fs.existsSync(glyphFile)) {
      throw new Error(`sketch.js: no ${glyphFile}. Run setup.sh first.`);
    }
    const g = JSON.parse(fs.readFileSync(glyphFile, 'utf8'));
    this.glyphs = g.glyphs;
    this.upm = g.unitsPerEm;
    this.title = o.title || 'Diagram';
    this.salt = String(o.seed === undefined ? '' : o.seed);
    this.items = [];
    this.roles = ROLES;
    this.colors = { ink: INK, grey: GREY, open: OPEN, done: DONE };
    this.GAP = GAP;
    this.PAD = PAD;
  }

  // a shape's seed: FNV-1a over what it is and where it sits
  seedOf(i) {
    let key = this.salt;
    if (i instanceof Shape) key += `${i.kind}|${i.name}|${i.x}|${i.y}|${i.w}|${i.h}`;
    else if (i.kind === 'text') key += `text|${i.str}|${i.x}|${i.y}|${i.size}|${i.align}`;
    else key += `line|${JSON.stringify(i.points)}`;
    let h = 0x811c9dc5;
    for (let k = 0; k < key.length; k++) {
      h ^= key.charCodeAt(k);
      h = Math.imul(h, 0x01000193) >>> 0;
    }
    return 1 + (h % 2000000000);
  }

  // ---------- text ----------
  glyph(ch, where) {
    const g = this.glyphs[ch.codePointAt(0)];
    if (!g) {
      const cp = ch.codePointAt(0).toString(16).toUpperCase().padStart(4, '0');
      throw new Error(`sketch.js: Excalifont has no glyph for "${ch}" (U+${cp}), in "${where}"`);
    }
    return g;
  }
  adv(ch, size, where = ch) {
    if (SPECIAL[ch] !== undefined) return SPECIAL[ch] * size;
    return this.glyph(ch, where).adv * size / this.upm;
  }
  // how wide a line of text is drawn, in px
  width(str, size = 16) {
    return [...str].reduce((a, ch) => a + this.adv(ch, size, str), 0);
  }

  // A line or lines of text. o.size (16), o.color (grey), o.align: left (x is the
  // left edge), center (centered in x..x+o.w) or right (x is the right edge).
  // o.in: the shape it must stay inside.
  text(str, x, y, o = {}) {
    const size = o.size || 16;
    const lines = String(str).split('\n');
    const tw = Math.max(...lines.map((l) => this.width(l, size)));
    const align = o.align || 'left';
    if (align === 'center' && o.w === undefined) throw new Error(`sketch.js: centered text needs w, in "${str}"`);
    let left = x;
    if (align === 'center') left = x + (o.w - tw) / 2;
    if (align === 'right') left = x - tw;
    const t = {
      kind: 'text', str: String(str), lines, size, color: o.color || GREY, align, x, w: o.w, y,
      owner: o.in || null,
      box: { x: left, y, w: tw, h: lines.length * size * 1.25 },
    };
    this.items.push(t);
    return t;
  }

  // ---------- shapes ----------
  // o.role (one of ROLES) or o.stroke and o.fill; o.dashed; o.name, for checks.
  rect(x, y, w, h, o = {}) {
    const [stroke, fill] = o.role ? this.role(o.role) : [o.stroke || INK, o.fill || 'none'];
    const s = new Shape(o.kind || 'rect', x, y, w, h, { ...o, stroke: o.stroke || stroke, fill: o.fill || fill });
    this.items.push(s);
    return s;
  }
  role(name) {
    const r = ROLES[name];
    if (!r) throw new Error(`sketch.js: no role "${name}"; the roles are ${Object.keys(ROLES).join(', ')}`);
    return r;
  }
  // where a shape goes: o.x, its left edge, or o.cx, its center
  place(o, w) {
    if (o.cx !== undefined) return o.cx - w / 2;
    if (o.x !== undefined) return o.x;
    throw new Error('sketch.js: give x or cx');
  }

  // A one-line box, as wide as its text and PAD each side, or o.w.
  box(str, o = {}) {
    const size = o.size || 20;
    const h = o.h || 52;
    const w = o.w || round1(this.width(str, size) + 2 * PAD);
    const x = this.place(o, w);
    const r = this.rect(x, o.y, w, h, { role: o.role || 'plain', name: str, kind: 'box' });
    this.text(str, x, o.y + (h - size * 1.25) / 2, { size, color: INK, align: 'center', w, in: r });
    return r;
  }

  // A box with a title and a line or more under it, all centered. A line given
  // as [text, color] is drawn in that color. Width: the widest line and PAD each
  // side, or o.w.
  card(title, lines = [], o = {}) {
    if (!lines.length) return this.box(title, o);
    const strs = lines.map((l) => (Array.isArray(l) ? l[0] : l));
    const fit = Math.max(this.width(title, 20), ...strs.map((s) => this.width(s, 16))) + 2 * PAD;
    const w = o.w || round1(fit);
    const h = 64 + (lines.length - 1) * LINE;
    const x = this.place(o, w);
    const r = this.rect(x, o.y, w, h, { role: o.role || 'plain', name: title, kind: 'card' });
    this.text(title, x, o.y + 8, { size: 20, color: INK, align: 'center', w, in: r });
    lines.forEach((l, i) => {
      const [str, color] = Array.isArray(l) ? l : [l, GREY];
      this.text(str, x, o.y + 35 + i * LINE, { align: 'center', w, in: r, color });
    });
    return r;
  }

  // A small label box, 30 high: a status, a result, a name in a list.
  chip(str, o = {}) {
    const w = o.w || round1(this.width(str, 16) + 32);
    const x = this.place(o, w);
    const r = this.rect(x, o.y - 5, w, 30, { role: o.role || 'data', name: str, kind: 'chip' });
    this.text(str, x, o.y, { color: INK, align: 'center', w, in: r });
    return r;
  }

  // A dashed frame around a group of boxes that belong together: a title, a line
  // or two under it, and the content below. Close it once its content is placed:
  // d.close(frame, lastShape).
  frame(o = {}) {
    const f = this.rect(o.x, o.y, o.w, 0, { stroke: GREY, fill: 'none', dashed: true, strokeWidth: 1, name: o.title || 'frame', kind: 'frame' });
    if (o.title) this.text(o.title, o.x, o.y + 16, { size: 20, color: INK, align: 'center', w: o.w, in: f });
    (o.lines || []).forEach((l, i) => this.text(l, o.x, o.y + 44 + i * 20, { align: 'center', w: o.w, in: f }));
    f.inner = o.y + (o.title ? 44 : 16) + (o.lines || []).length * 20 + 26;
    return f;
  }
  // grow a frame to hold everything down to a shape's bottom, and pad past it
  close(f, last, pad = 24) {
    f.h = round1(last.bottom + pad - f.y);
    return f;
  }

  // ---------- lines ----------
  // An arrow through points [[x, y], ...]. o.head (true), o.dashed, o.color,
  // o.from and o.to: the shapes it joins, which it may touch.
  arrow(points, o = {}) {
    const a = {
      kind: 'line', points, head: o.head !== false, dashed: !!o.dashed, color: o.color || INK,
      strokeWidth: o.strokeWidth || 2, ends: [o.from, o.to].filter(Boolean),
    };
    this.items.push(a);
    return a;
  }
  line(points, o = {}) { return this.arrow(points, { ...o, head: false }); }

  // straight down from a's bottom to b's top, at o.x, else where both span, else at b.cx
  down(a, b, o = {}) {
    const x = o.x !== undefined ? o.x : (b.cx >= a.left && b.cx <= a.right ? b.cx : a.cx);
    return this.arrow([[x, a.bottom + ARROW_START], [x, b.top - ARROW_END]], { from: a, to: b, ...o });
  }
  // straight right from a's right edge to b's left, at o.y, else at b.cy
  rightTo(a, b, o = {}) {
    const y = o.y !== undefined ? o.y : b.cy;
    return this.arrow([[a.right + ARROW_START, y], [b.left - ARROW_END, y]], { from: a, to: b, ...o });
  }
  // one box into several below it: down, along at o.y, and down into each
  split(from, tos, o = {}) {
    const top = Math.min(...tos.map((t) => t.top));
    const y = o.y !== undefined ? o.y : round1(from.bottom + (top - from.bottom) / 2);
    this.line([[from.cx, from.bottom + ARROW_START], [from.cx, y]], { from });
    return tos.map((t) => this.arrow(t.cx === from.cx ? [[t.cx, y], [t.cx, t.top - ARROW_END]]
      : [[from.cx, y], [t.cx, y], [t.cx, t.top - ARROW_END]], { to: t }));
  }
  // several boxes into one below them: down from each, along at o.y, and down into it
  join(froms, to, o = {}) {
    const bottom = Math.max(...froms.map((f) => f.bottom));
    const y = o.y !== undefined ? o.y : round1(bottom + (to.top - bottom) / 2);
    froms.forEach((f) => this.line(f.cx === to.cx ? [[f.cx, f.bottom + ARROW_START], [f.cx, y]]
      : [[f.cx, f.bottom + ARROW_START], [f.cx, y], [to.cx, y]], { from: f }));
    return this.arrow([[to.cx, y], [to.cx, to.top - ARROW_END]], { to });
  }

  // A label a line breaks around, centered at (cx, cy). Returns where the gap
  // starts and ends, so the line can stop and start again either side of it.
  label(str, cx, cy, o = {}) {
    const w = this.width(str, o.size || 16);
    this.text(str, cx - w / 2, cy - (o.size || 16) * 0.625, { color: INK, ...o });
    return { left: cx - w / 2 - ARROW_START, right: cx + w / 2 + ARROW_START };
  }

  // An open issue or question beside a box, in orange with ○ after it.
  tag(str, x, y, o = {}) {
    return this.text(`${str} ○`, x, y, { color: OPEN, align: o.align || 'left', ...o });
  }

  // A row of swatches and what each color means: [[label, role], ...].
  legend(x, y, entries) {
    let lx = x;
    for (const [label, role] of entries) {
      this.rect(lx, y + 1, 18, 18, { role, name: `swatch ${label}`, kind: 'swatch' });
      this.text(label, lx + 28, y);
      lx += 28 + this.width(label, 16) + 34;
    }
    return y + 20;
  }

  // where the next box in a column starts
  below(s, gap = GAP) { return round1(s.bottom + gap); }

  // ---------- checks ----------
  // Everything a layout gets wrong that a script can see: a label past its box,
  // boxes or labels on top of each other, a box across a frame's edge, a line
  // through a box or a label, something off the page.
  check() {
    const problems = [];
    const shapes = this.items.filter((i) => i instanceof Shape);
    const solid = shapes.filter((s) => s.kind !== 'frame');
    const frames = shapes.filter((s) => s.kind === 'frame');
    const texts = this.items.filter((i) => i.kind === 'text');
    const lines = this.items.filter((i) => i.kind === 'line');
    const quote = (s) => `"${s.length > 40 ? `${s.slice(0, 37)}...` : s}"`;
    const nameOf = (s) => quote(s.name || s.kind);
    const overlap = (a, b, slack = 0) => a.x + slack < b.x + b.w && b.x + slack < a.x + a.w
      && a.y + slack < b.y + b.h && b.y + slack < a.y + a.h;
    const rectOf = (s) => ({ x: s.x, y: s.y, w: s.w, h: s.h });

    for (const t of texts) {
      if (t.owner && t.owner.kind !== 'frame') {
        const o = t.owner;
        if (t.box.x < o.x + 6 || t.box.x + t.box.w > o.x + o.w - 6 || t.box.y < o.y || t.box.y + t.box.h > o.y + o.h + 1) {
          problems.push(`overflow: ${quote(t.str)} doesn't fit in ${nameOf(o)}; widen the box or shorten the line`);
        }
      }
    }
    for (let i = 0; i < solid.length; i++) {
      for (let j = i + 1; j < solid.length; j++) {
        if (overlap(solid[i], solid[j], 1)) problems.push(`overlap: ${nameOf(solid[i])} and ${nameOf(solid[j])} overlap`);
      }
    }
    for (const f of frames) {
      for (const s of solid) {
        const inside = s.x >= f.x && s.right <= f.right && s.y >= f.y && s.bottom <= f.bottom;
        if (!inside && overlap(s, f, 1)) problems.push(`frame: ${nameOf(s)} crosses the edge of frame ${nameOf(f)}`);
      }
    }
    for (const t of texts) {
      for (const s of solid) {
        if (s !== t.owner && overlap(t.box, rectOf(s), 1)) problems.push(`text-over-box: ${quote(t.str)} lies on ${nameOf(s)}`);
      }
    }
    for (let i = 0; i < texts.length; i++) {
      for (let j = i + 1; j < texts.length; j++) {
        if (overlap(texts[i].box, texts[j].box, 1)) problems.push(`text-overlap: ${quote(texts[i].str)} and ${quote(texts[j].str)} overlap`);
      }
    }
    for (const l of lines) {
      for (let k = 1; k < l.points.length; k++) {
        const [p, q] = [l.points[k - 1], l.points[k]];
        for (const s of solid) {
          if (!l.ends.includes(s) && segmentHits(p, q, shrink(rectOf(s), 2))) {
            problems.push(`line-through-box: a line from (${p}) to (${q}) crosses ${nameOf(s)}`);
          }
        }
        for (const t of texts) {
          if (t.owner && l.ends.includes(t.owner)) continue;
          if (segmentHits(p, q, shrink(t.box, 2))) problems.push(`line-through-text: a line from (${p}) to (${q}) crosses ${quote(t.str)}`);
        }
      }
    }
    for (const [x, y, what] of this.extents()) {
      if (x < 0 || y < 0) problems.push(`off-page: ${what} starts at (${round1(x)}, ${round1(y)}); keep everything at x, y >= 0`);
    }
    return [...new Set(problems)];
  }

  // the top-left corner of everything, for the page's size and off-page checks
  extents() {
    const out = [];
    for (const i of this.items) {
      if (i instanceof Shape) out.push([i.x, i.y, i.name || i.kind, i.right, i.bottom]);
      else if (i.kind === 'text') out.push([i.box.x, i.box.y, `"${i.str}"`, i.box.x + i.box.w, i.box.y + i.box.h]);
      else {
        const xs = i.points.map((p) => p[0]);
        const ys = i.points.map((p) => p[1]);
        out.push([Math.min(...xs), Math.min(...ys), 'a line', Math.max(...xs), Math.max(...ys)]);
      }
    }
    return out;
  }

  // ---------- render ----------
  // Writes the SVG, prints one SVG line and a PROBLEM line for each check that
  // fails, and returns { width, height, problems }. A problem sets the exit
  // status to 1; the SVG is written either way, so it can be looked at.
  render(file, o = {}) {
    const rough = require(path.join(this.dir, 'rough.cjs.js'));
    const gen = rough.generator();
    const margin = o.margin === undefined ? 30 : o.margin;
    const ext = this.extents();
    const width = Math.ceil(Math.max(...ext.map((e) => e[3])) + margin);
    const height = Math.ceil(Math.max(...ext.map((e) => e[4])) + margin);
    const used = new Set();
    const out = [];
    const opts = (i, extra = {}) => ({ seed: i.seed, roughness: 1, stroke: i.stroke || i.color, strokeWidth: 1.8 * i.strokeWidth / 2, ...extra });
    const paths = (drawable, dash) => gen.toPaths(drawable).map((p) => `<path d="${fmt(p.d)}" fill="${p.fill || 'none'}" stroke="${p.stroke}" stroke-width="${p.strokeWidth}" stroke-linecap="round" stroke-linejoin="round"${dash ? ' stroke-dasharray="10 8"' : ''}/>`).join('');

    for (const i of this.items) i.seed = this.seedOf(i);
    for (const i of this.items) {
      if (i instanceof Shape) {
        const { x, y, w, h } = i;
        const r = Math.min(10, 0.25 * Math.min(w, h));
        const d = `M ${x + r} ${y} L ${x + w - r} ${y} Q ${x + w} ${y}, ${x + w} ${y + r} L ${x + w} ${y + h - r} `
          + `Q ${x + w} ${y + h}, ${x + w - r} ${y + h} L ${x + r} ${y + h} Q ${x} ${y + h}, ${x} ${y + h - r} L ${x} ${y + r} Q ${x} ${y}, ${x + r} ${y}`;
        const fill = i.fill === 'none' ? {} : { fill: i.fill, fillStyle: 'solid' };
        out.push(paths(gen.path(d, opts(i, { ...fill, preserveVertices: true })), i.dashed));
      } else if (i.kind === 'text') {
        this.renderText(i, out, used, gen, paths);
      } else {
        const o2 = opts(i);
        out.push(paths(gen.linearPath(i.points, o2), i.dashed));
        if (i.head) {
          const [x2, y2] = i.points[i.points.length - 1];
          const [x1, y1] = i.points[i.points.length - 2];
          const a = Math.atan2(y2 - y1, x2 - x1);
          for (const s of [-1, 1]) {
            const hx = x2 - 14 * Math.cos(a + s * 0.47);
            const hy = y2 - 14 * Math.sin(a + s * 0.47);
            out.push(paths(gen.line(x2, y2, hx, hy, { ...o2, seed: i.seed + (s > 0 ? 7 : 3) })));
          }
        }
      }
    }
    const defs = [...used].sort((a, b) => a - b)
      .map((cp) => `<path id="g${cp}" d="${this.glyphs[cp].d}"/>`).join('');
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 ${width} ${height}" width="${width}" height="${height}" role="img" aria-labelledby="t">
<title id="t">${esc(this.title)}</title>
<defs>${defs}</defs>
<rect width="${width}" height="${height}" fill="#ffffff"/>
${out.join('\n')}
</svg>
`;
    fs.writeFileSync(file, svg);
    const problems = this.check();
    console.log(`SVG ${file} ${width}x${height} items=${this.items.length} problems=${problems.length}`);
    for (const p of problems) console.log(`PROBLEM ${p}`);
    if (problems.length) process.exitCode = 1;
    return { width, height, problems };
  }

  renderText(t, out, used, gen, paths) {
    const size = t.size;
    const lh = size * 1.25;
    const offset = size * 0.886 + (lh - size * 1.26) / 2;
    t.lines.forEach((line, n) => {
      const lw = this.width(line, size);
      let x = t.box.x;
      if (t.align === 'center') x = t.x + (t.w - lw) / 2;
      if (t.align === 'right') x = t.x - lw;
      const base = t.y + n * lh + offset;
      let run = [];
      let runX = x;
      let cx = x;
      let k = 0;
      const flush = () => {
        let ax = 0;
        const uses = run.map((ch) => {
          const cp = ch.codePointAt(0);
          const g = this.glyphs[cp];
          const u = ch === ' ' ? '' : `<use xlink:href="#g${cp}" x="${ax}"/>`;
          if (ch !== ' ') used.add(cp);
          ax += g.adv;
          return u;
        }).join('');
        if (uses) out.push(`<g transform="translate(${round1(runX)} ${round1(base)}) scale(${size / this.upm})" fill="${t.color}">${uses}</g>`);
        run = [];
      };
      for (const ch of line) {
        if (SPECIAL[ch] !== undefined) {
          flush();
          out.push(special(ch, cx, base, size, t.color, t.seed + 100 + k++, gen, paths));
        } else {
          if (!run.length) runX = cx;
          this.glyph(ch, line);
          run.push(ch);
        }
        cx += this.adv(ch, size, line);
      }
      flush();
    });
  }
}

function special(ch, x, base, size, color, seed, gen, paths) {
  const o = { seed, roughness: 0.6, stroke: color, strokeWidth: 1.6 };
  const u = size / 16;
  if (ch === '✓') return paths(gen.linearPath([[x + 2 * u, base - 5.5 * u], [x + 5 * u, base - 1 * u], [x + 10.5 * u, base - 11 * u]], o));
  if (ch === '○') return paths(gen.ellipse(x + 5.5 * u, base - 5 * u, 9 * u, 9 * u, o));
  const y = base - 5 * u;
  const x0 = x + 2 * u;
  const x1 = x + 14 * u;
  return paths(gen.linearPath([[x0, y], [x1, y]], o))
    + paths(gen.linearPath([[x1 - 4.5 * u, y - 3.5 * u], [x1, y], [x1 - 4.5 * u, y + 3.5 * u]], o));
}

function shrink(r, by) { return { x: r.x + by, y: r.y + by, w: r.w - 2 * by, h: r.h - 2 * by }; }

// does the segment p-q pass through the rectangle's inside? (Liang-Barsky)
function segmentHits([x1, y1], [x2, y2], r) {
  if (r.w <= 0 || r.h <= 0) return false;
  let t0 = 0;
  let t1 = 1;
  const dx = x2 - x1;
  const dy = y2 - y1;
  for (const [p, q] of [[-dx, x1 - r.x], [dx, r.x + r.w - x1], [-dy, y1 - r.y], [dy, r.y + r.h - y1]]) {
    if (p === 0) { if (q <= 0) return false; continue; }
    const t = q / p;
    if (p < 0) { if (t > t1) return false; if (t > t0) t0 = t; } else { if (t < t0) return false; if (t < t1) t1 = t; }
  }
  return t1 - t0 > 1e-9;
}

module.exports = { Sketch, ROLES, home };
