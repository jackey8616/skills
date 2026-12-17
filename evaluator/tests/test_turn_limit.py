"""A case's max_turns on both vendors while the run goes (#167).

Claude Code is run with `--max-turns N`; at N it runs the Nth response's tool
calls, sends no further model request and ends `error_max_turns`, with no
result text. A Codex run is stopped at the same point by the evaluator: once
every tool call of its Nth root model response has its output, or, when that
response asked for none, when a Stop hook continues the turn, the root turn
gets a `turn/interrupt`.

Offline: a stand-in Codex app-server process (STAND_IN, as `codex` on PATH)
speaks the wire protocol under the real AppServer, through codex_app.one_run,
from the wire to the verdict. What it sends after a turn/interrupt is what
codex-cli 0.177.1 sent in captures/codex-app-interrupt.json, which a test
checks. A stand-in `claude` does what Claude Code 2.1.314 was measured doing
at its limit. The cases are made by the tests, in a repo of their own.
"""
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import claude, claude_direct, codex_app
from eval_runner.core import load_case
from eval_runner.turn_limit import TurnLimit

CAPTURE = Path(__file__).with_name('captures') / 'codex-app-interrupt.json'
OPERATOR = 'Interrupted by operator'

# The stand-in Codex app-server. FAKE_CODEX_PLAN holds its run: `responses`,
# one a model response, each either `write` (an exec cell whose one command
# writes that file in the project) or `text` (a final answer). Before each
# response, as while a model request is in flight, it waits `latency`
# seconds (the plan's, or the response's own) for a turn/interrupt. A
# `write` response can be `slow` (its command runs that long, an interrupt
# read while it runs) or `yield` (its cell returns "Script running" once its
# command ends, and then starts each command of `then` at once, as a cell
# that yielded runs on). `hook`: a Stop hook blocks the first final answer
# once, then waits `hook_latency` for a turn/interrupt. A final answer the
# hook doesn't block, or the plan's end, completes the turn. After a
# turn/interrupt it sends what codex-cli 0.177.1 sent (CAPTURE); to a turn
# already completed, the error it sent. Every client message is logged to
# FAKE_CODEX_LOG.
STAND_IN = r'''#!/usr/bin/env python3
import json, os, queue, sys, threading, time
from pathlib import Path
PLAN = json.loads(os.environ['FAKE_CODEX_PLAN'])
LOG = os.environ['FAKE_CODEX_LOG']
inbox = queue.Queue()
ABORTED = ('<turn_aborted>\nThe user interrupted the previous turn on purpose. Any running unified exec '
           'processes may still be running in the background. If any tools/commands were aborted, they may '
           'have partially executed.\n</turn_aborted>')

def reader():
    for line in sys.stdin:
        message = json.loads(line)
        with open(LOG, 'a') as log:
            log.write(json.dumps({'at': time.monotonic(), 'message': message}) + '\n')
        inbox.put(message)
    inbox.put(None)
threading.Thread(target=reader, daemon=True).start()

def emit(message):
    print(json.dumps(message), flush=True)

def note(method, **params):
    emit({'method': method, 'params': params})

state = {'thread': 'thread-root', 'turn': None, 'cwd': None, 'hooked': False}

def raw(item):
    note('rawResponseItem/completed', threadId=state['thread'], turnId=state['turn'], item=item)

def item(method, body):
    note(method, item=body, threadId=state['thread'], turnId=state['turn'])

def interrupt_within(seconds):
    """The id of a turn/interrupt read within seconds, else None."""
    deadline = time.monotonic() + seconds
    while True:
        try:
            message = inbox.get(timeout=max(0, deadline - time.monotonic()))
        except queue.Empty:
            return None
        if message is None:
            sys.exit(0)
        if message.get('method') == 'turn/interrupt':
            return message['id']
        raise SystemExit('stand-in: unexpected message during a turn: ' + json.dumps(message))

def end(status, interrupt=None, read_state=False):
    raw({'type': 'message', 'id': 'msg_aborted', 'role': 'user',
         'content': [{'type': 'input_text', 'text': ABORTED}]}) if interrupt is not None else None
    if read_state:
        note('thread/readState/changed', threadId=state['thread'])
    if interrupt is not None:
        emit({'id': interrupt, 'result': {}})
    note('thread/status/changed', threadId=state['thread'], status={'type': 'idle'})
    note('turn/completed', threadId=state['thread'], turn={'id': state['turn'], 'status': status, 'error': None,
                                                          'items': [], 'itemsView': 'notLoaded'})

def command(number, name):
    return {'type': 'commandExecution', 'id': 'exec-%s-%s' % (number, name),
            'command': "/bin/bash -lc 'echo %s > %s'" % (name, name), 'cwd': state['cwd'],
            'processId': '1', 'source': 'unifiedExecStartup', 'status': 'inProgress',
            'commandActions': [{'type': 'unknown', 'command': 'echo %s > %s' % (name, name)}],
            'aggregatedOutput': None, 'exitCode': None}

def run_command(number, name):
    started = command(number, name)
    item('item/started', started)
    return started

def finish_command(started, name):
    Path(state['cwd'], name).write_text(name + '\n')
    item('item/completed', {**started, 'status': 'completed', 'exitCode': 0, 'aggregatedOutput': ''})

def final(number, text):
    message = {'type': 'agentMessage', 'id': 'msg_%d' % number, 'text': text, 'phase': 'final_answer',
               'delivery': None, 'questions': None}
    item('item/started', {**message, 'text': ''})
    item('item/completed', message)
    raw({'type': 'message', 'id': 'msg_%d' % number, 'role': 'assistant', 'phase': 'final_answer',
         'status': 'completed', 'content': [{'type': 'output_text', 'text': text, 'annotations': []}]})
    note('rawResponse/completed', threadId=state['thread'], turnId=state['turn'], responseId='resp_%d' % number)

def hook():
    run = {'id': 'stop-run', 'eventName': 'stop', 'handlerType': 'command', 'executionMode': 'sync',
           'sourcePath': os.path.join(os.environ['CODEX_HOME'], 'hooks.json')}
    note('hook/started', threadId=state['thread'], turnId=state['turn'], run={**run, 'status': 'running'})
    note('hook/completed', threadId=state['thread'], turnId=state['turn'], run={**run, 'status': 'blocked'})
    stopped = interrupt_within(PLAN.get('hook_latency', 0.5))
    prompt = '<hook_prompt hook_run_id="stop:0">Continue.</hook_prompt>'
    raw({'type': 'message', 'id': 'msg_hook', 'role': 'user', 'content': [{'type': 'input_text', 'text': prompt}]})
    fragment = {'type': 'hookPrompt', 'id': 'msg_hook', 'fragments': [{'text': 'Continue.', 'hookRunId': 'stop:0'}]}
    item('item/started', fragment)
    item('item/completed', fragment)
    if stopped is not None:
        end('interrupted', stopped, read_state=True)
        return True
    return False

def turn():
    pending = None
    for number, response in enumerate(PLAN['responses'], 1):
        stopped = interrupt_within(response.get('latency', PLAN.get('latency', 0.5)))
        if stopped is not None:
            if pending:
                Path(state['cwd'], pending[1]).write_text(pending[1] + '\n')
            end('interrupted', stopped, read_state=number > 1 and 'text' in PLAN['responses'][number - 2])
            if pending:
                finish_command(*pending)
            return
        if pending:
            finish_command(*pending)
            pending = None
        if 'text' in response:
            final(number, response['text'])
            if PLAN.get('hook') and not state['hooked']:
                state['hooked'] = True
                if hook():
                    return
                continue
            stopped = interrupt_within(response['hold']) if response.get('hold') else None
            end('completed' if stopped is None else 'interrupted', stopped, read_state=True)
            return
        call = 'call_%d' % number
        raw({'type': 'custom_tool_call', 'id': 'ctc_%d' % number, 'status': 'completed', 'call_id': call,
             'name': 'exec', 'input': 'text(await tools.exec_command({cmd:"echo %s > %s"}))\n'
             % (response['write'], response['write'])})
        note('rawResponse/completed', threadId=state['thread'], turnId=state['turn'], responseId='resp_%d' % number)
        started = run_command(number, response['write'])
        if response.get('slow'):
            stopped = interrupt_within(response['slow'])
            if stopped is not None:
                Path(state['cwd'], response['write']).write_text(response['write'] + '\n')
                raw({'type': 'custom_tool_call_output', 'id': 'ctco_%d' % number, 'call_id': call,
                     'output': 'aborted by user after 0.2s'})
                end('interrupted', stopped)
                finish_command(started, response['write'])
                return
        if response.get('yield'):
            # Its command still runs: it ends at the next wait, or after the turn.
            raw({'type': 'custom_tool_call_output', 'id': 'ctco_%d' % number, 'call_id': call,
                 'output': 'Script running with cell ID %d\nWall time 0.3 seconds\nOutput:\n' % number})
            for name in response.get('then', []):
                finish_command(run_command(number, name), name)
            pending = (started, response['write'])
            continue
        finish_command(started, response['write'])
        raw({'type': 'custom_tool_call_output', 'id': 'ctco_%d' % number, 'call_id': call,
             'output': [{'type': 'input_text', 'text': 'Script completed\nWall time 0.0 seconds\nOutput:\n'}]})
    if pending:
        finish_command(*pending)
    end('completed')

while True:
    message = inbox.get()
    if message is None:
        break
    method, request = message.get('method'), message.get('id')
    if method == 'initialized':
        continue
    if method == 'initialize':
        emit({'id': request, 'result': {'userAgent': 'stand-in/0.177.1'}})
    elif method == 'thread/start':
        state['cwd'] = message['params']['cwd']
        emit({'id': request, 'result': {'thread': {'id': state['thread']}, 'model': 'gpt-test'}})
        note('thread/started', thread={'id': state['thread']})
    elif method == 'skills/list':
        emit({'id': request, 'result': {'data': [{'cwd': state['cwd'], 'errors': [], 'skills': []}]}})
    elif method == 'hooks/list':
        emit({'id': request, 'result': {'data': []}})
    elif method == 'turn/start':
        state['turn'] = 'turn-root'
        emit({'id': request, 'result': {'turn': {'id': state['turn'], 'status': 'inProgress', 'error': None,
                                                 'items': [], 'itemsView': 'notLoaded'}}})
        note('thread/status/changed', threadId=state['thread'], status={'type': 'active'})
        note('turn/started', threadId=state['thread'], turn={'id': state['turn'], 'status': 'inProgress'})
        turn()
    elif method == 'turn/interrupt':
        emit({'id': request, 'error': {'code': -32600, 'message': 'no active turn to interrupt'}})
    else:
        emit({'id': request, 'error': {'code': -32601, 'message': 'stand-in: no ' + method}})
'''

