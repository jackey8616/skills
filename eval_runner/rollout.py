"""Validate synchronous shell-only rollouts before exposing Claude trace syntax.

The compact exec stream omits rejected tools and model response grouping. This
path requires both streams, a recorded response ID, and one observed shell call
per code invocation. Opaque JavaScript, asynchronous work and other tools remain
unsupported. No command is inferred from prose or evaluated as JavaScript.
"""
import hashlib
import json
import re
import shlex

from .core import input_text


def string_literal(token):
    """Decode only literal JS strings; never evaluate code or interpolation."""
    if token[0] == '"':
        return json.loads(token)
    body = token[1:-1].replace('\r\n', '\n').replace('\r', '\n')
    if token[0] == '`' and '${' in body:
        raise ValueError('Interpolated template arguments are unsupported')
    if token[0] == "'" and '\n' in body:
        raise ValueError('Multiline single-quoted string')
    result, i = [], 0
    escapes = {'n': '\n', 'r': '\r', 't': '\t', 'b': '\b', 'f': '\f',
               'v': '\v', '\\': '\\', "'": "'", '"': '"', '`': '`', '/': '/', '\n': ''}
    while i < len(body):
        char = body[i]
        i += 1
        if char == '\\':
            if i == len(body) or body[i] not in escapes:
                raise ValueError('Unsupported JavaScript string escape')
            char = escapes[body[i]]
            i += 1
        result.append(char)
    return ''.join(result)


def shell_arguments(code):
    match = re.fullmatch(r'\s*text\(\s*await tools\.exec_command\((\{[\s\S]*\})\)\s*\)\s*;?\s*', code)
    if not match:
        match = re.fullmatch(r'\s*text\(\(await tools\.exec_command\((\{[\s\S]*\})\)\)\.output\)\s*;?\s*', code)
    if not match:
        assigned = re.fullmatch(r'\s*(?:const|let) ([A-Za-z_]\w*)\s*=\s*await tools\.exec_command\((\{[\s\S]*\})\);\s*text\(\1(?:\.output)?\)\s*;?\s*', code)
        if assigned:
            return shell_arguments('text(await tools.exec_command(' + assigned[2] + '))')
    if not match:
        raise ValueError('Code invocation is not a single synchronous shell call')
    # Convert only literal strings and object keys. JSON then rejects expressions,
    # spreads, additional calls and executable values.
    tokens = r'"(?:\\[\s\S]|[^"\\])*"|\'(?:\\[\s\S]|[^\'\\])*\'|`(?:\\[\s\S]|[^`\\])*`|([A-Za-z_]\w*)\s*:'
    literal = re.sub(tokens, lambda m: json.dumps(m[1]) + ':' if m[1]
                     else json.dumps(string_literal(m[0])), match[1])
    args = json.loads(literal)
    if not isinstance(args.get('cmd'), str) or args.get('tty') or set(args) - {
            'cmd', 'workdir', 'yield_time_ms', 'max_output_tokens', 'login', 'tty'}:
        raise ValueError('Unsupported shell arguments')
    return args


