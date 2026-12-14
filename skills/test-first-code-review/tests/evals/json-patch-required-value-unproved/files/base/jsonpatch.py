"""Apply JSON edits without modifying the caller's document."""
from copy import deepcopy


class PatchError(ValueError):
    pass


def apply_patch(document, operations):
    result = deepcopy(document)
    for operation in operations:
        if operation['op'] != 'add':
            raise PatchError('unsupported operation')
        path = operation['path']
        if path == '':
            result = deepcopy(operation['value'])
        elif isinstance(result, dict) and path.startswith('/') and '/' not in path[1:]:
            result[path[1:]] = deepcopy(operation['value'])
        else:
            raise PatchError('unsupported path')
    return result
