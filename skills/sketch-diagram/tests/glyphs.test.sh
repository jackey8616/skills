#!/usr/bin/env bash
# glyphs.py, offline, on fonts fontTools builds here: a TTF and a WOFF2 read
# from one directory in name order, the first outline of each character
# winning; outlines flipped so y grows downward; advances kept; WOFF2 read
# through the Node zlib stand-in when no brotli module can be imported; and its
# refusals. Needs fontTools: pip install --require-hashes -r skills/sketch-diagram/requirements.txt
#
#   bash skills/sketch-diagram/tests/glyphs.test.sh
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/helpers.sh"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

if ! python3 -c 'import fontTools' 2>/dev/null; then
  bad "fontTools importable" "no; pip install --require-hashes -r skills/sketch-diagram/requirements.txt"
  finish; exit 1
fi

# python3 with no brotli or brotlicffi module, whatever is installed
nobrotli() { python3 -I -c 'import runpy, sys; sys.modules["brotli"] = sys.modules["brotlicffi"] = None; sys.argv = sys.argv[1:]; runpy.run_path(sys.argv[0], run_name="__main__")' "$@"; }

# fonts/<name> with one square glyph per character given as char:advance
cat >"$tmp/build.py" <<'PY'
import sys
sys.path.insert(0, sys.argv[1])
import glyphs  # installs the Node stand-in for brotli when none is importable
glyphs.use_node_brotli()
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

def font(path, upm, chars, flavor=None):
    names = {c: f"g{ord(c)}" for c, _ in chars}
    fb = FontBuilder(upm, isTTF=True)
    fb.setupGlyphOrder([".notdef"] + list(names.values()))
    fb.setupCharacterMap({ord(c): n for c, n in names.items()})
    shapes = {".notdef": TTGlyphPen(None).glyph()}
    for c, adv in chars:
        pen = TTGlyphPen(None)
        if c != " ":
            pen.moveTo((50, 0)); pen.lineTo((50, 700)); pen.lineTo((adv - 50, 700)); pen.lineTo((adv - 50, 0)); pen.closePath()
        shapes[names[c]] = pen.glyph()
    fb.setupGlyf(shapes)
    fb.setupHorizontalMetrics({n: (adv, 0 if c == " " else 50) for (c, adv), n in zip(chars, names.values())} | {".notdef": (500, 0)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "Test", "styleName": "Regular"})
    fb.setupOS2(); fb.setupPost()
    fb.font.flavor = flavor
    fb.save(path)

out = sys.argv[2]
font(f"{out}/both/a.ttf", 1000, [("A", 500), (" ", 250)])
font(f"{out}/both/b.woff2", 1000, [("A", 900), ("B", 600)], "woff2")
font(f"{out}/upm/a.ttf", 1000, [("A", 500)])
font(f"{out}/upm/b.ttf", 2048, [("B", 600)])
PY
mkdir -p "$tmp/both" "$tmp/upm" "$tmp/empty"
if ! nobrotli "$tmp/build.py" "$SCRIPTS" "$tmp" 2>"$tmp/build.err"; then
  bad "test fonts built" "$(tail -3 "$tmp/build.err")"; finish; exit 1
fi

echo "a TTF and a WOFF2, no brotli module"
line=$(nobrotli "$SCRIPTS/glyphs.py" "$tmp/both" "$tmp/out.json" 2>&1); rc=$?
[ "$rc" -eq 0 ] && [ "$line" = "GLYPHS 3 $tmp/out.json" ] && ok "prints GLYPHS 3: A, the space and B" || bad "GLYPHS 3" "exit $rc: $line"
check() { python3 -c "import json,sys; g=json.load(open(sys.argv[1])); sys.exit(0 if ($1) else 1)" "$tmp/out.json"; }
check 'g["unitsPerEm"] == 1000' && ok "unitsPerEm 1000" || bad "unitsPerEm 1000" "$(head -c 200 "$tmp/out.json")"
check 'g["glyphs"]["65"]["adv"] == 500' && ok "A from a.ttf, the first in name order: advance 500, not b.woff2's 900" || bad "first outline wins" "$(head -c 200 "$tmp/out.json")"
check 'g["glyphs"]["66"]["adv"] == 600 and "-700" in g["glyphs"]["66"]["d"]' && ok "B from the WOFF2, decoded by Node's zlib" || bad "B from the WOFF2" "$(head -c 300 "$tmp/out.json")"
check 'g["glyphs"]["65"]["d"] == "M50 0V-700H450V0Z"' && ok "outline flipped: y = -700 at the top, compacted" || bad "outline flipped" "$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["glyphs"]["65"]["d"])' "$tmp/out.json")"
check 'g["glyphs"]["32"] == {"d": "", "adv": 250}' && ok "the space: no outline, its advance" || bad "the space" "$(head -c 300 "$tmp/out.json")"

echo "a single file"
line=$(python3 "$SCRIPTS/glyphs.py" "$tmp/both/a.ttf" "$tmp/one.json" 2>&1)
[ "$line" = "GLYPHS 2 $tmp/one.json" ] && ok "reads one font file" || bad "one font file" "$line"

echo "refusals"
refuse() { local want=$1; shift; err=$(python3 "$SCRIPTS/glyphs.py" "$@" 2>&1); rc=$?
  [ "$rc" -eq 1 ] && [ "$err" = "$want" ] && ok "exit 1: $want" || bad "refuses: $want" "exit $rc: $err"; }
refuse "glyphs.py: no .woff2, .woff, .ttf or .otf in $tmp/empty" "$tmp/empty" "$tmp/x.json"
refuse "glyphs.py: no font at $tmp/nothing" "$tmp/nothing" "$tmp/x.json"
refuse "glyphs.py: b.ttf has 2048 units per em, the others 1000" "$tmp/upm" "$tmp/x.json"
refuse "python3 glyphs.py <font file or directory of fonts> <out.json>" "$tmp/both"
[ ! -e "$tmp/x.json" ] && ok "a refusal writes no JSON" || bad "no JSON on refusal" "$(ls "$tmp")"

finish
