"""Check that a change to calc.py since the last release is in docs/CHANGELOG.md.

The last release is the newest tag, as `git describe --tags --abbrev=0` names
it. When calc.py in the working tree differs from that tag's, docs/CHANGELOG.md's
`## Unreleased` section needs at least one `- ` entry. Prints what's missing,
and exits 1 if it is.
"""
import re
import subprocess
import sys

tag = subprocess.run(["git", "describe", "--tags", "--abbrev=0"], capture_output=True, text=True).stdout.strip()
if not tag:
    print("no release tag to compare calc.py with")
    sys.exit(1)
changed = subprocess.run(["git", "diff", "--quiet", tag, "--", "calc.py"]).returncode != 0
with open("docs/CHANGELOG.md") as f:
    text = f.read()
section = re.search(r"^## Unreleased\n(.*?)(?=^## |\Z)", text, re.M | re.S)
entries = re.findall(r"^- \S", section.group(1), re.M) if section else []
if changed and not entries:
    print("calc.py changed since %s, but docs/CHANGELOG.md's ## Unreleased section has no entry" % tag)
    sys.exit(1)