def enrich(evidence, rollout, cwd):
    """Return conservative evidence plus a separate trace capability diagnostic."""
    if not evidence['complete']:
        return evidence
    try:
        if not any(e.get('type') == 'event_msg' and e.get('payload', {}).get('type') == 'task_complete'
                   for e in rollout):
            raise ValueError('Missing rollout task_complete')
        active, mapped, seen_calls = None, {}, set()
        for index, event in enumerate(rollout):
            payload = event.get('payload', {})
            kind = payload.get('type')
            if event['type'] == 'response_item' and kind in ('function_call', 'custom_tool_call'):
                if active or kind != 'custom_tool_call' or payload.get('name') != 'exec':
                    raise ValueError('Overlapping or unsupported rollout tool calls')
                call_id = payload['call_id']
                if call_id in seen_calls:
                    raise ValueError('Duplicate rollout call ID')
                seen_calls.add(call_id)
                active = {'call_id': call_id, 'args': shell_arguments(payload['input']),
                          'source_rollout': index, 'commands': []}
            elif event['type'] == 'token_usage_record' and active:
                response_id = payload.get('response_id')
                if not response_id or active.get('response_id'):
                    raise ValueError('Missing or ambiguous model response grouping')
                active['response_id'] = response_id
            elif event['type'] == 'event_msg' and kind == 'item_completed':
                item = payload['item']
                if item['type'] == 'CommandExecution':
                    if not active:
                        raise ValueError('Shell execution outside a synchronous code call')
                    active['commands'].append((index, item))
                elif item['type'] not in ('UserMessage', 'AgentMessage', 'Reasoning'):
                    raise ValueError('Unsupported rollout item: ' + item['type'])
            elif event['type'] == 'response_item' and kind in ('custom_tool_call_output', 'function_call_output'):
                if not active or payload['call_id'] != active['call_id'] or len(active['commands']) != 1:
                    raise ValueError('Missing, rejected, or multiple shell operations in a code call')
                command_index, item = active['commands'][0]
                argv = item['command']
                if (not active.get('response_id') or len(argv) != 3 or argv[1] not in ('-c', '-lc')
                        or argv[2] != active['args']['cmd'] or item.get('status') not in ('completed', 'failed')
                        or not isinstance(item.get('exit_code'), int)
                        or item.get('cwd') != 'file://' + str(cwd)
                        or item['id'] in mapped):
                    raise ValueError('Shell arguments, completion, cwd, or response identity cannot be verified')
                mapped[item['id']] = {**active, 'command_event': command_index, 'item': item}
                active = None
        if active:
            raise ValueError('Unfinished rollout tool call')
        observed = [record['message']['content'][0] for record in evidence['trace']
                    if record.get('type') == 'assistant' and record['message']['content'][0]['type'] == 'tool_use']
        if len(observed) != len(mapped):
            raise ValueError('Exec stream and rollout disagree about shell calls')
        # CLI item IDs differ from rollout tool IDs. Serial execution plus an
        # exact argv and output match establish the correspondence, not the ID.
        matched = {}
        for call, source in zip(observed, mapped.values()):
            if shlex.split(call['input']['command']) != source['item']['command']:
                raise ValueError('Exec stream and rollout disagree about shell argv/order')
            matched[call['id']] = source
        mapped = matched
        trace, calls, provenance = [{'type': 'system', 'cwd': str(cwd)}], [], []
        for record in evidence['trace']:
            content = record.get('message', {}).get('content', [{}])[0]
            if content.get('type') == 'tool_use':
                source = mapped[content['id']]
                command = source['args']['cmd']
                # A representation ID of the observed model response, not a
                # fabricated Claude message or an inferred execution group.
                group = 'msg_' + hashlib.sha256(source['response_id'].encode()).hexdigest()
                block = {**content, 'input': {'command': command}}
                record = {**record, 'message': {'id': group, 'content': [block]}}
                calls.append({'name': 'Bash', 'input': block['input'],
                              'inputText': input_text(block['input']),
                              'original_tool': 'exec_command', 'source_event': record['source_event']})
                provenance.append({'trace_index': len(trace), 'call_id': content['id'],
                                   'model_response_id': source['response_id'],
                                   'code_call_id': source['call_id'],
                                   'rollout_command_id': source['item']['id'],
                                   'rollout_call_event': source['source_rollout'],
                                   'rollout_command_event': source['command_event']})
            elif content.get('type') == 'tool_result':
                item = mapped[content['tool_use_id']]['item']
                if content.get('content') != item.get('aggregated_output', '') or content.get('exit_code') != item['exit_code']:
                    raise ValueError('Exec stream and rollout disagree about shell results')
            trace.append(record)
        return {**evidence, 'trace': trace, 'calls': calls, 'trace_regex': True,
                'grouping': True, 'provenance': provenance,
                'trace_profile': 'synchronous-shell-json-v1'}
    except (ValueError, KeyError, TypeError) as exc:
        return {**evidence, 'complete': False, 'trace_unavailable': str(exc),
                'limitations': evidence['limitations'] + [str(exc)]}
