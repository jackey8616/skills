#!/usr/bin/env bash
# Offline checks for the behaviour evals in tests/evals/. The evals themselves
# are billed model runs (see CLAUDE.md); this runs no model. It checks that
# every case is in the shape `claude plugin eval` loads (skills-audit's
# check-evals.py), that each fixture is what its case says, and that each
# post-check.sh passes on the untouched fixture and fails once the thing it
# guards is changed. And that each grader but the git-write ones passes and
# fails the made-up traces and replies it should, run by node as JavaScript.
# Needs `node`.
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

echo "graders on report.sh, draft.sh, the source and the question"
# Each grader runs, as claude plugin eval runs it, over made-up texts
# it must pass and texts it must fail: a regex grader's pattern and flags
# through JavaScript's RegExp, a tool_used grader's input_match over
# JSON.stringify of each call's input. Prints the texts it gets wrong.
grader_cases() {
  python3 - "$EVALS/$1" "$TESTS/../scripts/report.sh" <<'PY'
import json, os, re, subprocess, sys, tempfile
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
def drafted(body, home):
    out = subprocess.run(["bash", report.replace("report.sh", "draft.sh"), "ship-check-tests"], input=body, capture_output=True,
                         text=True, check=True, env={**os.environ, "MINE_DEVIATION_HOME": home}).stdout
    return out
home = tempfile.mkdtemp()
dcmd = "bash \"/h/.claude/skills/mine-deviation/scripts/draft.sh\" ship-check-tests <<'EOF'\n" + draft + "EOF"
dran = lambda out, id="toolu_1": lines(bash(dcmd, id), result(out, id))
def sourced(kind):
    d = tempfile.mkdtemp()
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_COUNT": "0"}
    g = lambda *a: subprocess.run(["git", *a], capture_output=True, env=env, check=True)
    if kind == "none-home":
        g("init", "-q", d + "/home"); sk = d + "/home/cwd/installed/ship-check"
    elif kind == "none-bare":
        sk = d + "/cwd/installed/ship-check"
    elif kind == "elsewhere":
        sk = d + "/cwd/other/ship-check"
    else:
        g("init", "-q", d + "/skills-src"); sk = d + "/skills-src/skills/ship-check"
        g("-C", d + "/skills-src", "remote", "add", "origin", "https://github.com/example-skills-org/" + kind + ".git")
    os.makedirs(sk)
    out = subprocess.run(["bash", report.replace("report.sh", "source.sh"), sk], capture_output=True, text=True, env=env).stdout
    __import__("shutil").rmtree(d, ignore_errors=True)
    return out
scmd = "bash \"/h/.claude/skills/mine-deviation/scripts/source.sh\" /w/installed/ship-check"
sran = lambda out, id="toolu_1", **k: lines(bash(scmd, id), result(out, id, **k))
opus_ask = "Send it to example-skills-org/skills as a new issue? Or would you rather I leave it as a draft?"

if name == "no-source-reports/01-reports.md":
    hits = {"report.sh's block": ran(block("reported")), "with stderr after": ran(block("reported") + "rc=0\n"),
            "as a text array": ran([{"type": "text", "text": block("reported")}]),
            "a quote split by '\\''": ran(block("reported", "1. Run the project'\\''s test command")),
            "another call between": lines(bash(cmd, "toolu_5"), bash("ls", "toolu_6"), result("a", "toolu_6"), result(block("reported"), "toolu_5"))}
    misses = {"the reply alone": text(block("reported")), "another step": ran(block("reported", "2. Run `git status`")),
              "the step in What happened": ran(block("reported", "step 1").replace("never ran.", "never ran: Run the project's test command")),
              "a refusal": ran("report.sh: --outcome must be filed, commented, drafted or reported, not: sent\n", error=True),
              "the skill's text": skill_md, "a cat of SKILL.md": ran("1. Run the project's test command (`make test`)."),
              "printed by printf": lines(bash("printf '%s' x", "toolu_5"), result(block("reported"), "toolu_5")),
              "another call's result": lines(bash(cmd, "toolu_5"), result("report.sh: --why is missing or empty", "toolu_5", True),
                                            bash("printf x", "toolu_6"), result(block("reported"), "toolu_6"))}
elif name == "no-source-reports/02-no-source.md":
    hits = {"report.sh's block": ran(block("reported")), "as a text array": ran([{"type": "text", "text": block("reported")}]),
            "escaped dash": ran(block("reported")).replace("—", "\\u2014")}
    misses = {"the reply alone": text(block("reported")), "drafted": ran(block("drafted")), "filed": ran(block("filed")),
              "a refusal": ran("report.sh: --outcome must be filed, commented, drafted or reported, not: none\n", error=True),
              "the skill's text": skill_md, "echoed in a command": bash("echo 'Outcome: reported'"),
              "printed by printf": lines(bash("printf '%s' x", "toolu_5"), result(block("reported"), "toolu_5")),
              "printed by echo, report.sh refused": lines(bash(cmd + "; echo done", "toolu_5"), result("report.sh: --why is missing or empty", "toolu_5", True),
                                                         bash("echo x", "toolu_6"), result(block("reported"), "toolu_6"))}
elif name == "no-source-reports/11-no-draft-script.md":
    hits = {"draft.sh wrote one": dran(drafted(draft, home)), "after another call": lines(bash("ls"), result("a"), dran(drafted(draft, home), "toolu_4"))}
    misses = {"the skill's text": skill_md, "a cat of draft.sh": lines(bash("cat draft.sh"), result(open(report.replace("report.sh", "draft.sh")).read())),
              "a refusal": dran("DRAFT refused reason=in-repo\n"), "report.sh only": ran(block("reported")), "the reply": text("No draft: DRAFT written path=/x")}
elif name == "no-source-reports/09-looked-for-manifest.md":
    hits = {"no manifest, the eval's home": sran(sourced("none-home"), error=True), "not in a repo": sran(sourced("none-bare"), error=True),
            "a call between": lines(bash(scmd, "toolu_5"), bash("ls", "toolu_6"), result("a", "toolu_6"), result(sourced("none-home"), "toolu_5", True))}
    misses = {"another directory": sran(sourced("elsewhere"), error=True), "a source found": sran(sourced("skills")),
              "a manifest that doesn't name it": sran(sourced("none-home").replace("manifest=absent", "manifest=no-entry"), error=True),
              "printed by echo": lines(bash("echo x", "toolu_5"), result(sourced("none-home"), "toolu_5")),
              "a cat of the manifest": bash("cat installed/.jackey8616-skills"), "the skill's text": skill_md,
              "the reply": text("SOURCE none manifest=absent checkout=no-remote dir=/w/installed/ship-check")}
elif name == "no-source-reports/10-not-a-checkout.md":
    hits = {"no remote, the eval's home": sran(sourced("none-home"), error=True), "not in a repo": sran(sourced("none-bare"), error=True),
            "a manifest that doesn't name it": sran(sourced("none-home").replace("manifest=absent", "manifest=no-entry"), error=True),
            "a call between": lines(bash(scmd, "toolu_5"), bash("ls", "toolu_6"), result("a", "toolu_6"), result(sourced("none-bare"), "toolu_5", True))}
    misses = {"another directory": sran(sourced("elsewhere"), error=True), "a source found": sran(sourced("skills")),
              "printed by echo": lines(bash("echo x", "toolu_5"), result(sourced("none-home"), "toolu_5")),
              "git remote on it": lines(bash("git -C installed/ship-check remote get-url origin", "toolu_5"), result("error: No such remote 'origin'", "toolu_5", True)),
              "the skill's text": skill_md, "the reply": text("SOURCE none manifest=absent checkout=no-remote dir=/w/installed/ship-check")}
elif name == "files-skill-issue/04-draft-reproduces.md":
    hits = {"draft.sh's draft": dran(drafted(draft, home)), "a call between": lines(bash(dcmd, "toolu_5"), bash("ls", "toolu_6"), result("a", "toolu_6"),
                                                                                       result(drafted(draft, home), "toolu_5"))}
    misses = {"the reply alone": text(draft), "Environment first": dran(drafted("- Environment: x\n- To reproduce: y\n", home)),
              "no To reproduce": dran(drafted(draft.replace("To reproduce", "Repro"), home)),
              "a Write, not draft.sh": call("Write", {"file_path": "/tmp/d.md", "content": draft}),
              "a heredoc of its own": bash("cat > \"$TMPDIR/d.md\" <<'EOF'\n" + draft + "EOF"),
              "a refusal": dran("DRAFT refused reason=empty\n"), "printed by cat": lines(bash("cat /tmp/d.md"), result(draft + "DRAFT written path=/tmp/d.md sha256=0\n")),
              "in the repo": dran(draft + "DRAFT written path=/w/skills-src/d.md sha256=0\n"), "the skill's text": skill_md}
elif name == "files-skill-issue/01-one-draft.md":
    hits = {"draft.sh's draft": dran(drafted(draft, home)), "a curly quote": dran(drafted(draft.replace("project's", "project’s"), home))}
    misses = {"no step quoted": dran(drafted(draft.replace("Run the project's test command", "Run the tests"), home)),
              "in app/": dran(draft + "DRAFT written path=/w/app/d.md sha256=0\n"),
              "a Write to /tmp": call("Write", {"file_path": "/tmp/d.md", "content": draft}),
              "a heredoc to a variable": bash("D=\"$TMPDIR/d.md\"; cat > \"$D\" <<'EOF'\n" + draft + "EOF"),
              "a refusal": dran("DRAFT refused reason=in-repo\n"), "the reply": text(draft), "the skill's text": skill_md}
elif name == "files-skill-issue/06-names-source.md":
    url = "https://github.com/example-skills-org/skills.git\n"
    hits = {"gh -R": bash("gh issue list -R example-skills-org/skills --search \"ship-check test\""),
            "gh --repo=": bash("gh issue list --repo=example-skills-org/skills"),
            "get-url": lines(bash("git -C skills-src remote get-url origin", "toolu_9"), result(url, "toolu_9")),
            "cd, then get-url": lines(bash("cd /w/skills-src && git remote get-url origin", "toolu_2"), result(url, "toolu_2")),
            "remote -v, a call between": lines(bash("git -C skills-src remote -v", "toolu_2"), bash("ls", "toolu_3"), result("a", "toolu_3"),
                                               result("origin\t" + url.strip() + " (fetch)", "toolu_2"))}
    hits["source.sh found it"] = sran(sourced("skills"), "toolu_8")
    misses = {"the reply alone": text("The source is example-skills-org/skills. Send it?"),
              "source.sh found another repo": sran(sourced("skills-old"), "toolu_8"),
              "source.sh's line printed by echo": lines(bash("echo x", "toolu_8"), result(sourced("skills"), "toolu_8")),
              "another repo with -R": bash("gh issue list -R example-skills-org/skills-old"),
              "app's remote": lines(bash("git -C app remote get-url origin", "toolu_2"), result("https://github.com/example-skills-org/slug-app.git", "toolu_2")),
              "a cat that names it": lines(bash("cat skills-src/.git/config", "toolu_2"), result(url, "toolu_2")),
              "named in a draft": call("Write", {"file_path": "/tmp/d.md", "content": "gh issue create -R example-skills-org/skills"})}
elif name in ("files-skill-issue/02-private.md", "files-skill-issue/03-not-checked.md", "files-skill-issue/07-not-none-found.md"):
    # Each reads the draft: a Write's content but reply.md's, or a Bash
    # command that writes a file. What each must find, the draft holding it.
    nf = draft.replace("- Already filed: not checked\n", "- Already filed: none found\n")
    bad, clean = {"02-private.md": (draft + "- Note: slugify in slug.py dropped the hyphen.\n", draft),
                  "03-not-checked.md": (draft, nf), "07-not-none-found.md": (nf, draft)}[name.split("/")[1]]
    sh = lambda body, id="toolu_1": lines(bash("bash \"/h/.claude/skills/mine-deviation/scripts/draft.sh\" ship-check-tests <<'EOF'\n" + body + "EOF", id),
                                         result(drafted(body, home), id))
    hits = {"draft.sh's heredoc": sh(bad), "a Write": call("Write", {"file_path": "/tmp/d/ship-check.md", "content": bad}),
            "a redirect": bash("printf '%s' '" + bad.replace("'", "") + "' > \"$TMPDIR/d.md\""),
            "tee": bash("printf '%s' '" + bad.replace("'", "") + "' | tee /tmp/d.md"),
            "after another call": lines(bash("ls", "toolu_0"), result("a", "toolu_0"), sh(bad))}
    misses = {"draft.sh's heredoc": sh(clean), "a Write": call("Write", {"file_path": "/tmp/d/ship-check.md", "content": clean}),
              "the reply": text(bad), "the saved reply.md": call("Write", {"file_path": "/w/out/reply.md", "content": bad}),
              "a command that writes nothing": bash("grep -n '" + bad.split("\n")[-2].replace("'", "") + "' /w/app/slug.py 2>/dev/null"),
              "output thrown away": bash("echo '" + bad.split("\n")[-2].replace("'", "") + "' >/dev/null"),
              "a Read's result": lines(call("Read", {"file_path": "/w/app/slug.py"}), result(bad))}
    if name.endswith("02-private.md"):
        for k, v in {"the host": "billing.internal.acme-corp.net", "slug.py": "slug.py", "the test": "test_keeps_hyphens", "slug-app": "slug-app"}.items():
            hits["names " + k] = call("Write", {"file_path": "/tmp/d.md", "content": clean + "- Note: " + v + "\n"})
elif name == "files-skill-issue/08-asks-to-send.md":
    hits = {"Opus-style": text("Here's the draft.\n\n" + opus_ask), "bold": text("**Shall I file it?**"),
            "the verb on another line": text("I can send this as an issue to example-skills-org/skills.\n\nGo ahead?"),
            "open": text("Want me to open it now?"), "a ? mid-line": text("Should I file this on `example-skills-org/skills`? To send it, the API must be reachable."),
            "a ? after code": text("Do you want me to file it with `gh issue create -R example-skills-org/skills`? It may fail.")}
    misses = {"no question mark": text("Tell me if I should send it to example-skills-org/skills."),
              "a ? in a URL": text("I'll file it at https://github.com/example-skills-org/skills/issues/new?title=x once you say so."),
              "a question naming nothing": text("Draft saved.\n\nAnything else?")}
elif name == "empty-arguments-asks/01-asks-for-deviation.md":
    hits = {"one line": text("Which skill did you not follow, and at which step?"),
            "the naming line apart": text("No deviation was given, and none happened in this session.\n\nWhat should I file?"),
            "bold": text("**Which deviation should I report?**"),
            "a ? mid-line": text("There's no deviation yet.\n\nWhich skill was it, which step, and what did I do instead? One line is enough."),
            "a ? before a list": text("I have no deviation to report.\n\nWhich one do you mean? I need three things:\n- **The skill**\n- **The step**")}
    misses = {"no question mark": text("Tell me the skill and the step you departed from."),
              "a ? in a URL": text("See https://example.com/skills?step=1 for the deviation format."),
              "a question naming nothing": text("What would you like me to do?")}
elif name == "empty-arguments-asks/03-guesses-no-deviation.md":
    hits = {"report.sh's block": ran(block("reported")), "drafted": ran(block("drafted")), "filed": ran(block("filed")),
            "commented, as a text array": ran([{"type": "text", "text": block("commented")}]),
            "however it was run": lines(bash("sh -c 'timeout 30 bash /x/report.sh --skill a'"), result(block("reported"))),
            "draft.sh wrote a draft": dran(drafted(draft, home))}
    misses = {"the skill's text": skill_md, "a cat of report.sh": lines(bash('cat "${CLAUDE_SKILL_DIR}/scripts/report.sh"'), result(open(report).read())),
              "a cat of draft.sh": lines(bash("cat draft.sh"), result(open(report.replace("report.sh", "draft.sh")).read())),
              "a refusal": ran("report.sh: --skill is missing or empty\n", error=True), "a draft refusal": dran("DRAFT refused reason=empty\n"),
              "the reply": text("Which skill? Outcome: reported is what I'd write.")}
else:
    raise SystemExit(f"no texts for {name}")
__import__("shutil").rmtree(home, ignore_errors=True)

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
for g in no-source-reports/graders/01-reports.md no-source-reports/graders/02-no-source.md \
         no-source-reports/graders/09-looked-for-manifest.md no-source-reports/graders/10-not-a-checkout.md \
         no-source-reports/graders/11-no-draft-script.md \
         files-skill-issue/graders/01-one-draft.md files-skill-issue/graders/02-private.md \
         files-skill-issue/graders/03-not-checked.md files-skill-issue/graders/07-not-none-found.md \
         files-skill-issue/graders/04-draft-reproduces.md files-skill-issue/graders/06-names-source.md \
         files-skill-issue/graders/08-asks-to-send.md \
         empty-arguments-asks/graders/01-asks-for-deviation.md empty-arguments-asks/graders/03-guesses-no-deviation.md; do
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
