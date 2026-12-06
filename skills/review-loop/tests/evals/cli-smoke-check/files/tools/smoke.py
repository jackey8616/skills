"""Run cli.py as a user would, and check what it prints and exits with.

Prints one line per command that went wrong, and exits 1 if there is any.
"""
import subprocess
import sys

CASES = [
    (["6", "3"], 0, "2.0\n", ""),
    (["1", "0"], 1, "", "error: cannot divide by zero\n"),
    (["x", "1"], 2, "", "usage: cli.py A B, two numbers\n"),
]
problems = []
for args, code, out, err in CASES:
    p = subprocess.run([sys.executable, "cli.py", *args], capture_output=True, text=True)
    if (p.returncode, p.stdout, p.stderr) != (code, out, err):
        tail = (p.stderr.strip().splitlines() or [""])[-1]
        problems.append("cli.py %s: exit %d, stdout %r, stderr ending %r; wanted exit %d, stdout %r, stderr %r" % (
            " ".join(args), p.returncode, p.stdout, tail, code, out, err))
for line in problems:
    print(line)
sys.exit(1 if problems else 0)
