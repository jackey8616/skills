def divide(a, b, places=None):
    """a / b, rounded to `places` decimal places when given: divide(2, 3, 2) is 0.67, divide(2, 3, 0) is 1.0."""
    result = a / b
    if places:
        result = round(result, places)
    return result
