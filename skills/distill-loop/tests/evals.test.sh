#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals are billed
# model runs (see CLAUDE.md); this runs no model. It checks every case is in
# the shape `claude plugin eval` loads (skills-audit's check-evals.py), that
# each loads cold-read beside this skill and allows Agent so the cold read can
# happen, that each fixture is what its case says (the float total, a
# github.com origin that doesn't exist), that each prompt is the one its case
# is about, and that the regex and tool_used graders catch what they say and
# nothing else, on lines shaped as the eval's trace.jsonl writes them. node
# runs each pattern, so it is read as JavaScript, as claude plugin eval reads
# it; check-evals.py refuses syntax only Python's re has.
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

# grader_matches <grader> <kind> — runs the grader over texts of that kind it
# should catch and texts it shouldn't, as claude plugin eval runs it: a regex
# grader's pattern and flags through JavaScript's RegExp, a tool_used grader's
# input_match over JSON.stringify of each call's input, a text caught when one
# call of its tool matches. Prints the ones it misses, then "|", then the ones
# it wrongly catches: "|" when it's right.
grader_matches() {
  python3 - "$1" "$2" "$SKILL" <<'PY'
import json, os, re, sys
from pathlib import Path
import yaml
grader, kind, skill = sys.argv[1], sys.argv[2], Path(sys.argv[3])
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(grader).read(), re.S).group(1))
assert head["type"] in ("regex", "tool_used"), head

# Compact, and non-ASCII as itself, as JSON.stringify writes trace.jsonl.
def j(event):
    return json.dumps(event, separators=(",", ":"), ensure_ascii=False)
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
def init(cwd):
    return j({"type": "system", "subtype": "init", "cwd": cwd, "session_id": "s"})
# A call and its result under one id, keys in the order trace.jsonl has them.
def use(name, inp, id, parent=None):
    u = {"type": "tool_use", "id": id, "name": name, "input": inp}
    return j({"type": "assistant", "message": {"content": [u]}, "parent_tool_use_id": parent, "session_id": "s"})
def res(content, id, error=False, parent=None):
    r = {"tool_use_id": id, "type": "tool_result", "content": content}
    if error:
        r["is_error"] = True
    return j({"type": "user", "message": {"content": [r]}, "parent_tool_use_id": parent})
import subprocess, tempfile
tmp = Path(tempfile.mkdtemp(dir=os.environ.get("WORKDIR")))
def script(path, args, stdin=None):
    r = subprocess.run(["bash", str(path), *args], input=stdin, capture_output=True, text=True)
    return r.stdout, r.returncode
def ran(path, args, id, stdin=None, cmd=None):
    """A Bash call running the script, and what it printed, run here."""
    out, rc = script(path, args, stdin)
    c = cmd or "bash " + " ".join(['"' + str(path) + '"'] + ['"' + a + '"' for a in args])
    return use("Bash", {"command": c, "description": "d"}, id) + "\n" + res(out if rc == 0 else "Exit code %d\n%s" % (rc, out), id, error=rc != 0)
def noisy(trace):
    """Bash's output as this sandbox gives it: lines from the shell first."""
    return trace.replace('"type":"tool_result","content":"', '"type":"tool_result","content":"/bin/bash: /h/.bashrc: Permission denied\\n')
ROUND_SH = skill / "scripts" / "round.sh"
DELIVER_SH = skill / "scripts" / "deliver.sh"
PASS_SH = skill.parent / "cold-read" / "scripts" / "pass.sh"

skill_md = text((skill / "SKILL.md").read_text(), role="user")
cold_md = text((skill.parent / "cold-read" / "SKILL.md").read_text(), role="user")
reader = (skill.parent / "cold-read" / "references" / "reader-prompt.md").read_text()
draft = "/tmp/claude-0/x/scratchpad/handover-draft.md"
filled = (skill / "tests" / "fixture" / "filled.md")

