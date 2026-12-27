#!/usr/bin/env bash
# sketch.js and shot.js, offline. sketch.test.js runs the library against
# made-up glyphs and a stand-in rough.js (helpers.sh): sizes, lines, every
# layout check, the SVG it writes, its status lines, determinism and the seeds,
# and assets/example.js. Then, where setup.sh has filled the real home, the
# example again with the real rough.js and Excalifont, else named as skipped;
# shot.js's refusals; and a real screenshot where Playwright can launch, else
# named as skipped.
#
#   bash skills/sketch-diagram/tests/sketch.test.sh
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/helpers.sh"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

echo "library, made-up glyphs"
fake_home "$tmp/home"
out=$(SKETCH_DIAGRAM_HOME="$tmp/home" node "$TESTS/sketch.test.js"); rc=$?
printf '%s\n' "$out" | grep -E '^  (ok|FAIL) ' | while IFS= read -r l; do echo "$l"; done
pass=$((pass + $(printf '%s\n' "$out" | grep -c '^  ok ')))
fail=$((fail + $(printf '%s\n' "$out" | grep -c '^  FAIL ')))
[ "$rc" -eq 0 ] || [ "$(printf '%s\n' "$out" | grep -c '^  FAIL ')" -gt 0 ] || bad "sketch.test.js ran" "exit $rc"

echo "example, real glyphs"
real=${SKETCH_DIAGRAM_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/sketch-diagram}
if [ -f "$real/ready" ] && [ -f "$real/glyphs.json" ] && [ -f "$real/rough.cjs.js" ]; then
  line=$(SKETCH_DIAGRAM_HOME="$real" node "$SKILL/assets/example.js" "$tmp/example.svg")
  [[ "$line" =~ ^SVG\ .*example\.svg\ [0-9]+x[0-9]+\ items=[0-9]+\ problems=0$ ]] && ok "renders with no problems" || bad "renders with no problems" "$line"
  grep -q '<text[ >]' "$tmp/example.svg" && bad "no <text> element" "one" || ok "no <text> element"
  grep -q '<use xlink:href="#g[0-9]*" x="' "$tmp/example.svg" && ok "text drawn as glyph outlines" || bad "text drawn as glyph outlines" "no <use>"
  SKETCH_DIAGRAM_HOME="$real" node "$SKILL/assets/example.js" "$tmp/again.svg" >/dev/null
  cmp -s "$tmp/example.svg" "$tmp/again.svg" && ok "two renders are the same bytes" || bad "two renders are the same bytes" "they differ"
else
  skip "no ready home at $real: run scripts/setup.sh to test with the real rough.js and Excalifont"
fi

echo "shot.js"
for c in "|usage: node shot.js" "a.svg|usage: node shot.js" "a.svg b.png --scale 9|--scale takes a number above 0, up to 4" \
         "a.svg b.png --clip 1,2|--clip takes x,y,w,h" "a.svg b.png --zoom 2|unknown argument --zoom"; do
  IFS='|' read -r argv want <<<"$c"
  # shellcheck disable=SC2086
  err=$(node "$SCRIPTS/shot.js" $argv 2>&1 >/dev/null); rc=$?
  [ "$rc" -eq 2 ] && [[ "$err" == "shot.js: $want"* ]] && ok "refuses '${argv:-no arguments}' with exit 2: $want" || bad "refuses '$argv'" "exit $rc: $err"
done
if [ -f "$tmp/example.svg" ] && node -e 'require("playwright")' 2>/dev/null; then
  line=$(node "$SCRIPTS/shot.js" "$tmp/example.svg" "$tmp/example.png" --scale 2 2>&1)
  size=$(sed -n 's/^SVG [^ ]* \([0-9]*\)x\([0-9]*\) .*/\1 \2/p' <<<"$(SKETCH_DIAGRAM_HOME="$real" node "$SKILL/assets/example.js" "$tmp/example.svg")")
  read -r w h <<<"$size"
  [ "$line" = "PNG $tmp/example.png $((w * 2))x$((h * 2))" ] && ok "--scale 2 writes a PNG twice the SVG's size" || bad "--scale 2 writes a PNG twice the SVG's size" "$line"
  line=$(node "$SCRIPTS/shot.js" "$tmp/example.svg" "$tmp/clip.png" --clip 0,0,200,100 2>&1)
  [ "$line" = "PNG $tmp/clip.png 200x100" ] && ok "--clip writes just that region" || bad "--clip writes just that region" "$line"
else
  skip "no real render or no Playwright: the screenshot itself is untested"
fi

finish
