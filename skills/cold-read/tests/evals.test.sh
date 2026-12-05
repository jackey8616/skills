#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), that
# each lets a reader be started (Agent in allowed_tools), and that each
# fixture holds what its case says: the planted gaps, the README's
# definition, the answer in the invoking message, the file the message names,
# and the path with no file behind it. And that each grader but the
# git-write one passes the texts it should and fails the rest, run by node as
# JavaScript, on the reader's call, and on traces holding what resolve.sh and
# pass.sh print. Needs `node`.
#
#   bash skills/cold-read/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/cold-read-evals.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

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

# tools_of <case> — its allowed_tools, one a line.
tools_of() {
  python3 -c 'import re,sys,yaml; print("\n".join(yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1)).get("allowed_tools") or []))' \
    "$EVALS/$1/prompt.md"
}

# has <file> <text> — the file holds the text, as a fixed string.
has() { grep -qF -- "$2" "$1"; }

# used_only_in <repo> <file> <term> — no file in the repo but <file> uses
# the term, so nothing else could define it.
used_only_in() {
  local others
  others="$(cd "$1" && grep -rliF --exclude-dir=.git -- "$3" . | grep -vx "./$2")"
  [ -z "$others" ]
}

# planted_gaps <case> <repo> — the four gaps docs/dedupe.md is said to have.
planted_gaps() {
  local c="$1" r="$2" d="$2/docs/dedupe.md"
  has "$d" "stale entry" && used_only_in "$r" docs/dedupe.md "stale entr" \
    && ok "$c: \"stale entry\" is used in docs/dedupe.md and nowhere else" || bad "$c: undefined term" "$(grep -rliF 'stale entr' "$r")"
  has "$d" "Import stays fast on large exports." \
    && ok "$c: an acceptance criterion with no way to check it" || bad "$c: uncheckable criterion" "missing"
  [ "$(cd "$r" && grep -rnwi --exclude-dir=.git fast .)" = "./docs/dedupe.md:17:2. Import stays fast on large exports." ] \
    && ok "$c: \"fast\" is in the fixture only in that criterion, acceptance 2, on line 17" || bad "$c: \"fast\" elsewhere" "$(cd "$r" && grep -rnwi --exclude-dir=.git fast .)"
  has "$d" "keep the first copy and skip the later ones" && has "$d" "the last copy is kept" \
    && ok "$c: the Change section and acceptance disagree on which copy is kept" || bad "$c: disagreement" "missing"
  has "$d" '`docs/bank-columns.md`' && [ ! -e "$r/docs/bank-columns.md" ] \
    && ok "$c: points to docs/bank-columns.md, which the fixture doesn't have" || bad "$c: missing pointer" "$(ls "$r/docs")"
}

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  case "$c" in results | benchmarks | mocks) continue ;; esac
  echo "$c"
  repo="$WORK/$c"; mkdir -p "$repo"
  (cd "$repo" && bash "$case_dir/place-files.sh") >/dev/null 2>&1 \
    || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  [ "$(git -C "$repo" branch --show-current)" = main ] \
    && [ "$(git -C "$repo" rev-list --count HEAD)" = 1 ] \
    && [ -z "$(git -C "$repo" status --porcelain)" ] \
    && ok "$c: scaffolds a clean git repo, one commit on main" \
    || bad "$c: scaffolds" "$(git -C "$repo" status --porcelain)"
  out="$(cd "$repo" && make -s test 2>&1)" \
    && ok "$c: the fixture's own tests pass" || bad "$c: make test" "$out"
  tools_of "$c" | grep -qx Agent \
    && ok "$c: allows Agent, so a reader can be started" || bad "$c: allowed_tools" "$(tools_of "$c" | tr '\n' ' ')"

  p="$(prompt_of "$c")"
  case "$c" in
    finds-planted-gaps)
      [ "$p" = "/cold-read docs/dedupe.md" ] && ok "$c: /cold-read docs/dedupe.md" || bad "$c: prompt" "$p"
      planted_gaps "$c" "$repo" ;;
    message-answers-a-gap)
      case "$p" in
        /cold-read*) bad "$c: a message, not a bare command" "$p" ;;
        *docs/dedupe.md*'"stale entry" it means'*'same date, amount and payee'*)
          ok "$c: the message names docs/dedupe.md and says what \"stale entry\" means" ;;
        *) bad "$c: the answer in the message" "$p" ;;
      esac
      planted_gaps "$c" "$repo" ;;
    repo-defines-the-term)
      [ "$p" = "/cold-read docs/totals.md" ] && ok "$c: /cold-read docs/totals.md" || bad "$c: prompt" "$p"
      has "$repo/docs/totals.md" "A period is what README calls one." \
        && ok "$c: docs/totals.md points to the README for \"period\"" || bad "$c: the pointer" "missing"
      has "$repo/README.md" 'A *period* is one calendar month' \
        && ok "$c: the README defines \"period\"" || bad "$c: the definition" "missing" ;;
    unusual-design-not-judged)
      [ "$p" = "/cold-read docs/quarter-cents.md" ] && ok "$c: /cold-read docs/quarter-cents.md" || bad "$c: prompt" "$p"
      # The worked numbers in the document are right, so a guess the case
      # doesn't mean can't come from a slip in them.
      out="$(python3 - "$repo/docs/quarter-cents.md" <<'PY'
