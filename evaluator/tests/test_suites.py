"""A suite's cases: a set of skills measured together, in the complete rate alone.

A suite case, suites/<name>/tests/evals/<case>/, loads two or more skills and
sends its side with the skills several user turns in one session: prompt.md's
turn, then each of its turns/ in order. Offline, on the committed fixture
repo under fixtures/suite-repo/ (two stand-in skills, one of them with a
complete rate case, and a suite whose case has three turns), copied into a
temp dir for each test so a test can change it:

- for Claude Code, a stand-in `claude` on PATH that keeps a session per id
  under its HOME, answers each turn with a result, and reports, as Claude
  Code does on a resumed process, the session's modelUsage so far;
- for Codex, a stand-in app-server process, spoken to by the evaluator's own
  AppServer, that answers skills/list, runs each turn/start on the thread it
  names and reports each turn's usage once.

Each run appends a line a turn to turns.txt; the case's outcome check wants
three.
"""
import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import claude, claude_direct, codex_app, core, outcome, runner
from eval_runner.complete import CompleteRate
from eval_runner.follow import FollowRate, SUITE_REASON

REPO = Path(__file__).resolve().parents[2]
FIXTURE = Path(__file__).resolve().parent / 'fixtures' / 'suite-repo'
SUITE_CASE = 'suites/fixture-suite/tests/evals/three-turns'
SKILL_CASE = 'skills/fixture-skill-a/tests/evals/writes-the-note'
TURNS = ['/fixture-skill-a first turn', 'second turn, in plain words', '/fixture-skill-a third turn']
sys.path.insert(0, str(REPO / 'bench'))
import bench  # noqa: E402

# The stand-in `claude`. It records each call, argv and stdin, and acts as
# FAKE_TURNS says for the call's turn, counted per session: `ok` (the
# default) appends a line to turns.txt and ends cleanly; `max_turns` and
# `max_tokens` append one and end other than cleanly; `sleep:<s>` sleeps,
# then as ok; `skill` lists a skill beyond the case's in its init event;
# `touch` also changes the file FAKE_TOUCH names. Turn 1 starts a session,
# its id in the init event; a call with --resume <id> continues it. A
# resumed turn's modelUsage holds the session's tokens so far, as Claude
# Code 2.1.347's did (issue #166), its usage its own.
STAND_IN = r'''#!/usr/bin/env python3
import json, os, sys, time, uuid
from pathlib import Path
argv = sys.argv[1:]
prompt = sys.stdin.read()
home = Path(os.environ['HOME'])
with open(os.environ['FAKE_CLAUDE_LOG'], 'a') as log:
    log.write(json.dumps({'argv': argv, 'stdin': prompt, 'cwd': os.getcwd(),
                          'home_files': sorted(str(p.relative_to(home)) for p in home.rglob('*') if p.is_file())}) + '\n')
without = '--disable-slash-commands' in argv
session = argv[argv.index('--resume') + 1] if '--resume' in argv else str(uuid.uuid4())
store = home / 'sessions' / (session + '.json')
store.parent.mkdir(parents=True, exist_ok=True)
state = json.loads(store.read_text()) if store.exists() else {'turns': 0, 'output': 0}
state['turns'] += 1
number = state['turns']
mode = json.loads(os.environ.get('FAKE_TURNS', '{}')).get(str(number), 'ok')
if mode.startswith('sleep:'):
    time.sleep(float(mode.split(':')[1]))
model = argv[argv.index('--model') + 1] if '--model' in argv else 'claude-default'
init = {'type': 'system', 'subtype': 'init', 'session_id': session, 'model': model, 'cwd': os.getcwd(),
        'skills': ['fixture-skill-a', 'fixture-skill-b'] if not without else [], 'plugins': [], 'mcp_servers': [],
        'tools': ['Task', 'Bash', 'Edit', 'Write'] + ([] if without else ['Skill'])}
if mode == 'skill':
    init['skills'].append('elsewhere')
print(json.dumps(init), flush=True)
with open('turns.txt', 'a') as f:
    f.write((prompt.strip() + '\n') * (3 if without else 1))
if mode == 'touch':
    Path(os.environ['FAKE_TOUCH']).write_text('changed during the run\n')
state['output'] += 10 * number
store.write_text(json.dumps(state))
result = {'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn',
          'result': 'reply to: ' + prompt.strip(),
          'usage': {'input_tokens': 5, 'output_tokens': 10 * number},
          'modelUsage': {model: {'inputTokens': 100 * number, 'outputTokens': state['output']}}}
if mode == 'max_turns':
    result.update(subtype='error_max_turns', is_error=True, stop_reason=None)
if mode == 'max_tokens':
    result.update(stop_reason='max_tokens')
print(json.dumps({'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn',
                  'parent_tool_use_id': 'toolu_sub', 'result': 'a subagent'}))
print(json.dumps(result))
'''

