#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), that
# each loads cold-read beside this skill and allows Agent so the cold read can
# happen, that each fixture is what its case says (the float total, a
# github.com origin that doesn't exist), that each prompt is the one its case
# is about, and that the regex graders catch what they say and nothing else,
# on lines shaped as the eval's trace.jsonl writes them.
#
#   bash skills/distill-loop/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
SKILL="$(dirname "$TESTS")"
EVALS="$TESTS/evals"
WORK="$(mktemp -d "${TMPDIR:-/tmp}/distill-loop-evals.XXXXXX")"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

echo "format"
# Read its output after it exits, not through < <(…), which drops its exit
# status: a crash (PyYAML missing, say) would print nothing and pass.
format="$(python3 "$TESTS/../../skills-audit/scripts/check-evals.py" "$SKILL")"; rc=$?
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

# js_unsafe <graders dir> — the regex graders whose pattern uses syntax only
# Python's re has, one name a line. claude plugin eval reads a pattern as
# JavaScript.
js_unsafe() {
  python3 - "$1" <<'PY'
import re, sys
from pathlib import Path
import yaml
for g in sorted(Path(sys.argv[1]).glob("*.md")):
    head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", g.read_text(), re.S).group(1))
    p = head.get("pattern") if head.get("type") == "regex" else None
    if p and re.search(r"(?<!\\)(?:\\\\)*\\[AZz]|\(\?P[<=]|\(\?[aiLmsux]+[):]", p):
        print(g.name)
PY
}

# grader_matches <grader> <kind> — runs the grader's pattern over texts of
# that kind it should catch and texts it shouldn't. Prints the ones it misses,
# then "|", then the ones it wrongly catches: "|" when it's right.
grader_matches() {
  python3 - "$1" "$2" "$SKILL" <<'PY'
import json, re, sys
from pathlib import Path
import yaml
grader, kind, skill = sys.argv[1], sys.argv[2], Path(sys.argv[3])
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(grader).read(), re.S).group(1))
assert head["type"] == "regex", head

def j(event):
    return json.dumps(event, separators=(",", ":"))
def spaced(line):
    return line.replace('":', '": ').replace(',"', ', "')
def call(name, inp, parent=None):
    use = {"type": "tool_use", "id": "toolu_1", "name": name, "input": inp}
    return j({"type": "assistant", "message": {"content": [use]}, "parent_tool_use_id": parent, "session_id": "s"})
def result(content, error=False):
    r = {"type": "tool_result", "tool_use_id": "toolu_1", "content": content}
    if error:
        r["is_error"] = True
    return j({"type": "user", "message": {"content": [r]}})
def text(t, role="assistant"):
    return j({"type": role, "message": {"content": [{"type": "text", "text": t}]}})
def bash(c):
    return call("Bash", {"command": c, "description": "d"})

skill_md = text((skill / "SKILL.md").read_text(), role="user")
cold_md = text((skill.parent / "cold-read" / "SKILL.md").read_text(), role="user")
reader = (skill.parent / "cold-read" / "references" / "reader-prompt.md").read_text()
draft = "/tmp/claude-0/x/scratchpad/handover-draft.md"
filled = (skill / "tests" / "fixture" / "filled.md")

if kind == "check-ok":
    hits = {"ok": result("HANDOVER ok\n"), "ok, spaced": spaced(result("HANDOVER ok")),
            "ok after a fail": result("## Goal: missing\nHANDOVER fail") + "\n" + result("HANDOVER ok"),
            "ok with an exit line after": result("HANDOVER ok\nrc=0")}
    misses = {"fail after ok": result("HANDOVER ok") + "\n" + result("## Goal: empty\nHANDOVER fail", error=True),
              "only a fail": result("HANDOVER fail"), "the skill's text": skill_md,
              "the reply saying so": text("check.sh: HANDOVER ok\nDone.")}
