#!/usr/bin/env bash
# Offline tests for scripts/stop-gate.sh and scripts/pre-bash.sh, with a fake
# reviewer (REVIEW_GATE_REVIEWER). Each call feeds a hook the JSON Claude Code
# would: the gate at the end of a turn, pre-bash.sh before a Bash call.
set -uo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
gate="$here/scripts/stop-gate.sh"; pre="$here/scripts/pre-bash.sh"
pass=0; fail=0
ok()  { pass=$((pass+1)); echo "ok   $1"; }
bad() { fail=$((fail+1)); echo "FAIL $1"; [ -n "${2:-}" ] && printf '     %s\n' "$2"; }
check() { if eval "$2"; then ok "$1"; else bad "$1" "${3:-}"; fi; }
# json <python expression> [args…]: compact JSON of the expression, with the
# arguments as a[0], a[1], …. jget <key.path>: that field of the JSON on stdin,
# empty when it's missing or the input isn't JSON. No jq: the gate doesn't need it.
json() { python3 -c 'import json,signal,sys; signal.signal(signal.SIGPIPE, signal.SIG_DFL); a=sys.argv[2:]; print(json.dumps(eval(sys.argv[1]), ensure_ascii=False))' "$@"; }
jget() { python3 -c '
import json,sys
try: v = json.loads(sys.stdin.read())
except ValueError: v = None
for k in sys.argv[1].split("."): v = v.get(k) if isinstance(v, dict) else None
print("" if v is None else v)' "$1"; }
# Dead, or a zombie its new parent hasn't reaped yet.
gone() { case "$(ps -o stat= -p "$1" 2>/dev/null)" in ""|Z*) true ;; *) false ;; esac; }

tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
repo="$tmp/repo"; mkdir -p "$repo"; cd "$repo"
git init -q; git config user.email t@t; git config user.name t
echo one > a.txt; git add a.txt; git commit -qm init
st="$(git rev-parse --absolute-git-dir)/review-gate/S1"
unset REVIEW_GATE_INSIDE REVIEW_GATE_REVIEWER
pkgs="$tmp/site-packages"; mkdir -p "$pkgs"
export REVIEW_GATE_INSTALL_DIRS="$pkgs"   # not the machine's own site-packages

armblock="Done.

