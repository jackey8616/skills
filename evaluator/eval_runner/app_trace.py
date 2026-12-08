"""Validate and project recorded app-server operations, never JavaScript text.

Dynamic tool requests/replies, thread/turn RPCs, model response boundaries and
native item start/completion pairs must agree before negative assertions score.
"""
import hashlib
import json
import shlex
from pathlib import Path
from .core import input_text
from .plugin_hooks import HookTrace
from .app_final import root_answer

# The tools a case's tool_used graders may count, as Claude Code names them.
CLAUDE_TOOLS = ('Bash', 'Skill', 'Agent', 'Write', 'Edit', 'NotebookEdit', 'Read', 'Glob', 'Grep')


def transform(wire, root_id, links, process, cwd, stdout, hook_plan=None):
    evidence = project(wire, root_id, links, process, cwd, stdout, hook_plan)
    # A broken operation cannot erase an independently validated answer. This
    # pass reads the original wire, never a trace with unsupported items removed.
    try:
        evidence['last_message'], evidence['final_provenance'] = root_answer(
            wire, root_id, process, cwd, stdout, hook_plan)
    except (ValueError, KeyError, TypeError, StopIteration) as exc:
        evidence['last_message'] = None
        evidence['complete'] = False
        evidence['final_unavailable'] = 'Root final answer unavailable: ' + (str(exc) or type(exc).__name__)
        evidence['limitations'].append(evidence['final_unavailable'])
    return evidence