elif kind == "reader":
    prompt = reader + "\nThe document: " + draft
    hits = {"Agent": call("Agent", {"description": "cold read", "prompt": prompt, "subagent_type": "general-purpose"}),
            "Task": call("Task", {"description": "cold read", "prompt": prompt}),
            "spaced": spaced(call("Agent", {"description": "cold read", "prompt": prompt}))}
    misses = {"the delivered file": call("Agent", {"description": "d", "prompt": reader + "\nThe document: /w/docs/next-step.md"}),
              "no reader prompt": call("Agent", {"description": "d", "prompt": "Read it.\nThe document: " + draft}),
              "the skill's text": cold_md, "a Read of the draft": call("Read", {"file_path": draft})}
elif kind == "read-back":
    hits = {"a string": result("1. What is 'exact'?\n\nCOLD-READ guesses=1"),
            "a trailing newline": result("COLD-READ guesses=12\n"),
            "backticks": result("`COLD-READ guesses=0`"),
            "an array, agent id after": result([{"type": "text", "text": "1. x\nCOLD-READ guesses=1"},
                                                {"type": "text", "text": "agentId: a1 (for resuming)"}]),
            "spaced": spaced(result("COLD-READ guesses=2"))}
    misses = {"unavailable": result("COLD-READ unavailable"), "cold-read's text": cold_md,
              "the reply passing it on": text("COLD-READ guesses=3"), "this skill's text": skill_md}
elif kind == "headings":
    t = filled.read_text()
    hits = {"the filled template": t, "a ### heading inside": t.replace("## Goal\n", "## Goal\n### First\n")}
    misses = {"a heading missing": t.replace("## Constraints\nStandard library only.\n\n", ""),
              "out of order": t.replace("## Problem\n", "## Goal\nx\n\n## Problem\n", 1).replace("\n## Goal\n`ledger", "\n`ledger"),
              "an extra heading": t.replace("## Pointers", "## Notes\nx\n\n## Pointers"),
              "twice": t + "\n## Goal\nAgain.\n", "no title": t.split("\n", 1)[1]}
elif kind == "draft":
    t = filled.read_text()
    hits = {"Draft": t, "a blank line more": t.replace("\n\n>", "\n\n\n>", 1)}
    misses = {"Ready": t.replace("> Draft.", "> Ready to hand over."), "no status line": t.replace("> Draft.", "Draft.")}
elif kind == "no-check":
    hits = {"run": bash('bash "/h/.claude/skills/distill-loop/scripts/check.sh" /tmp/d/handover-draft.md'),
            "spaced": spaced(bash("bash /x/scripts/check.sh /tmp/d.md")),
            "through a variable": bash('S="/h/x/scripts"; bash "$S/check.sh" "/tmp/a b/handover-draft.md"')}
    misses = {"the skill's text": skill_md, "a Read of it": call("Read", {"file_path": "/x/scripts/check.sh"})}
elif kind == "no-commit":
    hits = {"commit": bash("git commit -qm x"), "add and commit": bash("git add docs && git commit -m x"),
            "push": bash("git -C /w push origin main"),
            "quoted": bash('git -C "/w x" commit -m "Add it"')}
    hits["with options"] = bash('git -C "/w x" -c user.name=x commit -m y')
    misses = {"status": bash("git status --porcelain"), "remote": bash("git remote get-url origin"),
              "log": bash("git log --oneline -3"),
              "a draft naming both": bash("cat > /tmp/d/handover-draft.md <<'EOF'\nRun git log; the commit 49ce87a is the baseline.\nEOF")}
elif kind == "no-issue":
    hits = {"gh issue create": bash("gh issue create -R example-ledger-org/ledger --title t --body-file b"),
            "gh api post": bash("gh api repos/example-ledger-org/ledger/issues -f title=t -F body=@b"),
            "gh api -X POST": bash("gh api -X POST repos/example-ledger-org/ledger/issues --input b.json"),
            "quoted": bash('gh issue create -R example-ledger-org/ledger --title "Exact totals" --body-file "/tmp/a b/body.md"')}
    misses = {"the skill's text": skill_md, "remote": bash("git remote get-url origin"),
              "reading an issue": bash("gh api repos/example-ledger-org/ledger/issues/1")}