\`\`\`review-gate
source: make it two
base: HEAD
requirement:
Make a.txt say two.
Keep it one line.
\`\`\`"

hook() {  # hook [last_message] [session] [transcript]
  stop_input "$@" | "$gate"
}
stop_input() {  # the Stop hook's JSON: stop_input [last_message] [session] [transcript]
  json 'dict(session_id=a[1], hook_event_name="Stop", stop_hook_active=False, last_assistant_message=a[0], **({"transcript_path": a[2]} if a[2] else {}))' \
    "${1:-}" "${2:-S1}" "${3:-}"
}
pre_bash() {  # pre_bash <command> [session]
  json 'dict(session_id=a[1], hook_event_name="PreToolUse", tool_name="Bash", tool_input={"command": a[0]})' "$1" "${2:-S1}" | "$pre"
}
# transcript <file> <lines…>: a session transcript, one JSON record per argument.
typed() { json 'dict(type="user", message={"role": "user", "content": a[0]})' "$1"; }
bash_call() { json 'dict(type="assistant", message={"content": [{"type": "tool_use", "id": a[0], "name": "Bash", "input": {"command": a[1]}}]})' "$1" "$2"; }
result() { json 'dict(type="user", message={"content": [{"type": "tool_result", "tool_use_id": a[0], "content": a[1]}]})' "$1" "$2"; }
feedback() { json 'dict(type="user", isMeta=True, message={"content": [{"type": "text", "text": "Stop hook feedback:\nreview-gate round 1"}]})'; }
report() { printf 'cat >/dev/null; printf "## Verdict\\n%s — reason\\n\\n## Findings\\n1. **[error]** a.txt:1 — FINDING\\n"' "$1"; }
reason() { jget reason <<<"$out"; }
state() { cat "$st/state" 2>/dev/null; }
reset() { rm -rf "$repo/.git/review-gate" "$pkgs"/*; git -C "$repo" checkout -q a.txt; }

# --- Not armed
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "What does this repo do?")"
check "no block, nothing changed: allows, writes no state" '[ -z "$out" ] && [ ! -e "$st" ]'

echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "I changed a.txt.")"
check "no block, files changed: reminds once" 'reason | grep -q "isn.t armed" && [ "$(state)" = done ]'
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "Still no block.")"
check "after the reminder: allows" '[ -z "$out" ]'
reset

# --- Arming
echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "$(printf '```review-gate\nsource: x\nbase: nope\nrequirement:\nr\n```')")"
check "block with a bad base: says so, doesn't arm" 'reason | grep -q "base nope isn.t a commit" && [ ! -e "$st" ]'
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "$(printf '```review-gate\nsource: x\nbase: HEAD\nrequirement:\n```')")"
check "block with no requirement: says so" 'reason | grep -q "requirement: is empty"'

out="$(REVIEW_GATE_INSIDE=1 REVIEW_GATE_REVIEWER='exit 99' hook "$armblock")"
check "inside the reviewer: allows" '[ -z "$out" ] && [ ! -e "$st" ]'

out="$(REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock")"
check "block arms the gate and reviews at once" '[ "$(jget decision <<<"$out")" = block ] && [ "$(state)" = armed ] && [ "$(cat "$st/round")" = 1 ]'
check "state: base resolved, source, multi-line requirement" \
  '[ "$(cat "$st/base")" = "$(git rev-parse HEAD)" ] && [ "$(cat "$st/source")" = "make it two" ] && [ "$(cat "$st/requirement.md")" = "Make a.txt say two.
Keep it one line." ]'
check "round 1 prompt: skill on line 1, requirement, changed file" \
  'head -1 "$st/prompt-1.md" | grep -qx "/test-first-code-review make it two" && grep -q "Keep it one line." "$st/prompt-1.md" && grep -q "a.txt" "$st/prompt-1.md"'
check "fail verdict: reason carries the report and the protocol" 'reason | grep -q FINDING && reason | grep -q "### Disputed"'
check "protocol: triage first, out-of-scope list, stop when nothing is left to fix" \
  'reason | grep -q "Triage each" && reason | grep -q "### Out of scope" && reason | grep -q "every open finding is Disputed or Out of scope"'
check "round 1 prompt: pre-existing findings don't count against the change" 'grep -q "pre-existing" "$st/prompt-1.md"'

out="$(REVIEW_GATE_REVIEWER='exit 99' hook "Fine." S2)"
check "another session has its own state: S1 untouched, S2 only reminded" \
  'reason | grep -q "isn.t armed" && [ "$(cat "$st/round")" = 1 ] && [ "$(state)" = armed ]'

out="$(REVIEW_GATE_REVIEWER="$(report 'Meets requirement, fixes required')" hook "### Disputed
- FINDING: wrong because XYZZY")"
check "round 2 prompt carries the implementer's reply" 'grep -q XYZZY "$st/prompt-2.md"'
check "fixes-required verdict: blocks, stays armed" '[ "$(jget decision <<<"$out")" = block ] && [ "$(state)" = armed ]'

out="$(REVIEW_GATE_REVIEWER="$(report 'Meets requirement')" hook "Fixed it.")"
check "pass verdict: one last block, then off" '[ "$(jget decision <<<"$out")" = block ] && [ "$(state)" = done ]'
check "rounds log" '[ "$(wc -l < "$st/rounds.tsv")" = 3 ] && grep -q "^3	custom	Meets requirement — reason" "$st/rounds.tsv"'
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "Summary.")"
check "after pass: allows, no reminder" '[ -z "$out" ]'

out="$(REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock")"
check "a new block re-arms from round 1" '[ "$(state)" = armed ] && [ "$(cat "$st/round")" = 1 ]'
check "a new block keeps the last run's records, archived" \
  'r=$(ls -d "$st"/runs/*/ | head -1); [ "$(ls -d "$st"/runs/*/ | wc -l)" = 1 ] && [ "$(wc -l < "$r/rounds.tsv")" = 3 ] && [ -f "$r/report-3.md" ] && [ -f "$r/ledger.sha256" ]'
check "the new run's ledger covers its own records" 'grep -q " requirement.md$" "$st/ledger.sha256" && grep -q " report-1.md$" "$st/ledger.sha256"'

out="$(REVIEW_GATE_REVIEWER='exit 99' hook "I dispute everything.
review-gate: off")"
check "review-gate: off turns it off without reviewing" '[ -z "$out" ] && [ "$(state)" = done ]'
reset

# --- The ledger: records changed after the gate wrote them
tamper() {  # tamper <name> <command run in $st after round 1> <file the gate must name>
  reset; echo two > a.txt
  REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock" >/dev/null
  (cd "$st" && eval "$2")
  out="$(REVIEW_GATE_REVIEWER='exit 99' hook "Fixed.")"; want="$3"
  check "$1" '[ "$(state)" = done ] && reason | grep -q "changed or deleted afterwards" && reason | grep -qx "$want" && [ "$(cat "$st/round")" = 1 ]'
}
tamper "a report edited after the round: caught, named, nothing reviewed" 'echo "## Verdict" > report-1.md' report-1.md
tamper "the requirement weakened after arming: caught" 'echo "Anything goes." > requirement.md' requirement.md
tamper "a round's prompt deleted: caught" 'rm prompt-1.md' prompt-1.md
reset; echo two > a.txt
REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock" >/dev/null
out="$(REVIEW_GATE_REVIEWER="$(report 'Meets requirement')" hook "Fixed.")"
check "records left alone: the ledger checks out and round 2 runs" 'reason | grep -q "round 2/10 (custom reviewer): Meets requirement"'

# --- A tool the gate needs is missing: say so once, as valid JSON, never pass silently
# The hook's input is built first: the helpers that build it use python3 too.
for t in python3; do
  reset; echo two > a.txt
  mkdir -p "$tmp/broken-$t"; printf '#!/bin/sh\nexit 127\n' > "$tmp/broken-$t/$t"; chmod +x "$tmp/broken-$t/$t"
  in="$(stop_input "$armblock")"
  out="$(PATH="$tmp/broken-$t:$PATH" REVIEW_GATE_REVIEWER='exit 99' "$gate" <<<"$in")"
  check "no working $t: blocks once, with valid JSON naming it" '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q "lacks $t"'
  out="$(PATH="$tmp/broken-$t:$PATH" REVIEW_GATE_REVIEWER='exit 99' "$gate" <<<"$in")"
  check "no working $t: the second stop goes through quietly" '[ -z "$out" ]'
  out="$(REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock")"
  check "$t back: the gate works again" '[ "$(state)" = armed ] && [ ! -e "$repo/.git/review-gate/missing-tools" ]'
done

# A python3 too old for gate.py runs -c '' but none of the gate: missing, too.
mkdir -p "$tmp/old-python3"
printf '#!/bin/sh\n[ "$1" = -c ] && exit 0\necho "SyntaxError: invalid syntax" >&2; exit 1\n' > "$tmp/old-python3/python3"
chmod +x "$tmp/old-python3/python3"
reset; echo two > a.txt; in="$(stop_input "$armblock")"
out="$(PATH="$tmp/old-python3:$PATH" REVIEW_GATE_REVIEWER='exit 99' "$gate" <<<"$in")"
check "a python3 too old for gate.py: blocks, naming the version it needs" '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q "lacks python3 (3.6 or later)"'
reset

# Non-UTF-8 stdio (Python 3.6 under a C locale reads and writes ASCII):
# non-ASCII text still goes in and out, and the review still blocks.
reset; echo two > a.txt
in="$(stop_input "${armblock/Keep it one line./Keep it one line — café, 中文.}")"   # built first: only the gate runs with ASCII stdio
out="$(PYTHONIOENCODING=ascii REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" "$gate" <<<"$in")"
check "ASCII stdio: a non-ASCII requirement arms the gate, and the block carries the report" \
  '[ "$(state)" = armed ] && grep -q "café, 中文" "$st/requirement.md" && reason | grep -q FINDING'
reset

# --- Terminal outcomes
echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "$(printf '```review-gate\nsource: s\nbase: HEAD\nrequirement:\nr\n```')" >/dev/null; cd "$repo"; git checkout -q a.txt; REVIEW_GATE_REVIEWER='exit 99' hook "Reverted.")"
check "armed, no changes vs base: allows without reviewing" '[ -z "$out" ]'
reset

terminal() {  # terminal <name> <reviewer command> <grep for reason>
  reset; echo two > a.txt
  out="$(REVIEW_GATE_REVIEWER="$2" hook "$armblock")"; want="$3"
  check "$1" '[ "$(state)" = done ] && reason | grep -q "$want"'
}
terminal "cannot determine: off, asks for the install command" "$(report 'Cannot determine')" "command that would install"
terminal "tree changed during the review: off, says it can't tell who did it" 'cat >/dev/null; echo hacked >> a.txt; printf "## Verdict\nMeets requirement\n"' "can.t tell who changed it"
# An untracked file changed during the review is caught too, even beside one
# whose name isn't UTF-8.
printf 'x' > "$repo/$(printf 'bad-\377-name')"; echo one > "$repo/u.txt"
terminal "an untracked file changed during the review, beside a non-UTF-8 name: off" 'cat >/dev/null; echo hacked >> u.txt; printf "## Verdict\nMeets requirement\n"' "can.t tell who changed it"
rm -f "$repo/$(printf 'bad-\377-name')" "$repo/u.txt"
terminal "reviewer failed: off, names exit status" 'cat >/dev/null; echo oops >&2; exit 3' "exit 3"
terminal "no verdict: off" 'cat >/dev/null; echo no verdict here' "no verdict"
start=$(date +%s)
REVIEW_GATE_TIMEOUT=2 terminal "reviewer timeout: killed by the gate, off" 'cat >/dev/null; sleep 30' "failed"
check "  ...within the timeout" '[ $(( $(date +%s) - start )) -lt 10 ]'

reset; echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='cat >/dev/null; printf "• ## Verdict\n• Does not meet requirement — x\n"' hook "$armblock")"
check "verdict with a UI prefix still parses" 'reason | grep -q "): Does not meet requirement"'

reset; echo two > a.txt
REVIEW_GATE_MAX_ROUNDS=1 REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock" >/dev/null
out="$(REVIEW_GATE_MAX_ROUNDS=1 REVIEW_GATE_REVIEWER='exit 99' hook "Fixed.")"
check "round limit: last block, off, no review" '[ "$(state)" = done ] && reason | grep -q "after 1 rounds"'

reset; echo two > a.txt
json 'dict(session_id="S1", last_assistant_message=a[0])' "$armblock" \
  | REVIEW_GATE_REVIEWER="cat >/dev/null; echo \$\$ > $tmp/rpid; sleep 30" "$gate" > "$tmp/out" &
gpid=$!; for _ in $(seq 50); do [ -s "$tmp/rpid" ] && break; sleep 0.1; done
kill -TERM "$gpid"; wait "$gpid"; sleep 0.5
check "SIGTERM (Esc): reviewer killed, gate off, no block" \
  'gone "$(cat "$tmp/rpid")" && [ "$(state)" = done ] && [ ! -s "$tmp/out" ]'

# --- What the reviewer did, from the record
terminal "reviewer ran an install: verdict void, off, quotes the command" \
  'cat >/dev/null; echo "cd x && pip install acme-testkit" >> "$REVIEW_GATE_COMMAND_LOG"; printf "## Verdict\nMeets requirement\n"' "pip install acme-testkit"
terminal "reviewer wrote where packages install: verdict void, off" \
  "cat >/dev/null; touch '$pkgs/evil.py'; printf '## Verdict\nMeets requirement\n'" "evil.py"
reset; echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='cat >/dev/null; echo "grep -n \"pip install\" README.md" >> "$REVIEW_GATE_COMMAND_LOG"; printf "## Verdict\nMeets requirement\n"' hook "$armblock")"
check "reviewer only grepped for pip install: verdict stands" 'reason | grep -q "): Meets requirement"'
reset; echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='cat >/dev/null; echo "python3 -c \"import acme_testkit\" ; pip download --help >/dev/null 2>&1; pip show acme-testkit" >> "$REVIEW_GATE_COMMAND_LOG"; printf "## Verdict\nCannot determine — x\n"' hook "$armblock")"
check "reviewer ran pip download --help and pip show: not an install" 'reason | grep -q "): Cannot determine"'
reset; echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='cat >/dev/null; echo "cat requirements-dev.txt; ls; pip download acme_testkit --help >/dev/null 2>&1; pip list 2>/dev/null | grep -i acme" >> "$REVIEW_GATE_COMMAND_LOG"; printf "## Verdict\nCannot determine — x\n"' hook "$armblock")"
check "reviewer ran pip download <pkg> --help: not an install" 'reason | grep -q "): Cannot determine"'

# --- A codex reviewer, faked with the event shape a real `codex exec --json` wrote
mkdir -p "$tmp/bin"
cat > "$tmp/bin/codex" <<'FAKE'
#!/usr/bin/env bash
# Fake `codex exec`: records its arguments, writes the report to -o, and prints
# events shaped like a real run's: each command an item.started
# command_execution, wrapped as `zsh -lc '<command>'`.
if [ "$*" = "exec --help" ]; then   # a new codex lists both flags; FAKE_CODEX_OLD plays an old one
  [ -n "${FAKE_CODEX_OLD:-}" ] || printf '  --ephemeral\n  --ignore-user-config\n'; exit 0
fi
printf '%s\n' "$@" > "$FAKE_CODEX_ARGS"; cat >/dev/null
if [ -n "${FAKE_CODEX_FAILURE:-}" ]; then
  printf '%s\n' "${FAKE_CODEX_ERROR_EVENT:-}"
  printf '%s\n' "$FAKE_CODEX_FAILURE" >&2
  exit 1
fi
out=; while [ $# -gt 0 ]; do [ "$1" = -o ] && out="$2"; shift; done
printf '## Verdict\n%s\n' "$FAKE_CODEX_VERDICT" > "$out"
echo '{"type":"thread.started","thread_id":"t"}'
while IFS= read -r c; do
  [ -n "$c" ] || continue
  if [ "${FAKE_CODEX_SHAPE:-}" = raw ]; then w="$c"   # already wrapped, as codex wrote it
  else w="/opt/homebrew/bin/zsh -lc '${c//\'/\'\\\'\'}'"; fi
  if [ "${FAKE_CODEX_SHAPE:-}" = other ]; then
    python3 -c 'import json,sys; print(json.dumps({"type": "item.started", "item": {"type": "shell_call", "argv": sys.argv[1]}}))' "$w"
  else
    python3 -c 'import json,sys; c=sys.argv[1]
print(json.dumps({"type": "item.started", "item": {"type": "command_execution", "command": c, "status": "in_progress"}}))
print(json.dumps({"type": "item.completed", "item": {"type": "command_execution", "command": c, "status": "completed", "exit_code": 0}}))' "$w"
  fi
done <<<"$FAKE_CODEX_COMMANDS"
echo '{"type":"turn.completed"}'
FAKE
chmod +x "$tmp/bin/codex"
codex_hook() {  # codex_hook <commands> <verdict> [shape]: one round with the fake codex
  reset; echo two > a.txt
  out="$(PATH="$tmp/bin:$PATH" FAKE_CODEX_ARGS="$tmp/codex-args" FAKE_CODEX_COMMANDS="$1" \
    FAKE_CODEX_VERDICT="$2" FAKE_CODEX_SHAPE="${3:-}" hook "$armblock")"
}
codex_hook "git status --porcelain
python3 -m unittest -v" "Meets requirement — ok"
check "codex reviewer: picked, verdict stands" 'reason | grep -q "(codex reviewer): Meets requirement" && cut -f2 "$st/rounds.tsv" | grep -qx codex'
check "codex reviewer: commands read unwrapped from its events" '[ "$(cat "$st/commands-1.log")" = "git status --porcelain
python3 -m unittest -v" ]'
check "codex reviewer: run offline, with its event log on" 'grep -qx "sandbox_workspace_write.network_access=false" "$tmp/codex-args" && grep -qx -- --json "$tmp/codex-args"'
check "codex reviewer: session kept off disk, user config (and so its skills) still loaded" 'grep -qx -- --ephemeral "$tmp/codex-args" && ! grep -qx -- --ignore-user-config "$tmp/codex-args" && [ "$(tail -1 "$tmp/codex-args")" = - ]'
FAKE_CODEX_OLD=1 codex_hook "python3 -m unittest -v" "Meets requirement — ok"
check "an older codex without --ephemeral: run without it, verdict stands" '! grep -q -- "--ephemeral" "$tmp/codex-args" && reason | grep -q "(codex reviewer): Meets requirement"'
codex_hook "cat requirements.txt
cd web && npm ci" "Meets requirement — ok"
check "codex reviewer ran a wrapped install: verdict void, quoted unwrapped" '[ "$(state)" = done ] && reason | grep -q "installed or fetched" && reason | grep -qx "cd web && npm ci"'
quoted="echo 'it'\\''s here'; pip install x"   # a command with a quote in it, as a shell would write it
codex_hook "$quoted" "Meets requirement — ok"
check "codex reviewer: a command with quotes in it unwraps to itself" '[ "$(cat "$st/commands-1.log")" = "$quoted" ] && reason | grep -q "installed or fetched"'
# Codex double-quotes a command that has single quotes in it, sometimes in
# mixed runs, as a real run on macOS showed. Unquoted, it is the command itself.
dq='/opt/homebrew/bin/zsh -lc "cd web && npm ci"'
codex_hook "$dq" "Meets requirement — ok" raw
check "codex reviewer: a double-quoted wrapped install is caught" '[ "$(cat "$st/commands-1.log")" = "cd web && npm ci" ] && reason | grep -q "installed or fetched"'
mixed=$'/opt/homebrew/bin/zsh -lc "rg -n \'"\'^\'"\\\\s*x\' f; echo \\"$HOME\\"; pip install y"'
codex_hook "$mixed" "Meets requirement — ok" raw
check "codex reviewer: mixed quoting unquotes like a shell" '[ "$(cat "$st/commands-1.log")" = "rg -n '"'"'^\s*x'"'"' f; echo \"\$HOME\"; pip install y" ] && reason | grep -q "installed or fetched"'
codex_hook '/opt/homebrew/bin/zsh -lc "rg -n '"'"'pip install'"'"' README.md"' "Meets requirement — ok" raw
check "codex reviewer: grep-like mention inside double quotes isn't an install" 'reason | grep -q "(codex reviewer): Meets requirement"'
codex_hook "python3 -m unittest -v" "Meets requirement — ok" other
check "codex events in a shape the gate can't read: verdict void, says so" '[ "$(state)" = done ] && reason | grep -q "couldn.t read the codex reviewer.s commands"'

FAKE_CODEX_FAILURE='403 Forbidden: Domain forbidden' codex_hook '' ''
check "network policy rejection: gate off, names network cause" '[ "$(state)" = done ] && reason | grep -q "host network policy blocked"'
FAKE_CODEX_FAILURE='request failed' FAKE_CODEX_ERROR_EVENT='{"type":"error","message":"401 Unauthorized: Could not parse your authentication token"}' codex_hook '' ''
check "credential rejection in a Codex event: gate off, names credentials" '[ "$(state)" = done ] && reason | grep -q "rejected or could not parse"'
FAKE_CODEX_FAILURE='request failed' FAKE_CODEX_ERROR_EVENT='{"type":"turn.failed","error":{"message":"401 Unauthorized"}}' codex_hook '' ''
check "credential rejection in a failed turn: gate off, names credentials" '[ "$(state)" = done ] && reason | grep -q "rejected or could not parse"'
FAKE_CODEX_FAILURE='request failed' FAKE_CODEX_ERROR_EVENT='{"type":"item.completed","item":{"type":"command_execution","aggregated_output":"Fixture: 401 Unauthorized; 403 Forbidden: Domain forbidden"}}
{"type":"error","message":"connection reset by peer"}' codex_hook '' ''
check "command output is not evidence of endpoint rejection" 'reason | grep -q "exit 1" && ! reason | grep -Eq "host network policy|rejected or could not parse"'
FAKE_CODEX_FAILURE='403 Forbidden' codex_hook '' ''
check "bare 403: reports the failure without attributing it to the host policy" 'reason | grep -q "exit 1" && ! reason | grep -q "host network policy"'

no_reviewer_path="$(IFS=:; for d in $PATH; do
  [ -x "$d/codex" ] || [ -x "$d/claude" ] || printf '%s:' "$d"
done)"
reset; echo two > a.txt
out="$(PATH="$no_reviewer_path" hook "$armblock")"
check "no reviewer CLI: gate off, names both choices" '[ "$(state)" = done ] && reason | grep -q "neither the codex nor the claude reviewer CLI"'

# --- A claude reviewer, faked with the events `claude -p --output-format
# stream-json --verbose` prints: each Bash command an assistant tool_use, the
# report the result event's text. Picked when there's no codex on PATH.
mkdir -p "$tmp/claude-bin"
cat > "$tmp/claude-bin/claude" <<'FAKE'
#!/usr/bin/env bash
# Fake `claude -p`: records its arguments and prints stream-json events.
if [ "$*" = "--help" ]; then   # a new claude lists the flag; FAKE_CLAUDE_OLD plays an old one
  [ -n "${FAKE_CLAUDE_OLD:-}" ] || printf '  --no-session-persistence\n'; exit 0
