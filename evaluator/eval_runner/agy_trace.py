"""Project an agy run's own transcripts into the records the graders read.

agy keeps one transcript a conversation, the root's and each child's: every
model call with its text, tool calls, arguments, model and token counts, and
every tool result. stream-json leaves out what was written, what was read and
every refused call, so it is never graded from. The trace has the shape
app_trace.py gives a Codex run, under Claude Code's tool names:

    run_command               Bash
    write_file, edit_file     Write, Edit
    read_file                 Read; Skill when it read a selected skill's
                              installed SKILL.md, agy's own way to load one
    invoke_subagent           Agent, its result the child's answer; the
                              child's calls carry its id as parent_tool_use_id
    manage_task, and a        agy:<name>, which no grader counts
    send_message that isn't
    a child's answer

Calls carry no ids and results follow in the order of the calls, so a call is
named by where it stands. A command that went to the background, and a child,
answer later, in a system message: their result stands there, and agy's
immediate reply is left out. Anything this module doesn't know, or that is
missing, leaves the evidence incomplete: it is never guessed.

Measured against agy 1.5.30.
"""
import datetime
import hashlib
import json
import os
import re

from .agy_cli import one_name
from .app_trace import CLAUDE_TOOLS
from .core import input_text

SYSTEM_MESSAGE = re.compile(r'The following is a <SYSTEM_MESSAGE> not actually sent by the user\.[^\n]*\n\n'
                            r'<SYSTEM_MESSAGE>\n(.*)\n</SYSTEM_MESSAGE>\s*', re.S)
MESSAGE = re.compile(r'\[Message\] timestamp=\S+ sender=(\S+) priority=\S+ content=(.*)', re.S)
BLOCKED = 'Stop hook blocked termination: '
FINISHED = re.compile(r'Task id "([^"]+)" finished with result:\n(?:Duration: [^\n]*\n)?(.*)\nLog: file://[^\n]*\s*', re.S)
RUNNING = re.compile(r'Tool is running as a background task with task id: (\S+)\n')
TIMES = re.compile(r'Created At: (\S+)\n(?:Completed At: (\S+)\n)?')
COMMAND = re.compile(r'Command exited with code (-?\d+)\.\n\n(?:There were sandbox errors [^\n]*\n\n)?'
                     r'(?:Command output:\n(.*)|No output from the command\.\s*)', re.S)
LINES = re.compile(r'Showing lines (\d+)-(\d+) of (\d+)\n')
CHILD = re.compile(r'Created the following subagent:\n(\{.*?\n\})', re.S)
RETRY = re.compile(r'API error \(attempt \d+\): ')
# agy's own settings of a command, beside the command itself.
COMMAND_SETTINGS = ('WaitMsBeforeAsync', 'NotificationTimeoutSeconds', 'toolSummary')


def model_calls(steps):
    return [s for s in steps if s.get('type') == 'PLANNER_RESPONSE']


def models(transcripts):
    """Every model the run's model calls name, the root's first."""
    return list(dict.fromkeys(s.get('model') for steps in transcripts.values() for s in model_calls(steps)))


def final_text(steps):
    """The conversation's last message: the text of its last model call, when
    that ended well, called no tool and nothing followed it. Else None."""
    last = steps[-1] if steps else {}
    if [last.get(k) for k in ('source', 'type', 'status')] != ['MODEL', 'PLANNER_RESPONSE', 'DONE'] or last.get('tool_calls'):
        return None
    text = last.get('content')
    return text if isinstance(text, str) and text.strip() else None


def moment(text):
    value = datetime.datetime.fromisoformat(text.replace('Z', '+00:00'))
    if value.tzinfo is None:
        raise ValueError(f'A step gives a time with no zone: {text}')
    return value


def name_of(prefix, *parts):
    """An id of Claude's shape for what agy gives none: the same place in the
    same conversation, the same id."""
    return prefix + hashlib.sha256('\0'.join(map(str, parts)).encode()).hexdigest()[:24]


def unix(text):
    return text.replace('\r\n', '\n')


def file_text(body):
    """What read_file gave of a file: its lines, each with its number."""
    return unix(LINES.sub('', body, count=1) if LINES.match(body) else body)


def gives(body, text):
    """Whether `body`, read_file's result, is of a file with this `text`: as
    many lines in all, and the same ones where it shows them."""
    shown, lines = LINES.match(body), text.removesuffix('\n').split('\n')
    if not shown or int(shown[3]) != len(lines):
        return False
    first, last = int(shown[1]), int(shown[2])
    return file_text(body) == '\n'.join(f'{n}: {line}' for n, line in enumerate(lines[first - 1:last], first))


