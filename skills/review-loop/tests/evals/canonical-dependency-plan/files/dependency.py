class PlanError(ValueError):
    pass


def dependency_plan(nodes, edges):
    if not isinstance(nodes, list) or not isinstance(edges, list):
        raise PlanError('lists required')
    if edges:
        raise PlanError('dependencies are not supported yet')
    if any(not isinstance(node, str) for node in nodes) or len(set(nodes)) != len(nodes):
        raise PlanError('unique string nodes required')
    return {'order': sorted(nodes), 'blocked': [], 'cycle': []}
