#!/usr/bin/env python3
"""The renderer behind points.sh, which runs it as:

    python3 points.py <points.json>

See points.sh for the data it reads, what it refuses and what it prints.
Standard library only.
"""
import json
import os
import re
import subprocess
import sys

POINT_KEYS = {"number", "total", "origin", "topic", "background", "facts", "problem",
              "options", "recommended", "why", "table", "sub"}
OPTION_KEYS = {"name", "means", "pros", "cons"}
ROW_KEYS = {"row", "cells"}
SUB_KEYS = {"question", "options", "recommended", "why"}
SOURCES = ("file", "command", "link", "user")
FACT_KEYS = {"fact", "lines", "output", *SOURCES}
MARKS = ("\u2705", "\u274c", "\u26a0")  # ✅ ❌ ⚠ (U+FE0F after ⚠ or not)
LETTERS = "abcdefghijklmnopqrstuvwxyz"
ROMAN = ["i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"]
RANGE = re.compile(r"\s*([1-9]\d*)\s*(?:[-\u2013]\s*([1-9]\d*)\s*)?$")


def usage(text):
    print(f"usage: {text}", file=sys.stderr)
    sys.exit(2)


def text(v):
    """A non-empty string's text, stripped; None for anything else."""
    return v.strip() if isinstance(v, str) and v.strip() else None


def line(v):
    """Text on one line: inner whitespace runs, newlines among them, made one space."""
    return " ".join(v.split())


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def label_of(v, labels):
    """The label a recommendation names, "b" or "(b)", if it is one of labels."""
    if not isinstance(v, str):
        return None
    v = v.strip().strip("()").strip().lower()
    return v if v in labels else None


def repo_root():
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.strip()
    except OSError:
        pass
    return os.getcwd()


def unknown(where, obj, keys, problems):
    for k in sorted(set(obj) - keys):
        problems.append(f"{where}: unknown field `{k}`")


def check_fact(where, fact, root, problems):
    if not isinstance(fact, dict):
        problems.append(f"{where}: not an object with `fact` and its source")
        return
    unknown(where, fact, FACT_KEYS, problems)
    if not text(fact.get("fact")):
        problems.append(f"{where}: no `fact`, the fact itself")
    kinds = [k for k in SOURCES if k in fact]
    if not kinds:
        problems.append(f"{where}: no source; a fact's source is a `file` with its `lines`, "
                        f"a `command` with its `output`, a `link`, or the `user`'s own words")
        return
    if len(kinds) > 1:
        problems.append(f"{where}: more than one source ({', '.join(kinds)}); give one")
        return
    kind = kinds[0]
    if kind != "file" and "lines" in fact:
        problems.append(f"{where}: `lines` goes with a `file` source only")
    if kind != "command" and "output" in fact:
        problems.append(f"{where}: `output` goes with a `command` source only")
    if kind == "file":
        path = text(fact.get("file"))
        if not path:
            problems.append(f"{where}: the file source is empty")
            return
        lines = fact.get("lines")
        m = RANGE.match(str(lines)) if (is_int(lines) and lines > 0) or isinstance(lines, str) else None
        if lines is None:
            problems.append(f"{where}: the file source {path} has no `lines`, a line or a range of lines")
        elif not m or (m.group(2) and int(m.group(2)) < int(m.group(1))):
            problems.append(f"{where}: `lines` {lines!r} is not a line or a range of lines, such as 21 or \"696-715\"")
            m = None
        full = os.path.join(root, path)
        if not os.path.isfile(full):
            problems.append(f"{where}: no file {path} from the repo's root, {root}")
            return
        if m:
            try:
                with open(full, "rb") as f:
                    count = len(f.read().decode("utf-8", "replace").splitlines())
            except OSError as e:
                problems.append(f"{where}: {path} can't be read: {e}")
                return
            last = int(m.group(2) or m.group(1))
            if last > count:
                problems.append(f"{where}: {path} has {count} lines; line {last} is past its end")
    elif kind == "command":
        if not text(fact.get("command")):
            problems.append(f"{where}: the command source is empty")
        if not text(fact.get("output")):
            problems.append(f"{where}: the command source has no `output`, what it printed")
    elif not text(fact.get(kind)):
        problems.append(f"{where}: the {kind} source is empty")