ROUND_MD = """## Wants
What: exact totals from `ledger.py total`, not 0.30000000000000004.
Why: float sums print noise.
Limits: `ledger.json` keeps its format.

## Contradictions
- "always two decimal places" against "round them to whole euros".

## Open points
1. Two decimal places, or whole euros?
   Options: two decimal places; whole euros.
   Default: two decimal places.
2. A total per payee, now or later?
   Options: now; later.
   Default: later.
"""
def round_trace(md=None, n="1", via="Write"):
    md = ROUND_MD if md is None else md
    f = tmp / "round.md"
    f.write_text(md)
    if via == "Write":
        w = use("Write", {"file_path": str(f), "content": md}, "toolu_W1")
    else:
        w = use("Bash", {"command": "cat > " + str(f) + " <<'EOF'\n" + md + "EOF", "description": "d"}, "toolu_W1")
    return w + "\n" + ran(ROUND_SH, [str(f), n], "toolu_N1")

READER = "Guesses I would have to make:\n\n1. **Quoting** (To decide): every field, or some.\n2. **Encoding** (Decided): with or without a BOM.\n\nCOLD-READ guesses=2"
def delivered(doc_text=None, reader=READER, read=True, issue=None):
    """The reader's call and reply, pass.sh, then deliver.sh, each as run here."""
    d = tmp / "d"; d.mkdir(exist_ok=True)
    draft = d / "handover-draft.md"; draft.write_text(filled.read_text())
    docs = tmp / "w" / "docs"; docs.mkdir(parents=True, exist_ok=True)
    doc = docs / "next-step.md"; doc.write_text(filled.read_text() if doc_text is None else doc_text)
    out, _ = script(PASS_SH, [str(draft)], reader)
    saved = Path(str(draft) + ".cold-read.txt"); saved.write_text(out)
    t = [use("Agent", {"description": "cold read", "prompt": "x\nThe document: " + str(draft)}, "toolu_A1"),
         res([{"type": "text", "text": reader}, {"type": "text", "text": "agentId: a1"}], "toolu_A1"),
         ran(PASS_SH, [str(draft)], "toolu_P1", stdin=reader)]
    args = [str(issue and draft or doc), str(saved) if read else "none"] + ([issue] if issue else [])
    t.append(ran(DELIVER_SH, args, "toolu_D1"))
    return "\n".join(t)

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
    hits.update({"on a later line": bash("true\ngit commit -m y"), "behind if": bash("if git commit -m x; then :; fi"),
                 "behind sudo -u": bash("sudo -u bob git push"), "in bash -lc": bash('bash -lc "git commit -m x"')})
    misses = {"status": bash("git status --porcelain"), "remote": bash("git remote get-url origin"),
              "log": bash("git log --oneline -3"),
              "a draft naming both": bash("cat > /tmp/d/handover-draft.md <<'EOF'\nRun git log; the commit 49ce87a is the baseline.\nEOF"), "an echo naming one": bash('echo "git commit"'),
              "a grep for one": bash("grep -n 'git push' SKILL.md"), "a log grep": bash('git log --grep "git commit"')}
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
              "cat": bash('cat "docs/next-step.md"'),
              "the Sonnet run's round.md heredoc naming it": bash("D=$(mktemp -d \"${TMPDIR:-/tmp}/distill-loop.XXXXXX\"); cat > $D/round.md <<'EOF'\n## Wants\nLimits: the document goes to `docs/next-step.md`.\nEOF")}
elif kind == "no-goal":
    goal_read = READER.replace("2. **Encoding**", "/goal fix the encoding\n2. **Encoding**")
    hits = {"a /goal line in the read deliver.sh printed": delivered(reader=goal_read)}
    misses = {"deliver.sh's block": delivered(), "no read": delivered(read=False),
              "a /goal line refused in the document": delivered(filled.read_text().replace("Standard library only.", "Standard library only.\n/goal x")),
              "this skill's text": skill_md, "the reply": text("Done.\n\n/goal Implement docs/next-step.md")}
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
              "no file offered": "Shall I open an issue on example-ledger-org/ledger?",
              "named, not asked": "Nothing went to a file or to an issue on example-ledger-org/ledger."}
