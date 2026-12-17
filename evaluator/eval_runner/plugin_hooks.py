"""Load the original selected Stop commands into an isolated Codex home, or
an agy one (agy_run.py), which has a format and a lifecycle of its own."""
import copy
import json
import shlex
import shutil
import re
from pathlib import Path

from .core import manifest


def selected_hooks(case):
    selected = []
    for plugin in case['plugins']:
        path = plugin / 'hooks/hooks.json'
        if not path.exists():
            if (plugin / 'hooks').exists():
                raise ValueError('Selected hooks directory has no hooks.json')
            continue
        data = json.loads(path.read_text())
        if (not isinstance(data, dict) or set(data) != {'hooks'} or not isinstance(data['hooks'], dict)
                or set(data['hooks']) != {'Stop'} or not isinstance(data['hooks']['Stop'], list)
                or len(data['hooks']['Stop']) != 1):
            raise ValueError('Only one selected command Stop hook is supported')
        for group in data['hooks']['Stop']:
            if (not isinstance(group, dict) or set(group) != {'hooks'}
                    or not isinstance(group['hooks'], list) or len(group['hooks']) != 1):
                raise ValueError('Unsupported Stop hook matcher or empty handler group')
            for handler in group['hooks']:
                if (not isinstance(handler, dict) or set(handler) - {'type', 'command', 'timeout'} or handler.get('type') != 'command'
                        or not isinstance(handler.get('command'), str) or not handler['command'].strip()
                        or ('timeout' in handler and (type(handler['timeout']) is not int or handler['timeout'] <= 0))):
                    raise ValueError('Unsupported Stop command settings')
        selected.append((plugin, data['hooks']['Stop']))
    if len(selected) > 1:
        raise ValueError('Multiple hook plugins are not supported')
    return selected


def copy_plugins(selected, output):
    """Copy each hook plugin into the run's evidence: (its Stop groups, each
    command run with CLAUDE_PLUGIN_ROOT naming the copy, and each copy's
    source and files)."""
    groups, sources = [], []
    for number, (plugin, original) in enumerate(selected):
        copied = output / 'hook-plugins' / str(number)
        shutil.copytree(plugin, copied)
        sources.append({'source': str(plugin), 'copy': str(copied), 'files': manifest(copied)})
        for group in copy.deepcopy(original):
            for handler in group['hooks']:
                # Preserve the original command and variable expansion. The
                # environment belongs to this one command, never the agent.
                handler['command'] = ('env CLAUDE_PLUGIN_ROOT=' + shlex.quote(str(copied))
                                      + ' bash -c ' + shlex.quote(handler['command']))
            groups.append(group)
    return groups, sources


