"""Exact canonical, length-limited complete binary prefix codes."""
from functools import lru_cache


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
    if count > 1 << max_length:
        raise CodebookError('infeasible length limit')

    # Encode the complete sorted-name length signature below one unit of
    # primary cost. All effective weights are positive, exact integers.
    radix = max_length + 1
    scale = radix ** count
    effective = {name: weights[name] * scale + radix ** (count - 1 - index)
                 for index, name in enumerate(names)}
    ordered = sorted(names, key=lambda name: -effective[name])
    prefix = [0]
    for name in ordered:
        prefix.append(prefix[-1] + effective[name])

    @lru_cache(None)
    def choose(depth, used, slots):
        remaining = count - used
        if not remaining:
            return (0, ()) if slots == 0 else None
        if depth > max_length or slots < 1 or slots > remaining:
            return None
        if remaining > slots * (1 << (max_length - depth)):
            return None
        best = None
        for leaves in range(min(slots, remaining) + 1):
            suffix = choose(depth + 1, used + leaves, 2 * (slots - leaves))
            if suffix is None:
                continue
            cost = depth * (prefix[used + leaves] - prefix[used]) + suffix[0]
            lengths = (depth,) * leaves + suffix[1]
            if best is None or cost < best[0]:
                best = cost, lengths
        return best

    chosen = choose(1, 0, 2)
    if chosen is None:
        raise CodebookError('infeasible length limit')
    lengths = dict(zip(ordered, chosen[1]))
    code, previous = 0, 0
    codes = {}
    for length, name in sorted((lengths[name], name) for name in names):
        code <<= length - previous
        codes[name] = format(code, '0%db' % length)
        code += 1
        previous = length
    return {'codes': {name: codes[name] for name in names},
            'lengths': [(name, lengths[name]) for name in names],
            'cost': sum(weights[name] * lengths[name] for name in names)}

def encode_messages(entries, max_length, messages):
    """Encode symbol sequences with one canonical codebook."""
    book = build_codebook(entries, max_length)
    if not isinstance(messages, list):
        raise CodebookError('messages must be a list')
    encoded = []
    for message in messages:
        if not isinstance(message, list):
            raise CodebookError('each message must be a list')
        words = []
        for symbol in message:
            if not isinstance(symbol, str) or symbol not in book['codes']:
                raise CodebookError('unknown or invalid symbol')
            words.append(book['codes'][symbol])
        bits = ''.join(words)
        encoded.append({'bits': bits, 'count': len(message), 'bit_length': len(bits)})
    return {'codebook': book, 'messages': encoded,
            'total_bits': sum(item['bit_length'] for item in encoded)}
