"""Canonical merge graph evaluated through the supplied immutable engines."""
import heapq
from jsonpatch import PatchError, apply_patch
from jsonmerge import merge_documents


class HistoryError(ValueError):
    pass


def build_merged_history(initial, transactions):
    if not isinstance(transactions, list) or len(transactions) > 40:
        raise HistoryError('transactions must be a bounded list')
    records = {}
    for entry in transactions:
        if not isinstance(entry, dict) or not {'id', 'operations'} <= entry.keys():
            raise HistoryError('required transaction fields')
        name, operations = entry['id'], entry['operations']
        if not isinstance(name, str) or name == 'root' or name in records:
            raise HistoryError('invalid or duplicate version id')
        if not isinstance(operations, list) or len(operations) > 30:
            raise HistoryError('operations must be a bounded list')
        merging = {'base', 'left', 'right'} & entry.keys()
        if 'parent' in entry:
            if merging:
                raise HistoryError('mixed dependency forms')
            kind, roles = 'parent', [entry['parent']]
        elif merging == {'base', 'left', 'right'}:
            kind, roles = 'merge', [entry['base'], entry['left'], entry['right']]
        else:
            raise HistoryError('required dependency fields')
        if not all(isinstance(parent, str) for parent in roles):
            raise HistoryError('dependencies must be strings')
        records[name] = kind, roles, operations
    children = {name: [] for name in records}
    remaining = {}
    for name, (_, roles, _) in records.items():
        dependencies = set(roles) - {'root'}
        if any(parent not in records for parent in dependencies):
            raise HistoryError('unknown dependency')
        remaining[name] = len(dependencies)
        for parent in dependencies:
            children[parent].append(name)
    ready = [name for name, count in remaining.items() if count == 0]
    heapq.heapify(ready)
    versions = {'root': apply_patch(initial, [])}
    conflicts = {'root': []}
    order = []
    while ready:
        name = heapq.heappop(ready)
        kind, roles, operations = records[name]
        if kind == 'parent':
            value = versions[roles[0]]
            observed = []
        else:
            merged = merge_documents(*(versions[role] for role in roles))
            value, observed = merged['value'], merged['conflicts']
        try:
            value = apply_patch(value, operations)
        except PatchError as error:
            raise HistoryError(str(error)) from error
        versions[name] = value
        conflicts[name] = observed
        order.append(name)
        for child in children[name]:
            remaining[child] -= 1
            if remaining[child] == 0:
                heapq.heappush(ready, child)
    if len(order) != len(records):
        raise HistoryError('dependency cycle')
    return {'order': order, 'versions': versions, 'conflicts': conflicts}


def history_summary(initial, transactions):
    history = build_merged_history(initial, transactions)
    result = []
    for name in ['root', *history['order']]:
        counts = {'id': name, 'objects': 0, 'arrays': 0, 'scalars': 0,
                  'max_depth': 0, 'conflicts': len(history['conflicts'][name])}
        pending = [(history['versions'][name], 0)]
        while pending:
            value, depth = pending.pop()
            counts['max_depth'] = max(counts['max_depth'], depth)
            if isinstance(value, dict):
                counts['objects'] += 1
                pending.extend((child, depth + 1) for child in value.values())
            elif isinstance(value, list):
                counts['arrays'] += 1
                pending.extend((child, depth + 1) for child in value)
            else:
                counts['scalars'] += 1
        result.append(counts)
    return result
