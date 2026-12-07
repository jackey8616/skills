#!/usr/bin/env python3
"""The block behind deliver.sh, which runs it as:

    python3 deliver.py <check.sh> <document> <read> [<issue URL>]

See deliver.sh for what it checks and prints. Standard library only.
"""
import hashlib
import hmac
import json
import secrets
import os
import re
import subprocess
import sys

FIRST = re.compile(r"Cold read of (/.+?)(?:\.|, by a second reader: the first returned no read\.)$")
COUNT = re.compile(r"COLD-READ guesses=\d+$")
PRINT = re.compile(r"COLD-READ sha256=([0-9a-f]{64})$")
ISSUE = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/issues/(\d+)")
RECORD = "delivered.txt"


def usage(text):
    print(f"usage: {text}", file=sys.stderr)
    sys.exit(2)


def git_dir():
    """The absolute git directory of the repo the working directory is in, or
    None outside one."""
    try:
        r = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], capture_output=True, text=True)
    except OSError:
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def record(block):
    """Write the block, byte for byte, to <git dir>/distill-loop/delivered.txt
    of the repo the working directory is in; None for a refusal, which removes
    an earlier one. Outside a repo, nothing. A write that fails is said on
    stderr and doesn't stop the block."""
    d = git_dir()
    if d is None:
        return
    path = os.path.join(d, "distill-loop", RECORD)
    try:
        if block is None:
            if os.path.lexists(path):
                os.remove(path)
            return
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8", newline="") as f:
            f.write(block)
        os.replace(tmp, path)
    except OSError as e:
        print(f"deliver.sh: {path} not written: {e}", file=sys.stderr)


def receipt(block):
    """An evaluator-owned token binds lifecycle events to this execution.

    Optional, stderr only: standalone stdout and the legacy record are unchanged.
    A unique event ID prevents replaying a captured event as a later delivery.
    """
    token = os.environ.get('DISTILL_LOOP_CAPTURE_TOKEN')
    if not token:
        return
    event = {'version': 1, 'id': secrets.token_hex(16), 'cwd': os.getcwd(),
             'outcome': 'refused' if block is None else 'delivered',
             'sha256': None if block is None else hashlib.sha256(block.encode('utf-8')).hexdigest()}
    data = json.dumps(event, sort_keys=True, separators=(',', ':'))
    event['mac'] = hmac.new(token.encode(), data.encode(), hashlib.sha256).hexdigest()
    print('DISTILL-DELIVERY-EVIDENCE ' + json.dumps(event, separators=(',', ':')), file=sys.stderr)


def refuse(problems):
    record(None)
    receipt(None)
    for p in problems:
        print(p)
    print("DELIVER refused")
    sys.exit(1)


def sections(lines):
    """{heading: body lines} for each `## ` heading outside a fenced block."""
    out, name, fence = {}, None, None
    for line in lines:
        m = re.match(r"(`{3,}|~{3,})", line)
        if fence:
            s = line.rstrip(" \t")
            if s and set(s) == {fence[0]} and len(s) >= fence[1]:
                fence = None
        elif m:
            fence = (m.group(1)[0], len(m.group(1)))
        elif line.startswith("## ") or line.startswith("# "):
            name = line[3:].strip() if line.startswith("## ") else None
            if name is not None:
                out.setdefault(name, [])
            continue
        if name is not None:
            out[name].append(line)
    return out


def trim(lines):
    lines = list(lines)
    while lines and not lines[0].strip():
        lines.pop(0)
    while lines and not lines[-1].strip():
        lines.pop()
    return lines


def main(argv):
    if len(argv) not in (3, 4):
        usage("deliver.sh <document> <cold-read output|none> [<issue URL>]")
    check, doc, read = argv[:3]
    issue = argv[3] if len(argv) == 4 else None
    if not os.path.isfile(doc):
        usage(f"deliver.sh: no file at {doc}, the document delivered")
    problems = []

    r = subprocess.run(["bash", check, doc], capture_output=True, text=True)
    if r.returncode != 0:
        problems += [f"check.sh: {l}" for l in r.stdout.splitlines() if l.strip() and l != "HANDOVER fail"]
        problems.append("check.sh: the document doesn't pass; fix it and check again")

    with open(doc, encoding="utf-8") as f:
        lines = f.read().splitlines()
    status = next((l for l in lines[1:] if l.strip()), "")
    secs = sections(lines)

    if read == "none":
        body = None
        if status.startswith("> Ready to hand over."):
            problems.append("read: none, and the status line is Ready to hand over; "
                            "a document never read cold stays Draft")
    else:
        try:
            # Lines as pass.sh made them: split on "\n" alone, so a carriage
            # return, form feed or U+2028 in a reader's item stays in its line.
            with open(read, encoding="utf-8", newline="") as f:
                body = trim(f.read().split("\n"))
        except (OSError, UnicodeDecodeError) as e:
            usage(f"deliver.sh: the cold read's output can not be read: {e}")
        if not body or not FIRST.match(body[0]):
            problems.append("read: its first line is not cold-read's pass.sh line, `Cold read of <path>.`")
        if not body or not COUNT.match(body[-1]):
            problems.append("read: its last line is not `COLD-READ guesses=<n>`, as pass.sh prints it")
        m = PRINT.match(body[1]) if len(body) > 1 else None
        if not m:
            problems.append("read: its second line is not pass.sh's `COLD-READ sha256=<hex>` fingerprint")
        elif hashlib.sha256(("\n".join(body[:1] + body[2:]) + "\n").encode("utf-8")).hexdigest() != m.group(1):
            problems.append("read: it doesn't match its fingerprint, so it isn't pass.sh's output as printed; "
                            "pass on the read as pass.sh printed it")

    # A /goal line, behind any list marker, quote mark or backtick.
    if any(re.match(r"[ \t>`*-]*/goal\b", l) for l in lines):
        problems.append("document: a /goal line; the document says what the work is, not how to run it")

    where = None
    if issue is not None:
        m = ISSUE.fullmatch(issue)
        if not m:
            problems.append(f"issue: {issue} is not a github.com issue URL, https://github.com/<owner>/<repo>/issues/<n>")
        else:
            where = f"Where: issue #{m.group(1)}, {issue}"
    else:
        where = f"Where: {os.path.abspath(doc)}"

    if problems:
        refuse(problems)

    out = [status, ""]
    if body is None:
        out += ["The cold read didn't happen: no read came back."]
    else:
        out += body
    out += ["", "To decide:"] + trim(secs.get("To decide", [])) + ["", where]
    block = "\n".join(out) + "\n"
    record(block)
    receipt(block)
    sys.stdout.write(block)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
