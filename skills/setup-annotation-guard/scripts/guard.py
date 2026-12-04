"""The inventory, the audit of an installed guard, and the reply, for
inventory.sh, audit.sh and report.sh. Each prints fixed lines, so a reader
(and an eval grader) finds the same facts whatever model ran the skill.

    python3 guard.py inventory|audit|report SCRATCHPAD

Run from the repo root. Reads the repo through git and ast-grep (from PATH)
and never writes to it: everything it writes goes in SCRATCHPAD. Plain
Python 3, no third-party module, since the skill is installed without any.
"""
import fnmatch
import json
import os
import re
import subprocess
import sys
from collections import Counter, OrderedDict
from pathlib import Path

# Each language section 1's table and the docstring rule know, with the
# extensions ast-grep gives it by default, and its comment kinds.
LANGUAGES = OrderedDict([
    ("Python", ({".py", ".py3", ".pyi", ".bzl"}, ["comment"])),
    ("TypeScript", ({".ts", ".cts", ".mts"}, ["comment"])),
    ("Tsx", ({".tsx"}, ["comment"])),
    ("JavaScript", ({".js", ".cjs", ".mjs", ".jsx"}, ["comment"])),
    ("Go", ({".go"}, ["comment"])),
    ("Bash", ({".sh", ".bash", ".zsh", ".ksh", ".bats"}, ["comment"])),
    ("Ruby", ({".rb", ".rbw", ".gemspec"}, ["comment"])),
    ("C", ({".c", ".h"}, ["comment"])),
    ("C++", ({".cc", ".cpp", ".cxx", ".c++", ".hpp", ".hh", ".hxx", ".cu", ".ino"}, ["comment"])),
    ("CSS", ({".css"}, ["comment"])),
    ("HTML", ({".html", ".htm", ".xhtml"}, ["comment"])),
    ("YAML", ({".yml", ".yaml"}, ["comment"])),
    ("Rust", ({".rs"}, ["line_comment", "block_comment"])),
    ("Java", ({".java"}, ["line_comment", "block_comment"])),
    ("Kotlin", ({".kt", ".ktm", ".kts"}, ["line_comment", "multiline_comment"])),
])
SG_NAME = {"C++": "cpp"}
# ast-grep's own spelling of a language in a rule, lowercased, to ours.
ALIASES = {"py": "Python", "python": "Python", "ts": "TypeScript", "typescript": "TypeScript",
           "tsx": "Tsx", "js": "JavaScript", "javascript": "JavaScript", "jsx": "JavaScript",
           "go": "Go", "golang": "Go", "bash": "Bash", "sh": "Bash", "shell": "Bash", "rb": "Ruby",
           "ruby": "Ruby", "c": "C", "cpp": "C++", "c++": "C++", "cc": "C++", "cxx": "C++",
           "css": "CSS", "html": "HTML", "yaml": "YAML", "yml": "YAML", "rust": "Rust", "rs": "Rust",
           "java": "Java", "kotlin": "Kotlin", "kt": "Kotlin"}

DOCSTRING_RULE = """id: docstring
language: Python
utils:
  string-literal:
    any:
      - kind: string
        not: { has: { kind: string_start, regex: '^[a-zA-Z]*[fFtTbB]' } }
      - kind: concatenated_string
        not: { has: { kind: string_start, regex: '^[a-zA-Z]*[fFtTbB]', stopBy: end } }
      - kind: parenthesized_expression
        has: { matches: string-literal }
rule:
  kind: expression_statement
  has: { matches: string-literal }
"""

# Files ast-grep has no grammar for, by type, with how a whole-line comment
# starts in them. JSON is counted by ast-grep instead (section 1).
UNGUARDED = [
    ("Makefile", lambda p: p.name in {"Makefile", "makefile", "GNUmakefile"} or p.suffix == ".mk", "#"),
    ("Dockerfile", lambda p: p.name in {"Dockerfile", "Containerfile"} or p.name.startswith("Dockerfile.")
     or p.suffix == ".dockerfile", "#"),
    ("TOML", lambda p: p.suffix == ".toml", "#"),
    ("INI", lambda p: p.suffix in {".ini", ".cfg"} or p.name in {".editorconfig", ".flake8"}, "#;"),
    ("dotenv", lambda p: p.name == ".env" or p.name.startswith(".env."), "#"),
    ("requirements", lambda p: re.match(r"(requirements|constraints).*\.txt$", p.name) is not None, "#"),
    ("ignore file", lambda p: p.name in {".gitignore", ".dockerignore", ".gitattributes", ".npmignore",
                                         ".prettierignore", ".eslintignore", "CODEOWNERS"}, "#"),
    ("SQL", lambda p: p.suffix == ".sql", "--"),
]

VENDORED = {"vendor", "vendored", "third_party", "third-party", "node_modules", "bower_components"}
CAPTURED = {"fixtures", "__fixtures__", "testdata", "test-data", "__snapshots__", "cassettes", "golden",
            "goldens"}
CAPTURED_SUFFIX = {".snap", ".har", ".golden"}
GENERATED = re.compile(r"Code generated .* DO NOT EDIT|@generated")

