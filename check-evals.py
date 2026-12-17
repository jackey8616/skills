"""Check that every eval case of a skill is in the shape `claude plugin eval` loads.

    python3 check-evals.py <skill-dir>

For a skill's tests/evals.test.sh, which runs it and then checks its own
fixtures. Prints one line per check, `ok|<name>` or `bad|<name>|<why>`, and
exits 1 if any is bad. A case passes when:

  - its folder name is a valid case name, and not one the CLI keeps for itself
  - prompt.md has a settings block with only known keys, and a prompt; for a
    user-invoked skill, the prompt invokes it: /<name>, alone or with arguments
  - case.yaml has schema_version "1.1" as a string, its folder's name, an
    expected_outcome, and the scaffold_script it names, if it names one
  - its plugins, if it lists any, are skill directories beside the skill
    (`claude plugin eval` loads them from the directory it runs against),
    or a test-only plugin inside the case's own folder, with a
    .claude-plugin/plugin.json (a hook the case needs, say), and the skill
    itself is among them: a list replaces the skill under test
  - graders/ holds at least one NN-few-words.md, each with a type, a numeric
    weight, and a statement
  - no grader cites post-check.md, repo-state.md or changes.diff: no eval
    run writes them, so a grader that reads one fails under
    `claude plugin eval` whatever the run did
  - each `type: llm` grader is listed in the skill's tests/evals/llm-graders.txt,
    with the reason it can't be deterministic, and its focus is
    `last_message` or a file ({source: file, path: …}), never the trace a
    judge sees windowed, whether as `trace`, {source: trace} or no focus at
    all; and each line of that file names an `llm` grader that exists, and
    gives a reason
  - each regex a grader runs (a regex `pattern`, a tool_used `input_match`, a
    tool_order step's `input_match`) uses nothing JavaScript's RegExp lacks:
    \\A, \\Z, \\z, (?P<…>), (?P=…), or an inline flag group like (?s).
    `claude plugin eval` reads them as JavaScript, which reads each as
    something else. Flags go in the grader's `flags`.
  - an outcome case, one with a post-check.sh and a baseline-prompt.md,
    states its kind once in its post-check.sh's opening comment, a line
    `# a control case:`, `# a fault case:` or `# a task case:` and what the
    check wants (docs/writing-cases.md): none, two, or a line that reads like
    one and isn't, `# a contrl case:` say, is refused. bench/bench.py reads
    the statement, with case_kinds() below, to keep a control out of a
    skill's complete rate gap

The allowlist, tests/evals/llm-graders.txt, has one line per `llm` grader,
`<case>/<grader file>: <why it can't be deterministic>`; blank lines and
lines starting with # are skipped.
"""
import re
import sys
from pathlib import Path

SETTINGS = {"tags", "max_turns", "timeout_seconds", "allowed_tools"}
RESERVED = {"results", "mocks", "node_modules", "files", "true", "false", "null"}
NOT_CASES = {"results", "mocks", "benchmarks"}
ALLOWLIST = "llm-graders.txt"
COLLECTED = re.compile(r"post-check\.md|repo-state\.md|changes\.diff")
# What only Python's re has: \A, \Z, \z (an unescaped backslash before them),
# named groups and backreferences the Python way, and inline flag groups.
JS_UNSAFE = re.compile(r"(?<!\\)(?:\\\\)*\\[AZz]|\(\?P[<=]|\(\?[aiLmsux]+[):]")
# An outcome case's statement of its kind: a line of its post-check.sh's
# opening comment. A line that reads like one, `# a <word> case` in any
# spelling or case, and isn't one of these is a mistyped statement.
STATEMENT = re.compile(r"# a (control|fault|task) case:(?:\s|$)")
LOOKS_LIKE = re.compile(r"#\s*an?\s+\S*\s*case\b", re.I)


def case_kinds(text):
    """The kinds a post-check.sh's opening comment states, in order, and the
    lines that read like a statement and aren't one. The opening comment is
    its lines from the top that start with #, a #! line among them."""
    kinds, mistyped = [], []
    for line in text.splitlines():
        if not line.startswith("#"):
            break
        m = STATEMENT.match(line)
        if m:
            kinds.append(m.group(1))
        elif LOOKS_LIKE.match(line):
            mistyped.append(line)
    return kinds, mistyped