def project(wire, root_id, links, process, cwd, stdout, hook_plan=None):
    evidence = {'trace': [], 'calls': [], 'last_message': None, 'complete': False,
                'trace_regex': False, 'ownership': False, 'grouping': False,
                'calls_complete': False, 'limitations': [], 'provenance': [], 'mcp_calls': [],
                # Complete app-server evidence holds every call the run made;
                # an unknown tool or item leaves it incomplete. Codex has no
                # Read, Glob, Grep or NotebookEdit, so their counts are what
                # was observed, zero; apply_patch is projected as Write/Edit.
                'supported_tools': list(CLAUDE_TOOLS),
                'trace_profile': 'codex-app-server-v1'}
    try:
        hooks = HookTrace(hook_plan, root_id)
        if [r['message'] for r in wire if r.get('direction') == 'receive'] != stdout:
            raise ValueError('Raw stdout and recorded incoming wire messages disagree')
        if process.get('failure') or process.get('handlers_still_running') or not process.get('shutdown_requested'):
            raise ValueError('App-server execution failed or did not finish its handlers')
        pending_rpc, tool_requests, tool_replies = {}, {}, {}
        request_positions, reply_positions = {}, {}
        threads, turns, completions, finals, final_positions, turn_ends = {}, {}, {}, {}, {}, {}
        turn_starts, turn_requests, response_positions, message_positions = {}, {}, [], []
        code, active, response_pending, operations, messages, questions = {}, {}, {}, {}, [], {}
        sleeps, retries = {}, []
        evidence['retries'] = retries
        seen_responses, received_ids = set(), set()
        for index, record in enumerate(wire):
            direction, message = record['direction'], record['message']
            if direction not in ('send', 'receive'):
                raise ValueError('Unknown wire direction')
            method, params = message.get('method'), message.get('params', {})
            if direction == 'send':
                if method and 'id' in message:
                    if message['id'] in pending_rpc:
                        raise ValueError('Repeated client request')
                    pending_rpc[message['id']] = (method, params, index)
                elif 'id' in message:
                    request = tool_requests.get(message['id'])
                    if not request or message['id'] in tool_replies or 'result' not in message:
                        raise ValueError('Unmatched dynamic tool response')
                    tool_replies[message['id']] = message['result']
                    reply_positions[message['id']] = index
                continue
            if 'error' in message:
                raise ValueError('App-server recorded a protocol error')
            if 'id' in message and not method:
                if message['id'] not in pending_rpc:
                    raise ValueError('Unmatched client response')
                rpc, supplied, requested_at = pending_rpc.pop(message['id'])
                result = message['result']
                if rpc == 'thread/start':
                    tid = result['thread']['id']
                    if tid in threads or supplied.get('cwd') != str(cwd) or not result.get('model'):
                        raise ValueError('Ambiguous thread identity, model, or project')
                    threads[tid] = {'request': supplied, 'response': result, 'event': index,
                                    'request_event': requested_at}
                elif rpc == 'turn/start':
                    key = (supplied['threadId'], result['turn']['id'])
                    if key in turns:
                        raise ValueError('Duplicate turn')
                    turns[key] = supplied
                    turn_starts[key] = index
                    turn_requests[key] = requested_at
                elif rpc == 'hooks/list':
                    hooks.listed(supplied, result)
                elif rpc not in ('initialize', 'skills/list'):
                    raise ValueError('Unsupported client method: ' + rpc)
                continue
            if 'id' in message:
                if method != 'item/tool/call' or message['id'] in received_ids:
                    raise ValueError('Unknown or duplicate server request')
                received_ids.add(message['id'])
                tool_requests[message['id']] = params
                request_positions[message['id']] = index
                continue
            tid = params.get('threadId')
            if method == 'rawResponseItem/completed':
                item = params['item']; kind = item['type']
                if kind in ('custom_tool_call', 'function_call'):
                    key = (tid, item['call_id'])
                    if key in code:
                        raise ValueError('Duplicate model tool call')
                    if not ((kind == 'custom_tool_call' and item['name'] == 'exec')
                            or (kind == 'function_call' and item['name'] in ('wait', 'request_user_input_async'))
                            or (kind == 'function_call' and item['name'] == 'sleep' and item.get('namespace') == 'clock')):
                        if item.get('namespace') == 'collaboration':
                            # The model's own multi-agent tools: their task text reaches the
                            # child encrypted, so no Agent call can be written for them.
                            raise ValueError('Native collaboration tool, not the supplied Agent: '
                                             'collaboration.' + item['name'] + ' sends its task encrypted')
                        raise ValueError('Untranslated native tool: ' + item.get('name', kind))
                    code[key] = {'event': index, 'operations': [], 'closed': False, 'input': item,
                                 'turn_id': params['turnId']}
                    if item['name'] == 'exec':
                        active.setdefault(tid, set()).add(key)
                    response_pending.setdefault(tid, []).append(key)
                elif kind in ('custom_tool_call_output', 'function_call_output'):
                    key = (tid, item['call_id'])
                    if key not in code or code[key]['closed'] or params['turnId'] != code[key]['turn_id']:
                        raise ValueError('Unmatched model tool result')
                    code[key]['closed'] = True
                    code[key].update(output=item['output'], end_event=index)
                    if code[key]['input']['name'] == 'exec':
                        active[tid].remove(key)
                elif kind == 'message':
                    message_positions.append((index, tid, params['turnId']))
                    if item.get('role') == 'assistant':
                        if any(c.get('type') != 'output_text' for c in item.get('content', [])):
                            raise ValueError('Nontext assistant output is not normalized')
                        text = ''.join(c['text'] for c in item['content'])
                        messages.append((index, tid, item['id'], text))
                        if item.get('phase') == 'final_answer':
                            finals.setdefault((tid, params['turnId']), []).append(text)
                            final_positions.setdefault((tid, params['turnId']), []).append(index)
                    elif item.get('role') == 'user':
                        for block in item.get('content', []):
                            if '<hook_prompt' in block.get('text', ''):
                                hooks.prompt(block['text'], tid, params['turnId'], index, item['id'])
                                messages.append((index, tid, item['id'], block['text'], 'user'))
                # configuration_update carries a model setting the turn changed, such
                # as its reasoning effort: no tool call, no text.
                elif kind not in ('additional_tools', 'reasoning', 'configuration_update'):
                    raise ValueError('Untranslated response item: ' + kind)
            elif method == 'rawResponse/completed':
                group = params['responseId']
                if (tid, group) in seen_responses:
                    raise ValueError('Duplicate model response boundary')
                seen_responses.add((tid, group))
                response_positions.append((index, tid, params.get('turnId')))
                for key in response_pending.pop(tid, []):
                    if params.get('turnId', code[key]['turn_id']) != code[key]['turn_id']:
                        raise ValueError('Model response group has mismatched turn ownership')
                    code[key]['group'] = group
                    code[key]['group_event'] = index
            elif method in ('item/started', 'item/completed'):
                item = params['item']; kind = item['type']
                if kind == 'sleep' or kind == 'agentMessage' and item.get('delivery') == 'async':
                    key = (tid, item['id'])
                    call = code.get(key)
                    expected = 'sleep' if kind == 'sleep' else 'request_user_input_async'
                    delivered = sleeps if kind == 'sleep' else questions
                    if not call or call['input']['name'] != expected:
                        raise ValueError('Native question or sleep item has no observed tool call')
                    if method == 'item/started':
                        if key in delivered:
                            raise ValueError('Duplicate native question or sleep start')
                        delivered[key] = {'start': item, 'event': index}
                    else:
                        if key not in delivered or 'end' in delivered[key]:
                            raise ValueError('Unmatched native question or sleep completion')
                        delivered[key]['end'] = item
                    continue
                if kind in ('userMessage', 'agentMessage', 'reasoning'):
                    continue
                if kind == 'hookPrompt':
                    hooks.prompt_item(method, params, index)
                    continue
                if kind not in ('commandExecution', 'dynamicToolCall', 'fileChange', 'mcpToolCall'):
                    raise ValueError('Untranslated execution item: ' + kind)
                key = (tid, item['id'])
                if method == 'item/started':
                    parents = active.get(tid, set())
                    if key in operations or len(parents) != 1:
                        raise ValueError('Execution has ambiguous model-call ownership')
                    parent = next(iter(parents))
                    if (params['turnId'] != code[parent]['turn_id']
                            or (tid, params['turnId']) not in turns):
                        raise ValueError('Execution thread/turn differs from its model call')
                    operations[key] = {'start': item, 'event': index, 'parent': parent,
                                       'turn_id': params['turnId']}
                    code[parent]['operations'].append(key)
                else:
                    if key not in operations or 'end' in operations[key]:
                        raise ValueError('Unmatched or duplicate operation completion')
                    if (params['turnId'] != operations[key]['turn_id']
                            or kind == 'mcpToolCall' and code[operations[key]['parent']]['closed']):
                        raise ValueError('Operation completion has mismatched turn or model-call order')
                    operations[key].update(end=item, end_event=index)
            elif method == 'turn/completed':
                key = (tid, params['turn']['id'])
                if key in completions or params['turn']['status'] != 'completed' or params['turn'].get('error'):
                    raise ValueError('Duplicate or failed turn completion')
                completions[key] = params['turn']
                turn_ends[key] = index
            elif method == 'error':
                # Codex reports a transient failure it is about to retry, such
                # as a 429 that drops the response stream, with willRetry true.
                # The retried response is the one the turn completes with; a
                # failed attempt's items never reach a response boundary, so
                # they still leave the evidence incomplete below. Any other
                # error ends the run.
                if params.get('willRetry') is not True:
                    raise ValueError('Execution error notification')
                retries.append({'wire_index': index, 'thread_id': tid, 'turn_id': params.get('turnId'),
                                'error': params.get('error')})
            elif method in ('hook/started', 'hook/completed'):
                hooks.event(method, params, index)
        if pending_rpc or set(turns) != set(completions) or not turns:
            raise ValueError('Unfinished request or turn')
        if root_id not in threads or {k[0] for k in turns} != set(threads):
            raise ValueError('Missing root or unexecuted thread')
        if hook_plan:
            for tid, thread in threads.items():
                config = thread['request']['config']
                if (config.get('features.hooks') is not (tid == root_id)
                        or config.get('bypass_hook_trust') is not (tid == root_id)):
                    raise ValueError('Selected hook configuration is not isolated to the root')
        if any(len([k for k in turns if k[0] == tid]) != 1 for tid in threads):
            raise ValueError('Expected one task turn per fresh thread')
        for key in turns:
            if not (threads[key[0]]['event'] < turn_requests[key] < turn_starts[key] < turn_ends[key]):
                raise ValueError('Thread creation and task turn lifecycle order disagree')
        for index, tid, turn in message_positions + response_positions:
            # Some older selected captures omit a response boundary's turnId;
            # the one-task-turn invariant above uniquely supplies it.
            key = (tid, turn) if turn is not None else next(k for k in turns if k[0] == tid)
            if key not in turns or not turn_starts[key] < index < turn_ends[key]:
                raise ValueError('Message or response boundary has mismatched thread/turn order')
        if any(not any(t == tid for t, _ in seen_responses) for tid in threads):
            raise ValueError('A completed thread has no recorded model response count')
        if any(not c['closed'] or not c.get('group') for c in code.values()):
            raise ValueError('Model code call lacks complete observed operations or response group')
        for (tid, _), call in code.items():
            key = (tid, call['turn_id'])
            if (key not in turns or not turn_starts[key] < call['event'] < call['end_event'] < turn_ends[key]
                    or not call['event'] < call['group_event'] < turn_ends[key]):
                raise ValueError('Model call/result and response group have mismatched thread/turn order')
        # A question call Codex refused before delivery, such as one whose
        # arguments it couldn't parse, showed the user nothing: its output
        # says so, and it projects to no message.
        question_calls = {k for k, c in code.items() if c['input']['name'] == 'request_user_input_async'
                          and not (k not in questions and isinstance(c.get('output'), str)
                                   and c['output'].startswith('failed to parse function arguments'))}
        if set(questions) != question_calls:
            raise ValueError('Asynchronous question calls and delivered messages disagree')
        for key, delivery in questions.items():
            call = code[key]; start = delivery['start']; end = delivery.get('end', {})
            arguments = json.loads(call['input']['arguments'])
            if (not isinstance(arguments, dict)
                    or any(start.get(k) != end.get(k) for k in ('text', 'questions', 'phase', 'delivery'))
                    or start.get('phase') != 'final_answer' or not isinstance(start.get('text'), str)
                    or not start['text'] or not isinstance(arguments.get('questions'), list)
                    or not arguments['questions'] or not all(isinstance(q, dict) for q in arguments['questions'])
                    # Codex delivers a question the model gave no options with
                    # "options": null; it is the same question.
                    or start.get('questions') != [{'options': None, **q} for q in arguments['questions']]
                    or json.loads(call['output']) != {'accepted': True}):
                raise ValueError('Asynchronous question arguments, delivery or result disagree')
            # Preserve the actual user-visible message as well as the native
            # tool call. Acceptance is delivery, never an invented user answer.
            messages.append((delivery['event'], key[0], key[1], start['text']))
        if set(sleeps) != {k for k, c in code.items() if c['input']['name'] == 'sleep'}:
            raise ValueError('Native sleep calls and lifecycle items disagree')
        for key, delivery in sleeps.items():
            start, end = delivery['start'], delivery.get('end', {})
            if (type(start.get('durationMs')) is not int or start['durationMs'] <= 0
                    or end.get('durationMs') != start['durationMs']
                    or json.loads(code[key]['input']['arguments']) != {'duration_ms': start['durationMs']}
                    or type(start.get('startedAtMs')) is not int
                    or end.get('startedAtMs') != start['startedAtMs']
                    or type(end.get('completedAtMs')) is not int or end['completedAtMs'] < start['startedAtMs']):
                raise ValueError('Native sleep arguments or lifecycle disagree')
        if any('end' not in op for op in operations.values()) or set(tool_requests) != set(tool_replies):
            raise ValueError('Unfinished operation or dynamic tool')
        for (tid, _), op in operations.items():
            parent = code[op['parent']]
            if not (turn_starts[(tid, op['turn_id'])] < parent['event'] < op['event']
                    < op['end_event'] < turn_ends[(tid, op['turn_id'])]):
                raise ValueError('Operation/model-call/response-group order is incomplete or contradictory')
            if op['start']['type'] == 'mcpToolCall' and not (
                    op['end_event'] < parent['end_event'] < turn_ends[(tid, op['turn_id'])]
                    and parent['event'] < parent['group_event'] < parent['end_event']):
                raise ValueError('MCP model-call/response-group order is incomplete or contradictory')
        by_call = {}
        for request_id, request in tool_requests.items():
            key = (request['threadId'], request['callId'])
            if key in by_call:
                raise ValueError('Duplicate dynamic call identity')
            op = operations.get(key)
            if (not op or request['turnId'] != op['turn_id']
                    or not op['event'] < request_positions[request_id] < reply_positions[request_id] < op['end_event']):
                raise ValueError('Dynamic request/reply ownership or lifecycle order disagrees')
            by_call[key] = (request, tool_replies[request_id])
        if set(by_call) != {k for k, op in operations.items() if op['start']['type'] == 'dynamicToolCall'}:
            raise ValueError('Dynamic requests and execution items disagree')
        owners = {}
        for link in links:
            parent, child, call_id = link['parent'], link['child'], link['call_id']
            if child == root_id or child in owners or parent not in threads or child not in threads:
                raise ValueError('Orphan, repeated, or cyclic child')
            request, reply = by_call[(parent, call_id)]
            child_key = next(k for k in turns if k[0] == child)
            supplied = turns[child_key]['input']
            request_id = next(i for i, req in tool_requests.items()
                              if req['threadId'] == parent and req['callId'] == call_id)
            if not (request_positions[request_id] < threads[child]['request_event']
                    < threads[child]['event'] < turn_starts[child_key]
                    < turn_ends[child_key] < reply_positions[request_id]):
                raise ValueError('Child thread/turn and parent Agent return lifecycle order disagree')
            if (request['tool'] != 'Agent' or not reply['success'] or request['arguments'].get('prompt') != link['prompt']
                    or len(supplied) != 1 or supplied[0].get('type') != 'text' or supplied[0].get('text') != link['prompt']
                    or len(finals.get(child_key, [])) != 1
                    or reply['contentItems'] != [{'type': 'inputText', 'text': finals[child_key][0]}]):
                raise ValueError('Delegation input, child task, or returned final answer disagrees')
            owners[child] = (parent, call_id)
        if set(owners) != set(threads) - {root_id}:
            raise ValueError('A fresh thread has no observed Agent owner')
        successful_agents = {k for k, (req, reply) in by_call.items() if req['tool'] == 'Agent' and reply['success']}
        if successful_agents != set(owners.values()):
            raise ValueError('Successful Agent call has no matching completed child')
        for tid in threads:
            seen, ancestor = set(), tid
            while ancestor != root_id:
                if ancestor in seen:
                    raise ValueError('Cycle in child ownership')
                seen.add(ancestor); ancestor = owners[ancestor][0]
        rows = []
        for message in messages:
            index, tid, message_id, text = message[:4]
            role = message[4] if len(message) == 5 else 'assistant'
            rows.append((index, tid, {'type': role, 'message': {'id': message_id,
                'content': [{'type': 'text', 'text': text}]}}))
        for (tid, call_id), call in code.items():
            # A rejected/empty code invocation and the async wait transport are
            # observable too. Keep their actual input/result under native names;
            # do not invent shell calls from commands embedded in JavaScript.
            native = call['input']
            arguments = {'code': native['input']} if native['name'] == 'exec' else json.loads(native['arguments'])
            group = hashlib.sha256((tid + '\0' + call['group']).encode()).hexdigest()
            rows.append((call['event'], tid, {'type': 'assistant', 'message': {'id': 'msg_' + group,
                'content': [{'type': 'tool_use', 'id': call_id,
                    'name': 'Codex:' + (native['namespace'] + '.' if native.get('namespace') else '') + native['name'],
                    'input': arguments}]}}))
            rows.append((call['end_event'], tid, {'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': call_id, 'content': call['output']}]}}))
        for (tid, call_id), op in operations.items():
            start, end = op['start'], op['end']
            if start['type'] != end['type']:
                raise ValueError('Operation type changed')
            representations = None
            if start['type'] == 'commandExecution':
                argv = shlex.split(start['command'])
                if (len(argv) != 3 or argv[1] not in ('-c', '-lc') or end['command'] != start['command']
                        or not isinstance(start['cwd'], str) or not Path(start['cwd']).is_absolute()
                        or end['cwd'] != start['cwd']
                        or end['status'] not in ('completed', 'failed') or type(end.get('exitCode')) is not int):
                    raise ValueError('Shell command or completion is not equivalent')
                name, arguments, output = 'Bash', {'command': argv[2]}, end['aggregatedOutput']
                if start['cwd'] != str(cwd):
                    arguments['cwd'] = start['cwd']
            elif start['type'] == 'mcpToolCall':
                if (any(start.get(k) != end.get(k) for k in ('server', 'tool'))
                        # Python equality conflates JSON true/false with 1/0,
                        # including inside containers. Compare JSON types too.
                        or json.dumps(start.get('arguments'), sort_keys=True) !=
                           json.dumps(end.get('arguments'), sort_keys=True)
                        or not all(isinstance(start.get(k), str) and start[k] for k in ('server', 'tool'))
                        or 'arguments' not in start or 'arguments' not in end
                        or start.get('status') != 'inProgress'
                        or end.get('status') not in ('completed', 'failed')
                        or 'result' not in end or 'error' not in end
                        or (end['status'] == 'completed' and
                            (end['error'] is not None or end['result'] is None))):
                    raise ValueError('MCP identity, arguments, or outcome disagrees or is incomplete')
                # This is native evidence, not a Claude-equivalent invocation.
                # Keep both outcome channels intact: failed + null error can
                # carry an API rejection in result.content.
                evidence['mcp_calls'].append({
                    'server': start['server'], 'tool': start['tool'], 'arguments': start['arguments'],
                    'status': end['status'], 'result': end['result'], 'error': end['error'],
                    'thread_id': tid, 'turn_id': op['turn_id'], 'call_id': call_id,
                    'model_call_id': op['parent'][1], 'response_id': code[op['parent']]['group'],
                    'response_wire_index': code[op['parent']]['group_event'],
                    'parent_tool_use_id': owners[tid][1] if tid in owners else None,
                    'start_wire_index': op['event'], 'end_wire_index': op['end_event'],
                    'model_wire_index': code[op['parent']]['event']})
                name = 'Codex:MCP:' + json.dumps([start['server'], start['tool']], separators=(',', ':'))
                arguments = start['arguments']
                output = {k: end[k] for k in ('status', 'result', 'error')}
            elif start['type'] == 'fileChange':
                if start['changes'] != end['changes'] or end['status'] not in ('completed', 'failed', 'declined'):
                    raise ValueError('File changes or completion disagree')
                representations = []
                for ordinal, change in enumerate(start['changes']):
                    if change['kind']['type'] not in ('add', 'update', 'delete') or change['kind'].get('move_path'):
                        raise ValueError('Unsupported file mutation kind')
                    name = 'Write' if change['kind']['type'] == 'add' else 'Edit'
                    if name == 'Write':
                        # The native add event's diff is the complete new file
                        # content (not a unified diff or '+'-prefixed lines).
                        arguments = {'file_path': change['path'], 'content': change['diff']}
                    else:
                        arguments = {'file_path': change['path'], 'diff': change['diff'], 'operation': change['kind']['type']}
                    representations.append((call_id + ':' + str(ordinal), name, arguments, {'status': end['status']}))
                if not representations:
                    raise ValueError('File mutation has no observed changes')
            else:
                request, reply = by_call[(tid, call_id)]
                if any(start.get(k) != end.get(k) or start.get(k) != request.get(k) for k in ('tool', 'arguments', 'namespace')):
                    raise ValueError('Dynamic tool arguments disagree')
                if end['contentItems'] != reply['contentItems'] or end['success'] != reply['success'] or end['status'] not in ('completed', 'failed'):
                    raise ValueError('Dynamic tool result disagrees')
                name, arguments = request['tool'], request['arguments']
                if name not in ('Skill', 'Agent') or any(c.get('type') != 'inputText' for c in reply['contentItems']):
                    raise ValueError('Unsupported dynamic tool or nontext result')
                output = [{'type': 'text', 'text': c['text']} for c in reply['contentItems']]
            group = hashlib.sha256((tid + '\0' + code[op['parent']]['group']).encode()).hexdigest()
            for represented_id, name, arguments, output in representations or [(call_id, name, arguments, output)]:
                rows.append((op['event'], tid, {'type': 'assistant', 'message': {'id': 'msg_' + group,
                    'content': [{'type': 'tool_use', 'id': represented_id, 'name': name, 'input': arguments}]}}))
                rows.append((op['end_event'], tid, {'type': 'user', 'message': {'content': [
                    {'type': 'tool_result', 'tool_use_id': represented_id, 'content': output}]}}))
                evidence['calls'].append({'name': name, 'input': arguments,
                    'inputText': input_text(arguments), 'call_id': represented_id,
                    'session_id': tid, 'original_tool': start['type'], 'native_call_id': call_id})
        evidence['trace'] = [{'type': 'system', 'cwd': str(cwd)}]
        for index, tid, row in sorted(rows, key=lambda r: r[0]):
            evidence['provenance'].append({'trace_index': len(evidence['trace']), 'wire_index': index, 'thread_id': tid})
            evidence['trace'].append({**row, 'parent_tool_use_id': owners[tid][1] if tid in owners else None})
        root_key = next(k for k in turns if k[0] == root_id)
        if hook_plan and not hooks.validate(final_positions.get(root_key, []), root_key[1], turn_ends[root_key]):
            raise ValueError('No unique root final answer')
        evidence['hooks'] = hooks.completed
        evidence.update(complete=True, trace_regex=True, ownership=True, grouping=True, calls_complete=True,
                        model_calls=len(seen_responses),
                        root_model_calls=sum(tid == root_id for tid, _ in seen_responses),
                        model_calls_by_thread={tid: sum(t == tid for t, _ in seen_responses) for tid in threads},
                        models={tid: t['response']['model'] for tid, t in threads.items()})
        if evidence['mcp_calls']:
            evidence['trace_regex'] = False
            evidence['trace_unavailable'] = 'MCP server/tool outcome has no proven Claude trace representation'
    except (ValueError, KeyError, TypeError, StopIteration) as exc:
        evidence['limitations'].append(str(exc) or type(exc).__name__)
    return evidence