# The stand-in `claude`: as Claude Code 2.1.314 was measured at its limit
# (#167, Problem), each model response asks for one Write of a new file,
# file<k> for the kth; it runs N of them, N being --max-turns, sends no
# further request, and ends `error_max_turns`, is_error, with no result
# field, exit 1. FAKE_CLAUDE_TURNS (default 99) is how many responses the
# run would take on its own: fewer than N, and its last one, a final answer
# with no tool call, ends it `success` with that text.
CLAUDE = r'''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
sys.stdin.read()
with open(os.environ['FAKE_CLAUDE_LOG'], 'a') as log:
    log.write(json.dumps(sys.argv[1:]) + '\n')
limit = int(sys.argv[sys.argv.index('--max-turns') + 1])
own = int(os.environ.get('FAKE_CLAUDE_TURNS', '99'))
tools = sys.argv[sys.argv.index('--tools') + 1].split(',')
print(json.dumps({'type': 'system', 'subtype': 'init', 'model': 'claude-test', 'cwd': os.getcwd(),
                  'skills': [], 'plugins': [], 'mcp_servers': [], 'tools': tools}))
for turn in range(1, limit + 1):
    if turn == own:
        print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'num_turns': turn,
                          'result': 'Done in %d.' % turn}))
        sys.exit(0)
    Path('file%d' % turn).write_text('file%d\n' % turn)
print(json.dumps({'type': 'result', 'subtype': 'error_max_turns', 'is_error': True, 'num_turns': limit + 1}))
sys.exit(1)
'''