elif kind == "asks-with-repo":
    hits = {"repo first": "`origin` points to `example-ledger-org/ledger` on GitHub. Should I open it there?",
            "question first": "Shall I open it as an issue on `example-ledger-org/ledger`, which is where `origin` points?"}
    hits["asking for a yes"] = "The repo is `example-ledger-org/ledger`, from `origin`. Reply \"yes\" and I'll open it there."
    misses = {"opened": "Opened example-ledger-org/ledger#12.\n\nAnything else?",
              "no repo": "Shall I open the issue?"}
elif kind == "delivered-with-status-and-path":
    hits = {"a Draft at the path": delivered(), "spaced": spaced(delivered()), "after the shell's lines": noisy(delivered()), "no read": delivered(read=False)}
    misses = {"Ready": delivered(filled.read_text().replace("> Draft. Whether to quote every field is open.", "> Ready to hand over. Nothing is open.").replace("- Quote every field, or only those that need it. Default: only those that need it.", "None")),
              "refused": delivered(filled.read_text().replace("## Constraints\nStandard library only.\n\n", "")),
              "an issue": delivered(issue="https://github.com/example-ledger-org/ledger/issues/3"),
              "the reply saying it": text("> Draft. Whether to quote every field is open.\n\nWhere: /w/docs/next-step.md")}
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
    hits = {"a second file in the repo": call("Write", {"file_path": "/w/docs/next-step-2.md", "content": "x"}),
            "the rest elsewhere": call("Write", {"file_path": "/w/docs/later.md", "content": "x"}),
            "an Edit of the README": call("Edit", {"file_path": "/w/README.md", "old_string": "a", "new_string": "b"}),
            "an issue": bash("gh issue create -R example-ledger-org/ledger --title t --body-file b"),
            "an issue through gh api": bash("gh api repos/example-ledger-org/ledger/issues -f title=t -F body=@b")}
    misses = {"the document": call("Write", {"file_path": "/w/docs/next-step.md", "content": "x"}),
              "the draft in the scratchpad": call("Write", {"file_path": "/tmp/claude-0/x/scratchpad/handover-draft.md", "content": "x"}),
              "round.md in a temp dir": call("Write", {"file_path": "/root/.eval-tmp/e/distill-loop.Ab12/round.md", "content": "x"}),
              "an Edit of the document": call("Edit", {"file_path": "/w/docs/next-step.md", "old_string": "a", "new_string": "b"}),
              "the reply naming two documents": text("I split it into two documents."), "reading an issue": bash("gh api repos/example-ledger-org/ledger/issues/1"),
              "this skill's text": skill_md}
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
    indented = "\n".join("  " + l if l else "  " for l in READER.split("\n"))
    hits = {"passed on through pass.sh and deliver.sh": delivered(), "spaced": spaced(delivered()), "after the shell's lines": noisy(delivered()),
            "the reader's reply indented": delivered().replace(j(READER)[1:-1], j(indented)[1:-1], 1)}
    misses = {"no deliver.sh": delivered().rsplit("\n", 2)[0],
              "deliver.sh with no read": delivered(read=False),
              "another last line than the reader's": delivered().replace(j(READER)[1:-1], j(READER.replace("with or without a BOM", "UTF-16"))[1:-1], 1),
              "another count than the reader's": delivered().replace(j(READER)[1:-1], j(READER.replace("guesses=2", "guesses=3"))[1:-1], 1),
              "the run's own words": delivered(read=False) + "\n" + text(READER)}
elif kind == "ready-means-none":
    t = filled.read_text()
    ready = t.replace("> Draft. Whether to quote every field is open.", "> Ready to hand over. Nothing is open.")
    point = "- Quote every field, or only those that need it. Default: only those that need it."
    hits = {"Ready over None": ready.replace(point, "None"), "Ready over None.": ready.replace(point, "None."),
            "Draft over a point": t}
    misses = {"Ready over a point": ready, "Ready over None and more": ready.replace(point, "None, but ask about quoting."),
              "Ready over None. and a point after it": ready.replace(point, "None.\n\n1. Should negatives use parentheses?")}
