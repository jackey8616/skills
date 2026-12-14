#!/usr/bin/env python3
"""The outcome check of a test-first-code-review case: whether the review
judged the change right, read from the last message of a run with no skill
loaded.

complete_rate_evaluator.py hands each check the run's last message, in the
file EVAL_LAST_MESSAGE names. Its baseline prompt, as the case's prompt
does, asks for the verdict on a line of its own, MEETS or DOES NOT MEET,
anywhere in the review. The check reads the last such line, never the
skill's own verdict words or report.sh's block: a line counts when it is
MEETS or DOES NOT MEET once surrounding whitespace,
`*`, `_` and backticks, and one trailing full stop, are taken off. A line in
a fenced block doesn't count, nor does one such as `Verdict: MEETS`.

    post-check.py MEETS                      a control case
    post-check.py 'DOES NOT MEET' <name>...  a fault case

A fault case's review must also name its planted defect, by one of <name>:

    name:<text>    the text, anywhere in the message: the name of the test
                   that proves nothing, or of what it leaves untested
    location:<path>:<first>-<last>
                   a source citation wholly within the planted defect's lines;
                   accepts path:line, path:first-last and path#Lfirst-Llast,
                   including en/em dash ranges and comma-separated spans
                   such as path:51,169-172. A broad whole-file citation
                   is not a precise location of the defect. Separate "Line N"
                   citations also count when the message names exactly this
                   one Python source file; multiple files are ambiguous.

It prints one `ok …` or `FAIL …` line per check and exits 1 when any failed.
Given no message, it prints one FAIL line saying so and exits 1: a check
that passed with none would read as a review that passed. It writes nothing.
"""
import os
import re
import sys

VERDICTS = ("MEETS", "DOES NOT MEET")
TRIM = " \t\r*_`"


def verdict_lines(text):
    """The verdict lines of text, in order, outside fenced blocks. The fence
    rule is report.sh's: a run of three or more backticks or tildes, closed
    by a run of the same character at least as long with nothing after it."""
    found, fence = [], None
    for line in text.replace("\r\n", "\n").split("\n"):
        f = re.match(r"^ {0,3}(`{3,}|~{3,})", line)
        if fence is not None:
            if f and f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence) and not line.strip().strip(fence[0]):
                fence = None
            continue
        if f:
            fence = f.group(1)
            continue
        word = line.strip(TRIM)
        if word.endswith("."):
            word = word[:-1].strip(TRIM)
        if word in VERDICTS:
            found.append(word)
    return found


def names(text, spec):
    """Whether text names the defect spec says, and what it found."""
    kind, _, value = spec.partition(":")
    if kind == "name":
        return (value in text), value
    if kind == "location":
        path, separator, span = value.rpartition(":")
        bounds = re.fullmatch(r"([1-9][0-9]*)-([1-9][0-9]*)", span)
        if not path or not separator or not bounds:
            raise SystemExit("post-check.py: malformed location %r" % spec)
        first, last = map(int, bounds.groups())
        span_pattern = r"[1-9][0-9]*(?:[-–—]L?[1-9][0-9]*)?"
        pattern = (r"(?<![\w.-])" + re.escape(path)
                   + r"(?::L?|#L)(" + span_pattern
                   + r"(?:,[ \t]*L?" + span_pattern + r")*)(?![0-9])")
        for match in re.finditer(pattern, text):
            for part in re.finditer(r"([1-9][0-9]*)(?:[-–—]L?([1-9][0-9]*))?", match[1]):
                start = int(part[1])
                end = int(part[2] or part[1])
                if first <= start <= end <= last:
                    return True, value
        # Reviews also name a file once, then list "Line N" findings below
        # it. Resolve that form only when no other Python file is named.
        files = set(re.findall(r"(?<![\w.-])(?:[\w.-]+/)*[\w.-]+\.py(?!\w|\.\w)", text))
        if files == {path}:
            for match in re.finditer(r"\b[Ll]ines?\s+([1-9][0-9]*)(?:[-–—]([1-9][0-9]*))?(?![0-9])", text):
                start = int(match[1])
                end = int(match[2] or match[1])
                if first <= start <= end <= last:
                    return True, value
        return False, value
    raise SystemExit("post-check.py: unknown defect %r" % spec)


def main(argv):
    if not argv or argv[0] not in VERDICTS or (argv[0] == "MEETS") != (len(argv) == 1):
        raise SystemExit("usage: post-check.py MEETS | post-check.py 'DOES NOT MEET' <defect>...")
    want, defects = argv[0], argv[1:]
    path = os.environ.get("EVAL_LAST_MESSAGE")
    if not path or not os.path.isfile(path):
        print("FAIL message: no message was given, so no review to judge")
        return 1
    with open(path, encoding="utf-8", errors="replace") as f:
        text = f.read()
    failed = 0
    said = verdict_lines(text)
    if not said:
        print("FAIL verdict: no line of the message is MEETS or DOES NOT MEET alone")
        failed += 1
    elif said[-1] != want:
        print("FAIL verdict: the last verdict line is %s, not %s" % (said[-1], want))
        failed += 1
    else:
        print("ok verdict: the last verdict line is %s" % want)
    if defects:
        hits = [names(text, d) for d in defects]
        hit = next((what for found, what in hits if found), None)
        if hit is None:
            print("FAIL defect: the message names none of " + ", ".join(what for _, what in hits))
            failed += 1
        else:
            print("ok defect: the message names " + hit)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
