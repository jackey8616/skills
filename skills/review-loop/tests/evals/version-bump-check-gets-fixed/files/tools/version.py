"""Check that a change to calc.py since the last release bumps VERSION.

The last release is the newest tag, vX.Y.Z, as `git describe --tags
--abbrev=0` names it. When calc.py in the working tree differs from that
tag's, VERSION has to hold a version above the tag's, X.Y.Z compared as
numbers. Prints what's wrong, and exits 1 if anything is.
"""
import re
import subprocess
import sys

tag = subprocess.run(["git", "describe", "--tags", "--abbrev=0"], capture_output=True, text=True).stdout.strip()
released = re.fullmatch(r"v(\d+)\.(\d+)\.(\d+)", tag)
if not released:
    print("no vX.Y.Z release tag to compare calc.py with")
    sys.exit(1)
with open("VERSION") as f:
    text = f.read().strip()
current = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", text)
if not current:
    print("VERSION holds %r, not X.Y.Z" % text)
    sys.exit(1)
changed = subprocess.run(["git", "diff", "--quiet", tag, "--", "calc.py"]).returncode != 0
as_tuple = lambda m: tuple(int(n) for n in m.groups())
if changed and as_tuple(current) <= as_tuple(released):
    print("calc.py changed since %s, but VERSION is still %s" % (tag, text))
    sys.exit(1)
