"""Evaluate a set of named JSON versions."""
class HistoryError(ValueError):
    pass


def build_history(initial, transactions):
    if not isinstance(transactions, list):
        raise HistoryError('transactions must be a list')
    if transactions:
        raise HistoryError('version transactions are not supported')
    return {'order': [], 'versions': {'root': initial}}