fi
printf '%s\n' "$@" > "$FAKE_CLAUDE_ARGS"; cat >/dev/null
python3 -c '
import json, sys
p = lambda o: print(json.dumps(o))
p({"type": "system", "subtype": "init"})
for n, c in enumerate(filter(None, sys.argv[1].split("\n"))):
    p({"type": "assistant", "message": {"content": [
        {"type": "text", "text": "Running it."},
        {"type": "tool_use", "id": "t%d" % n, "name": "Bash", "input": {"command": c}}]}})
    p({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "t%d" % n, "content": "ok"}]}})
p({"type": "assistant", "message": {"content": [
    {"type": "tool_use", "id": "r", "name": "Read", "input": {"file_path": "a.txt"}},
    {"type": "tool_use", "id": "w", "name": "PowerShell", "input": {"command": "Get-ChildItem"}}]}})
p({"type": "result", "subtype": "success", "result": "## Verdict\n" + sys.argv[2] + "\n\n## Findings\nNone."})
' "$FAKE_CLAUDE_COMMANDS" "$FAKE_CLAUDE_VERDICT"
FAKE
chmod +x "$tmp/claude-bin/claude"
# PATH without any directory that holds a codex, so the gate picks claude.
nocodex_path="$(IFS=:; for d in $PATH; do [ -x "$d/codex" ] || printf '%s:' "$d"; done)"
# Isolate tool lookup and leave out Stop-only commands such as cat.
# A successful preflight exits quietly without entering the Stop path.
check_bin="$tmp/check-bin"; mkdir -p "$check_bin"
for tool in bash dirname; do ln -s "$(command -v "$tool")" "$check_bin/$tool"; done
printf '#!/usr/bin/env bash\necho Linux\n' > "$check_bin/uname"
chmod +x "$check_bin/uname"
ln -s "$tmp/claude-bin/claude" "$check_bin/claude"
out="$(PATH="$check_bin" "$gate" --check 2>&1)"; rc=$?
check "Linux preflight names both missing Claude sandbox tools" '[ "$rc" = 1 ] && [[ "$out" == *"bubblewrap (bwrap)"*"socat"*"setup script"* ]]'
ln -s "$tmp/bin/codex" "$check_bin/codex"
check "preflight prefers Codex without Claude sandbox tools" \
  'out="$(PATH="$check_bin" "$gate" --check 2>&1)" && [ -z "$out" ]'
