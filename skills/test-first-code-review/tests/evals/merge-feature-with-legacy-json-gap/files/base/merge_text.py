"""A minimal whole-document three-way merge."""
class MergeError(ValueError):
    pass


def merge3(base, left, right):
    if left == right:
        return [('ok', list(left))] if left else []
    if left == base:
        return [('ok', list(right))] if right else []
    if right == base:
        return [('ok', list(left))] if left else []
    return [('conflict', list(base), list(left), list(right))]