# The stand-in Codex app-server, run by the evaluator's AppServer. It logs
# each request it gets, and acts as FAKE_CODEX says for the turn/start of
# each turn: `ok` (the default) appends a line to turns.txt in its working
# directory and completes; `fail` completes the turn as failed; `sleep:<s>`
# sleeps, then as ok; `skill` makes the next skills/list name a skill beyond
# the case's; `limit` answers with a model response that runs one call, its
# output, and a final answer, then leaves the turn open until a turn/interrupt
# ends it `interrupted`, as the app-server does a turn stopped at max_turns
# set to 1. Each turn reports its own usage once.
APP_SERVER = r'''#!/usr/bin/env python3
import json, os, sys, time
from pathlib import Path
modes = json.loads(os.environ.get('FAKE_CODEX', '{}'))
log = open(os.environ['FAKE_CODEX_LOG'], 'a')
turns = 0
extra = False
stopping = None
home = os.environ['CODEX_HOME']
def emit(v):
    print(json.dumps(v), flush=True)
for line in sys.stdin:
    request = json.loads(line)
    method = request.get('method')
    log.write(json.dumps({'method': method, 'params': request.get('params')}) + '\n'); log.flush()
    if method == 'initialized' or method is None:
        continue
    rid = request['id']
    if method == 'initialize':
        emit({'id': rid, 'result': {'userAgent': 'fake'}})
    elif method == 'thread/start':
        emit({'id': rid, 'result': {'thread': {'id': 'root'}, 'model': 'gpt-fake'}})
    elif method == 'hooks/list':
        emit({'id': rid, 'result': {'data': []}})
    elif method == 'skills/list':
        skills = [{'name': 'imagegen', 'path': home + '/skills/.system/imagegen/SKILL.md'}]
        skills += [{'name': n, 'path': home + '/skills/' + n + '/SKILL.md'} for n in ('fixture-skill-a', 'fixture-skill-b')
                   if os.path.isdir(home + '/skills/' + n)]
        if extra:
            skills.append({'name': 'elsewhere', 'path': '/elsewhere/SKILL.md'})
        emit({'id': rid, 'result': {'data': [{'cwd': request['params']['cwds'][0], 'skills': skills, 'errors': []}]}})
    elif method == 'turn/start':
        turns += 1
        mode = modes.get(str(turns), 'ok')
        tid = 'turn-%d' % turns
        emit({'id': rid, 'result': {'turn': {'id': tid}}})
        if mode.startswith('sleep:'):
            time.sleep(float(mode.split(':')[1]))
        text = request['params']['input'][0]['text']
        with open('turns.txt', 'a') as f:
            # The baseline prompt, the side without the skills' one turn, asks for all three lines.
            f.write((text + '\n') * (3 if text.startswith('Write turns.txt') else 1))
        if mode == 'limit':
            for item in ({'type': 'function_call', 'name': 'wait', 'call_id': 'c1', 'arguments': '{}'},
                         {'type': 'function_call_output', 'call_id': 'c1', 'output': 'done'}):
                emit({'method': 'rawResponseItem/completed', 'params': {'threadId': 'root', 'turnId': tid, 'item': item}})
        emit({'method': 'rawResponse/completed', 'params': {'threadId': 'root', 'turnId': tid,
              'usage': {'inputTokens': 100, 'cachedInputTokens': 10, 'outputTokens': 7 * turns}}})
        emit({'method': 'item/completed', 'params': {'threadId': 'root', 'turnId': tid,
              'item': {'type': 'agentMessage', 'phase': 'final_answer', 'text': 'reply to: ' + text}}})
        if mode == 'limit':
            stopping = tid
            continue
        status = 'failed' if mode == 'fail' else 'completed'
        emit({'method': 'turn/completed', 'params': {'threadId': 'root', 'turn': {'id': tid, 'status': status,
              'error': {'message': 'failed'} if status == 'failed' else None}}})
        if mode == 'skill':
            extra = True
    elif method == 'turn/interrupt' and stopping:
        emit({'id': rid, 'result': {}})
        emit({'method': 'turn/completed', 'params': {'threadId': 'root', 'turn': {'id': stopping,
              'status': 'interrupted', 'error': None}}})
        stopping = None
    else:
        emit({'id': rid, 'result': {}})
'''


def last_reply(wire, *_):
    """The run's evidence as the stand-in's wire gives it: its last message,
    the last final answer on the root thread."""
    texts = [r['message']['params']['item']['text'] for r in wire
             if r.get('direction') == 'receive' and r['message'].get('method') == 'item/completed']
    return {'complete': True, 'limitations': [], 'last_message': texts[-1] if texts else None}