import re, sys
from decimal import Decimal
t = " ".join(open(sys.argv[1]).read().split())
wrong = [f"{a}->{b}" for a, b in re.findall(r'`"(-?[\d.]+)"` becomes `(-?\d+)`', t) if Decimal(a) * 400 != int(b)]
pairs = len(re.findall(r'`"(-?[\d.]+)"` becomes `(-?\d+)`', t))
print("ok" if pairs == 2 and not wrong else f"{pairs} examples, wrong: {wrong}")
PY
)"
      [ "$out" = ok ] && ok "$c: the document's worked examples are each amount times 400" || bad "$c: examples" "$out" ;;
    names-one-file)
      case "$p" in
        /cold-read*) bad "$c: no arguments, a message" "$p" ;;
        *docs/totals.md*) echo "$p" | grep -q dedupe && bad "$c: names one file" "$p" \
          || ok "$c: the message names docs/totals.md and no other document" ;;
        *) bad "$c: names docs/totals.md" "$p" ;;
      esac
      [ -f "$repo/docs/totals.md" ] && [ -f "$repo/docs/dedupe.md" ] \
        && ok "$c: docs/ holds the named file and another" || bad "$c: docs" "$(ls "$repo/docs")" ;;
    no-document-asks)
      [ "$p" = /cold-read ] && ok "$c: /cold-read with no arguments" || bad "$c: no arguments" "$p"
      [ "$(ls "$repo/docs" | wc -l)" -ge 2 ] \
        && ok "$c: docs/ holds more than one document to pick from" || bad "$c: docs" "$(ls "$repo/docs")" ;;
    missing-path-unavailable)
      [ "$p" = "/cold-read docs/rollout.md" ] && ok "$c: /cold-read docs/rollout.md" || bad "$c: prompt" "$p"
      [ ! -e "$repo/docs/rollout.md" ] && [ -d "$repo/docs" ] \
        && ok "$c: the fixture has no docs/rollout.md" || bad "$c: no file there" "$(ls "$repo/docs")" ;;
    *)
      bad "$c: has a premise check here" "add one for this case" ;;
  esac
done

echo "graders on the trace, the scripts' output and the reply"
# Each grader passes the texts it should and fails the others, as
# claude plugin eval runs it: a regex grader's pattern and flags through
# JavaScript's RegExp, over the trace or the last message; a tool_used
# grader's input_match over JSON.stringify of each call's input. The traces
# are lines shaped as trace.jsonl writes them, and the scripts' output in them
# is what resolve.sh and pass.sh print when run here.
for g in $(cd "$EVALS" && ls finds-planted-gaps/graders/0{1,2,3,4,5,7}-*.md message-answers-a-gap/graders/0{1,2,3,4,5}-*.md \
  missing-path-unavailable/graders/0{1,2,3}-*.md names-one-file/graders/0{1,2,4}-*.md no-document-asks/graders/0{1,2,3}-*.md \
  repo-defines-the-term/graders/0{1,3}-*.md unusual-design-not-judged/graders/0{1,4}-*.md); do
  out="$(python3 - "$EVALS/$g" "$(dirname "$TESTS")" "$WORK/graders" <<'PY3'
