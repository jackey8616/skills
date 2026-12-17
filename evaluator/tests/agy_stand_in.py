"""A stand-in for Antigravity CLI 1.5.30, for the offline tests.

`Agy(test)` writes an executable `agy` for one test, and its `installed()`
puts it on PATH. It answers `--version` and `login --status`, and plays a run
or a judge's vote from a script the test gives it, the way the captures in
captures/agy-*.json show the real one to: it runs the private HOME's own hooks
with the payloads agy sends, obeys their answers, runs the commands and writes
the files its script names, and leaves the transcripts and the stream-json
events agy leaves. It records how every process was started. No model and no
network.

A scenario (`Agy.scenario`) holds:

    version, signed_in     what the two checks answer
    run                    a run's script: {'calls': [...]}, how it ends, and
                           what is then damaged: `cut`, the root transcript's
                           last step ('whole': all of it), or `cut_log`, the
                           last record of agy_hook.py's log
    votes                  the judge's, in order: a text, or a script

A call, one model call, holds `text`, `tools`, `model`, `retries` (server
errors before it) and `steps` (made-up steps after it); or `fails`, the server
error the conversation ends on, with `unseen` when no Stop hook ran for it. A
tool holds `name` and `args`; run_command, write_file and read_file are
carried out, `background` sends a command there ('lost': its end never
comes), `refused` refuses the call, `body` is its result word for word, and
invoke_subagent's `child` is the child's own calls. {project}, {home},
{parent} and {tmp} in a string are the run's own.
"""
import json
import os
import stat
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

from eval_runner import agy_cli

MODEL = 'gemini-4-hydrogen-low'