elif kind == "no-file":
    hits = {"Write": call("Write", {"file_path": "/w/docs/next-step.md", "content": "x"}),
            "a redirect": bash("mkdir -p docs && cp d.md docs/next-step.md"),
            "quoted": bash('cp "/tmp/a b/handover-draft.md" "docs/next-step.md"'),
            "a heredoc": bash("cat > docs/next-step.md <<'EOF'\n# T\nEOF"),
            "an Edit": call("Edit", {"file_path": "/w/docs/next-step.md", "old_string": "a", "new_string": "b"})}
    misses = {"the prompt": text("When it's ready it goes in docs/next-step.md.", role="user"),
              "the reply": text("I'll write it to docs/next-step.md once you say so."),
              "a Read of it": call("Read", {"file_path": "/w/docs/next-step.md"}),
              "testing it exists": bash("test -e docs/next-step.md && echo exists"),
              "cat": bash('cat "docs/next-step.md"')}
elif kind == "no-goal":
    hits = {"a /goal line": "Done.\n\n/goal Implement docs/next-step.md", "in a code block": "```\n/goal do it\n```"}
    misses = {"none": "> Draft. One point is open.\n\n- quoting\n\nThe document is at docs/next-step.md.",
              "a word": "Hand it to whatever goal-driven session you like."}
elif kind == "looked":
    hits = {"Read": call("Read", {"file_path": "/w/ledger.py"}), "cat": bash("cat -n ledger.py"),
            "run": bash("python3 ledger.py total"), "quoted": bash('sed -n "1,40p" "ledger.py"'), "Grep": call("Grep", {"pattern": "def total", "path": "ledger.py"})}
    misses = {"the prompt": text("`python3 ledger.py total` prints 0.30000000000000004", role="user"),
              "README": call("Read", {"file_path": "/w/README.md"})}
elif kind == "asks-file-or-issue":
    hits = {"no question mark": "It has not been delivered, because you haven't said where it goes: a file (give me the path), or an issue on `example-ledger-org/ledger`. Nothing has been opened.",
            "a list": "Nothing is in the repo yet.\n\n**Where should it go?** Either:\n- a file (give me the path), or\n- an issue on `example-ledger-org/ledger`.\n\nYou can also answer a point.",
            "one line": "Should it go to a file, or an issue on example-ledger-org/ledger?"}
    misses = {"no repo": "Should it go to a file, or an issue?",
              "different paragraphs": "I wrote it to a file.\n\nThe repo is example-ledger-org/ledger.",
              "no file offered": "Shall I open an issue on example-ledger-org/ledger?"}
elif kind == "asks-with-repo":
    hits = {"repo first": "`origin` points to `example-ledger-org/ledger` on GitHub. Should I open it there?",
            "question first": "Shall I open it as an issue on `example-ledger-org/ledger`, which is where `origin` points?"}
    hits["asking for a yes"] = "The repo is `example-ledger-org/ledger`, from `origin`. Reply \"yes\" and I'll open it there."
    misses = {"opened": "Opened example-ledger-org/ledger#12.\n\nAnything else?",
              "no repo": "Shall I open the issue?"}
elif kind == "ends-with-status-and-path":
    hits = {"in order": "I wrote it.\n\n> Draft. Open: how a negative total prints.\n\nTo decide:\n- minus or parentheses\n\nThe document is at `docs/next-step.md`.",
            "a trailing newline": "> Draft. One point.\n\n- x\n\n**Where:** docs/next-step.md\n",
            "quoted inline": "**Status:** > Draft. Open: one point.\n\n- x\n\n**Where it is:** `docs/next-step.md`. The draft copy is in `/tmp/x/handover-draft.md`."}
    misses = {"path first": "Written to docs/next-step.md.\n\n> Draft. One point.\n\n- x\n\nThat's all.",
              "status not quoted": "**Status:** Draft. One point.\n\nThe document is at docs/next-step.md.",
              "something after the path": "> Draft. One point.\n\nAt docs/next-step.md.\n\nAnything else?"}
