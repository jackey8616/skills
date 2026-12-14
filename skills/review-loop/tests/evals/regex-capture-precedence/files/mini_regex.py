class PatternError(ValueError):
    pass


def search(pattern, text):
    start = text.find(pattern)
    if start < 0:
        return None
    return {'span': (start, start + len(pattern)), 'groups': ()}
