"""Minimum-cost rooted directed spanning trees."""

class ArborescenceError(ValueError):
    pass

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
    if len(nodes) == 1:
        return {'edges': [], 'parents': {}, 'cost': 0}
    raise NotImplementedError('nontrivial arborescences are not implemented')
