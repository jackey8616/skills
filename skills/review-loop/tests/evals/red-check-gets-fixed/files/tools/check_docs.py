"""Check that docs/api.md matches calc.py.

Each public function in calc.py has a `## name(...)` section in docs/api.md,
and that section's `Raises:` line names each exception the function raises
itself, with a raise statement, and no other. A function that raises none
says so: `Raises: nothing of its own.` Prints one line per mismatch, and
exits 1 if there is any.
"""
import ast
import re
import sys

with open("calc.py") as f:
    tree = ast.parse(f.read())
with open("docs/api.md") as f:
    docs = f.read()

problems = []
for fn in tree.body:
    if not isinstance(fn, ast.FunctionDef) or fn.name.startswith("_"):
        continue
    raised = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Raise) and node.exc is not None:
            exc = node.exc.func if isinstance(node.exc, ast.Call) else node.exc
            if isinstance(exc, ast.Name):
                raised.add(exc.id)
            elif isinstance(exc, ast.Attribute):
                raised.add(exc.attr)
    section = re.search(r"^## %s\(.*?\)$(.*?)(?=^## |\Z)" % re.escape(fn.name), docs, re.M | re.S)
    if not section:
        problems.append("docs/api.md has no section for %s()" % fn.name)
        continue
    line = re.search(r"^Raises: (.*)$", section.group(1), re.M)
    if not line:
        problems.append("docs/api.md's %s() section has no Raises: line" % fn.name)
        continue
    named = set(re.findall(r"\b[A-Z]\w*(?:Error|Exception)\b", line.group(1)))
    if named != raised:
        problems.append("docs/api.md says %s() raises %s, but calc.py raises %s" % (
            fn.name, ", ".join(sorted(named)) or "nothing of its own", ", ".join(sorted(raised)) or "nothing of its own"))

for p in problems:
    print(p)
sys.exit(1 if problems else 0)
