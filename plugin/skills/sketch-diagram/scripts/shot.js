'use strict';
// shot.js: an SVG as a PNG, to look at a render or hand the whole image over.
//
//   node shot.js <in.svg> <out.png> [--scale <n>] [--clip x,y,w,h]
//
// --scale 1 (the default) for a check only you look at; 2 for an image a person
// will see. --clip takes a region in the SVG's own coordinates, to look closely
// at one part. Needs Playwright with a Chromium it can launch; set
// SKETCH_CHROMIUM to a Chromium binary when Playwright can't find its own.
// Prints one line, PNG <out.png> <width>x<height>, or exits 2 with a reason.
const fs = require('fs');

function args(argv) {
  const [inp, out, ...rest] = argv;
  if (!inp || !out) throw new Error('usage: node shot.js <in.svg> <out.png> [--scale <n>] [--clip x,y,w,h]');
  const o = { inp, out, scale: 1, clip: null };
  for (let i = 0; i < rest.length; i += 2) {
    if (rest[i] === '--scale') o.scale = Number(rest[i + 1]);
    else if (rest[i] === '--clip') {
      const v = String(rest[i + 1]).split(',').map(Number);
      if (v.length !== 4 || v.some((n) => !Number.isFinite(n))) throw new Error('--clip takes x,y,w,h');
      o.clip = { x: v[0], y: v[1], width: v[2], height: v[3] };
    } else throw new Error(`unknown argument ${rest[i]}`);
  }
  if (!(o.scale > 0 && o.scale <= 4)) throw new Error('--scale takes a number above 0, up to 4');
  return o;
}

async function main() {
  let o;
  let playwright;
  try {
    o = args(process.argv.slice(2));
  } catch (e) {
    console.error(`shot.js: ${e.message}`);
    process.exit(2);
  }
  const svg = fs.readFileSync(o.inp, 'utf8');
  const m = svg.match(/<svg[^>]*\swidth="(\d+(?:\.\d+)?)"[^>]*\sheight="(\d+(?:\.\d+)?)"/);
  if (!m) {
    console.error(`shot.js: ${o.inp} has no width and height on its <svg>`);
    process.exit(2);
  }
  const [w, h] = [Math.ceil(+m[1]), Math.ceil(+m[2])];
  try {
    playwright = require('playwright');
  } catch (e) {
    console.error('shot.js: needs Playwright (require("playwright") failed); install it, or open the SVG in a browser and look there');
    process.exit(2);
  }
  const launch = process.env.SKETCH_CHROMIUM ? { executablePath: process.env.SKETCH_CHROMIUM, args: ['--headless', '--no-sandbox'] } : {};
  const browser = await playwright.chromium.launch(launch);
  try {
    const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: o.scale });
    // an <img>, not the SVG as the page: Chromium can hang screenshotting a bare SVG document
    const src = `data:image/svg+xml;base64,${Buffer.from(svg).toString('base64')}`;
    await page.setContent(`<html><body style="margin:0;background:#fff"><img src="${src}" width="${w}" height="${h}"></body></html>`);
    await page.waitForFunction(() => document.images[0] && document.images[0].complete);
    const clip = o.clip || { x: 0, y: 0, width: w, height: h };
    await page.screenshot({ path: o.out, clip, timeout: 60000 });
    console.log(`PNG ${o.out} ${Math.round(clip.width * o.scale)}x${Math.round(clip.height * o.scale)}`);
  } finally {
    await browser.close();
  }
}

main().catch((e) => {
  console.error(`shot.js: ${e.message}`);
  process.exit(2);
});