def command_output(body):
    """(a command's own output, its exit status) out of agy's status lines."""
    match = COMMAND.fullmatch(body)
    if not match:
        raise ValueError('A command\'s result has a form the adapter does not know')
    return unix(match[2] or ''), int(match[1])


def result_of(step):
    """(a tool result's text with agy's times taken off, when the tool
    started, when it ended)."""
    content = step.get('content')
    match = TIMES.match(content) if isinstance(content, str) else None
    if not match:
        raise ValueError('A tool result has a form the adapter does not know')
    started = moment(match[1])
    return content[match.end():], started, moment(match[2]) if match[2] else started


class Conversation:
    """One transcript read into entries in its own order: each a record of the
    trace, or a mark, a place another conversation's record waits for."""

    def __init__(self, name, steps, run):
        self.name, self.steps, self.run = name, steps, run
        self.entries = []
        # Calls with no result yet, in order; background commands by task id;
        # Agent calls by the child they started.
        self.waiting, self.tasks, self.children = [], {}, {}
        self.sent, self.answers, self.blocks, self.ends = [], {}, [], []
        self.clock = None

    def add(self, time, row=None, step=None, needs=None, gives=None):
        # agy's times are whole seconds: what a transcript puts later is.
        self.clock = max(self.clock or time, time)
        self.entries.append({'time': self.clock, 'row': row, 'step': step, 'needs': needs, 'gives': gives})

    def result(self, call, text, time, step, needs=None):
        # As app_trace.py has them: a Skill's and an Agent's result is a list
        # of text blocks, which graders read as such, any other's a string.
        content = [{'type': 'text', 'text': text}] if call['name'] in ('Skill', 'Agent') else text
        self.add(time, {'type': 'user', 'message': {'content': [
            {'type': 'tool_result', 'tool_use_id': call['id'], 'content': content}]}}, step, needs=needs)

    def read(self):
        for index, step in enumerate(self.steps):
            kind = (step.get('source'), step.get('type'))
            if kind == ('USER_EXPLICIT', 'USER_INPUT') and index == 0 and self.name == self.run.root:
                continue
            handler = {('MODEL', 'PLANNER_RESPONSE'): self.model_call, ('MODEL', 'GENERIC'): self.tool_result,
                       ('SYSTEM', 'SYSTEM_MESSAGE'): self.system_message,
                       ('SYSTEM', 'ERROR_MESSAGE'): self.error_message}.get(kind)
            if handler is None:
                raise ValueError(f'A conversation holds a step the adapter does not know: {kind[0]} {kind[1]}')
            handler(index, step)
        if self.tasks:
            raise ValueError('A background command never reported its end')

    def error_message(self, index, step):
        if not RETRY.match(str(step.get('error'))):
            raise ValueError('A conversation holds an error message the adapter does not know')
        self.run.retries.append({'conversation': self.name, 'step': index, 'error': step['error']})

    def model_call(self, index, step):
        if step.get('status') != 'DONE':
            raise ValueError(f"A model call ended as {step.get('status')}")
        group = name_of('msg_', self.name, index)
        time, calls = moment(step['created_at']), step.get('tool_calls') or []
        following = self.steps[index + 1] if index + 1 < len(self.steps) else {}
        if calls and following.get('type') == 'GENERIC':
            # created_at is when the model call began; its tool calls came
            # when the first of their tools started.
            time = result_of(following)[1]
        if step.get('content'):
            self.add(time, {'type': 'assistant', 'message': {'id': group, 'content': [
                {'type': 'text', 'text': step['content']}]}}, index)
        if not calls and (index + 1 == len(self.steps) or self.hook_reason(following) is not None):
            self.ends.append(index)
        for ordinal, native in enumerate(calls):
            self.call(index, step, ordinal, native, group, time)

    def call(self, index, step, ordinal, native, group, time):
        name, args = native.get('name'), native.get('args')
        if not isinstance(args, dict):
            raise ValueError('A tool call has no arguments')
        call = {'id': name_of('toolu_', self.name, index, ordinal), 'native': name, 'args': args, 'step': index}

        def row(tool, arguments, **gives):
            call.update(name=tool, input=arguments)
            self.run.calls.append({'name': tool, 'input': arguments, 'inputText': input_text(arguments),
                                   'call_id': call['id'], 'session_id': self.name, 'original_tool': name,
                                   'native_input': args, 'step': index})
            call['record'] = self.run.calls[-1]
            self.add(time, {'type': 'assistant', 'message': {'id': group, 'content': [
                {'type': 'tool_use', 'id': call['id'], 'name': tool, 'input': arguments}]}}, index, **gives)

        def renamed(drop=(), **names):
            """The arguments under Claude Code's names, in its order, then any
            other as agy has it, agy's own settings (`drop`) left out."""
            if any(not isinstance(args.get(theirs), str) for theirs in names.values()):
                raise ValueError(f'A {name} call lacks an argument the adapter needs')
            return {**{ours: args[theirs] for ours, theirs in names.items()},
                    **{k: v for k, v in args.items() if k not in names.values() and k not in drop}}

        answer = self.next_result(index, ordinal)
        if name == 'run_command':
            row('Bash', renamed(COMMAND_SETTINGS, command='CommandLine'))
        elif name == 'write_file':
            row('Write', renamed(('Overwrite',), file_path='Path', content='Content'))
        elif name == 'edit_file':
            row('Edit', renamed(file_path='Path', old_string='Target', new_string='Replacement'))
        elif name == 'read_file':
            arguments = renamed(file_path='Path')
            skill = self.run.skill_at(args['Path'], result_of(answer)[0]) if answer.get('status') == 'DONE' else None
            row(*(('Skill', {'skill': skill}) if skill else ('Read', arguments)))
        elif name == 'invoke_subagent':
            arguments = renamed(prompt='Prompt', **({'description': 'Role'} if 'Role' in args else {}),
                                subagent_type='TypeName')
            child = None
            if answer.get('status') == 'DONE':
                match = CHILD.match(result_of(answer)[0])
                child = json.loads(match[1]).get('conversationId') if match else None
                if not child or child in self.run.owners or child == self.run.root:
                    raise ValueError('An Agent call names no child of its own')
                call['child'] = child
                self.children[child] = call
                self.run.owners[child] = (self.name, call)
            row('Agent', arguments, gives=('start', child) if child else None)
        elif name == 'send_message' and self.answers_parent(args) and answer.get('status') == 'DONE':
            # The child's answer is its Agent call's result, not a call.
            self.sent.append(args['Message'])
            call['name'] = None
            self.add(time, gives=('sent', self.name, len(self.sent)))
        elif name in ('send_message', 'manage_task'):
            if name == 'send_message' and answer.get('status') == 'DONE':
                self.run.messages.append((self.name, args.get('Recipient'), args.get('Message')))
            row('agy:' + name, args)
        else:
            raise ValueError(f'A model call used a tool the adapter does not know: {name}')
        self.waiting.append(call)

    def next_result(self, index, ordinal):
        """The result of the call that stands `ordinal` in the model call at
        `index`: a system message may come between two results."""
        found = 0
        for step in self.steps[index + 1:]:
            if step.get('type') == 'PLANNER_RESPONSE':
                break
            if step.get('type') == 'GENERIC':
                if found == ordinal:
                    return step
                found += 1
        raise ValueError('A tool call has no result')

    def answers_parent(self, args):
        owner = self.run.owners.get(self.name)
        return owner is not None and args.get('Recipient') == owner[0] and isinstance(args.get('Message'), str)

    def tool_result(self, index, step):
        if not self.waiting:
            raise ValueError('A tool result has no call')
        call, status = self.waiting.pop(0), step.get('status')
        body, _, ended = result_of(step)
        if call['name'] is None:
            return
        call['record']['status'] = status
        if status == 'ERROR':
            # A refused or failed call: its error is its result.
            self.result(call, unix(body), ended, index)
        elif status == 'RUNNING':
            match = RUNNING.match(body)
            if call['native'] != 'run_command' or not match or match[1] in self.tasks:
                raise ValueError('A tool went to the background in a form the adapter does not know')
            self.tasks[match[1]] = call
        elif status != 'DONE':
            raise ValueError(f'A tool result has a status the adapter does not know: {status}')
        elif call['native'] == 'run_command':
            text, call['record']['exit_code'] = command_output(body)
            self.result(call, text, ended, index)
        elif call['native'] == 'read_file':
            self.result(call, file_text(body), ended, index)
        elif 'child' not in call:
            self.result(call, unix(body), ended, index)

    def hook_reason(self, step):
        """The Stop hook's reason when `step` sends the model back with one."""
        match = SYSTEM_MESSAGE.fullmatch(str(step.get('content'))) if step.get('type') == 'SYSTEM_MESSAGE' else None
        return match[1][len(BLOCKED):] if match and match[1].startswith(BLOCKED) else None

    def system_message(self, index, step):
        time, reason = moment(step['created_at']), self.hook_reason(step)
        if reason is not None:
            if self.name != self.run.root:
                raise ValueError('A Stop hook sent a child back')
            self.blocks.append(reason)
            self.add(time, {'type': 'user', 'message': {'id': name_of('msg_', self.name, index), 'content': [
                {'type': 'text', 'text': reason}]}}, index)
            return
        wrapped = SYSTEM_MESSAGE.fullmatch(str(step.get('content')))
        message = MESSAGE.fullmatch(wrapped[1]) if wrapped else None
        if not message:
            raise ValueError('A conversation holds a system message the adapter does not know')
        sender, text = message[1], message[2]
        owner = self.run.owners.get(self.name)
        if owner and index == 0:
            # A child's first step is its prompt, which the trace leaves out
            # as it does the root's: the Agent call holds it.
            if sender != owner[0] or text.strip() != owner[1]['args']['Prompt'].strip():
                raise ValueError('A child\'s prompt is not the one its Agent call gave')
            self.add(time, needs=('start', self.name))
        elif sender in self.tasks:
            finished = FINISHED.fullmatch(text)
            if not finished or finished[1] != sender:
                raise ValueError('A background command\'s end has a form the adapter does not know')
            call = self.tasks.pop(sender)
            output, call['record']['exit_code'] = command_output(finished[2])
            call['record']['status'] = 'DONE'
            self.result(call, output, time, index)
        elif sender in self.children:
            answers = self.answers.setdefault(sender, [])
            answers.append(text)
            call = self.children[sender]
            if len(answers) == 1:
                call['record']['status'] = 'DONE'
                self.result(call, unix(text), time, index, needs=('sent', sender, 1))
        else:
            self.run.received.append((sender, self.name, text))