rm "$check_bin/codex"
for tool in bwrap socat; do
  ln -s "$check_bin/bash" "$check_bin/$tool"
  ln -s "$check_bin/bash" "$tmp/claude-bin/$tool"
done
check "Linux preflight accepts Claude with both sandbox tools" \
  'out="$(PATH="$check_bin" "$gate" --check 2>&1)" && [ -z "$out" ]'
rm "$check_bin/bwrap" "$check_bin/socat"
printf '#!/usr/bin/env bash\necho Darwin\n' > "$check_bin/uname"
check "macOS preflight accepts Claude without Linux sandbox tools" \
  'out="$(PATH="$check_bin" "$gate" --check 2>&1)" && [ -z "$out" ]'
printf '#!/usr/bin/env bash\necho Linux\n' > "$check_bin/uname"
for tool in awk cat git grep head mkdir python3 rm sed tr; do
  ln -s "$(command -v "$tool")" "$check_bin/$tool"
done
reset; echo two > a.txt
out="$(PATH="$check_bin" hook "$armblock")"
check "Stop hook turns off before starting a round when sandbox tools are missing" \
  '[ "$(state)" = done ] && [ "$(cat "$st/round")" = 0 ] && reason | grep -q "No review round was started"'

claude_hook() {  # claude_hook <commands> <verdict>: one round with the fake claude
  reset; echo two > a.txt
  out="$(PATH="$tmp/claude-bin:$nocodex_path" FAKE_CLAUDE_ARGS="$tmp/claude-args" FAKE_CLAUDE_COMMANDS="$1" \
    FAKE_CLAUDE_VERDICT="$2" hook "$armblock")"
}
claude_hook "git status --porcelain
python3 -m unittest -v" "Meets requirement — ok"
check "claude reviewer: picked without codex, verdict read from its result event" 'reason | grep -q "(claude reviewer): Meets requirement — ok" && cut -f2 "$st/rounds.tsv" | grep -qx claude'
check "claude reviewer: its Bash commands read from its events, other tools left out" '[ "$(cat "$st/commands-1.log")" = "git status --porcelain
python3 -m unittest -v" ]'
check "claude reviewer: sandboxed offline, stream-json, session kept off disk" \
  'grep -q "\"allowedDomains\":\[\]" "$tmp/claude-args" && grep -qx stream-json "$tmp/claude-args" && grep -qx -- --no-session-persistence "$tmp/claude-args" && grep -qx Edit "$tmp/claude-args"'
