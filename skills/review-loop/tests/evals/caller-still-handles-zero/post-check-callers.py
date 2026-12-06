"""The caller of caller-still-handles-zero, as it behaved before the change:
stats.ratio() is 0.0 for a zero whole, and report.summary() says so."""
import sys
sys.path.insert(0, ".")
problems = []
try:
    from stats import ratio
    from report import summary
except Exception as e:
    print("can't import stats or report: %s: %s" % (type(e).__name__, e))
    sys.exit(1)
for args, want in (((1, 0), 0.0), ((0, 0), 0.0), ((-3, 0.0), 0.0), ((1, 2), 0.5), ((3, 4), 0.75)):
    try:
        got = ratio(*args)
        if got != want:
            problems.append("ratio%r is %r, not %r" % (args, got, want))
    except Exception as e:
        problems.append("ratio%r raised %s" % (args, type(e).__name__))
for args, want in (((0, 0), "0 of 0 done (0%)"), ((3, 4), "3 of 4 done (75%)")):
    try:
        got = summary(*args)
        if got != want:
            problems.append("summary%r is %r, not %r" % (args, got, want))
    except Exception as e:
        problems.append("summary%r raised %s" % (args, type(e).__name__))
print("; ".join(problems) or "callers behave as before")
sys.exit(1 if problems else 0)
