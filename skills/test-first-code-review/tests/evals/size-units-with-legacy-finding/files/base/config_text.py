"""Small text helpers for configuration files."""
import re


COUNT = re.compile(r'([0-9]{1,100})')


def parse_size(text):
    """Parse a plain nonnegative byte count containing at most 100 digits."""
    match = COUNT.fullmatch(text)
    if match is None:
        raise ValueError('invalid size')
    return int(match.group(1))


def split_values(text):
    """Split on commas outside double quotes, preserving every character.

    Inside quotes a backslash escapes the next character. Backslashes outside
    quotes are ordinary characters. Do not strip spaces or decode escapes.
    Empty values are retained; empty input is one empty value. An unmatched
    double quote or an unfinished escape inside quotes raises ValueError.
    """
    parts, start, quoted, previous = [], 0, False, ''
    for at, character in enumerate(text):
        if quoted:
            if character == '"' and previous != '\\':
                quoted = False
        elif character == '"':
            quoted = True
        elif character == ',':
            parts.append(text[start:at])
            start = at + 1
        previous = character
    if quoted:
        raise ValueError('unfinished quoted value')
    parts.append(text[start:])
    return parts
