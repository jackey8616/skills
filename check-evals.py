"""Check that every eval case of a skill, or of a suite, is in the shape its evaluators load.

    python3 check-evals.py <skill-dir>
    python3 check-evals.py suites/<name>

For a skill's tests/evals.test.sh, or a suite's, which runs it and then
checks its own fixtures. Prints one line per check, `ok|<name>` or
`bad|<name>|<why>`, and exits 1 if any is bad. A skill's case passes when:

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
  - it has no turns/ folder: a skill's case sends one prompt; only a suite's
    sends more

A skill with an outcome case also has one that is not a control: a skill
whose outcome cases are all controls has nothing left in its complete rate
gap, so it gets one line, `bad|not all controls|<skill>: …`, and bench/bench.py
refuses a skills tree holding one with all_controls() below. A case that
states no kind, or a mistyped one, is not a control by is_control(), and is
refused on its own. A skill with no outcome case, or one beside a control,
gets no line for it.

A suite, a directory under suites/ beside skills/, is a set of skills
measured together in the complete rate alone, each case several user turns
in one session. Its case passes when:

  - its folder name, prompt.md's settings block and prompt, case.yaml's
    schema_version, name, expected_outcome and scaffold, and its
    post-check.sh's statement of its kind are as a skill's case needs them
    (claude plugin eval never runs a suite case: they are checked so a suite
    case has every case's shape)
  - it has a baseline-prompt.md and a post-check.sh: an outcome case
  - plugins: lists at least two skills, each a directory under skills/
    holding a SKILL.md, and any test-only plugin in the case's own folder
    holds only .claude-plugin/plugin.json, with no key but name, version and
    description, and hooks/ (hooks.json and the scripts it runs): no skill,
    so a suite always measures the real ones, and nothing the runners would
    drop without a word
  - every turn that starts with /, prompt.md's included, names a skill in
    plugins:, and every user-invoked skill there is invoked as /<name> by
    at least one turn
  - turns/ holds only NN-few-words.md files, numbered from 02 with no gap,
    sent in that order after prompt.md
  - graders/ is neither needed nor read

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


def is_outcome(case):
    """Whether a case has an outcome check: a post-check.sh and a baseline-prompt.md."""
    return (case / "post-check.sh").is_file() and (case / "baseline-prompt.md").is_file()


def all_controls(skill_dir):
    """The <why> of a skill whose outcome cases are all controls, naming it;
    None for one with no outcome case, or one that is not a control."""
    evals = Path(skill_dir) / "tests" / "evals"
    cases = sorted(p for p in evals.iterdir() if p.is_dir() and p.name not in NOT_CASES) if evals.is_dir() else []
    outcome = [c for c in cases if is_outcome(c)]
    if not outcome or not all(is_control((c / "post-check.sh").read_text()) for c in outcome):
        return None
    return (f"{Path(skill_dir).name}: its outcome cases, {', '.join(c.name for c in outcome)}, are all controls, "
            "which leaves its complete rate gap nothing to measure; pair them with a fault or task case "
            "(docs/writing-cases.md)")


def kind_problems(case):
    """An outcome case's problems stating its kind; [] for a case with no
    outcome check, or one that states it once."""
    check = case / "post-check.sh"
    if not is_outcome(case):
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


def shape(case):
    """What every case needs, a skill's or a suite's: (its problems, its
    prompt, its case.yaml as a mapping)."""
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
    return problems, prompt, c


def check(case, skill_dir, user_invoked, allowed=None):
    allowed = {} if allowed is None else allowed
    skill = skill_dir.name
    problems, prompt, c = shape(case)
    if prompt and user_invoked and prompt != f"/{skill}" and not prompt.startswith(f"/{skill} "):
        problems.append(f"prompt doesn't invoke /{skill}")
    if (case / "turns").exists():
        problems.append("a turns/ folder: a skill's case sends one prompt; a case of several turns is a suite's")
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


TURN = re.compile(r"(\d\d)-[a-z0-9-]+\.md")
# What a suite case's test-only plugin may hold: its manifest, and hooks.
PLUGIN_KEYS = {"name", "version", "description"}


def invoked(text):
    """The skill a turn invokes, `/<name>` as its first word, or None."""
    m = re.match(r"/(\S+)", text)
    return m.group(1) if m else None


def test_plugin_problems(entry, d):
    """A suite case's test-only plugin's problems: it holds only
    .claude-plugin/plugin.json, with no key but name, version and
    description, and hooks/."""
    import json
    problems = []
    manifest = d / ".claude-plugin" / "plugin.json"
    if not manifest.is_file():
        problems.append(f"plugins entry {entry} has no .claude-plugin/plugin.json")
    else:
        try:
            meta = json.loads(manifest.read_text())
        except ValueError:
            meta = None
        if not isinstance(meta, dict):
            problems.append(f"plugins entry {entry}: plugin.json isn't a JSON object")
        elif set(meta) - PLUGIN_KEYS:
            problems.append(f"plugins entry {entry}: plugin.json has {sorted(set(meta) - PLUGIN_KEYS)}, "
                            "beyond name, version and description")
    for p in sorted(d.rglob("*")):
        rel = p.relative_to(d)
        if p.is_dir() or rel.parts[0] == "hooks" or rel.as_posix() == ".claude-plugin/plugin.json":
            continue
        problems.append(f"plugins entry {entry} holds {rel.as_posix()}: a suite's test-only plugin holds "
                        "only .claude-plugin/plugin.json and hooks/")
    if (d / "skills").exists():
        problems.append(f"plugins entry {entry} holds a skill: a suite measures the real skills, under skills/")
    if not (d / "hooks" / "hooks.json").is_file():
        problems.append(f"plugins entry {entry} has no hooks/hooks.json: a suite's test-only plugin is its hooks")
    return problems


def check_suite_case(case, suite_dir):
    """A suite case's problems."""
    problems, prompt, c = shape(case)
    repo_skills = (suite_dir.parent.parent / "skills").resolve()
    for need in ("baseline-prompt.md", "post-check.sh"):
        if not (case / need).is_file():
            problems.append(f"no {need}: a suite case is an outcome case")
    skills = {}
    plugins = c.get("plugins")
    if not (isinstance(plugins, list) and plugins and all(isinstance(p, str) for p in plugins)):
        problems.append("plugins isn't a list of paths: a suite case lists every skill of its set")
        plugins = []
    for entry in plugins:
        d = (case / entry).resolve()
        if d.parent == repo_skills and (d / "SKILL.md").is_file():
            fm, _ = front(d / "SKILL.md")
            skills[d.name] = isinstance(fm, dict) and fm.get("disable-model-invocation") is True
        elif case.resolve() in d.parents and d.is_dir():
            problems += test_plugin_problems(entry, d)
        else:
            problems.append(f"plugins entry {entry} isn't a skill under skills/, or a plugin in the case's folder")
    if len(skills) < 2:
        problems.append(f"plugins lists {len(skills)} skill{'' if len(skills) == 1 else 's'}: a suite measures two or more")
    turns_dir = case / "turns"
    files = sorted(turns_dir.iterdir()) if turns_dir.is_dir() else []
    numbers = []
    for f in files:
        m = TURN.fullmatch(f.name)
        if not f.is_file() or not m:
            problems.append(f"turns/{f.name}: not NN-few-words.md")
        else:
            numbers.append(int(m.group(1)))
    if numbers and numbers != list(range(2, 2 + len(numbers))):
        problems.append(f"turns/ numbered {', '.join(f'{n:02d}' for n in numbers)}: from 02, with no gap")
    texts = [prompt] + [f.read_text().strip() for f in files if f.is_file() and TURN.fullmatch(f.name)]
    used = set()
    for n, text in enumerate(texts, 1):
        name = invoked(text) if text.startswith("/") else None
        if text.startswith("/") and name not in skills:
            problems.append(f"turn {n} invokes /{name}, not a skill in plugins")
        used.add(name)
    for name, user_invoked in sorted(skills.items()):
        if user_invoked and name not in used:
            problems.append(f"no turn invokes /{name}, a user-invoked skill in plugins")
    problems += kind_problems(case)
    return problems


def main_suite(suite_dir):
    evals = suite_dir / "tests" / "evals"
    cases = sorted(p for p in evals.iterdir() if p.is_dir() and p.name not in NOT_CASES) if evals.is_dir() else []
    print("ok|at least one case" if cases else "bad|at least one case|no case folders")
    bad = not cases
    for case in cases:
        problems = check_suite_case(case, suite_dir)
        print(f"ok|{case.name}: loads" if not problems else f"bad|{case.name}: loads|{'; '.join(problems)}")
        bad += bool(problems)
    sys.exit(1 if bad else 0)


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    skill_dir = Path(argv[0]).resolve()
    if skill_dir.parent.name == "suites" and not (skill_dir / "SKILL.md").exists():
        main_suite(skill_dir)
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
    controls_only = all_controls(skill_dir)
    if controls_only:
        print(f"bad|not all controls|{controls_only}")
        bad += 1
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
