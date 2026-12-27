#!/usr/bin/env python3
"""The check behind check.sh, which runs it as:

    python3 check.py <template> <file>

See check.sh for what it checks. Standard library only.
"""
import os
import re
import sys

TO_DECIDE = "To decide"
STARTS = ("> Draft.", "> Ready to hand over.")


def fail(reason):
    print(reason)
    print("HANDOVER fail")
    sys.exit(1)


def norm(text):
    return " ".join(text.split())


def parse(lines):
    """Each line's kind: title, heading, fence (in or around a fenced block) or text."""
    kinds = []
    fence = None
    for line in lines:
        if fence:
            s = line.rstrip(" \t")
            if s and set(s) == {fence[0]} and len(s) >= fence[1]:
                fence = None
            kinds.append("fence")
            continue
        m = re.match(r"(`{3,}|~{3,})", line)
        if m:
            fence = (m.group(1)[0], len(m.group(1)))
            kinds.append("fence")
        elif line.startswith("# "):
            kinds.append("title")
        elif line.startswith("## "):
            kinds.append("heading")
        else:
            kinds.append("text")
    return kinds


def sections(lines, kinds):
    """Headings in order, as (name, body lines, body kinds)."""
    out = []
    for i, k in enumerate(kinds):
        if k == "heading":
            j = i + 1
            while j < len(lines) and kinds[j] not in ("heading", "title"):
                j += 1
            out.append((lines[i][3:].strip(), lines[i + 1:j], kinds[i + 1:j]))
    return out


def status_of(lines, kinds):
    """The status line: the first line after the title that is not blank."""
    for i in range(1, len(lines)):
        if lines[i].strip():
            return lines[i] if kinds[i] == "text" and lines[i].startswith(">") else None
    return None


def read(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read().splitlines()
    except FileNotFoundError:
        fail(f"{what}: no file at {path}")
    except (OSError, UnicodeDecodeError) as e:
        fail(f"{what}: can not be read: {e}")


def lis(seq):
    """Indexes of one longest increasing subsequence of seq."""
    best = []
    for i in range(len(seq)):
        chain = [i]
        for c in best:
            if seq[c[-1]] < seq[i] and len(c) + 1 > len(chain):
                chain = c + [i]
        best.append(chain)
    return set(max(best, key=len)) if best else set()


args = sys.argv[1:]
template_path, args = args[0], args[1:]
if len(args) != 1:
    fail(f"usage: check.sh <file> (got {len(args)} arguments)")
if not os.path.isfile(template_path):
    fail(f"template: not found at {template_path}")
tlines = read(template_path, "template")
doc = args[0]
if not os.path.isfile(doc):
    fail(f"document: no file at {doc}")
lines = read(doc, "document")

tkinds = parse(tlines)
ttitle = next((norm(l[2:]) for l, k in zip(tlines, tkinds) if k == "title"), None)
tstatus = status_of(tlines, tkinds)
tsections = sections(tlines, tkinds)
tnames = [n for n, _, _ in tsections]
tbodies = {n: norm("\n".join(b)) for n, b, _ in tsections}
if not tnames:
    fail(f"template: no `## ` heading in {template_path}")

kinds = parse(lines)
problems = []

titles = [i for i, k in enumerate(kinds) if k == "title"]
status = None
if not titles or titles[0] != 0:
    problems.append("title: the first line is not a `# ` title")
else:
    if not norm(lines[0][2:]):
        problems.append("title: empty")
    elif norm(lines[0][2:]) == ttitle:
        problems.append("title: still the template's")
    status = status_of(lines, kinds)
    if status is None:
        problems.append("status line: missing; the first line after the title that is not blank must be a `>` line")
    elif tstatus is not None and norm(status) == norm(tstatus):
        problems.append("status line: still the template's")
    elif not status.startswith(STARTS):
        problems.append("status line: does not start `> Draft.` or `> Ready to hand over.`")
        status = None
if len(titles) > 1:
    problems.append(f"title: {len(titles)} `# ` titles, one allowed")

secs = sections(lines, kinds)
names = [n for n, _, _ in secs]
for n in names:
    if n not in tnames:
        problems.append(f"## {n}: not a heading of the template")
for n in tnames:
    c = names.count(n)
    if c == 0:
        problems.append(f"## {n}: missing")
    elif c > 1:
        problems.append(f"## {n}: appears {c} times")

known = []
for n in names:
    if n in tnames and n not in known:
        known.append(n)
keep = lis([tnames.index(n) for n in known])
for i, n in enumerate(known):
    if i not in keep:
        problems.append(f"## {n}: out of order; the template has " + ", ".join(tnames))

bodies = {}
empty = set()
for n, body, bkinds in secs:
    if n not in tnames or n in bodies:
        continue
    text = norm("\n".join(body))
    bodies[n] = text
    content = [l for l, k in zip(body, bkinds) if l.strip() and not (k == "text" and l.startswith("### "))]
    if not content:
        empty.add(n)
        problems.append(f"## {n}: empty; a section with nothing to say holds None")
    elif text == tbodies[n]:
        problems.append(f"## {n}: still the template's text")

# An empty To decide is named as empty above, not set against the status line.
if status is not None and TO_DECIDE in bodies and TO_DECIDE not in empty:
    none = bodies[TO_DECIDE] in ("None", "None.")
    if status.startswith("> Draft.") and none:
        problems.append(f"## {TO_DECIDE}: holds None, so the status line starts `> Ready to hand over.`, not `> Draft.`")
    if status.startswith("> Ready to hand over.") and not none:
        problems.append(f"## {TO_DECIDE}: holds an open point, so the status line starts `> Draft.`, not `> Ready to hand over.`")

for p in problems:
    print(p)
print("HANDOVER fail" if problems else "HANDOVER ok")
sys.exit(1 if problems else 0)