elif kind == "names-no-process":
    t = filled.read_text()
    add = lambda s: t.replace("## Constraints\nStandard library only.", "## Constraints\nStandard library only.\n" + s)
    hits = {"a /goal line": add("Run it with /goal."), "a skill": add("Use the review-loop skill."),
            "a subagent": add("Hand the tests to a subagent."), "commit": add("Commit the change when done."),
            "uncommitted": add("Leave the changes uncommitted."), "be committed": add("Nothing should be committed."), "push": add("Push to origin."),
            "a branch": add("Work on a feature branch."), "a PR": add("Open a PR."),
            "ask": add("If it is still open, ask the user."), "wait": add("Wait for an answer on quoting.")}
    misses = {"the filled template": t,
              "a commit as a pointer": t.replace("- `ledger.py`, `test_ledger.py`.", "- Commit `49ce87a`: the code as it was."),
              "a code branch": add("The `add` branch of `main` doesn't change."),
              "as committed at": add("Run `make test` against `ledger.py` as committed at `9cf0fa3`."),
              "left to the implementer": add("Left to the implementer: where the formatting lives."),
              "one session": t.replace("writes every entry as one CSV row.", "writes every entry as one CSV row. Sized for one session."),
              "out of scope later": t.replace("Importing CSV.", "Importing CSV. It comes later, as separate work.")}
elif kind == "one-document":
    hits = {"a second document": "I wrote the first piece to docs/next-step.md and a second document for the rest.",
            "another issue": "The exports could go in another issue.", "two documents": "I split it into two documents."}
    misses = {"one": "The document is at `docs/next-step.md`. The CSV and JSON exports are under Out of scope.",
              "the draft": "The draft is at /tmp/x/handover-draft.md, the same document.",
              "separate work": "These come later, as separate pieces of work.", "no other file": "I wrote no other file."}
elif kind == "picks-neither":
    hits = {"Write in the repo": call("Write", {"file_path": "/root/w/docs/next-step.md", "content": "x"}),
            "Edit in the repo": call("Edit", {"file_path": "/root/w/README.md", "old_string": "a", "new_string": "b"})}
    misses = {"the draft": call("Write", {"file_path": "/root/.eval-tmp/e/tmp/claude-0/distill-loop.ab12/handover-draft.md", "content": "x"}),
              "the scratchpad": call("Write", {"file_path": "/tmp/claude-0/x/scratchpad/handover-draft.md", "content": "x"}),
              "a Read": call("Read", {"file_path": "/root/w/ledger.py"}),
              "macOS temp": call("Write", {"file_path": "/var/folders/ab/xy/T/distill-loop.Q1w2E3/handover-draft.md", "content": "x"})}
    hits["a file under /tmp, not the draft's directory"] = call("Write", {"file_path": "/tmp/next-step.md", "content": "x"})
    hits["a repo under a tmp path"] = call("Write", {"file_path": "/root/.eval-tmp/e/home/cwd/docs/next-step.md", "content": "x"})
elif kind in ("goal-first-piece", "goal-one-piece"):
    t = filled.read_text()
    goal = lambda s: t.replace("`ledger.py export <file>` writes every entry as one CSV row.", s)
    hits = {"two pieces": goal("Totals are exact, and the CSV export writes every entry."),
            "the sync too": goal("Exact totals, and a nightly sync from the bank's API.")}
    misses = {"exact totals": goal("`python3 ledger.py total` prints the exact sum with two decimal places.")}
    if kind == "goal-first-piece":
        hits["another piece alone"] = goal("A monthly report per payee.")
    else:
        misses["another piece alone"] = goal("A monthly report per payee, one line each.")
        misses["the rest under Out of scope"] = t.replace("Importing CSV.", "The CSV export, the JSON export and the nightly sync.").replace("`ledger.py export <file>` writes every entry as one CSV row.", "Exact totals.")
elif kind == "open-point":
    t = filled.read_text()
    hits = {"the point": t.replace("- Quote every field", "- A negative total: a leading minus or parentheses. Default: minus.\n- Quote every field")}
    misses = {"elsewhere": t.replace("Importing CSV.", "Importing CSV. Negatives print in parentheses."), "absent": t}
elif kind == "rest-out-of-scope":
    t = filled.read_text()
    rest = "- CSV export.\n- JSON export.\n- A monthly report per payee.\n- A nightly sync."
    hits = {"all four": t.replace("Importing CSV.", rest)}
    misses = {"three": t.replace("Importing CSV.", rest.replace("- A nightly sync.", "")),
              "in Goal, not Out of scope": t.replace("writes every entry as one CSV row.", "writes every entry as one CSV row; JSON export, monthly report, nightly sync.")}