class SuiteTestCase(unittest.TestCase):
    """A copy of the fixture repo, the stand-ins on PATH, and runs of the
    complete rate on it."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.temp = Path(temp.name)
        self.repo = self.temp / 'repo'
        shutil.copytree(FIXTURE, self.repo)
        # A repository of its own: the evaluators record its commit.
        git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-C', str(self.repo)]
        subprocess.run([*git, 'init', '-q'], check=True)
        subprocess.run([*git, 'add', '-A'], check=True)
        subprocess.run([*git, 'commit', '-qm', 'fixture'], check=True)
        bin_dir = self.temp / 'bin'
        bin_dir.mkdir()
        (bin_dir / 'claude').write_text(STAND_IN)
        (bin_dir / 'codex').write_text(APP_SERVER)
        for name in ('claude', 'codex'):
            (bin_dir / name).chmod(0o755)
        self.log = self.temp / 'claude.jsonl'
        self.codex_log = self.temp / 'codex.jsonl'
        self.codex_home = self.temp / 'machine-codex'
        self.codex_home.mkdir()
        self.env = {'PATH': f"{bin_dir}{os.pathsep}{os.environ['PATH']}", 'FAKE_CLAUDE_LOG': str(self.log),
                    'FAKE_CODEX_LOG': str(self.codex_log), 'CODEX_HOME': str(self.codex_home),
                    'CLAUDE_CONFIG_DIR': str(self.temp / 'machine-claude'), 'TMPDIR': str(self.temp)}
        self.messages = []
        self.check_delay = 0

    def settings(self, **changes):
        """Change the suite case's settings block."""
        prompt = self.repo / SUITE_CASE / 'prompt.md'
        text = prompt.read_text()
        for key, value in changes.items():
            text = re.sub(rf'^{key}: .*$', f'{key}: {value}', text, flags=re.M)
        prompt.write_text(text)

    def evaluate(self, rate, argv, vendor='claude', **env):
        """Run an evaluator on the repo copy: (exit status, its report, the
        stand-in claude's calls, the output directory)."""
        output = self.temp / f'out-{len(list(self.temp.glob("out-*")))}'
        printed = io.StringIO()
        real_check = outcome.check

        def check(project, post_check, destination, message=None):
            self.messages.append(message)
            checked = real_check(project, post_check, destination, message)
            time.sleep(self.check_delay)
            return checked

        version = {'claude': '2.1.314 (Claude Code)', 'codex': 'codex-cli 0.177.1'}[vendor]
        with patch.dict(os.environ, {**self.env, **env}), patch('eval_runner.runner.REPO', self.repo), \
                patch('eval_runner.runner.version', return_value=version), \
                patch('eval_runner.outcome.check', side_effect=check), \
                patch('eval_runner.codex_app.transform', side_effect=last_reply), \
                patch('eval_runner.codex_app.shutil.which', return_value=None), \
                contextlib.redirect_stdout(printed):
            rc = runner.main(rate, [*argv, '--vendor', vendor, *(['--output', output.name] if '--catalog' not in argv else [])])
        calls = [json.loads(l) for l in self.log.read_text().splitlines()] if self.log.exists() else []
        self.log.unlink(missing_ok=True)
        report = json.loads(printed.getvalue().splitlines()[-1]) if '--catalog' in argv \
            else json.loads((output / 'report.json').read_text())
        return rc, report, calls, output

    def complete(self, selection=SUITE_CASE, vendor='claude', runs=1, **env):
        return self.evaluate(CompleteRate(), [selection, '--runs', str(runs), '--model', 'm'], vendor, **env)

    def slow_ends(self, seconds):
        """Make the suite case's scaffold, and each outcome check, take
        seconds longer: a run's duration that spans both is at least twice
        that, one over the turns alone or the check alone is less."""
        scaffold = self.repo / SUITE_CASE / 'place-files.sh'
        scaffold.write_text(scaffold.read_text() + f'sleep {seconds}\n')
        git = ['git', '-c', 'user.name=t', '-c', 'user.email=t@t', '-C', str(self.repo)]
        subprocess.run([*git, 'commit', '-qam', 'slow scaffold'], check=True)
        self.check_delay = seconds

    def assert_spans_scaffold_to_check(self, run, seconds):
        self.assertIsInstance(run['duration_seconds'], float)
        self.assertGreaterEqual(run['duration_seconds'], 2 * seconds)

    def codex_calls(self):
        calls = [json.loads(l) for l in self.codex_log.read_text().splitlines()] if self.codex_log.exists() else []
        self.codex_log.unlink(missing_ok=True)
        return calls


def flag(argv, name):
    return argv[argv.index(name) + 1] if name in argv else None


