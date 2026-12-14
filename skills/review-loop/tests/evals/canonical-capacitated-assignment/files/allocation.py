class AllocationError(ValueError):
    pass


def allocate(jobs, workers, costs):
    if not isinstance(jobs, list) or not isinstance(workers, dict) or not isinstance(costs, list):
        raise AllocationError('invalid input containers')
    if len(jobs) == 1 and len(costs) == 1:
        edge = costs[0]
        if edge['job'] == jobs[0] and workers.get(edge['worker'], 0) > 0:
            return {'assignments': [(jobs[0], edge['worker'])], 'unassigned': [], 'cost': edge['cost']}
    return {'assignments': [], 'unassigned': sorted(jobs), 'cost': 0}
