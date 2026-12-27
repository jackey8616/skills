#!/usr/bin/env bash
# Fills the directory sketch.js draws from, once per machine:
#   rough.cjs.js   rough.js 4.6.6's bundle, which draws the hand-drawn strokes
#   glyphs.json    Excalifont's outlines and advances, from @excalidraw/excalidraw 0.18.1
# Both packages come from the npm registry through `npm pack`, and each tarball
# must match the sha512 pinned below. The outlines are read with fontTools,
# pinned by hash in ../requirements.txt, in a throwaway venv.
#
#   bash setup.sh
#
# The directory is $SKETCH_DIAGRAM_HOME, else ${XDG_CACHE_HOME:-~/.cache}/sketch-diagram.
# Prints one status line last:
#   SETUP ok home=<dir> glyphs=<n>        ready, now or already
#   SETUP unavailable reason=<why>       a tool is missing or a step failed
#   SETUP refused reason=integrity pkg=<name>  a tarball isn't the pinned one
# and exits 0 only for ok. The directory is written only once every step has
# passed, so a failed setup leaves it as it was.
set -euo pipefail

here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
home=${SKETCH_DIAGRAM_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/sketch-diagram}

ROUGH=roughjs@4.6.6
ROUGH_SHA512=ZUz/69+SYpFN/g/lUlo2FXcIjRkSu3nDarreVdGGndHEBJ6cXPdKguS8JGxwj5HA5xIbVKSmLgr5b3AWxtRfvQ==
FONT=@excalidraw/excalidraw@0.18.1
FONT_SHA512=6i5Gt7IDTOH//qa0Z315Ly5iVRhjWpu2whrlQFqkuwrkKUWgRsMk0P5qdE7bpyDpai7jeLeWYkyj1eVAfni1lw==
FONT_DIR=package/dist/prod/fonts/Excalifont
stamp="$ROUGH $ROUGH_SHA512 $FONT $FONT_SHA512 $(sha256sum "$here/../requirements.txt" "$here/glyphs.py" | cut -c1-64 | tr '\n' ' ')"

unavailable() { echo "SETUP unavailable reason=$1"; exit 1; }

if [ -f "$home/ready" ] && [ "$(cat "$home/ready")" = "$stamp" ] \
  && [ -f "$home/rough.cjs.js" ] && [ -f "$home/glyphs.json" ]; then
  echo "SETUP ok home=$home glyphs=$(node -e 'process.stdout.write(String(Object.keys(JSON.parse(require("fs").readFileSync(process.argv[1])).glyphs).length))' "$home/glyphs.json")"
  exit 0
fi

for tool in node npm python3 tar sha256sum; do
  command -v "$tool" >/dev/null 2>&1 || unavailable "no-$tool"
done

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# npm pack <spec> into $work, check the tarball against its pinned sha512, and
# leave its path in $fetched. Not run in $(…), whose subshell would swallow the
# status line and the exit.
fetch() {
  local spec=$1 want=$2 name file got
  name=$(cd "$work" && npm pack "$spec" --silent 2>"$work/npm.log" | tail -n 1) || unavailable "npm-pack-failed pkg=$spec"
  file=$work/$name
  [ -n "$name" ] && [ -f "$file" ] || unavailable "npm-pack-failed pkg=$spec"
  got=$(node -e 'process.stdout.write(require("crypto").createHash("sha512").update(require("fs").readFileSync(process.argv[1])).digest("base64"))' "$file")
  if [ "$got" != "$want" ]; then
    echo "SETUP refused reason=integrity pkg=$spec"
    exit 1
  fi
  fetched=$file
}

fetch "$ROUGH" "$ROUGH_SHA512"; rough_tgz=$fetched
fetch "$FONT" "$FONT_SHA512"; font_tgz=$fetched

mkdir -p "$work/rough" "$work/font" "$work/out"
tar -xzf "$rough_tgz" -C "$work/rough" package/bundled/rough.cjs.js 2>/dev/null || unavailable "no-rough-bundle"
tar -xzf "$font_tgz" -C "$work/font" "$FONT_DIR" 2>/dev/null || unavailable "no-excalifont"

python3 -m venv "$work/venv" >/dev/null 2>&1 || unavailable "no-venv"
"$work/venv/bin/pip" install --quiet --disable-pip-version-check --require-hashes -r "$here/../requirements.txt" >"$work/pip.log" 2>&1 \
  || unavailable "pip-install-failed"
glyphs=$("$work/venv/bin/python" -I "$here/glyphs.py" "$work/font/$FONT_DIR" "$work/out/glyphs.json") || unavailable "glyphs-failed"

cp "$work/rough/package/bundled/rough.cjs.js" "$work/out/rough.cjs.js"
mkdir -p "$home"
cp "$work/out/rough.cjs.js" "$work/out/glyphs.json" "$home/"
printf '%s' "$stamp" >"$home/ready"
echo "SETUP ok home=$home glyphs=$(set -- $glyphs; echo "$2")"