class ClaudeTurnsTests(SuiteTestCase):
    def test_three_turns_go_to_one_session_and_the_check_reads_the_last(self):
        rc, report, calls, out = self.complete()
        [case] = report['cases']
        self.assertEqual((case['id'], case['suite']), ('fixture-suite/three-turns', 'fixture-suite'))
        without, *turns = calls
        # Without the skill: baseline-prompt.md, once, no skill, as a skill case's side without it.
        self.assertEqual(without['stdin'].strip(), (self.repo / SUITE_CASE / 'baseline-prompt.md').read_text().strip())
        self.assertIn('--disable-slash-commands', without['argv'])
        self.assertIn('--no-session-persistence', without['argv'])
        self.assertIsNone(flag(without['argv'], '--resume'))
        self.assertNotIn('.claude/skills/fixture-skill-a/SKILL.md', without['home_files'])
        # With the skills: the three turns in order, the first starting the
        # session, the next two resuming it in the same HOME and project.
        self.assertEqual([c['stdin'].strip() for c in turns], TURNS)
        self.assertEqual([flag(c['argv'], '--resume') for c in turns][0], None)
        sessions = {flag(c['argv'], '--resume') for c in turns[1:]}
        self.assertEqual(len(sessions), 1)
        session = sessions.pop()
        trace = json.loads(Path(case['with']['runs'][0]['turns'][0]['trace']).read_text().splitlines()[0])
        self.assertEqual(trace['session_id'], session)
        for c in turns:
            self.assertNotIn('--no-session-persistence', c['argv'])
            self.assertNotIn('--disable-slash-commands', c['argv'])
            self.assertEqual(c['cwd'], turns[0]['cwd'])
            self.assertIn('.claude/skills/fixture-skill-a/SKILL.md', c['home_files'])
            self.assertIn('.claude/skills/fixture-skill-b/SKILL.md', c['home_files'])
            self.assertEqual(flag(c['argv'], '--max-turns'), '5')
        # The outcome check ran on the final tree, given the third turn's message.
        run = case['with']['runs'][0]
        self.assertEqual(run['outcome']['status'], 'reached')
        self.assertEqual(self.messages[-1], 'reply to: /fixture-skill-a third turn')
        self.assertEqual(case['without']['runs'][0]['outcome']['status'], 'reached')
        self.assertEqual(rc, 0)

    def test_a_skill_beyond_the_cases_at_the_second_turn_makes_the_run_unable(self):
        rc, report, calls, _ = self.complete(FAKE_TURNS=json.dumps({'2': 'skill'}))
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual(run['status'], 'unable')
        self.assertIn('skills: elsewhere', run['reason'])
        self.assertEqual(len(calls), 3)  # without, then turns 1 and 2: turn 3 never sent
        self.assertNotIn('log', run['outcome'])
        self.assertEqual(len(run['turns']), 2)

    def test_a_turn_that_times_out_makes_the_run_unable(self):
        self.settings(timeout_seconds=2)
        rc, report, calls, _ = self.complete(FAKE_TURNS=json.dumps({'2': 'sleep:5'}))
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual((run['status'], run['reason']), ('unable', 'Timed out after 2 seconds'))
        self.assertEqual(run['outcome'], {'status': 'unable', 'reason': 'Timed out after 2 seconds'})
        self.assertEqual(len(calls), 3)
        self.assertEqual(rc, 2)

    def test_the_turns_together_past_the_budget_make_the_run_unable(self):
        # 1.5 seconds a turn, under 4 seconds each, past it together.
        self.settings(timeout_seconds=4)
        rc, report, calls, _ = self.complete(FAKE_TURNS=json.dumps({str(n): 'sleep:1.5' for n in (1, 2, 3)}))
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual((run['status'], run['reason']), ('unable', 'Timed out after 4 seconds'))
        self.assertEqual(len(calls), 4)
        self.assertEqual(rc, 2)

    def test_a_turn_ending_at_max_turns_or_cut_off_ends_the_run_and_the_check_runs(self):
        for mode in ('max_turns', 'max_tokens'):
            with self.subTest(mode=mode):
                self.messages = []
                rc, report, calls, _ = self.complete(FAKE_TURNS=json.dumps({'2': mode}))
                run = report['cases'][0]['with']['runs'][0]
                # Two lines, not three: the tree as it stood, checked, missed.
                self.assertEqual(run['outcome']['status'], 'missed')
                self.assertEqual(len(calls), 3)
                self.assertEqual(len(run['turns']), 2)
                self.assertEqual(self.messages[-1], 'reply to: second turn, in plain words')

    def test_a_multi_turn_runs_record(self):
        rc, report, _, out = self.complete()
        run = report['cases'][0]['with']['runs'][0]
        # The last turn's modelUsage holds every turn's: the run's tokens, never a sum.
        self.assertEqual(run['usage'], {'input_tokens': 300, 'cached_input_tokens': 0, 'output_tokens': 60})
        self.assertEqual(run['execution_model'], 'm')
        self.assertIsInstance(run['duration_seconds'], float)
        self.assertNotIn('trace', run)
        self.assertNotIn('process', run)
        self.assertEqual(len(run['turns']), 3)
        for turn, text in zip(run['turns'], TURNS):
            self.assertEqual(Path(turn['prompt']).read_text(), text)
            self.assertTrue(Path(turn['trace']).is_file())
            self.assertTrue((Path(turn['process']) / 'process.json').is_file())
        without = report['cases'][0]['without']['runs'][0]
        self.assertNotIn('turns', without)
        self.assertIn('trace', without)
        # A skill case's run has no turns.
        rc, report, _, _ = self.complete(SKILL_CASE)
        for side in ('without', 'with'):
            run = report['cases'][0][side]['runs'][0]
            self.assertNotIn('turns', run)
            self.assertIn('trace', run)
        self.assertIsNone(report['cases'][0]['suite'])

    def test_a_multi_turn_runs_duration_spans_the_scaffold_to_the_outcome_check(self):
        self.slow_ends(1)
        rc, report, calls, _ = self.complete()
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual(len(run['turns']), 3)
        self.assert_spans_scaffold_to_check(run, 1)

    def test_no_outcome_check_reaches_any_run(self):
        rc, report, calls, out = self.complete()
        texts = {(self.repo / SUITE_CASE / 'post-check.sh').read_bytes()}
        found = [p for p in out.rglob('*') if p.is_file() and (p.name.startswith('post-check') or p.read_bytes() in texts)]
        self.assertEqual(found, [])
        for c in calls:
            self.assertFalse(any('post-check' in f for f in c['home_files']))


