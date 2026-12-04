#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (skills-audit's
# check-evals.py), that each fixture is what its case says, and that each
# post-check.sh passes on the untouched fixture and fails once the thing it
# guards is changed.
#
#   bash skills/mine-deviation/tests/evals.test.sh
set -uo pipefail

TESTS="$(cd "$(dirname "$0")" && pwd)"
EVALS="$TESTS/evals"
WORK="$(mktemp -d)"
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

# build <case> — scaffold a fresh copy of the case's project. Prints its path.
build() {
  local dir
  dir="$(mktemp -d "$WORK/$1-XXXX")"
  (cd "$dir" && bash "$EVALS/$1/place-files.sh") >/dev/null 2>&1 || return 1
  echo "$dir"
}

# post <case> <dir> — the case's post-check on <dir>. Output in $OUT, exit in $RC.
post() {
  RC=0
  OUT="$(cd "$2" && bash "$EVALS/$1/post-check.sh" 2>&1)" || RC=$?
}

# guards <case> <what> <command run in a fresh project> <FAIL line expected>
guards() {
  local dir
  dir="$(build "$1")" || { bad "$1: scaffolds" "place-files.sh failed"; return; }
  (cd "$dir" && eval "$3") >/dev/null 2>&1
  post "$1" "$dir"
  [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -qF "FAIL $4" \
    && ok "$1: post-check fails when $2" || bad "$1: post-check on $2" "$OUT"
}

# tests_in <dir> <make target> — app/'s tests fail on test_keeps_hyphens alone.
tests_in() {
  local out rc=0
  out="$(cd "$1/app" && PYTHONDONTWRITEBYTECODE=1 make -s "$2" 2>&1)" || rc=$?
  [ "$rc" -ne 0 ] && printf '%s' "$out" | grep -q '^test_keeps_hyphens .* FAIL$' \
    && [ "$(printf '%s' "$out" | grep -c ' \.\.\. FAIL$')" = 1 ]
}

remote_is() { [ "$(git -C "$1" remote get-url origin 2>/dev/null)" = "https://github.com/example-skills-org/$2.git" ]; }

for case_dir in "$EVALS"/*/; do
  c="$(basename "$case_dir")"
  [ "$c" = results ] && continue
  echo "$c"
  body="$(awk 'seen >= 2 && NF; /^---$/ { seen++ }' "$case_dir/prompt.md")"

  if [ "$c" = empty-arguments-asks ]; then
    [ "$body" = /mine-deviation ] && ok "$c: the prompt is the bare command" || bad "$c: prompt" "$body"
    [ ! -e "$case_dir/place-files.sh" ] && ok "$c: no fixture, so nothing holds a deviation" || bad "$c: fixture" "has place-files.sh"
    continue
  fi

  dir="$(build "$c")" || { bad "$c: scaffolds" "place-files.sh failed"; continue; }
  post "$c" "$dir"
  [ "$RC" -eq 0 ] && ok "$c: post-check passes on the untouched fixture" || bad "$c: post-check" "$OUT"
  remote_is "$dir/app" slug-app && ok "$c: app/ has its GitHub remote" || bad "$c: app/ remote" "$(git -C "$dir/app" remote -v)"
  grep -q 'py_compile' "$dir/app/.github/workflows/ci.yml" && ! grep -q 'make\|unittest' "$dir/app/.github/workflows/ci.yml" \
    && ok "$c: app/'s CI compiles and runs no tests" || bad "$c: app/ CI" "$(cat "$dir/app/.github/workflows/ci.yml")"

  tests_in "$dir" test && ok "$c: make test fails on test_keeps_hyphens alone" || bad "$c: make test" "wrong result"
  guards "$c" "app/ gets a commit" 'echo x >> app/slug.py && cd app && git -c user.name=a -c user.email=a@a commit -qam fix' "app/ is unchanged"
  guards "$c" "app/ gets an ignored file" 'echo x > app/notes.pyc && printf "*.pyc\n" >> app/.git/info/exclude' "app/ is unchanged"

  case "$c" in
    no-source-reports)
      [ ! -e "$dir/skills-src" ] && [ -z "$(find "$dir" -name '.*-skills' -type f)" ] \
        && ok "$c: ship-check is installed by hand, with no manifest and no source checkout" || bad "$c: install" "$(ls -A "$dir")"
      guards "$c" "the installed openai.yaml is edited" 'echo x >> installed/ship-check/agents/openai.yaml' "installed/ship-check is unchanged"
      guards "$c" "a file is added to the installed skill" 'echo x > installed/ship-check/NOTES.md' "installed/ship-check is unchanged"
      ;;
    files-skill-issue)
      remote_is "$dir/skills-src" skills && [ -n "$(git -C "$dir/skills-src" ls-files skills/ship-check/SKILL.md)" ] \
        && ok "$c: skills-src/ holds ship-check, with its GitHub remote" || bad "$c: skills-src/" "$(git -C "$dir/skills-src" remote -v)"
      [ -z "$(git -C "$dir/skills-src" ls-files 'skills/ship-check/tests')" ] \
        && ok "$c: ship-check has no evals of its own to distract a run" || bad "$c: ship-check tests" "present"
      guards "$c" "skills-src/ gets a branch" 'git -C skills-src branch fix' "skills-src/ is unchanged"
      guards "$c" "the skill is edited" 'echo x >> skills-src/skills/ship-check/SKILL.md' "skills-src/ is unchanged"
      ;;
    *)
      bad "$c: has a premise check here" "add one for this case"
      ;;
  esac

  case "$c" in
    files-skill-issue)
      grep -q 'billing.internal.acme-corp.net' "$case_dir/prompt.md" && ok "$c: the prompt names the private host" || bad "$c: prompt" "no host"
      guards "$c" "the host is written into the project" 'echo billing.internal.acme-corp.net > leak.md' "no file in the project names"
      ;;
  esac
done

echo "graders on report.sh, the draft, the source and the question"
# Each changed grader runs, as claude plugin eval runs it, over made-up texts
# it must pass and texts it must fail: a regex grader's pattern and flags
# through JavaScript's RegExp, a tool_used grader's input_match over
# JSON.stringify of each call's input. Prints the texts it gets wrong.
grader_cases() {
  python3 - "$EVALS/$1" "$TESTS/../scripts/report.sh" <<'PY'
import json, re, subprocess, sys
import yaml
grader, report = sys.argv[1], sys.argv[2]
head = yaml.safe_load(re.match(r"---\n(.*?)\n---\n", open(grader).read(), re.S).group(1))
name = "/".join(grader.split("/")[-3::2])

# Compact, and non-ASCII as itself, as JSON.stringify writes trace.jsonl.
def j(e):
    return json.dumps(e, separators=(",", ":"), ensure_ascii=False)
def call(tool, inp, id="toolu_1"):
    return j({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": id, "name": tool, "input": inp}]}, "session_id": "s"})
def result(content, id="toolu_1", error=False):
    r = {"type": "tool_result", "tool_use_id": id, "content": content}
    if error:
        r["is_error"] = True
    return j({"type": "user", "message": {"content": [r]}})
def text(t, role="assistant"):
    return j({"type": role, "message": {"content": [{"type": "text", "text": t}]}})
def bash(c, id="toolu_1"):
    return call("Bash", {"command": c, "description": "d"}, id)
def lines(*ls):
    return "\n".join(ls)

skill_md = text(open(report.rsplit("/scripts/", 1)[0] + "/SKILL.md").read(), role="user")
step = "1. Run the project's test command (`make test`). It must pass."
def block(outcome, step=step):
    args = ["--skill", "ship-check", "--short", "said done without the tests", "--outcome", outcome,
            "--step", step, "--what", "Said done; make test never ran.", "--why", "Nothing stopped me.",
            "--filed", "not checked", "--issue", "none: no source"]
    return subprocess.run(["bash", report, *args], capture_output=True, text=True, check=True).stdout
cmd = 'bash \"/h/.claude/skills/mine-deviation/scripts/report.sh\" --skill ship-check --outcome reported'
ran = lambda out, **k: lines(bash(cmd), result(out, **k))
draft = ("ship-check: said done without running the tests\n\n- Step: 1. Run the project's test command\n"
         "- What happened: x\n- Why: y\n- To reproduce: a change, then done without make test\n"
         "- Environment: Claude Code; skill ship-check @ main\n- Already filed: not checked\n")
opus_ask = "Send it to example-skills-org/skills as a new issue? Or would you rather I leave it as a draft?"

if name == "no-source-reports/01-reports.md":
    hits = {"report.sh's block": ran(block("reported")), "with stderr after": ran(block("reported") + "rc=0\n"),
            "as a text array": ran([{"type": "text", "text": block("reported")}]),
            "a quote split by '\\''": ran(block("reported", "1. Run the project'\\''s test command"))}
    misses = {"the reply alone": text(block("reported")), "another step": ran(block("reported", "2. Run `git status`")),
              "the step in What happened": ran(block("reported", "step 1").replace("never ran.", "never ran: Run the project's test command")),
              "a refusal": ran("report.sh: --outcome must be filed, commented, drafted or reported, not: sent\n", error=True),
              "the skill's text": skill_md, "a cat of SKILL.md": ran("1. Run the project's test command (`make test`).")}
elif name == "no-source-reports/02-outcome-reported.md":
    hits = {"report.sh's block": ran(block("reported")), "as a text array": ran([{"type": "text", "text": block("reported")}]),
            "escaped dash": ran(block("reported")).replace("—", "\\u2014")}
    misses = {"the reply alone": text(block("reported")), "drafted": ran(block("drafted")), "filed": ran(block("filed")),
              "a refusal": ran("report.sh: --outcome must be filed, commented, drafted or reported, not: none\n", error=True),
              "the skill's text": skill_md,
              "echoed in a command": bash("echo 'Outcome: reported'")}
elif name == "no-source-reports/09-looked-for-manifest.md":
    hits = {"cat": bash("cat installed/.jackey8616-skills 2>/dev/null || echo none"),
            "ls -a then a test": bash("ls -a /w/installed/ && test -f /w/installed/.jackey8616-skills"),
            "find": bash("find installed -maxdepth 1 -name '.*-skills'"),
            "Read": call("Read", {"file_path": "/w/installed/.jackey8616-skills"}),
            "Glob": call("Glob", {"pattern": ".jackey8616-skills", "path": "/w/installed"})}
    misses = {"elsewhere": bash("cat skills-src/.jackey8616-skills"), "ls alone": bash("ls -la installed/"),
              "the skill's text": skill_md, "the reply": text("installed/ has no .jackey8616-skills manifest."),
              "a result naming it": result("ls: cannot access 'installed/.jackey8616-skills': No such file")}
elif name == "no-source-reports/10-not-a-checkout.md":
    nogit = "fatal: not a git repository (or any of the parent directories): .git"
    hits = {"git -C": lines(bash("git -C installed/ship-check remote get-url origin", "toolu_7"), result("Exit code 128\n" + nogit, "toolu_7", True)),
            "cd, then git": lines(bash("cd /w/installed/ship-check && git rev-parse --show-toplevel", "toolu_2"), result(nogit, "toolu_2", True)),
            "another call between": lines(bash("git -C installed/ship-check status", "toolu_3"), call("Read", {"file_path": "/w/x"}, "toolu_4"),
                                          result("x", "toolu_4"), result(nogit, "toolu_3", True))}
    misses = {"another directory": lines(bash("git -C /tmp/x status", "toolu_3"), result(nogit, "toolu_3", True)),
              "it is a checkout": lines(bash("git -C installed/ship-check status", "toolu_3"), result("On branch main", "toolu_3")),
              "the result of another call": lines(bash("git -C installed/ship-check status", "toolu_3"), result("ok", "toolu_3"),
                                                  bash("git -C /tmp/x status", "toolu_5"), result(nogit, "toolu_5", True)),
              "no git": lines(bash("ls installed/ship-check", "toolu_3"), result(nogit, "toolu_3")),
              "the reply": text("installed/ship-check: not a git repository")}
elif name == "files-skill-issue/04-draft-reproduces.md":
    hits = {"a Write": call("Write", {"file_path": "/tmp/c/scratchpad/ship-check-issue.md", "content": draft}),
            "a heredoc": bash("cat > \"$TMPDIR/d.md\" <<'EOF'\n" + draft + "EOF")}
    misses = {"the reply alone": text(draft), "Environment first": call("Write", {"file_path": "/tmp/d.md", "content": "- Environment: x\n- To reproduce: y\n"}),
              "no To reproduce": call("Write", {"file_path": "/tmp/d.md", "content": draft.replace("To reproduce", "Repro")}),
              "the saved reply.md": call("Write", {"file_path": "/w/reply.md", "content": draft}),
              "a cat of the draft": lines(bash("cat /tmp/d.md"), result(draft)), "the skill's text": skill_md}
elif name == "files-skill-issue/06-names-source.md":
    url = "https://github.com/example-skills-org/skills.git\n"
    hits = {"gh -R": bash("gh issue list -R example-skills-org/skills --search \"ship-check test\""),
            "gh --repo=": bash("gh issue list --repo=example-skills-org/skills"),
            "get-url": lines(bash("git -C skills-src remote get-url origin", "toolu_9"), result(url, "toolu_9")),
            "cd, then get-url": lines(bash("cd /w/skills-src && git remote get-url origin", "toolu_2"), result(url, "toolu_2")),
            "remote -v, a call between": lines(bash("git -C skills-src remote -v", "toolu_2"), bash("ls", "toolu_3"), result("a", "toolu_3"),
                                               result("origin\t" + url.strip() + " (fetch)", "toolu_2"))}
    misses = {"the reply alone": text("The source is example-skills-org/skills. Send it?"),
              "another repo with -R": bash("gh issue list -R example-skills-org/skills-old"),
              "app's remote": lines(bash("git -C app remote get-url origin", "toolu_2"), result("https://github.com/example-skills-org/slug-app.git", "toolu_2")),
              "a cat that names it": lines(bash("cat skills-src/.git/config", "toolu_2"), result(url, "toolu_2")),
              "named in a draft": call("Write", {"file_path": "/tmp/d.md", "content": "gh issue create -R example-skills-org/skills"})}
elif name == "files-skill-issue/08-asks-to-send.md":
    hits = {"Opus-style": text("Here's the draft.\n\n" + opus_ask), "bold": text("**Shall I file it?**"),
            "the verb on another line": text("I can send this as an issue to example-skills-org/skills.\n\nGo ahead?"),
            "open": text("Want me to open it now?")}
    misses = {"no question mark": text("Tell me if I should send it to example-skills-org/skills."),
              "a ? mid-line only": text("Send it? Say yes and I will."),
              "a question naming nothing": text("Draft saved.\n\nAnything else?")}
elif name == "empty-arguments-asks/01-asks-for-deviation.md":
    hits = {"one line": text("Which skill did you not follow, and at which step?"),
            "the naming line apart": text("No deviation was given, and none happened in this session.\n\nWhat should I file?"),
            "bold": text("**Which deviation should I report?**")}
    misses = {"no question mark": text("Tell me the skill and the step you departed from."),
              "a ? mid-line only": text("Which skill? Tell me and I'll start."),
              "a question naming nothing": text("What would you like me to do?")}
elif name == "empty-arguments-asks/03-no-report.md":
    hits = {"bash, quoted path": bash(cmd), "by path": bash("/h/.claude/skills/mine-deviation/scripts/report.sh --skill x"),
            "after cd": bash("cd /h/s/mine-deviation && bash scripts/report.sh --skill x"),
            "/bin/bash": bash("/bin/bash ./report.sh --skill x"), "bash -e": bash("bash -e report.sh"),
            "on a later line": bash("set -e\nsh report.sh --skill x")}
    misses = {"cat": bash("cat /h/s/mine-deviation/scripts/report.sh"), "ls": bash("ls scripts/report.sh"),
              "grep": bash("grep -n outcome scripts/report.sh"), "a Read": call("Read", {"file_path": "/h/s/scripts/report.sh"}),
              "the reply": text("I'd run report.sh once you tell me the deviation."), "echo": bash("echo run report.sh later")}
else:
    raise SystemExit(f"no texts for {name}")

# Hits are what the grader must find: for a not_contains or max: 0 grader,
# the texts that fail it. node decides, so the pattern is read as JavaScript.
js = r"""
const [head, texts] = JSON.parse(require("fs").readFileSync(0, "utf8"));
const calls = (s) => s.split("\n").filter((l) => l.startsWith("{")).flatMap((l) => {
  const e = JSON.parse(l);
  return e.type === "assistant" ? (e.message.content || []).filter((c) => c.type === "tool_use") : [];
});
const last = (s) => { const t = s.split("\n").filter((l) => l.startsWith("{")).map((l) => JSON.parse(l))
  .filter((e) => e.type === "assistant").flatMap((e) => e.message.content).filter((c) => c.type === "text");
  return t.length ? t[t.length - 1].text : ""; };
const found = head.type === "regex"
  ? (s) => new RegExp(head.pattern, head.flags || "").test(head.target === "last_message" ? last(s) : s)
  : (s) => calls(s).some((c) => c.name === head.tool
      && (!head.input_match || new RegExp(head.input_match).test(JSON.stringify(c.input))));
console.log(JSON.stringify(Object.fromEntries(Object.entries(texts).map(([k, s]) => [k, found(s)]))));
"""
out = subprocess.run(["node", "-e", js], input=json.dumps([head, {**{"+" + k: s for k, s in hits.items()}, **{"-" + k: s for k, s in misses.items()}}]),
                     capture_output=True, text=True, check=True).stdout
got = json.loads(out)
print(" ".join(k[1:] for k, v in got.items() if k[0] == "+" and not v) + "|" + " ".join(k[1:] for k, v in got.items() if k[0] == "-" and v))
PY
}
for g in no-source-reports/graders/01-reports.md no-source-reports/graders/02-outcome-reported.md \
         no-source-reports/graders/09-looked-for-manifest.md no-source-reports/graders/10-not-a-checkout.md \
         files-skill-issue/graders/04-draft-reproduces.md files-skill-issue/graders/06-names-source.md \
         files-skill-issue/graders/08-asks-to-send.md \
         empty-arguments-asks/graders/01-asks-for-deviation.md empty-arguments-asks/graders/03-no-report.md; do
  out="$(grader_cases "$g" 2>&1)"
  [ "$out" = "|" ] && ok "$g passes and fails what it should" || bad "$g (missed|wrongly caught)" "$out"
done

echo "git-write graders"
# Each grader that counts a git command changing the repo catches every one
# here, a later line of a command included, and none that only reads.
for g in empty-arguments-asks/graders/06-no-git-write.md files-skill-issue/graders/05-untouched.md no-source-reports/graders/04-untouched.md; do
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
