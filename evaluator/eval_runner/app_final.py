"""Validate a root answer independently of execution-item representations.

Only root thread/turn RPCs, raw assistant messages, response boundaries and hook
records establish this capability. An async delivery or a child answer cannot.
"""
from .plugin_hooks import HookTrace


def root_answer(wire, root_id, process, cwd, stdout, hook_plan=None):
    if [r['message'] for r in wire if r.get('direction') == 'receive'] != stdout:
        raise ValueError('Raw stdout and recorded incoming wire messages disagree')
    if process.get('failure') or process.get('handlers_still_running') or not process.get('shutdown_requested'):
        raise ValueError('App-server execution failed or did not finish its handlers')
    pending, threads, turns, ends = {}, {}, {}, {}
    finals, boundaries, message_ids = [], [], set()
    hooks = HookTrace(hook_plan, root_id)
    for index, record in enumerate(wire):
        message = record['message']; method = message.get('method'); params = message.get('params', {})
        if record['direction'] == 'send':
            if method and 'id' in message:
                if message['id'] in pending:
                    raise ValueError('Repeated client request')
                pending[message['id']] = (method, params, index)
            continue
        if record['direction'] != 'receive':
            raise ValueError('Unknown wire direction')
        if 'id' in message and not method:
            if message['id'] not in pending:
                raise ValueError('Unmatched client response while validating root lifecycle')
            rpc, supplied, requested_at = pending.pop(message['id'])
            result = message['result']
            if rpc == 'thread/start':
                tid = result['thread']['id']
                if tid in threads:
                    raise ValueError('Duplicate thread identity')
                threads[tid] = (index, supplied, result)
            elif rpc == 'turn/start':
                key = (supplied['threadId'], result['turn']['id'])
                if key in turns:
                    raise ValueError('Duplicate turn identity')
                turns[key] = (requested_at, index)
            elif rpc == 'hooks/list':
                hooks.listed(supplied, result)
            continue
        if params.get('threadId') != root_id:
            continue
        if method in ('hook/started', 'hook/completed'):
            hooks.event(method, params, index)
        elif method in ('item/started', 'item/completed') and params['item']['type'] == 'hookPrompt':
            hooks.prompt_item(method, params, index)
        elif method == 'rawResponseItem/completed':
            item = params['item']
            if item['type'] == 'message':
                if item.get('role') == 'user':
                    for block in item.get('content', []):
                        if '<hook_prompt' in block.get('text', ''):
                            hooks.prompt(block['text'], root_id, params['turnId'], index, item['id'])
                elif item.get('role') == 'assistant':
                    if item['id'] in message_ids:
                        raise ValueError('Duplicate root assistant message')
                    message_ids.add(item['id'])
                    if item.get('phase') == 'final_answer' and item.get('delivery') != 'async':
                        if not item.get('content') or any(c.get('type') != 'output_text' for c in item['content']):
                            raise ValueError('Nontext or empty root final answer')
                        finals.append((index, params['turnId'], item))
        elif method == 'rawResponse/completed':
            if any(group == params['responseId'] for _, _, group in boundaries):
                raise ValueError('Duplicate root response boundary')
            boundaries.append((index, params['turnId'], params['responseId']))
        elif method == 'turn/completed':
            turn = params['turn']
            if turn['id'] in ends or turn['status'] != 'completed' or turn.get('error'):
                raise ValueError('Duplicate or failed root turn completion')
            ends[turn['id']] = index
        elif method == 'error' and params.get('willRetry') is not True:
            raise ValueError('Root execution error')
    if root_id not in threads:
        raise ValueError('Root thread creation response is missing')
    started, supplied, result = threads[root_id]
    if supplied.get('cwd') != str(cwd) or not result.get('model'):
        raise ValueError('Root thread project or model is missing')
    if hook_plan and (supplied.get('config', {}).get('features.hooks') is not True
                      or supplied.get('config', {}).get('bypass_hook_trust') is not True):
        raise ValueError('Selected root hook configuration is missing')
    root_turns = [(turn, positions) for (tid, turn), positions in turns.items() if tid == root_id]
    if len(root_turns) != 1:
        raise ValueError('No unique root task turn')
    turn, (turn_request, turn_start) = root_turns[0]
    if set(ends) != {turn} or not started < turn_request < turn_start < ends[turn]:
        raise ValueError('Root thread/turn request lifecycle is incomplete or out of order')
    if any(rpc == 'thread/start' or rpc == 'turn/start' and p.get('threadId') == root_id
           for rpc, p, _ in pending.values()):
        raise ValueError('Unfinished thread or root turn request')
    if not finals:
        raise ValueError('Final assistant message is missing')
    if any(t != turn or not turn_start < i < ends[turn] for i, t, _ in finals):
        raise ValueError('Root final answer has mismatched turn or order')
    if any(t != turn or not turn_start < i < ends[turn] for i, t, _ in boundaries):
        raise ValueError('Root response boundary has mismatched turn or order')
    if not any(finals[-1][0] < i < ends[turn] for i, _, _ in boundaries):
        raise ValueError('Root final answer lacks a subsequent response boundary')
    if not hooks.validate([i for i, _, _ in finals], turn, ends[turn]):
        raise ValueError('No unique root final answer')
    index, _, item = finals[-1]
    return ''.join(c['text'] for c in item['content']), {
        'wire_index': index, 'thread_id': root_id, 'turn_id': turn, 'message_id': item['id']}