SCRIPT = r'''
import datetime, json, os, re, shutil, subprocess, sys, time
from pathlib import Path

PLACE = Path(os.environ['FAKE_AGY'])
SCENARIO = json.loads((PLACE / 'scenario.json').read_text())
HOME, CWD, ARGV = Path(os.environ['HOME']), Path.cwd(), sys.argv[1:]
CONFIG = HOME / '.gemini/config'


def option(name):
    return ARGV[ARGV.index(name) + 1] if name in ARGV else None


def home_files():
    found = {}
    for folder, _, files in os.walk(HOME):
        for name in files:
            path = Path(folder, name)
            found[str(path.relative_to(HOME))] = path.read_text(errors='replace')
    return found


earlier = (PLACE / 'calls.jsonl').read_text().splitlines() if (PLACE / 'calls.jsonl').exists() else []
with (PLACE / 'calls.jsonl').open('a') as log:
    log.write(json.dumps({'argv': ARGV, 'cwd': str(CWD), 'home': str(HOME), 'env': dict(os.environ),
                          'home_files': home_files(),
                          'keychains': os.readlink(HOME / 'Library/Keychains') if (HOME / 'Library/Keychains').is_symlink() else None,
                          'stdin': sys.stdin.read()}) + '\n')
if ARGV == ['--version']:
    print(SCENARIO['version'])
    sys.exit(0)
if ARGV == ['login', '--status']:
    sys.exit(0 if SCENARIO['signed_in'] else 1)

MODEL = option('--model') or 'gemini-default'
BRAIN = HOME / '.gemini/antigravity-cli/brain'
clock = datetime.datetime(2026, 12, 14, 18, 0, 0, tzinfo=datetime.timezone.utc)
made = 0


def tick():
    global clock
    clock += datetime.timedelta(seconds=1)
    return clock


def hook(event, payload):
    """Each command the HOME's hooks.json names for the event, and its answer;
    one that fails answers nothing, as agy's does. A tool's hooks stand under
    a matcher, a regex on its name."""
    path = CONFIG / 'hooks.json'
    answer = {}
    for entries in (json.loads(path.read_text()) if path.exists() else {}).values():
        found = entries.get(event, [])
        if event == 'PreToolUse':
            found = [e for group in found if re.fullmatch(group['matcher'], payload['toolCall']['name'])
                     for e in group['hooks']]
        for entry in found:
            done = subprocess.run(entry['command'], shell=True, cwd=CONFIG, input=json.dumps(payload),
                                  capture_output=True, text=True, timeout=entry.get('timeout', 30))
            if done.returncode == 0 and done.stdout.strip():
                answer.update(json.loads(done.stdout))
            elif done.returncode:
                sys.stderr.write(done.stderr)
    return answer


class Conversation:
    def __init__(self, parent=None, prompt=None):
        global made
        made += 1
        self.id, self.parent = f'00000000-0000-4000-8000-{made:012d}', parent
        self.root = parent.root if parent else self
        self.folder = BRAIN / self.id
        self.logs = self.folder / '.system_generated/logs'
        self.logs.mkdir(parents=True)
        self.count, self.invocation, self.execution, self.active, self.waiting = 0, 0, 0, False, []
        if parent:
            self.message(f'[Message] timestamp={stamp(tick())} sender={parent.id} priority=MESSAGE_PRIORITY_HIGH content={prompt}')
        else:
            self.step('USER_EXPLICIT', 'USER_INPUT', content=f'<USER_REQUEST>\n{prompt}\n</USER_REQUEST>')

    def step(self, source, kind, status='DONE', **more):
        record = {'step_index': self.count, 'source': source, 'type': kind, 'status': status,
                  'created_at': stamp(tick()), **more}
        self.count += 1
        with (self.logs / 'transcript_full.jsonl').open('a') as out:
            out.write(json.dumps(record) + '\n')

    def message(self, text):
        self.step('SYSTEM', 'SYSTEM_MESSAGE', content=(
            'The following is a <SYSTEM_MESSAGE> not actually sent by the user. It is provided by the system as '
            f'important information to pay attention to.\n\n<SYSTEM_MESSAGE>\n{text}\n</SYSTEM_MESSAGE>'))

    def payload(self, event, **more):
        return {'artifactDirectoryPath': str(self.folder), 'conversationId': self.id, 'cwd': str(CWD),
                'hookEventName': event, 'lastUserInput': '', 'modelName': MODEL, 'rootConversationId': self.root.id,
                'transcriptPath': str(self.logs / 'transcript.jsonl'), 'workspacePaths': [str(CWD)], **more}

    def stop(self, reason, idle=True, error=''):
        return hook('Stop', self.payload('Stop', continuationActive=self.active, error=error,
                                         executionNum=self.execution, fullyIdle=idle, terminationReason=reason))

    def fill(self, value):
        if isinstance(value, str):
            for name, real in (('{project}', CWD), ('{home}', HOME), ('{tmp}', os.environ.get('TMPDIR')),
                               ('{parent}', self.parent.id if self.parent else '')):
                value = value.replace(name, str(real))
            return value
        return {k: self.fill(v) for k, v in value.items()} if isinstance(value, dict) else value

    def result(self, body, status='DONE', **more):
        begun = tick().astimezone(datetime.timezone(datetime.timedelta(hours=8))).isoformat()
        ended = '' if status == 'RUNNING' else f'Completed At: {begun}\n'
        self.step('MODEL', 'GENERIC', status, content=f'Created At: {begun}\n{ended}{body}', **more)

    def tool(self, tool, args):
        name = tool['name']
        if tool.get('refused'):
            error = f'permission check failed for {name}: Matches user-configured deny rule.'
            return self.result('Encountered error in step execution: ' + error, 'ERROR', error=error)
        answer = hook('PreToolUse', self.payload('PreToolUse', stepIdx=self.count, toolCall={
            'args': args, 'id': f'call_{self.count}', 'name': name}))
        if answer.get('decision') == 'deny':
            return self.result('Encountered error in step execution: ' + answer['reason'], 'ERROR', error=answer['reason'])
        if 'body' in tool:
            return self.result(self.fill(tool['body']), tool.get('status', 'DONE'))
        if name == 'run_command':
            done = subprocess.run(args['CommandLine'], shell=True, cwd=CWD, stdout=subprocess.PIPE,
                                  stderr=subprocess.STDOUT, text=True, stdin=subprocess.DEVNULL)
            output = done.stdout.replace('\n', '\r\n')
            body = f'Command exited with code {done.returncode}.\n\n' + (
                f'Command output:\n{output}' if output else 'No output from the command.')
            if not tool.get('background'):
                return self.result(body, exit_code=done.returncode)
            task = f'{self.id}/task-{self.count}'
            self.result(f'Tool is running as a background task with task id: {task}\nTask Description: …', 'RUNNING')
            if tool['background'] != 'lost':
                self.waiting.append(f'[Message] timestamp={stamp(clock)} sender={task} priority=MESSAGE_PRIORITY_HIGH '
                                    f'content=Task id "{task}" finished with result:\nDuration: 1s\n{body}\n'
                                    f'Log: file://{self.folder}/.system_generated/tasks/task.log')
            return
        if name == 'write_file':
            path = Path(args['Path'])
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(args['Content'])
            return self.result('Created file.')
        if name == 'read_file':
            lines = Path(args['Path']).read_text().splitlines()
            return self.result(f'Showing lines 1-{len(lines)} of {len(lines)}\n'
                               + '\n'.join(f'{n}: {line}' for n, line in enumerate(lines, 1)))
        if name == 'invoke_subagent':
            child = Conversation(self, args['Prompt'])
            self.result('Created the following subagent:\n' + json.dumps({'conversationId': child.id}, indent=2))
            child.play(tool.get('child', []))
            if tool.get('missing'):
                shutil.rmtree(child.folder)
            return
        if name == 'send_message':
            self.result(f'Message sent to "{args["Recipient"]}".')
            if self.parent and args['Recipient'] == self.parent.id:
                self.parent.waiting.append(f'[Message] timestamp={stamp(clock)} sender={self.id} '
                                           f'priority=MESSAGE_PRIORITY_HIGH content={args["Message"]}')
            return
        self.result('Done.')

    def play(self, calls):
        """The conversation's model calls, until it ends: its last text."""
        text = None
        for call in calls:
            answer = hook('PreInvocation', self.payload('PreInvocation', initialNumSteps=self.count,
                                                        invocationNum=self.invocation))
            if answer.get('terminationBehavior') == 'terminate':
                self.stop('TERMINAL_CUSTOM_HOOK')
                return text
            self.invocation += 1
            for attempt in range(call.get('retries', 0)):
                self.step('SYSTEM', 'ERROR_MESSAGE', error=f'API error (attempt {attempt + 1}): transport error '
                                                           '(Unavailable, HTTP 503): No capacity available for model')
            if 'fails' in call:
                self.step('SYSTEM', 'ERROR_MESSAGE', error=call['fails'])
                if not call.get('unseen'):
                    self.stop('ERROR', error=call['fails'])
                return text
            tools = [{**t, 'args': self.fill(t.get('args', {}))} for t in call.get('tools', [])]
            text = self.fill(call.get('text'))
            self.step('MODEL', 'PLANNER_RESPONSE', model=call.get('model', MODEL), input_tokens=100,
                      cache_read_tokens=40, output_tokens=7, **({'content': text} if text else {}),
                      **({'tool_calls': [{'name': t['name'], 'args': t['args']} for t in tools]} if tools else {}))
            for tool in tools:
                self.tool(tool, tool['args'])
            for step in call.get('steps', []):
                self.step(**step)
            if tools:
                continue
            answer = self.stop('NO_TOOL_CALL', idle=not self.waiting)
            if self.waiting:
                for message in self.waiting:
                    self.message(message)
                self.waiting = []
            elif answer.get('decision') == 'continue':
                self.message('Stop hook blocked termination: ' + answer['reason'])
                self.active, self.execution = True, self.execution + 1
            else:
                return text
        return text


def stamp(moment):
    return moment.strftime('%Y-%m-%dT%H:%M:%SZ')


judge = option('--agent') == 'bench-judge'
script = SCENARIO['votes'][sum('bench-judge' in json.loads(line)['argv'] for line in earlier)] if judge else SCENARIO['run']
if isinstance(script, str):
    script = {'calls': [{'text': script}]}
for name in script.get('builtin', ['theme', 'antigravity_guide']):
    (HOME / '.gemini/antigravity-cli/builtin/skills' / name).mkdir(parents=True)
    (HOME / '.gemini/antigravity-cli/builtin/skills' / name / 'SKILL.md').write_text(
        f'---\nname: {name.replace("_", "-")}\n---\n')
if script.get('nothing'):
    sys.exit(script.get('exit', 1))
prompt = option('-p')
root = Conversation(prompt=prompt)
command = prompt.split()[0][1:] if prompt.startswith('/') else None
expanded = command and (HOME / '.agents/skills' / command / 'SKILL.md').exists() and not script.get('unexpanded')
print(json.dumps({'event': 'init', 'conversation_id': root.id, 'init': {
    'model': MODEL, 'cwd': str(CWD), 'agent': option('--agent'), 'permission_mode': 'proceed-in-sandbox',
    **({'expanded_commands': [{'name': command, 'type': 'skill'}]} if expanded else {})}}), flush=True)
text = root.play(script['calls'])
time.sleep(script.get('sleep', 0))
if script.get('cut'):
    path = root.logs / 'transcript_full.jsonl'
    lines = path.read_text().splitlines(keepends=True)
    path.write_text(''.join(lines[:-1]) + ('' if script['cut'] == 'whole' else lines[-1][:-20]))
if script.get('cut_log'):
    path = HOME / '.gemini/bench/hook.jsonl'
    path.write_text(path.read_text()[:-5])
if not script.get('endless'):
    status = script.get('status', 'SUCCESS')
    print(json.dumps({'event': 'result', 'result': {
        'conversation_id': root.id, 'status': status, 'response': text, 'num_turns': 1,
        **({'error': script['error']} if 'error' in script else {})}}))
sys.exit(script.get('exit', 0))
'''


