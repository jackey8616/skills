"""Iterative dependency evaluation using the unchanged patch engine."""
import heapq
from jsonpatch import PatchError, apply_patch


class HistoryError(ValueError):
    pass


def build_history(initial, transactions):
    if not isinstance(transactions, list) or len(transactions) > 40:
        raise HistoryError('transactions must be a bounded list')
    records = {}
    for transaction in transactions:
        if not isinstance(transaction, dict) or not {'id', 'parent', 'operations'} <= transaction.keys():
            raise HistoryError('transaction fields are required')
        name, parent, operations = transaction['id'], transaction['parent'], transaction['operations']
        if not isinstance(name, str) or not isinstance(parent, str) or name == 'root':
            raise HistoryError('version ids must be strings and cannot replace root')
        if name in records:
            raise HistoryError('duplicate version id')
        if not isinstance(operations, list) or len(operations) > 30:
            raise HistoryError('operations must be a bounded list')
        records[name] = (parent, operations)
    children = {name: [] for name in ['root', *records]}
    for name, (parent, _) in records.items():
        if parent not in children:
            raise HistoryError('unknown parent')
        children[parent].append(name)
    versions = {'root': apply_patch(initial, [])}
    ready = list(children['root'])
    heapq.heapify(ready)
    order = []
    while ready:
        name = heapq.heappop(ready)
        parent, operations = records[name]
        try:
            value = apply_patch(versions[parent], operations)
        except PatchError as error:
            raise HistoryError(str(error)) from error
        versions[name] = value
        order.append(name)
        for child in children[name]:
            heapq.heappush(ready, child)
    if len(order) != len(records):
        raise HistoryError('dependency cycle')
    return {'order': order, 'versions': versions}
