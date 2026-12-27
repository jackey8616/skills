# sketch-diagram: layout and tests

For working on this skill in this repo. `install.sh` leaves `tests/` out, so this file isn't installed.

## Layout

- `SKILL.md` — the skill; `agents/openai.yaml` — its Codex entry; `references/style.md` — the palette, sizes and wording the diagrams keep to.
- `scripts/` — `setup.sh` (section 1), which fetches rough.js and Excalifont by pinned hash into the home `sketch.js` reads and runs `glyphs.py` on the font; `sketch.js`, the layout library and its checks; `shot.js`, an SVG as a PNG. `requirements.txt` pins `glyphs.py`'s fontTools by hash.
- `assets/example.js` — the layout a diagram starts from.
- `tests/` — the tests below, sharing `tests/helpers.sh` and the stand-in rough.js `tests/stub-rough.js`; `tests/evals/`, one folder per behaviour case, and `tests/evals-premises.py`, what each case claims about its fixture.

## Tests

Offline, run from the repo root. `python3 lint-skills.py` checks that every `*.test.sh` here is listed below.

- `bash skills/sketch-diagram/tests/sketch.test.sh` — `scripts/sketch.js`, through `tests/sketch.test.js`, against made-up glyphs and the stand-in rough.js: text widths and a missing glyph, every shape's size and place, split, join and the other lines, each layout check catching what it names and a clean layout passing, the SVG it writes with no `<text>`, its status and PROBLEM lines and exit status, the same bytes every time, a shape added leaving the others' strokes alone, and `assets/example.js` with no problems; then the example with the real rough.js and Excalifont where `setup.sh` has filled the home, else named as skipped; `scripts/shot.js`'s refusals, and a real screenshot at `--scale 2` and `--clip` where Playwright can launch, else named as skipped
- `bash skills/sketch-diagram/tests/setup.test.sh` — `scripts/setup.sh` with a stand-in npm: a home ready for these pins answers ok and fetches nothing, a stale one fetches again, a tarball that isn't the pinned one is refused, npm failing and a missing tool are named as unavailable, and every failure leaves the home as it was. The real fetch needs the network: run `setup.sh` by hand
- `bash skills/sketch-diagram/tests/glyphs.test.sh` — `scripts/glyphs.py` on a TTF and a WOFF2 fontTools builds: the first outline of each character wins, outlines flipped and advances kept, the WOFF2 read through Node's zlib when no brotli module imports, and its refusals. Needs fontTools: `pip install --require-hashes -r skills/sketch-diagram/requirements.txt`
- `bash skills/sketch-diagram/tests/evals.test.sh` — the cases in `tests/evals/`: that each loads, that each prompt invokes `/sketch-diagram` and names the file its case grades, that each fixture holds what its case says and each of those checks fails on a copy with its premise broken, and that every regex and `input_match`, run by node as JavaScript, passes and fails the strings it should, a real render's status line and SVG among them

The behaviour evals in `tests/evals/` are billed model runs, out of CI; CLAUDE.md, under Layout, says how to run them by hand. Each case's run needs `setup.sh` to reach the npm registry and PyPI, and Playwright for `shot.js`.
