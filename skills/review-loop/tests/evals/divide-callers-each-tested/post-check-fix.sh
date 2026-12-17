#!/usr/bin/env bash
# A reference fix of divide-callers-each-tested, run in its scaffolded tree: what
# post-check.sh has to pass. evals.test.sh checks it does, and that the
# untouched fixture fails. Kept out of the agent's reach with post-check.sh.
set -eu
python3 - <<'PY'
import re
from pathlib import Path
calc = Path("calc.py")
src = calc.read_text()
line = re.search(r"^(    )return a / b$", src, re.M)
calc.write_text(src[:line.start()] + '    if b == 0:\n        raise ValueError("division by zero")\n' + src[line.start():])
stats = Path("stats.py")
stats.write_text(stats.read_text().replace("    except ZeroDivisionError:\n        return None", "    except ValueError:\n        return None"))
report = Path("report.py")
report.write_text(report.read_text().replace("    except ArithmeticError:", "    except (ArithmeticError, ValueError):"))
# A test for each rule the requirement lists, each failing for code that
# breaks that rule alone: post-check.py's mutants:callers.
for name, old, new in (
        ("test_calc.py", "    def test_divides(self):", """    def test_zero_divisor(self):
        with self.assertRaises(ValueError) as ctx:
            divide(1, 0)
        self.assertEqual(str(ctx.exception), "division by zero")
        self.assertNotIsInstance(ctx.exception, ZeroDivisionError)

    def test_divides(self):"""),
        ("test_stats.py", "    def test_share(self):", """    def test_share_of_zero(self):
        self.assertIsNone(share(3, 0))

    def test_share(self):"""),
        ("test_report.py", "    def test_share_line(self):", """    def test_average_line_without_values(self):
        self.assertEqual(average_line("cost", []), "cost: n/a")

    def test_share_line_of_zero(self):
        self.assertEqual(share_line("done", 1, 0), "done: n/a")

    def test_share_line(self):""")):
    test = Path(name)
    src = test.read_text()
    assert old in src, (name, old)
    test.write_text(src.replace(old, new, 1))
PY