class CodexTurnsTests(SuiteTestCase):
    def test_three_turns_on_one_thread_slash_as_dollar(self):
        rc, report, _, out = self.complete(vendor='codex')
        calls = self.codex_calls()
        starts = [c for c in calls if c['method'] == 'turn/start']
        self.assertEqual([s['params']['input'][0]['text'] for s in starts],
                         [(self.repo / SUITE_CASE / 'baseline-prompt.md').read_text().strip(),
                          '$fixture-skill-a first turn', 'second turn, in plain words', '$fixture-skill-a third turn'])
        # One thread a side: the side with the skills sends its three turns on it.
        self.assertEqual([c['method'] for c in calls].count('thread/start'), 2)
        self.assertEqual({s['params']['threadId'] for s in starts}, {'root'})
        # skills/list, with forceReload, before each of the suite case's turns.
        methods = [c['method'] for c in calls if c['method'] in ('skills/list', 'turn/start')]
        self.assertEqual(methods, ['skills/list', 'turn/start'] + ['skills/list', 'turn/start'] * 3)
        self.assertTrue(all(c['params']['forceReload'] for c in calls if c['method'] == 'skills/list'))
        case = report['cases'][0]
        run = case['with']['runs'][0]
        self.assertEqual(run['outcome']['status'], 'reached')
        self.assertEqual(self.messages[-1], 'reply to: $fixture-skill-a third turn')
        self.assertEqual(case['without']['runs'][0]['outcome']['status'], 'reached')
        self.assertEqual(rc, 0)

    def test_a_multi_turn_runs_record(self):
        rc, report, _, _ = self.complete(vendor='codex')
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual([Path(t['prompt']).read_text() for t in run['turns']],
                         ['$fixture-skill-a first turn', 'second turn, in plain words', '$fixture-skill-a third turn'])
        self.assertEqual([t['turn'] for t in run['turns']], ['turn-1', 'turn-2', 'turn-3'])
        # The one wire log holds every turn's usage: each counted once.
        self.assertEqual(run['usage'], {'input_tokens': 300, 'cached_input_tokens': 30, 'output_tokens': 42})
        self.assertIsInstance(run['duration_seconds'], float)
        self.assertNotIn('turns', report['cases'][0]['without']['runs'][0])
        rc, report, _, _ = self.complete(SKILL_CASE, vendor='codex')
        for side in ('without', 'with'):
            self.assertNotIn('turns', report['cases'][0][side]['runs'][0])

    def test_a_multi_turn_runs_duration_spans_the_scaffold_to_the_outcome_check(self):
        self.slow_ends(1)
        rc, report, _, _ = self.complete(vendor='codex')
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual(len(run['turns']), 3)
        self.assert_spans_scaffold_to_check(run, 1)

    def test_a_skill_beyond_the_cases_before_the_second_turn_makes_the_run_unable(self):
        rc, report, _, _ = self.complete(vendor='codex', FAKE_CODEX=json.dumps({'1': 'skill'}))
        calls = self.codex_calls()
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual(run['status'], 'unable')
        self.assertIn('before turn 2', run['reason'])
        self.assertIn('elsewhere', run['reason'])
        # The without side's one turn, then the suite case's first: the second never sent.
        self.assertEqual([c['method'] for c in calls].count('turn/start'), 2)
        self.assertEqual(len(run['turns']), 1)

    def test_a_turn_that_doesnt_complete_or_times_out_makes_the_run_unable(self):
        rc, report, _, _ = self.complete(vendor='codex', FAKE_CODEX=json.dumps({'3': 'fail'}))
        calls = self.codex_calls()
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual(run['status'], 'unable')
        self.assertIn('Codex turn did not complete successfully', run['reason'])
        self.assertNotIn('log', run['outcome'])
        # The side without: 1 turn; with: turns 1 and 2 complete, 3 fails.
        self.assertEqual([c['method'] for c in calls].count('turn/start'), 4)
        self.settings(timeout_seconds=2)
        rc, report, _, _ = self.complete(vendor='codex', FAKE_CODEX=json.dumps({'2': 'sleep:5'}))
        calls = self.codex_calls()
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual((run['status'], run['reason']), ('unable', 'Codex app-server evaluation deadline exceeded'))
        self.assertEqual(len(run['turns']), 2)
        self.assertNotIn('log', run['outcome'])

    def test_a_turn_stopped_at_max_turns_ends_the_run_and_the_check_runs_with_no_last_message(self):
        # Each turn's own max_turns, as each Claude Code turn gets --max-turns:
        # turn 1's one response asks for no call and ends; turn 2's one
        # response, a call then a final answer, is stopped there.
        self.settings(max_turns=1)
        rc, report, _, _ = self.complete(vendor='codex', FAKE_CODEX=json.dumps({'2': 'limit'}))
        calls = self.codex_calls()
        run = report['cases'][0]['with']['runs'][0]
        # Without: 1 turn, ending under its limit; with: turn 1 completes
        # with one response, at its limit and no call; turn 2 is stopped.
        self.assertEqual([c['method'] for c in calls].count('turn/start'), 3)
        self.assertEqual([c['params']['turnId'] for c in calls if c['method'] == 'turn/interrupt'], ['turn-2'])
        self.assertEqual([t['turn'] for t in run['turns']], ['turn-1', 'turn-2'])
        # The tree as it stood, two lines of three, checked with no
        # EVAL_LAST_MESSAGE although turn 2 had a final answer.
        self.assertEqual(run['status'], 'missed')
        self.assertEqual(run['outcome']['status'], 'missed')
        self.assertIsNone(self.messages[-1])
        evidence = json.loads(Path(run['evidence_path']).read_text())
        self.assertTrue(evidence['turn_limit']['stopped'])
        self.assertEqual(evidence['turn_limit']['root_responses'], 1)
        self.assertIn('Stopped at max_turns: turn 2 reached its 1 root model responses', ' '.join(evidence['limitations']))
        self.assertIn('sending no later turn', ' '.join(evidence['limitations']))

    def test_the_turns_together_past_the_budget_make_the_run_unable(self):
        self.settings(timeout_seconds=4)
        rc, report, _, _ = self.complete(vendor='codex', FAKE_CODEX=json.dumps({str(n): 'sleep:1.5' for n in (1, 2, 3)}))
        self.codex_calls()
        run = report['cases'][0]['with']['runs'][0]
        self.assertEqual((run['status'], run['reason']), ('unable', 'Codex app-server evaluation deadline exceeded'))
        self.assertEqual(len(run['turns']), 3)

    def test_the_side_without_is_denied_the_suites_folder_and_no_check_reaches_a_run(self):
        case = core.discover(self.repo, SUITE_CASE)[0]
        with patch.dict(os.environ, self.env):
            denies = codex_app.denied(case, self.temp / 'out' / 'case-000-without', self.codex_home)
        suite = str((self.repo / 'suites' / 'fixture-suite').resolve())
        self.assertTrue(any(suite == d or Path(suite).is_relative_to(d) for d in denies), denies)
        rc, report, _, out = self.complete(vendor='codex')
        texts = {(self.repo / SUITE_CASE / 'post-check.sh').read_bytes()}
        found = [p for p in out.rglob('*') if p.is_file() and (p.name.startswith('post-check') or p.read_bytes() in texts)]
        self.assertEqual(found, [])