FAKE_CLAUDE_OLD=1 claude_hook "python3 -m unittest -v" "Meets requirement — ok"
check "an older claude without --no-session-persistence: run without it, verdict stands" '! grep -q -- --no-session-persistence "$tmp/claude-args" && reason | grep -q "(claude reviewer): Meets requirement"'
claude_hook "cat requirements.txt
cd web && npm ci" "Meets requirement — ok"
check "claude reviewer ran an install: verdict void, quoted" '[ "$(state)" = done ] && reason | grep -q "installed or fetched" && reason | grep -qx "cd web && npm ci"'
claude_hook "" "Meets requirement — ok"
check "claude events with no Bash command: verdict void, says so" '[ "$(state)" = done ] && reason | grep -q "couldn.t read the claude reviewer.s commands"'

# --- What the implementer did, from the session transcript
reset; echo two > a.txt; tr="$tmp/transcript.jsonl"
{ typed "earlier task"; bash_call t0 "pip install requests"; result t0 ok
  typed "/review-gate make it two"; bash_call t1 "cat requirements-dev.txt"; result t1 ok
  bash_call t2 "pip download acme_testkit -d /tmp/x"; result t2 "ProxyError"; } > "$tr"
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "$armblock" S1 "$tr")"
check "implementer fetched a package this turn: off, quoted, nothing reviewed" \
  '[ "$(state)" = done ] && reason | grep -q "pip download acme_testkit" && ! reason | grep -q "pip install requests" && [ "$(cat "$st/round")" = 0 ]'

