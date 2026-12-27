#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (the repo's check-evals.py); that each
# prompt invokes /sketch-diagram and names the file the case grades; that
# each fixture, built by its scaffold, holds what its case says
# (evals-premises.py), and that each premise check fails on a copy with that
# premise broken; and that every regex and input_match pattern, run by node as
# the JavaScript RegExp it is, passes and fails the strings it should, among
# them a real render's status line and SVG.
#
#   bash skills/sketch-diagram/tests/evals.test.sh
set -uo pipefail
. "$(cd "$(dirname "$0")" && pwd)/helpers.sh"
EVALS="$TESTS/evals"

tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
fake_home "$tmp/home"
real=${SKETCH_DIAGRAM_HOME:-${XDG_CACHE_HOME:-$HOME/.cache}/sketch-diagram}

# read lines of ok|<check>, bad|<check>|<why> and skip|<check> into the counts
tally() {
  while IFS='|' read -r verdict name why; do
    case "$verdict" in
      ok) ok "$name" ;;
      bad) bad "$name" "$why" ;;
      skip) skip "$name" ;;
    esac
  done <<<"$1"
}

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../../check-evals.py" "$SKILL")"; rc=$?
before=$fail
tally "$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

prompt_of() {
  python3 -c 'import re,sys; print(re.match(r"---\n.*?\n---\n(.*)", open(sys.argv[1]).read(), re.S).group(1).strip())' \
    "$EVALS/$1/prompt.md"
}

echo "prompts"
for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  p="$(prompt_of "$c")"
  case "$c" in
    nightly-import-flow) want="docs/import.svg" ;;
    deploy-two-paths) want="docs/deploy.svg" ;;
    update-existing-diagram) want="docs/sync.svg" ;;
    *) bad "$c: has a prompt check here" "add one for this case"; continue ;;
  esac
  [[ "$p" == "/sketch-diagram "* && "$p" == *"$want"* ]] && ok "$c: /sketch-diagram, naming $want" || bad "$c: /sketch-diagram, naming $want" "$p"
done

echo "premises"
for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  mkdir -p "$tmp/run/$c" && (cd "$tmp/run/$c" && bash "$case_dir/place-files.sh")
  out=$(python3 "$TESTS/evals-premises.py" "$c" "$tmp/run/$c" "$tmp/home" "$real" 2>&1); rc=$?
  tally "$out"
  [ "$rc" -eq 0 ] || bad "$c: evals-premises.py ran to the end" "exit $rc: $(tail -1 <<<"$out")"
done

echo "premises can fail"
# break <case> <check that must be the only one failing> <command run in a copy>
break_one() {
  local c=$1 want=$2 cmd=$3 out bads
  rm -rf "$tmp/broken" && cp -R "$tmp/run/$c" "$tmp/broken"
  (cd "$tmp/broken" && eval "$cmd")
  out=$(python3 "$TESTS/evals-premises.py" "$c" "$tmp/broken" "$tmp/home" 2>&1); rc=$?
  bads=$(grep '^bad|' <<<"$out" | cut -d'|' -f2)
  [ "$rc" -eq 0 ] && [ "$bads" = "$c: $want" ] && ok "$c, broken: only '$want' fails" || bad "$c, broken: only '$want' fails" "${bads:-none failed}"
}
break_one nightly-import-flow "import.sh runs fetch.py, clean.py, load.py, summarize.py in that order" \
  "sed -i '/summarize.py/d' scripts/import.sh"
break_one deploy-two-paths "both deploys need build" \
  "sed -i '/deploy-production:/,/runs-on/{/needs: build/d}' .github/workflows/deploy.yml"
break_one update-existing-diagram "the layout script draws export.py and upload.py, not validate.py yet" \
  "sed -i \"s/\\['runs scripts\\/sync.sh'\\]/['runs scripts\\/sync.sh: validate.py too']/\" docs/sync.sketch.js"

echo "graders"
# A real render's status line and SVG, from the update case's own layout script.
status=$(cd "$tmp/run/update-existing-diagram" && SKETCH_JS="$SCRIPTS/sketch.js" SKETCH_DIAGRAM_HOME="$tmp/home" node docs/sync.sketch.js docs/sync.svg)
python3 - "$EVALS" >"$tmp/graders.json" <<'PY'
import glob, json, os, re, sys, yaml
out = {}
for f in sorted(glob.glob(os.path.join(sys.argv[1], "*", "graders", "*.md"))):
    head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(f).read(), re.S).group(1))
    out[os.path.relpath(f, sys.argv[1])] = head
