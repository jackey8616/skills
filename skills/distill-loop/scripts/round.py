#!/usr/bin/env python3
"""The check behind round.sh, which runs it as:

    python3 round.py <round.md> <n>

See round.sh for what it checks and prints. Standard library only.
"""
import re
import sys

LIMIT = 10
SECTIONS = ("Wants", "Contradictions", "Open points")
WANTS = ("What", "Why", "Limits")
NONE = ("None", "None.")


def usage(text):
    print(f"usage: {text}", file=sys.stderr)
    sys.exit(2)


def label(line, name):
    """The text after `<name>:` on a line, list marker and bold allowed, or None."""
    m = re.match(r"\s*(?:[-*]\s+)?(?:\*\*|__)?" + re.escape(name) + r"(?:\*\*|__)?\s*:(?:\*\*|__)?(.*)$", line, re.I)
    return m.group(1).strip() if m else None


def check(lines):
    problems = []
    heads = [(i, l[3:].strip()) for i, l in enumerate(lines) if l.startswith("## ")]
    names = [n for _, n in heads]
    for n in names:
        if n not in SECTIONS:
            problems.append(f"## {n}: not a section of a round; they are " + ", ".join(SECTIONS))
    for n in SECTIONS:
        if names.count(n) == 0:
            problems.append(f"## {n}: missing")
        elif names.count(n) > 1:
            problems.append(f"## {n}: appears {names.count(n)} times")
    known = [n for n in names if n in SECTIONS]
    if not problems and known != list(SECTIONS):
        problems.append("sections out of order; a round has " + ", ".join(SECTIONS))
    first = heads[0][0] if heads else len(lines)
    if any(l.strip() and not l.startswith("# ") for l in lines[:first]):
        problems.append("text before the first section")

    body = {}
    for k, (i, n) in enumerate(heads):
        end = heads[k + 1][0] if k + 1 < len(heads) else len(lines)
        body.setdefault(n, lines[i + 1:end])

    if "Wants" in body:
        for w in WANTS:
            found = [label(l, w) for l in body["Wants"] if label(l, w) is not None]
            if not found:
                problems.append(f"## Wants: no `{w}:` line")
            elif not found[0]:
                problems.append(f"## Wants: `{w}:` is empty")

    if "Contradictions" in body:
        text = [l.strip() for l in body["Contradictions"] if l.strip()]
        if not text:
            problems.append("## Contradictions: empty; with none, it holds None")
        elif text not in ([n] for n in NONE):
            items = [l for l in text if re.match(r"(?:[-*]|\d+[.)])\s+\S", l)]
            if not items:
                problems.append("## Contradictions: neither None nor a list, one item a contradiction")

    points = 0
    if "Open points" in body:
        lines_ = body["Open points"]
        text = [l.strip() for l in lines_ if l.strip()]
        if not text:
            problems.append("## Open points: empty; with none open, it holds None")
        elif text not in ([n] for n in NONE):
            starts = [i for i, l in enumerate(lines_) if re.match(r"\d+[.)]\s", l)]
            if not starts:
                problems.append("## Open points: neither None nor a numbered list, one item a point")
            elif any(l.strip() for l in lines_[:starts[0]]):
                problems.append("## Open points: text before the first point")
            for k, s in enumerate(starts):
                end = starts[k + 1] if k + 1 < len(starts) else len(lines_)
                item = lines_[s:end]
                n = re.match(r"(\d+)", item[0]).group(1)
                question = re.sub(r"^\d+[.)]\s*", "", item[0]).strip()
                if not question or label(question, "Options") is not None or label(question, "Default") is not None:
                    problems.append(f"## Open points: point {n} has no question on its first line")
                for want in ("Options", "Default"):
                    found = [label(l, want) for l in item[1:] if label(l, want) is not None]
                    if not found or not found[0]:
                        problems.append(f"## Open points: point {n} has no {want.lower()}; "
                                        f"each point has an `Options:` line and a `Default:` line")
            points = len(starts)
    return problems, points


def main(argv):
    if len(argv) != 2:
        usage("round.sh <round.md> <n>")
    path, n = argv
    if not re.fullmatch(r"[1-9]\d*", n):
        usage(f"round.sh <round.md> <n>: the round's number, from 1; got {n!r}")
    try:
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        print(f"round: no file at {path}")
        print("ROUND refused")
        return 1
    except (OSError, UnicodeDecodeError) as e:
        print(f"round: can not be read: {e}")
        print("ROUND refused")
        return 1
    problems, points = check(lines)
    if problems:
        for p in problems:
            print(p)
        print("ROUND refused")
        return 1
    count = f"{points} point{'' if points == 1 else 's'} open"
    n = int(n)
    if n > LIMIT:
        print(f"ROUND {n} of {LIMIT} · past the limit · {count}")
    else:
        print(f"ROUND {n} of {LIMIT} · {count}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