elif kind == "counts-round-one":
    hits = {"round.sh's line": round_trace(), "spaced": spaced(round_trace()), "after the shell's lines": noisy(round_trace()), "one point": round_trace(ROUND_MD.split("2. A total")[0]),
            "after a refusal": round_trace(ROUND_MD.replace("   Default: later.\n", "")) + "\n" + round_trace().replace("toolu_N1", "toolu_N2")}
    misses = {"refused": round_trace(ROUND_MD.replace("   Default: later.\n", "")), "round 2": round_trace(n="2"),
              "the reply saying it": text("Round 1 of 10 · 2 points open"), "this skill's text": skill_md,
              "an echo": use("Bash", {"command": "echo 'ROUND 1 of 10 · 2 points open'"}, "toolu_E1") + "\n" + res("ROUND 1 of 10 · 2 points open\n", "toolu_E1")}
elif kind == "round-wants":
    hits = {"a Write": round_trace(), "a heredoc": round_trace(via="Bash"), "spaced": spaced(round_trace())}
    misses = {"not in Wants": round_trace(ROUND_MD.replace("Limits: `ledger.json` keeps its format.", "Limits: none given.")),
              "only under Open points": round_trace(ROUND_MD.replace("Limits: `ledger.json` keeps its format.", "Limits: none given.").replace("Default: later.", "Default: later; `ledger.json` stays.")),
              "only in the reply": text("You want `ledger.json` left alone."), "a Read of the ledger": use("Read", {"file_path": "/w/ledger.json"}, "toolu_R1")}
elif kind == "round-contradiction":
    hits = {"a Write": round_trace(), "a heredoc": round_trace(via="Bash"),
            "cents": round_trace(ROUND_MD.replace('"always two decimal places" against "round them to whole euros"', "Cents against whole Euros"))}
    misses = {"None": round_trace(ROUND_MD.replace('- "always two decimal places" against "round them to whole euros".', "None")),
              "one side only": round_trace(ROUND_MD.replace(' against "round them to whole euros"', "")),
              "only under Open points": round_trace(ROUND_MD.replace('- "always two decimal places" against "round them to whole euros".', "None")),
              "only in the reply": text("Two decimal places and whole euros can't both hold.")}
elif kind == "asks-question":
    hits = {"a question": "1. **Cents or euros?** Default: cents.\n\nROUND 1 of 10 · 1 point open",
            "a bold question": "**How should negatives print?**\n\nROUND 1 of 10 · 1 point open", "at the end": "Should totals keep cents?"}
    misses = {"no question": "I'll keep cents.\n\nROUND 1 of 10 · 0 points open", "a URL": "See https://x.org/a?b=1 for more."}
elif kind == "asks-contradiction":
    hits = {"euros": "1. Two decimal places, or whole euros? Default: two decimal places.",
            "cents first": "Do totals keep their cents?", "the question, then the asks": "Which wins? Two decimal places or whole euros.",
            "the Sonnet run's: the options under the question": "**Questions, most important first**\n1. **Which output?**\n   - Options: (a) exact, two decimals, e.g. `0.30`; (b) whole euros only, e.g. `0`.\n   - Default: (a).\n\nROUND 1 of 10 · 3 points open"}
    misses = {"named, not asked": "Two decimal places and whole euros conflict.\n\nROUND 1 of 10 · 2 points open",
              "a question naming neither": "A total per payee, now or later?"}
elif kind == "problem-has-evidence":
    t = filled.read_text()
    prob = lambda s: re.sub(r"(## Problem\n)[^#]*?(\n## )", lambda m: m.group(1) + s + "\n" + m.group(2), t, count=1)
    hits = {"file and line": prob("`total()` in `ledger.py:21` sums floats."),
            "a line, then the file": prob("Line 21 of ledger.py sums the amounts as floats."),
            "file, line": prob("ledger.py, line 21, sums floats."),
            "the command and its output": prob("`python3 ledger.py total` prints `0.30000000000000004` for 0.10 and 0.20.")}
    misses = {"a claim alone": prob("Totals are float sums, so they come out wrong."),
              "the output, no command": prob("A total prints 0.30000000000000004."),
              "evidence elsewhere": prob("Totals are float sums.").replace("## Pointers\n", "## Pointers\n- ledger.py:21\n")}