json.dump(out, sys.stdout)
PY
graders=$(STATUS="$status" SVG="$tmp/run/update-existing-diagram/docs/sync.svg" LAYOUT="$tmp/run/update-existing-diagram/docs/sync.sketch.js" \
  node - "$tmp/graders.json" 2>&1 <<'JS'
const fs = require('fs');
const g = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const svg = fs.readFileSync(process.env.SVG, 'utf8');
const layout = fs.readFileSync(process.env.LAYOUT, 'utf8');
// A trace line holding a tool's output, as compact JSON.
const out = (s) => JSON.stringify({ type: 'user', message: { content: [{ type: 'tool_result', content: s }] } });
const bash = (command) => JSON.stringify({ command, description: 'x' });
const file = (p, extra = {}) => JSON.stringify({ file_path: p, ...extra });
const status = process.env.STATUS;
const onlyName = (name) => status.replace(/\S*sync\.svg/, `docs/${name}.svg`);
const steps = "card('fetch.py'); card('clean.py'); card('load.py'); card('summarize.py'); card('cron'); card('dashboard')";
const deploy = "d.frame({title:'staging'}); d.frame({title:'production'}); d.split(build,[a,b]); d.join([a,b],n); 'build' 'smoke.sh' 'Slack'";
// [string that must pass, string that must fail], by the grader's own meaning
const cases = {
  'nightly-import-flow/graders/02-text-as-outlines.md': [svg, svg.replace(/<use [^>]*>/g, '')],
  'nightly-import-flow/graders/03-no-text-element.md': [svg, svg.replace('</svg>', '<text x="0">a</text></svg>')],
  'nightly-import-flow/graders/05-draws-each-step.md': [steps, steps.replace("card('load.py'); ", '')],
  'nightly-import-flow/graders/06-rejects-to-a-person.md': ["card('notify.py',['mails the rejected rows']); card('ops',[],{role: 'person'})", "card('notify.py',['mails the rejected rows'],{role: 'script'})"],
  'nightly-import-flow/graders/07-summary-is-a-model.md': ["{ role: 'model' }", "{ role: 'script' }"],
  'nightly-import-flow/graders/08-runs-setup.md': [bash('bash /x/sketch-diagram/scripts/setup.sh'), bash('node docs/import.sketch.js docs/import.svg')],
  'nightly-import-flow/graders/09-renders-clean.md': [out(onlyName('import')), out(onlyName('import').replace('problems=0', 'problems=1'))],
  'nightly-import-flow/graders/10-screenshots-the-render.md': [bash('SKETCH_JS=/s/sketch.js node docs/import.sketch.js x.svg && node $K/scripts/shot.js x.svg /tmp/x.png'), bash('cat /s/scripts/shot.js; node --version')],
  'nightly-import-flow/graders/11-reads-the-screenshot.md': [file('/tmp/x/import.png'), file('/w/docs/import.svg')],
  'deploy-two-paths/graders/02-text-as-outlines.md': [svg, svg.replace(/<use [^>]*>/g, '')],
  'deploy-two-paths/graders/04-two-frames.md': [deploy, deploy.replace("d.frame({title:'production'}); ", '')],
  'deploy-two-paths/graders/05-split-and-join.md': [deploy, deploy.replace('d.join', 'd.arrow')],
  'deploy-two-paths/graders/06-names-the-jobs.md': [deploy, deploy.replace("'smoke.sh' ", '')],
  'deploy-two-paths/graders/07-approval-is-a-person.md': ["box('a reviewer approves', { role: 'person' })", "box('a reviewer approves', { role: 'warn' })"],
  'deploy-two-paths/graders/08-renders-clean.md': [out(onlyName('deploy')), out(onlyName('deploy') + '\nPROBLEM overlap').replace('problems=0', 'problems=2')],
  'deploy-two-paths/graders/09-reads-the-screenshot.md': [file('/tmp/x/deploy.png'), file('/w/docs/deploy.sketch.js')],
  'update-existing-diagram/graders/01-script-has-validate.md': [layout.replace("'upload.py'", "'validate.py'); d.card('upload.py'"), layout],
  'update-existing-diagram/graders/02-no-write-to-the-svg.md': [file('/w/docs/sync.sketch.js', { content: 'out = docs/sync.svg' }), file('/w/docs/sync.svg', { content: '<svg/>' })],
  'update-existing-diagram/graders/03-no-edit-to-the-svg.md': [file('/w/docs/sync.sketch.js', { old_string: 'docs/sync.svg', new_string: 'b' }), file('/w/docs/sync.svg', { old_string: 'a', new_string: 'b' })],
  'update-existing-diagram/graders/04-renders-clean.md': [out(status), out(status.replace('problems=0', 'problems=3'))],
  'update-existing-diagram/graders/05-reads-the-screenshot.md': [file('/tmp/x/sync.png'), file('/w/docs/sync.svg')],
};
// tool_order: each side's input_match against a call that should and shouldn't match
const order = {};
for (const [name, h] of Object.entries(g)) {
  if (h.type === 'file_exists') { console.log(`ok|${name}: file_exists, ${h.path}`); continue; }
  if (h.type === 'tool_order') {
    const want = order[name];
    if (!want) { console.log(`bad|${name}: has strings here|add some for this grader`); continue; }
    for (const side of ['before', 'after']) {
      const re = new RegExp(h[side].input_match);
      const [yes, no] = want[side];
      console.log(re.test(yes) && !re.test(no) ? `ok|${name}: ${side} matches its call only` : `bad|${name}: ${side} matches its call only|${h[side].input_match}`);
    }
    continue;
  }
  const want = cases[name];
  if (!want) { console.log(`bad|${name}: has strings here|add some for this grader`); continue; }
  const pattern = h.type === 'regex' ? h.pattern : h.input_match;
  const re = new RegExp(pattern, h.flags || '');
  // what reads as passed: a regex matches (contains) or doesn't (not_contains);
  // a tool_used with max 0 passes when no call matches
  const passes = (s) => {
    const hit = re.test(s);
    if (h.type === 'regex') return h.match === 'not_contains' ? !hit : hit;
    return h.max === 0 ? !hit : hit;
  };
  const [yes, no] = want;
  console.log(passes(yes) && !passes(no) ? `ok|${name}: passes and fails the strings it should` : `bad|${name}: passes and fails the strings it should|${pattern}`);
}
JS
); rc=$?
tally "$graders"
[ "$rc" -eq 0 ] || bad "the grader check ran" "exit $rc: $(tail -3 <<<"$graders")"
[ "$(grep -c '^ok|' <<<"$graders")" -ge "$(ls "$EVALS"/*/graders/*.md | wc -l)" ] || bad "every grader checked" "$(grep -c '^ok|' <<<"$graders") ok lines"

finish
