"""Conservative translation: observed operations only, with original positions."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

from . import judge
from .core import input_text, unavailable


def codex_events(events):
    trace, calls, limitations = [], [], []
    complete = any(e.get('type') == 'turn.completed' for e in events)
    final = None
    active_commands = set()
    for index, event in enumerate(events):
        if event.get('type') == 'item.started' and event.get('item', {}).get('type') == 'command_execution':
            if active_commands:
                limitations.append('Overlapping shell calls: completion order is not operation order')
            active_commands.add(event['item']['id'])
        if event.get('type') != 'item.completed':
            continue
        active_commands.discard(event['item'].get('id'))
        item = event['item']
        kind = item['type']
        if kind == 'agent_message':
            final = item['text']
            trace.append({'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': final}]},
                          'source_event': index})
        elif kind == 'command_execution':
            # This is a representation mapping of an observed shell command, not
            # a claim that Codex called Claude's Bash tool. Preserve both names.
            command = item['command']
            call = {'name': 'Bash', 'input': {'command': command},
                    'inputText': input_text({'command': command}),
                    'source_event': index, 'original_tool': 'command_execution'}
            calls.append(call)
            trace.append({'type': 'assistant', 'message': {'content': [
                {'type': 'tool_use', 'id': item['id'], 'name': 'Bash', 'input': call['input']}]},
                'source_event': index})
            trace.append({'type': 'user', 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': item['id'],
                 'content': item.get('aggregated_output', ''), 'exit_code': item.get('exit_code')}]},
                'source_event': index})
        elif kind == 'reasoning':
            trace.append({'type': 'reasoning', 'text': item.get('text', ''), 'source_event': index})
        else:
            limitations.append(f'Untranslated Codex event {kind} at event {index}')
    if active_commands:
        limitations.append('Shell calls lack completion events')
    if not complete:
        limitations.append('Missing turn.completed: negative assertions cannot use an incomplete trace')
    return {'trace': trace, 'calls': calls, 'last_message': final,
            'complete': complete and not limitations, 'limitations': limitations,
            # exec JSONL has no reliable simultaneous-call groups or subagent ownership.
            'trace_regex': False, 'ownership': False, 'grouping': False}


def claude_id(prefix, native):
    """Claude's opaque id shape for a backend's opaque id: same id, same result.

    Trace graders match Claude's ids (toolu_..., msg_...) and link a call to
    its result or a subagent's records to its Agent call by repeating one.
    A one-to-one rename keeps every link and invents no call."""
    if native is None or re.fullmatch(prefix + r'[A-Za-z0-9_]+', native):
        return native
    return prefix + hashlib.sha256(native.encode()).hexdigest()[:24]


def claude_ids(record):
    record = dict(record)
    if 'parent_tool_use_id' in record:
        record['parent_tool_use_id'] = claude_id('toolu_', record['parent_tool_use_id'])
    message = record.get('message')
    if isinstance(message, dict):
        message = dict(message)
        if 'id' in message:
            message['id'] = claude_id('msg_', message['id'])
        if isinstance(message.get('content'), list):
            blocks = []
            for block in message['content']:
                if isinstance(block, dict):
                    block = dict(block)
                    if block.get('type') == 'tool_use' and 'id' in block:
                        block['id'] = claude_id('toolu_', block['id'])
                    if 'tool_use_id' in block:
                        block['tool_use_id'] = claude_id('toolu_', block['tool_use_id'])
                blocks.append(block)
            message['content'] = blocks
        record['message'] = message
    return record


def claude_order(trace):
    """Claude's record order for calls one model message asked for together.

    Claude writes every tool_use of one message before any of their results;
    a backend that logs each call beside its result interleaves them. Graders
    that read "a later assistant record" as the run's next turn need Claude's
    order. A record moves up only past its own thread's tool results, to just
    after the earlier record of the same message, so no turn is invented."""
    out = []
    for record in trace:
        message = record.get('message') if isinstance(record, dict) else None
        if record.get('type') == 'assistant' and isinstance(message, dict) and message.get('id') is not None:
            at = len(out)
            while at and out[at - 1].get('type') == 'user' and out[at - 1].get('parent_tool_use_id') == record.get('parent_tool_use_id') \
                    and all(isinstance(b, dict) and b.get('type') == 'tool_result' for b in (out[at - 1].get('message') or {}).get('content') or [None]):
                at -= 1
            previous = out[at - 1] if at else None
            if at < len(out) and previous and previous.get('type') == 'assistant' \
                    and (previous.get('message') or {}).get('id') == message['id'] \
                    and previous.get('parent_tool_use_id') == record.get('parent_tool_use_id'):
                out.insert(at, record)
                continue
        out.append(record)
    return out


def text_target(target, evidence, project, llm=False, full_trace=False):
    if isinstance(target, dict):
        path = (project / target['path']).resolve()
        if project.resolve() not in path.parents or not path.is_file():
            raise ValueError('Required file evidence is missing or escapes the run directory')
        if path.stat().st_nlink != 1:
            raise ValueError('File evidence has multiple hard links')
        data = path.read_bytes()
        if len(data) > 10485760 or b'\0' in data:
            raise ValueError('File evidence is binary or exceeds the native 10 MiB limit')
        return data.decode('utf-8')
    if target == 'last_message':
        if evidence['last_message'] is None:
            raise ValueError('Final assistant message is missing')
        return evidence['last_message']
    if target == 'trace':
        if not evidence['complete']:
            raise ValueError('; '.join(evidence['limitations']))
        if not llm and not evidence['trace_regex']:
            raise ValueError(evidence.get('trace_unavailable', 'Claude trace regex syntax has no proven Codex event equivalence (order, ownership, grouping)'))
        # Regex graders match Claude's id shapes; a judge reads the ids as observed.
        records = [json.dumps(e if llm else claude_ids(e), ensure_ascii=False, separators=(',', ':'))
                   for e in (evidence['trace'] if llm else claude_order(evidence['trace']))]
        if llm and not full_trace and len(records) > 24:
            records = records[:12] + [f'[…{len(records) - 24} messages elided…]'] + records[-12:]
        return '\n'.join(records)
    if target == 'files':
        if evidence.get('created_files') is None:
            raise ValueError(evidence.get('files_unavailable', 'Before/after file inventories are missing'))
        return evidence['created_files']
    raise ValueError(f'Unsupported evidence target: {target}')


def grade(g, evidence, project, llm_transport=judge.call, scoring='native', task_prompt=None):
    cfg = g['config']
    category = 'missing_evidence'
    try:
        if cfg['type'] == 'tool_used':
            if not evidence.get('calls_complete', evidence['complete']) or cfg['tool'] not in evidence.get('supported_tools', ['Bash']):
                raise ValueError('Complete equivalent tool-call evidence is unavailable')
            if cfg.get('input_match') is not None and any(c['name'] == cfg['tool'] and not c.get('input_available', True) for c in evidence['calls']):
                raise ValueError('Tool input is unavailable; an input filter cannot use encrypted arguments')
            supplied = {'calls': evidence['calls']}
        elif cfg['type'] == 'file_exists':
            # Claude Code checks the glob against the paths the run left newly present.
            supplied = {'text': text_target('files', evidence, project)}
        else:
            target = cfg.get('target', cfg.get('focus', 'last_message'))
            if target == 'trace' and cfg['type'] == 'regex' and any(t in cfg.get('pattern', '') for t in evidence.get('unsupported_trace_tools', [])):
                raise ValueError('Required native tool syntax has no equivalent observed invocation: Skill')
            supplied = {'text': text_target(target, evidence, project, cfg['type'] == 'llm', scoring in ('evidence-v1', 'evidence-v2'))}
        if cfg['type'] == 'llm':
            category = 'grading'
            # Ownership/grouping prose cannot be decided from exec's flattened events.
            if cfg.get('focus') == 'trace' and not evidence['ownership']:
                # Subagent workflows are rejected before execution, not guessed here.
                if any(term in g['text'].lower() for term in ('subagent', 'parent_tool_use_id', 'parallel', 'simultaneous', "reviewer's command")):
                    raise ValueError('Judgment requires ownership or grouping absent from Codex exec evidence')
            result = judge.grade(g['text'], target, supplied['text'], llm_transport, scoring, task_prompt,
                                 evidence.get('collector_artifacts') if target == 'trace' else None)
        elif cfg['type'] in ('regex', 'tool_used', 'file_exists'):
            p = subprocess.run(['node', str(Path(__file__).with_name('grading.js'))],
                               input=json.dumps({'grader': cfg, 'evidence': supplied}),
                               capture_output=True, text=True, timeout=10, check=True)
            result = json.loads(p.stdout)
            if 'unavailable' in result:
                raise ValueError(result['unavailable'])
        else:
            raise ValueError(f"Unsupported grader type: {cfg['type']}")
        if result.get('unavailable'):
            return {**unavailable(g, category, result['unavailable']), **result, 'evidence': supplied}
        return {**g, 'status': 'evaluated', **result, 'evidence': supplied}
    except (ValueError, OSError, UnicodeError, subprocess.SubprocessError) as exc:
        return unavailable(g, category, str(exc))