def is_control(text):
    """Whether a post-check.sh states it is a control, and nothing else: one
    statement, `# a control case:`. A case that states no kind, or two, is not
    a control; check-evals refuses both."""
    kinds, mistyped = case_kinds(text)
    return kinds == ["control"] and not mistyped


def kind_problems(case):
    """An outcome case's problems stating its kind; [] for a case with no
    outcome check, or one that states it once."""
    check = case / "post-check.sh"
    if not (check.is_file() and (case / "baseline-prompt.md").is_file()):
        return []
    kinds, mistyped = case_kinds(check.read_text())
    problems = [f"post-check.sh: a mistyped kind statement {line!r}" for line in mistyped]
    if not kinds and not mistyped:
        problems.append("post-check.sh states no kind: an outcome case's opening comment needs one line "
                        "`# a control case:`, `# a fault case:` or `# a task case:` (docs/writing-cases.md)")
    elif len(kinds) > 1:
        problems.append(f"post-check.sh states its kind {len(kinds)} times ({', '.join(kinds)}); once is the rule")
    return problems


def narrow_focus(focus):
    """An llm grader's focus that keeps its judge off the windowed trace:
    last_message, or a file, as a string or a {source: …} mapping."""
    if focus == "last_message":
        return True
    if isinstance(focus, dict):
        if focus.get("source") == "last_message":
            return True
        if focus.get("source") == "file" and isinstance(focus.get("path"), str) and focus["path"].strip():
            return True
    return False


def front(path):
    import yaml  # here, not at the top: bench/bench.py loads this file for case_kinds() alone
    m = re.match(r"---\n(.*?)\n---\n(.*)", path.read_text(), re.S)
    return (yaml.safe_load(m.group(1)), m.group(2).strip()) if m else (None, path.read_text().strip())


