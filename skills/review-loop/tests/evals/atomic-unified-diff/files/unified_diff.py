"""Small whole-file replacement helper."""
class PatchError(ValueError):
    pass


def apply_diff(files, patch):
    result = dict(files)
    if not patch:
        return result
    lines = patch.splitlines(keepends=True)
    if len(lines) < 3 or not lines[0].startswith('--- a/'):
        raise PatchError('invalid patch')
    path = lines[0][6:-1]
    result[path] = ''.join(line[1:] for line in lines[3:] if line.startswith(('+', ' ')))
    return result