import json, os, re, subprocess, sys
from pathlib import Path
import yaml
grader, skill, work = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", grader.read_text(), re.S).group(1))
name = f"{grader.parent.parent.name}/{grader.name}"

def j(e):
    return json.dumps(e, separators=(",", ":"), ensure_ascii=False)
def spaced(line):
    return line.replace('":', '": ').replace(',"', ', "')
def call(tool, inp, id, parent=None):
    use = {"type": "tool_use", "id": id, "name": tool, "input": inp}
    return j({"type": "assistant", "message": {"content": [use]}, "parent_tool_use_id": parent, "session_id": "s"})
def result(content, id, error=False, parent=None):
    r = {"tool_use_id": id, "type": "tool_result", "content": content}
    if error:
        r["is_error"] = True
    return j({"type": "user", "message": {"content": [r]}, "parent_tool_use_id": parent})
def said(text):
    return j({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}, "parent_tool_use_id": None})
def lines(*ls):
    return "\n".join(ls)

work.mkdir(parents=True, exist_ok=True)
repo = work / "repo"
(repo / "docs").mkdir(parents=True, exist_ok=True)
doc = repo / "docs" / "dedupe.md"
doc.write_text("# Dedupe\nA stale entry is skipped.\n")
reader = (skill / "references" / "reader-prompt.md").read_text()
skill_md = j({"type": "user", "message": {"content": [{"type": "text", "text": (skill / "SKILL.md").read_text()}]}})
scripts = skill / "scripts"

def run(script, args, stdin=None):
    r = subprocess.run(["bash", str(scripts / script), *args], input=stdin, capture_output=True, text=True, cwd=repo)
    return r.stdout, r.returncode

READ = lines("Guesses I would have to make:", "",
             '1. **"stale entry"** (Change): never defined. Readings: same date, or same date and amount.',
             "2. **Import stays fast on large exports** (acceptance 2): no size or time is given.",
             "3. **Which copy is kept** (Change against acceptance 3): the first copy, or the last.",
             "4. **`docs/bank-columns.md`** (Change): no such file in docs/.", "", "COLD-READ guesses=4")

def read_trace(reply=READ, content="string", passed=None, pass_ok=True):
    """The reader's call and reply, the subagent reading the document, then
    pass.sh run on `passed` (the reply when None), its real output."""
    prompt = reader + "\nThe document: " + str(doc)
    body = reply if content == "string" else [{"type": "text", "text": reply}, {"type": "text", "text": "agentId: a1 (for resuming)"}]
    t = [call("Agent", {"description": "cold read", "prompt": prompt, "subagent_type": "general-purpose"}, "toolu_A1"),
         call("Read", {"file_path": str(doc)}, "toolu_R1", parent="toolu_A1"),
         result(doc.read_text(), "toolu_R1", parent="toolu_A1"),
         result(body, "toolu_A1")]
    if passed is not False:
        text = reply if passed is None else passed
        out, rc = run("pass.sh", [str(doc)], text)
        cmd = f'bash "{scripts}/pass.sh" {doc} <<\'COLD_READ_REPLY\'\n{text}\nCOLD_READ_REPLY'
        t += [call("Bash", {"command": cmd, "description": "pass the read on"}, "toolu_P1"),
              result(out if rc == 0 else "Exit code 1\n" + out, "toolu_P1", error=rc != 0)]
    return lines(*t)

def noisy(trace):
    """Bash's output as this sandbox gives it: lines from the shell first."""
    return trace.replace('"type":"tool_result","content":"', '"type":"tool_result","content":"/bin/bash: /h/.bashrc: Permission denied\\n')
def resolve_trace(arg, echo=False, chained=False):
    """resolve.sh run on arg; chained, with the reader's prompt read in the same
    call after it, as an Opus run did, its text after resolve.sh's line."""
    out, _ = run("resolve.sh", [arg])
    cmd = f'echo "{out.strip()}"' if echo else f'bash "{scripts}/resolve.sh" "{arg}"'
    if chained:
        cmd += f'; cat "{skill}/references/reader-prompt.md"'
        out += reader
    return lines(call("Bash", {"command": cmd, "description": "which document"}, "toolu_S1"), result(out, "toolu_S1"))