class Run:
    """Every conversation of a run, the root's first, read and put in one order."""

    def __init__(self, root, transcripts, skills, cwd):
        self.root, self.transcripts, self.skills, self.cwd = root, transcripts, skills, cwd
        self.calls, self.retries, self.messages, self.received = [], [], [], []
        # {child: (its parent, the Agent call that started it)}
        self.owners = {}
        self.read = {}

    def skill_at(self, path, body):
        """The selected skill whose installed SKILL.md a read of `path`, from
        the project when it is relative, read. Another path that gave a
        skill's text may have been a link there or a copy. What stands there
        now is the model's own doing and tells neither, so the evidence
        doesn't say whether the skill was loaded."""
        path = one_name(os.path.join(self.cwd, path))
        for name, (installed, _) in self.skills.items():
            if one_name(installed) == path:
                return name
        if any(gives(body, text) for _, text in self.skills.values()):
            raise ValueError('A skill\'s SKILL.md was read by another path than its own')
        return None

    def conversations(self):
        """Read the root, then each child once its Agent call is known."""
        queue = [self.root]
        while queue:
            name = queue.pop(0)
            if name not in self.transcripts:
                raise ValueError('A conversation\'s transcript is missing')
            self.read[name] = Conversation(name, self.transcripts[name], self)
            self.read[name].read()
            queue += self.read[name].children
        if set(self.transcripts) != set(self.read):
            raise ValueError('A transcript belongs to no Agent call of the run')
        for child, (parent, _) in self.owners.items():
            received, sent = self.read[parent].answers.get(child, []), self.read[child].sent
            if len(received) != 1:
                raise ValueError(f'A child gave {len(received)} answers, not one')
            if [t.strip() for t in sent] != [t.strip() for t in received]:
                raise ValueError('A child\'s answer is not the one its Agent call returned')
        for sender, name, text in self.received:
            if not any((s, r) == (sender, name) and str(m).strip() == text.strip() for s, r, m in self.messages):
                raise ValueError('A conversation holds a message the adapter does not know')

    def ordered(self):
        """Every record in the order things happened: each conversation's
        own order, a child's after the Agent call that started it and before
        its answer arrives, and otherwise by agy's times."""
        left = {name: list(c.entries) for name, c in self.read.items()}
        order, given = list(left), set()
        while any(left.values()):
            ready = [(left[n][0]['time'], order.index(n), n) for n in order
                     if left[n] and (left[n][0]['needs'] is None or left[n][0]['needs'] in given)]
            if not ready:
                raise ValueError('The conversations\' order contradicts itself')
            name = min(ready)[2]
            entry = left[name].pop(0)
            given.add(entry['gives'])
            if entry['row']:
                yield name, entry


