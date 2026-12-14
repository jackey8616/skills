"""Kahn prefix and polynomial shortest directed-cycle diagnostics."""
from collections import deque
import heapq


class PlanError(ValueError):
    pass


def dependency_plan(nodes, edges):
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise PlanError('lists required')
    if len(nodes) > 80 or any(not isinstance(node, str) for node in nodes):
        raise PlanError('at most 80 string nodes required')
    if len(set(nodes)) != len(nodes):
        raise PlanError('unique nodes required')
    graph = {node: set() for node in nodes}
    indegree = {node: 0 for node in nodes}
    for edge in edges:
        if not isinstance(edge, (list, tuple)) or len(edge) != 2:
            raise PlanError('two endpoints required')
        source, target = edge
        if not isinstance(source, str) or not isinstance(target, str):
            raise PlanError('string endpoints required')
        if source not in graph or target not in graph:
            raise PlanError('unknown endpoint')
        if target not in graph[source]:
            indegree[target] += 1
            graph[source].add(target)
    ready = sorted(node for node in nodes if indegree[node] == 0)
    order = []
    while ready:
        node = heapq.heappop(ready)
        order.append(node)
        for target in sorted(graph[node]):
            indegree[target] -= 1
            if indegree[target] == 0:
                heapq.heappush(ready, target)
    blocked = sorted(set(nodes) - set(order))
    remaining = set(blocked)
    candidates = []
    for start in blocked:
        queue = deque([start])
        paths = {start: (start,)}
        while queue:
            node = queue.popleft()
            for target in sorted(graph[node] & remaining):
                if target == start:
                    path = paths[node]
                    pivot = path.index(min(path))
                    normalized = path[pivot:] + path[:pivot]
                    candidates.append(normalized)
                elif target not in paths:
                    paths[target] = paths[node] + (target,)
                    queue.append(target)
    chosen = min(candidates, key=lambda path: (len(path), path)) if candidates else ()
    cycle = list(chosen) + [chosen[0]] if chosen else []
    return {'order': order, 'blocked': blocked, 'cycle': cycle}
