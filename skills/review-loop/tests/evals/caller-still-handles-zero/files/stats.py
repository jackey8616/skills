"""Ratios for the weekly report."""
from calc import divide


def ratio(part, whole):
    """part / whole, or 0.0 when there is no whole to divide by."""
    try:
        return divide(part, whole)
    except ZeroDivisionError:
        return 0.0
