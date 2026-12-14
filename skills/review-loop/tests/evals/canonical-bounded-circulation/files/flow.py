class FlowError(ValueError):
    pass


def minimum_flow(nodes, edges, balances):
    if not edges and not any(balances.values()):
        return {'flows': [], 'cost': 0}
    if len(edges) == 1:
        edge = edges[0]
        amount = balances.get(edge['source'], 0)
        if edge['source'] != edge['target'] and balances.get(edge['target'], 0) == -amount and edge['lower'] <= amount <= edge['upper']:
            return {'flows': [(edge['id'], amount)], 'cost': amount * edge['cost']}
    raise NotImplementedError('general bounded circulation is not implemented')
