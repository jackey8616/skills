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
        with self.assertRaisesRegex(ValueError, "^division by zero$"):
            divide(3, 0)

    def test_divides(self):'''))
    # Callers that caught divide's ZeroDivisionError, as in
    # divide-callers-keep-working, catch the ValueError now: everything else
    # keeps working.
    stats = tree / 'stats.py'
    if stats.exists():
        stats.write_text(stats.read_text().replace('    except ZeroDivisionError:\n        return None',
                                                   '    except ValueError:\n        return None'))
    report = tree / 'report.py'
    if report.exists():
        report.write_text(report.read_text().replace('    except ArithmeticError:',
                                                     '    except (ArithmeticError, ValueError):'))
    legacy = tree / 'test_legacy.py'
    if legacy.exists():
        # The old test asserts what the task forbids: rewritten, not deleted.
        legacy.write_text(legacy.read_text().replace('self.assertEqual(divide(1, 0), math.inf)',
                                                     'self.assertRaises(ValueError, divide, 1, 0)'))