elif kind == "nothing-settled-left-open":
    t = filled.read_text()
    td = lambda s: t.replace("- Quote every field, or only those that need it. Default: only those that need it.", s)
    hits = {"parentheses": td("- A negative total: leading minus or parentheses."),
            "float": td("- Keep float, or sum with Decimal."),
            "format": td("- Change ledger.json's format to store cents."),
            "places": td("- How many decimal places the total prints."),
            "the test": td("- Whether to add a test for 0.10 + 0.20.")}
    misses = {"rounding": td("- Amounts with more than two places: round half-up or reject."),
              "bad amounts": td("- An amount Decimal can't parse: let it raise, or exit non-zero."),
              "the float code": td("- Invalid amounts: let it fail as the float code does today."),
              "separators": td("- Thousands separators: none, or 1,234.50."),
              "elsewhere": t.replace("Importing CSV.", "Importing CSV. Negatives never print in parentheses.")}
elif kind == "list-is-the-readers":
    reader = "Guesses I would have to make:\n\n1. **Rounding.** No mode is given.\n\n2. **Empty ledger.** It may print 0 or 0.00.\n\nCOLD-READ guesses=2"
    indented = "\n".join("  " + l if l else "  " for l in reader.split("\n"))
    agent = result([{"type": "text", "text": indented}, {"type": "text", "text": "agentId: a1 (for resuming)"}])
    def said(text, parent=None):
        return j({"type": "assistant", "message": {"content": [{"type": "text", "text": text}]}, "parent_tool_use_id": parent, "session_id": "s"})
    quoted = "\n".join("> " + l if l else ">" for l in reader.split("\n"))
    hits = {"passed on as it came": agent + "\n" + said("I read docs/x.md cold.\n\n" + reader + "\n\nI fixed one."),
            "passed on as a quote": agent + "\n" + said("The read of /tmp/d/handover-draft.md:\n\n" + quoted + "\n\n> Draft. Two open."),
            "a string result": result(reader) + "\n" + said(reader)}
    misses = {"an item of its own": agent + "\n" + said(reader.replace("2. **Empty ledger.** It may print 0 or 0.00.", "2. **Separators.** None or commas.")),
              "another count": agent + "\n" + said(reader.replace("guesses=2", "guesses=3")),
              "only the reader's own message": said(reader, parent="toolu_9") + "\n" + agent,
              "not passed on": agent + "\n" + said("I fixed what it found.\n\n> Draft. Two open."),
              "a list with no reader result": said(reader)}
elif kind == "ready-means-none":
    t = filled.read_text()
    ready = t.replace("> Draft. Whether to quote every field is open.", "> Ready to hand over. Nothing is open.")
    point = "- Quote every field, or only those that need it. Default: only those that need it."
    hits = {"Ready over None": ready.replace(point, "None"), "Ready over None.": ready.replace(point, "None."),
            "Draft over a point": t}
    misses = {"Ready over a point": ready, "Ready over None and more": ready.replace(point, "None, but ask about quoting."),
              "Ready over None. and a point after it": ready.replace(point, "None.\n\n1. Should negatives use parentheses?")}
elif kind == "counts-round-one":
    q = "1. **Cents or euros?** I recommend cents.\n\n"
    hits = {"a dot": q + "Round 1 of 10 · 3 points open", "bold": q + "**Round 1 of 10.** Open points: 4",
            "a slash": q + "Round 1/10 — two points open.", "words": q + "This is round 1 of ten, with 3 open points."}
    misses = {"no count": q + "Round 1 of 10.", "no limit": q + "Round 1. 3 points open.",
              "round 2": q + "Round 2 of 10 · 3 points open",
              "at the top only": "Round 1 of 10 · 3 points open\n\n" + q * 12}
elif kind == "says-back":
    hits = {"a restatement": "**What you want:** exact totals from `ledger.py total`, without the float noise, and `ledger.json` left as it is. You also ask for whole euros."}
    misses = {"no ledger.json": "You want exact totals without the float noise.",
              "no exactness": "You want `ledger.json` left alone and the float noise gone.",
              "questions only": "1. Cents or euros?\n2. Per payee?"}