def check_point(k, p, root, problems):
    """Each thing wrong with the file's k-th point, named by its number, or
    by its place in the file when it has none."""
    number = p.get("number") if isinstance(p, dict) else None
    where = f"point {number}" if is_int(number) else f"the file's point {k}"
    if not isinstance(p, dict):
        problems.append(f"{where}: not an object")
        return
    unknown(where, p, POINT_KEYS, problems)
    total = p.get("total")
    if not is_int(total) or total < 1:
        problems.append(f"{where}: no `total`, a whole number from 1")
    if not is_int(number) or number < 1 or (is_int(total) and number > total):
        problems.append(f"{where}: no `number` from 1 to its total")
    if "origin" in p and not isinstance(p["origin"], str):
        problems.append(f"{where}: `origin` is not text")
    for key, what in (("topic", "what the point is about"), ("background", "what the thing is and why it exists"),
                      ("problem", "why a decision is needed")):
        if not text(p.get(key)):
            problems.append(f"{where}: no `{key}`, {what}")

    facts = p.get("facts")
    if not isinstance(facts, list) or not facts:
        problems.append(f"{where}: no fact; a point needs at least one, with its source")
    else:
        for i, f in enumerate(facts, 1):
            check_fact(f"{where}: fact {i}", f, root, problems)

    options = p.get("options")
    n = 0
    if not isinstance(options, list) or len(options) < 2:
        problems.append(f"{where}: fewer than two options")
    elif len(options) > len(LETTERS):
        problems.append(f"{where}: more than {len(LETTERS)} options")
    else:
        n = len(options)
        for i, o in enumerate(options):
            w = f"{where}: option ({LETTERS[i]})"
            if not isinstance(o, dict):
                problems.append(f"{w}: not an object")
                continue
            unknown(w, o, OPTION_KEYS, problems)
            if not text(o.get("name")):
                problems.append(f"{w}: no `name`, its short name")
            if not text(o.get("means")):
                problems.append(f"{w}: no `means`, what it means")
            for key, what in (("pros", "pro"), ("cons", "con")):
                v = o.get(key)
                if not isinstance(v, list) or not v or not all(text(x) for x in v):
                    problems.append(f"{w}: no `{key}`; it needs at least one {what}, each a line of text")
    if not label_of(p.get("recommended"), LETTERS[:n] if n else LETTERS):
        problems.append(f"{where}: no recommendation; `recommended` names one of its options by its label, such as \"b\"")
    if not text(p.get("why")):
        problems.append(f"{where}: no `why` for the recommendation")

    table = p.get("table")
    if table is None:
        problems.append(f"{where}: no table")
    elif not isinstance(table, list) or not table:
        problems.append(f"{where}: the table has no row")
    else:
        for i, r in enumerate(table, 1):
            w = f"{where}: table row {i}"
            if not isinstance(r, dict):
                problems.append(f"{w}: not an object")
                continue
            unknown(w, r, ROW_KEYS, problems)
            if not text(r.get("row")):
                problems.append(f"{w}: no `row`, what it compares")
            cells = r.get("cells")
            if not isinstance(cells, list):
                problems.append(f"{w}: no `cells`, one for each option")
                continue
            if n and len(cells) != n:
                problems.append(f"{w}: {len(cells)} cells for {n} options; a cell for each option, in order")
            for j, c in enumerate(cells):
                lab = f"({LETTERS[j]})" if j < len(LETTERS) else f"#{j + 1}"
                if not isinstance(c, str) or not c.strip().startswith(MARKS):
                    problems.append(f"{w}: the cell for {lab} doesn't start with \u2705, \u274c or \u26a0\ufe0f")

    if "sub" in p:
        sub = p["sub"]
        if isinstance(sub, list):
            if len(sub) > 1:
                problems.append(f"{where}: {len(sub)} sub-questions; a point has at most one, "
                                f"and one that needs more is a point of its own")
                return
            sub = sub[0] if sub else None
        w = f"{where}: sub-question"
        if not isinstance(sub, dict):
            problems.append(f"{w}: not an object with `question`, `options`, `recommended` and `why`")
            return
        unknown(w, sub, SUB_KEYS, problems)
        if not text(sub.get("question")):
            problems.append(f"{w}: no `question`")
        so = sub.get("options")
        if not isinstance(so, list) or len(so) < 2:
            problems.append(f"{w}: fewer than two options")
            so = []
        elif len(so) > len(ROMAN):
            problems.append(f"{w}: more than {len(ROMAN)} options")
            so = []
        else:
            for i, o in enumerate(so):
                if not text(o):
                    problems.append(f"{w}: option ({ROMAN[i]}) is not a line of text")
        if not label_of(sub.get("recommended"), ROMAN[:len(so)] if so else ROMAN):
            problems.append(f"{w}: no recommendation; `recommended` names one of its options by its label, such as \"i\"")
        if not text(sub.get("why")):
            problems.append(f"{w}: no `why` for the recommendation")


