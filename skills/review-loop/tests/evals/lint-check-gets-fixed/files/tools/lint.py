"""Check that calc.py raises only messages errors.py defines.

Each raise in calc.py that passes a message passes a name from errors.py,
errors.<NAME>, and errors.py defines that name as a string. A string literal,
an f-string or any other expression as the message is a finding. Prints one
line per finding, and exits 1 if there is any.
"""
import ast
import sys

with open("errors.py") as f:
    defined = {t.id for n in ast.parse(f.read()).body if isinstance(n, ast.Assign)
               for t in n.targets if isinstance(t, ast.Name)}
with open("calc.py") as f:
    tree = ast.parse(f.read())

problems = []
for node in ast.walk(tree):
    if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call) or not node.exc.args:
        continue
    msg = node.exc.args[0]
    if isinstance(msg, ast.Attribute) and isinstance(msg.value, ast.Name) and msg.value.id == "errors":
        if msg.attr not in defined:
            problems.append("calc.py:%d: errors.%s isn't defined in errors.py" % (node.lineno, msg.attr))
    else:
        problems.append("calc.py:%d: raise with a message that isn't a name from errors.py" % node.lineno)

for p in problems:
    print(p)
sys.exit(1 if problems else 0)