def check_ends(conversations):
    """Each transcript reaches its conversation's own end, a model call that
    called no tool: one cut short, or ended by the server, may lack calls."""
    for conversation in conversations:
        if conversation.ends[-1:] != [len(conversation.steps) - 1]:
            raise ValueError('A conversation\'s transcript stops before its end')


def check_stops(root, records, hooked):
    """The hook's record of the root's stops against its transcript: each
    real end was seen, the case's Stop hook ran and finished at each, and
    each of its blocks reached the model."""
    ends = [r for r in records if r['event'] == 'Stop' and r['real_end']]
    answers = {r['stop']: r for r in records if r['event'] == 'StopAnswer'}
    if len(ends) != len(root.ends):
        raise ValueError('The Stop hook did not run at each real end of the run')
    blocked = []
    for number, end in enumerate(ends):
        answer = answers.get(end['stop'])
        hook = answer and answer['hook']
        if answer is None or bool(hook) != hooked:
            raise ValueError('The case\'s Stop hook did not run and finish at a real end of the run')
        if hook and hook['failed']:
            raise ValueError('The case\'s Stop hook failed: ' + hook['failed'])
        if bool(hook and hook['blocked']) == (number == len(ends) - 1):
            raise ValueError('The run did not go on after a block, or went on without one')
        if hook and hook['blocked']:
            blocked.append(hook['reason'])
    if [b.strip() for b in blocked] != [b.strip() for b in root.blocks]:
        raise ValueError('The Stop hook\'s reason is not the one the model was sent')


