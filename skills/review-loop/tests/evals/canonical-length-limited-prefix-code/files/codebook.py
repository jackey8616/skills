"""Exact canonical, length-limited complete binary prefix codes."""


class CodebookError(ValueError):
    pass


def build_codebook(entries, max_length):
    if (not isinstance(entries, list) or len(entries) > 40
            or not isinstance(max_length, int) or isinstance(max_length, bool)
            or not 0 <= max_length <= 40):
        raise CodebookError('invalid collection or length limit')
    weights = {}
    for entry in entries:
        if not isinstance(entry, dict) or not {'symbol', 'weight'} <= entry.keys():
            raise CodebookError('invalid entry')
        symbol, weight = entry['symbol'], entry['weight']
        if (not isinstance(symbol, str) or symbol in weights
                or not isinstance(weight, int) or isinstance(weight, bool)
                or weight < 0):
            raise CodebookError('invalid symbol or weight')
        weights[symbol] = int(weight)
    names = sorted(weights)
    count = len(names)
    if not count:
        return {'codes': {}, 'lengths': [], 'cost': 0}
    if count == 1:
        return {'codes': {names[0]: ''}, 'lengths': [(names[0], 0)], 'cost': 0}
    raise NotImplementedError('length-limited codebooks are not implemented')
