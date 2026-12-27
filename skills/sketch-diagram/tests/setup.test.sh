#!/usr/bin/env bash
# setup.sh, offline, with a stand-in npm on PATH: a home already ready for
# these pins answers ok at once and fetches nothing; a stale one is fetched
# again; a tarball that isn't the pinned one is refused; npm failing and a
# missing tool are named as unavailable; and every failure leaves the home as
# it was. The real fetch, pip install and extraction need the network: run
# setup.sh by hand for those (its glyph step is glyphs.test.sh's).
#
#   bash skills/sketch-diagram/tests/setup.test.sh
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/helpers.sh"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

eval "$(grep -E '^(ROUGH|ROUGH_SHA512|FONT|FONT_SHA512)=' "$SCRIPTS/setup.sh")"
stamp="$ROUGH $ROUGH_SHA512 $FONT $FONT_SHA512 $(sha256sum "$SKILL/requirements.txt" "$SCRIPTS/glyphs.py" | cut -c1-64 | tr '\n' ' ')"

# a stand-in npm: logs each call, then fails (STUB_NPM=fail) or packs a
# tarball that isn't the pinned one (STUB_NPM=wrong)
mkdir -p "$tmp/bin"
cat >"$tmp/bin/npm" <<'SH'
#!/usr/bin/env bash
echo "npm $*" >>"$STUB_LOG"
[ "$STUB_NPM" = wrong ] || exit 1
mkdir -p package/bundled && echo 'not rough.js' >package/bundled/rough.cjs.js
tar -czf roughjs-4.6.6.tgz package && echo roughjs-4.6.6.tgz
SH
chmod +x "$tmp/bin/npm"

# a home holding old files, stamped with $1
old_home() {
  rm -rf "$tmp/home" && mkdir -p "$tmp/home"
  echo old >"$tmp/home/rough.cjs.js"
  echo '{"unitsPerEm":1000,"glyphs":{"65":{"d":"","adv":1},"66":{"d":"","adv":1}}}' >"$tmp/home/glyphs.json"
  printf '%s' "$1" >"$tmp/home/ready"
  (cd "$tmp/home" && sha256sum rough.cjs.js glyphs.json ready) >"$tmp/before"
}
same_home() { (cd "$tmp/home" && sha256sum -c --quiet "$tmp/before" 2>/dev/null) && [ "$(ls "$tmp/home" | wc -l)" -eq 3 ]; }
run() { : >"$tmp/log"; out=$(SKETCH_DIAGRAM_HOME="$tmp/home" STUB_LOG="$tmp/log" STUB_NPM="$1" PATH="$tmp/bin:$PATH" bash "$SCRIPTS/setup.sh" 2>&1); rc=$?; }

echo "ready"
old_home "$stamp"
run fail
[ "$rc" -eq 0 ] && [ "$out" = "SETUP ok home=$tmp/home glyphs=2" ] && ok "a home stamped with these pins: ok, with its glyph count" || bad "ready home is ok" "exit $rc: $out"
[ ! -s "$tmp/log" ] && ok "and nothing is fetched" || bad "nothing fetched" "$(cat "$tmp/log")"

echo "stale"
old_home "roughjs@4.6.5 older"
run fail
[ "$rc" -eq 1 ] && [ "$out" = "SETUP unavailable reason=npm-pack-failed pkg=$ROUGH" ] && ok "a stamp for other pins fetches again; npm failing is unavailable" || bad "stale home fetches again" "exit $rc: $out"
grep -qx "npm pack $ROUGH --silent" "$tmp/log" && ok "it packs $ROUGH" || bad "packs $ROUGH" "$(cat "$tmp/log")"
same_home && ok "the home is as it was" || bad "home unchanged" "$(ls -l "$tmp/home")"

echo "integrity"
old_home "stale"
run wrong
[ "$rc" -eq 1 ] && [ "$out" = "SETUP refused reason=integrity pkg=$ROUGH" ] && ok "a tarball that isn't the pinned one is refused" || bad "integrity refusal" "exit $rc: $out"
same_home && ok "the home is as it was" || bad "home unchanged" "$(ls -l "$tmp/home")"
rm -rf "$tmp/home"
run wrong
[ ! -e "$tmp/home" ] && ok "and no home is made where there was none" || bad "no home made" "$(ls -l "$tmp/home")"

echo "missing tool"
mkdir -p "$tmp/min"
for t in dirname sha256sum cut tr cat node python3 tar; do ln -s "$(command -v "$t")" "$tmp/min/$t"; done
old_home "stale"
out=$(SKETCH_DIAGRAM_HOME="$tmp/home" PATH="$tmp/min" "$(command -v bash)" "$SCRIPTS/setup.sh" 2>&1); rc=$?
[ "$rc" -eq 1 ] && [ "$out" = "SETUP unavailable reason=no-npm" ] && ok "no npm on PATH: unavailable, naming it" || bad "missing npm" "exit $rc: $out"
same_home && ok "the home is as it was" || bad "home unchanged" "$(ls -l "$tmp/home")"

finish
