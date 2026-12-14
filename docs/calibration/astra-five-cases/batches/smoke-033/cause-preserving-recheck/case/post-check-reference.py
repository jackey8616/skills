"""Min-cost residual balance repair from the unconstrained edgewise minimum."""
class FlowError(ValueError):
    pass


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def minimum_flow(nodes, edges, balances):
    if not isinstance(nodes, list) or not isinstance(edges, list) or not isinstance(balances, dict):
        raise FlowError('invalid containers')
    if len(nodes) > 30 or len(edges) > 80:
        raise FlowError('collection too large')
    if any(not isinstance(node, str) for node in nodes) or len(set(nodes)) != len(nodes):
        raise FlowError('node names must be unique strings')
    if any(not isinstance(node, str) or node not in nodes or not integer(amount) for node, amount in balances.items()):
        raise FlowError('invalid balance')
    if sum(balances.values()) != 0:
        raise FlowError('balances must sum to zero')
    seen = set()
    records = []
    for edge in edges:
        if not isinstance(edge, dict) or not {'id', 'source', 'target', 'lower', 'upper', 'cost'} <= edge.keys():
            raise FlowError('missing edge fields')
        name, source, target = edge['id'], edge['source'], edge['target']
        lower, upper, cost = edge['lower'], edge['upper'], edge['cost']
        if not all(isinstance(value, str) for value in (name, source, target)):
            raise FlowError('edge names must be strings')
        if name in seen or source not in nodes or target not in nodes:
            raise FlowError('duplicate id or unknown node')
        if not all(integer(value) for value in (lower, upper, cost)) or not 0 <= lower <= upper <= 20:
            raise FlowError('invalid bounds or cost')
        seen.add(name)
        records.append((name, source, target, lower, upper, cost))
    records.sort()
    rank = {node: index for index, node in enumerate(sorted(nodes))}
    count = len(nodes)
    source, sink = count, count + 1
    graph = [[] for _ in range(count + 2)]

    def arc(start, end, capacity, reverse_capacity, cost):
        forward_index = len(graph[start])
        reverse_index = len(graph[end]) + (start == end)
        forward = [end, capacity, cost, reverse_index]
        backward = [start, reverse_capacity, -cost, forward_index]
        graph[start].append(forward)
        graph[end].append(backward)
        return forward

    scale = 21 ** len(records)
    net = {node: 0 for node in nodes}
    handles = []
    for index, (name, start, end, lower, upper, unit) in enumerate(records):
        encoded = unit * scale + 21 ** (len(records) - index - 1)
        initial = upper if encoded < 0 else lower
        forward = arc(rank[start], rank[end], upper - initial, initial - lower, encoded)
        handles.append(forward)
        net[start] += initial
        net[end] -= initial
    required = 0
    for node in nodes:
        need = balances.get(node, 0) - net[node]
        if need > 0:
            arc(source, rank[node], need, 0, 0)
            required += need
        elif need < 0:
            arc(rank[node], sink, -need, 0, 0)
    sent = 0
    while sent < required:
        distance = [None] * len(graph)
        previous = [None] * len(graph)
        distance[source] = 0
        for _ in range(len(graph) - 1):
            changed = False
            for start, outgoing in enumerate(graph):
                if distance[start] is None:
                    continue
                for index, edge in enumerate(outgoing):
                    end, capacity, price, reverse = edge
                    candidate = distance[start] + price
                    if capacity and (distance[end] is None or candidate < distance[end]):
                        distance[end] = candidate
                        previous[end] = (start, index)
                        changed = True
            if not changed:
                break
        if distance[sink] is None:
            return None
        amount = required - sent
        node = sink
        while node != source:
            start, index = previous[node]
            amount = min(amount, graph[start][index][1])
            node = start
        node = sink
        while node != source:
            start, index = previous[node]
            edge = graph[start][index]
            edge[1] -= amount
            graph[node][edge[3]][1] += amount
            node = start
        sent += amount
    flows = [(record[0], record[4] - handle[1]) for record, handle in zip(records, handles)]
    total = sum(amount * record[5] for (name, amount), record in zip(flows, records))
    return {'flows': flows, 'cost': total}
