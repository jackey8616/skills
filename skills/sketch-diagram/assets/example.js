// A layout to start from: one start, two paths side by side in dashed frames,
// joined into one end, a loop back, a note and a legend. Copy it next to the
// SVG it draws, change the boxes, and run it with node, SKETCH_JS naming the
// skill's sketch.js:
//
//   SKETCH_JS=<skill dir>/scripts/sketch.js node <name>.sketch.js <name>.svg
//
// Lay out top to bottom. Keep x and y in named constants, measure text with
// d.width() before choosing a width, and place each box from the one above it
// with d.below(), so moving one row moves everything under it.
const fs = require('fs');
const path = require('path');

const lib = process.env.SKETCH_JS || path.join(__dirname, '..', 'scripts', 'sketch.js');
if (!fs.existsSync(lib)) throw new Error("set SKETCH_JS to the sketch-diagram skill's scripts/sketch.js");
const { Sketch } = require(lib);

const d = new Sketch({ title: 'How an order is shipped' });
const out = process.argv[2] || 'example.svg';

// the frames first, since the shared column centers over them
const FW = 400;                        // a frame's width
const FL = 30, FR = FL + FW + 40;      // the two frames' left edges
const BW = FW - 50;                    // a box's width in a frame
const MC = (FL + FR + FW) / 2;         // the shared column's center

const start = d.card('an order comes in', ['from the shop or the phone line'], { cx: MC, y: 30, w: 360, role: 'person' });
const route = d.card('route.py', ['in stock, or not'], { cx: MC, y: d.below(start), w: 360, role: 'script' });
d.down(start, route);

const FY = d.below(route, 64);
const left = d.frame({ x: FL, y: FY, w: FW, title: 'in stock', lines: ['ships today'] });
const right = d.frame({ x: FR, y: FY, w: FW, title: 'not in stock', lines: ['waits for the supplier'] });
d.split(route, [left, right]);

const lc = FL + FW / 2, rc = FR + FW / 2;
const pick = d.card('pick and pack', ['a person at the warehouse'], { cx: lc, y: left.inner, w: BW, role: 'person' });
const label = d.card('label.py', ['prints the carrier label'], { cx: lc, y: d.below(pick), w: BW, role: 'script' });
d.down(pick, label);
const order = d.card('supplier order', ['sent by order.py, nightly'], { cx: rc, y: right.inner, w: BW, role: 'script' });
const wait = d.card('the model reads the reply', ['a delay date, or a refusal'], { cx: rc, y: d.below(order), w: BW, role: 'model' });
d.down(order, wait);
d.close(left, label);
d.close(right, wait);
d.tag('#12 open', right.x + 25, wait.bottom + 4);

const done = d.card('orders.db', ['each order\'s state and date'], { cx: MC, y: d.below(left, 90), w: 360, role: 'data' });
d.join([label, wait], done, { y: left.bottom + 44 });

// a loop back up the left side, broken around its label
const loopY = done.cy;
const gap = d.label('retry', FL + 60, loopY);
d.line([[done.left - 6, loopY], [gap.right, loopY]], { from: done, dashed: true });
d.arrow([[gap.left, loopY], [FL - 14, loopY], [FL - 14, route.cy], [route.left - 8, route.cy]], { to: route, dashed: true });

const NY = d.below(done, 50);
d.text('Nothing ships before the payment clears.', 30, NY, { color: d.colors.ink });
d.legend(30, NY + 40, [['script, no model', 'script'], ['model', 'model'], ['person', 'person'], ['what\'s kept', 'data']]);

d.render(out);