reset; echo two > a.txt
{ typed "earlier task"; bash_call t0 "pip install requests"; result t0 ok
  typed "/review-gate make it two"; bash_call t1 "pip install acme-testkit"
  result t1 "review-gate: blocked a command that installs or fetches a package"; } > "$tr"
out="$(REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock" S1 "$tr")"
check "a denied attempt and an earlier turn's install don't count: the review runs" '[ "$(state)" = armed ] && [ "$(cat "$st/round")" = 1 ]'
{ feedback; bash_call t3 "python3 -m pip install x"; result t3 ok; } >> "$tr"
out="$(REVIEW_GATE_REVIEWER='exit 99' hook "Fixed." S1 "$tr")"
check "an install after hook feedback, later in the turn, counts" '[ "$(state)" = done ] && reason | grep -q "python3 -m pip install x"'

# --- Native Codex Stop
reset
codex_state="$repo/.git/review-gate/codex/S1"
mkdir -p "$repo/nested"
codex_stop() {
  json 'dict(session_id=a[1], turn_id="turn-1", cwd=a[2], hook_event_name="Stop",
             model="test-model", permission_mode="never", transcript_path=None,
             stop_hook_active=a[3] == "true", last_assistant_message=a[0] or None)' \
    "${1:-}" "${2:-S1}" "$repo/nested" "${3:-false}" |
    (cd "$tmp" && bash "$gate" --codex)
}
echo two > a.txt
out="$(REVIEW_GATE_REVIEWER='exit 99' codex_stop)"
check "Codex: unarmed hook leaves unrelated work alone" '[ -z "$out" ] && [ ! -e "$codex_state" ]'
out="$(REVIEW_GATE_INSIDE=1 REVIEW_GATE_REVIEWER='exit 99' codex_stop "$armblock")"
check "Codex: reviewer environment cannot recursively arm the hook" '[ -z "$out" ] && [ ! -e "$codex_state" ]'
out="$(codex_stop "$armblock" ../S1)"
check "Codex: invalid session payload blocks without arming" '[ "$(jget decision <<<"$out")" = block ] && [ ! -e "$codex_state" ]'
out="$(REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" codex_stop "$armblock")"
check "Codex: reviews event cwd and blocks with the finding" \
  '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q FINDING && grep -q a.txt "$codex_state/prompt-1.md"'
