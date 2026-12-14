"""Exact directed spanning arborescence with a global incoming-edge signature."""


class ArborescenceError(ValueError):
    pass


def _contract(vertices, root, edges):
    incoming = {}
    for edge in edges:
        u, v, weight, _ = edge
        if u != v and v != root:
            if v not in incoming or weight < incoming[v][2]:
                incoming[v] = edge
    if any(v != root and v not in incoming for v in vertices):
        return None
    finished = {root}
    cycle = None
    for start in vertices:
        current, path, seen = start, [], set()
        while current not in finished and current not in seen:
            seen.add(current)
            path.append(current)
            current = incoming[current][0]
        if current in seen:
            cycle = set(path[path.index(current):])
            break
        finished.update(path)
    if cycle is None:
        return list(incoming.values())
    representative = min(vertices) - 1
    reduced_vertices = [v for v in vertices if v not in cycle] + [representative]
    reduced_edges = []
    for edge in edges:
        u, v, weight, _ = edge
        if u in cycle and v in cycle:
            continue
        adjusted = weight - incoming[v][2] if v in cycle else weight
        reduced_edges.append((representative if u in cycle else u,
                              representative if v in cycle else v,
                              adjusted, edge))
    chosen = _contract(reduced_vertices, root, reduced_edges)
    if chosen is None:
        return None
    expanded = [edge[3] for edge in chosen]
    entered = next(edge[1] for edge in expanded if edge[0] not in cycle and edge[1] in cycle)
    expanded.extend(incoming[v] for v in cycle if v != entered)
    return expanded


def minimum_arborescence(nodes, edges, root):
    if not isinstance(nodes, list) or not 1 <= len(nodes) <= 40:
        raise ArborescenceError('nodes must be a nonempty bounded list')
    if any(not isinstance(node, str) for node in nodes) or len(set(nodes)) != len(nodes):
        raise ArborescenceError('nodes must be distinct strings')
    if not isinstance(root, str) or root not in nodes:
        raise ArborescenceError('root must name a node')
    if not isinstance(edges, list) or len(edges) > 200:
        raise ArborescenceError('edges must be a bounded list')
    ids = set()
    for edge in edges:
        if not isinstance(edge, dict) or not {'id', 'source', 'target', 'cost'} <= edge.keys():
            raise ArborescenceError('edge fields are required')
        if not isinstance(edge['id'], str) or edge['id'] in ids:
            raise ArborescenceError('edge ids must be distinct strings')
        ids.add(edge['id'])
        if any(not isinstance(edge[key], str) or edge[key] not in nodes for key in ('source', 'target')):
            raise ArborescenceError('edge endpoints must name nodes')
        if not isinstance(edge['cost'], int) or isinstance(edge['cost'], bool):
            raise ArborescenceError('edge costs must be integers, not booleans')
    ordered = sorted(node for node in nodes if node != root)
    positions = {node: i for i, node in enumerate(ordered)}
    vertices = {node: i for i, node in enumerate(nodes)}
    ranks = {name: i for i, name in enumerate(sorted(ids))}
    radix = len(edges) + 1
    scale = radix ** len(ordered)
    encoded = []
    for index, edge in enumerate(edges):
        if edge['target'] == root or edge['source'] == edge['target']:
            continue
        digit = ranks[edge['id']] * radix ** (len(ordered) - 1 - positions[edge['target']])
        weight = int(edge['cost']) * scale + digit
        encoded.append((vertices[edge['source']], vertices[edge['target']], weight, index))
    chosen = _contract(list(vertices.values()), vertices[root], encoded)
    if chosen is None:
        raise ArborescenceError('no rooted spanning arborescence exists')
    selected = {edges[edge[3]]['target']: edges[edge[3]] for edge in chosen}
    return {'edges': [selected[node]['id'] for node in ordered],
            'parents': {node: selected[node]['source'] for node in ordered},
            'cost': sum(int(edge['cost']) for edge in selected.values())}