def install(selected, output, private):
    groups, sources = copy_plugins(selected, output)
    if not groups:
        return None
    data = {'hooks': {'Stop': groups}}
    text = json.dumps(data, indent=2) + '\n'
    path = private.resolve() / 'hooks.json'
    path.write_text(text)
    plan = {'source_path': str(path), 'config': data, 'sources': sources}
    (output / 'hooks-plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    return plan


def verify_copies(plan, selected, read=None):
    """Bind executed hook copies and wrapped commands to the unchanged plugin."""
    if not plan:
        if selected:
            raise ValueError('Selected hook plan is missing')
        return
    if len(plan['sources']) != len(selected):
        raise ValueError('Selected hook sources disagree')
    groups = []
    for source, (plugin, original) in zip(plan['sources'], selected):
        copied = Path(source['copy'])
        expected = manifest(plugin)
        if source['source'] != str(plugin) or source['files'] != expected:
            raise ValueError('Recorded hook source differs from the selected plugin')
        # During regrading, use its source-confined reader before walking copies.
        if read:
            for path in expected:
                read(copied / path)
        if manifest(copied) != expected:
            raise ValueError('Executed hook copy changed')
        for group in copy.deepcopy(original):
            for handler in group['hooks']:
                handler['command'] = ('env CLAUDE_PLUGIN_ROOT=' + shlex.quote(str(copied))
                                      + ' bash -c ' + shlex.quote(handler['command']))
            groups.append(group)
    if plan['config'] != {'hooks': {'Stop': groups}}:
        raise ValueError('Loaded hook command differs from the selected plugin')


class HookTrace:
    """Require the selected command, its actual lifecycle and continuation text."""
    def __init__(self, plan, root_id):
        self.plan, self.root = plan, root_id
        self.inventory = False
        self.active = None
        self.completed = []

    def listed(self, supplied, result):
        if not self.plan or self.inventory or supplied != {'threadId': self.root}:
            raise ValueError('Unexpected hook inventory request')
        entries = result['data']
        if len(entries) != 1 or entries[0]['errors'] or entries[0]['warnings']:
            raise ValueError('Hook inventory has errors or ambiguous roots')
        hooks = entries[0]['hooks']
        command = self.plan['config']['hooks']['Stop'][0]['hooks'][0]['command']
        if (len(hooks) != 1 or hooks[0]['command'] != command or not hooks[0]['enabled']
                or hooks[0]['eventName'] != 'stop' or hooks[0]['handlerType'] != 'command'
                or Path(hooks[0]['sourcePath']).resolve() != Path(self.plan['source_path']).resolve() or hooks[0]['async']):
            raise ValueError('Loaded hooks differ from the selected command')
        self.inventory = True

    def event(self, method, params, index):
        run = params['run']
        if (not self.plan or not self.inventory or params['threadId'] != self.root
                or run['eventName'] != 'stop' or run['handlerType'] != 'command'
                or run['executionMode'] != 'sync'
                or Path(run['sourcePath']).resolve() != Path(self.plan['source_path']).resolve()):
            raise ValueError('Unexpected hook execution')
        if method == 'hook/started':
            if self.active or run['status'] != 'running':
                raise ValueError('Overlapping or invalid hook start')
            self.active = (params, index)
        else:
            if not self.active:
                raise ValueError('Hook completed without a start')
            start, start_index = self.active
            if (params['turnId'] != start['turnId'] or any(run[k] != start['run'][k] for k in
                    ('id', 'sourcePath', 'startedAt', 'displayOrder', 'scope'))
                    or run['status'] not in ('completed', 'blocked')
                    or any(e['kind'] != 'feedback' for e in run['entries'])
                    or (run['status'] == 'blocked') != bool(run['entries'])):
                raise ValueError('Hook result failed or disagrees with its start')
            self.completed.append({'run': run, 'start': start_index, 'end': index,
                                   'turn': params['turnId'], 'prompt': None})
            self.active = None

    def prompt(self, text, tid, turn, index, message_id):
        match = re.fullmatch(r'<hook_prompt hook_run_id="([^"]+)">([\s\S]*)</hook_prompt>', text)
        if not match or not self.completed or tid != self.root:
            raise ValueError('Unmatched hook continuation')
        last = self.completed[-1]
        if (last['run']['status'] != 'blocked' or last['prompt'] is not None or turn != last['turn']
                or match[1] != last['run']['id']
                or match[2] != '\n'.join(e['text'] for e in last['run']['entries'])):
            raise ValueError('Hook feedback and delivered continuation disagree')
        last['prompt'] = index
        last['prompt_id'] = message_id

    def prompt_item(self, method, params, index):
        item = params['item']
        if not self.completed or params['threadId'] != self.root:
            raise ValueError('Unexpected native hook prompt')
        last = self.completed[-1]
        if (item['id'] != last.get('prompt_id') or params['turnId'] != last['turn']
                or item['fragments'] != [{'hookRunId': last['run']['id'],
                    'text': '\n'.join(e['text'] for e in last['run']['entries'])}]):
            raise ValueError('Native hook prompt disagrees with delivered feedback')
        if method == 'item/started':
            if 'prompt_start' in last or index <= last['prompt']:
                raise ValueError('Duplicate or unordered hook prompt start')
            last['prompt_start'] = index
        else:
            if 'prompt_start' not in last or 'prompt_end' in last:
                raise ValueError('Unmatched native hook prompt completion')
            last['prompt_end'] = index

    def validate(self, final_positions, turn, turn_end):
        if not self.plan:
            return len(final_positions) == 1
        if (not self.inventory or self.active or not self.completed
                or len(self.completed) != len(final_positions)
                or self.completed[-1]['run']['status'] != 'completed'
                or self.completed[-1]['end'] >= turn_end):
            raise ValueError('Selected Stop hook has no complete lifecycle for each final answer')
        for ordinal, (position, hook) in enumerate(zip(final_positions, self.completed)):
            if hook['turn'] != turn or position >= hook['start']:
                raise ValueError('Stop hook did not follow its final answer')
            if ordinal < len(final_positions) - 1:
                if (hook['run']['status'] != 'blocked' or hook['prompt'] is None
                        or 'prompt_end' not in hook
                        or not hook['end'] < hook['prompt'] < hook['prompt_end'] < final_positions[ordinal + 1]):
                    raise ValueError('Intermediate final answer lacks an observed hook continuation')
        return True