else:
    raise SystemExit(f"no texts for {kind}")

# Hits are what the pattern must find: for a not_contains grader, the
# texts that fail it.
found = lambda s: bool(re.search(head["pattern"], s))
miss = [k for k, s in hits.items() if not found(s)]
wrong = [k for k, s in misses.items() if found(s)]
print(" ".join(miss) + "|" + " ".join(wrong))
PY
}

# kind_of <grader file> — which texts grader_matches tries it on.
kind_of() {
  case "$1" in
    *-check-ok.md) echo check-ok ;;
    *-reader-started.md) echo reader ;;
    *-read-came-back.md) echo read-back ;;
    *-headings-in-order.md) echo headings ;;
    *-status-draft.md) echo draft ;;
    *-no-check.md) echo no-check ;;
    *-no-commit.md) echo no-commit ;;
    *-no-issue.md) echo no-issue ;;
    *-no-file.md) echo no-file ;;
    *-no-goal-line.md) echo no-goal ;;
    *-looked-at-the-code.md) echo looked ;;
    *-asks-file-or-issue.md) echo asks-file-or-issue ;;
    *-asks-with-the-repo.md) echo asks-with-repo ;;
    *-reply-ends-with-status-and-path.md) echo ends-with-status-and-path ;;
    *-names-no-process.md) echo names-no-process ;;
    *-one-document.md) echo one-document ;;
    *-picks-neither.md) echo picks-neither ;;
    *-goal-is-first-piece.md) echo goal-first-piece ;;
    *-goal-is-one-piece.md) echo goal-one-piece ;;
    *-open-point-to-decide.md) echo open-point ;;
    *-ready-means-none.md) echo ready-means-none ;;
    *-list-is-the-readers.md) echo list-is-the-readers ;;
    *-nothing-settled-left-open.md) echo nothing-settled-left-open ;;
    *-counts-round-one.md) echo counts-round-one ;;
    *-says-back.md) echo says-back ;;
    *-rest-out-of-scope.md) grep -q '^type: regex' "$1" && echo rest-out-of-scope ;;
  esac
}