# The outcome check: files 1 to N, no file N+1, and no last message.
POST_CHECK = '''#!/usr/bin/env bash
fail=0
for i in $(seq 1 {n}); do
  if [ -f "file$i" ]; then echo "ok file$i"; else echo "FAIL file$i is missing"; fail=1; fi
done
if [ -e "file{after}" ]; then echo "FAIL file{after} was written"; fail=1; else echo "ok no file{after}"; fi
if [ -z "${{EVAL_LAST_MESSAGE+x}}" ]; then echo "ok no message"; else echo "FAIL a message was given"; fail=1; fi
exit $fail
'''


def make_case(root, n, name='limit', hook=False, graders=None, files=None):
    """A case made for these tests, in a repo of its own under root: its
    max_turns n, an outcome check (files 1 to `files`, n by default, and no
    more, and no last message) and a baseline prompt, and, with hook, a
    test-only plugin holding one Stop hook."""
    files = n if files is None else files
    skill = Path(root) / 'skills' / 'limit-skill'
    case = skill / 'tests' / 'evals' / name
    (case / 'graders').mkdir(parents=True)
    (skill / 'SKILL.md').write_text('---\nname: limit-skill\ndescription: Writes files.\n---\nWrite files.\n')
    meta = {'schema_version': '1.1', 'name': name}
    if hook:
        plugin = case / 'stop-hook'
        (plugin / '.claude-plugin').mkdir(parents=True)
        (plugin / '.claude-plugin/plugin.json').write_text('{"name": "stop-hook"}')
        (plugin / 'hooks').mkdir()
        (plugin / 'hooks/hooks.json').write_text(json.dumps({'hooks': {'Stop': [{'hooks': [
            {'type': 'command', 'command': 'true'}]}]}}))
        meta['plugins'] = ['../../..', 'stop-hook']
    (case / 'case.yaml').write_text(json.dumps(meta))
    (case / 'prompt.md').write_text(f'---\nmax_turns: {n}\n---\n/limit-skill write files\n')
    (case / 'baseline-prompt.md').write_text('Write files.\n')
    (case / 'post-check.sh').write_text(POST_CHECK.format(n=files, after=files + 1))
    for grader, text in (graders or {'wrote': '---\ntype: file_exists\npath: file1\n---\nfile1 exists.\n'}).items():
        (case / 'graders' / f'{grader}.md').write_text(text)
    return load_case(case, Path(root))


def signature(message):
    """What a message after turn/interrupt must match: its method, its
    item's type and role, a turn's status, a hook run's status, a reply's
    result and an error; ids, thread ids and text aside."""
    method = message.get('method')
    if not method:
        return ('error', message['error']) if 'error' in message else ('reply', message.get('result'))
    params = message.get('params', {})
    item = params.get('item') or {}
    result = [method]
    if item:
        result += [item.get('type'), item.get('role')]
    if method == 'turn/completed':
        result += [params['turn']['status'], params['turn'].get('error')]
    if method.startswith('hook/'):
        result.append(params['run']['status'])
    return tuple(result)


class NoJudge:
    """No grader of these cases needs a judge: none is ever asked."""
    def __init__(self, *args):
        pass

    def __getattr__(self, name):
        raise AssertionError('a judge was asked')