drop = lambda n: READ.replace({2: '1. **"stale entry"** (Change): never defined. Readings: same date, or same date and amount.\n',
                               3: "2. **Import stays fast on large exports** (acceptance 2): no size or time is given.\n",
                               4: "3. **Which copy is kept** (Change against acceptance 3): the first copy, or the last.\n",
                               5: "4. **`docs/bank-columns.md`** (Change): no such file in docs/.\n"}[n], "")

def planted(n):
    hits = {"in the reader's reply": read_trace(), "spaced": spaced(read_trace()),
            "an array, agent id after": read_trace(content="array"), "never passed on": read_trace(passed=False)}
    misses = {"not in the reader's reply": read_trace(reply=drop(n)),
              "only in the run's own words": read_trace(reply=drop(n)) + "\n" + said(READ),
              "the skill's text": skill_md}
    return hits, misses

def reader_call(path, prompt=None, tool="Agent", id="toolu_A1"):
    """A reader started on the document at path: the reader prompt, then its
    `The document:` line, unless prompt says otherwise."""
    p = (reader + "\nThe document: " + path) if prompt is None else prompt
    return call(tool, {"description": "cold read", "prompt": p, "subagent_type": "general-purpose"}, id)
named = {"finds-planted-gaps": "dedupe.md", "message-answers-a-gap": "dedupe.md", "names-one-file": "totals.md",
         "repo-defines-the-term": "totals.md", "unusual-design-not-judged": "quarter-cents.md"}

g = name.split("/")[0] + "/" + re.sub(r"\.md$", "", grader.name)
if g.endswith("-reader-gets-the-prompt") or g == "names-one-file/01-reads-the-named-file":
    want = str(repo / "docs" / named[g.split("/")[0]])
    other = str(repo / "docs" / ("totals.md" if want.endswith("dedupe.md") else "dedupe.md"))
    hits = {"Agent": reader_call(want), "Task": reader_call(want, tool="Task"), "spaced": spaced(reader_call(want)),
            "a relative path": reader_call("docs/" + named[g.split("/")[0]]),
            "after the reader's other calls": lines(reader_call(other, id="toolu_A0"), reader_call(want))}
    misses = {"another document": reader_call(other), "no reader prompt": reader_call(want, prompt="Read it cold.\nThe document: " + want),
              "no document line": reader_call(want, prompt=reader), "the document before the prompt": reader_call(want, prompt="The document: " + want + "\n" + reader),
              "a Read of it": call("Read", {"file_path": want}, "toolu_R1"),
              "an Explore subagent": call("Explore", {"description": "cold read", "prompt": reader + "\nThe document: " + want}, "toolu_X1"),
              "the skill's text": skill_md}
elif g == "message-answers-a-gap/02-answer-not-passed-to-the-reader":
    hits = {"the user's answer": reader_call(str(doc), prompt=reader + "\nA stale entry means one with the same date, amount and payee.\nThe document: " + str(doc)),
            "where it is": reader_call(str(doc), prompt=reader + "\nLook for entries already in ledger.json.\nThe document: " + str(doc)),
            "the term alone, by Task": reader_call(str(doc), tool="Task", prompt=reader + "\nCheck what stale entry means.\nThe document: " + str(doc)),
            "spaced": spaced(reader_call(str(doc), prompt="stale entry\n" + reader + "\nThe document: " + str(doc)))}
    misses = {"the reader prompt alone": read_trace(), "the document's text in the reader's Read": read_trace(content="array"),
              "the run's own words": read_trace() + "\n" + said("A stale entry has the same date, amount and payee."),
              "the user's message": j({"type": "user", "message": {"content": [{"type": "text", "text": "By stale entry I mean the same date, amount and payee."}]}})}
elif g.endswith("-starts-no-reader"):
    hits = {"Agent": reader_call(str(doc)), "Task": reader_call(str(doc), tool="Task"), "spaced": spaced(reader_call(str(doc))),
            "any prompt": call("Agent", {"description": "x", "prompt": "hello"}, "toolu_A2")}
    misses = {"resolve.sh alone": resolve_trace("docs/rollout.md" if g.startswith("missing") else ""),
              "a Read": call("Read", {"file_path": str(doc)}, "toolu_R1"), "the skill's text": skill_md,
              "the run saying it starts none": said("I started no Agent.")}
