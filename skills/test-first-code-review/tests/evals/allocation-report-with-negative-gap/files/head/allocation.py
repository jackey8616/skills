"""Maximum flow with exact scalar encoding of cost and lexical priorities."""
class AllocationError(ValueError):
    pass


def integer(value):
    return isinstance(value, int) and not isinstance(value, bool)


def allocate(jobs, workers, costs):
    if not isinstance(jobs, list) or not isinstance(workers, dict) or not isinstance(costs, list):
        raise AllocationError('invalid containers')
    if len(jobs) > 40 or len(workers) > 40 or len(costs) > 1600:
        raise AllocationError('collection too large')
    if any(not isinstance(job, str) for job in jobs) or len(set(jobs)) != len(jobs):
        raise AllocationError('unique string jobs required')
    if any(not isinstance(name, str) or not integer(capacity) or not 0 <= capacity <= 40
           for name, capacity in workers.items()):
        raise AllocationError('invalid worker')
    job_names, worker_names = sorted(jobs), sorted(workers)
    costs_by_pair = {}
    for entry in costs:
        if not isinstance(entry, dict) or not {'job', 'worker', 'cost'} <= entry.keys():
            raise AllocationError('invalid cost entry')
        job, worker, cost = entry['job'], entry['worker'], entry['cost']
        if not isinstance(job, str) or not isinstance(worker, str) or not integer(cost):
            raise AllocationError('invalid cost fields')
        if job not in job_names or worker not in workers or (job, worker) in costs_by_pair:
            raise AllocationError('unknown or duplicate pair')
        costs_by_pair[job, worker] = cost
    width = len(worker_names) + 1
    scale = width ** len(job_names)
    rank = {worker: i for i, worker in enumerate(worker_names)}
    weight = {job: width ** (len(job_names) - i - 1) for i, job in enumerate(job_names)}
    source, sink = 0, 1 + len(job_names) + len(worker_names)
    graph = [[] for _ in range(sink + 1)]
    job_node = {job: i + 1 for i, job in enumerate(job_names)}
    worker_node = {worker: i + 1 + len(job_names) for i, worker in enumerate(worker_names)}

    def edge(start, end, capacity, cost):
        forward = [end, capacity, cost, len(graph[end])]
        backward = [start, 0, -cost, len(graph[start])]
        graph[start].append(forward)
        graph[end].append(backward)
        return forward

    for job in job_names:
        edge(source, job_node[job], 1, 0)
    for worker in worker_names:
        edge(worker_node[worker], sink, workers[worker], 0)
    assignment_edges = {}
    for (job, worker), unit_cost in sorted(costs_by_pair.items()):
        encoded = unit_cost * scale + (rank[worker] - len(worker_names)) * weight[job]
        assignment_edges[job, worker] = edge(job_node[job], worker_node[worker], 1, encoded)
    while True:
        distance = [None] * len(graph)
        previous = [None] * len(graph)
        distance[source] = 0
        for _ in range(len(graph) - 1):
            changed = False
            for start, outgoing in enumerate(graph):
                if distance[start] is None:
                    continue
                for index, (end, capacity, cost, _) in enumerate(outgoing):
                    candidate = distance[start] + cost
                    if capacity and (distance[end] is None or candidate < distance[end]):
                        distance[end] = candidate
                        previous[end] = (start, index)
                        changed = True
            if not changed:
                break
        if distance[sink] is None:
            break
        node = sink
        while node != source:
            start, index = previous[node]
            forward = graph[start][index]
            forward[1] -= 1
            graph[node][forward[3]][1] += 1
            node = start
    assignments = sorted(pair for pair, residual in assignment_edges.items() if residual[1] == 0)
    assigned = {job for job, worker in assignments}
    unassigned = [job for job in job_names if job not in assigned]
    total = sum(costs_by_pair[pair] for pair in assignments)
    return {'assignments': assignments, 'unassigned': unassigned, 'cost': total}


def allocation_report(jobs, workers, costs):
    plan = allocate(jobs, workers, costs)
    used = {worker: 0 for worker in workers}
    for job, worker in plan['assignments']:
        used[worker] += 1
    utilization = [(worker, used[worker], workers[worker] - used[worker]) for worker in sorted(workers)]
    return {'plan': plan, 'assigned_count': len(plan['assignments']), 'total_cost': plan['cost'], 'utilization': utilization}
