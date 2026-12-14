"""Canonical LCS edits, then connected cross-side edit regions."""
class MergeError(ValueError):
    pass


def matches(base, side):
    n, m = len(base), len(side)
    lengths = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            lengths[i][j] = (1 + lengths[i + 1][j + 1] if base[i] == side[j]
                              else max(lengths[i + 1][j], lengths[i][j + 1]))
    remaining, i, j, pairs = lengths[0][0], 0, 0, []
    while remaining:
        pair = next((p, q) for p in range(i, n) for q in range(j, m)
                    if base[p] == side[q] and lengths[p + 1][q + 1] == remaining - 1)
        pairs.append(pair)
        i, j = pair[0] + 1, pair[1] + 1
        remaining -= 1
    return pairs


def edits(base, side, owner):
    result, a, b = [], 0, 0
    for i, j in matches(base, side) + [(len(base), len(side))]:
        if a != i or b != j:
            result.append((a, i, side[b:j], owner))
        a, b = i + 1, j + 1
    return result


def overlap(first, second):
    a, b = first[:2]
    c, d = second[:2]
    if a == b and c == d:
        return a == c
    if a == b:
        return c < a < d
    if c == d:
        return a < c < b
    return max(a, c) < min(b, d)


def merge3(base, left, right):
    for value in (base, left, right):
        if not isinstance(value, list) or len(value) > 160 or any(not isinstance(line, str) for line in value):
            raise MergeError('expected at most 160 strings in each list')
    changes = edits(base, left, 0) + edits(base, right, 1)
    parents = list(range(len(changes)))

    def root(i):
        while i != parents[i]:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for i, first in enumerate(changes):
        for j, second in enumerate(changes[:i]):
            if first[3] != second[3] and overlap(first, second):
                parents[root(i)] = root(j)
    groups = {}
    for i, change in enumerate(changes):
        groups.setdefault(root(i), []).append(change)
    regions = sorted((min(c[0] for c in group), max(c[1] for c in group), group)
                     for group in groups.values())
    output, cursor = [], 0

    def clean(lines):
        if not lines:
            return
        if output and output[-1][0] == 'ok':
            output[-1][1].extend(lines)
        else:
            output.append(('ok', list(lines)))

    def project(start, end, group, owner):
        result, position = [], start
        for a, b, replacement, side in sorted(group, key=lambda c: (c[0], c[1])):
            if side == owner:
                result.extend(base[position:a])
                result.extend(replacement)
                position = b
        result.extend(base[position:end])
        return result

    for start, end, group in regions:
        clean(base[cursor:start])
        old = base[start:end]
        first = project(start, end, group, 0)
        second = project(start, end, group, 1)
        if first == second:
            clean(first)
        elif first == old:
            clean(second)
        elif second == old:
            clean(first)
        else:
            output.append(('conflict', list(old), list(first), list(second)))
        cursor = end
    clean(base[cursor:])
    return output


def render(chunks, side):
    """Flatten merge chunks using one conflict projection."""
    if not isinstance(side, str) or side not in ('base', 'left', 'right'):
        raise MergeError('unknown projection')
    if not isinstance(chunks, list):
        raise MergeError('chunks must be a list')
    lines = []
    for chunk in chunks:
        if not isinstance(chunk, tuple) or not chunk:
            raise MergeError('chunk must be a nonempty tuple')
        tag = chunk[0]
        if not isinstance(tag, str):
            raise MergeError('chunk tag must be a string')
        if tag == 'ok' and len(chunk) == 2:
            selected = 1
        elif tag == 'conflict' and len(chunk) == 4:
            selected = {'base': 1, 'left': 2, 'right': 3}[side]
        else:
            raise MergeError('invalid chunk tag or arity')
        for payload in chunk[1:]:
            if not isinstance(payload, list) or any(not isinstance(line, str) for line in payload):
                raise MergeError('payload must contain strings')
        lines.extend(chunk[selected])
    return lines