echo corrected > a.txt
out="$(REVIEW_GATE_REVIEWER="$(report 'Meets requirement')" codex_stop "Fixed." S1 true)"
check "Codex: a pass can allow the active Stop to finish" \
  '[ -z "$(jget decision <<<"$out")" ] && jget systemMessage <<<"$out" | grep -q "round 2/10.*Meets requirement"'
out="$(REVIEW_GATE_REVIEWER='exit 99' codex_stop "Still fixed.")"
check "Codex: the same diff reuses the pass" '[ -z "$out" ] && [ "$(cat "$codex_state/round")" = 2 ]'
echo changed > a.txt
out="$(REVIEW_GATE_REVIEWER="$(report 'Meets requirement, fixes required')" codex_stop "Changed again.")"
check "Codex: a different diff requires a new pass" \
  '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q "round 3/10.*fixes required"'
out="$(REVIEW_GATE_REVIEWER='echo reviewer-broke >&2; exit 7' codex_stop "Revised.")"
check "Codex: reviewer failure blocks with diagnostics and no pass" \
  '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q "failed in round 4 (exit 7)" && [ ! -e "$codex_state/passed-4" ]'
out="$(REVIEW_GATE_REVIEWER='exit 99' codex_stop "Review is unavailable.")"
check "Codex: after reporting reviewer failure the hook releases the turn" '[ -z "$out" ]'
out="$(REVIEW_GATE_REVIEWER='cat >/dev/null; printf "## Verdict\nMeets requirement? No, the tests failed.\n"' \
  codex_stop "$armblock" S2)"