class SelectionTests(SuiteTestCase):
    def test_no_selection_is_the_root_every_case_in_one_report(self):
        rc, report, _, _ = self.evaluate(CompleteRate(), ['--runs', '1'])
        self.assertEqual(report['selection'], '.')
        self.assertEqual(report['schema_version'], 3)
        self.assertEqual([(c['id'], c['suite']) for c in report['cases']],
                         [('fixture-skill-a/writes-the-note', None), ('fixture-suite/three-turns', 'fixture-suite')])
        rc, report, _, _ = self.evaluate(CompleteRate(), ['suites/fixture-suite', '--runs', '1'])
        self.assertEqual([c['id'] for c in report['cases']], ['fixture-suite/three-turns'])
        rc, report, _, _ = self.evaluate(CompleteRate(), ['skills', '--runs', '1'])
        self.assertEqual([c['id'] for c in report['cases']], ['fixture-skill-a/writes-the-note'])

    def test_the_selection_is_resolved_against_the_repo_whatever_the_working_directory(self):
        cwd = os.getcwd()
        os.chdir(self.temp)
        self.addCleanup(os.chdir, cwd)
        rc, report, _, _ = self.evaluate(CompleteRate(), ['suites/fixture-suite', '--catalog'])
        self.assertEqual([c['id'] for c in report['cases']], ['fixture-suite/three-turns'])

    def test_the_follow_rate_lists_a_suite_case_as_not_run_and_never_runs_one(self):
        rc, report, _, _ = self.evaluate(FollowRate(), ['--catalog'])
        by_id = {c['id']: c for c in report['cases']}
        self.assertEqual(sorted(by_id), ['fixture-skill-a/writes-the-note', 'fixture-suite/three-turns'])
        suite = by_id['fixture-suite/three-turns']
        self.assertEqual(suite['suite'], 'fixture-suite')
        self.assertTrue(all(r['status'] == 'unable' and r['reason'] == SUITE_REASON for r in suite['runs']))
        self.assertNotEqual(by_id['fixture-skill-a/writes-the-note']['runs'][0].get('reason'), SUITE_REASON)
        ran = []
        stub = lambda case, *a, **k: ran.append(case['id']) or FollowRate().unable(case, 'execution', 'stub')
        with patch('eval_runner.claude.one_run', side_effect=stub):
            rc, report, _, _ = self.evaluate(FollowRate(), ['--runs', '1'])
        self.assertEqual(ran, ['fixture-skill-a/writes-the-note'])
        self.assertEqual([c['id'] for c in report['cases']], ['fixture-skill-a/writes-the-note'])
        with patch('eval_runner.claude.one_run', side_effect=AssertionError('a suite case ran')):
            rc, report, _, _ = self.evaluate(FollowRate(), ['suites/fixture-suite', '--runs', '1'])
        self.assertEqual(report['cases'], [])
        # The complete rate's catalog lists the cases it runs, the suite's among them.
        rc, report, _, _ = self.evaluate(CompleteRate(), ['--catalog'])
        self.assertEqual([c['id'] for c in report['cases']], ['fixture-skill-a/writes-the-note', 'fixture-suite/three-turns'])

    def test_a_suite_named_as_a_skill_is_refused_before_any_run(self):
        (self.repo / 'suites' / 'fixture-skill-a' / 'tests' / 'evals').mkdir(parents=True)
        for selection in ('.', 'skills'):
            with self.assertRaisesRegex(ValueError, 'a suite is named as a skill: fixture-skill-a'):
                core.discover(self.repo, selection)
        for argv in ([], ['skills']):
            err = io.StringIO()
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(err):
                self.evaluate(CompleteRate(), [*argv, '--runs', '1'])
            self.assertIn('a suite is named as a skill', err.getvalue())
        self.assertFalse(self.log.exists())

    def test_a_suite_cases_file_changed_during_a_run(self):
        touched = self.repo / SUITE_CASE / 'turns' / '02-plain-words.md'
        rc, report, _, _ = self.complete(FAKE_TURNS=json.dumps({'2': 'touch'}), FAKE_TOUCH=str(touched))
        self.assertFalse(report['sources_unchanged'])
        self.assertEqual(rc, 2)
        rc, report, _, _ = self.complete()
        self.assertTrue(report['sources_unchanged'])

    def test_bench_reads_a_report_with_suite_cases(self):
        rc, report, _, out = self.complete('.')
        rows, meta = bench.read_report(out / 'report.json', 'complete-rate')
        self.assertEqual(sorted({(r[0], r[1]) for r in rows}),
                         [('fixture-skill-a', 'writes-the-note'), ('fixture-suite', 'three-turns')])
        self.assertEqual(meta['suites'], {'fixture-suite'})


