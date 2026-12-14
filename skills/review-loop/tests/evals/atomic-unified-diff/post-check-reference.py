"""Reference for the specified unified-diff subset."""
import re


class PatchError(ValueError):
    pass


def split_lines(text):
    parts = text.split('\n')
    return [part + '\n' for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def path_header(line, prefix):
    if not line.startswith(prefix) or not line.endswith('\n'):
        raise PatchError('missing file header')
    value = line[len(prefix):-1]
    if value == '/dev/null':
        return None
    lead = 'a/' if prefix == '--- ' else 'b/'
    if not value.startswith(lead):
        raise PatchError('invalid header path')
    path = value[2:]
    if any(char in path for char in ('\\', '\x00', '\t', '\n')) or any(part in ('', '.', '..') for part in path.split('/')):
        raise PatchError('invalid path')
    return path


def apply_diff(files, patch):
    result = dict(files)
    if not patch:
        return result
    if not patch.endswith('\n'):
        raise PatchError('unterminated patch line')
    lines = split_lines(patch)
    at = 0
    marker = '\\ No newline at end of file\n'
    while at < len(lines):
        if at + 1 >= len(lines):
            raise PatchError('missing headers')
        old = path_header(lines[at], '--- ')
        new = path_header(lines[at + 1], '+++ ')
        at += 2
        if old is None and new is None or old is not None and new is not None and old != new:
            raise PatchError('invalid file pair')
        path = old if old is not None else new
        if old is None:
            if path in result:
                raise PatchError('creation exists')
            source = []
        else:
            if path not in result:
                raise PatchError('source absent')
            source = split_lines(result[path])
        output, cursor, hunks = [], 0, 0
        while at < len(lines) and lines[at].startswith('@@ '):
            match = re.fullmatch(r'@@ -([0-9]+)(?:,([0-9]+))? \+([0-9]+)(?:,([0-9]+))? @@(?: [^\n]*)?\n', lines[at])
            if not match:
                raise PatchError('invalid hunk header')
            try:
                oldstart, oldcount, newstart, newcount = [int(value) if value is not None else 1 for value in match.groups()]
            except ValueError as exc:
                raise PatchError('invalid range') from exc
            if oldcount and oldstart == 0 or newcount and newstart == 0:
                raise PatchError('invalid range start')
            position = oldstart - 1 if oldcount else oldstart
            if position < cursor or position > len(source) or position + oldcount > len(source):
                raise PatchError('invalid source range')
            output.extend(source[cursor:position])
            expected = len(output) + (1 if newcount else 0)
            if newstart != expected:
                raise PatchError('invalid output range')
            at += 1
            entries, used_old, used_new = [], 0, 0
            while at < len(lines):
                line = lines[at]
                if line == marker:
                    if not entries or entries[-1][2]:
                        raise PatchError('orphan or repeated marker')
                    entries[-1][1] = entries[-1][1][:-1]
                    entries[-1][2] = True
                    at += 1
                    continue
                if used_old == oldcount and used_new == newcount:
                    break
                if not line or line[0] not in ' +-':
                    raise PatchError('invalid hunk body')
                kind = line[0]
                entries.append([kind, line[1:], False])
                used_old += kind != '+'
                used_new += kind != '-'
                if used_old > oldcount or used_new > newcount:
                    raise PatchError('too much hunk content')
                at += 1
            if used_old != oldcount or used_new != newcount:
                raise PatchError('incomplete hunk')
            cursor = position
            for kind, text, marked in entries:
                if kind != '+':
                    if source[cursor] != text:
                        raise PatchError('source content mismatch')
                    cursor += 1
                if kind != '-':
                    output.append(text)
            hunks += 1
        if not hunks:
            raise PatchError('missing hunks')
        output.extend(source[cursor:])
        if any(not line.endswith('\n') for line in output[:-1]):
            raise PatchError('non-final missing newline')
        if new is None:
            if output:
                raise PatchError('deletion retains content')
            del result[path]
        else:
            result[path] = ''.join(output)
    return result
