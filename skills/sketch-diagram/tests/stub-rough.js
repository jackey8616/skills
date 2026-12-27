'use strict';
// A stand-in for rough.js's bundle, for the offline tests: the same generator
// calls sketch.js makes, each returning straight paths nudged by its seed, so a
// test can tell which seed drew a shape without the real library.
const nudge = (o) => ((o.seed || 0) % 7) / 10;
const pts = (list, o) => list.map(([x, y]) => `${x + nudge(o)} ${y + nudge(o)}`);
const drawable = (d, o) => ({ d, o });
module.exports = {
  generator() {
    return {
      path: (d, o) => drawable(`${d} Z s${o.seed}`, o),
      linearPath: (list, o) => drawable(`M ${pts(list, o).join(' L ')}`, o),
      line: (x1, y1, x2, y2, o) => drawable(`M ${pts([[x1, y1], [x2, y2]], o).join(' L ')}`, o),
      ellipse: (cx, cy, w, h, o) => drawable(`M ${cx - w / 2} ${cy} A ${w / 2} ${h / 2} 0 1 0 ${cx + w / 2} ${cy}`, o),
      toPaths: ({ d, o }) => {
        const out = [{ d, stroke: o.stroke, strokeWidth: o.strokeWidth, fill: 'none' }];
        if (o.fill) out.unshift({ d, stroke: 'none', strokeWidth: 0, fill: o.fill });
        return out;
      },
    };
  },
};