# Section 2's table: each directive group, the tool that reads it, its form,
# and where it may sit. A banned variant names its tool too, so one whose tool
# isn't configured reads "not configured", and one whose tool is reads
# "banned form".
D = [
    # group, tool, regex on the comment's full text, position, banned
    ("shebang", "interpreter", r"#!\S.*", "first", False),
    ("coding", "python-coding", r"#.*-\*-\s*coding[:=]\s*\S+\s*-\*-.*", "top", False),
    ("noqa", "ruff/flake8", r"#\s*noqa:\s*[A-Z]+[0-9]+(?:\s*,\s*[A-Z]+[0-9]+)*\s*", None, False),
    ("bare noqa", "ruff/flake8", r"#\s*noqa\b.*", None, True),
    ("type: ignore", "mypy", r"#\s*type:\s*ignore\[[^\]]+\]\s*", None, False),
    ("bare type: ignore", "mypy", r"#\s*type:\s*ignore\b.*", None, True),
    ("pyright: ignore", "pyright", r"#\s*pyright:\s*ignore\[[^\]]+\]\s*", None, False),
    ("go:build", "go", r"//go:build \S.*", None, False),
    ("go:generate", "go", r"//go:generate \S.*", None, False),
    ("go:embed", "go", r"//go:embed \S.*", None, False),
    ("nolint", "golangci-lint", r"//\s*nolint:\S.*", None, False),
    ("@ts-expect-error", "typescript", r"//\s*@ts-expect-error\b.*", None, False),
    ("@ts-ignore", "typescript", r"//\s*@ts-ignore\b.*", None, True),
    ("reference", "typescript", r'///\s*<reference (?:types|path)="[^"]+"\s*/>', "top", False),
    ("@jsxImportSource", "jsx", r"/\*\*?\s*@jsxImportSource \S+\s*\*/", None, False),
    ("@vitest-environment", "vitest", r"//\s*@vitest-environment \S+\s*", None, False),
    ("@jest-environment", "jest", r"(?://|/\*\*?)\s*@jest-environment \S+\s*(?:\*/)?", None, False),
    ("eslint-disable-next-line", "eslint", r"//\s*eslint-disable-next-line [\w@/-].*", None, False),
    ("eslint-disable-line", "eslint", r"//\s*eslint-disable-line [\w@/-].*", None, False),
    ("eslint-disable", "eslint", r"(?://|/\*)\s*eslint-(?:disable|enable)(?:-next-line|-line)?\b.*", None, True),
    ("prettier-ignore", "prettier", r"(?://|/\*|<!--|#)\s*prettier-ignore\s*(?:\*/|-->)?", None, False),
    ("__PURE__", "bundler", r"/\*\s*[#@]__PURE__\s*\*/", None, False),
    ("webpackChunkName", "webpack", r"/\*\s*webpackChunkName:.*\*/", None, False),
    ("@vite-ignore", "vite", r"/\*\s*@vite-ignore\s*\*/", None, False),
    ("istanbul ignore", "istanbul", r"/\*\s*istanbul ignore (?:next|if|else|file)\b.*\*/", None, False),
    ("c8 ignore", "c8", r"/\*\s*c8 ignore (?:next|start|stop)\b.*\*/", None, False),
    ("SPDX-License-Identifier", "spdx", r"(?:#|//|/\*|<!--|--)\s*SPDX-License-Identifier:.*", None, False),
]
DIRECTIVES = [(g, t, re.compile(r, re.S), pos, banned) for g, t, r, pos, banned in D]
# A comment shaped like a directive the table doesn't hold: `# pylint:
# disable=x`, `// @flow`, `# fmt: off`, `-- +goose Up`, `# syntax=…`.
UNKNOWN = re.compile(
    r"^(?:#|//+|/\*+!?|<!--|--|;)\s*("
    r"@[\w-]+|\+\w+|>\s*[a-z][\w-]*\s*$|#?(?:end)?region\b|pragma\b"
    r"|[a-z][\w.-]*-(?:ignore|disable|enable|check|nocheck)\b"
    r"|[a-z][\w.-]*(?::\s?|=)(?=\S)(?!//)"
    r")")

# Words that open prose shaped like a directive: `# note: …`, `# see: …`.
PROSE = {"note", "notes", "nb", "todo", "fixme", "hack", "xxx", "bug", "warning", "warn", "important",
         "caution", "tip", "info", "example", "examples", "e.g", "i.e", "see", "ref", "refs", "link", "http",
         "https", "why", "reason", "context", "step", "usage", "args", "arguments", "param", "params",
         "returns", "return", "raises", "yields", "deprecated", "author", "copyright", "license", "version",
         "date", "input", "output", "source", "issue", "ticket", "fix", "fixed", "update", "updated"}
TOOL_NAMES = {"interpreter": "shell, Python", "python-coding": "Python", "go": "Go",
              "spdx": "licensing", "ruff/flake8": "ruff or flake8", "mypy": "mypy", "pyright": "pyright",
              "golangci-lint": "golangci-lint", "typescript": "TypeScript", "jsx": "TypeScript or Babel",
              "vitest": "Vitest", "jest": "Jest", "eslint": "ESLint", "prettier": "Prettier",
              "bundler": "a bundler", "webpack": "webpack", "vite": "Vite", "istanbul": "istanbul",
              "c8": "c8"}
# Where a tool counts as configured: its config files, a section of a shared
# config file, a package.json dependency or key, or a word in a file that runs
# lint, CI or the build.
TOOLS = {
    "ruff": dict(files=["ruff.toml", ".ruff.toml"], sections=["tool.ruff"], words=["ruff"]),
    "flake8": dict(files=[".flake8"], sections=["flake8"], words=["flake8"]),
    "mypy": dict(files=["mypy.ini", ".mypy.ini"], sections=["tool.mypy", "mypy"], words=["mypy"]),
    "pyright": dict(files=["pyrightconfig.json"], sections=["tool.pyright"], deps=["pyright"], words=["pyright"]),
    "golangci-lint": dict(files=[".golangci.yml", ".golangci.yaml", ".golangci.toml", ".golangci.json"],
                          words=["golangci-lint"]),
    "typescript": dict(files=["tsconfig*.json"], deps=["typescript"], words=["tsc"]),
    "jsx": dict(files=["tsconfig*.json", ".babelrc*", "babel.config.*"], deps=["typescript", "@babel/core"]),
    "vitest": dict(files=["vitest.config.*", "vitest.workspace.*"], deps=["vitest"], words=["vitest"]),
    "jest": dict(files=["jest.config.*"], deps=["jest"], keys=["jest"], words=["jest"]),
    "eslint": dict(files=[".eslintrc*", "eslint.config.*"], deps=["eslint"], keys=["eslintConfig"],
                   words=["eslint"]),
    "prettier": dict(files=[".prettierrc*", "prettier.config.*"], deps=["prettier"], keys=["prettier"],
                     words=["prettier"]),
    "webpack": dict(files=["webpack.config.*"], deps=["webpack"], words=["webpack"]),
    "vite": dict(files=["vite.config.*"], deps=["vite"], words=["vite"]),
    "bundler": dict(files=["webpack.config.*", "vite.config.*", "rollup.config.*", "esbuild.config.*"],
                    deps=["webpack", "vite", "rollup", "esbuild", "terser"]),
    "istanbul": dict(files=[".nycrc*"], deps=["nyc", "istanbul", "jest"]),
    "c8": dict(files=[".c8rc*"], deps=["c8"], words=["c8"]),
}
ALWAYS = {"interpreter": "the interpreter reads it", "python-coding": "the interpreter reads it",
          "go": "the toolchain reads it", "spdx": "the repo already uses it"}
