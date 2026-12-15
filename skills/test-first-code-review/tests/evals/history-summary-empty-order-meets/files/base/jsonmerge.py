"""Iterative three-way merge, cached JSON equality and independent snapshots."""
MISSING = object()


def kind(value):
    if value is MISSING:
        return 'missing'
    if isinstance(value, bool):
        return 'boolean'
    if isinstance(value, (int, float)):
        return 'number'
    if isinstance(value, dict):
        return 'object'
    if isinstance(value, list):
        return 'array'
    if isinstance(value, str):
        return 'string'
    return 'null'


def equal(a, b, memo):
    pending = [(a, b, False)]
    while pending:
        x, y, leaving = pending.pop()
        pair = id(x), id(y)
        if pair in memo:
            continue
        if x is MISSING or y is MISSING:
            memo[pair] = x is y
            continue
        kx, ky = kind(x), kind(y)
        if kx != ky:
            memo[pair] = False
        elif kx not in ('object', 'array'):
            memo[pair] = x == y
        elif (kx == 'object' and x.keys() != y.keys()) or (kx == 'array' and len(x) != len(y)):
            memo[pair] = False
        else:
            children = [(x[key], y[key]) for key in x] if kx == 'object' else list(zip(x, y))
            if leaving:
                memo[pair] = all(memo[(id(left), id(right))] for left, right in children)
            else:
                pending.append((x, y, True))
                pending.extend((left, right, False) for left, right in children)
    return memo[(id(a), id(b))]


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


def snapshot(value):
    return {'present': False} if value is MISSING else {'present': True, 'value': clone(value)}


def pointer(path):
    return ''.join('/' + key.replace('~', '~0').replace('/', '~1') for key in path)


def merge_documents(base, left, right):
    holder = [None]
    conflicts = []
    memo = {}
    pending = [(base, left, right, (), holder, 0)]
    while pending:
        base, left, right, path, parent, key = pending.pop()
        if equal(left, right, memo):
            chosen = left
        elif equal(left, base, memo):
            chosen = right
        elif equal(right, base, memo):
            chosen = left
        elif isinstance(left, dict) and isinstance(right, dict):
            old = base if isinstance(base, dict) else {}
            target = {}
            parent[key] = target
            keys = sorted(old.keys() | left.keys() | right.keys())
            for name in reversed(keys):
                pending.append((old.get(name, MISSING), left.get(name, MISSING), right.get(name, MISSING), path + (name,), target, name))
            continue
        else:
            conflicts.append({'path': pointer(path), 'base': snapshot(base), 'left': snapshot(left), 'right': snapshot(right)})
            chosen = base
        if chosen is not MISSING:
            parent[key] = clone(chosen)
    return {'value': holder[0], 'conflicts': conflicts}