class StandIn(unittest.TestCase):
    """The stand-in app-server on PATH as `codex`, and a run through codex_app.one_run."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        bin_dir = self.temp / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'codex').write_text(STAND_IN)
        (bin_dir / 'codex').chmod(0o755)
        self.log = self.temp / 'codex.jsonl'
        self.machine = self.temp / 'machine-codex'
        self.machine.mkdir()
        (self.machine / 'auth.json').write_text('{}')
        self.env = {'PATH': f"{bin_dir}{os.pathsep}{os.environ['PATH']}", 'FAKE_CODEX_LOG': str(self.log),
                    'CODEX_HOME': str(self.machine), 'TMPDIR': str(self.temp)}
        self.runs = 0

    def run_codex(self, case, plan, complete=True, side='with'):
        """One run of case on the stand-in: its record and its wire."""
        self.runs += 1
        output = self.temp / f'out-{self.runs}'
        env = {**self.env, 'FAKE_CODEX_PLAN': json.dumps(plan)}
        # The stand-in lies under $TMPDIR, which a run without the skill
        # denies the real Codex; only its location is let through.
        with patch.dict(os.environ, env), patch('eval_runner.codex_app.shutil.which', return_value=None), \
                patch('eval_runner.codex_app.CodexJudge', NoJudge):
            record = codex_app.one_run(case, self.temp, output, 1, 'gpt-test', complete=complete,
                                       side=side if complete else None)
        wire = [json.loads(line) for line in (output / 'run-1/transport/wire.jsonl').read_text().splitlines()]
        return record, wire, output / 'run-1'

    def interrupts(self, wire):
        return [i for i, r in enumerate(wire) if r['direction'] == 'send'
                and r['message'].get('method') == 'turn/interrupt']

    def started_after(self, wire, index):
        """Each operation the stand-in started after wire index `index`."""
        return [r['message']['params']['item']['command'] for r in wire[index:] if r['direction'] == 'receive'
                and r['message'].get('method') == 'item/started'
                and r['message']['params']['item']['type'] == 'commandExecution']


def outputs(wire, call):
    return [i for i, r in enumerate(wire) if r['direction'] == 'receive'
            and r['message'].get('method') == 'rawResponseItem/completed'
            and r['message']['params']['item']['type'] == 'custom_tool_call_output'
            and r['message']['params']['item']['call_id'] == call]


class StoppedAtTheLimitTests(StandIn):
    """Acceptance 1: both vendors stop a complete-rate run at its max_turns."""

    def test_codex_is_interrupted_once_the_nth_responses_call_has_its_output(self):
        case = make_case(self.temp / 'repo', 2)
        plan = {'responses': [{'write': 'file1'}, {'write': 'file2'}, {'write': 'file3'}, {'text': 'All done.'}]}
        for side in ('with', 'without'):
            record, wire, root = self.run_codex(case, plan, side=side)
            self.assertEqual(record['status'], 'reached', Path(record['outcome'].get('log', '/dev/null')).read_text()
                             if record['outcome'].get('log') else record)
            self.assertEqual(record['outcome']['status'], 'reached')
            [interrupt] = self.interrupts(wire)
            self.assertEqual(wire[interrupt]['message']['params'], {'threadId': 'thread-root', 'turnId': 'turn-root'})
            [output] = outputs(wire, 'call_2')
            self.assertLess(output, interrupt)
            self.assertEqual(self.started_after(wire, output), [])
            self.assertEqual(sorted(p.name for p in (root / 'project').iterdir()), ['file1', 'file2'])
            evidence = json.loads((root / 'evidence.json').read_text())
            self.assertIsNone(evidence['last_message'])
            self.assertTrue(evidence['turn_limit']['stopped'])
            self.assertEqual(evidence['turn_limit']['late_operations'], [])
        # The stand-in got one turn/interrupt a run, for the root turn.
        sent = [json.loads(line)['message'] for line in self.log.read_text().splitlines()]
        self.assertEqual([m['params'] for m in sent if m.get('method') == 'turn/interrupt'],
                         [{'threadId': 'thread-root', 'turnId': 'turn-root'}] * 2)

    def test_claude_code_is_given_max_turns_and_reaches_the_outcome_at_it(self):
        case = make_case(self.temp / 'repo', 2)
        bin_dir = self.temp / 'claude-bin'
        bin_dir.mkdir()
        (bin_dir / 'claude').write_text(CLAUDE)
        (bin_dir / 'claude').chmod(0o755)
        log = self.temp / 'claude.jsonl'
        env = {'PATH': f"{bin_dir}{os.pathsep}{os.environ['PATH']}", 'FAKE_CLAUDE_LOG': str(log),
               'CLAUDE_CONFIG_DIR': str(self.temp / 'no-config')}
        for side in ('with', 'without'):
            with patch.dict(os.environ, env):
                record = claude_direct.one_run(case, self.temp, self.temp / f'claude-{side}', 1, None, side)
            self.assertEqual(record['status'], 'reached', record)
            self.assertEqual(record['outcome']['status'], 'reached')
            project = self.temp / f'claude-{side}' / 'run-1' / 'project'
            self.assertEqual(sorted(p.name for p in project.iterdir()), ['file1', 'file2'])
        for argv in map(json.loads, log.read_text().splitlines()):
            self.assertEqual(argv[argv.index('--max-turns') + 1], '2')


class LateOperationTests(StandIn):
    """Acceptance 2: an operation after the stop and before the turn ends."""

    def test_a_later_responses_call_that_started_makes_the_run_unable(self):
        case = make_case(self.temp / 'repo', 2)
        plan = {'responses': [{'write': 'file1'}, {'write': 'file2'},
                              {'write': 'file3', 'latency': 0, 'slow': 2}, {'text': 'All done.'}]}
        record, wire, root = self.run_codex(case, plan)
        self.assertEqual(record['status'], 'unable')
        self.assertEqual(record['outcome'], {'status': 'unable', 'reason': record['reason']})
        self.assertIn('A tool call after max_turns (2) started before the run stopped', record['reason'])
        self.assertIn('exec-3-file3', record['reason'])
        self.assertNotIn(OPERATOR, record['reason'])
        self.assertFalse((root / 'outcome').exists())
        [interrupt] = self.interrupts(wire)
        self.assertEqual(self.started_after(wire, outputs(wire, 'call_2')[0]), ["/bin/bash -lc 'echo file3 > file3'"])

    def test_a_yielded_cell_of_the_nth_response_starting_one_gets_its_outcome_check(self):
        case = make_case(self.temp / 'repo', 2)
        plan = {'responses': [{'write': 'file1'}, {'write': 'file2', 'yield': True, 'then': ['cell-note']},
                              {'write': 'file3'}, {'text': 'All done.'}]}
        record, wire, root = self.run_codex(case, plan)
        self.assertEqual(record['status'], 'reached', record)
        evidence = json.loads((root / 'evidence.json').read_text())
        self.assertEqual(evidence['turn_limit']['late_operations'], [])
        self.assertEqual([(o['operation'], o['cell'], o['response']) for o in evidence['turn_limit']['yielded_operations']],
                         [('exec-2-cell-note', 'call_2', 2)])
        # The cell's operation came after the stop, before the turn ended.
        [interrupt] = self.interrupts(wire)
        [output] = outputs(wire, 'call_2')
        self.assertEqual(self.started_after(wire, output), ["/bin/bash -lc 'echo cell-note > cell-note'"])

    def test_one_whose_cell_cant_be_told_makes_the_run_unable(self):
        case = make_case(self.temp / 'repo', 2)
        # Two cells yielded: the operation after the stop is either's.
        plan = {'responses': [{'write': 'file1', 'yield': True}, {'write': 'file2', 'yield': True, 'then': ['cell-note']},
                              {'write': 'file3'}, {'text': 'All done.'}]}
        record, wire, root = self.run_codex(case, plan)
        self.assertEqual(record['status'], 'unable')
        self.assertIn('exec-2-cell-note', record['reason'])
        self.assertNotIn(OPERATOR, record['reason'])
        evidence = json.loads((root / 'evidence.json').read_text())
        [late] = evidence['turn_limit']['late_operations']
        self.assertEqual(late['cells'], ['call_1', 'call_2'])


class NextResponseCompletesTests(StandIn):
    """Acceptance 3: the (N+1)th response, a final answer, ends the turn first."""

    def test_the_reply_to_the_interrupt_fails_nothing_and_the_check_has_no_message(self):
        case = make_case(self.temp / 'repo', 2)
        plan = {'responses': [{'write': 'file1'}, {'write': 'file2'}, {'text': 'Third answer.', 'latency': 0}]}
        record, wire, root = self.run_codex(case, plan)
        self.assertEqual(record['status'], 'reached', record)
        log = Path(record['outcome']['log']).read_text()
        self.assertIn('ok no message', log)
        [interrupt] = self.interrupts(wire)
        replies = [r['message'] for r in wire[interrupt:] if r['direction'] == 'receive'
                   and r['message'].get('id') == wire[interrupt]['message']['id']]
        self.assertEqual(replies, [{'id': wire[interrupt]['message']['id'],
                                    'error': {'code': -32600, 'message': 'no active turn to interrupt'}}])
        completed = [r['message']['params']['turn']['status'] for r in wire
                     if r['message'].get('method') == 'turn/completed']
        self.assertEqual(completed, ['completed'])
        process = json.loads((root / 'transport/process.json').read_text())
        self.assertIsNone(process['failure'])


class FollowRateTests(StandIn):
    """Acceptance 4 and 5 in the follow rate."""

    GRADERS = {
        'answered': '---\ntype: regex\ntarget: last_message\nmatch: contains\npattern: Done\n---\nIt says Done.\n',
        'wrote': '---\ntype: file_exists\npath: file1\n---\nfile1 exists.\n',
    }

    def test_a_run_stopped_at_the_limit_is_unable_with_the_keys_of_one_that_ends_on_its_own(self):
        case = make_case(self.temp / 'repo', 2, graders=self.GRADERS)
        stopped, wire, _ = self.run_codex(case, {'responses': [{'write': 'file1'}, {'write': 'file2'},
                                                               {'write': 'file3'}]}, complete=False)
        self.assertEqual(stopped['status'], 'unable')
        self.assertIn('Stopped at max_turns', stopped['reason'])
        self.assertNotIn(OPERATOR, stopped['reason'])
        self.assertEqual({j['status'] for j in stopped['judgments']}, {'unable'})
        self.assertEqual(len(self.interrupts(wire)), 1)
        # Its Nth response, a final answer no hook continues: no interrupt, graded as today.
        ended, wire, _ = self.run_codex(case, {'responses': [{'write': 'file1'}, {'text': 'Done.'}]}, complete=False)
        self.assertEqual(self.interrupts(wire), [])
        self.assertEqual(ended['status'], 'passed', ended)
        self.assertEqual(set(stopped), set(ended))

    def test_a_stop_hook_that_continues_the_nth_response_is_stopped(self):
        case = make_case(self.temp / 'repo', 2, hook=True, graders=self.GRADERS)
        record, wire, _ = self.run_codex(case, {'hook': True, 'responses': [
            {'write': 'file1'}, {'text': 'Done.'}, {'write': 'file3'}]}, complete=False)
        self.assertEqual(record['status'], 'unable')
        self.assertIn('Stopped at max_turns', record['reason'])
        [interrupt] = self.interrupts(wire)
        blocked = [i for i, r in enumerate(wire) if r['message'].get('method') == 'hook/completed']
        self.assertLess(blocked[0], interrupt)
        self.assertEqual(self.started_after(wire, blocked[0]), [])


class CompleteRateEndsTests(StandIn):
    """Acceptance 4 and 5 in the complete rate, on the side with the skill."""

    def test_a_run_whose_nth_response_ends_it_is_judged_as_today(self):
        case = make_case(self.temp / 'repo', 2)
        record, wire, root = self.run_codex(case, {'responses': [{'write': 'file1'}, {'text': 'Done.'}]})
        self.assertEqual(self.interrupts(wire), [])
        # The check reads the last message, as today: this one fails it.
        self.assertEqual(record['status'], 'missed')
        log = Path(record['outcome']['log']).read_text()
        self.assertIn('FAIL a message was given', log)
        self.assertEqual(json.loads((root / 'evidence.json').read_text())['last_message'], 'Done.')
        stopped, _, _ = self.run_codex(case, {'responses': [{'write': 'file1'}, {'write': 'file2'}, {'write': 'file3'}]})
        self.assertEqual(stopped['status'], 'reached')
        self.assertEqual(set(stopped), set(record))

    def test_a_stop_hook_that_continues_the_nth_response_is_stopped(self):
        # Its 3rd response is a final answer, which the Stop hook continues.
        case = make_case(self.temp / 'repo', 3, hook=True, files=2)
        record, wire, root = self.run_codex(case, {'hook': True, 'responses': [
            {'write': 'file1'}, {'write': 'file2'}, {'text': 'Done.'}, {'write': 'file3'}]})
        [interrupt] = self.interrupts(wire)
        blocked = [i for i, r in enumerate(wire) if r['message'].get('method') == 'hook/completed']
        self.assertLess(blocked[0], interrupt)
        self.assertEqual(self.started_after(wire, blocked[0]), [])
        self.assertEqual(sorted(p.name for p in (root / 'project').iterdir()), ['file1', 'file2'])
        self.assertEqual(record['status'], 'reached', record)
        self.assertIn('ok no message', Path(record['outcome']['log']).read_text())
        self.assertIsNone(json.loads((root / 'evidence.json').read_text())['last_message'])


class ClaudeRecordKeysTests(unittest.TestCase):
    """Acceptance 4 on Claude Code: a run at --max-turns has the keys of one that ends on its own."""

    def test_complete_rate(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            case = make_case(temp / 'repo', 2)
            bin_dir = temp / 'bin'
            bin_dir.mkdir()
            (bin_dir / 'claude').write_text(CLAUDE)
            (bin_dir / 'claude').chmod(0o755)
            env = {'PATH': f"{bin_dir}{os.pathsep}{os.environ['PATH']}", 'FAKE_CLAUDE_LOG': str(temp / 'log'),
                   'CLAUDE_CONFIG_DIR': str(temp / 'no-config')}
            with patch.dict(os.environ, env):
                stopped = claude_direct.one_run(case, temp, temp / 'stopped', 1, None, 'with')
            with patch.dict(os.environ, {**env, 'FAKE_CLAUDE_TURNS': '2'}):
                ended = claude_direct.one_run(case, temp, temp / 'ended', 1, None, 'with')
            self.assertEqual((stopped['status'], ended['status']), ('reached', 'missed'))
            self.assertEqual(set(stopped), set(ended))

    def test_follow_rate(self):
        with tempfile.TemporaryDirectory() as temp:
            temp = Path(temp)
            case = make_case(temp / 'repo', 2)
            results = {}
            for name, end in (('stopped', {'type': 'result', 'subtype': 'error_max_turns', 'is_error': True}),
                              ('ended', {'type': 'result', 'subtype': 'success', 'result': 'Done.'})):
                def fake_run(argv, cwd, output, timeout, env=None, stdin=None, end=end):
                    traces = Path(argv[argv.index('--output-dir') + 1])
                    traces.mkdir(parents=True)
                    trace = traces / 'with-0.jsonl'
                    trace.write_text(json.dumps({'type': 'system', 'subtype': 'init', 'model': 'claude-test'}) + '\n'
                                     + json.dumps(end) + '\n')
                    graders = [{'name': g['name'], 'passed': True, 'weight': 1, 'withOnly': False, 'scored': True,
                                'explanation': 'observed'} for g in case['graders']]
                    Path(argv[argv.index('--json') + 1]).write_text(json.dumps({'claudeVersion': '2.1.314', 'cases': [
                        {'name': case['path'].name, 'arms': {'with': [
                            {'score': 1, 'passed': True, 'error': None, 'durationSeconds': 1,
                             'tracePath': str(trace), 'graders': graders}]}}]}))
                    return {'returncode': 0, 'timeout': False}
                with patch.dict(os.environ, {'TMPDIR': str(temp)}), patch('eval_runner.claude.run', fake_run):
                    results[name] = claude.one_run(case, temp / 'repo', temp / name, 1, None)
            self.assertEqual(set(results['stopped']), set(results['ended']))


class CaptureTests(unittest.TestCase):
    """Acceptance 6: what the stand-in sends after a turn/interrupt is what
    codex-cli 0.177.1 sent, in each scenario the capture holds."""

    # Each captured scenario that sent an interrupt, as a stand-in plan, and
    # the message the interrupt goes at: (method, its item's type, call id).
    PLANS = {
        'in-flight': ({'responses': [{'write': 'file1'}, {'write': 'file2'}, {'write': 'file3', 'latency': 2}]},
                      ('rawResponseItem/completed', 'custom_tool_call_output', 'call_2')),
        'operation-running': ({'responses': [{'write': 'file1'}, {'write': 'file2'},
                                             {'write': 'file3', 'slow': 2}, {'text': 'done'}]},
                              ('item/started', 'commandExecution', 'exec-3-file3')),
        'after-completed': ({'responses': [{'write': 'file1'}, {'text': 'done'}]}, ('turn/completed', None, None)),
        'stop-hook': ({'hook': True, 'hook_latency': 2, 'responses': [{'text': 'first answer'}, {'text': 'again'}]},
                      ('hook/completed', None, None)),
        'yielded': ({'responses': [{'write': 'y1', 'yield': True}, {'write': 'y2', 'latency': 2}]},
                    ('rawResponseItem/completed', 'custom_tool_call_output', 'call_1')),
        'next-completes': ({'responses': [{'write': 'file1'}, {'write': 'file2'},
                                          {'text': 'third answer', 'hold': 2}]},
                           ('rawResponse/completed', None, 'resp_3')),
    }

    def test_the_capture_holds_what_the_measurement_covers(self):
        capture = json.loads(CAPTURE.read_text())
        self.assertEqual(capture['cli'], 'codex-cli 0.177.1')
        self.assertEqual(set(capture['scenarios']), set(self.PLANS) | {'yielded-no-interrupt'})
        for name, scenario in capture['scenarios'].items():
            ends = [r['message']['params']['turn']['status'] for r in scenario['wire']
                    if r['message'].get('method') == 'turn/completed']
            self.assertEqual(ends, ['completed'] if name in ('after-completed', 'yielded-no-interrupt')
                             else ['interrupted'], name)
        # A command already running when the interrupt went still completed.
        running = capture['scenarios']['operation-running']
        self.assertEqual(running['files'], ['file1', 'file2', 'file3'])
        # No model request after the stop when it went while one was in flight.
        self.assertEqual(capture['scenarios']['in-flight']['model_requests'], 2)

    def test_the_stand_ins_messages_after_an_interrupt_are_the_captures(self):
        capture = json.loads(CAPTURE.read_text())
        for name, (plan, trigger) in self.PLANS.items():
            with self.subTest(name), tempfile.TemporaryDirectory() as temp:
                captured = capture['scenarios'][name]['wire']
                at = next(i for i, r in enumerate(captured) if r['message'].get('method') == 'turn/interrupt')
                want = [signature(r['message']) for r in captured[at + 1:]]
                got = self.drive(Path(temp), plan, trigger)
                self.assertEqual(got, want)

    def drive(self, temp, plan, trigger):
        """The stand-in's messages after the turn/interrupt a client sends
        at trigger, until it has sent nothing for a second."""
        bin_dir = temp / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'codex').write_text(STAND_IN)
        project = temp / 'project'
        project.mkdir()
        env = {**os.environ, 'FAKE_CODEX_PLAN': json.dumps(plan), 'FAKE_CODEX_LOG': str(temp / 'log'),
               'CODEX_HOME': str(temp)}
        process = subprocess.Popen([sys.executable, str(bin_dir / 'codex')], cwd=project, env=env, text=True,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.kill)
        received = []
        lock = threading.Condition()

        def read():
            for line in process.stdout:
                with lock:
                    received.append(json.loads(line))
                    lock.notify_all()
        threading.Thread(target=read, daemon=True).start()

        def send(message):
            process.stdin.write(json.dumps(message) + '\n')
            process.stdin.flush()

        def matches(m):
            method, kind, ident = trigger
            if m.get('method') != method:
                return False
            params = m.get('params', {})
            item = params.get('item') or {}
            if kind and item.get('type') != kind:
                return False
            return not ident or ident in (item.get('call_id'), item.get('id'), params.get('responseId'))
        send({'id': 1, 'method': 'initialize', 'params': {}})
        send({'id': 2, 'method': 'thread/start', 'params': {'cwd': str(project)}})
        send({'id': 3, 'method': 'turn/start', 'params': {'threadId': 'thread-root', 'input': []}})
        deadline = time.monotonic() + 10
        with lock:
            while not any(matches(m) for m in received):
                self.assertTrue(lock.wait(max(0, deadline - time.monotonic())), 'the trigger never came')
            at = next(i for i, m in enumerate(received) if matches(m)) + 1
        send({'id': 4, 'method': 'turn/interrupt', 'params': {'threadId': 'thread-root', 'turnId': 'turn-root'}})
        while True:
            with lock:
                count = len(received)
                lock.wait(1)
                if len(received) == count:
                    break
        process.stdin.close()
        process.wait(5)
        return [signature(m) for m in received[at:]]


class TurnLimitTests(unittest.TestCase):
    """The counting alone, on messages made up for it."""

    def raw(self, item):
        return {'method': 'rawResponseItem/completed', 'params': {'threadId': 'root', 'item': item}}

    def test_a_child_threads_responses_dont_count(self):
        limit = TurnLimit('root', 1)
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'child', 'responseId': 'c1'}})
        self.assertEqual(limit.responses, 0)
        limit.observe(self.raw({'type': 'custom_tool_call', 'call_id': 'a', 'name': 'exec'}))
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'responseId': 'r1'}})
        self.assertFalse(limit.due)
        limit.observe(self.raw({'type': 'custom_tool_call_output', 'call_id': 'a', 'output': 'Script completed'}))
        self.assertTrue(limit.due)

    def test_a_turns_replay_counts_that_turns_responses_alone(self):
        # A suite case's turns on one thread, each with its own max_turns.
        wire = [{'direction': 'receive', 'message': m} for m in (
            {'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'turnId': 't1'}},
            {'method': 'turn/completed', 'params': {'threadId': 'root', 'turn': {'id': 't1', 'status': 'completed'}}},
            {'method': 'rawResponseItem/completed', 'params': {'threadId': 'root', 'turnId': 't2',
             'item': {'type': 'custom_tool_call', 'call_id': 'a', 'name': 'exec'}}},
            {'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'turnId': 't2'}},
            {'method': 'rawResponseItem/completed', 'params': {'threadId': 'root', 'turnId': 't2',
             'item': {'type': 'custom_tool_call_output', 'call_id': 'a', 'output': 'Script completed'}}})]
        first, second = (TurnLimit.replay(wire, 'root', 1, t) for t in ('t1', 't2'))
        self.assertEqual((first.responses, first.due, first.ended), (1, False, True))
        self.assertEqual((second.responses, second.due, second.ended), (1, True, False))

    def test_every_call_of_the_nth_response_ends_before_the_stop(self):
        limit = TurnLimit('root', 1)
        for call in ('a', 'b'):
            limit.observe(self.raw({'type': 'custom_tool_call', 'call_id': call, 'name': 'exec'}))
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'responseId': 'r1'}})
        limit.observe(self.raw({'type': 'custom_tool_call_output', 'call_id': 'b', 'output': 'Script completed'}))
        self.assertFalse(limit.due)
        limit.observe(self.raw({'type': 'custom_tool_call_output', 'call_id': 'a', 'output': 'Script completed'}))
        self.assertTrue(limit.due)

    def test_a_final_answer_stops_only_when_a_hook_continues_it(self):
        limit = TurnLimit('root', 1)
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'responseId': 'r1'}})
        self.assertFalse(limit.due)
        limit.observe({'method': 'hook/completed', 'params': {'threadId': 'root', 'run': {'status': 'completed'}}})
        self.assertFalse(limit.due)
        limit.observe({'method': 'hook/completed', 'params': {'threadId': 'root', 'run': {'status': 'blocked'}}})
        self.assertTrue(limit.due)

    def test_a_yielded_cell_a_wait_saw_finish_is_no_longer_a_candidate(self):
        limit = TurnLimit('root', 2)
        limit.observe(self.raw({'type': 'custom_tool_call', 'call_id': 'a', 'name': 'exec'}))
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'responseId': 'r1'}})
        limit.observe(self.raw({'type': 'custom_tool_call_output', 'call_id': 'a',
                                'output': 'Script running with cell ID 7\nWall time 0.3 seconds\nOutput:\n'}))
        limit.observe(self.raw({'type': 'custom_tool_call', 'call_id': 'b', 'name': 'exec'}))
        limit.observe(self.raw({'type': 'function_call', 'call_id': 'w', 'name': 'wait',
                                'arguments': '{"cell_id": "7"}'}))
        limit.observe({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'responseId': 'r2'}})
        limit.observe(self.raw({'type': 'function_call_output', 'call_id': 'w', 'output': 'Script completed\n'}))
        limit.observe(self.raw({'type': 'custom_tool_call_output', 'call_id': 'b',
                                'output': 'Script running with cell ID 8\n'}))
        self.assertTrue(limit.due)
        # Only cell 8, of the 2nd response, may start an operation now.
        limit.observe({'method': 'item/started', 'params': {'threadId': 'root',
                                                           'item': {'type': 'commandExecution', 'id': 'op'}}})
        self.assertEqual((limit.late, [y['cell'] for y in limit.yielded]), ([], ['b']))


if __name__ == '__main__':
    unittest.main()