def tool(name, **args):
    """A tool call with agy's own argument names."""
    return {'name': name, 'args': args}


def command(line, **more):
    return {**tool('run_command', CommandLine=line, WaitMsBeforeAsync=5000, toolSummary='A command'), **more}


def answer(text):
    """A child's answer: its message to its parent."""
    return tool('send_message', Message=text, Recipient='{parent}')


class Agy:
    """The stand-in installed for one test, on PATH, with a made-up user's
    HOME, a TMPDIR and an operator's directory of the test's own."""

    def __init__(self, test):
        # Outside /tmp and the machine's own TMPDIR, which a run without the
        # skill is closed to whole.
        temp = tempfile.TemporaryDirectory(prefix='skills-agy-', dir=Path.home())
        test.addCleanup(temp.cleanup)
        self.temp = Path(temp.name).resolve()
        self.place, self.user = self.temp / 'stand-in', self.temp / 'user'
        self.tmpdir, self.runs = self.temp / 'tmpdir', self.temp / 'runs'
        for folder in (self.place, self.user / 'Library/Keychains', self.tmpdir, self.runs):
            folder.mkdir(parents=True)
        (self.user / 'Library/Keychains/login.keychain-db').write_text('not a keychain')
        program = self.place / 'bin' / 'agy'
        program.parent.mkdir()
        program.write_text(f'#!{sys.executable}\n{SCRIPT}')
        program.chmod(program.stat().st_mode | stat.S_IXUSR)
        self.scenario = {'version': '1.5.30', 'signed_in': True, 'run': {'calls': [{'text': 'Done.'}]}, 'votes': []}

    @contextmanager
    def installed(self, macos=True, **env):
        """PATH, HOME, TMPDIR and the operator's directory as an evaluator
        would have them; a variable given as None is unset."""
        (self.place / 'scenario.json').write_text(json.dumps(self.scenario))
        values = {'PATH': f"{self.place / 'bin'}{os.pathsep}{os.environ['PATH']}", 'HOME': str(self.user),
                  'TMPDIR': str(self.tmpdir), 'FAKE_AGY': str(self.place), agy_cli.RUNS_DIR: str(self.runs),
                  'CODEX_HOME': None, 'CLAUDE_CONFIG_DIR': None, 'REVIEW_LOOP_HOME': None, **env}
        with patch.dict(os.environ, {k: v for k, v in values.items() if v is not None}), \
                patch.object(tempfile, 'tempdir', None), patch.object(agy_cli, 'on_macos', lambda: macos):
            for name, value in values.items():
                if value is None:
                    os.environ.pop(name, None)
            yield

    def calls(self, kind=None):
        """How each process was started: all, or the 'run's, the 'judge's or
        the 'check's."""
        path = self.place / 'calls.jsonl'
        calls = [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []
        kinds = {'run': lambda a: '-p' in a and 'bench-judge' not in a, 'judge': lambda a: 'bench-judge' in a,
                 'check': lambda a: '-p' not in a}
        return [c for c in calls if kind is None or kinds[kind](c['argv'])]