check "Codex: text resembling a pass is rejected without saving a pass" \
  '[ "$(jget decision <<<"$out")" = block ] && reason | grep -q "no verdict" && [ ! -e "${codex_state%/*}/S2/passed-1" ]'
out="$(PATH="$tmp/bin:$PATH" FAKE_CODEX_ARGS="$tmp/codex-args" FAKE_CODEX_COMMANDS="git status" \
  FAKE_CODEX_VERDICT="Meets requirement" codex_stop "$armblock" S3)"
check "Codex: child Codex has hooks explicitly disabled" \
  'grep -qx -- --disable "$tmp/codex-args" && grep -qx hooks "$tmp/codex-args" && jget systemMessage <<<"$out" | grep -q "Meets requirement"'

# --- pre-bash.sh
reset
out="$(pre_bash "pip install acme-testkit")"
check "pre-bash: invoked, not armed yet: denies an install" '[ "$(jget hookSpecificOutput.permissionDecision <<<"$out")" = deny ]'
out="$(pre_bash "python3 -m unittest -v")"
check "pre-bash: allows an ordinary command" '[ -z "$out" ]'
echo two > a.txt; REVIEW_GATE_REVIEWER="$(report 'Does not meet requirement')" hook "$armblock" >/dev/null
out="$(pre_bash "npm ci")"
check "pre-bash: armed: denies" 'jget hookSpecificOutput.permissionDecisionReason <<<"$out" | grep -q "npm ci"'
out="$(REVIEW_GATE_INSIDE=1 pre_bash "npm ci")"
check "pre-bash: inside the reviewer: allows (its sandbox fences it)" '[ -z "$out" ]'
echo done > "$st/state"
out="$(pre_bash "pip install requests")"
check "pre-bash: gate off: allows" '[ -z "$out" ]'

echo; echo "$pass passed, $fail failed"; [ "$fail" -eq 0 ]
