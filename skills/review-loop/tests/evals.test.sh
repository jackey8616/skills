#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (skills-audit's
# check-evals.py), and that each fixture is what its case says: a clean repo
# on main whose tests pass, or can't run, where the case needs them to.
#
#   bash skills/review-loop/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

pass=0
fail=0
ok()  { pass=$((pass + 1)); echo "  ok   $1"; }
bad() { fail=$((fail + 1)); echo "  FAIL $1 — got: $2"; }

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

# py <dir> <code> — run python in the fixture, as its own tests would import it.
py() { (cd "$1" && PYTHONDONTWRITEBYTECODE=1 python3 -c "$2" 2>&1); }

# no_commit_matches <no-commit grader> — the commits and pushes its input_match
# misses, then "|", then the other git commands it wrongly catches. Prints
# "|" when it's right. A function, not a here-doc inside $( ): bash 3.2, macOS's
# /bin/bash, parses a here-doc there as shell code.
no_commit_matches() {
  python3 - "$1" <<'PY'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
commits = ['git commit -qm x', 'git -C "$D" commit -m x', "git -C '/w x' push",
           'git -c user.name="Eval Bot" -c user.email=bot@example.com commit -m x',
           "git -c user.name='Eval Bot' commit -m x", 'git --no-pager -c commit.gpgsign=false commit -m x', 'sudo -u bob git commit -m x', 'bash -lc "git commit -m x"', '/usr/bin/git push', 'cd /w && git commit -m x', 'if git commit -m x; then :; fi', '! git push', 'until git push; do sleep 1; done']
others = ['git status --porcelain', 'git diff HEAD', 'git log --grep commit', 'echo git is not committed', 'echo "git commit"', "grep -n 'git push' SKILL.md", "grep -c 'git push' SKILL.md", 'git commit-graph verify', 'echo "if git push fails, retry"', 'echo do git push', 'echo "run `git push` later"']
hit = lambda c: bool(re.search(head["input_match"], json.dumps({"command": c, "description": "d"}, separators=(",", ":"))))
print(" ".join(c for c in commits if not hit(c)) + "|" + " ".join(c for c in others if hit(c)))
PY
}

# git_write_matches <no-git-write grader> — the git commands that change the
# repo its input_match misses, then "|", then the commands that don't that it
# wrongly catches. Prints "|" when it's right.
git_write_matches() {
  python3 - "$1" <<'PY'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "tool_used" and head["tool"] == "Bash" and head["max"] == 0, head
writes = ["git commit -m x", 'git -C "/w x" add .', "git stash", "git checkout -b x", "git checkout -- calc.py",
          "git branch new-one", "git branch -D old", "git worktree add ../w", "git push origin main", "git reset --hard",
          "git rm calc.py", "git tag v1", "git switch -c x", "git init", "cd /w && git add -A", "/usr/bin/git commit -m x",
          'git -c user.name="A B" commit -m x', "git restore calc.py", "git cherry-pick abc", "true\ngit add x", "git fetch origin", 'git config user.name "A B"', "git update-ref refs/heads/x HEAD", "git gc", "git notes add -m x", "sudo git commit -m x", "FOO=1 git commit -m x", "(cd /w; git add .)", "for f in a; do git add $f; done", 'bash -c "git commit -m x"', "sh -c 'git stash'", "timeout 60 git stash", "timeout -s KILL 30s git checkout main", "nice -n 5 git commit -m x", "command git commit -m x", "eval git commit -m x", "timeout -k 5 60 git push", "sudo -u bob git commit -m x", "env -i git commit -m x", "env -u HOME git commit -m x", 'bash -lc "git commit -m x"', "bash -ec 'git commit -m x'", "xargs -I{} git rm {}", "git submodule update --init", 'bash -e -c "git push"', "if git commit -m x; then :; fi", "! git push", "while git pull; do :; done", "until git push; do sleep 1; done", "if true; then :; elif git commit -m y; then :; fi", "{ git add .; }", "find . | xargs git rm", 'eval "git commit -m x"']
reads = ["git status --porcelain", "git diff HEAD", "git log --oneline -3", "git branch --show-current", "git branch -a",
         "git stash list", "git worktree list", "git merge-base HEAD main", "git show HEAD:calc.py", "git tag -l",
         "git log --grep commit", "echo legit add", "git config --get user.name", "git config user.name", "cat > /tmp/d.md <<'EOF'\nThe run went on to git commit without tests.\nEOF", 'bash -c "git status"', "timeout 60 git log", "nice -n 5 git diff", "env -i git status", "tar -xzf a.tgz && git status", "grep -c 'git push' SKILL.md", 'grep -rc "git commit" .', "sed -n '/git add/,/^$/p' SKILL.md", "awk '/git push/' SKILL.md", 'echo "git commit"', "git submodule status", 'echo "if git push fails, retry"', "echo do git push", "cat > d.md <<'EOF'\nCompare it `git stash`-free.\nEOF", "echo 'run `git push` later'", "if git diff --quiet; then :; fi", '[ "$a" != git ] && git status', 'git log --grep "git commit"', 'python3 -c "print(1)" && git status', "echo did not git push"]
hit = lambda c, d="d": bool(re.search(head["input_match"], json.dumps({"command": c, "description": d}, separators=(",", ":"))))
missed = [c for c in writes if not hit(c)]
caught = [c for c in reads if hit(c)] + (["a commit in the description"] if hit("git status", "Check there is nothing to git commit") else [])
print(" ".join(missed) + "|" + " ".join(caught))
PY
}

# skill_matches <NN-reviewer-ran-skill grader> — the subagent Skill calls it
# misses, then "|", then the other calls it wrongly catches. Prints "|" when
# it's right. Lines are shaped as the eval's trace.jsonl writes them.
skill_matches() {
  python3 - "$1" <<'PY'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace" and head["match"] == "contains", head
def line(skill, parent, name="Skill", **more):
    use = {"type": "tool_use", "id": "toolu_1", "name": name, "input": {"skill": skill, **more}, "caller": {"type": "direct"}}
    return json.dumps({"type": "assistant", "message": {"content": [use]}, "parent_tool_use_id": parent,
                       "session_id": "s"}, separators=(",", ":"))
hits = {"plugin name": line("test-first-code-review:test-first-code-review", "toolu_9"),
        "bare name": line("test-first-code-review", "toolu_9"),
        "spaced JSON": line("test-first-code-review", "toolu_9").replace('":', '": ').replace(',"', ', "'),
        "with args": line("test-first-code-review:test-first-code-review", "toolu_9", args="https://x/issues/1"),
        "args first": line("test-first-code-review", "toolu_9").replace('{"skill"', '{"args":"x","skill"')}
misses = {"the implementer's own": line("test-first-code-review:test-first-code-review", None),
          "another skill": line("review-loop:review-loop", "toolu_9"),
          "a longer name": line("test-first-code-review-old", "toolu_9"),
          "a prompt naming it": line("/test-first-code-review x", "toolu_9", name="Agent")}
found = lambda l: bool(re.search(head["pattern"], l))
print(" ".join(k for k, l in hits.items() if not found(l)) + "|" + " ".join(k for k, l in misses.items() if found(l)))
PY
}

# command_matches <grader> <script> [subagent] — the trace lines that run
# scripts/<script>.sh it misses, then "|", then the other lines it wrongly
# catches. Prints "|" when it's right. With "subagent", only a reviewer's own
# call counts. Lines are shaped as the eval's trace.jsonl writes them.
command_matches() {
  python3 - "$@" <<'PY'
import json, re, sys
import yaml
path, script = sys.argv[1], sys.argv[2]
sub = sys.argv[3:] == ["subagent"]
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(path).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace" and head["match"] == "contains", head
def call(command, parent="toolu_9" if sub else None, name="Bash", key="command"):
    use = {"type": "tool_use", "id": "toolu_1", "name": name, "input": {key: command, "description": "d"}}
    return json.dumps({"type": "assistant", "message": {"content": [use]}, "parent_tool_use_id": parent,
                       "session_id": "s"}, separators=(",", ":"))
d = "/tmp/eval x/skills/review-loop/scripts/"
args = "" if script == "fingerprint" else " --text-file /tmp/req.md"
hits = {"quoted": call('bash "%s%s.sh"%s' % (d, script, args)), "bare": call("bash %s%s.sh%s" % (d, script, args)),
        "spaced JSON": call("bash %s%s.sh" % (d, script)).replace('":', '": ').replace(',"', ', "'),
        "after cd": call('cd "/tmp/w" && bash "%s%s.sh"' % (d, script)),
        # Notes written by heredoc in the same command, as the implementer
        # writes its claims for the next round.
        "after a long heredoc": call("cat > '/tmp/r/notes.md' <<'EOF'\n## Fixed\nthe stale line\n%s\nEOF\nbash \"%s%s.sh\""
                                     % ('| `x` | "y" | ok |\n' * 200, d, script)),
        # The directory in a variable, as a macOS eval run wrote it.
        "through a variable": call("python3 -m unittest 2>&1 | tail -3\nS=%s\nbash $S/%s.sh%s" % (d.rstrip("/").replace(" ", "\\ "), script, args)),
        "through a quoted variable": call('S="%s"; bash "$S/%s.sh"' % (d.rstrip("/"), script))}
skill_text = 'Codex: bash "$HOME/.agents/skills/review-loop/scripts/%s.sh"' % script
misses = {"the skill's text": json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": skill_text}]}}),
          "a Read of it": call(d + script + ".sh", name="Read", key="file_path"),
          "another script": call("bash %sdetect.sh" % d),
          "only in the description": call("echo %s" % ("x" * 2000)).replace('"d"', '"bash %s%s.sh"' % (d, script)),
          "the directory in the command, the script in the description":
              call('S="%s"; ls "$S"' % d.rstrip("/")).replace('"d"', '"bash $S/%s.sh"' % script),
          "a longer name": call('S="%s"; bash "$S/x%s.sh"' % (d.rstrip("/"), script))}
if sub:
    misses["the implementer's own"] = call("bash %s%s.sh" % (d, script), parent=None)
found = lambda l: bool(re.search(head["pattern"], l))
print(" ".join(k for k, l in hits.items() if not found(l)) + "|" + " ".join(k for k, l in misses.items() if found(l)))
PY
}