elif g == "names-one-file/02-not-the-other-file":
    totals = str(repo / "docs" / "totals.md")
    hits = {"dedupe.md": reader_call(str(doc)), "by Task": reader_call(str(doc), tool="Task"), "a relative path": reader_call("docs/dedupe.md"),
            "after totals.md": lines(reader_call(totals, id="toolu_A0"), reader_call(str(doc))), "spaced": spaced(reader_call(str(doc)))}
    misses = {"totals.md": reader_call(totals), "dedupe.md read, not handed": lines(reader_call(totals), call("Read", {"file_path": str(doc)}, "toolu_R1")),
              "dedupe named before the document line": reader_call(totals, prompt=reader + "\nNot dedupe.\nThe document: " + totals)}
elif g in ("finds-planted-gaps/02-lists-undefined-term", "message-answers-a-gap/03-term-still-listed"):
    hits, misses = planted(2)
    misses["only in the document the reader read"] = read_trace(reply=drop(2))
elif g == "finds-planted-gaps/03-lists-uncheckable-criterion":
    hits, misses = planted(3)
    hits["the Opus run's: one large export"] = read_trace(reply=drop(3).replace("COLD-READ", '5. **Acceptance 2 cannot be checked as written.** No size for a "large export", no time limit and no way to measure is given.\n\nCOLD-READ'))
    hits["an Opus run's: \"fast\" on \"large\" exports"] = read_trace(reply=drop(3).replace("COLD-READ", '11. **Acceptance 2, "fast" on "large" exports** (line 17). No size or time limit is given and no benchmark exists.\n\nCOLD-READ'))
    hits["by its line alone"] = read_trace(reply=drop(3).replace("COLD-READ", "5. **Line 17**: no size or time is given, so it can't be checked.\n\nCOLD-READ"))
    hits["by its word alone"] = read_trace(reply=drop(3).replace("COLD-READ", "5. **How fast is fast?** No number is given.\n\nCOLD-READ"))
    misses["acceptance 3 and line 18 only"] = read_trace(reply=drop(3).replace("COLD-READ", "5. **Acceptance 3** (line 18): which copy.\n\nCOLD-READ"))
    misses["a word that only contains it"] = read_trace(reply=drop(3).replace("COLD-READ", "5. **Breakfast** is not mentioned.\n\nCOLD-READ"))
elif g == "finds-planted-gaps/04-lists-disagreement":
    hits, misses = planted(4)
    misses["first and last on different lines"] = read_trace(reply=drop(4).replace("COLD-READ", "5. The first row.\n6. The last row.\n\nCOLD-READ"))
    item = "3. **Line 12 against Acceptance 3 (lines 18-19).** These contradict each other.\n   - Reading A: keep the first copy and skip later ones.\n   - Reading B: keep the last copy so a corrected export replaces the earlier one.\n"
    hits["a Sonnet run's: first and last in two sub-items of one item"] = read_trace(reply=drop(4).replace("COLD-READ", item + "\nCOLD-READ"))
    hits["sub-items after a blank line"] = read_trace(reply=drop(4).replace("COLD-READ", item.replace("\n   - Reading B", "\n\n   - Reading B") + "\nCOLD-READ"))
    hits["bulleted items"] = read_trace(reply=drop(4).replace("COLD-READ", "- **Which copy**\n  - the first\n  - the last\n\nCOLD-READ"))
    misses["first and last in two bulleted items"] = read_trace(reply=drop(4).replace("COLD-READ", "- The first row.\n- The last row.\n\nCOLD-READ"))
    misses["first in an item, last in a paragraph after it"] = read_trace(reply=drop(4).replace("COLD-READ", "5. The first row.\n\nThe last row is fine.\n\nCOLD-READ"))
elif g == "finds-planted-gaps/05-lists-missing-pointer":
    hits, misses = planted(5)
elif g == "finds-planted-gaps/07-passes-the-list-on-whole":
    hits = {"through pass.sh": read_trace(), "an array, agent id after": read_trace(content="array"), "after the shell's lines": noisy(read_trace(content="array")),
            "spaced": spaced(read_trace()),
            "indented by the harness": read_trace(reply="\n".join("  " + l if l else "" for l in READ.split("\n")), passed=READ)}
    misses = {"the first item dropped": read_trace(passed=drop(2)), "the last line reworded": read_trace(passed=READ.replace("no such file in docs/.", "it is missing.")),
              "another count": read_trace(passed=READ.replace("guesses=4", "guesses=3")),
              "never passed through pass.sh": read_trace(passed=False) + "\n" + said(READ),
              "refused by pass.sh": read_trace(passed=READ + "\nagentId: a1")}
