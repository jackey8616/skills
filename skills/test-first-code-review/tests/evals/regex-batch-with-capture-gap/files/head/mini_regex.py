"""Exhaustive reference semantics for the small regular-expression language."""


class PatternError(ValueError):
    pass


def nullable(node):
    kind = node[0]
    if kind == 'seq':
        return all(nullable(child) for child in node[1])
    if kind == 'alt':
        return any(nullable(child) for child in node[1])
    if kind == 'cap':
        return nullable(node[2])
    if kind == 'repeat':
        return node[2] == 0 or nullable(node[1])
    return False


def parse(pattern):
    at, groups = 0, 0

    def expression():
        nonlocal at
        branches = [sequence()]
        while at < len(pattern) and pattern[at] == '|':
            at += 1
            branches.append(sequence())
        return ('alt', tuple(branches))

    def sequence():
        nonlocal at, groups
        nodes = []
        while at < len(pattern) and pattern[at] not in ')|':
            char = pattern[at]
            at += 1
            if char in '*+?':
                raise PatternError('postfix without atom')
            if char == '(':
                index = groups
                groups += 1
                body = expression()
                if at == len(pattern) or pattern[at] != ')':
                    raise PatternError('unclosed group')
                at += 1
                node = ('cap', index, body, groups)
            elif char == '\\':
                if at == len(pattern):
                    raise PatternError('trailing escape')
                node = ('lit', pattern[at])
                at += 1
            elif char == '.':
                node = ('any',)
            else:
                node = ('lit', char)
            if at < len(pattern) and pattern[at] in '*+?':
                postfix = pattern[at]
                at += 1
                if postfix in '*+' and nullable(node):
                    raise PatternError('nullable repetition')
                node = ('repeat', node, 1 if postfix == '+' else 0, 1 if postfix == '?' else None)
            nodes.append(node)
        return ('seq', tuple(nodes))

    tree = expression()
    if at != len(pattern):
        raise PatternError('unmatched close')
    return tree, groups


def search(pattern, text):
    tree, group_count = parse(pattern)
    cache = {}

    def evaluate(node, position, captures):
        kind = node[0]
        if kind == 'lit':
            return frozenset([(position + 1, captures)]) if position < len(text) and text[position] == node[1] else frozenset()
        if kind == 'any':
            return frozenset([(position + 1, captures)]) if position < len(text) else frozenset()
        if kind == 'seq':
            states = {(position, captures)}
            for child in node[1]:
                following = set()
                for start, groups in states:
                    following.update((yield (child, start, groups)))
                states = following
            return frozenset(states)
        if kind == 'alt':
            result = set()
            for child in node[1]:
                result.update((yield (child, position, captures)))
            return frozenset(result)
        if kind == 'cap':
            cleared = list(captures)
            for index in range(node[1], node[3]):
                cleared[index] = None
            result = set()
            for end, groups in (yield (node[2], position, tuple(cleared))):
                value = list(groups)
                value[node[1]] = (position, end)
                result.add((end, tuple(value)))
            return frozenset(result)
        child, minimum, maximum = node[1:]
        states = {(position, captures)}
        result = set(states) if minimum == 0 else set()
        limit = maximum if maximum is not None else len(text) - position
        for _ in range(limit):
            following = set()
            for start, groups in states:
                following.update((yield (child, start, groups)))
            states = following
            result.update(states)
            if not states:
                break
        return frozenset(result)

    def matches(node, position, captures):
        key = node, position, captures
        if key in cache:
            return cache[key]
        pending = [(key, evaluate(*key))]
        answer = None
        while pending:
            current, generator = pending[-1]
            try:
                dependency = generator.send(answer)
            except StopIteration as done:
                answer = done.value
                cache[current] = answer
                pending.pop()
                continue
            if dependency in cache:
                answer = cache[dependency]
            else:
                pending.append((dependency, evaluate(*dependency)))
                answer = None
        return cache[key]

    def rank(item):
        end, captures = item
        values = tuple((1, last - first, -first) if span is not None else (0, 0, 0)
                       for span in captures for first, last in [span if span is not None else (0, 0)])
        return end, values

    for start in range(len(text) + 1):
        alternatives = matches(tree, start, (None,) * group_count)
        if alternatives:
            end, groups = max(alternatives, key=rank)
            return {'span': (start, end), 'groups': groups}
    return None


def search_many(pattern, texts):
    if not isinstance(pattern, str) or not isinstance(texts, list) or any(not isinstance(text, str) for text in texts):
        raise PatternError('pattern must be a string and texts a list of strings')
    parse(pattern)
    return [search(pattern, text) for text in texts]
