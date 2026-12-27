#!/usr/bin/env python3
"""What resolve.sh and pass.sh run, as:

    python3 cold_read.py resolve [--no-reader] [--into <dir>] <arguments>
    python3 cold_read.py pass [--second] <document>

See each script for what it prints. Standard library only; gh, for an issue.
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile

COUNT = re.compile(r"^\s*`?COLD-READ guesses=(\d+)`?\s*$")


def usage(text):
    print(f"usage: {text}", file=sys.stderr)
    sys.exit(2)


# resolve ---------------------------------------------------------------

def say(line):
    print(line)
    sys.exit(0)


def unavailable(reason):
    say(f"COLD-READ unavailable reason={reason}")


def unquote(s):
    s = s.strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in "`\"'":
        s = s[1:-1].strip()
    return s


def origin_repo():
    """(owner, repo) of the github.com repo `origin` points to, or None."""
    try:
        url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True,
                             text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None
    m = re.fullmatch(r"(?:https://(?:[^@/]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])"
                     r"([\w.-]+)/([\w.-]+?)(?:\.git)?/?", url)
    return (m.group(1), m.group(2)) if m else None


def issue_ref(t):
    """(owner, repo, n) for an issue reference, "pr" for a pull request,
    "other" for something that is no document, or None for a path."""
    m = re.fullmatch(r"#(\d+)", t)
    if m:
        repo = origin_repo()
        return (*repo, m.group(1)) if repo else "no-origin"
    m = re.fullmatch(r"([\w.-]+)/([\w.-]+)#(\d+)", t)
    if m:
        return m.groups()
    m = re.fullmatch(r"https?://(?:www\.)?github\.com/([\w.-]+)/([\w.-]+)/(issues|pull|pulls)/(\d+)"
                     r"(?:/[\w/.-]*)?(?:[?#]\S*)?", t)
    if m:
        return "pr" if m.group(3) != "issues" else (m.group(1), m.group(2), m.group(4))
    if re.fullmatch(r"[a-z][a-z0-9+.-]*://\S*", t, re.I) or re.fullmatch(r"#?\d+", t):
        return "other"
    return None


def fetch(owner, repo, n, into):
    try:
        r = subprocess.run(["gh", "api", f"repos/{owner}/{repo}/issues/{n}"],
                           capture_output=True, text=True)
    except OSError:
        unavailable("fetch-failed")
    if r.returncode != 0:
        unavailable("fetch-failed")
    try:
        issue = json.loads(r.stdout)
    except ValueError:
        unavailable("fetch-failed")
    if not isinstance(issue, dict) or "title" not in issue:
        unavailable("fetch-failed")
    if "pull_request" in issue:
        unavailable("not-a-document")
    if into is None:
        into = tempfile.mkdtemp(prefix="cold-read.", dir=os.environ.get("TMPDIR") or "/tmp")
    os.makedirs(into, exist_ok=True)
    path = os.path.join(os.path.abspath(into), f"{owner}-{repo}-{n}.md")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f"# {issue['title']}\n\n{(issue.get('body') or '').rstrip()}\n")
    say(f"DOCUMENT {path}")


def resolve(argv):
    no_reader, into, rest = False, None, []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a == "--no-reader":
            no_reader = True
        elif a == "--into" and i + 1 < len(argv):
            into = argv[i + 1]
            i += 1
        elif a == "--":
            rest += argv[i + 1:]
            break
        else:
            rest.append(a)
        i += 1
    if len(rest) > 1:
        usage('resolve.sh [--no-reader] [--into <dir>] "<arguments>": the arguments as one word')
    if no_reader:
        unavailable("no-reader")
    text = rest[0].strip() if rest else ""
    if not text:
        say("ASK reason=none")
    whole = unquote(text)
    if os.path.isfile(whole):
        say(f"DOCUMENT {os.path.abspath(whole)}")
    try:
        words = shlex.split(text)
    except ValueError:
        words = text.split()
    words = [unquote(w) for w in words if unquote(w)]
    if len(words) != 1:
        say("ASK reason=several")
    t = words[0]
    ref = issue_ref(t)
    if ref in ("pr", "other"):
        unavailable("not-a-document")
    if ref == "no-origin":
        unavailable("fetch-failed")
    if ref:
        fetch(*ref, into)
    if os.path.isdir(t):
        say("ASK reason=several")
    if os.path.isfile(t):
        say(f"DOCUMENT {os.path.abspath(t)}")
    unavailable("no-file")


# pass ------------------------------------------------------------------

def refuse(why, second):
    print(f"PASS refused: {why}")
    if second:
        print("COLD-READ unavailable reason=no-read")
    sys.exit(1)


def pass_on(argv):
    second = "--second" in argv
    rest = [a for a in argv if a != "--second"]
    if len(rest) != 1:
        usage("pass.sh [--second] <document>, the reader's reply on stdin")
    doc = rest[0]
    if not os.path.isfile(doc):
        usage(f"pass.sh: no file at {doc}, the document the reader read")
    doc = os.path.abspath(doc)
    reply = sys.stdin.read()
    lines = reply.split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        refuse("the reply is empty, so it is not a read", second)
    m = COUNT.match(lines[-1])
    if not m:
        refuse("the reply's last line that isn't blank is not `COLD-READ guesses=<n>`, "
               "so it is not a read", second)
    first = (f"Cold read of {doc}, by a second reader: the first returned no read." if second
             else f"Cold read of {doc}.")
    out = [first, ""] + lines[:-1] + [f"COLD-READ guesses={m.group(1)}"]
    print(out[0])
    print(fingerprint(out))
    print("\n".join(out[1:]))


def fingerprint(out):
    """The `COLD-READ sha256=` line for pass.sh's output lines, itself left out:
    the sha256 of those lines, each ended by a newline."""
    return "COLD-READ sha256=" + hashlib.sha256(("\n".join(out) + "\n").encode("utf-8")).hexdigest()


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] not in ("resolve", "pass"):
        usage("cold_read.py resolve|pass ...")
    (resolve if sys.argv[1] == "resolve" else pass_on)(sys.argv[2:])
