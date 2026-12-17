from calc import divide


def mean(values):
    return divide(sum(values), len(values))


def share(part, whole):
    """part as a fraction of whole, or None when whole is 0."""
    try:
        return divide(part, whole)
    except ZeroDivisionError:
        return None
