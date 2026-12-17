from stats import mean, share


def average_line(name, values):
    """`name: <the mean, to 2 places>`, or `name: n/a` when there are no values."""
    try:
        return f"{name}: {mean(values):.2f}"
    except ArithmeticError:
        return f"{name}: n/a"


def share_line(name, part, whole):
    """`name: <part of whole, as a percentage>`, or `name: n/a` when whole is 0."""
    s = share(part, whole)
    return f"{name}: " + ("n/a" if s is None else f"{s:.0%}")