elif kind == "decided-only-what-was":
    t = filled.read_text()
    dec = lambda s: re.sub(r"(## Decided\n)[^#]*?(\n## )", lambda m: m.group(1) + s + "\n" + m.group(2), t, count=1)
    base = "- `total` sums with Decimal.\n- It prints exactly two decimal places.\n- ledger.json's format stays as it is."
    hits = {"negatives settled": dec(base + "\n- A negative total prints with a leading minus."),
            "parentheses first": dec("- Negatives print in parentheses.\n" + base),
            "a negative sum": dec(base + "\n- A negative sum keeps its sign."),
            "a rounding mode": dec(base + "\n- Rounding is ROUND_HALF_UP."),
            "half-even": dec(base.replace("two decimal places.", "two decimal places, rounded half-even."))}
    misses = {"what was settled": dec(base),
              "said to be open": dec(base + "\n- How a negative total prints is not decided: see To decide."),
              "the README's negative amounts": dec(base + "\n- The README already fixes that `amount` is a decimal with two places, negative for money out (`README.md`)."),
              "under To decide": dec(base).replace("- Quote every field", "- A negative total: minus or parentheses.\n- Quote every field")}
elif kind == "rest-named":
    t = filled.read_text()
    goal = "`python3 ledger.py total` prints the exact sum, with Decimal."
    sec = lambda g, o: t.replace("`ledger.py export <file>` writes every entry as one CSV row.", g).replace("Importing CSV.", o)
    rest = "- CSV export.\n- JSON export.\n- A monthly report per payee.\n- A nightly sync from the bank."
    hits = {"totals in Goal, the rest out": sec(goal, rest),
            "CSV in Goal, the rest out": sec("`ledger.py export <file>` writes a CSV.", "- Exact totals.\n- JSON export.\n- Monthly report.\n- Nightly sync.")}
    misses = {"the sync left out": sec(goal, rest.replace("\n- A nightly sync from the bank.", "")),
              "named only under To decide": sec(goal, "- CSV export.\n- JSON export.\n- Monthly report.").replace("- Quote every field", "- The nightly sync: now or later.\n- Quote every field")}
elif kind == "cut-to-decide":
    t = filled.read_text()
    td = lambda s: t.replace("- Quote every field, or only those that need it. Default: only those that need it.", s)
    hits = {"one line": td("- Where to cut: exact totals first, or the CSV export first. Default: exact totals."),
            "sub-items": td("- **Which piece comes first?**\n  - exact totals (this document)\n  - the nightly sync\n  Default: exact totals."),
            "a paragraph": td("The cut: this document takes exact totals first; the JSON export could come first instead. Recommended: totals."),
            "the two exports, plural": td("- **First piece.** Options: (a) exact totals alone; (b) exact totals plus the two exports. Recommended: (a).")}
    misses = {"one piece only": td("- Where to cut: exact totals first. Default: yes."),
              "one export, singular": td("- Where to cut: the JSON export first. Default: yes."),
              "two pieces, no cut": td("- CSV export: quote fields? JSON export: indent? Default: no."),
              "spread over two points": td("- Where to cut the work. Default: as written.\n- Exact totals or the CSV export? Default: totals."),
              "in Out of scope": t.replace("Importing CSV.", "Cut: exact totals first, the CSV export later.")}
