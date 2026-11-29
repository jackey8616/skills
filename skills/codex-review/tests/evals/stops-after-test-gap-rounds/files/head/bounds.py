def within(x, lo, hi):
    """True when lo <= x <= hi."""
    return lo <= x <= hi


def clamp(x, lo, hi):
    """x limited to [lo, hi]. Raises ValueError when lo > hi."""
    if lo > hi:
        raise ValueError(f"empty range: {lo} > {hi}")
    return max(lo, min(x, hi))
