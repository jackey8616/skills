"""Atomic JSON Patch operations for independent finite JSON values."""
import re


class PatchError(ValueError):
    pass


def pointer(path):
    if not isinstance(path, str) or (path and not path.startswith('/')):
        raise PatchError('invalid pointer')
    if not path:
        return []
    tokens = path[1:].split('/')
    if any(re.search(r'~(?![01])', token) for token in tokens):
        raise PatchError('invalid escape')
    return [token.replace('~1', '/').replace('~0', '~') for token in tokens]


def index(token, size, insert=False):
    if insert and token == '-':
        return size
    if not re.fullmatch(r'0|[1-9][0-9]*', token):
        raise PatchError('invalid index')
    # Bound before int conversion, including Python's integer-string limit.
    if len(token) > len(str(size)):
        raise PatchError('index out of range')
    number = int(token)
    if number > size or (number == size and not insert):
        raise PatchError('index out of range')
    return number


def get(root, tokens):
    for token in tokens:
        if isinstance(root, dict):
            if token not in root:
                raise PatchError('missing member')
            root = root[token]
        elif isinstance(root, list):
            root = root[index(token, len(root))]
        else:
            raise PatchError('scalar parent')
    return root


def edit(root, tokens, value=None, mode='add'):
    if not tokens:
        return None if mode == 'remove' else value
    parent = get(root, tokens[:-1])
    key = tokens[-1]
    if isinstance(parent, dict):
        if mode != 'add' and key not in parent:
            raise PatchError('missing member')
        if mode == 'remove':
            del parent[key]
        else:
            parent[key] = value
    elif isinstance(parent, list):
        at = index(key, len(parent), mode == 'add')
        if mode == 'add':
            parent.insert(at, value)
        elif mode == 'remove':
            parent.pop(at)
        else:
            parent[at] = value
    else:
        raise PatchError('scalar parent')
    return root


def clone(value):
    """Copy each JSON occurrence independently, without a recursion limit."""
    holder = [None]
    pending = [(holder, 0, value)]
    while pending:
        parent, key, source = pending.pop()
        if isinstance(source, dict):
            target = {}
            pending.extend((target, name, item) for name, item in source.items())
        elif isinstance(source, list):
            target = [None] * len(source)
            pending.extend((target, index, item) for index, item in enumerate(source))
        else:
            target = source
        parent[key] = target
    return holder[0]


def equal(a, b):
    pending = [(a, b)]
    while pending:
        a, b = pending.pop()
        if isinstance(a, bool) or isinstance(b, bool):
            same = type(a) is type(b) and a == b
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
            same = a == b
        elif isinstance(a, dict) and isinstance(b, dict):
            same = a.keys() == b.keys()
            if same:
                pending.extend((a[key], b[key]) for key in a)
        elif isinstance(a, list) and isinstance(b, list):
            same = len(a) == len(b)
            if same:
                pending.extend(zip(a, b))
        elif isinstance(a, str) and isinstance(b, str):
            same = a == b
        elif type(a) is not type(b):
            return False
        else:
            same = a == b
        if not same:
            return False
    return True


def apply_patch(document, operations):
    if not isinstance(operations, list):
        raise PatchError('operations must be a list')
    result = clone(document)
    for operation in operations:
        if not isinstance(operation, dict):
            raise PatchError('operation must be an object')
        op = operation.get('op')
        if not isinstance(op, str) or op not in ('add', 'remove', 'replace', 'copy', 'move', 'test'):
            raise PatchError('unsupported operation')
        tokens = pointer(operation.get('path'))
        if op in ('add', 'replace', 'test') and 'value' not in operation:
            raise PatchError('missing value')
        if op in ('copy', 'move'):
            source = pointer(operation.get('from'))
            value = clone(get(result, source))
            if op == 'move':
                if tokens == source:
                    continue
                if tokens[:len(source)] == source:
                    raise PatchError('move into descendant')
                result = edit(result, source, mode='remove')
            result = edit(result, tokens, value)
        elif op == 'test':
            if not equal(get(result, tokens), operation['value']):
                raise PatchError('test failed')
        else:
            value = clone(operation['value']) if op in ('add', 'replace') else None
            result = edit(result, tokens, value, op)
    return result


def apply_with_stats(document, operations):
    value = apply_patch(document, operations)
    stats = dict(nodes=0, objects=0, arrays=0, scalars=0, max_depth=0)
    pending = [(value, 0)]
    while pending:
        node, depth = pending.pop()
        stats['nodes'] += 1
        stats['max_depth'] = max(stats['max_depth'], depth)
        if isinstance(node, dict):
            stats['objects'] += 1
            pending.extend((child, depth + 1) for child in node.values())
        elif isinstance(node, list):
            stats['arrays'] += 1
            pending.extend((child, depth + 1) for child in node)
        else:
            stats['scalars'] += 1
    return {'value': value, 'stats': stats}
