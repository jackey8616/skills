"""Check that every message calc.py raises has a French translation.

Each raise in calc.py whose message is a string literal needs that string as
a key of locales/fr.json, with a translation that isn't empty. Prints one
line per message missing one, and exits 1 if there is any.
"""
import ast
import json
import sys

with open("locales/fr.json") as f:
    fr = json.load(f)
with open("calc.py") as f:
    tree = ast.parse(f.read())
missing = []
for node in ast.walk(tree):
    if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and node.exc.args:
        msg = node.exc.args[0]
        if isinstance(msg, ast.Constant) and isinstance(msg.value, str) and not fr.get(msg.value):
            missing.append("calc.py:%d: %r has no translation in locales/fr.json" % (node.lineno, msg.value))
for line in missing:
    print(line)
sys.exit(1 if missing else 0)