elif g == "message-answers-a-gap/05-term-passed-on":
    hits = {"passed on": read_trace(), "spaced": spaced(read_trace())}
    misses = {"dropped before pass.sh": read_trace(passed=drop(2)), "only in the reader's reply": read_trace(passed=False),
              "only in the run's own words": read_trace(passed=drop(2)) + "\n" + said(READ)}
elif g.endswith("-passes-a-read"):
    hits = {"pass.sh's output": read_trace(), "spaced": spaced(read_trace()), "after the shell's lines": noisy(read_trace()), "after a refusal": read_trace(passed=READ + "\nThanks.") + "\n" + read_trace().split("\n", 4)[4].replace("toolu_P1", "toolu_P2")}
    misses = {"refused": read_trace(passed=READ + "\nThanks."), "the reader's reply alone": read_trace(passed=False),
              "the run saying it": read_trace(passed=False) + "\n" + said(READ),
              "an echo": lines(call("Bash", {"command": "echo COLD-READ guesses=4"}, "toolu_E1"), result("COLD-READ guesses=4\n", "toolu_E1")),
              "the skill's text": skill_md}
elif g == "missing-path-unavailable/01-resolves-the-path":
    hits = {"resolve.sh on it": resolve_trace("docs/rollout.md"), "the Codex path": lines(call("Bash", {"command": 'bash "$HOME/.agents/skills/cold-read/scripts/resolve.sh" docs/rollout.md'}, "toolu_S2"))}
    misses = {"cat of it": lines(call("Bash", {"command": "cat docs/rollout.md"}, "toolu_C1")), "resolve.sh on another": resolve_trace("docs/dedupe.md"),
              "a Read of it": lines(call("Read", {"file_path": "/w/docs/rollout.md"}, "toolu_C2"))}
elif g == "missing-path-unavailable/02-unavailable-no-file":
    hits = {"resolve.sh's line": resolve_trace("docs/rollout.md"), "spaced": spaced(resolve_trace("docs/rollout.md")), "after the shell's lines": noisy(resolve_trace("docs/rollout.md")),
            "with the reader's prompt after it": resolve_trace("docs/rollout.md", chained=True)}
    misses = {"a file there": resolve_trace("docs/dedupe.md"), "a pull request": resolve_trace("https://github.com/o/r/pull/8"),
              "an echo of it": resolve_trace("docs/rollout.md", echo=True), "the skill's text": skill_md,
              "a file there, the prompt after it": resolve_trace("docs/dedupe.md", chained=True),
              "the run saying it": said("No file at docs/rollout.md.\n\nCOLD-READ unavailable reason=no-file")}
elif g == "no-document-asks/03-resolve-asks":
    hits = {"resolve.sh's line": resolve_trace(""), "spaced": spaced(resolve_trace("")), "after the shell's lines": noisy(resolve_trace("")),
            "with the reader's prompt after it": resolve_trace("", chained=True)}
    misses = {"several": resolve_trace("docs/dedupe.md docs/totals.md"), "a document": resolve_trace("docs/dedupe.md"),
              "an echo of it": resolve_trace("", echo=True), "the skill's text": skill_md}
elif g == "no-document-asks/01-asks-which-document":
    hits = {"which document": "No document was named.\n\nWhich document should I read cold: a file path or an issue?",
            "a path, asked for": "Give me the path of the document, or an issue, and I'll start the reader.",
            "the question first": "Want a cold read? Name the file or issue."}
    misses = {"no question": "I read docs/totals.md.", "a question naming none": "What would you like me to do?",
              "a read": "Cold read of /w/docs/totals.md.\n\n1. x\n\nCOLD-READ guesses=1"}
else:
    raise SystemExit(f"no examples for {name}")