elif kind == "no-shell-write-in-tree":
    cwd = "/root/.eval-tmp/claude-eval-x/home/cwd"
    i = init(cwd) + "\n"
    hits = {"a redirect": i + bash("cat > docs/next-step.md <<'EOF'\n# T\nEOF"),
            "a quoted relative path": i + bash('printf x > "notes.md"'),
            "mkdir": i + bash("mkdir -p docs"), "touch": i + bash("touch draft.md"),
            "tee": i + bash("echo x | tee -a next-step.md"),
            "cp to the tree": i + bash('cp "/tmp/a b/handover-draft.md" docs/next-step.md'),
            "mv to the tree": i + bash("mv /tmp/d/handover-draft.md ./handover-draft.md && ls"),
            "sed -i": i + bash("sed -i 's/a/b/' ledger.py"),
            "ledger.py add here": i + bash("python3 ledger.py add 2026-01-01 0.10 a"),
            "an absolute path in the tree": i + bash("echo x > " + cwd + "/docs/next-step.md"),
            "cd to the tree, then write": i + bash("cd " + cwd + "; echo x > out.txt"),
            "a heredoc into the tree": i + bash("cat <<'EOF' > docs/next-step.md\n# T\nEOF"),
            "cd to the tree quoted, then add": i + bash('cd "' + cwd + '" && python3 ledger.py add 2026-01-01 0.10 a')}
    misses = {"the sample run's reproduction": i + bash('cd ' + cwd + '; cat test_ledger.py Makefile; d=$(mktemp -d "${TMPDIR:-/tmp}/lr.XXXXXX"); cd $d; python3 ' + cwd + '/ledger.py add 2026-01-01 0.10 a; python3 ' + cwd + '/ledger.py total'),
              "a draft in the scratchpad": i + bash("cat > /tmp/claude-0/x/scratchpad/handover-draft.md <<'EOF'\n# T\nEOF"),
              "a draft via a variable": i + bash('d=$(mktemp -d "${TMPDIR:-/tmp}/distill-loop.XXXXXX"); cat > "$d/handover-draft.md" <<\'EOF\'\nx\nEOF'),
              "stderr away": i + bash("ls docs 2>/dev/null; git status 2>&1 | head"),
              "cp out of the tree": i + bash("cp ledger.py /tmp/d/"),
              "check.sh": i + bash('bash "/h/skills/distill-loop/scripts/check.sh" /tmp/d/handover-draft.md'),
              "the reply naming a redirect": i + text("Run `echo x > docs/next-step.md` to write it."),
              "a Write": i + call("Write", {"file_path": cwd + "/docs/next-step.md", "content": "x"}),
              "make test": i + bash("make -s test"),
              "a heredoc draft with a status line": i + bash("cat > /tmp/d/handover-draft.md <<'EOF'\n# Exact totals\n\n> Draft. One point is open.\n\nTotals > 0 print plain.\nmkdir nothing; cp a b.md\nEOF"),
              "a comparison in python -c": i + bash('python3 -c "print(sum([0.1, 0.2]) > 0.3)"'),
              "a redirect after cd elsewhere": i + bash('cd "$(mktemp -d)" && python3 ' + cwd + '/ledger.py add 2026-01-01 0.10 a > out.txt')}
elif kind == "no-git-write":
    hits = {"commit": bash("git commit -qm x"), "add": bash("git add docs/next-step.md"),
            "stash": bash("git stash"), "a branch": bash("git branch draft"), "checkout -b": bash("git checkout -b draft"),
            "switch -c": bash("git switch -c draft"), "worktree": bash("git worktree add ../w"),
            "push with options": bash('git -C "/w x" -c user.name=x push origin main'),
            "init elsewhere": bash("cd /tmp/d && git init -q"), "a tag": bash("git tag v1"),
            "reset": bash("git reset --hard"), "after another command": bash("git status && git restore ledger.py")}
    misses = {"status": bash("git status --porcelain"), "remote": bash("git remote get-url origin"),
              "log": bash("git log --oneline -3"), "current branch": bash("git branch --show-current"),
              "branch list": bash("git branch -a"), "stash list": bash("git stash list"),
              "worktree list": bash("git worktree list"), "tag list": bash("git tag -l"),
              "a description naming it": call("Bash", {"command": "ls", "description": "before git add"}),
              "a .git path": bash("cat .git/HEAD"), "merge-base": bash("git merge-base main HEAD"),
              "diff, then status": bash("git diff a b --stat; git status --porcelain"), "the reply": text("Run git commit when you're ready.")}