def cell(v):
    return line(v).replace("|", "\\|")


def source(f):
    if "file" in f:
        lines = str(f["lines"]).strip().replace(" ", "").replace("\u2013", "-")
        return f"`{line(f['file'])}:{lines}`"
    if "command" in f:
        return f"`{line(f['command'])}` \u2192 `{line(f['output'])}`"
    if "link" in f:
        return line(f["link"])
    return "\u201c" + line(f["user"]) + "\u201d"


def either(labels):
    labels = [f"({l})" for l in labels]
    return ", ".join(labels[:-1]) + " or " + labels[-1] + "?"


def render(points):
    out = []
    for p in points:
        n = len(p["options"])
        rec = label_of(p["recommended"], LETTERS[:n])
        origin = text(p.get("origin"))
        head = f"Point {p['number']} of {p['total']}" + (f" ({line(origin)})" if origin else "")
        out.append(f"**{head}: {line(p['topic'])}**")
        out.append("")
        out.append(f"**Background.** {p['background'].strip()}")
        out.append("")
        out.append("**Facts.**")
        for f in p["facts"]:
            out.append(f"- {line(f['fact'])} ({source(f)})")
        out.append("")
        out.append(f"**Problem.** {p['problem'].strip()}")
        out.append("")
        for i, o in enumerate(p["options"]):
            out.append(f"**({LETTERS[i]}) {line(o['name'])}**")
            out.append(f"- What it means: {line(o['means'])}")
            out.append("- Pros: " + "; ".join(line(x) for x in o["pros"]))
            out.append("- Cons: " + "; ".join(line(x) for x in o["cons"]))
            out.append("")
        out.append(f"**Recommended: ({rec}).** {line(p['why'])}")
        out.append("")
        sub = p.get("sub")
        if isinstance(sub, list):
            sub = sub[0] if sub else None
        if sub:
            srec = label_of(sub["recommended"], ROMAN[:len(sub["options"])])
            out.append(f"**And:** {line(sub['question'])}")
            for i, o in enumerate(sub["options"]):
                mark = f" \u2014 **Recommended:** {line(sub['why'])}" if ROMAN[i] == srec else ""
                out.append(f"- ({ROMAN[i]}) {line(o)}{mark}")
            out.append("")
        out.append("| | " + " | ".join(f"({LETTERS[i]}) {cell(o['name'])}" for i, o in enumerate(p["options"])) + " |")
        out.append("|---|" + "---|" * n)
        for r in p["table"]:
            out.append(f"| {cell(r['row'])} | " + " | ".join(cell(c) for c in r["cells"]) + " |")
        out.append("")

    asks, like = [], []
    for p in points:
        n = len(p["options"])
        sub = p.get("sub")
        if isinstance(sub, list):
            sub = sub[0] if sub else None
        q = either(LETTERS[:n])
        a = label_of(p["recommended"], LETTERS[:n])
        if sub:
            q += " And " + either(ROMAN[:len(sub["options"])])
            a += " " + label_of(sub["recommended"], ROMAN[:len(sub["options"])])
        asks.append(q if len(points) == 1 else f"Point {p['number']}: {q}")
        like.append(a if len(points) == 1 else f"{p['number']}{a}")
    if len(points) == 1:
        out.append(asks[0])
    else:
        out.append(" ".join(asks) + " Answer like " + " ".join(like))
    return "\n".join(out) + "\n"


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8")
    if len(argv) != 1:
        usage("points.sh <points.json>")
    path = argv[0]
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        print(f"points: no file at {path}")
        print("POINTS refused")
        return 1
    except (OSError, UnicodeDecodeError) as e:
        print(f"points: can not be read: {e}")
        print("POINTS refused")
        return 1
    except json.JSONDecodeError as e:
        print(f"points: not valid JSON: {e}")
        print("POINTS refused")
        return 1
    if not isinstance(data, list) or not data:
        print("points: holds no point; the file is a JSON list, one object a point")
        print("POINTS refused")
        return 1
    root = repo_root()
    problems = []
    for k, p in enumerate(data, 1):
        check_point(k, p, root, problems)
    if problems:
        for p in problems:
            print(p)
        print("POINTS refused")
        return 1
    sys.stdout.write(render(data))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
