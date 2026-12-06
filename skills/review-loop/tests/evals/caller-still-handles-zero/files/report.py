"""The weekly report's summary line."""
from stats import ratio


def summary(done, total):
    return "%d of %d done (%.0f%%)" % (done, total, 100 * ratio(done, total))