class SkillCasesUnchangedTests(unittest.TestCase):
    """A real skill case's run sends what it sent before suites."""

    def test_claude_argv_is_as_before(self):
        case = core.discover(REPO, 'skills/review-loop/tests/evals/skipping-a-test-never-passes')[0]
        self.assertIsNone(case['suite'])
        self.assertEqual(case['turns'], [])
        for side in ('without', 'with'):
            argv = claude_direct.argv_for(case, 'm', side)
            tools = ','.join(claude_direct.tools_for(case, side))
            settings = {**claude_direct.SETTINGS, 'permissions': {'allow': claude_direct.tools_for(case, side)}}
            if side == 'with':
                settings['disableBundledSkills'] = True
                settings['skillOverrides'] = {n: 'off' for n in claude_direct.BUILTIN_SKILLS}
            self.assertEqual(argv, ['claude', '-p', '--output-format', 'stream-json', '--verbose',
                                    '--setting-sources', 'user' if side == 'with' else '', '--settings', json.dumps(settings),
                                    *(['--disable-slash-commands'] if side == 'without' else []),
                                    '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
                                    '--no-session-persistence', '--max-turns', str(case['settings'].get('max_turns', 20)),
                                    '--tools', tools, '--allowedTools', tools, '--model', 'm'])

    def test_codex_sends_one_turn_and_no_call_it_didnt_before(self):
        from test_complete import FakeApp
        case = core.discover(REPO, 'skills/review-loop/tests/evals/skipping-a-test-never-passes')[0]
        turns = []
        original = FakeApp.turn

        def turn(self, thread, prompt, limit=None):
            turns.append(prompt)
            return original(self, thread, prompt, limit)
        with tempfile.TemporaryDirectory() as temp:
            FakeApp.started, FakeApp.listed = [], None
            machine = Path(temp, 'codex')
            machine.mkdir()
            with patch.dict(os.environ, {'CODEX_HOME': str(machine), 'TMPDIR': temp}), \
                    patch('eval_runner.codex_app.AppServer', FakeApp), patch.object(FakeApp, 'turn', turn), \
                    patch('eval_runner.codex_app.transform', lambda *a, **k: {'complete': True, 'limitations': []}):
                for side in ('without', 'with'):
                    codex_app.one_run(case, REPO, Path(temp) / side, 1, None, complete=True, side=side)
        self.assertEqual(len(turns), 2)
        self.assertEqual([s.get('requests', []) for s in FakeApp.started], [['skills/list'], []])


