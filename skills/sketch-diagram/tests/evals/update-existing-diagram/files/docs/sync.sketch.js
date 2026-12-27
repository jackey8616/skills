// Draws docs/sync.svg with the sketch-diagram skill's sketch.js. Redraw it from
// the repo root after any change:
//   SKETCH_JS=<sketch-diagram skill>/scripts/sketch.js node docs/sync.sketch.js docs/sync.svg
const { Sketch } = require(process.env.SKETCH_JS);

const d = new Sketch({ title: 'How the catalog reaches the CDN' });
const out = process.argv[2] || 'docs/sync.svg';
const W = 380, CX = 30 + W / 2;

const cron = d.card('cron, every hour', ['runs scripts/sync.sh'], { cx: CX, y: 30, w: W, role: 'person' });
const exp = d.card('export.py', ['active products out of Postgres', 'into out/catalog.json'], { cx: CX, y: d.below(cron), w: W, role: 'script' });
d.down(cron, exp);
const up = d.card('upload.py', ['catalog.json to the bucket, public-read'], { cx: CX, y: d.below(exp), w: W, role: 'script' });
d.down(exp, up);
const cdn = d.card('s3://cdn-catalog', ['what the storefront reads'], { cx: CX, y: d.below(up), w: W, role: 'data' });
d.down(up, cdn);

const LY = d.below(cdn, 50);
d.legend(30, LY, [['script, no model', 'script'], ['schedule', 'person'], ['what\'s kept', 'data']]);
d.render(out);
