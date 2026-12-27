# Shared by the sketch-diagram tests: pass and fail counts, and a home for
# sketch.js with made-up glyphs and the stand-in rough.js, so nothing is fetched.
TESTS="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL="$(dirname "$TESTS")"
SCRIPTS="$SKILL/scripts"

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }
skip() { echo "  skip $1"; }
finish() { echo; echo "$pass passed, $fail failed"; [ "$fail" -eq 0 ]; }

# fake_home <dir>: glyphs for every printable ASCII character and é, each a
# square 500 units wide in a 1000-unit em, and the stand-in rough.js
fake_home() {
  mkdir -p "$1"
  python3 - "$1/glyphs.json" <<'PY'
import json, sys
glyphs = {str(cp): {"d": "M50-700L450-700L450 0L50 0Z", "adv": 500} for cp in list(range(33, 127)) + [0xE9]}
glyphs["32"] = {"d": "", "adv": 250}
json.dump({"unitsPerEm": 1000, "glyphs": glyphs}, open(sys.argv[1], "w"))
PY
  cp "$TESTS/stub-rough.js" "$1/rough.cjs.js"
}
