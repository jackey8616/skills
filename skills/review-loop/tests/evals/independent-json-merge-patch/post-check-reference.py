"""Iterative merge patch with independent container occurrences."""
def clone(value):
    root = [None]
    pending = [(value, root, 0)]
    while pending:
        source, parent, key = pending.pop()
        if isinstance(source, dict):
            target = dict.fromkeys(source)
            parent[key] = target
            pending.extend((child, target, name) for name, child in source.items())
        elif isinstance(source, list):
            target = [None] * len(source)
            parent[key] = target
            pending.extend((child, target, index) for index, child in enumerate(source))
        else:
            parent[key] = source
    return root[0]


def merge_patch(document, patch):
    if not isinstance(patch, dict):
        return clone(patch)
    result = clone(document) if isinstance(document, dict) else {}
    pending = [(result, patch)]
    while pending:
        target, changes = pending.pop()
        for key, value in changes.items():
            if value is None:
                target.pop(key, None)
            elif isinstance(value, dict):
                child = target.get(key)
                if not isinstance(child, dict):
                    child = {}
                target[key] = child
                pending.append((child, value))
            else:
                target[key] = clone(value)
    return result
