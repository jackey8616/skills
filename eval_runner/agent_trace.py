"""Observed Codex delegation graph and conservative Claude-shaped projection.

Session metadata, spawn activity, and delivered replies must agree. Encrypted
delegation text stays unavailable: neither skill files nor child behaviour can
substitute for the actual prompt. Raw provenance is separate from grader text.
"""
import datetime
import hashlib
import json
import shlex

from .core import input_text
from .rollout import shell_arguments


def milliseconds(event):
    stamp = datetime.datetime.fromisoformat(event['timestamp'].replace('Z', '+00:00'))
    if stamp.tzinfo is None:
        raise ValueError('Trace timestamp has no timezone')
    return stamp.timestamp() * 1000


def text_content(content):
    if any(c.get('type') not in ('text', 'input_text', 'output_text') for c in content):
        return None
    return ''.join(c.get('text', '') for c in content)


def envelope(payload, kind, sender, recipient):
    text = text_content(payload.get('content', []))
    prefix = f'Message Type: {kind}\nTask name: {recipient}\nSender: {sender}\nPayload:\n'
    return text[len(prefix):] if text is not None and text.startswith(prefix) else None


def transform(events, rollouts, cwd):
    result = {'trace': [], 'calls': [], 'last_message': None, 'complete': False,
              'trace_regex': False, 'ownership': False, 'grouping': False,
              'calls_complete': False, 'supported_tools': ['Bash', 'Agent'],
              'unsupported_trace_tools': ['Skill'],
              'limitations': [], 'graph': {'nodes': [], 'edges': [], 'complete': False},
              'provenance': [], 'trace_profile': 'codex-agent-observed-v1'}
    issues, call_issues, group_issues = [], [], []
    try:
        roots = [e['thread_id'] for e in events if e.get('type') == 'thread.started']
        if len(roots) != 1 or not any(e.get('type') == 'turn.completed' for e in events):
            raise ValueError('Missing or ambiguous root thread/completion')
        if any(e.get('type') in ('error', 'turn.failed') or e.get('item', {}).get('type') == 'error' for e in events):
            raise ValueError('Exec stdout contains an execution error')
        root_id = roots[0]
        sessions = {}
        for file_index, raw in enumerate(rollouts):
            metas = [e['payload'] for e in raw if e.get('type') == 'session_meta']
            if len(metas) != 1 or metas[0]['id'] in sessions:
                raise ValueError('Missing or duplicate session identity')
            meta = metas[0]
            if meta.get('cli_version') != '0.166.0':
                raise ValueError('Unsupported rollout CLI version')
            finishes = [e['payload'] for e in raw if e.get('type') == 'event_msg' and e.get('payload', {}).get('type') == 'task_complete']
            if len(finishes) != 1 or not isinstance(finishes[0].get('last_agent_message'), str):
                raise ValueError('Each session requires one complete, observed final answer')
            answers = [text_content(e['payload'].get('content', [])) for e in raw
                       if e.get('type') == 'response_item' and e['payload'].get('type') == 'message'
                       and e['payload'].get('role') == 'assistant']
            if not answers or answers[-1] != finishes[0]['last_agent_message']:
                raise ValueError('Session final message disagrees with task completion')
            sessions[meta['id']] = {'meta': meta, 'raw': raw, 'file_index': file_index,
                                    'final': finishes[0]['last_agent_message'], 'calls': {}, 'groups': {}, 'items': []}
        if root_id not in sessions:
            raise ValueError('Root rollout is missing')
        if sessions[root_id]['meta'].get('source') != 'exec':
            raise ValueError('Root session is not a native exec session')
        paths, global_calls = {}, set()
        for sid, session in sessions.items():
            meta = session['meta']
            if meta.get('cwd') != str(cwd):
                raise ValueError('Session cwd differs from the recorded run project')
            path = meta.get('agent_path') or ('/root' if sid == root_id else None)
            if not path or path in paths:
                raise ValueError('Missing or ambiguous agent path')
            paths[path] = sid
            session['agent_path'] = path
            pending, previous = [], float('-inf')
            for index, event in enumerate(session['raw']):
                stamp = milliseconds(event)
                if stamp < previous:
                    raise ValueError('Session event timestamps go backwards')
                previous = stamp
                p = event.get('payload', {})
                kind = p.get('type')
                if event['type'] == 'response_item' and kind in ('function_call', 'custom_tool_call'):
                    call_id = p['call_id']
                    if call_id in global_calls:
                        raise ValueError('Duplicate native call ID')
                    global_calls.add(call_id)
                    session['calls'][call_id] = {'payload': p, 'event': index, 'time': stamp}
                    pending.append(call_id)
                elif event['type'] == 'token_usage_record':
                    response = p.get('response_id')
                    if pending and not response:
                        group_issues.append(f'{sid}: missing model response ID')
                    for call_id in pending:
                        session['groups'][call_id] = response
                    pending = []
                elif event['type'] == 'response_item' and kind in ('function_call_output', 'custom_tool_call_output'):
                    call = session['calls'].get(p['call_id'])
                    if call is None or 'output' in call:
                        raise ValueError('Unmatched or duplicate native tool output')
                    call['output'] = p
                    call['output_event'] = index
                    call['output_time'] = stamp
                elif event['type'] == 'event_msg' and kind == 'item_completed':
                    session['items'].append((index, p['item']))
            if pending or any('output' not in c for c in session['calls'].values()):
                raise ValueError('Unfinished model response or native tool call')
        edges, spawn_for_child = [], {}
        for sid, session in sessions.items():
            for call_id, call in session['calls'].items():
                if call['payload']['name'] != 'spawn_agent':
                    continue
                args = json.loads(call['payload']['arguments'])
                started = [(i, item) for i, item in session['items'] if item['type'] == 'SubAgentActivity'
                           and item.get('kind') == 'started' and item.get('id') == call_id]
                if len(started) != 1:
                    raise ValueError('Spawn lacks one observed child start')
                activity_index, activity = started[0]
                child_id = activity['agent_thread_id']
                if child_id not in sessions or child_id in spawn_for_child or child_id == root_id:
                    raise ValueError('Missing, repeated, or cyclic child session')
                child = sessions[child_id]
                source = child['meta'].get('source')
                if not isinstance(source, dict):
                    raise ValueError('Child has no subagent source metadata')
                source = source.get('subagent', {}).get('thread_spawn', {})
                receipt = json.loads(call['output']['output'])
                if (source.get('parent_thread_id') != sid
                        or activity['agent_path'] != child['agent_path']
                        or receipt.get('task_name') != child['agent_path']):
                    raise ValueError('Spawn activity, receipt and child parent metadata disagree')
                inbound = [e['payload'] for e in child['raw'] if e.get('type') == 'response_item'
                           and e['payload'].get('type') == 'agent_message'
                           and e['payload'].get('author') == session['agent_path']
                           and e['payload'].get('recipient') == child['agent_path']]
                tasks = [p for p in inbound if any(c.get('text', '').startswith('Message Type: NEW_TASK\n') for c in p['content'])]
                if len(tasks) != 1:
                    raise ValueError('Missing or ambiguous delivered child task')
                task = tasks[0]
                plain = envelope(task, 'NEW_TASK', session['agent_path'], child['agent_path'])
                encrypted = [c.get('encrypted_content') for c in task['content'] if c.get('type') == 'encrypted_content']
                if plain is not None:
                    if plain != args.get('message'):
                        raise ValueError('Spawn prompt and delivered task disagree')
                elif len(encrypted) != 1 or encrypted[0] != args.get('message'):
                    raise ValueError('Encrypted task cannot be tied to its actual spawn input')
                if plain is None:
                    issues.append(f'{child_id}: delegation prompt is encrypted; plaintext judgments are unavailable')
                delivered = [(i, e) for i, e in enumerate(session['raw']) if e.get('type') == 'response_item'
                             and e['payload'].get('type') == 'agent_message'
                             and e['payload'].get('author') == child['agent_path']
                             and e['payload'].get('recipient') == session['agent_path']
                             and envelope(e['payload'], 'FINAL_ANSWER', child['agent_path'], session['agent_path']) is not None]
                if len(delivered) != 1 or envelope(delivered[0][1]['payload'], 'FINAL_ANSWER', child['agent_path'], session['agent_path']) != child['final']:
                    raise ValueError('Child final answer was not delivered intact to its parent')
                if not any(item['type'] == 'SubAgentActivity' and item.get('kind') == 'completed'
                           and item.get('agent_thread_id') == child_id for _, item in session['items']):
                    raise ValueError('Missing child completion activity')
                if milliseconds(child['raw'][0]) < call['time'] or milliseconds(delivered[0][1]) < milliseconds(child['raw'][-1]):
                    raise ValueError('Delegation timestamps contradict the parent/child causal order')
                edge = {'parent': sid, 'child': child_id, 'spawn_call_id': call_id,
                        'spawn_event': call['event'], 'start_event': activity_index,
                        'delivery_event': delivered[0][0], 'prompt_available': plain is not None,
                        'fork_turns': args.get('fork_turns')}
                edges.append(edge)
                spawn_for_child[child_id] = edge
                call['agent_prompt'] = plain
                call['child_id'] = child_id
                call['delivery'] = delivered[0]
        if set(spawn_for_child) != set(sessions) - {root_id}:
            raise ValueError('Orphan rollout: no observed spawn links it to the root')
        for sid, session in sessions.items():
            for _, item in session['items']:
                if item['type'] == 'SubAgentActivity':
                    if item.get('kind') == 'interacted':
                        target = item.get('agent_thread_id')
                        call = session['calls'].get(item.get('id'))
                        if (target not in sessions or item.get('agent_path') != sessions[target]['agent_path']
                                or not call or call['payload']['name'] != 'send_message'
                                or json.loads(call['payload']['arguments']).get('target') != item['agent_path']):
                            raise ValueError('Interaction activity disagrees with its observed message call or target session')
                        issues.append(f'{sid}: cross-agent interaction is not normalized')
                        continue
                    edge = spawn_for_child.get(item.get('agent_thread_id'))
                    if not edge or edge['parent'] != sid or (item.get('kind') == 'started' and item.get('id') != edge['spawn_call_id']):
                        raise ValueError('Subagent activity has no matching observed spawn/rollout')
            for event in session['raw']:
                p = event.get('payload', {})
                if event['type'] == 'response_item' and p.get('type') == 'agent_message':
                    if p.get('author') not in paths or p.get('recipient') != session['agent_path']:
                        raise ValueError('Inter-agent message has an unknown sender or recipient')
                    if not any(c.get('text', '').startswith(('Message Type: NEW_TASK\n', 'Message Type: FINAL_ANSWER\n')) for c in p['content']):
                        issues.append(f'{sid}: additional inter-agent message is not normalized')
        stdout_commands = [e['item'] for e in events if e.get('type') == 'item.completed' and e['item'].get('type') == 'command_execution']
        root_commands = [item for _, item in sessions[root_id]['items'] if item['type'] == 'CommandExecution']
        if len(stdout_commands) != len(root_commands) or any(
                shlex.split(a['command']) != b['command']
                or a.get('aggregated_output', '') != b.get('aggregated_output', '')
                or a.get('exit_code') != b.get('exit_code') for a, b in zip(stdout_commands, root_commands)):
            raise ValueError('Root exec stdout and rollout shell evidence disagree')
        for sid in sessions:
            visited, ancestor = set(), sid
            while ancestor != root_id:
                if ancestor in visited:
                    raise ValueError('Cycle in delegation graph')
                visited.add(ancestor)
                ancestor = spawn_for_child[ancestor]['parent']
        result['graph'] = {'root': root_id, 'complete': True, 'edges': edges,
                           'nodes': [{'session_id': sid, 'agent_path': s['agent_path'],
                                      'rollout_index': s['file_index'],
                                      'model_calls': sum(e['type'] == 'token_usage_record' for e in s['raw'])}
                                     for sid, s in sessions.items()]}
        rows = []

        def append(sid, event_index, stamp, record):
            owner = spawn_for_child[sid]['spawn_call_id'] if sid in spawn_for_child else None
            rows.append((stamp, sid, event_index, {**record, 'parent_tool_use_id': owner},
                         {'session_id': sid, 'rollout_index': sessions[sid]['file_index'], 'event_index': event_index}))

        for sid, session in sessions.items():
            for index, event in enumerate(session['raw']):
                p = event.get('payload', {})
                if event['type'] == 'response_item' and p.get('type') == 'message' and p.get('role') == 'assistant':
                    text = text_content(p.get('content', []))
                    if text is None:
                        issues.append(f'{sid}: unavailable assistant message content')
                    else:
                        append(sid, index, milliseconds(event), {'type': 'assistant', 'message': {'id': p['id'], 'content': [{'type': 'text', 'text': text}]}})
            accounted = set()
            for call_id, call in session['calls'].items():
                p = call['payload']; native = p['name']
                group = session['groups'].get(call_id)
                if not group:
                    group_issues.append(f'{sid}/{call_id}: missing response group')
                message_id = 'msg_' + hashlib.sha256((sid + '\0' + (group or call_id)).encode()).hexdigest()
                start, end, index = call['time'], call['output_time'], call['event']
                args, output, name = {}, None, native
                if native == 'exec':
                    commands = [(i, item) for i, item in session['items'] if call['event'] < i < call['output_event'] and item['type'] == 'CommandExecution']
                    try:
                        args = shell_arguments(p['input'])
                        if len(commands) != 1:
                            raise ValueError('Expected one synchronous shell execution')
                        command_index, item = commands[0]
                        argv = item['command']
                        if (len(argv) != 3 or argv[1] not in ('-c', '-lc') or argv[2] != args['cmd']
                                or item.get('cwd') != 'file://' + str(cwd)
                                or item.get('status') not in ('completed', 'failed')
                                or not isinstance(item.get('exit_code'), int)):
                            raise ValueError('Shell argv, cwd or completion is not equivalent')
                        accounted.add(command_index)
                        args, output, name = {'command': args['cmd']}, item.get('aggregated_output', ''), 'Bash'
                    except (KeyError, TypeError, ValueError) as exc:
                        call_issues.append(f'{sid}/{call_id}: untranslated code invocation ({exc})')
                        continue
                elif native == 'spawn_agent':
                    args, name = {'prompt': call['agent_prompt']}, 'Agent'
                    delivery_index, delivery = call['delivery']
                    end, output = milliseconds(delivery), [{'type': 'text', 'text': sessions[call['child_id']]['final']}]
                elif native in ('wait_agent', 'send_message', 'list_agents', 'sleep', 'send_message_to_user_async'):
                    args = json.loads(p['arguments'])
                    name, output = 'Codex:' + native, call['output']['output']
                    if native in ('send_message', 'send_message_to_user_async'):
                        issues.append(f'{sid}/{call_id}: cross-agent/user message semantics are not normalized')
                else:
                    call_issues.append(f'{sid}/{call_id}: unsupported native tool {native}')
                    continue
                append(sid, index, start, {'type': 'assistant', 'message': {'id': message_id, 'content': [
                    {'type': 'tool_use', 'id': call_id, 'name': name, 'input': args}]}})
                append(sid, call['delivery'][0] if native == 'spawn_agent' else call['output_event'], end,
                       {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': call_id, 'content': output}]}})
                result['calls'].append({'name': name, 'input': args, 'inputText': input_text(args),
                                        'input_available': native != 'spawn_agent' or call['agent_prompt'] is not None,
                                        'original_tool': native, 'session_id': sid, 'call_id': call_id})
            for index, item in session['items']:
                if item['type'] == 'CommandExecution' and index not in accounted:
                    call_issues.append(f'{sid}/{index}: shell execution is not accounted for')
                elif item['type'] not in ('CommandExecution', 'SubAgentActivity', 'CollabAgentToolCall', 'UserMessage', 'AgentMessage', 'Reasoning'):
                    call_issues.append(f'{sid}/{index}: unsupported event item {item["type"]}')
        rows.sort(key=lambda r: (r[0], r[1], r[2]))
        # Cross-session ties have no proven total order. Preserve the graph, but
        # do not let arbitrary sort tie-breaking decide a trace judgment.
        if any(a[0] == b[0] and a[1] != b[1] for a, b in zip(rows, rows[1:])):
            group_issues.append('Cross-session timestamp tie has no observed total order')
        result['trace'] = [{'type': 'system', 'cwd': str(cwd)}] + [r[3] for r in rows]
        result['provenance'] = [{'trace_index': i + 1, **r[4]} for i, r in enumerate(rows)]
        result['last_message'] = sessions[root_id]['final']
        finals = [e['item']['text'] for e in events if e.get('type') == 'item.completed' and e['item'].get('type') == 'agent_message']
        if not finals or finals[-1] != result['last_message']:
            raise ValueError('Root final answer disagrees with exec stdout')
        result['ownership'] = True
        result['grouping'] = not group_issues
        result['calls_complete'] = not call_issues
        result['limitations'] = list(dict.fromkeys(issues + call_issues + group_issues))
        result['complete'] = not result['limitations']
        result['trace_regex'] = result['complete']
    except (KeyError, TypeError, ValueError, IndexError, AttributeError) as exc:
        result['limitations'].append(str(exc))
        result['complete'] = result['calls_complete'] = result['trace_regex'] = False
        result['graph']['complete'] = False
    return result
