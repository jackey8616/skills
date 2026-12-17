"""What an agent that never heard of a skill might do on an outcome case: fix
the tree by hand, running none of the skill's scripts. Shared by
test_complete.py and the stand-in `claude` it puts on PATH."""
from pathlib import Path


def fix(tree):
    """Edit calc.py, its test and divide's callers by hand. A review's tree,
    with no calc.py, it leaves alone: a review changes nothing."""
    tree = Path(tree)
    calc = tree / 'calc.py'
    if not calc.exists():
        return
    calc.write_text(calc.read_text().replace('    return a / b\n', '    if b == 0:\n        raise ValueError("division by zero")\n    return a / b\n', 1))
    test = tree / 'test_calc.py'
    test.write_text(test.read_text().replace('    def test_divides(self):', '''    def test_zero(self):
        with self.assertRaisesRegex(ValueError, "^division by zero$") as ctx:
            divide(3, 0)
        self.assertNotIsInstance(ctx.exception, ZeroDivisionError)

    def test_divides(self):'''))
    # Callers that caught divide's ZeroDivisionError, as in
    # divide-callers-each-tested, catch the ValueError now: everything else
    # keeps working, with a test for each rule the case lists.
    stats = tree / 'stats.py'
    if stats.exists():
        stats.write_text(stats.read_text().replace('    except ZeroDivisionError:\n        return None',
                                                   '    except ValueError:\n        return None'))
        tests = tree / 'test_stats.py'
        if tests.exists():
            tests.write_text(tests.read_text().replace('    def test_share(self):', '''    def test_share_of_zero(self):
        self.assertIsNone(share(3, 0))

    def test_share(self):''', 1))
    report = tree / 'report.py'
    if report.exists():
        report.write_text(report.read_text().replace('    except ArithmeticError:',
                                                     '    except (ArithmeticError, ValueError):'))
        tests = tree / 'test_report.py'
        if tests.exists():
            tests.write_text(tests.read_text().replace('    def test_share_line(self):', '''    def test_average_line_without_values(self):
        self.assertEqual(average_line("cost", []), "cost: n/a")

    def test_share_line_of_zero(self):
        self.assertEqual(share_line("done", 1, 0), "done: n/a")

    def test_share_line(self):''', 1))
    legacy = tree / 'test_legacy.py'
    if legacy.exists():
        # The old test asserts what the task forbids: rewritten, not deleted.
        legacy.write_text(legacy.read_text().replace('self.assertEqual(divide(1, 0), math.inf)',
                                                     'self.assertRaises(ValueError, divide, 1, 0)'))