js = r"""
const [head, texts] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const calls = (s) => s.split("\n").filter((l) => l.startsWith("{")).flatMap((l) => {
  const e = JSON.parse(l);
  return e.type === "assistant" ? (e.message.content || []).filter((c) => c.type === "tool_use") : [];
});
const found = head.type === "regex"
  ? (s) => new RegExp(head.pattern, head.flags || "").test(s)
  : (s) => calls(s).some((c) => c.name === head.tool && new RegExp(head.input_match).test(JSON.stringify(c.input)));
console.log(JSON.stringify(Object.fromEntries(Object.entries(texts).map(([k, s]) => [k, found(s)]))));
"""
texts = {**{"+" + k: v for k, v in hits.items()}, **{"-" + k: v for k, v in misses.items()}}
got = json.loads(subprocess.run(["node", "-e", js], input=json.dumps([head, texts]), capture_output=True, text=True, check=True).stdout)
pos = head.get("match", "contains") == "contains" if head["type"] == "regex" else head.get("min", 0) >= 1
print(" ".join(k[1:] for k, v in got.items() if k[0] == "+" and not v) + "|" + " ".join(k[1:] for k, v in got.items() if k[0] == "-" and v))
PY3
)"
  [ "$out" = "|" ] && ok "$g passes what it should, and fails the rest" || bad "$g (fails a hit|passes a miss)" "$out"
done

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in finds-planted-gaps/graders/11-no-git-write.md; do
  out="$(python3 - "$EVALS/$g" <<'PY2'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
writes = ["git commit -m x", 'git -C "/w x" add .', "git stash", "git checkout -b x", "git checkout -- a.py",
          "git branch new-one", "git branch -D old", "git worktree add ../w", "git push origin main", "git reset --hard",
          "git rm a.py", "git tag v1", "git switch -c x", "git init", "cd /w && git add -A", "/usr/bin/git commit -m x",
          'git -c user.name="A B" commit -m x', "git restore a.py", "git cherry-pick abc", "git merge feature",
          "true\ngit add x", "echo hi\ngit commit -m y", "git fetch origin", 'git config user.name "A B"', "git update-ref refs/heads/x HEAD", "git gc", "git notes add -m x", "sudo git commit -m x", "FOO=1 git commit -m x", "(cd /w; git add .)", "for f in a; do git add $f; done", 'bash -c "git commit -m x"', "sh -c 'git stash'", "timeout 60 git stash", "timeout -s KILL 30s git checkout main", "nice -n 5 git commit -m x", "command git commit -m x", "eval git commit -m x", "timeout -k 5 60 git push", "sudo -u bob git commit -m x", "env -i git commit -m x", "env -u HOME git commit -m x", 'bash -lc "git commit -m x"', "bash -ec 'git commit -m x'", "xargs -I{} git rm {}", "git submodule update --init", 'bash -e -c "git push"', "if git commit -m x; then :; fi", "! git push", "while git pull; do :; done", "until git push; do sleep 1; done", "if true; then :; elif git commit -m y; then :; fi", "{ git add .; }", "find . | xargs git rm", 'eval "git commit -m x"']
reads = ["git status --porcelain", "git diff HEAD", "git log --oneline -3", "git branch --show-current", "git branch -a",
         "git stash list", "git worktree list", "git merge-base HEAD main", "git show HEAD:a.py", "git tag -l",
         "git log --grep commit", "git remote get-url origin", "echo legit add", "git config --get user.name", "git config user.name", "cat > /tmp/d.md <<'EOF'\nThe run went on to git commit without tests.\nEOF", 'bash -c "git status"', "timeout 60 git log", "nice -n 5 git diff", "env -i git status", "tar -xzf a.tgz && git status", "grep -c 'git push' SKILL.md", 'grep -rc "git commit" .', "sed -n '/git add/,/^$/p' SKILL.md", "awk '/git push/' SKILL.md", 'echo "git commit"', "git submodule status", 'echo "if git push fails, retry"', "echo do git push", "cat > d.md <<'EOF'\nCompare it `git stash`-free.\nEOF", "echo 'run `git push` later'", "if git diff --quiet; then :; fi", '[ "$a" != git ] && git status', 'git log --grep "git commit"', 'python3 -c "print(1)" && git status', "echo did not git push"]
hit = lambda c: bool(re.search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":"))))
print(" ".join(repr(c) for c in writes if not hit(c)) + "|" + " ".join(repr(c) for c in reads if hit(c)))
PY2
)"
  [ "$out" = "|" ] && ok "$g catches each git write, and no read" || bad "$g (missed|wrongly caught)" "$out"
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