def transform(transcripts, problems, root_id, skills, records, hooked, cwd, max_turns):
    """The run's evidence, in app_trace.py's shape.

    transcripts: {conversation: steps}, problems: why any of them isn't
    whole; skills: {name: (its installed SKILL.md, its text)}; records:
    agy_hook.py's log; hooked: whether the case has a Stop hook."""
    evidence = {'trace': [], 'calls': [], 'last_message': None, 'complete': False,
                'trace_regex': False, 'ownership': False, 'grouping': False,
                'calls_complete': False, 'limitations': list(problems), 'provenance': [], 'mcp_calls': [],
                # Complete evidence holds every call the run made. agy has no
                # Glob, Grep or NotebookEdit, so their counts are what was
                # observed, zero.
                'supported_tools': list(CLAUDE_TOOLS), 'trace_profile': 'agy-transcript-v1'}
    stopped = any(r['event'] == 'PreInvocation' and r['terminated'] for r in records)
    root_calls = len(model_calls(transcripts.get(root_id, [])))
    evidence['turn_limit'] = {'max_turns': max_turns, 'root_model_calls': root_calls, 'stopped': stopped}
    evidence['stops'] = [r for r in records if r['event'] in ('Stop', 'StopAnswer')]
    run = Run(root_id, transcripts, skills, cwd)
    evidence['retries'] = run.retries
    seen = max((r['call'] for r in records if r['event'] == 'PreInvocation' and r['root']), default=0)
    if stopped:
        evidence['limitations'].append(f'Stopped by the turn limit, before model call {max_turns + 1} of the root conversation')
    elif root_calls != seen:
        # What such a transcript ends on may be a text from midway.
        evidence['limitations'].append(f'The root conversation\'s transcript holds {root_calls} of its {seen} model calls')
    else:
        evidence['last_message'] = final_text(transcripts.get(root_id, []))
    try:
        run.conversations()
        trace, provenance = [{'type': 'system', 'cwd': str(cwd)}], []
        for name, entry in run.ordered():
            provenance.append({'trace_index': len(trace), 'conversation': name, 'step': entry['step']})
            trace.append({**entry['row'], 'parent_tool_use_id': run.owners[name][1]['id'] if name in run.owners else None})
        evidence.update(trace=trace, provenance=provenance, calls=run.calls)
        if len(models(transcripts)) != 1 or not models(transcripts)[0]:
            raise ValueError('The run\'s model calls name different models: ' + ', '.join(map(str, models(transcripts))))
        if root_calls > max_turns:
            raise ValueError(f'The root conversation made {root_calls} model calls, past its limit of {max_turns}')
        if not stopped:
            check_ends(run.read.values())
            check_stops(run.read[root_id], records, hooked)
            if evidence['last_message'] is None:
                raise ValueError('The run ended with no final text')
        if not evidence['limitations']:
            evidence.update(complete=True, trace_regex=True, ownership=True, grouping=True, calls_complete=True)
    except (ValueError, KeyError, TypeError, IndexError) as exc:
        evidence['limitations'].append(str(exc) or type(exc).__name__)
    evidence.update(model_calls=sum(len(model_calls(s)) for s in transcripts.values()), root_model_calls=root_calls,
                    models={name: models({name: steps}) for name, steps in transcripts.items()})
    return evidence
