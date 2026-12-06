import errors


def divide(a, b):
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        raise TypeError(errors.NOT_A_NUMBER)
    return a / b