COMMAND_FILES = ["Makefile", "makefile", "GNUmakefile", "*.mk", "justfile", "Justfile", "Taskfile.yml",
                 "Taskfile.yaml", "package.json", "tox.ini", "noxfile.py", ".pre-commit-config.yaml",
                 "lefthook.yml", ".github/workflows/*", ".gitlab-ci.yml", ".circleci/config.yml",
                 "azure-pipelines.yml", "Jenkinsfile", ".buildkite/*"]
CI_FILES = [".github/workflows/*", ".gitlab-ci.yml", ".circleci/config.yml", "azure-pipelines.yml",
            "Jenkinsfile", ".buildkite/*"]


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def tracked():
    """Each tracked path but a submodule, and the submodules apart."""
    files, subs = [], []
    for e in git("ls-files", "-s", "-z").split(b"\0"):
        if not e:
            continue
        meta, path = e.split(b"\t", 1)
        path = os.fsdecode(path)
        if meta.startswith(b"160000 "):
            subs.append(path)
        elif path not in files[-1:]:
            files.append(path)
    return files, subs


def language_of(path):
    ext = Path(path).suffix.lower()
    for lang, (exts, _) in LANGUAGES.items():
        if ext in exts:
            return lang
    return None


def glob_re(glob):
    """A gitignore-style glob, as ast-grep reads `ignores`, as a regex."""
    g = glob.strip().strip("'\"")
    anchored = "/" in g.rstrip("/")
    g = g.lstrip("/")
    if g.endswith("/"):
        g += "**"
    out, i = "", 0
    while i < len(g):
        if g.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif g.startswith("**", i):
            out += ".*"
            i += 2
        elif g[i] == "*":
            out += "[^/]*"
            i += 1
        elif g[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(g[i])
            i += 1
    return re.compile(("" if anchored else "(?:.*/)?") + out + "(?:/.*)?$")


def ignored_by(path, globs):
    return any(glob_re(g).match(path) for g in globs)


def find_ignores(files, subs):
    """Section 1's paths to skip: [(glob, reason)], in path order."""
    found = OrderedDict()
    for s in subs:
        found[s + "/**"] = "submodule"
    for f in files:
        if any(glob_re(g).match(f) for g in found):
            continue
        parts = f.split("/")
        for i, part in enumerate(parts[:-1]):
            if part in VENDORED or part in CAPTURED:
                found["/".join(parts[:i + 1]) + "/**"] = "vendored" if part in VENDORED else "captured input"
                break
        else:
            if Path(f).suffix in CAPTURED_SUFFIX:
                found[f] = "captured input"
                continue
            try:
                with open(f, "rb") as fh:
                    head = fh.read(2048).decode("utf-8", "replace")
            except OSError:
                continue
            if GENERATED.search("\n".join(head.splitlines()[:5])):
                found[f] = "generated"
    return sorted(found.items())


def sg(args, files):
    """ast-grep scan over files, as json rows. Exits 2 if it can't run."""
    rows = []
    for i in range(0, len(files), 400):
        try:
            p = subprocess.run(["ast-grep", "scan", *args, "--json=stream", "--", *files[i:i + 400]],
                               capture_output=True, text=True)
        except FileNotFoundError:
            die("ast-grep not found on PATH")
        if p.returncode > 1:
            die(f"ast-grep scan {' '.join(args)} exited {p.returncode}: {p.stderr.strip()}")
        rows += [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
    rows.sort(key=lambda r: (r["file"], r["range"]["byteOffset"]["start"]))
    return rows


def sg_version():
    v = subprocess.run(["ast-grep", "--version"], capture_output=True, text=True).stdout.split()
    return v[-1] if v else "unknown"


def comment_rows(lang, files):
    kinds = LANGUAGES[lang][1]
    rule = "{id: c, language: %s, rule: {any: [%s]}}" % (
        SG_NAME.get(lang, lang), ", ".join("{kind: %s}" % k for k in kinds))
    return sg(["--inline-rules", rule], files)


def docstring_rows(files):
    return sg(["--inline-rules", DOCSTRING_RULE], files)


def classify(text, line, first):
    """(kind, group, tool, banned) for one comment: a directive of the
    table, an unknown directive-like comment, a doc comment, or prose."""
    t = text.strip()
    for group, tool, rx, pos, banned in DIRECTIVES:
        if not rx.fullmatch(t):
            continue
        if pos == "first" and not first:
            break
        if pos == "top" and line > 1 and group == "coding":
            break
        return "directive", group, tool, banned
    if "ast-grep-ignore" in t:
        return "suppression", "ast-grep-ignore", None, True
    m = UNKNOWN.match(t)
    group = m and (m.group(1).rstrip(":= ").split() or [t[:20]])[0]
    if m and group.lower() not in PROSE:
        return "unknown", group, None, False
    if re.match(r"^/\*\*(?!/)|^///(?!/)|^//!|^/\*!", t):
        return "doc-comment", None, None, False
    return "comment", None, None, False


class Repo:
    """What the inventory reads from the repo, computed once."""

    def __init__(self):
        self.files, self.subs = tracked()
        self.ignores = find_ignores(self.files, self.subs)
        globs = [g for g, _ in self.ignores]
        self.kept = [f for f in self.files if not ignored_by(f, globs) and os.path.isfile(f)]
        self.by_lang = OrderedDict()
        for f in self.kept:
            lang = language_of(f)
            if lang:
                self.by_lang.setdefault(lang, []).append(f)
        self.by_lang = OrderedDict((k, self.by_lang[k]) for k in LANGUAGES if k in self.by_lang)
        self._text = {}

    def text(self, path):
        if path not in self._text:
            try:
                self._text[path] = Path(path).read_text(encoding="utf-8", errors="replace")
            except OSError:
                self._text[path] = ""
        return self._text[path]

    def comments(self, lang, files=None):
        """Every comment of lang in files, each a dict: file, line (from 1),
        text, kind, group, tool, banned."""
        out = []
        for r in comment_rows(lang, files if files is not None else self.by_lang.get(lang, [])):
            line = r["range"]["start"]["line"]
            first = r["range"]["byteOffset"]["start"] == 0
            kind, group, tool, banned = classify(r["text"], line, first)
            out.append(dict(file=r["file"], line=line + 1, text=r["text"], kind=kind, group=group,
                            tool=tool, banned=banned, lang=lang))
        return out

    def tool_evidence(self, tool):
        """Why a tool counts as configured, or None."""
        if tool in ALWAYS:
            return ALWAYS[tool]
        names = tool.split("/")
        for name in names:
            spec = TOOLS.get(name, {})
            for pat in spec.get("files", []):
                for f in self.kept:
                    if fnmatch.fnmatch(f, pat) or fnmatch.fnmatch(Path(f).name, pat) and "/" not in pat:
                        return f"{name}: {f}"
            for sec in spec.get("sections", []):
                for f in ("pyproject.toml", "setup.cfg", "tox.ini"):
                    if f in self.kept and re.search(r"(?m)^\[" + re.escape(sec) + r"(?:\.[^\]]*)?\]", self.text(f)):
                        return f"{name}: {f} has [{sec}]"
            pkg = self.package_json()
            for dep in spec.get("deps", []):
                for key in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
                    if dep in (pkg.get(key) or {}):
                        return f"{name}: package.json {key} has {dep}"
            for key in spec.get("keys", []):
                if key in pkg:
                    return f"{name}: package.json has {key}"
            for word in spec.get("words", []):
                for f in self.matching(COMMAND_FILES):
                    m = re.search(r"(?m)^.*(?<![\w@/.-])" + re.escape(word) + r"(?![\w.-]).*$", self.text(f))
                    if m:
                        return f"{name}: {f} runs it"
        return None

    def package_json(self):
        if "package.json" not in self.kept:
            return {}
        try:
            v = json.loads(self.text("package.json"))
            return v if isinstance(v, dict) else {}
        except ValueError:
            return {}

    def matching(self, pats):
        return [f for f in self.kept if any(fnmatch.fnmatch(f, p) for p in pats)]


def unguarded_comments(repo, path, marks):
    """Whole-line comments in a file ast-grep can't parse, each (line, text):
    lines starting with "--", or with any character of marks."""
    out = []
    for n, line in enumerate(repo.text(path).splitlines(), 1):
        s = line.strip()
        if s.startswith("--") if marks == "--" else s[:1] and s[0] in marks:
            out.append((n, s))
    return out


def yaml_run_comments(repo, path):
    """Shell comments inside a YAML `run: |` (or >) block: code in a string."""
    out, block = [], None
    for n, line in enumerate(repo.text(path).splitlines(), 1):
        indent = len(line) - len(line.lstrip())
        if block is not None:
            if line.strip() and indent <= block:
                block = None
            elif line.strip().startswith("#"):
                out.append((n, line.strip()))
                continue
            else:
                continue
        m = re.match(r"^(\s*)(?:-\s+)?run:\s*[|>][-+]?\s*$", line)
        if m:
            block = len(m.group(1))
    return out


def unguarded(repo):
    """[(type, path, [(line, text)])] for every file holding a comment
    ast-grep can't see, prose and directives alike."""
    out = []
    for f in repo.kept:
        p = Path(f)
        for name, test, marks in UNGUARDED:
            if test(p):
                c = unguarded_comments(repo, f, marks)
                if c:
                    out.append((name, f, c))
                break
    json_files = [f for f in repo.kept if f.endswith(".json")]
    if json_files:
        rows = sg(["--inline-rules", "{id: c, language: Json, rule: {kind: comment}}"], json_files)
        per = OrderedDict()
        for r in rows:
            per.setdefault(r["file"], []).append((r["range"]["start"]["line"] + 1, r["text"]))
        out += [("JSON", f, c) for f, c in per.items()]
    for f in repo.by_lang.get("YAML", []):
        c = yaml_run_comments(repo, f)
        if c:
            out.append(("shell in a YAML run: block", f, c))
    return out


def unguarded_in(repo, typ, path):
    """The comments of one file of an unguarded type, each (line, text)."""
    if not os.path.isfile(path):
        return []
    if typ == "JSON":
        rows = sg(["--inline-rules", "{id: c, language: Json, rule: {kind: comment}}"], [path])
        return [(r["range"]["start"]["line"] + 1, r["text"]) for r in rows]
    if typ.startswith("shell in a YAML"):
        return yaml_run_comments(repo, path)
    for name, _, marks in UNGUARDED:
        if name == typ:
            return unguarded_comments(repo, path, marks)
    return []


def prose_count(repo, typ, path):
    """How many of a file's unguarded comments aren't directives."""
    return sum(1 for n, t in unguarded_in(repo, typ, path)
               if classify(t, n - 1, n == 1)[0] not in ("directive", "unknown"))


def plural(n, word):
    return f"{n} {word}" + ("" if n == 1 else "s")


def where(items):
    per = Counter(i["file"] for i in items)
    return ", ".join(f"{f} {n}" for f, n in per.items())


def directive_groups(repo, comments):
    """OrderedDict group -> (class, evidence, [comments]), in table order."""
    groups = OrderedDict()
    order = {g: i for i, (g, *_rest) in enumerate(D)}
    ds = [c for c in comments if c["kind"] in ("directive", "unknown")]
    ds.sort(key=lambda c: (c["kind"] == "unknown", order.get(c["group"], 99), c["group"]))
    for c in ds:
        if c["group"] in groups:
            groups[c["group"]][2].append(c)
            continue
        if c["kind"] == "unknown":
            groups[c["group"]] = ("unknown", "not in section 2's table", [c])
            continue
        ev = repo.tool_evidence(c["tool"])
        if ev is None:
            groups[c["group"]] = ("remove", f"{TOOL_NAMES[c['tool']]} not configured", [c])
        elif c["banned"]:
            groups[c["group"]] = ("remove", f"banned form; {ev}", [c])
        else:
            groups[c["group"]] = ("keep", ev if ":" in ev else f"{TOOL_NAMES[c['tool']]}: {ev}", [c])
    return groups


def one_line(text):
    t = " ".join(text.split())
    return t if len(t) <= 80 else t[:77] + "..."


def inventory(scratch):
    repo = Repo()
    lines = [f"ast-grep {sg_version()}"]
    all_comments = []
    for lang, files in repo.by_lang.items():
        lines.append(f"language {lang} - {plural(len(files), 'file')}")
    for lang, files in repo.by_lang.items():
        cs = repo.comments(lang)
        Path(scratch, f"comments-{lang.replace('+', 'p')}.jsonl").write_text("".join(json.dumps(c) + "\n" for c in cs))
        all_comments += cs
        kinds = OrderedDict((k, []) for k in ("comment", "doc-comment", "directive", "suppression"))
        for c in cs:
            kinds["directive" if c["kind"] == "unknown" else c["kind"]].append(c)
        if lang == "Python":
            kinds["docstring"] = [dict(file=r["file"]) for r in docstring_rows(files)]
        for k, items in kinds.items():
            if items or k == "comment":
                lines.append(f"count {lang} {k} {len(items)}" + (f" - {where(items)}" if items else ""))
    ung_rows = []
    for typ, f, found in unguarded(repo):
        cs = [dict(zip(("kind", "group", "tool", "banned"), classify(text, n - 1, n == 1)),
                   file=f, line=n, text=text, lang=typ) for n, text in found]
        ung_rows += cs
        all_comments += [c for c in cs if c["kind"] != "comment"]
        prose = [c for c in cs if c["kind"] not in ("directive", "unknown")]
        if prose:
            lines.append(f"unguarded {typ} - {f} - {plural(len(prose), 'comment')}")
    Path(scratch, "comments-unguarded-inventory.jsonl").write_text("".join(json.dumps(c) + "\n" for c in ung_rows))
    for group, (cls, ev, cs) in directive_groups(repo, all_comments).items():
        c = cs[0]
        lines.append(f"directive {cls} {group} {len(cs)} - {ev} - {c['file']}:{c['line']} {one_line(c['text'])}")
    for c in [c for c in all_comments if c["kind"] == "suppression"]:
        lines.append(f"suppression {c['file']}:{c['line']}")
    for glob, why in repo.ignores:
        if why == "submodule":
            lines.append(f"ignore {glob} - submodule - its comments left out of the counts")
            continue
        rx = glob_re(glob)
        inside = [f for f in repo.files if rx.match(f) and os.path.isfile(f)]
        n = 0
        for lang in LANGUAGES:
            fs = [f for f in inside if language_of(f) == lang]
            if fs:
                n += len(comment_rows(lang, fs))
        lines.append(f"ignore {glob} - {why} - {plural(len(inside), 'file')}, {plural(n, 'comment')}")
    out = "\n".join(lines) + "\n"
    Path(scratch, "inventory.txt").write_text(out)
    sys.stdout.write(out)


def parse_rule(path):
    """What a rule file says, read line by line (no YAML module): id,
    language, comment kinds, exception regexes, ignores, fix."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    r = dict(path=path, id=None, language=None, kinds=[], exceptions=[], ignores=[], fix=False,
             text_elements=False)
    section, prev_follows = None, False
    for line in text.splitlines():
        m = re.match(r"^(\w[\w-]*):\s*(.*)$", line)
        if m:
            section = m.group(1)
            val = m.group(2).strip().strip("'\"")
            if section == "id":
                r["id"] = val
            elif section == "language":
                r["language"] = ALIASES.get(val.lower(), val)
            elif section == "fix":
                r["fix"] = True
            elif section == "ignores" and val.startswith("["):
                r["ignores"] += [x.strip().strip("'\"") for x in val.strip("[]").split(",") if x.strip()]
            continue
        if section == "ignores":
            m = re.match(r"^\s*-\s*(.+?)\s*$", line)
            if m:
                r["ignores"].append(m.group(1).strip("'\""))
        elif section == "rule":
            r["kinds"] += [k for k in re.findall(r"\bkind:\s*([a-z_]+)", line) if "comment" in k]
            if re.match(r"^\s{2}not:", line):
                section = "rule-not"
            elif "expression_statement" in line:
                r["kinds"].append("docstrings")
        if section == "rule-not":
            if "tag_name" in line:
                r["text_elements"] = True
            elif "regex:" in line and "follows" not in line and not prev_follows:
                found = re.findall(r"regex:\s*'((?:[^']|'')*)'", line)
                found += re.findall(r'regex:\s*"((?:[^"\\]|\\.)*)"', line)
                r["exceptions"] += [e.replace("''", "'") for e in found if e.startswith("^")]
            prev_follows = bool(re.search(r"\bfollows:\s*$", line))
    r["kinds"] = list(OrderedDict.fromkeys(r["kinds"]))
    r["exceptions"] = list(OrderedDict.fromkeys(r["exceptions"]))
    return r


def rule_dirs():
    if not os.path.isfile("sgconfig.yml"):
        return []
    text = Path("sgconfig.yml").read_text()
    m = re.search(r"(?m)^ruleDirs:\s*\[([^\]]*)\]", text)
    if m:
        return [x.strip().strip("'\"") for x in m.group(1).split(",") if x.strip()]
    m = re.search(r"(?m)^ruleDirs:\s*\n((?:\s+-\s*.+\n?)+)", text)
    return [x.strip().lstrip("-").strip().strip("'\"") for x in m.group(1).splitlines()] if m else []


def guard_rules(include_untracked=False):
    files = git("ls-files", "-z", *(["--others", "--exclude-standard", "--cached"] if include_untracked else []))
    out = []
    for f in sorted({os.fsdecode(x) for x in files.split(b"\0") if x}):
        if re.search(r"(?:^|/)no-(?:comments|docstrings)-[^/]*\.ya?ml$", f) and "rule-tests" not in f.split("/") \
                and not re.search(r"-test\.ya?ml$", f) and os.path.isfile(f):
            out.append(f)
    return out


def lint_commands(repo):
    """[(file, name, command text)] for each place a lint command runs
    ast-grep scan: a Makefile target, a package.json script, or a line."""
    out = []
    for f in repo.matching([p for p in COMMAND_FILES if p not in CI_FILES]):
        text = repo.text(f)
        if "ast-grep scan" not in text:
            continue
        if f == "package.json":
            for name, cmd in (repo.package_json().get("scripts") or {}).items():
                if "ast-grep scan" in str(cmd):
                    out.append((f, name, str(cmd)))
            continue
        target = None
        for line in text.splitlines():
            m = re.match(r"^([A-Za-z0-9_.-]+)\s*:(?!=)", line)
            if m:
                target = m.group(1)
            if "ast-grep scan" in line:
                out.append((f, target, line.strip()))
    return out


def audit(scratch):
    repo = Repo()
    rules = guard_rules()
    if not rules:
        out = "GUARD absent - no no-comments-* rule is tracked\n"
        Path(scratch, "audit.txt").write_text(out)
        sys.stdout.write(out)
        return
    parsed = [parse_rule(f) for f in rules]
    lines = [f"GUARD installed {' '.join(rules)}"]
    missing = 0

    def add(item, ok, why):
        nonlocal missing
        missing += 0 if ok else 1
        lines.append(f"{item} {'ok' if ok else 'missing'} - {why}")

    by_lang = OrderedDict()
    for r in parsed:
        by_lang.setdefault(r["language"], []).append(r)
    need = OrderedDict((lang, files) for lang, files in repo.by_lang.items())
    if "HTML" in need:
        for extra in ("JavaScript", "CSS"):
            need.setdefault(extra, need["HTML"])
    for lang, files in need.items():
        if lang in by_lang:
            add(f"rule {lang}", True, ", ".join(r["path"] for r in by_lang[lang]))
        else:
            add(f"rule {lang}", False, f"{plural(len(files), 'file')} ({files[0]}{', ...' if len(files) > 1 else ''}), "
                f"no rule has language: {lang}")

    flagged = []
    if os.path.isfile("sgconfig.yml"):
        flagged = sg(["--no-ignore", "hidden", "--globs", "!.git", "--filter", r"^no-(comments|docstrings)-"], ["."])
    flagged_at = {(r["file"].lstrip("./") if r["file"].startswith("./") else r["file"],
                   r["range"]["start"]["line"] + 1): r for r in flagged}
    for lang, rs in by_lang.items():
        if lang not in LANGUAGES:
            continue
        cs = repo.comments(lang)
        groups = directive_groups(repo, cs)
        for group, (cls, ev, items) in groups.items():
            if cls != "keep":
                continue
            hit = [c for c in items if (c["file"], c["line"]) in flagged_at]
            if hit:
                c = hit[0]
                rule = flagged_at[(c["file"], c["line"])]["ruleId"]
                rpath = next((r["path"] for r in parsed if r["id"] == rule), rule)
                fixes = any(r["fix"] for r in parsed if r["id"] == rule)
                more = f" and {len(hit) - 1} more" if len(hit) > 1 else ""
                add(f"exception {group}", False, f"{rpath} flags {c['file']}:{c['line']} {one_line(c['text'])}{more}"
                    + (", and its fix deletes it" if fixes else ""))
            else:
                add(f"exception {group}", True, f"no rule flags its {plural(len(items), 'comment')} ({ev})")

    for glob, why in repo.ignores:
        rx = glob_re(glob)
        inside = [f for f in repo.files if rx.match(f)] if why != "submodule" else []
        reach = []
        for r in parsed:
            exts = LANGUAGES.get(r["language"], (set(), None))[0]
            reaches = why == "submodule" or any(Path(f).suffix.lower() in exts for f in inside) or \
                (r["language"] in ("JavaScript", "TypeScript", "CSS") and any(f.endswith((".html", ".htm")) for f in inside))
            if not reaches:
                continue
            listed = any(glob_re(g).match((inside[0] if inside else glob.rstrip("*/") + "/x")) for g in r["ignores"])
            if not listed:
                reach.append(r)
        hits = [r for r in flagged if rx.match(r["file"][2:] if r["file"].startswith("./") else r["file"])]
        if reach:
            ex = f", and flags {plural(len(hits), 'comment')} there ({hits[0]['file'].lstrip('./')}:{hits[0]['range']['start']['line'] + 1})" if hits else ""
            add(f"ignores {glob}", False, f"{why}; {', '.join(r['path'] for r in reach)} "
                f"{('has' if len(reach) == 1 else 'have') + ' no ignores' if all(not r['ignores'] for r in reach) else ('does' if len(reach) == 1 else 'do') + ' not ignore it'}{ex}")
        else:
            add(f"ignores {glob}", True, f"{why}; every rule that reaches it ignores it")

    sg_text = Path("sgconfig.yml").read_text() if os.path.isfile("sgconfig.yml") else ""
    if "testConfigs" not in sg_text:
        add("tests", False, "sgconfig.yml has no testConfigs")
    else:
        test_ids = set()
        for f in repo.kept + [os.fsdecode(x) for x in git("ls-files", "-z", "--others", "--exclude-standard").split(b"\0") if x]:
            if re.search(r"\.ya?ml$", f) and ("test" in f) and os.path.isfile(f):
                test_ids |= set(re.findall(r"(?m)^id:\s*(\S+)", Path(f).read_text(errors="replace")))
        lacking = [r["id"] for r in parsed if r["id"] not in test_ids]
        add("tests", not lacking, "no rule test has id: " + ", ".join(lacking) if lacking
            else "a rule test for each rule")

    lints = lint_commands(repo)
    if not lints:
        searched = repo.matching([p for p in COMMAND_FILES if p not in CI_FILES])
        add("lint", False, "no lint command runs ast-grep scan (searched: "
            + (", ".join(searched) if searched else "no Makefile, package.json or other command file") + ")")
    else:
        f, name, cmd = lints[0]
        body = repo.text(f)
        lacks = [what for what, rx in (("ast-grep test", r"ast-grep test"), ("--no-ignore hidden", r"--no-ignore hidden"),
                                        ("the ast-grep-ignore ban", r"ast-grep\[-\]ignore|ast-grep-ignore"))
                 if not re.search(rx, cmd if f == "package.json" else body)]
        where_ = f"{f} {'script' if f == 'package.json' else 'target'} {name}" if name else f
        add("lint", not lacks, f"{where_} runs ast-grep scan" + (", without " + ", ".join(lacks) if lacks else
                                                                 ", ast-grep test and the ast-grep-ignore ban"))
    ci = repo.matching(CI_FILES)
    runs = []
    for f in ci:
        text = repo.text(f)
        calls = ["ast-grep scan"]
        for lf, name, _ in lints:
            if name and lf == "package.json":
                calls += [f"npm run {name}", f"pnpm run {name}", f"pnpm {name}", f"yarn {name}", f"bun run {name}"]
            elif name:
                calls += [f"make {name}", f"make -s {name}", f"just {name}", f"task {name}"]
        hit = [c for c in calls if re.search(re.escape(c) + r"(?![\w-])", text)]
        if hit:
            runs.append((f, hit[0]))
    if runs:
        add("ci", True, f"{runs[0][0]} runs {runs[0][1]}")
    else:
        add("ci", False, ("no CI workflow runs ast-grep scan" + (" or the lint command" if lints else ""))
            + f" (searched: {', '.join(ci) if ci else 'no CI workflow in the repo'})")
    lines.append(f"AUDIT {missing} missing")
    out = "\n".join(lines) + "\n"
    Path(scratch, "audit.txt").write_text(out)
    sys.stdout.write(out)


def read(scratch, name, need=True):
    p = Path(scratch, name)
    if not p.is_file():
        if need:
            die(f"report: {p} is missing; run the step that writes it first", 1)
        return None
    return p.read_text(encoding="utf-8", errors="replace")


def skill_version():
    here = Path(__file__).resolve().parent.parent
    marker = here.parent / ".jackey8616-skills"
    if marker.is_file():
        m = re.match(r"#\s*\S+\s*@\s*(\S+)", marker.read_text().splitlines()[0] if marker.read_text() else "")
        if m:
            return m.group(1)
    p = subprocess.run(["git", "-C", str(here), "rev-parse", "--short", "HEAD"], capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else "unknown"


def changed_files(base):
    names = git("diff", "--name-only", "-z", base, "--").split(b"\0")
    names += git("ls-files", "--others", "--exclude-standard", "-z").split(b"\0")
    return sorted({os.fsdecode(n) for n in names if n})


def added_lines(base, path):
    if subprocess.run(["git", "cat-file", "-e", f"{base}:{path}"], capture_output=True).returncode != 0:
        try:
            return Path(path).read_text(errors="replace").splitlines()
        except OSError:
            return []
    diff = git("diff", "-U0", base, "--", path).decode("utf-8", "replace")
    return [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++")]


def cell(s):
    return s.replace("|", "\\|")


def checks_table(scratch):
    names = []
    for line in read(scratch, "checks.txt").splitlines():
        if line.strip():
            names.append(line.split(":", 1)[0].strip())

    def status(d):
        out = {}
        for line in (read(scratch, f"{d}/status.txt") or "").splitlines():
            m = re.match(r"^(.*?)  (absent|exit \d+)$", line)
            if m:
                out[m.group(1)] = m.group(2)
        return out

    def counts(d, name, st):
        if not st or st == "absent":
            return st or "not run"
        log = read(scratch, f"{d}/{name}.log", need=False) or ""
        found = re.findall(r"(?m)^(?:Ran \d+ tests?.*|=+ .*\b(?:passed|failed)\b.*=+|Tests?:? .*\b(?:passed|failed)\b.*|"
                           r"OK(?: \(.*\))?|FAILED \(.*\))\s*$", log)
        summary = "; ".join(" ".join(f.strip("= ").split()) for f in found[-2:])
        return st + (f" ({summary})" if summary else "")

    before, after = status("before"), status("after")
    rows = ["| Check | Before | After |", "| ----- | ------ | ----- |"]
    for n in names:
        rows.append(f"| {n} | {cell(counts('before', n, before.get(n)))} | {cell(counts('after', n, after.get(n)))} |")
    return rows


def report(scratch):
    base = read(scratch, "base").strip()
    inv = read(scratch, "inventory.txt")
    ledger = [json.loads(line) for line in read(scratch, "removed-comments.jsonl").splitlines() if line.strip()]
    read(scratch, "after/status.txt")
    repo = Repo()
    out = [f"## Annotation guard - {Path.cwd().name}", f"setup-annotation-guard @ {skill_version()}"]

    pin = "not pinned"
    for f in repo.kept:
        text = repo.text(f) if not f.endswith((".md", ".lock")) else ""
        m = re.search(r"@ast-grep/cli\"?\s*:\s*\"([^\"]+)\"", text)
        if m and f.endswith("package.json"):
            pin = f"a dev dependency in {f} ({m.group(1)})"
            break
        m = re.search(r"ast-grep-cli\s*[=~]=\s*([\w.]+)|@ast-grep/cli@([\w.]+)", text)
        if m:
            how = "an install step in CI" if any(fnmatch.fnmatch(f, p) for p in CI_FILES) else "a dev dependency"
            pin = f"{how}, {f} ({m.group(1) or m.group(2)})"
            break
    out.append(f"ast-grep {sg_version()}, pinned via {pin}")

    out += ["", "## Rules", "| Language | Comment kinds | Exceptions | Ignored paths |",
            "| -------- | ------------- | ---------- | ------------- |"]
    rules = guard_rules(include_untracked=True)
    for f in rules:
        r = parse_rule(f)
        exc = [f"`{cell(e)}`" for e in r["exceptions"]]
        if r["text_elements"]:
            exc.append("comments inside HTML text elements")
        out.append(f"| {r['language']} | {', '.join(r['kinds']) or 'none'} | {', '.join(exc) or 'none'} | "
                   f"{', '.join('`' + cell(g) + '`' for g in r['ignores']) or 'none'} |")
    if not rules:
        out.append("| none | | | |")

    changed = changed_files(base)
    guard_files = [f for f in changed if f == "sgconfig.yml" or f in rules
                   or f.split("/")[0] in ("rules", "rule-tests") or "rule-tests/" in f]
    out += ["", "## Wired into"]
    wired = []
    for f in changed:
        if f in guard_files:
            continue
        hits = [line.strip() for line in added_lines(base, f) if re.search(r"ast-grep|\blint\b", line)]
        if hits:
            wired.append(f)
            out.append(f"- `{f}`: " + ", ".join(f"`{h}`" for h in hits))
    if not wired:
        out.append("- none")

    out += ["", "## Cleanup"]
    files = list(OrderedDict.fromkeys(r["file"] for r in ledger))
    fmt = (read(scratch, "formatter", need=False) or "").strip() or "none"
    out.append(f"{plural(len(ledger), 'comment')} removed across {plural(len(files), 'file')}. "
               f"tidy.py, then formatter: {fmt}.")
    extra = []
    ug = read(scratch, "comments-unguarded.jsonl", need=False)
    if ug is not None:
        extra.append(f"comments-unguarded.jsonl, {plural(sum(1 for l in ug.splitlines() if l.strip()), 'row')}")
    sup = read(scratch, "suppressions.txt", need=False)
    if sup and sup.strip():
        extra.append(f"suppressions.txt, {plural(sum(1 for l in sup.splitlines() if l.strip()), 'line')}")
    ledger_path = os.path.join(os.path.abspath(scratch), "removed-comments.jsonl")
    out.append(f"Ledger: {ledger_path}, {plural(len(ledger), 'row')}"
               + (f"; plus {' and '.join(extra)}" if extra else "") + f". Base: {base}.")

    out += ["", "## Unguarded"]
    by_type = OrderedDict()
    for line in inv.splitlines():
        m = re.match(r"^unguarded (.+?) - (.+) - (\d+) comments?$", line)
        if m:
            by_type.setdefault(m.group(1), []).append((m.group(2), int(m.group(3))))
    now = {f: prose_count(repo, typ, f) for typ, entries in by_type.items() for f, _ in entries}
    cleaned = []
    for typ, entries in by_type.items():
        total = sum(n for _, n in entries)
        left = [(f, now.get(f, 0)) for f, _ in entries if now.get(f, 0)]
        if not left:
            state = "removed by hand"
            cleaned += [f for f, _ in entries]
        elif all(now.get(f, 0) == n for f, n in entries):
            state = "left"
        else:
            state = "partly removed, " + ", ".join(f"{plural(n, 'comment')} left in {f}" for f, n in left)
            cleaned += [f for f, n in entries if now.get(f, 0) < n]
        out.append(f"- {typ} ({', '.join(f for f, _ in entries)}) - {plural(len(entries), 'file')}, "
                   f"{plural(total, 'comment')} - {state}")
    if not by_type:
        out.append("- none")

    out += ["", "## Directives removed, tool not configured"]
    removed = [m.groups() for m in re.finditer(r"(?m)^directive remove (.+?) (\d+) - (.+?) - (.+)$", inv)]
    for group, n, why, ex in removed:
        out.append(f"- {group} - {n} - {why}")
    if not removed:
        out.append("- none")

    out += ["", "## Verification"] + checks_table(scratch)

    cleanup = sorted(set(files) | set(cleaned))
    guard = sorted(set(guard_files) | set(wired))
    both = [f for f in cleanup if f in guard]
    out += ["", "## Commits",
            "Nothing is committed: everything is in the working tree. Commit it in two commits, in this order, "
            "so each one passes lint:",
            f"1. The cleanup, the comments removed: {', '.join(cleanup) or 'no file'}.",
            f"2. The guard, the rules and their wiring: {', '.join(guard) or 'no file'}.",
            "",
            "The guard alone would fail lint on the comments still there.",
            "",
            "- A file changed by both needs its hunks split"
            + (f": {', '.join(both)}." if both else "; none is, here.")
            + " Interactively, `git add -p`. Without a terminal: take the guard's lines out of the file, stage it "
            "with the cleanup and commit, put the lines back, then stage and commit the guard.",
            "- The cleanup commit belongs in `.git-blame-ignore-revs` only if it survives merging. A squash merge "
            "folds both commits into one, and ignoring that hides the guard too. Squash-only repo: merge this one "
            "with a rebase or merge commit, or skip `.git-blame-ignore-revs`.",
            "",
            f"The ledger is in {os.path.abspath(scratch)}, which goes with this session: copy it out to go through "
            "it elsewhere.",
            "REPORT done"]
    sys.stdout.write("\n".join(out) + "\n")


def main():
    if len(sys.argv) != 3 or sys.argv[1] not in ("inventory", "audit", "report"):
        die("usage: guard.py inventory|audit|report SCRATCHPAD")
    scratch = sys.argv[2]
    if not os.path.isdir(scratch):
        die(f"{scratch}: not a directory")
    if subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True).returncode != 0:
        die("not in a git repository: run it from the repo root")
    try:
        subprocess.run(["ast-grep", "--version"], capture_output=True)
    except FileNotFoundError:
        die("ast-grep not found on PATH")
    {"inventory": inventory, "audit": audit, "report": report}[sys.argv[1]](scratch)


if __name__ == "__main__":
    main()
