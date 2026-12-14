"""Independent finite enumeration of feasible complete length assignments."""
import itertools
import random
import time
from codebook import CodebookError, build_codebook


def exhaustive(entries, limit):
    weights = {entry['symbol']: entry['weight'] for entry in entries}
    names = sorted(weights)
    if not names:
        return ()
    if len(names) == 1:
        return (0,)
    choices = []
    for lengths in itertools.product(range(1, limit + 1), repeat=len(names)):
        if sum(2 ** (limit - length) for length in lengths) == 2 ** limit:
            choices.append((sum(weights[name] * length for name, length in zip(names, lengths)), lengths))
    return min(choices)[1] if choices else None


def validate(entries, limit, result):
    names = sorted(entry['symbol'] for entry in entries)
    weights = {entry['symbol']: entry['weight'] for entry in entries}
    assert set(result) == {'codes', 'lengths', 'cost'}
    assert [name for name, length in result['lengths']] == names
    assert all(type(length) is int and 0 <= length <= limit for name, length in result['lengths'])
    assert set(result['codes']) == set(names)
    assert type(result['cost']) is int
    assert result['cost'] == sum(weights[name] * length for name, length in result['lengths'])
    for name, length in result['lengths']:
        assert len(result['codes'][name]) == length
        assert set(result['codes'][name]) <= set('01')
    words = list(result['codes'].values())
    assert all(not a.startswith(b) for i, a in enumerate(words) for j, b in enumerate(words) if i != j)
    if names:
        assert sum(2 ** (limit - length) for name, length in result['lengths']) == 2 ** limit
    ordered = sorted(result['lengths'], key=lambda pair: (pair[1], pair[0]))
    if len(ordered) > 1:
        first_name, first_length = ordered[0]
        assert result['codes'][first_name] == '0' * first_length
        for (before, before_length), (after, after_length) in zip(ordered, ordered[1:]):
            assert int(result['codes'][after], 2) == (int(result['codes'][before], 2) + 1) * 2 ** (after_length - before_length)


randomizer = random.Random(15847)
checked = 0
for count in range(7):
    for limit in range(5):
        for _ in range(12):
            entries = [{'symbol': str(index), 'weight': randomizer.randrange(7)} for index in range(count)]
            randomizer.shuffle(entries)
            expected = exhaustive(entries, limit)
            if expected is None:
                try:
                    build_codebook(entries, limit)
                except CodebookError:
                    pass
                else:
                    raise AssertionError((entries, limit, 'expected infeasible'))
            else:
                actual = build_codebook(entries, limit)
                validate(entries, limit, actual)
                assert tuple(length for name, length in actual['lengths']) == expected, (entries, limit, actual, expected)
            checked += 1
print('Independent exhaustive comparisons:', checked)
started = time.monotonic()
entries = [{'symbol': '%02d' % index, 'weight': 0} for index in range(40)]
result = build_codebook(entries, 40)
validate(entries, 40, result)
assert [length for name, length in result['lengths']] == list(range(1, 39)) + [39, 39]
for limit in (6, 12, 40):
    entries = [{'symbol': '%02d' % index, 'weight': 2 ** 1024 + randomizer.randrange(100)} for index in range(40)]
    result = build_codebook(entries, limit)
    validate(entries, limit, result)
    short = set(sorted(range(40), key=lambda i: (-entries[i]['weight'], entries[i]['symbol']))[:24])
    assert result['lengths'] == [(entries[i]['symbol'], 5 if i in short else 6) for i in range(40)]
print('Full bounds and 1025-bit weights passed in %.3f seconds' % (time.monotonic() - started))