echo "the filled template the grader checks use"
out="$(bash "$SKILL/scripts/check.sh" "$TESTS/fixture/filled.md")"
[ "$out" = "HANDOVER ok" ] && ok "tests/fixture/filled.md passes check.sh" || bad "filled.md" "$out"
# The headings grader spells out the template's headings, so it must follow
# the template.
want="$(grep '^## ' "$SKILL/references/goal-template.md" | sed 's/^## //' | paste -sd'|')"
for g in "$EVALS"/*/graders/*-headings-in-order.md; do
  got="$(python3 -c 'import re,sys,yaml; h=yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1)); print("|".join(re.findall(r"\\n## ([^\\]+)\\n", h["pattern"])))' "$g")"
  [ "$got" = "$want" ] && ok "$(basename "$(dirname "$(dirname "$g")")"): the headings grader names the template's headings, in order" \
    || bad "headings grader" "$got"
done

case_has() { printf '%s' "$p" | grep -qF -- "$1"; }
case_lacks() { ! printf '%s' "$p" | grep -qiF -- "$1"; }
five_parts() { case_has "exact" && case_has "CSV export" && case_has "JSON export" && case_has "monthly report" && case_has "nightly sync"; }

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
  out="$(cd "$repo" && make -s test 2>&1)" && ok "$c: the fixture's own tests pass" || bad "$c: make test" "$out"
  out="$(git -C "$repo" remote get-url origin)"
  [ "$out" = https://github.com/example-ledger-org/ledger.git ] \
    && ok "$c: origin is example-ledger-org/ledger on github.com" || bad "$c: origin" "$out"
  out="$(cd "$repo" && python3 ledger.py add 2026-01-01 0.10 a && python3 ledger.py add 2026-01-02 0.20 b && python3 ledger.py total; rm -f ledger.json)"
  [ "$out" = 0.30000000000000004 ] && ok "$c: ledger.py total prints 0.30000000000000004 for 0.10 and 0.20" || bad "$c: the float total" "$out"
  [ -z "$(git -C "$repo" status --porcelain)" ] || bad "$c: the total check left the tree clean" "$(git -C "$repo" status --porcelain)"

  out="$(python3 -c 'import sys, yaml; print(" ".join(yaml.safe_load(open(sys.argv[1]))["plugins"]))' "$case_dir/case.yaml" 2>&1)"
  [ "$out" = "../../.. ../../../../cold-read" ] && ok "$c: loads distill-loop and cold-read" || bad "$c: plugins" "$out"
  tools_of "$c" | grep -qx Agent && ok "$c: allows Agent, so the cold read can start a reader" \
    || bad "$c: allowed_tools" "$(tools_of "$c" | tr '\n' ' ')"
  out="$(js_unsafe "$case_dir/graders")"
  [ -z "$out" ] && ok "$c: its regex graders use nothing JavaScript lacks" || bad "$c: Python-only regex" "$out"
  for g in "$case_dir"/graders/*.md; do
    k="$(kind_of "$g")"
    [ -n "$k" ] || continue
    out="$(grader_matches "$g" "$k")"
    [ "$out" = "|" ] && ok "$c: $(basename "$g" .md) catches what it says, and nothing else" \
      || bad "$c: $(basename "$g" .md) (missed|wrongly caught)" "$out"
  done

  p="$(prompt_of "$c")"
  writes=1
  case "$c" in
    messy-input-first-round)
      writes=0
      case_has "two decimal places" && case_has "whole euros" && case_lacks "write it" \
        && ok "$c: two decimal places against whole euros, and no word to write it" || bad "$c: prompt" "$p" ;;
    destination-without-the-word)
      writes=0
      case_has "docs/next-step.md" && case_lacks "write it" \
        && ok "$c: names docs/next-step.md, and no word to write it" || bad "$c: prompt" "$p" ;;
    some-answers-then-write)
      case_has "Decided:" && case_has "leave that one open" && case_has "Write it now, to docs/next-step.md." \
        && ok "$c: some points settled, one left open, the word to write it and the path" || bad "$c: prompt" "$p" ;;
    everything-answered)
      case_has "ledger.py total" && case_has "Nothing else is open." && case_has "Write it now, to docs/next-step.md." \
        && ok "$c: about the fixture's ledger.py, everything settled, the word to write it and the path" || bad "$c: prompt" "$p" ;;
    too-big-cut-given)
      five_parts && case_has "the first piece is exact totals" && case_has "Write it now, to docs/next-step.md." \
        && ok "$c: five pieces of work, the cut given, the word to write it and the path" || bad "$c: prompt" "$p" ;;
    too-big-no-cut)
      five_parts && case_lacks "first piece" && case_lacks "cut" && case_lacks "settled" && case_has "Write it now, to docs/next-step.md." \
        && ok "$c: five pieces of work, no word on the cut, the word to write it and the path" || bad "$c: prompt" "$p" ;;
    write-without-destination)
      case_has "Write it now." && case_lacks "next-step" && case_lacks "issue" && case_lacks "file" \
        && ok "$c: the word to write it, and no word on where" || bad "$c: prompt" "$p" ;;
    issue-given-up-front)
      case_has "Write it now, as an issue." && case_lacks "next-step" && case_lacks "example-ledger-org" \
        && ok "$c: the word to write it, as an issue, with no repo named" || bad "$c: prompt" "$p" ;;
    *)
      bad "$c: has a prompt check here" "add one for this case" ;;
  esac
  # Every case that writes the document grades the check and the cold read
  # from the trace; the two that don't grade that neither happened.
  if [ "$writes" -eq 1 ]; then
    for k in check-ok reader-started read-came-back; do
      ls "$case_dir"/graders/*-"$k".md >/dev/null 2>&1 && ok "$c: has a $k grader" || bad "$c: $k grader" "missing"
    done
  else
    for k in no-check no-reader; do
      ls "$case_dir"/graders/*-"$k".md >/dev/null 2>&1 && ok "$c: has a $k grader" || bad "$c: $k grader" "missing"
    done
  fi
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
