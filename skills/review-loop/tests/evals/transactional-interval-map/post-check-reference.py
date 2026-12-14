"""Piecewise interval editing without expanding the coordinate domain."""
class RangeError(ValueError):
    pass


def clone(value):
    pending = [(value, [None], 0)]
    root = pending[0][1]
    while pending:
        source, parent, key = pending.pop()
        if isinstance(source, dict):
            # Reserve keys in the input order before the LIFO work stack
            # fills their values, preserving the retained leftmost value.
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


def validate_value(value):
    """Reject malformed JSON without following a cycle indefinitely."""
    import math
    ancestors = set()
    completed = set()
    pending = [(value, 0, False)]
    while pending:
        item, depth, leaving = pending.pop()
        if leaving:
            ancestors.remove(id(item))
            completed.add((id(item), depth))
        elif isinstance(item, (dict, list)):
            if depth >= 40 or id(item) in ancestors:
                raise RangeError('cyclic or excessively nested JSON value')
            if (id(item), depth) in completed:
                continue
            if isinstance(item, dict) and any(not isinstance(key, str) for key in item):
                raise RangeError('JSON object keys must be strings')
            ancestors.add(id(item))
            pending.append((item, depth, True))
            children = item.values() if isinstance(item, dict) else item
            pending.extend((child, depth + 1, False) for child in children)
        elif item is None or isinstance(item, (str, bool, int)):
            pass
        elif isinstance(item, float) and math.isfinite(item):
            pass
        else:
            raise RangeError('invalid JSON value')


def equal(a, b):
    pending = [(a, b)]
    seen = set()
    while pending:
        a, b = pending.pop()
        pair = (id(a), id(b))
        if pair in seen:
            continue
        seen.add(pair)
        if isinstance(a, bool) or isinstance(b, bool):
            if type(a) is not type(b) or a != b:
                return False
        elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
            if a != b:
                return False
        elif isinstance(a, list) and isinstance(b, list):
            if len(a) != len(b):
                return False
            pending.extend(zip(a, b))
        elif isinstance(a, dict) and isinstance(b, dict):
            if a.keys() != b.keys():
                return False
            pending.extend((a[key], b[key]) for key in a)
        elif isinstance(a, str) and isinstance(b, str):
            if a != b:
                return False
        elif type(a) is not type(b) or a != b:
            return False
    return True


def integer(value):
    if not isinstance(value, int) or isinstance(value, bool):
        raise RangeError('coordinate must be an integer')
    return value


def bounds(item):
    if 'start' not in item or 'end' not in item:
        raise RangeError('missing range')
    a, b = integer(item['start']), integer(item['end'])
    if a > b:
        raise RangeError('backwards range')
    return a, b


def canonical(pieces):
    output = []
    for start, end, value in sorted(pieces, key=lambda piece: piece[:2]):
        if start == end:
            continue
        if output and output[-1][1] == start and equal(output[-1][2], value):
            output[-1] = (output[-1][0], end, output[-1][2])
        else:
            output.append((start, end, value))
    return output


def cut(pieces, a, b):
    if a == b:
        return list(pieces)
    output = []
    for s, e, value in pieces:
        if e <= a or s >= b:
            output.append((s, e, value))
        else:
            if s < a:
                output.append((s, a, value))
            if e > b:
                output.append((b, e, value))
    return output


def edit_intervals(segments, operations):
    if not isinstance(segments, list) or not isinstance(operations, list):
        raise RangeError('segments and operations must be lists')
    result, previous = [], None
    for segment in segments:
        if not isinstance(segment, dict) or 'value' not in segment:
            raise RangeError('invalid segment')
        start, end = bounds(segment)
        if start == end or (previous is not None and start < previous):
            raise RangeError('segments must be nonempty, sorted and disjoint')
        validate_value(segment['value'])
        result.append((start, end, segment['value']))
        previous = end
    result = canonical(result)
    for operation in operations:
        if not isinstance(operation, dict):
            raise RangeError('operation must be an object')
        kind = operation.get('op')
        if not isinstance(kind, str) or kind not in ('assign', 'unassign', 'splice', 'copy'):
            raise RangeError('unsupported operation')
        a, b = bounds(operation)
        if kind == 'assign':
            if 'value' not in operation:
                raise RangeError('missing value')
            validate_value(operation['value'])
            if a != b:
                result = cut(result, a, b) + [(a, b, operation['value'])]
        elif kind == 'unassign':
            result = cut(result, a, b)
        elif kind == 'splice':
            if 'length' not in operation:
                raise RangeError('missing insertion length')
            length = integer(operation['length'])
            if length < 0:
                raise RangeError('negative insertion length')
            delta = length - (b - a)
            output = []
            for start, end, value in result:
                if start < a:
                    output.append((start, min(end, a), value))
                if end > b:
                    output.append((max(start, b) + delta, end + delta, value))
            result = output
        else:
            if 'at' not in operation:
                raise RangeError('missing destination')
            at = integer(operation['at'])
            if a != b:
                copied = [(max(s, a) + at - a, min(e, b) + at - a, value)
                          for s, e, value in result if s < b and e > a]
                result = cut(result, at, at + b - a) + copied
        result = canonical(result)
    return [{'start': s, 'end': e, 'value': clone(v)} for s, e, v in result]