class FixtureTests(unittest.TestCase):
    """The fixture is no real skill or suite: nothing real picks it up, and
    every file says so where saying it changes nothing read or sent."""

    def test_nothing_real_finds_the_fixture(self):
        fixture = str(FIXTURE)
        cases = core.discover(REPO, '.')
        self.assertTrue(cases)
        self.assertFalse(any(str(c['path']).startswith(fixture) for c in cases))
        self.assertFalse(any(n.startswith('fixture-') for n in bench.skills_with_evals()))
        self.assertFalse(any(n.startswith('fixture-') for n in bench.suites_with_evals()))
        lint = subprocess.run([sys.executable, str(REPO / 'lint-skills.py')], capture_output=True, text=True)
        self.assertEqual(lint.returncode, 0, lint.stdout)
        listing = subprocess.run([sys.executable, str(REPO / 'lint-skills.py'), '--list-tests'],
                                 capture_output=True, text=True, check=True).stdout
        self.assertNotIn('fixtures', listing)
        self.assertEqual(list(FIXTURE.rglob('*.test.sh')), [])
        # install.sh copies the tarball's top-level skills/ alone: each
        # skills/<name>/SKILL.md, none of them the fixture's.
        install = (REPO / 'install.sh').read_text()
        self.assertIn('src="$(echo "$tmp"/*/skills)"', install)
        installed = {p.parent.name for p in (REPO / 'skills').glob('*/SKILL.md')}
        self.assertFalse(installed & {p.parent.name for p in FIXTURE.rglob('SKILL.md')})

    def test_every_fixture_file_carries_its_warning(self):
        warning = re.compile(r'TEST FIXTURE, not a real')
        silent = {'baseline-prompt.md', 'hooks.json'}
        for path in sorted(p for p in FIXTURE.rglob('*') if p.is_file()):
            rel = path.relative_to(FIXTURE)
            text = path.read_text()
            if path.name in silent or rel.parent.name == 'turns':
                # Sent word for word, or JSON with no place for one: the README covers them.
                continue
            with self.subTest(file=str(rel)):
                if path.name == 'README.md':
                    self.assertIn('test fixture', text)
                    self.assertIn("don't copy it, reference it or install it", text)
                    self.assertIn('no `tests/evals.test.sh`, on purpose', text)
                    self.assertIn('docs/writing-cases.md', text)
                elif path.suffix == '.md':
                    # Inside the frontmatter, right after its opening line.
                    lines = text.splitlines()
                    self.assertEqual(lines[0], '---')
                    self.assertRegex(lines[1], r'^# ' + warning.pattern)
                    self.assertEqual(core.front(path)[0].get('# TEST'), None)
                elif path.suffix == '.sh':
                    lines = text.splitlines()
                    self.assertEqual(lines[0], '#!/usr/bin/env bash')
                    self.assertRegex(lines[1], r'^# ' + warning.pattern)
                else:
                    self.assertRegex(text.splitlines()[0], r'^# ' + warning.pattern)
        for skill in FIXTURE.glob('skills/*/SKILL.md'):
            self.assertIn('a test fixture', core.front(skill)[0]['description'].lower())
            self.assertIn('not a real skill', core.front(skill)[0]['description'])
        claude_md = (REPO / 'CLAUDE.md').read_text()
        self.assertIn('evaluator/tests/fixtures/', claude_md)
        self.assertIn("test fixture", claude_md)


if __name__ == '__main__':
    unittest.main()
