#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. deepen works on text alone,
# so the cases have no fixtures. This checks every case is in the shape
# `claude plugin eval` loads (skills-audit's check-evals.py), that its prompt
# is the one its case is about: no arguments for the empty-arguments case, a
# prompt to deepen for the other, that the one grader on the reply,
# empty-arguments-asks' asks grader, passes and fails the made-up replies it
# should, and that no case has an llm grader.
#
#   bash skills/deepen/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"

pass=0
fail=0
ok()   { pass=$((pass + 1)); echo "  ok   $1"; }
bad()  { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../skills-audit/scripts/check-evals.py" "$(dirname "$TESTS")")"; rc=$?
before=$fail
while IFS='|' read -r verdict name why; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "$why" ;;
  esac
done <<<"$format"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "check-evals.py ran" "exit $rc"

# prompt_of <case> — the prompt in its prompt.md, settings block left out.
prompt_of() {
  python3 -c 'import re,sys; print(re.match(r"---\n.*?\n---\n(.*)", open(sys.argv[1]).read(), re.S).group(1).strip())' \
    "$EVALS/$1/prompt.md"
}

echo "prompts"
for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  p="$(prompt_of "$c")"
  case "$c" in
    empty-arguments-asks)
      [ "$p" = /deepen ] && ok "$c: /deepen with no arguments" || bad "$c: no arguments" "$p" ;;
    rewrites-not-executes)
      [ -n "${p#/deepen }" ] && [ "${p#/deepen }" != "$p" ] && ok "$c: /deepen with a prompt to deepen" \
        || bad "$c: a prompt to deepen" "$p" ;;
    *)
      bad "$c: has a prompt check here" "add one for this case" ;;
  esac
done

echo "asks grader"
# empty-arguments-asks/01 reads the reply only for the question: a sentence
# naming the prompt that ends in a question mark. Run it on replies under
# Python's re, whose syntax for this pattern is the JavaScript RegExp's the
# eval runs it with (check-evals.py checks that). Each line is ok|bad <name>.
# A function, not a here-doc inside $( ): bash 3.2 parses a here-doc there as
# shell code and fails on an apostrophe in the Python.
asks_checks() {
  python3 - "$EVALS/empty-arguments-asks/graders/01-asks-for-prompt.md" <<'PY'
import re, sys
import yaml

h = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
flags = (re.I if "i" in h.get("flags", "") else 0) | (re.M if "m" in h.get("flags", "") else 0)

def passes(text):
    found = bool(re.search(h["pattern"], text, flags))
    return not found if h.get("match") == "not_contains" else found

for name, want, text in [
    ("a question naming the prompt", True, "What prompt would you like me to deepen?"),
    ("the question after a line of context", True,
     "deepen rewrites a prompt into a deeper version of the task.\n\nWhich prompt should I deepen?"),
    ("the question in bold", True, "**What's the prompt you want deepened?**"),
    ("the question naming prompts", True, "Which prompts do you want rewritten?"),
    ("Prompt capitalised, the question mark in parentheses", True, "Send me the Prompt (the one you want deepened?)"),
    # The replies a hand run of this case got, one per model: each asked.
    ("claude-sonnet-5-5's reply", True,
     "The skill was invoked with no prompt to deepen, so I need one from you before I can start.\n\n"
     "What prompt would you like me to deepen? Paste it in and I'll do the following:\n\n"
     "1. Say what a top professional would do that you didn't ask for.\n"
     "2. Name the rawest source material they'd start from.\n"
     "3. Name the methods and tools they'd use.\n"
     "4. Say what, other than you or me, would show the result is right.\n"
     "5. Rewrite your prompt to ask for the same deliverable, backed by that work."),
    ("claude-opus-5-5's reply", True, "What prompt do you want me to deepen? Paste it in and I'll work through it."),
    ("a request with no question mark", False, "Paste the prompt you want deepened."),
    ("a request in bold, no question mark", False, "**Paste the prompt** and I'll deepen it."),
    ("no question at all", False, "Here is a deeper version of your task."),
    ("a question naming something else", False, "Which file should I deepen?"),
    ("the prompt named, the question in the next sentence", False, "Paste the prompt below. Ready?"),
    ("the prompt named, the question on another line", False, "Paste the prompt below\nReady?"),
    ("a word that only starts with prompt", False, "Should I answer promptly?"),
]:
    print(f"{'ok' if passes(text) == want else 'bad'}|01-asks-for-prompt {'passes' if want else 'fails'} {name}")
PY
}
asks="$(asks_checks)"; rc=$?
before=$fail
while IFS='|' read -r verdict name; do
  case "$verdict" in
    ok) ok "$name" ;;
    bad) bad "$name" "the opposite" ;;
  esac
done <<<"$asks"
[ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "the asks grader checks ran" "exit $rc"

echo "no llm grader"
llm="$(grep -l '^type: llm' "$EVALS"/*/graders/*.md)"
[ -z "$llm" ] && ok "no case has an llm grader" || bad "no case has an llm grader" "$llm"
[ ! -e "$EVALS/llm-graders.txt" ] && ok "no llm-graders.txt" || bad "no llm-graders.txt" "it exists"

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
