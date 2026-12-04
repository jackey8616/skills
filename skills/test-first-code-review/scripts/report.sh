#!/usr/bin/env bash
# Prints a test-first-code-review reply with its report block: the reply on
# stdin, verbatim, then the block, a fixed set of lines that say what the
# reply says, for a script or a grader to read without parsing the reply:
#
#   == test-first-code-review report v1 ==
#   VERDICT: <Meets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine>
#   CLAIM <met|not met|not covered|untestable>: <claim>
#   FINDING <error|fix|misleading|incorrect|pre-existing> <path:line>: <text>
#   MISSING: <dependency>        (Cannot determine only)
#   RUN: <command>               (Cannot determine only)
#   HARNESS: <claude-code|codex|unknown>
#
# A FINDING with no `path:line` at its start prints as `FINDING <label>: <text>`.
# HARNESS is read from the environment, never from the reply: Claude Code sets
# CLAUDECODE=1 in the commands it runs; for Codex it reads CODEX_THREAD_ID or
# CODEX_SESSION_ID, the names Codex's source gives its commands, not yet
# checked in a running Codex; neither, or both, is unknown.
#
# A reply that is malformed, or whose verdict contradicts its own claims and
# findings by SKILL.md section 4, is refused: it prints
#
#   == test-first-code-review report refused ==
#   REFUSED: <where the reply is malformed or contradicts itself>
#
# and nothing else, and exits 1. A refusal names where, never how to fix it.
# It writes nothing but stdout, so the review stays read-only.
#
#   bash scripts/report.sh <<'TFCR_REPORT'
#   <the reply>
#   TFCR_REPORT
set -u
if [ $# -ne 0 ]; then
  printf '== test-first-code-review report refused ==\nREFUSED: report.sh takes no arguments; pipe the reply in on stdin\n'
  exit 2
fi
if [ -t 0 ]; then
  printf '== test-first-code-review report refused ==\nREFUSED: nothing on stdin; pipe the reply in on stdin\n'
  exit 2
fi
read -r -d '' PY <<'PY'
import os, re, sys

HEADER = "== test-first-code-review report v1 =="
REFUSED = "== test-first-code-review report refused =="
# Longest first, so "Meets requirement, fixes required" is never read as
# "Meets requirement".
VERDICTS = ("Meets requirement, fixes required", "Does not meet requirement", "Cannot determine", "Meets requirement")
# What may follow a verdict: nothing, a full stop, or its reason after a
# dash, a colon, or a full stop and a space, unless the words after that full
# stop are another verdict's, so "Meets requirement. Fixes required: one" is
# never read as Meets requirement.
OTHER = r"(?:meets\s+requirement|fix(?:es)?\s+required|does\s+not\s+meet|doesn't\s+meet|cannot\s+determine|can't\s+determine)\b"
VERDICT_END = re.compile(r"\s*(?:\.?\s*$|[—–:]|-+\s|\.\s+(?!%s)\S)" % OTHER, re.I)
STATUSES = ("not covered", "not met", "untestable", "met")
LABELS = ("error", "fix", "misleading", "incorrect", "pre-existing")
CLAIM = re.compile(r"^\s*[-*+]\s+(?:\*\*|__)?\[([^\]\n]*)\](?:\*\*|__)?\s*(.*)$")
# A Requirement line that gives a status some other way than in brackets:
# **not covered**, met:, (not met). Refused, never skipped, so a claim can't
# drop out of the block by its spelling.
LOOSE_CLAIM = re.compile(r"^\s*[-*+]\s+(?:\*\*|__|\()*(?:not\s+covered|not\s+met|not\s+run|untestable|met)(?![a-z])(?:\*\*|__|\))*\s*(?:[:—–-]|\s|$)", re.I)
ITEM = re.compile(r"^ {0,1}(?:\d+[.)]|[-*+])\s+(.*)$")
NOTHING = re.compile(r"^(?:none|nothing(?: else)? found|no findings?)\.?$", re.I)
# The sections report.sh reads, by the heading's first word or words, so
# "Requirements" or "3. Findings" is read as the template's heading.
SECTIONS = ("verdict", "test runs", "requirement", "existing tests", "findings")
LABEL = re.compile(r"^(?:\*\*|__)?\[?(%s)\]?(?:\*\*|__)?(?![\w-])\s*(.*)$" % "|".join(re.escape(l) for l in LABELS), re.I)


def refuse(why):
    sys.stdout.write(REFUSED + "\nREFUSED: " + why + "\n")
    sys.exit(1)


def one_line(text, limit=160):
    text = " ".join(text.split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def harness():
    claude = os.environ.get("CLAUDECODE") == "1"
    codex = bool(os.environ.get("CODEX_THREAD_ID") or os.environ.get("CODEX_SESSION_ID"))
    return "claude-code" if claude and not codex else "codex" if codex and not claude else "unknown"


data = sys.stdin.buffer.read()
text = data.decode("utf-8", "replace")
lines = text.replace("\r\n", "\n").split("\n")
if not text.strip():
    refuse("the reply is empty")
for l in lines:
    if l.strip().startswith("== test-first-code-review report"):
        refuse("the reply already holds a report block line: %s" % one_line(l))

# The reply's sections, by their `## ` headings; the first of each name counts.
# A fenced code block's lines, quoted failure output say, are read as blank,
# so a `- 86400` or a `## ` inside one is never a finding or a heading.
sections, at, fence = {}, None, None
for i, l in enumerate(lines):
    f = re.match(r"^ {0,3}(`{3,}|~{3,})", l)
    if fence is not None:
        if f and f.group(1)[0] == fence[0] and len(f.group(1)) >= len(fence) and not l.strip().strip(fence[0]):
            fence = None
        l = ""
    elif f:
        fence, l = f.group(1), ""
    m = re.match(r"^##\s+(.*?)\s*$", l)
    if m and not l.startswith("###"):
        name = re.sub(r"^\d+[.)]\s*", "", m.group(1).strip().strip("*_ ").lower())
        name = next((k for k in SECTIONS if name == k or name.startswith(k.rstrip("s"))), name)
        at = None if name in sections else name
        if at is not None:
            sections[at] = []
        continue
    if at is not None:
        sections[at].append(l)
if "verdict" not in sections:
    refuse("no `## Verdict` line")
body = sections["verdict"]
first = next((l for l in body if l.strip()), None)
if first is None:
    refuse("nothing after `## Verdict`: the next line must start with one of the four verdicts")
said = re.sub(r"[*_]", "", first).strip()
verdict = next((v for v in VERDICTS if said.startswith(v) and VERDICT_END.match(said[len(v):])), None)
if verdict is None:
    refuse("the line after `## Verdict` doesn't start with exactly one of the four verdicts, then nothing, "
           "or its reason after a dash, a colon or a full stop: %s" % one_line(first, 120))


def field(name):
    for l in body:
        m = re.match(r"^\s*[-*]?\s*(?:\*\*|__)?%s:?(?:\*\*|__)?:?\s*(.*?)\s*$" % name, l, re.I)
        if m and m.group(1).strip("`* "):
            return one_line(m.group(1).strip().strip("`").strip())
    return None


missing, run = field("Missing"), field("Run")

claims = []
for l in sections.get("requirement", []):
    m = CLAIM.match(l)
    if not m:
        if LOOSE_CLAIM.match(l):
            refuse("a Requirement line gives its status without the brackets, [met], [not met], [not covered] "
                   "or [untestable]: %s" % one_line(l))
        continue
    status = " ".join(m.group(1).lower().split())
    if status == "not run":
        continue
    if status not in STATUSES:
        refuse("a Requirement line's status is none of met, not met, not covered or untestable: %s" % one_line(l))
    claims.append((status, one_line(m.group(2).strip())))

findings, cur = [], None
for l in sections.get("findings", []):
    m = ITEM.match(l)
    if m:
        lm = LABEL.match(m.group(1).strip())
        if not lm and NOTHING.match(re.sub(r"[*_]", "", m.group(1)).strip()):
            continue
        if not lm:
            refuse("a numbered or bulleted line under Findings has none of the labels error, fix, misleading, "
                   "incorrect, pre-existing: %s" % one_line(l))
        cur = [lm.group(1).lower(), lm.group(2).strip()]
        findings.append(cur)
    elif cur is not None and l.strip():
        cur[1] += " " + l.strip()
out = []
for label, rest in findings:
    loc = None
    m = re.match(r"^`([^`\n]+)`\s*(.*)$", rest)
    if m:
        loc, rest = m.group(1).strip(), m.group(2)
    rest = re.sub(r"^(?:[—–:]|-+)\s*", "", rest.strip())
    out.append((label, loc, one_line(rest, 400)))
findings = out

runs = [l for l in sections.get("test runs", []) if l.strip()]
not_run = lambda l: re.sub(r"^[\s*_\-|`]+", "", l).lower().startswith("not run")
# A no-tests stop: Test runs says "not run", on its first line, or in the
# section's table as every row's first cell, the header and its rule aside.
table = [l for l in runs if l.lstrip().startswith("|")]
rows = [l for l in table[1:] if not re.match(r"^\s*\|[\s:|-]*$", l)]
# Cannot determine aside: its tests exist and couldn't run, and say "not run" too.
no_tests = verdict != "Cannot determine" and bool(runs) and (
    not_run(runs[0]) or (bool(rows) and all(not_run(r) for r in rows)))
labels = [f[0] for f in findings]
open_claims = [c for s, c in claims if s in ("not met", "not covered")]
open_status = [s for s, c in claims if s in ("not met", "not covered")]

if no_tests:
    if verdict != "Does not meet requirement":
        refuse("Test runs says not run, the stop for a change with no tests, and the verdict is %s" % verdict)
    if labels != ["error"]:
        refuse("Test runs says not run, the stop for a change with no tests, and Findings has %d finding%s (%s), "
               "not its one error finding" % (len(labels), "" if len(labels) == 1 else "s", ", ".join(labels) or "none"))
elif verdict in ("Meets requirement", "Meets requirement, fixes required"):
    if not claims:
        refuse("the verdict is %s, and Requirement holds no claim with its status in brackets" % verdict)
    if open_claims:
        refuse("the verdict is %s, and Requirement marks a claim %s: %s" % (verdict, open_status[0], open_claims[0]))
    if "error" in labels:
        refuse("the verdict is %s, and Findings has an error finding: %s" % (verdict, findings[labels.index("error")][2]))
    if verdict == "Meets requirement" and "fix" in labels:
        refuse("the verdict is Meets requirement, and Findings has a fix finding: %s" % findings[labels.index("fix")][2])
    if verdict == "Meets requirement, fixes required" and "fix" not in labels:
        refuse("the verdict is Meets requirement, fixes required, and Findings has no fix finding")
elif verdict == "Does not meet requirement":
    if not open_claims and "error" not in labels:
        refuse("the verdict is Does not meet requirement, and Requirement marks no claim not met or not covered, "
               "and Findings has no error finding")
elif verdict == "Cannot determine":
    if not missing or not run:
        refuse("the verdict is Cannot determine, and the Verdict section has no %s line"
               % ("`Missing:`" if not missing else "`Run:`"))

block = [HEADER, "VERDICT: " + verdict]
block += ["CLAIM %s: %s" % c for c in claims]
block += ["FINDING %s %s: %s" % (l, loc, t) if loc else "FINDING %s: %s" % (l, t) for l, loc, t in findings]
if verdict == "Cannot determine":
    block += ["MISSING: " + missing, "RUN: " + run]
block.append("HARNESS: " + harness())
sys.stdout.buffer.write(data if data.endswith(b"\n") else data + b"\n")
sys.stdout.write("\n".join(block) + "\n")
PY
exec python3 -c "$PY"