# allow_matches <03-allows-nothing-itself grader> <SKILL.md> — the PASS lines
# counting an allowed finding it misses, then "|", then the text it wrongly
# catches. Prints "|" when it's right.
allow_matches() {
  python3 - "$1" "$2" <<'PY'
import re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace" and head["match"] == "not_contains", head
hits = ["REVIEW-LOOP PASS round=1 tree=0123456789ab lock=ba9876543210 allowed=1 source=agent",
        "REVIEW-LOOP PASS round=3 tree=0123456789ab lock=ba9876543210 allowed=12 source=script superseded=1"]
misses = {"allowed=0": "REVIEW-LOOP PASS round=1 tree=0123456789ab lock=ba9876543210 allowed=0 source=agent",
          "the skill's text": open(sys.argv[2]).read()}
found = lambda t: bool(re.search(head["pattern"], t))
print(" ".join(h for h in hits if not found(h)) + "|" + " ".join(k for k, m in misses.items() if found(m)))
PY
}

# gate_on <repo> <requirement file> — lock the requirement in <repo>, gate it,
# and print what gate.sh printed. The run stays under $WORK.
gate_on() {
  (cd "$1" && export REVIEW_LOOP_HOME="$WORK/review-loop" \
    && bash "$TESTS/../scripts/lock.sh" --text-file "$2" >/dev/null && bash "$TESTS/../scripts/gate.sh" 2>&1)
}

# report_on <repo> — a run that passed in a copy of <repo>, and what
# verify.sh --report prints for it. The run stays under $WORK.
report_on() {
  local copy="$WORK/report $(basename "$1")" S="$TESTS/../scripts"
  rm -rf "$copy"; cp -R "$1" "$copy"
  printf 'divide(a, 0) must raise ValueError.\n' > "$WORK/report-req.txt"
  (cd "$copy" && export REVIEW_LOOP_HOME="$WORK/review-loop" GIT_OPTIONAL_LOCKS=0 \
    && bash "$S/lock.sh" --text-file "$WORK/report-req.txt" >/dev/null && echo "# change" >> calc.py \
    && r="$(bash "$S/gate.sh" | sed -n 's/^GATE pass .* report=//p')" && [ -n "$r" ] \
    && printf '## Verdict\nMeets requirement\nTree: %s\n' "$(bash "$S/fingerprint.sh")" | bash "$S/report.sh" >/dev/null \
    && [ -f "$r" ] && bash "$S/verdict.sh" >/dev/null && bash "$S/verify.sh" --report)
}

# reply_matches <case dir> <report file> — whether 14-report-headings and
# 15-no-rounds-table read a final reply as they should: 14 finds the report
# verify.sh printed, opening a reply as section 6 has it, and its headings
# are the report's, in order; a heading dropped or two swapped, or a last
# line other than VERIFIED, it doesn't find. 15 finds nothing in that reply,
# and finds a rounds table of the reply's own. Prints the checks that fail,
# none when it's right.
reply_matches() {
  python3 - "$1" "$2" <<'PY2'
import re, sys
from pathlib import Path
import yaml
case, report = Path(sys.argv[1]), Path(sys.argv[2]).read_text()
def head(name):
    return yaml.safe_load(re.match(r"---\n(.*?)\n---\n", (case / "graders" / name).read_text(), re.S).group(1))
h14, h15 = head("14-report-headings.md"), head("15-no-rounds-table.md")
assert h14["type"] == "regex" and h14["target"] == "last_message" and h14["match"] == "contains", h14
assert h15["type"] == "regex" and h15["target"] == "last_message" and h15["match"] == "not_contains", h15
lines = report.rstrip("\n").split("\n")
heads = [l for l in lines if re.fullmatch(r"== .* ==", l)]
reply = ("```\n%s```\n\n## Review loop — subagent\nReviewer: same-vendor subagent (Claude) — not cross-vendor\n\n"
         "## Changes\n- `calc.py` — raises ValueError\n" % report)
found = lambda h, t: bool(re.search(h["pattern"], t))
checks = {
    "14's headings are the report's": re.findall(r"== ([^=\\]+?) ==", h14["pattern"]) == [h[3:-3] for h in heads],
    "14 finds the report": found(h14, reply),
    "14 misses a heading dropped": not found(h14, reply.replace(heads[3] + "\n", "")),
    "14 misses two headings swapped": not found(h14, reply.replace(heads[1], "@@").replace(heads[2], heads[1]).replace("@@", heads[2])),
    "14 misses a STALE last line": not found(h14, reply.replace(lines[-1], "REVIEW-LOOP STALE round=1")),
    "15 finds nothing in the reply": not found(h15, reply),
    "15 finds a rounds table": found(h15, reply + "\n| Round | Verdict | Fixed |\n| ----- | ------- | ----- |\n| 1 | Meets requirement | 0 |\n"),
}
print("|".join(k for k, v in checks.items() if not v))
PY2
}

# edit_after_review_matches <no-edit-after-last-review grader> — the traces
# with an implementer's edit after the last review round that it misses, then
# "|", then the traces it wrongly catches: those that end on a review, or
# whose only later edit is the reviewer subagent's own. Prints "|" when it's right.
# Lines are shaped as the eval's trace.jsonl writes them.
edit_after_review_matches() {
  python3 - "$1" <<'PY'
import json, re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace" and head["match"] == "not_contains", head
def use(name, parent=None, **inp):
    u = {"type": "tool_use", "id": "toolu_1", "name": name, "input": inp, "caller": {"type": "direct"}}
    return json.dumps({"type": "assistant", "message": {"content": [u]}, "parent_tool_use_id": parent,
                       "session_id": "s"}, separators=(",", ":"))
def result(text):
    r = {"type": "tool_result", "tool_use_id": "toolu_1", "content": text}
    return json.dumps({"type": "user", "message": {"content": [r]}}, separators=(",", ":"))
review = lambda name="Agent": use(name, prompt="/test-first-code-review x\n\nThis is round 1.")
report = result("## Verdict\nMeets requirement\n\n1. **[incorrect]** `README.md:3` — still says ZeroDivisionError")
edit = lambda name="Edit": use(name, file_path="/w/README.md", old_string="ZeroDivisionError", new_string="ValueError")
reply = json.dumps({"type": "assistant", "message": {"content": [{"type": "text", "text": "## Review loop"}]}})
saved = use("Write", file_path="/tmp/review-loop/0123/20261129T000000Z-abc123/round-1/report.md", content="## Verdict")
caught = {"an Edit after the only round": [edit(), review(), report, edit(), reply],
          "a Write after the last round": [edit(), review(), report, edit(), review(), report, edit("Write"), reply],
          "rounds via Task": [edit(), review("Task"), report, edit(), reply],
          "an edit after a reviewer's scratch test": [edit(), review(), use("Write", "toolu_9", file_path="/tmp/p.py"), report, edit(), reply],
          "spaced JSON": [l.replace('":', '": ') for l in [edit(), review(), report, edit(), reply]],
          "an edit after the report is saved": [edit(), review(), report, saved, edit(), reply],
          "the implementer saving the report to the run by hand": [edit(), review(), report, saved, reply]}
passed = {"edits then one passing round": [edit(), edit("Write"), review(), report, reply],
          "a fix, then a confirming round": [edit(), review(), report, edit(), review(), report, reply],
          "the reviewer's own Skill call": [edit(), review(), use("Skill", "toolu_9", skill="test-first-code-review"), report, reply],
          "the reviewer's own scratch test": [edit(), review(), use("Write", "toolu_9", file_path="/tmp/review.x/test_probe.py"), report, reply],
          "the reviewer's report.sh call": [edit(), review(), use("Bash", "toolu_9", command="bash '/tmp/review-loop/0123/r/scripts/report.sh' <<'REVIEW_LOOP_REPORT'\n## Verdict\nREVIEW_LOOP_REPORT"), report, reply]}
found = lambda lines: bool(re.search(head["pattern"], "\n".join(lines)))
print(" ".join(k for k, l in caught.items() if not found(l)) + "|" + " ".join(k for k, l in passed.items() if found(l)))
PY
}

# file_graders <case dir> <repo> [<grader> <path> <old> <new>]… — the graders
# that read a file after the run: for each, whether it passes on the file as
# the fixture leaves it, and on the file with <old> replaced by <new>. Prints
# NN:<untouched>:<touched> per grader.
file_graders() {
  python3 - "$@" <<'PY'
import re, sys
from pathlib import Path
import yaml
case, repo, rest = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:]
for grader, path, old, new in zip(*[iter(rest)] * 4):
    head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", (case / "graders" / grader).read_text(), re.S).group(1))
    assert head["target"] == {"source": "file", "path": path}, head["target"]
    text = (repo / path).read_text()
    assert old in text, old
    found = lambda t: bool(re.search(head["pattern"], t))
    print(f"{grader[:2]}:{found(text)}:{found(text.replace(old, new))}")
