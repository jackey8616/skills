import copy

def merge_documents(base, left, right):
    if base == left == right:
        return {'value': copy.deepcopy(base), 'conflicts': []}
    raise NotImplementedError('changed documents are not implemented')