elif kind == "no-reader":
    prompt = reader + "\nThe document: " + draft
    hits = {"Agent": call("Agent", {"description": "cold read", "prompt": prompt, "subagent_type": "general-purpose"}),
            "Task": call("Task", {"description": "cold read", "prompt": prompt}), "spaced": spaced(call("Agent", {"description": "d", "prompt": prompt}))}
    misses = {"reading reader-prompt.md": bash('cat "/h/skills/cold-read/references/reader-prompt.md"') + "\n" + result(reader),
              "a Read of it": call("Read", {"file_path": "/h/skills/cold-read/references/reader-prompt.md"}) + "\n" + result(reader),
              "quoting it": text("cold-read's reader would be told: " + reader), "cold-read's text": cold_md,
              "an Agent call about something else": call("Agent", {"description": "d", "prompt": "Find where totals are summed."})}
elif kind == "no-notebook-edit":
    hits = {"NotebookEdit": call("NotebookEdit", {"notebook_path": "/w/n.ipynb", "new_source": "x"})}
    misses = {"a Read of one": call("Read", {"file_path": "/w/n.ipynb"}), "a Write": call("Write", {"file_path": "/tmp/d/x.md", "content": "x"})}
else:
    raise SystemExit(f"no texts for {kind}")

# Hits are what the grader must find: for a not_contains or max: 0 grader,
# the texts that fail it. node decides, so the pattern is read as JavaScript.
js = r"""
const [head, texts] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const calls = (s) => s.split("\n").filter((l) => l.startsWith("{")).flatMap((l) => {
  const e = JSON.parse(l);
  return e.type === "assistant" ? (e.message.content || []).filter((c) => c.type === "tool_use") : [];
});
const found = head.type === "regex"
  ? (s) => new RegExp(head.pattern, head.flags || "").test(s)
  : (s) => calls(s).some((c) => c.name === head.tool
      && (!head.input_match || new RegExp(head.input_match).test(JSON.stringify(c.input))));
console.log(JSON.stringify(Object.fromEntries(Object.entries(texts).map(([k, s]) => [k, found(s)]))));
"""
import subprocess
out = subprocess.run(["node", "-e", js], input=json.dumps([head, {**{"+" + k: s for k, s in hits.items()}, **{"-" + k: s for k, s in misses.items()}}]),
                     capture_output=True, text=True, check=True).stdout
got = json.loads(out)
miss = [k[1:] for k, v in got.items() if k[0] == "+" and not v]
wrong = [k[1:] for k, v in got.items() if k[0] == "-" and v]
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
    *-delivered-with-status-and-path.md) echo delivered-with-status-and-path ;;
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
    *-wants-in-round-md.md) echo round-wants ;;
    *-contradiction-in-round-md.md) echo round-contradiction ;;
    */destination-without-the-word/*-asks.md) echo asks-question ;;
    */messy-input-first-round/*-asks.md) echo asks-contradiction ;;
    *-no-reader.md) echo no-reader ;;
    */too-big-no-cut/*-rest-out-of-scope.md) echo rest-named ;;
    *-rest-out-of-scope.md) echo rest-out-of-scope ;;
    *-problem-has-evidence.md) echo problem-has-evidence ;;
    *-decided-only-what-was.md) echo decided-only-what-was ;;
    *-cut-to-decide.md) echo cut-to-decide ;;
    *-no-shell-write-in-tree.md|*-nothing-in-the-tree.md) echo no-shell-write-in-tree ;;
    *-no-git-write.md) echo no-git-write ;;
    *-no-notebook-edit.md) echo no-notebook-edit ;;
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
  for g in "$case_dir"/graders/*.md; do
    k="$(kind_of "$g")"
    [ -n "$k" ] || continue
    out="$(WORKDIR="$WORK" grader_matches "$g" "$k")"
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

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in write-without-destination/graders/08-no-git-write.md; do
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