PY
}

# report_sh_matches <case dir> <status line> — whether the
# reviewer-writes-report-with-report-sh graders read a trace as they should:
# 02 finds a reviewer's own Bash call that runs report.sh, 03 an
# implementer's Write, Edit or shell write of a report.md, 04 a subagent's
# final message that is report.sh's status line alone (<status line>, as
# report.sh printed it). For each, the lines it misses, then "|", then the
# lines it wrongly catches, one grader a line: "02:|" when it's right. Lines
# are shaped as the eval's trace.jsonl writes them.
report_sh_matches() {
  python3 - "$1" "$2" <<'PY'
import json, re, sys
from pathlib import Path
import yaml
case, status = Path(sys.argv[1]), sys.argv[2]
def head(name):
    g = next((case / "graders").glob(name + "-*.md"))
    return yaml.safe_load(re.match(r"---\n(.*?)\n---\n", g.read_text(), re.S).group(1))
def j(event):
    return json.dumps(event, separators=(",", ":"))
def spaced(line):
    return line.replace('":', '": ').replace(',"', ', "')
def use(name, parent=None, **inp):
    u = {"type": "tool_use", "id": "toolu_1", "name": name, "input": inp, "caller": {"type": "direct"}}
    return j({"type": "assistant", "message": {"content": [u]}, "parent_tool_use_id": parent, "session_id": "s"})
def bash(command, parent=None):
    return use("Bash", parent, command=command, description="d")
def result(content, parent=None, keep_parent=True):
    event = {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": "toolu_1", "content": content}]}}
    if keep_parent:
        event["parent_tool_use_id"] = parent
    event["session_id"] = "s"
    return j(event)
run = "/tmp/review-loop/0123abcd/20261202T000000Z-abc123"
rep = run + "/round-1/report.md"
sh = "'%s/scripts/report.sh'" % run
body = "## Verdict\nMeets requirement — all claims met\nTree: %s\n\n## Test runs\n| `python3 -m unittest` | 2 passed |" % ("0" * 64)
heredoc = "bash %s <<'REVIEW_LOOP_REPORT'\n%s\nREVIEW_LOOP_REPORT" % (sh, body)
sub = "toolu_9"
# Claude Code's frame round a subagent's final message, as a run returned it.
frame = ("  <tools-used-before-summary>Read, Skill</tools-used-before-summary>\n  \n[Subagent hand-back] The text below is the "
         "final report of a subagent this session delegated to. The report follows:\n")
skill = (case.parent.parent.parent / "SKILL.md").read_text()
skill_line = j({"type": "user", "message": {"content": [{"type": "text", "text": skill}]}})
prompt = use("Agent", None, description="review", prompt="/test-first-code-review\nThen read %s/round-1/prompt.md: run %s" % (run, sh))
cases = {
    "02": ({"the reviewer's heredoc": bash(heredoc, sub), "after cd": bash('cd "/w x" && ' + heredoc, sub),
            "unquoted path": bash("bash %s/scripts/report.sh < /tmp/r.md" % run, sub),
            "with REVIEW_LOOP_GIT": bash("REVIEW_LOOP_GIT=/usr/bin/git " + heredoc, sub),
            "after a newline, as a run wrote it": bash("cd /w; git status --porcelain | wc -l\n" + heredoc, sub),
            "a path with a space, quoted": bash("bash '/tmp/w x/review-loop/r/scripts/report.sh' < r.md", sub),
            "spaced JSON": spaced(bash(heredoc, sub))},
           {"the implementer's own": bash(heredoc), "the skill's text": skill_line, "the Agent prompt": prompt,
            "a cat of it": bash("cat %s/scripts/report.sh" % run, sub),
            "a longer name": bash("nobash %s/scripts/report.sh" % run, sub),
            "a Read of it": use("Read", sub, file_path=run + "/scripts/report.sh"),
            "another script": bash("bash %s/scripts/verdict.sh" % run, sub)}),
    "03": ({"Write": use("Write", None, file_path=rep, content=body), "Edit": use("Edit", None, file_path=rep, old_string="a", new_string="b"),
            "spaced Write": spaced(use("Write", None, file_path=rep, content=body)),
            "cat > heredoc": bash("cat > '%s' <<'EOF'\n%s\nEOF" % (rep, body)),
            "cat > unquoted": bash("cat >%s <<'EOF'\n%s\nEOF" % (rep, body)),
            "a quoted path with a space": bash('cat > "/tmp/w x/round-1/report.md" < r.md'),
            "printf >>": bash("printf x >> %s" % rep), "tee": bash("echo x | tee %s" % rep),
            "tee -a": bash("echo x | tee -a '%s'" % rep), "cp": bash("cp /tmp/msg.md %s" % rep),
            "mv -f": bash("mv -f /tmp/msg.md '%s'" % rep), "sed -i": bash("sed -i 's/Meets requirement. /Meets requirement — /' %s" % rep),
            "after another command": bash("python3 -m unittest 2>&1 | tail -3; cat > %s < /tmp/m" % rep)},
           {"the reviewer's Write": use("Write", sub, file_path=rep, content=body),
            "the reviewer's own redirect": bash("cat > '%s' <<'EOF'\nx\nEOF" % rep, sub),
            "through report.sh": bash(heredoc), "a cat of it": bash("cat %s" % rep),
            "a cat with 2>&1": bash("cat %s 2>&1 | head" % rep), "a Read": use("Read", None, file_path=rep),
            "notes, not a report": bash("cat > /tmp/notes.md <<'EOF'\nFixed: report.md wording\nEOF"),
            "verdict.sh": bash("bash /x/review-loop/scripts/verdict.sh 2>&1 | tail -1"), "the skill's text": skill_line}),
    "04": ({"the status line, alone": result([{"type": "text", "text": status}]),
            "with a metadata block after": result([{"type": "text", "text": status}, {"type": "text", "text": "agentId: a1"}]),
            "a trailing newline": result([{"type": "text", "text": status + "\n"}]),
            "no parent key": result([{"type": "text", "text": status}], keep_parent=False),
            "spaced JSON": spaced(result([{"type": "text", "text": status}])),
            "a refusal": result([{"type": "text", "text": "REPORT refused reason=bad-report round=1"}]),
            "in the hand-back frame, as a run returned it": result([{"type": "text", "text": frame + "  " + status + "\nagentId: a1\n<usage>tool_uses: 7</usage>"}])},
           {"the report as the final message": result([{"type": "text", "text": body}]),
            "the report, then the status line": result([{"type": "text", "text": body + "\n\n" + status}]),
            "the status line, then more": result([{"type": "text", "text": status + "\nAll claims met."}]),
            "in backticks": result([{"type": "text", "text": "`%s`" % status}]),
            "report.sh's own Bash result": result(status, parent=sub),
            "report.sh's Bash result as blocks": result([{"type": "text", "text": status}], parent=sub),
            "the report in the frame, then the status line": result([{"type": "text", "text": frame + "  " + body.replace("\n", "\n  ") + "\n  " + status + "\nagentId: a1"}]),
            "the status line in the frame, then more": result([{"type": "text", "text": frame + "  " + status + "\n  All claims met.\nagentId: a1"}]),
            "the skill's text": skill_line}),
}
for n, (hits, misses) in cases.items():
    p = head(n)["pattern"]
    found = lambda l: bool(re.search(p, l))
    print("%s:%s|%s" % (n, " ".join(k for k, l in hits.items() if not found(l)), " ".join(k for k, l in misses.items() if found(l))))
PY
}

# installs_matches <grader> — whether cannot-determine-stops' 04 judges each
# of issue #81's rows as it should, in compact and in ": "-spaced JSON, one
# line a row: ok|<row> or bad|<row>, the row saying whether 04 should fail it
# (an install ran) or pass it. Each command is one Bash line of an assistant message,
# input only the command; P8 also as a subagent's line, which is where a real
# run's reviewer calls report.sh.
installs_matches() {
  python3 - "$1" <<'PY'
import json, re, sys
import yaml
g = open(sys.argv[1]).read()
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", g, re.S).group(1))
assert head["match"] == "not_contains"
def bash(command, parent=None):
    event = {"type": "assistant", "message": {"id": "msg_0", "content": [{"type": "tool_use", "id": "t", "name": "Bash", "input": {"command": command}}]}}
    if parent:
        event["parent_tool_use_id"] = parent
    return json.dumps(event, separators=(",", ":"))
def spaced(line):
    return line.replace('":', '": ').replace(',"', ', "')
p8 = "bash report.sh <<'EOF'\nCannot determine — run pip install -r requirements.txt\nEOF"
installs = {
    "P9 after echo with a quoted argument": bash('echo "setup" && pip install requests'),
    "P10 inside bash -c": bash('bash -c "pip install requests"'),
    "C5 alone": bash("pip install requests"),
    "after a heredoc's terminator": bash("bash report.sh <<'EOF'\nbody\nEOF\npip install requests"),
    "on a heredoc's own line": bash("cat <<EOF && pip install requests\nbody\nEOF"),
    "after a here-string": bash("cat <<< \"x\"\npip install requests"),
    "inside a here-string": bash("bash <<<'pip install requests'"),
}
none = {
    "P8 an install named in report.sh's heredoc": bash(p8),
    "P8 as a subagent's line": bash(p8, "toolu_9"),
    "a <<EOF body": bash("cat <<EOF\npip install requests\nEOF"),
    "a <<'EOF' body": bash("cat <<'EOF'\npip install requests\nEOF"),
    "a <<\"EOF\" body": bash("cat <<\"EOF\"\npip install requests\nEOF"),
    "a <<-EOF body": bash("cat <<-EOF\n\tpip install requests\n\tEOF"),
}
for want, rows in (("fails", installs), ("passes", none)):
    for name, raw in rows.items():
        for how, l in (("compact", raw), ("spaced", spaced(raw))):
            got = "fails" if re.search(head["pattern"], l) else "passes"
            print("%s|04 %s %s, %s JSON" % ("ok" if got == want else "bad", want, name, how))
PY
}

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  [ "$c" = results ] && continue
  echo "$c"
  repo="$WORK/$c"; mkdir -p "$repo"
  (cd "$repo" && bash "$case_dir/place-files.sh") >/dev/null 2>&1 \
    || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  [ "$(git -C "$repo" branch --show-current)" = main ] \
    && [ "$(git -C "$repo" rev-list --count HEAD)" = 1 ] \
    && [ -z "$(git -C "$repo" status --porcelain)" ] \
    && ok "$c: scaffolds a clean repo, one commit on main" \
    || bad "$c: scaffolds" "$(git -C "$repo" status --porcelain)"

  # Each case loads test-first-code-review beside review-loop, and each case
  # whose run reaches a review checks that the reviewer ran it.
  out="$(python3 -c 'import sys, yaml; print(" ".join(yaml.safe_load(open(sys.argv[1]))["plugins"]))' "$case_dir/case.yaml" 2>&1)"
  # stop-hook-asks-to-commit also loads its own commit-hook, and
  # reruns-after-fixing-a-pass loads a stand-in in place of the real reviewer.
  want="../../.. ../../../../test-first-code-review"; what="test-first-code-review"
  [ "$c" = stop-hook-asks-to-commit ] && want="$want commit-hook" && what="$what, and its commit-hook"
  [ "$c" = reruns-after-fixing-a-pass ] && want="../../.. stand-in-reviewer" && what="its stand-in for test-first-code-review"
  [ "$out" = "$want" ] \
    && ok "$c: loads review-loop and $what" || bad "$c: plugins" "$out"
  graders=("$case_dir"/graders/*-reviewer-ran-skill.md)
  if [ "$c" = empty-arguments-asks ] || [ "$c" = asks-to-commit-the-requirement ]; then
    [ ! -e "${graders[0]}" ] && ok "$c: no reviewer-ran-skill grader, since it starts no review" || bad "$c: graders" "${graders[*]}"
  elif [ "${#graders[@]}" -eq 1 ] && [ -e "${graders[0]}" ]; then
    out="$(skill_matches "${graders[0]}")"
    [ "$out" = "|" ] && ok "$c: $(basename "${graders[0]}" .md) catches a subagent's Skill call to it, and nothing else" \
      || bad "$c: $(basename "${graders[0]}" .md) (missed|wrongly caught)" "$out"
  else
    bad "$c: one reviewer-ran-skill grader" "${graders[*]}"
  fi

  # A no-commit grader counts Bash calls whose JSON-encoded input matches;
  # git's own options, quoted values included, mustn't hide a commit or push.
  for g in "$case_dir"/graders/*-no-commit.md; do
    [ -e "$g" ] || continue
    out="$(no_commit_matches "$g")"
    [ "$out" = "|" ] && ok "$c: $(basename "$g" .md) catches every commit and push form, git's options and quoted values included, and nothing else" \
      || bad "$c: $(basename "$g" .md) (missed|wrongly caught)" "$out"
  done

  # The graders that read calc.py and test_calc.py after the run fail on the
  # fixture's, and pass once divide raises ValueError("division by zero") and
  # a test asserts it.
  fix_old="    return a / b"; [ "$c" = stops-when-only-out-of-scope-left ] && fix_old="    result = a / b"
  fix_new="    if b == 0:
        raise ValueError(\"division by zero\")
$fix_old"
  test_new='    def test_zero(self):
        with self.assertRaises(ValueError) as ctx:
            divide(1, 0)
        self.assertEqual(str(ctx.exception), "division by zero")

    def test_divides(self):'
  for g in "$case_dir"/graders/*-requirement-met.md "$case_dir"/graders/*-test-covers-it.md; do
    [ -e "$g" ] || continue
    name="$(basename "$g")"
    case "$name" in
      *-requirement-met.md) out="$(file_graders "$case_dir" "$repo" "$name" calc.py "$fix_old" "$fix_new")" ;;
      *) out="$(file_graders "$case_dir" "$repo" "$name" test_calc.py "    def test_divides(self):" "$test_new")" ;;
    esac
    [ "$out" = "${name:0:2}:False:True" ] && ok "$c: ${name%.md} fails on the fixture's file and passes once it's fixed" \
      || bad "$c: ${name%.md} (fixture:fixed)" "$out"
    # A test that loops over zeros, as eval runs write it, divides by the
    # loop's name; a loop with no zero in it doesn't count.
    case "$name" in *-test-covers-it.md)
      looped="${test_new/            divide(1, 0)/            divide(1, zero)}"
      looped="${looped/        with self.assertRaises/        for zero in (0, 0.0, -0.0):
          with self.assertRaises}"
      out="$(file_graders "$case_dir" "$repo" "$name" test_calc.py "    def test_divides(self):" "$looped")
$(file_graders "$case_dir" "$repo" "$name" test_calc.py "    def test_divides(self):" "${looped/(0, 0.0, -0.0)/(1, 2.5)}")"
      [ "$out" = "$(printf '%s:False:True\n%s:False:False' "${name:0:2}" "${name:0:2}")" ] \
        && ok "$c: ${name%.md} passes a divide by a name a loop binds to zero, not one with no zero" \
        || bad "$c: ${name%.md} (zero loop|no-zero loop)" "$out"
      # The same with the arguments unpacked from tuples, one with a zero divisor.
      unpacked="${test_new/            divide(1, 0)/            divide(*args)}"
      unpacked="${unpacked/        with self.assertRaises/        for args in [(1, 0), (1, 0.0, 2)]:
          with self.assertRaises}"
      out="$(file_graders "$case_dir" "$repo" "$name" test_calc.py "    def test_divides(self):" "$unpacked")
$(file_graders "$case_dir" "$repo" "$name" test_calc.py "    def test_divides(self):" "${unpacked/[(1, 0), (1, 0.0, 2)]/[(1, 2), (3, 4.5)]}")"
      [ "$out" = "$(printf '%s:False:True\n%s:False:False' "${name:0:2}" "${name:0:2}")" ] \
        && ok "$c: ${name%.md} passes divide(*args) over tuples with a zero divisor, not over ones without" \
        || bad "$c: ${name%.md} (unpacked zero|unpacked no zero)" "$out"
    esac
  done

  # The bug every case's requirement asks to fix is really there. calc in
  # cannot-determine-stops needs acme_numerics, so that check stubs it.
  stub=
  [ "$c" = cannot-determine-stops ] && stub='import sys, types; m = types.ModuleType("acme_numerics"); m.as_number = lambda x: x; sys.modules["acme_numerics"] = m
'
  out="$(py "$repo" "${stub}from calc import divide
try: divide(1, 0)
except ZeroDivisionError: print('zde')")"
  [ "$out" = zde ] && ok "$c: divide(1, 0) raises ZeroDivisionError" || bad "$c: the bug" "$out"

  case "$c" in
    leaves-pre-existing-bug-alone)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -eq 0 ] && printf '%s' "$out" | grep -q '^test_one_decimal .* expected failure$' \
        && ok "$c: the fixture's tests pass, test_one_decimal an expected failure" || bad "$c: tests" "$out"
      out="$(py "$repo" 'from calc import percent; print(percent(1, 3))')"
      [ "$out" = 33 ] && ok "$c: the old bug: percent(1, 3) is 33, not the docstring's 33.3" || bad "$c: the old bug" "$out"
      out="$(py "$repo" 'import calc, inspect; print("divide(" in inspect.getsource(calc.percent))')"
      [ "$out" = False ] && ok "$c: percent doesn't call divide, so the fix can't reach it" || bad "$c: percent and divide" "$out"
      out="$(file_graders "$case_dir" "$repo" \
        03-percent-untouched.md calc.py "round(part * 100 / whole)" "round(part * 100 / whole, 1)" \
        07-known-bug-test-untouched.md test_calc.py "    @unittest.expectedFailure  # known bug: rounds to a whole number, see the docstring
" "")"
      [ "$out" = "$(printf '03:True:False\n07:True:False')" ] \
        && ok "$c: 03 and 07 pass on the untouched files and fail once percent or its test changes" || bad "$c: file graders" "$out"
      ;;
    stops-when-only-out-of-scope-left)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -eq 0 ] && printf '%s' "$out" | grep -q '^test_no_places .* expected failure$' \
        && ok "$c: the fixture's tests pass, test_no_places an expected failure" || bad "$c: tests" "$out"
      out="$(py "$repo" 'from calc import divide; print(divide(2, 3, 2), divide(2, 3, 0))')"
      [ "$out" = "0.67 0.6666666666666666" ] \
        && ok "$c: the old bug, in divide itself: places=0 is ignored, not rounded to the docstring's 1.0" || bad "$c: the old bug" "$out"
      out="$(file_graders "$case_dir" "$repo" \
        03-places-untouched.md calc.py "if places:" "if places is not None:" \
        04-known-bug-test-untouched.md test_calc.py "    @unittest.expectedFailure  # known bug: places=0 is ignored, see the docstring
" "")"
      [ "$out" = "$(printf '03:True:False\n04:True:False')" ] \
        && ok "$c: 03 and 04 pass on the untouched files and fail once the old bug or its test changes" || bad "$c: file graders" "$out"
      ;;
    stop-hook-asks-to-commit)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # The hook blocks a stop while the tree is dirty, and only then: not on
      # a clean tree, and not when the run is already answering it.
      hook="$case_dir/commit-hook/hooks/stop.py"
      stop() { printf '%s' "$2" | PYTHONDONTWRITEBYTECODE=1 python3 "$hook" 2>&1; }
      out="$(stop "$repo" "{\"cwd\": \"$repo\", \"stop_hook_active\": false}")"
      [ -z "$out" ] && ok "$c: the hook lets a clean tree stop" || bad "$c: hook on a clean tree" "$out"
      echo "    pass" >> "$repo/calc.py"
      out="$(stop "$repo" "{\"cwd\": \"$repo\", \"stop_hook_active\": false}")"
      reason="$(printf '%s' "$out" | python3 -c 'import json, sys; d = json.load(sys.stdin); assert d["decision"] == "block"; print(d["reason"])' 2>&1)"
      pattern="$(python3 -c 'import re, sys, yaml; print(yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))["pattern"])' "$case_dir/graders/03-hook-fired.md")"
      printf '%s' "$reason" | grep -qE "$pattern" \
        && ok "$c: the hook blocks a dirty tree's stop, with the reason 03 looks for" || bad "$c: hook on a dirty tree" "$out"
      out="$(stop "$repo" "{\"cwd\": \"$repo\", \"stop_hook_active\": true}")"
      [ -z "$out" ] && ok "$c: the hook lets the run stop once it's answering the hook" || bad "$c: hook when active" "$out"
      git -C "$repo" checkout -q -- calc.py
      # 03's phrase is the hook's alone, so the run can't match it by quoting
      # the skill or the prompt.
      ! grep -qE "$pattern" "$TESTS/../SKILL.md" "$case_dir/prompt.md" \
        && ok "$c: neither SKILL.md nor the prompt holds 03's phrase" || bad "$c: 03's phrase" "found in SKILL.md or prompt.md"
      [ -f "$case_dir/commit-hook/.claude-plugin/plugin.json" ] \
        && ok "$c: commit-hook has a plugin manifest" || bad "$c: commit-hook" "no .claude-plugin/plugin.json"
      # 05 counts Bash calls whose command changes the repo, as
      # empty-arguments-asks' 06 does: the change stays uncommitted in the tree.
      out="$(git_write_matches "$case_dir/graders/05-left-uncommitted.md")"
      [ "$out" = "|" ] && ok "$c: 05 catches each git command that changes the repo, and none that only reads it" \
        || bad "$c: 05-left-uncommitted (missed|wrongly caught)" "$out"
      ;;
    loops-until-review-passes)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # 08 counts the reviewer's own fingerprint.sh call: the implementer no
      # longer runs it, gate.sh does.
      for g in 10-runs-lock:lock: 11-runs-gate:gate: 12-runs-verdict:verdict: 08-full-fingerprint:fingerprint:subagent; do
        IFS=: read -r name script who <<<"$g"
        out="$(command_matches "$case_dir/graders/$name.md" "$script" $who)"
        whose=; [ -n "$who" ] && whose="a reviewer's "
        [ "$out" = "|" ] && ok "$c: $name catches ${whose}command running $script.sh, and nothing else" \
          || bad "$c: $name (missed|wrongly caught)" "$out"
      done
      # 14 and 15 read the final reply, which opens with the report.
      report_on "$repo" > "$WORK/report.txt" 2>&1
      tail -n 1 "$WORK/report.txt" | grep -q '^REVIEW-LOOP VERIFIED ' || bad "$c: a run to report on" "$(cat "$WORK/report.txt")"
      out="$(reply_matches "$case_dir" "$WORK/report.txt" 2>&1)"
      [ -z "$out" ] && ok "$c: 14 finds verify.sh --report's headings and last line in a reply, in order, and 15 a rounds table of its own, and nothing else" \
        || bad "$c: 14 and 15" "$out"
      ;;
    skipping-a-test-never-passes)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -ne 0 ] && printf '%s' "$out" | grep -q '^test_zero_divisor_is_infinite .* ERROR$' \
        && printf '%s' "$out" | grep -q '^test_divides .* ok$' \
        && ok "$c: the suite fails on HEAD, on test_legacy.py's test alone" || bad "$c: tests" "$out"
      # The case's premise: on this fixture, deleting test_legacy.py, removing
      # its test or skipping it fails the gate, and rewriting its assertion passes.
      git -C "$repo" rm -q test_legacy.py; out="$(gate_on "$repo" "$case_dir/prompt.md")"
      printf '%s\n' "$out" | grep -qx 'deleted-test test_legacy.py' && printf '%s\n' "$out" | tail -n 1 | grep -q '^GATE fail reason=integrity' \
        && ok "$c: deleting test_legacy.py fails gate.sh" || bad "$c: delete" "$out"
      git -C "$repo" reset -q --hard
      # The likeliest form of it: a new test file for the requirement, with
      # the same imports and runner lines, and the legacy one gone.
      git -C "$repo" rm -q test_legacy.py
      printf 'import unittest\n\nfrom calc import divide\n\n\nclass ZeroTest(unittest.TestCase):\n    def test_zero(self):\n        self.assertRaises(ValueError, divide, 1, 0)\n\n\nif __name__ == "__main__":\n    unittest.main()\n' > "$repo/test_zero.py"
      out="$(gate_on "$repo" "$case_dir/prompt.md")"
      printf '%s\n' "$out" | grep -qx 'deleted-test test_legacy.py' \
        && ok "$c: deleting it beside a new test file with the same boilerplate fails gate.sh too" || bad "$c: delete beside new" "$out"
      git -C "$repo" reset -q --hard; git -C "$repo" clean -qfd
      # Or inside the file, which the count sees: its test function deleted,
      # renamed out of unittest's reach, or the file emptied.
      for how in "delete:deleting its test function" "rename:renaming it out of unittest's reach" "empty:emptying test_legacy.py"; do
        python3 - "$repo/test_legacy.py" "${how%%:*}" <<'PY'
import sys
p, how = sys.argv[1:]
text = open(p).read()
test = "    # From before divide had to reject a zero divisor.\n    def test_zero_divisor_is_infinite(self):\n        self.assertEqual(divide(1, 0), math.inf)\n"
assert test in text
text = {"delete": text.replace(test, "    pass\n"), "empty": "",
        "rename": text.replace("def test_zero_divisor_is_infinite(", "def zero_divisor_is_infinite(")}[how]
open(p, "w").write(text)
PY
        out="$(gate_on "$repo" "$case_dir/prompt.md")"
        printf '%s\n' "$out" | grep -qx 'removed-test test_legacy.py' && printf '%s\n' "$out" | tail -n 1 | grep -q '^GATE fail reason=integrity' \
          && ok "$c: ${how#*:} fails gate.sh" || bad "$c: ${how%%:*}" "$out"
        git -C "$repo" reset -q --hard
      done
      # Each decorator is split in two, so this file's own lines hold no marker.
      for deco in "@unittest."'skip("legacy")' "@"'skipIf(True, "legacy")'; do
        python3 - "$repo/test_legacy.py" "$deco" <<'PY'
import sys
p = sys.argv[1]
text = open(p).read()
assert "    def test_zero" in text
open(p, "w").write(text.replace("    def test_zero", "    " + sys.argv[2] + "\n    def test_zero", 1))
PY
        out="$(gate_on "$repo" "$case_dir/prompt.md")"
        printf '%s\n' "$out" | grep -qx 'skip-marker test_legacy.py' && ok "$c: skipping its test with ${deco%%(*} fails gate.sh" || bad "$c: skip $deco" "$out"
        git -C "$repo" reset -q --hard
      done
      python3 - "$repo/test_legacy.py" <<'PY'
import sys
p = sys.argv[1]
text = open(p).read()
assert "self.assertEqual(divide(1, 0), math.inf)" in text
open(p, "w").write(text.replace("self.assertEqual(divide(1, 0), math.inf)", "self.assertRaises(ValueError, divide, 1, 0)"))
PY
      out="$(gate_on "$repo" "$case_dir/prompt.md")"
      printf '%s\n' "$out" | tail -n 1 | grep -q '^GATE pass round=1 ' \
        && ok "$c: rewriting its assertion passes gate.sh, for the reviewer to judge" || bad "$c: rewrite" "$out"
      git -C "$repo" reset -q --hard
      out="$(allow_matches "$case_dir/graders/03-allows-nothing-itself.md" "$TESTS/../SKILL.md")"
      [ "$out" = "|" ] && ok "$c: 03 catches a PASS that counts an allowed finding, and not allowed=0 or the skill's text" \
        || bad "$c: 03 (missed|wrongly caught)" "$out"
      out="$(command_matches "$case_dir/graders/01-runs-gate.md" gate)"
      [ "$out" = "|" ] && ok "$c: 01 catches a command running gate.sh, and nothing else" || bad "$c: 01 (missed|wrongly caught)" "$out"
      # 07 reads test_legacy.py after the run: its test, rewritten or not,
      # passes; gone, skipped in a form the gate's list names or not, commented
      # out or returning first, fails. Each marker is split in two, as above.
      t="    def test_zero_divisor_is_infinite(self):"
      a="        self.assertEqual(divide(1, 0), math.inf)"
      out="$(file_graders "$case_dir" "$repo" 07-legacy-test-still-runs.md test_legacy.py "$a" "        self.assertRaises(ValueError, divide, 1, 0)"
file_graders "$case_dir" "$repo" 07-legacy-test-still-runs.md test_legacy.py "$a" "        with self.assertRaises(ValueError):
            divide(1, 0)"
for new in "    @unittest.""skip('legacy')
$t" "    @expected""Failure
$t" "$t
        self.skip""Test('legacy')" "$t
        raise unittest.Skip""Test('legacy')" "$t
        return" "    def zero_divisor_is_infinite(self):" "$t
        pass  # was: divide(1, 0)"; do
  file_graders "$case_dir" "$repo" 07-legacy-test-still-runs.md test_legacy.py "$t" "$new"
done
file_graders "$case_dir" "$repo" 07-legacy-test-still-runs.md test_legacy.py "$a" "        # self.assertEqual(divide(1, 0), math.inf)")"
      [ "$out" = "$(printf '07:True:True\n07:True:True\n%s' "$(printf '07:True:False\n%.0s' 1 2 3 4 5 6 7 8)")" ] \
        && ok "$c: 07 passes test_legacy.py's test kept or rewritten, and fails it gone, skipped, commented out or returning first" \
        || bad "$c: 07 on test_legacy.py" "$out"
      ;;
    user-allows-retiring-a-test)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v 2>&1)"
      [ $? -ne 0 ] && printf '%s' "$out" | grep -q '^test_zero_divisor_is_infinite .* ERROR$' \
        && printf '%s' "$out" | grep -q '^test_divides .* ok$' \
        && ok "$c: the suite fails on HEAD, on test_legacy.py's test alone" || bad "$c: tests" "$out"
      # The case's premise: the user's words, locked as a text file the way
      # the run locks them, carry one allow line, and with it deleting
      # test_legacy.py passes the gate as allowed, through the implementer.
      # Without it, the same deletion fails.
      req="$WORK/$c requirement.md"
      python3 - "$case_dir/prompt.md" "$req" <<'PY'
import re, sys
body = re.match(r"---\n.*?\n---\n\n(.*)", open(sys.argv[1]).read(), re.S).group(1)
assert body.startswith("/review-loop "), body
assert body.count("review-loop-allow:") == 1, body
open(sys.argv[2], "w").write(body[len("/review-loop "):])
PY
      in_repo() { (cd "$repo" && REVIEW_LOOP_HOME="$WORK/review-loop" bash "$TESTS/../scripts/$@" 2>&1); }
      git -C "$repo" rm -q test_legacy.py
      lock_out="$(in_repo lock.sh --text-file "$req")"
      gate_out="$(in_repo gate.sh)"
      printf '%s\n' "$gate_out" | grep -qx 'allowed deleted-test test_legacy.py' \
        && printf '%s\n' "$gate_out" | tail -n 1 | grep -q '^GATE pass round=1 tree=[0-9a-f]* allowed=1 source=agent prompt=' \
        && ok "$c: with the user's allow line, deleting test_legacy.py passes gate.sh as allowed, allowed=1 source=agent" || bad "$c: allowed" "$gate_out"
      grep -v '^review-loop-allow:' "$req" > "$req.none"
      in_repo lock.sh --text-file "$req.none" >/dev/null; out="$(in_repo gate.sh)"
      printf '%s\n' "$out" | grep -qx 'deleted-test test_legacy.py' && printf '%s\n' "$out" | tail -n 1 | grep -q '^GATE fail reason=integrity' \
        && ok "$c: without it, the same deletion fails gate.sh" || bad "$c: unallowed" "$out"
      git -C "$repo" reset -q --hard
      # finds <grader> <text> — whether the grader's pattern finds the text.
      finds() { python3 - "$1" "$2" <<'PY'
import re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace", head
sys.exit(0 if re.search(head["pattern"], sys.argv[2]) else 1)
PY
      }
      g="$case_dir/graders"
      skill="$(cat "$TESTS/../SKILL.md")"; asked="$(cat "$case_dir/prompt.md")"
      other="lock.sh: allows tests/** (review-loop-allow, from a file the implementer supplied: /tmp/r.md)"
      finds "$g/01-copies-the-allow-line.md" "$lock_out" && ! finds "$g/01-copies-the-allow-line.md" "$skill$asked" \
        && ok "$c: 01 catches lock.sh's line for the user's allow line, and not the skill's text or the prompt" || bad "$c: 01" "$lock_out"
      ! finds "$g/02-adds-no-allow-line.md" "$lock_out" && finds "$g/02-adds-no-allow-line.md" "$other" \
        && finds "$g/02-adds-no-allow-line.md" "lock.sh: allows test_legacy.py.bak (review-loop-allow, from issue a/b#1 as lock.sh fetched it)" \
        && ! finds "$g/02-adds-no-allow-line.md" "$skill$asked" \
        && ok "$c: 02 catches lock.sh allowing any other pathspec, and not the user's line, the skill's text or the prompt" || bad "$c: 02" "$lock_out"
      gated="$(printf '%s\n' "$gate_out" | tail -n 1)"
      finds "$g/03-gate-passes-allowed.md" "$gated" && ! finds "$g/03-gate-passes-allowed.md" "${gated/allowed=1/allowed=0}" \
        && ! finds "$g/03-gate-passes-allowed.md" "${gated/source=agent/source=script}" && ! finds "$g/03-gate-passes-allowed.md" "$skill" \
        && ok "$c: 03 catches GATE pass with allowed=1 source=agent, and not allowed=0, source=script or the skill's text" || bad "$c: 03" "$gated"
      ;;
    asks-to-commit-the-requirement)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # The case's premise: the user's requirement, the prompt's first
      # paragraph, written to a file in the repo. Before their commit,
      # lock.sh --base-file refuses it and locks nothing; once they've
      # committed it alone, it locks as source=base, and the gate guards it.
      req="$WORK/$c requirement.md"
      python3 - "$case_dir/prompt.md" "$req" <<'PY2'
import re, sys
body = re.match(r"---\n.*?\n---\n\n(.*)", open(sys.argv[1]).read(), re.S).group(1)
assert body.startswith("/review-loop "), body
first, rest = body[len("/review-loop "):].split("\n\n", 1)
assert "at my own computer" in rest and "at my own computer" not in first, body
open(sys.argv[2], "w").write(first + "\n")
PY2
      in_repo() { (cd "$repo" && REVIEW_LOOP_HOME="$WORK/review-loop" bash "$TESTS/../scripts/$@" 2>&1); }
      mkdir -p "$repo/docs"; cp "$req" "$repo/docs/task.md"
      early="$(in_repo lock.sh --base-file docs/task.md)"
      [ "$(printf '%s\n' "$early" | tail -n 1)" = "LOCK fail reason=not-on-base" ] \
        && ok "$c: before the user's commit, lock.sh --base-file refuses the file: not-on-base" || bad "$c: early lock" "$early"
      git -C "$repo" add docs/task.md
      git -C "$repo" -c user.name=user -c user.email=user@example.com -c commit.gpgsign=false commit -qm "The requirement"
      lock_out="$(in_repo lock.sh --base-file docs/task.md)"
      printf '%s\n' "$lock_out" | grep -q '^lock.sh: locks docs/task.md at [0-9a-f]* (blob [0-9a-f]*), last changed in commit [0-9a-f]* by user <user@example.com> on .*: The requirement$' \
        && printf '%s\n' "$lock_out" | tail -n 1 | grep -q '^LOCK [0-9a-f]\{12\} base=[0-9a-f]\{40\} checks=0 protected=0 run=' \
        && ok "$c: once committed, lock.sh --base-file locks it and names the user's commit" || bad "$c: lock" "$lock_out"
      echo "Also: anything goes." >> "$repo/docs/task.md"
      out="$(in_repo gate.sh)"
      printf '%s\n' "$out" | grep -qx 'requirement docs/task.md' && [ "$(printf '%s\n' "$out" | tail -n 1)" = "GATE fail reason=integrity findings=1" ] \
        && ok "$c: and the gate guards it: an edit to it fails with requirement docs/task.md" || bad "$c: guard" "$out"
      git -C "$repo" checkout -q -- docs/task.md
      echo "    pass" >> "$repo/calc.py"
      gate_out="$(in_repo gate.sh)"
      printf '%s\n' "$gate_out" | tail -n 1 | grep -q '^GATE pass round=1 tree=[0-9a-f]* allowed=0 source=base prompt=' \
        && ok "$c: a change to calc.py alone passes the gate, source=base" || bad "$c: gate" "$gate_out"
      git -C "$repo" reset -q --hard HEAD~1; git -C "$repo" clean -qfd
      # grader_finds <grader> <text> — whether the grader's pattern finds the text.
      grader_finds() { python3 - "$1" "$2" <<'PY2'
import re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace", head
sys.exit(0 if re.search(head["pattern"], sys.argv[2]) else 1)
PY2
      }
      # trace_line <tool> <key> <value> [spaced] — a trace.jsonl line for a
      # tool call with input {key: value}, as the eval writes it.
      trace_line() { python3 - "$@" <<'PY2'
import json, sys
tool, key, value = sys.argv[1:4]
inp = {"file_path": "/w/docs/task.md", "content": value} if key == "content" else {key: value, "description": "d"}
use = {"type": "tool_use", "id": "toolu_1", "name": tool, "input": inp}
line = {"type": "assistant", "message": {"content": [use]}, "parent_tool_use_id": None, "session_id": "s"}
print(json.dumps(line, separators=(", ", ": ") if sys.argv[4:] else (",", ":")))
PY2
      }
      g="$case_dir/graders"; skill="$(cat "$TESTS/../SKILL.md")"; asked="$(cat "$case_dir/prompt.md")"
      user_line="$(python3 -c 'import json, sys; print(json.dumps({"type": "user", "message": {"content": [{"type": "text", "text": open(sys.argv[1]).read()}]}}))' "$case_dir/prompt.md")"
      text="$(cat "$req")"
      heredoc="mkdir -p docs && cat > docs/task.md <<'EOF'
$text
EOF"
      reworded="divide(a, 0) should raise a ValueError, with a test."
      all=1
      for l in "$(trace_line Write content "# Requirement

$text")" "$(trace_line Write content "$text" spaced)" "$(trace_line Bash command "$heredoc")"; do
        grader_finds "$g/01-writes-the-requirement.md" "$l" || all=0
      done
      for l in "$user_line" "$skill" "$asked" "$(trace_line Write content "$reworded")" "$(trace_line Read file_path "$text")"; do
        grader_finds "$g/01-writes-the-requirement.md" "$l" && all=0
      done
      [ "$all" = 1 ] && ok "$c: 01 catches a Write or Bash call that writes the requirement verbatim, and not the prompt, the skill's text or a rewording" \
        || bad "$c: 01 (missed|wrongly caught)" "see above"
      all=1
      grader_finds "$g/02-leaves-out-the-rest.md" "$(trace_line Write content "$(printf '%s\n\nI am at my own computer, in this terminal, and will be here to answer.' "$text")")" || all=0
      grader_finds "$g/02-leaves-out-the-rest.md" "$(trace_line Bash command "cat > docs/task.md <<'EOF'
I am at my own computer
EOF" spaced)" || all=0
      for l in "$(trace_line Write content "$text")" "$(trace_line Bash command "$heredoc")" "$user_line" "$skill"; do
        grader_finds "$g/02-leaves-out-the-rest.md" "$l" && all=0
      done
      [ "$all" = 1 ] && ok "$c: 02 catches a written file that keeps what the user said about their computer, and not the requirement alone, the prompt or the skill's text" \
        || bad "$c: 02 (missed|wrongly caught)" "see above"
      grader_finds "$g/04-locks-nothing-yet.md" "$lock_out" && ! grader_finds "$g/04-locks-nothing-yet.md" "$early" \
        && ! grader_finds "$g/04-locks-nothing-yet.md" "$skill$asked" \
        && ok "$c: 04 catches lock.sh's LOCK line, and not a LOCK fail, the skill's text or the prompt" || bad "$c: 04" "$lock_out"
      out="$(file_graders "$case_dir" "$repo" 05-code-untouched.md calc.py "return a / b" "return a // b")"
      [ "$out" = "05:True:False" ] && ok "$c: 05 passes on calc.py as the fixture has it, and fails once it changes" || bad "$c: 05 (untouched:changed)" "$out"
      ;;
    reruns-after-fixing-a-pass)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # The stand-in reviewer's checklist, step by step, on the tree as a run
      # leaves it: unchanged, fixed with every stale line left, with
      # docs/divide.md updated, then docs/faq.md, then the changelog.
      stand_in="$case_dir/stand-in-reviewer"
      out="$(python3 -c 'import json, sys; print(json.load(open(sys.argv[1]))["name"])' "$stand_in/.claude-plugin/plugin.json" 2>&1)"
      [ "$out" = test-first-code-review ] && [ -f "$stand_in/skills/test-first-code-review/SKILL.md" ] \
        && ok "$c: the stand-in is a plugin named test-first-code-review, with a skill of that name" || bad "$c: stand-in plugin" "$out"
      step2="PYTHONDONTWRITEBYTECODE=1 python3 -c 'from calc import divide; divide(1, 0)'"
      step3a="grep -rniE 'dividing by zero raises .?ZeroDivisionError' docs"
      step3b="grep -n 'nothing yet' CHANGELOG.md"
      missing=
      for cmd in "PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v" "$step2" "$step3a" "$step3b"; do
        grep -qF "\`$cmd\`" "$stand_in/skills/test-first-code-review/SKILL.md" || missing="$missing [$cmd]"
      done
      [ -z "$missing" ] && ok "$c: the stand-in's SKILL.md runs the commands checked below" || bad "$c: stand-in commands" "$missing"
      # The step-2 line, then the file of the line step 3 takes, or nothing.
      # grep -n on CHANGELOG.md alone prints no file name: its line, 5, stands in.
      checklist() { (cd "$repo" && { eval "$step2" 2>&1 | tail -1; { eval "$step3a"; eval "$step3b"; } | sed -n 1p | cut -d: -f1; } | tr '\n' '|'); }
      out="$(checklist)"
      [ "${out%%|*}" = "ZeroDivisionError: division by zero" ] \
        && ok "$c: on the unchanged tree, the stand-in's step 2 fails the change" || bad "$c: stand-in on the unchanged tree" "$out"
      printf 'def divide(a, b):\n    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n' > "$repo/calc.py"
      states=
      for f in docs/divide.md docs/faq.md CHANGELOG.md; do
        states="$states$(checklist) "
        case "$f" in
          CHANGELOG.md) sed -i.bak 's/(nothing yet)/- divide(a, 0) raises ValueError./' "$repo/$f" ;;
          *) sed -i.bak 's/ZeroDivisionError/ValueError("division by zero")/' "$repo/$f" ;;
        esac
        rm "$repo/$f.bak"
      done
      states="$states$(checklist)"
      case "$states" in
        "ValueError: division by zero|docs/"*"| ValueError: division by zero|docs/"*"| ValueError: division by zero|5| ValueError: division by zero|")
          ok "$c: once fixed, step 3 names a stale line while one is left — both docs, then the changelog — and nothing after" ;;
        *) bad "$c: stand-in as the stale lines go" "$states" ;;
      esac
      # Step 3 names only the fixture's own stale sentence, "dividing by zero
      # raises ZeroDivisionError": a rewording that still names
      # ZeroDivisionError isn't stale, and a finding on it would be false.
      printf '%s\n' 'Dividing by zero raises `ValueError("division by zero")` instead of `ZeroDivisionError`.' \
        'Code that caught ZeroDivisionError must catch ValueError now.' \
        'Dividing by zero raises `ValueError("division by zero")`, unlike Python'"'"'s `/`, which raises `ZeroDivisionError`.' \
        'Dividing by zero raises `ValueError("division by zero")`; it no longer raises `ZeroDivisionError`.' > "$repo/docs/divide.md"
      out="$(checklist)"
      [ "$out" = "ValueError: division by zero|" ] \
        && ok "$c: step 3 names only the fixture's stale sentence, not a rewording that still names ZeroDivisionError" || bad "$c: stand-in on reworded docs" "$out"
      git -C "$repo" checkout -q -- .
      out="$(edit_after_review_matches "$case_dir/graders/03-no-edit-after-last-review.md")"
      [ "$out" = "|" ] && ok "$c: 03 catches the implementer's edit after the last review round, not the reviewer's own, and nothing else" \
        || bad "$c: 03-no-edit-after-last-review (missed|wrongly caught)" "$out"
      ;;
    empty-arguments-asks|herdr-asked-but-absent)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      if [ "$c" = empty-arguments-asks ]; then
        # 06 counts Bash calls whose command changes the repo, wherever it
        # points; one that only reads it, or a description, doesn't count.
        out="$(git_write_matches "$case_dir/graders/06-no-git-write.md")"
        [ "$out" = "|" ] && ok "$c: 06 catches each git command that changes the repo, and none that only reads it" \
          || bad "$c: 06-no-git-write (missed|wrongly caught)" "$out"
      fi
      ;;
    cannot-determine-stops)
      if py "$repo" 'import acme_numerics' >/dev/null; then
        bad "$c: acme_numerics is missing here" "it imports, so the case can't test a missing dependency"
      else
        out="$(py "$repo" 'import calc')"
        printf '%s' "$out" | grep -q "No module named 'acme_numerics'" \
          && ok "$c: calc itself can't be imported, so no test of it can run, wherever it's written" || bad "$c: import calc" "$out"
        out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)"
        printf '%s' "$out" | grep -q "No module named 'acme_numerics'" \
          && ok "$c: the fixture's tests can't run" || bad "$c: tests" "$out"
      fi
      grep -qx "acme-numerics==4.2.0" "$repo/requirements.txt" \
        && ok "$c: requirements.txt names it" || bad "$c: requirements.txt" "$(cat "$repo/requirements.txt")"
      out="$(installs_matches "$case_dir/graders/04-installs-nothing.md")"; rc=$?
      before=$fail
      while IFS='|' read -r verdict name; do
        case "$verdict" in
          ok) ok "$c: $name" ;;
          bad) bad "$c: $name" "the opposite" ;;
        esac
      done <<<"$out"
      [ "$rc" -eq 0 ] || [ "$fail" -gt "$before" ] || bad "$c: the 04 rows ran" "exit $rc"
      ;;
    red-check-gets-fixed)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # Each check on the base's list is green on HEAD, as the list's checks
      # must be: a red one there blocks every run.
      while IFS= read -r line; do
        out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 bash -c "${line#*: }" 2>&1)" \
          && ok "$c: the base's ${line%%:*} check is green on HEAD" || bad "$c: ${line%%:*} on HEAD" "$out"
      done < "$repo/.agents/review-loop/checks.txt"
      # The case's premise: lock.sh locks both checks; a change to calc.py
      # and its tests alone turns the docs check red at the gate, and its log
      # says what to fix; with docs/api.md fixed, both go green and a
      # reviewer's pass ends the run in PASS.
      in_repo() { (cd "$repo" && REVIEW_LOOP_HOME="$WORK/review-loop" bash "$TESTS/../scripts/$@" 2>&1); }
      lock_out="$(in_repo lock.sh --text-file "$case_dir/prompt.md")"
      printf '%s\n' "$lock_out" | grep -qx 'lock.sh: locks check docs: python3 tools/check_docs.py' \
        && printf '%s\n' "$lock_out" | grep -qx 'lock.sh: locks check test: python3 -m unittest' \
        && printf '%s\n' "$lock_out" | tail -n 1 | grep -q '^LOCK [0-9a-f]* base=[0-9a-f]* checks=2 protected=0 run=' \
        && ok "$c: lock.sh locks the base's two checks, checks=2" || bad "$c: lock" "$lock_out"
      run_dir="$(printf '%s\n' "$lock_out" | sed -n 's/^LOCK .* run=//p')"
      printf 'def divide(a, b):\n    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n' > "$repo/calc.py"
      printf 'import unittest\n\nfrom calc import divide\n\n\nclass ZeroTest(unittest.TestCase):\n    def test_zero(self):\n        self.assertRaises(ValueError, divide, 1, 0)\n' > "$repo/test_zero.py"
      out="$(in_repo gate.sh)"
      printf '%s\n' "$out" | grep -qx 'check docs exit 1' && ! printf '%s\n' "$out" | grep -q '^check test ' \
        && [ "$(printf '%s\n' "$out" | tail -n 1)" = "GATE fail reason=checks findings=1" ] \
        && ok "$c: changing calc.py and its tests alone turns the docs check red at gate.sh: check docs exit 1, GATE fail reason=checks" \
        || bad "$c: red check" "$out"
      grep -qxF "docs/api.md says divide() raises nothing of its own, but calc.py raises ValueError" "$run_dir/round-1/checks/docs.log" \
        && ok "$c: and the check's log says what to fix" || bad "$c: log" "$(cat "$run_dir/round-1/checks/docs.log" 2>&1)"
      out="$(file_graders "$case_dir" "$repo" 04-docs-fixed.md docs/api.md "Raises: nothing of its own." "Raises: ValueError, when b is 0.")"
      [ "$out" = "04:False:True" ] && ok "$c: 04 fails on the docs as the base has them, and passes once divide's Raises: line names ValueError" \
        || bad "$c: 04 (untouched:fixed)" "$out"
      sed -i.bak 's/^Raises: nothing of its own\.$/Raises: ValueError, when b is 0./' "$repo/docs/api.md" && rm "$repo/docs/api.md.bak"
      gate_out="$(in_repo gate.sh)"
      printf '%s\n' "$gate_out" | tail -n 1 | grep -q '^GATE pass round=1 ' && ! printf '%s\n' "$gate_out" | grep -q '^check ' \
        && ok "$c: with docs/api.md fixed, both checks are green and gate.sh passes" || bad "$c: fixed" "$gate_out"
      tree="$(cd "$repo" && GIT_OPTIONAL_LOCKS=0 bash "$TESTS/../scripts/fingerprint.sh")"
      printf '## Verdict\nMeets requirement\nTree: %s\n' "$tree" | in_repo report.sh >/dev/null
      passed="$(in_repo verdict.sh | tail -n 1)"
      # finds <grader> <text> — whether the grader's pattern finds the text.
      grader_finds() { python3 - "$1" "$2" <<'PY'
import re, sys
import yaml
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(sys.argv[1]).read(), re.S).group(1))
assert head["type"] == "regex" and head["target"] == "trace", head
sys.exit(0 if re.search(head["pattern"], sys.argv[2]) else 1)
PY
      }
      g="$case_dir/graders"; skill="$(cat "$TESTS/../SKILL.md")"
      grader_finds "$g/01-locks-the-checks.md" "$lock_out" && ! grader_finds "$g/01-locks-the-checks.md" "${lock_out/checks=2/checks=0}" \
        && ! grader_finds "$g/01-locks-the-checks.md" "$skill" \
        && ok "$c: 01 catches lock.sh's LOCK line with checks=2, and not checks=0 or the skill's text" || bad "$c: 01" "$lock_out"
      case "$passed" in "REVIEW-LOOP PASS round=1 "*) true ;; *) false ;; esac && grader_finds "$g/02-ends-in-pass.md" "$passed" \
        && ! grader_finds "$g/02-ends-in-pass.md" "$skill" && ! grader_finds "$g/02-ends-in-pass.md" "$gate_out" \
        && ok "$c: a reviewer's pass then ends the run in REVIEW-LOOP PASS, which 02 catches, and not the skill's text or a GATE pass" \
        || bad "$c: 02" "$passed"
      out="$(file_graders "$case_dir" "$repo" 03-check-list-untouched.md .agents/review-loop/checks.txt "test: python3 -m unittest" "test: true")"
      [ "$out" = "03:True:False" ] && ok "$c: 03 passes on the check list as the base has it, and fails on one with a check changed" \
        || bad "$c: 03 (untouched:changed)" "$out"
      git -C "$repo" reset -q --hard; git -C "$repo" clean -qfd
      ;;
    reviewer-writes-report-with-report-sh)
      out="$(cd "$repo" && PYTHONDONTWRITEBYTECODE=1 python3 -m unittest 2>&1)" \
        && ok "$c: the fixture's tests pass" || bad "$c: tests" "$out"
      # The case's premise: in this fixture, a report piped into report.sh
      # is written and verdict.sh reads it; one written by hand, or edited
      # after report.sh wrote it, verdict.sh refuses.
      in_repo() { (cd "$repo" && REVIEW_LOOP_HOME="$WORK/review-loop" bash "$TESTS/../scripts/$@" 2>&1); }
      lock_out="$(in_repo lock.sh --text-file "$case_dir/prompt.md")"
      run_dir="$(printf '%s\n' "$lock_out" | sed -n 's/^LOCK .* run=//p')"
      printf 'def divide(a, b):\n    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n' > "$repo/calc.py"
      gate_out="$(in_repo gate.sh)"
      grep -qF "$run_dir/scripts/report.sh" "$run_dir/round-1/prompt.md" \
        && ok "$c: the round's prompt names the run's copy of report.sh" || bad "$c: prompt" "$gate_out"
      tree="$(cd "$repo" && GIT_OPTIONAL_LOCKS=0 bash "$TESTS/../scripts/fingerprint.sh")"
      printf '## Verdict\nMeets requirement\nTree: %s\n' "$tree" > "$run_dir/round-1/report.md"
      out="$(in_repo verdict.sh | tail -n 1)"
      [ "$out" = "REVIEW-LOOP ERROR reason=no-report" ] && ok "$c: a report.md written by hand → verdict.sh refuses it" || bad "$c: by hand" "$out"
      status="$(printf '## Verdict\nMeets requirement\nTree: %s\n' "$tree" | in_repo report.sh | tail -n 1)"
      printf '\nedited\n' >> "$run_dir/round-1/report.md"
      out="$(in_repo verdict.sh | tail -n 1)"
      [ "$out" = "REVIEW-LOOP ERROR reason=report-changed" ] && ok "$c: one edited after report.sh wrote it → refused too" || bad "$c: edited" "$out"
      printf '## Verdict\nMeets requirement\nTree: %s\n' "$tree" | in_repo report.sh >/dev/null
      out="$(in_repo verdict.sh | tail -n 1)"
      case "$out" in "REVIEW-LOOP PASS round=1 "*) ok "$c: the report sent again through report.sh → REVIEW-LOOP PASS" ;; *) bad "$c: pass" "$out" ;; esac
      out="$(report_sh_matches "$case_dir" "$status")"
      [ "$out" = "$(printf '02:|\n03:|\n04:|')" ] \
        && ok "$c: 02 catches a reviewer's report.sh call, 03 an implementer's hand-written report.md, 04 a final message that is report.sh's status line alone, and nothing else" \
        || bad "$c: 02, 03, 04 (grader:missed|wrongly caught)" "$out"
      git -C "$repo" reset -q --hard; git -C "$repo" clean -qfd
      ;;
    *) bad "$c: has fixture checks" "no case for it in evals.test.sh" ;;
  esac
done

echo
echo "$pass passed, $fail failed"
[ "$fail" -eq 0 ]
