"""The original editor supports assigning an initially empty map."""
from copy import deepcopy


class RangeError(ValueError):
    pass


def edit_intervals(segments, operations):
    result = deepcopy(segments)
    for operation in operations:
        if operation.get('op') != 'assign' or result:
            raise RangeError('only assignment to an empty map is supported')
        result = [{'start': operation['start'], 'end': operation['end'],
                   'value': deepcopy(operation['value'])}]
    return result