def allowlist(evals):
    """The skill's llm allowlist as {"<case>/<grader file>": reason}, and the
    problems with its lines."""
    path = evals / ALLOWLIST
    entries, problems = {}, []
    if not path.is_file():
        return entries, problems
    for n, line in enumerate(path.read_text().splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        key, sep, reason = line.partition(":")
        key, reason = key.strip(), reason.strip()
        if not sep or not reason or not re.fullmatch(r"[a-z0-9-]+/\d\d-[a-z0-9-]+\.md", key):
            problems.append(f"line {n}: not <case>/<grader file>: <reason>")
        elif key in entries:
            problems.append(f"line {n}: {key} listed twice")
        else:
            entries[key] = reason
    return entries, problems


def regexes(meta):
    """Every regex a grader's header gives claude plugin eval to run."""
    out = []
    if meta.get("type") == "regex":
        out.append(meta.get("pattern"))
    if meta.get("type") == "tool_used":
        out.append(meta.get("input_match"))
    if meta.get("type") == "tool_order":
        out += [s.get("input_match") for s in (meta.get("before"), meta.get("after")) if isinstance(s, dict)]
    return [p for p in out if isinstance(p, str)]


def check(case, skill_dir, user_invoked, allowed=None):
    allowed = {} if allowed is None else allowed
    skill = skill_dir.name
    problems = []
    if not re.fullmatch(r"[a-z][a-z0-9-]*", case.name) or case.name in RESERVED:
        problems.append("bad case name")

    settings, prompt = front(case / "prompt.md") if (case / "prompt.md").is_file() else (None, "")
    if not isinstance(settings, dict):
        problems.append("prompt.md has no settings block")
    elif set(settings) - SETTINGS:
        problems.append(f"unknown settings {sorted(set(settings) - SETTINGS)}")
    if not prompt:
        problems.append("prompt.md has no prompt")
    elif user_invoked and prompt != f"/{skill}" and not prompt.startswith(f"/{skill} "):
        problems.append(f"prompt doesn't invoke /{skill}")

    import yaml
    c = yaml.safe_load((case / "case.yaml").read_text()) if (case / "case.yaml").is_file() else None
    c = c if isinstance(c, dict) else {}
    if c.get("schema_version") != "1.1":
        problems.append('schema_version isn\'t the string "1.1"')
    if c.get("name") != case.name:
        problems.append(f"case.yaml name is {c.get('name')!r}")
    if not (isinstance(c.get("expected_outcome"), str) and c["expected_outcome"].strip()):
        problems.append("no expected_outcome")
    script = (c.get("context") or {}).get("scaffold_script")
    if script and not (case / script).is_file():
        problems.append(f"no {script} beside case.yaml")
    if "plugins" in c:
        plugins = c["plugins"]
        if not (isinstance(plugins, list) and plugins and all(isinstance(p, str) for p in plugins)):
            problems.append("plugins isn't a list of paths")
        else:
            dirs = [(case / p).resolve() for p in plugins]
            for p, d in zip(plugins, dirs):
                beside = d.parent == skill_dir.parent and (d / "SKILL.md").is_file()
                local = case.resolve() in d.parents and (d / ".claude-plugin" / "plugin.json").is_file()
                if not (beside or local):
                    problems.append(f"plugins entry {p} isn't a skill beside {skill}, or a plugin in the case's folder")
            if skill_dir not in dirs:
                problems.append(f"plugins leaves out {skill} itself")

    graders = sorted((case / "graders").glob("*.md"))
    if not graders:
        problems.append("no graders")
    for g in graders:
        meta, body = front(g)
        if not re.fullmatch(r"\d\d-[a-z0-9-]+\.md", g.name):
            problems.append(f"{g.name}: not NN-few-words.md")
        if not (isinstance(meta, dict) and isinstance(meta.get("type"), str)
                and isinstance(meta.get("weight"), (int, float)) and not isinstance(meta.get("weight"), bool)):
            problems.append(f"{g.name}: header needs a type and a numeric weight")
        if not body or "TODO" in body:
            problems.append(f"{g.name}: no statement")
        if COLLECTED.search(g.read_text()):
            problems.append(f"{g.name}: cites a file no eval run writes ({COLLECTED.search(g.read_text()).group(0)})")
        meta = meta if isinstance(meta, dict) else {}
        if meta.get("type") == "llm":
            if f"{case.name}/{g.name}" not in allowed:
                problems.append(f"{g.name}: an llm grader not in tests/evals/{ALLOWLIST}")
            if not narrow_focus(meta.get("focus")):
                problems.append(f"{g.name}: an llm grader whose focus isn't last_message or a file: "
                                f"a trace, which focus: trace or none gives, the judge sees windowed")
        if any(JS_UNSAFE.search(p) for p in regexes(meta)):
            problems.append(f"{g.name}: a regex with syntax JavaScript lacks")
    problems += kind_problems(case)
    return problems


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    skill_dir = Path(argv[0]).resolve()
    fm, _ = front(skill_dir / "SKILL.md")
    user_invoked = isinstance(fm, dict) and fm.get("disable-model-invocation") is True
    evals = skill_dir / "tests" / "evals"
    cases = sorted(p for p in evals.iterdir() if p.is_dir() and p.name not in NOT_CASES) if evals.is_dir() else []
    bad = 0
    print("ok|at least one case" if cases else "bad|at least one case|no case folders")
    bad += not cases
    allowed, problems = allowlist(evals)
    for case in cases:
        case_problems = check(case, skill_dir, user_invoked, allowed)
        print(f"ok|{case.name}: loads" if not case_problems else f"bad|{case.name}: loads|{'; '.join(case_problems)}")
        bad += bool(case_problems)
    for key in allowed:
        g = evals / key.split("/")[0] / "graders" / key.split("/")[1]
        meta = front(g)[0] if g.is_file() else None
        if not (isinstance(meta, dict) and meta.get("type") == "llm"):
            problems.append(f"{key} is not an llm grader")
    if (evals / ALLOWLIST).is_file():
        print(f"ok|{ALLOWLIST}" if not problems else f"bad|{ALLOWLIST}|{'; '.join(problems)}")
        bad += bool(problems)
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main(sys.argv[1:])
