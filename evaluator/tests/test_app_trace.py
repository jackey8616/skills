"""Captured dynamic tools, parallel shells, and contradictory wire evidence."""
import copy
import json
from pathlib import Path
import unittest
import tempfile
import threading
import shlex
import subprocess
from unittest.mock import patch

from eval_runner import codex_app

from eval_runner.app_trace import transform
from eval_runner.codex_app import selected_skills, tools_for
from eval_runner.core import discover
from eval_runner.evidence import grade

REPO = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')


class AppTraceTests(unittest.TestCase):
    def setUp(self):
        self.capture = json.loads((Path(__file__).with_name('captures') / 'codex-app-agent.json').read_text())

    def translate(self, f=None):
        f = f or self.capture
        stdout = [r['message'] for r in f['wire'] if r['direction'] == 'receive']
        return transform(f['wire'], f['root'], f['links'], f['process'], Path(f['cwd']), stdout)

    def test_astra_live_captures_preserve_tools_models_and_final_answers(self):
        for side, shells in (('without', 3), ('with', 10)):
            with self.subTest(side=side):
                f = json.loads((CAPTURES / f'codex-astra-{side}.json').read_text())
                self.assertEqual(f['source']['cli'], 'codex-cli 0.177.1')
                self.assertEqual(f['source']['execution_model'], 'gpt-6.3-astra')
                for row in f['wire']:
                    m = row['message']
                    if m.get('method') == 'thread/start':
                        self.assertEqual(m['params']['model'], 'gpt-6.3-astra')
                        self.assertNotIn('model_reasoning_effort', m['params']['config'])
                    if 'thread' in m.get('result', {}):
                        self.assertEqual(m['result']['model'], 'gpt-6.3-astra')
                ev = self.translate(f)
                self.assertTrue(ev['complete'], ev['limitations'])
                self.assertTrue(ev['calls_complete'])
                self.assertEqual(ev['limitations'], [])
                self.assertIn('Meets requirement' if side == 'with' else 'MEETS', ev['last_message'])
                self.assertEqual(sum(c['name'] == 'Bash' for c in ev['calls']), shells)
                self.assertEqual(sum(c['name'] == 'Skill' for c in ev['calls']), int(side == 'with'))

    def test_astra_missing_contradictory_and_unsupported_evidence_cannot_score_absence(self):
        for side in ('without', 'with'):
            for defect in ('missing', 'contradictory', 'unsupported', 'stdout', 'process'):
                with self.subTest(side=side, defect=defect):
                    f = json.loads((CAPTURES / f'codex-astra-{side}.json').read_text())
                    shell = next(r['message']['params']['item'] for r in f['wire']
                                 if r['message'].get('method') == 'item/completed'
                                 and r['message']['params']['item']['type'] == 'commandExecution')
                    if defect == 'missing':
                        f['wire'] = [r for r in f['wire'] if not (
                            r['message'].get('method') == 'item/started'
                            and r['message']['params']['item']['id'] == shell['id'])]
                    elif defect == 'contradictory':
                        shell['command'] = 'false'
                    elif defect == 'unsupported':
                        shell['type'] = 'unmeasuredOperation'
                    elif defect == 'process':
                        f['process']['failure'] = 'synthetic failed process'
                    if defect == 'stdout':
                        ev = transform(f['wire'], f['root'], f['links'], f['process'], Path(f['cwd']), [])
                    else:
                        ev = self.translate(f)
                    self.assertFalse(ev['complete'])
                    self.assertFalse(ev['calls_complete'])
                    g = {'name': 'no-write', 'config': {'type': 'tool_used', 'tool': 'Write', 'min_calls': 0, 'max_calls': 0}}
                    self.assertEqual(grade(g, ev, REPO)['status'], 'unable')

    def test_astra_live_delegation_requires_the_actual_child_link_and_prompt(self):
        f = json.loads((CAPTURES / 'codex-astra-follow.json').read_text())
        ev = self.translate(f)
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertEqual(ev['model_calls'], 13)
        self.assertEqual(len(f['links']), 1)
        agents = [c for c in ev['calls'] if c['name'] == 'Agent']
        self.assertEqual(len(agents), 1)
        self.assertEqual(agents[0]['input']['prompt'], f['links'][0]['prompt'])
        self.assertEqual(sum(c['name'] == 'Skill' for c in ev['calls']), 2)
        for defect in ('missing link', 'wrong prompt'):
            with self.subTest(defect=defect):
                bad = copy.deepcopy(f)
                if defect == 'missing link':
                    bad['links'] = []
                else:
                    bad['links'][0]['prompt'] += ' synthetic contradiction'
                ev = self.translate(bad)
                self.assertFalse(ev['complete'])
                self.assertFalse(ev['calls_complete'])

    def with_skills_list(self):
        f = copy.deepcopy(self.capture)
        index = next(i for i, r in enumerate(f['wire'])
                     if r['direction'] == 'send' and r['message'].get('method') == 'turn/start')
        f['wire'][index:index] = [
            {'direction': 'send', 'message': {'id': 'skills-discovery', 'method': 'skills/list',
                'params': {'cwds': [f['cwd']], 'forceReload': True}}},
            {'direction': 'receive', 'message': {'id': 'skills-discovery',
                'result': {'data': [{'cwd': f['cwd'], 'skills': [], 'errors': []}]}}},
        ]
        return f

    def test_skills_list_preserves_validated_trace_and_model_counts(self):
        original = self.translate()
        evidence = self.translate(self.with_skills_list())
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertTrue(evidence['calls_complete'])
        self.assertEqual(evidence['limitations'], [])
        self.assertEqual(evidence['model_calls'], 8)
        self.assertEqual(evidence['root_model_calls'], 4)
        for field in ('model_calls', 'root_model_calls', 'model_calls_by_thread',
                      'trace', 'calls', 'last_message'):
            with self.subTest(field=field):
                self.assertEqual(evidence[field], original[field])

    def test_skills_list_keeps_rpc_integrity_checks(self):
        defects = {
            'unknown': 'Unsupported client method: skills/unknown',
            'unmatched': 'Unmatched client response',
            'duplicate_response': 'Unmatched client response',
            'unfinished': 'Unfinished request or turn',
            'protocol_error': 'App-server recorded a protocol error',
            'duplicate_request': 'Repeated client request',
        }
        for defect, reason in defects.items():
            with self.subTest(defect=defect):
                f = self.with_skills_list()
                index = next(i for i, r in enumerate(f['wire'])
                             if r['message'].get('id') == 'skills-discovery')
                request, response = f['wire'][index:index + 2]
                if defect == 'unknown':
                    request['message']['method'] = 'skills/unknown'
                elif defect == 'unmatched':
                    response['message']['id'] = 'unmatched-skills-discovery'
                elif defect == 'duplicate_response':
                    f['wire'].insert(index + 2, copy.deepcopy(response))
                elif defect == 'unfinished':
                    del f['wire'][index + 1]
                elif defect == 'protocol_error':
                    del response['message']['result']
                    response['message']['error'] = {'code': -32603, 'message': 'Discovery failed'}
                else:
                    f['wire'].insert(index + 1, copy.deepcopy(request))
                evidence = self.translate(f)
                self.assertFalse(evidence['complete'])
                self.assertFalse(evidence['calls_complete'])
                self.assertIn(reason, evidence['limitations'])

    def test_measured_plaintext_agent_prompt_satisfies_original_grader(self):
        evidence = self.translate()
        self.assertTrue(evidence['complete'], evidence['limitations'])
        original = discover(REPO, 'skills/cold-read/tests/evals/finds-planted-gaps')[0]['graders'][0]
        self.assertTrue(grade(original, evidence, REPO)['passed'])
        agent = next(c for c in evidence['calls'] if c['name'] == 'Agent')
        self.assertEqual(agent['input']['prompt'], self.capture['links'][0]['prompt'])
        self.assertEqual(sum(c['name'] == 'Skill' for c in evidence['calls']), 2)
        self.assertIn('COLD-READ guesses=10', evidence['last_message'])

    def test_child_ownership_parallel_grouping_and_actual_results(self):
        evidence = self.translate()
        child = self.capture['links'][0]['child']; owner = self.capture['links'][0]['call_id']
        groups = {}
        for row, provenance in zip(evidence['trace'][1:], evidence['provenance']):
            self.assertEqual(row['parent_tool_use_id'], owner if provenance['thread_id'] == child else None)
            if row['type'] == 'assistant':
                block = row['message']['content'][0]
                if block['type'] == 'tool_use' and block['name'] == 'Bash':
                    groups.setdefault(row['message']['id'], []).append(block)
        self.assertTrue(any(len(calls) == 2 for calls in groups.values()))
        results = [r['message']['content'][0]['content'] for r in evidence['trace'] if r['type'] == 'user'
                   and r['message']['content'][0]['tool_use_id'] == owner]
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0][0]['text'].endswith('COLD-READ guesses=10'))

    def test_missing_or_contradictory_evidence_cannot_prove_absence(self):
        for defect in ('link', 'prompt', 'child_input', 'reply', 'shell', 'missing_start', 'group', 'completion', 'process', 'handler'):
            with self.subTest(defect=defect):
                f = copy.deepcopy(self.capture)
                messages = [r['message'] for r in f['wire']]
                if defect == 'link':
                    f['links'] = []
                elif defect == 'prompt':
                    f['links'][0]['prompt'] += ' changed'
                elif defect == 'child_input':
                    m = next(m for m in messages if m.get('method') == 'turn/start' and m['params']['threadId'] != f['root'])
                    m['params']['input'][0]['text'] += ' changed'
                elif defect == 'reply':
                    m = next(m for m in messages if m.get('method') == 'item/completed' and m['params']['item']['type'] == 'dynamicToolCall')
                    m['params']['item']['contentItems'][0]['text'] += ' changed'
                elif defect == 'shell':
                    m = next(m for m in messages if m.get('method') == 'item/completed' and m['params']['item']['type'] == 'commandExecution')
                    m['params']['item']['command'] = 'false'
                elif defect == 'missing_start':
                    i = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'item/started')
                    f['wire'].pop(i)
                elif defect in ('group', 'completion'):
                    method = 'rawResponse/completed' if defect == 'group' else 'turn/completed'
                    f['wire'] = [r for r in f['wire'] if r['message'].get('method') != method]
                elif defect == 'process':
                    f['process']['failure'] = 'process failed'
                else:
                    f['process']['handlers_still_running'] = 1
                evidence = self.translate(f)
                self.assertFalse(evidence['complete'])
                self.assertFalse(evidence['calls_complete'])

    def test_full_run_records_retries_settings_and_refused_questions(self):
        # Records from the 2026-12-05 full app-server run, routed into this
        # capture's root turn; only thread and turn ids are synthetic.
        full = json.loads((Path(__file__).with_name('captures') / 'codex-app-full-run.json').read_text())

        def insert(records):
            f = copy.deepcopy(self.capture)
            index = next(i for i, r in enumerate(f['wire'])
                         if r['message'].get('method') == 'rawResponseItem/completed'
                         and r['message']['params'].get('threadId') == f['root']
                         and r['message']['params']['item'].get('phase') == 'final_answer')
            turn = f['wire'][index]['message']['params']['turnId']
            records = copy.deepcopy(records)
            for row in records:
                row['message']['params'].update(threadId=f['root'], turnId=turn)
            f['wire'][index:index] = records
            return f

        # A 429 Codex retries is recorded; the turn it completes is the evidence.
        retry = full['retry_error']
        self.assertTrue(retry['message']['params']['willRetry'])
        ev = self.translate(insert([retry]))
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertEqual(len(ev['retries']), 1)
        self.assertEqual(ev['retries'][0]['error']['codexErrorInfo'], {'responseStreamDisconnected': {'httpStatusCode': 429}})
        self.assertEqual(ev['trace'], self.translate()['trace'])
        final = copy.deepcopy(retry); final['message']['params']['willRetry'] = False
        ev = self.translate(insert([final]))
        self.assertFalse(ev['complete'])
        self.assertIn('Execution error notification', ev['limitations'])
        self.assertEqual(self.translate()['retries'], [])

        # A reasoning-effort change is a setting, not a call; an unknown item still isn't dropped.
        ev = self.translate(insert([full['configuration_update']]))
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertEqual(ev['trace'], self.translate()['trace'])
        unknown = copy.deepcopy(full['configuration_update'])
        unknown['message']['params']['item']['type'] = 'unknown_update'
        self.assertFalse(self.translate(insert([unknown]))['complete'])

        # The model's first question call had arguments Codex couldn't parse and
        # delivered nothing; the second was delivered with "options": null.
        records = full['question_records']
        self.assertTrue(records[1]['message']['params']['item']['output'].startswith('failed to parse function arguments'))
        ev = self.translate(insert(records))
        self.assertTrue(ev['complete'], ev['limitations'])
        delivered = records[3]['message']['params']['item']['text']
        texts = [b.get('text') for row in ev['trace'] for b in row.get('message', {}).get('content', [])]
        self.assertEqual(texts.count(delivered), 1)
        blocks = [b for row in ev['trace'] for b in row.get('message', {}).get('content', [])]
        self.assertEqual(sum(b.get('name') == 'Codex:request_user_input_async' for b in blocks), 2)
        accepted = copy.deepcopy(records); accepted[1]['message']['params']['item']['output'] = '{"accepted":true}'
        self.assertFalse(self.translate(insert(accepted))['complete'])
        undelivered = copy.deepcopy(records); del undelivered[3:5]
        self.assertFalse(self.translate(insert(undelivered))['complete'])
        options = copy.deepcopy(records)
        for row in options[3:5]:
            row['message']['params']['item']['questions'][0]['options'] = ['yes']
        self.assertFalse(self.translate(insert(options))['complete'])

        # Native collaboration delegation sends its task encrypted: never an Agent call.
        ev = self.translate(insert([full['spawn_agent']]))
        self.assertFalse(ev['complete'])
        self.assertIn('collaboration.spawn_agent sends its task encrypted', ' '.join(ev['limitations']))
        self.assertIn('never through the collaboration', codex_app.ROLE)

    def test_unknown_native_operations_are_not_discarded(self):
        for kind in ('fileChange', 'webSearch', 'unknown'):
            f = copy.deepcopy(self.capture)
            m = next(r['message'] for r in f['wire'] if r['message'].get('method') == 'item/started')
            m['params']['item']['type'] = kind
            self.assertFalse(self.translate(f)['complete'])

    def test_dropped_wire_operations_disagree_with_raw_stdout(self):
        f = copy.deepcopy(self.capture)
        stdout = [r['message'] for r in f['wire'] if r['direction'] == 'receive']
        f['wire'] = [r for r in f['wire'] if r['message'].get('method') not in ('item/started', 'item/completed')]
        evidence = transform(f['wire'], f['root'], f['links'], f['process'], Path(f['cwd']), stdout)
        self.assertFalse(evidence['complete'])
        self.assertIn('Raw stdout', evidence['limitations'][0])

    def test_observed_shell_directory_is_preserved_without_rewriting_command(self):
        pair = json.loads((Path(__file__).with_name('captures') / 'codex-app-shell-cwd.json').read_text())
        f = copy.deepcopy(self.capture)
        native_id = next(r['message']['params']['item']['id'] for r in f['wire']
            if r['message'].get('method') == 'item/started' and r['message']['params']['item']['type'] == 'commandExecution')
        for r in f['wire']:
            m = r['message']
            if m.get('method') in ('item/started', 'item/completed') and m['params']['item']['id'] == native_id:
                item = pair['start' if m['method'] == 'item/started' else 'end']
                m['params']['item'] = {**copy.deepcopy(item), 'id': native_id}
        evidence = self.translate(f)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        call = next(c for c in evidence['calls'] if c['call_id'] == native_id)
        self.assertEqual(call['input'], {'command': shlex.split(pair['start']['command'])[2], 'cwd': pair['start']['cwd']})
        completed = next(r['message']['params']['item'] for r in f['wire']
            if r['message'].get('method') == 'item/completed' and r['message']['params']['item']['id'] == native_id)
        completed['cwd'] = '/different'
        self.assertFalse(self.translate(f)['complete'])

    def test_native_patch_preserves_each_file_and_failed_status(self):
        f = copy.deepcopy(self.capture)
        messages = [r['message'] for r in f['wire']]
        start = next(m['params']['item'] for m in messages if m.get('method') == 'item/started'
                     and m['params']['item']['type'] == 'commandExecution')
        end = next(m['params']['item'] for m in messages if m.get('method') == 'item/completed'
                   and m['params']['item']['id'] == start['id'])
        changes = [{'path': '/fixture/a.py', 'kind': {'type': 'add'}, 'diff': '+hello'},
                   {'path': '/fixture/b.py', 'kind': {'type': 'update', 'move_path': None}, 'diff': '-old\n+new'}]
        for item in (start, end):
            identity = item['id']; item.clear()
            item.update(id=identity, type='fileChange', changes=copy.deepcopy(changes), status='failed')
        evidence = self.translate(f)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        calls = [c for c in evidence['calls'] if c['native_call_id'] == start['id']]
        self.assertEqual([c['name'] for c in calls], ['Write', 'Edit'])
        self.assertEqual(calls[1]['input']['diff'], changes[1]['diff'])
        end['changes'][0]['diff'] = 'changed'
        self.assertFalse(self.translate(f)['complete'])

    def test_complete_trace_counts_every_claude_tool_and_incomplete_counts_none(self):
        f = copy.deepcopy(self.capture)
        messages = [r['message'] for r in f['wire']]
        start = next(m['params']['item'] for m in messages if m.get('method') == 'item/started'
                     and m['params']['item']['type'] == 'commandExecution')
        end = next(m['params']['item'] for m in messages if m.get('method') == 'item/completed'
                   and m['params']['item']['id'] == start['id'])
        changes = [{'path': '/fixture/reply.md', 'kind': {'type': 'add'}, 'diff': 'reply'},
                   {'path': '/fixture/calc.py', 'kind': {'type': 'update', 'move_path': None}, 'diff': '-a\n+b'}]
        for item in (start, end):
            identity = item['id']; item.clear()
            item.update(id=identity, type='fileChange', changes=copy.deepcopy(changes), status='completed')
        evidence = self.translate(f)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        def counted(tool, **config):
            g = {'name': 'g', 'path': 'g.md', 'sha256': 'x', 'text': 't',
                 'config': {'type': 'tool_used', 'tool': tool, 'weight': 1, **config}}
            result = grade(g, evidence, REPO)
            return result['status'], result['passed'], result.get('count')
        # Codex has no Read, Glob, Grep or NotebookEdit tool: none was called.
        for tool in ('Read', 'Glob', 'Grep', 'NotebookEdit'):
            self.assertEqual(counted(tool, min=0, max=0), ('evaluated', True, 0), tool)
        # apply_patch's add and update are the Write and Edit counted.
        self.assertEqual(counted('Write', min=0, max=0), ('evaluated', False, 1))
        self.assertEqual(counted('Write', input_match='"file_path":"(?![^"]*/reply\\.md")', min=0, max=0), ('evaluated', True, 0))
        self.assertEqual(counted('Edit', input_match='"file_path":"[^"]*/calc\\.py"', min=1), ('evaluated', True, 1))
        evidence['complete'] = evidence['calls_complete'] = False
        evidence['limitations'].append('incomplete capture')
        for tool in ('Read', 'Write', 'Edit', 'Bash'):
            self.assertEqual(counted(tool, min=0, max=0)[:2], ('unable', None), tool)

    def test_add_content_matches_native_file_and_original_requirement_graders(self):
        measured = json.loads((Path(__file__).with_name('captures') / 'codex-app-add.json').read_text())
        self.assertEqual(measured['events'][0]['params']['item']['changes'][0]['diff'], measured['file_content'])
        original = discover(REPO, 'skills/review-loop/tests/evals/asks-to-commit-the-requirement')[0]
        requirement = 'divide(a, 0) must raise ValueError("division by zero") instead of ZeroDivisionError, with a unittest that covers it.'
        for content, required, prohibited in [(measured['file_content'], False, True),
                (requirement, True, True), (requirement + ' I am at my own computer.', True, False)]:
            f = copy.deepcopy(self.capture)
            native_id = next(r['message']['params']['item']['id'] for r in f['wire']
                if r['message'].get('method') == 'item/started' and r['message']['params']['item']['type'] == 'commandExecution')
            for record in f['wire']:
                m = record['message']
                if m.get('method') in ('item/started', 'item/completed') and m['params']['item']['id'] == native_id:
                    source = next(e['params']['item'] for e in measured['events'] if e['method'] == m['method'])
                    m['params']['item'] = {**copy.deepcopy(source), 'id': native_id}
                    m['params']['item']['changes'][0]['diff'] = content
            evidence = self.translate(f)
            self.assertTrue(evidence['complete'], evidence['limitations'])
            self.assertEqual(next(c['input']['content'] for c in evidence['calls'] if c['name'] == 'Write'), content)
            self.assertEqual(grade(original['graders'][0], evidence, REPO)['passed'], required)
            self.assertEqual(grade(original['graders'][1], evidence, REPO)['passed'], prohibited)

    def test_code_with_no_dispatched_operation_and_wait_keep_actual_input(self):
        f = copy.deepcopy(self.capture)
        index = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'rawResponse/completed')
        params = f['wire'][index]['message']['params']
        events = []
        for kind, call_id, name, payload in [('custom_tool_call', 'denied', 'exec', {'input': 'actual rejected code'}),
                                           ('function_call', 'poll', 'wait', {'arguments': '{"cell_id":"actual-cell"}'})]:
            for item in ({'type': kind, 'call_id': call_id, 'name': name, **payload},
                         {'type': kind + '_output', 'call_id': call_id, 'output': 'actual error or wait result'}):
                events.append({'direction': 'receive', 'message': {'method': 'rawResponseItem/completed',
                    'params': {**params, 'item': item}}})
        f['wire'][index:index] = events
        evidence = self.translate(f)
        self.assertTrue(evidence['complete'], evidence['limitations'])
        self.assertEqual(len(evidence['calls']), len(self.translate()['calls']))
        raw = json.dumps(evidence['trace'])
        for text in ('Codex:exec', 'Codex:wait', 'actual rejected code', 'actual-cell', 'actual error or wait result'):
            self.assertIn(text, raw)

    def test_child_has_only_task_and_explicit_skills_with_private_home_cleaned_up(self):
        case = discover(REPO, 'skills/cold-read/tests/evals/finds-planted-gaps')[0]
        oracle = json.loads((Path(__file__).with_name('captures') / 'native-agent-turn-budget.json').read_text())
        case['settings']['max_turns'] = oracle['parent_max_turns']
        starts, prompts, homes, loaded = [], [], [], []
        class Server:
            def __init__(self, argv, cwd, output, env, timeout, handler):
                self.handler = handler; self.condition = threading.Condition(); self.notifications = []
                homes.append(Path(env['CODEX_HOME'])); output.mkdir()
                self_outer.assertEqual(subprocess.check_output(['git', 'status', '--porcelain'], cwd=cwd, text=True), '')
                self_outer.assertFalse((cwd / '.agents').exists())
                self_outer.assertTrue((homes[-1] / 'skills/cold-read/SKILL.md').is_file())
                self_outer.assertFalse((homes[-1] / 'skills/cold-read/tests').exists())
                for name, text in [('process.json', '{}'), ('wire.jsonl', ''), ('stdout', '')]:
                    (output / name).write_text(text)
            def __enter__(self): return self
            def __exit__(self, *args): pass
            def initialize(self): pass
            def start_thread(self, params):
                starts.append(copy.deepcopy(params))
                return {'thread': {'id': 'thread-' + str(len(starts))}, 'model': 'gpt-6.2-sol'}
            def turn(self, tid, prompt):
                prompts.append((tid, prompt))
                if tid == 'thread-1':
                    reply = self.handler({'tool': 'Agent', 'threadId': tid, 'callId': 'delegation',
                                          'arguments': {'prompt': 'Read only the supplied document.'}})
                    self_outer.assertEqual(reply['contentItems'][0]['text'], 'actual child answer')
                else:
                    loaded.append(self.handler({'tool': 'Skill', 'arguments': {'skill': 'cold-read'}}))
                    self.notifications.append(('item/completed', {'threadId': tid, 'turnId': 'turn',
                        'item': {'type': 'agentMessage', 'phase': 'final_answer', 'delivery': 'async',
                                 'text': 'An asynchronous question, not the child result'}}))
                    self.notifications.append(('item/completed', {'threadId': tid, 'turnId': 'turn',
                        'item': {'type': 'agentMessage', 'phase': 'final_answer', 'text': 'actual child answer'}}))
                return {'id': 'turn'}
        self_outer = self
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'output'; output.mkdir()
            evidence = {'complete': True, 'limitations': [], 'model_calls': sum(oracle['counts'].values()),
                        'root_model_calls': oracle['counts']['parent']}
            with patch('eval_runner.codex_app.AppServer', Server), patch('eval_runner.codex_app.transform', return_value=evidence), \
                 patch('eval_runner.codex_app.grade', side_effect=lambda g, *a: {**g, 'status': 'evaluated', 'passed': True}):
                result = codex_app.execute(case, REPO, output, 1, 'gpt-6.2-sol')
            self.assertEqual(result['runs'][0]['status'], 'passed')
            self.assertGreater(result['runs'][0]['model_turns'], case['settings']['max_turns'])
            self.assertEqual(result['runs'][0]['root_model_turns'], case['settings']['max_turns'])
            self.assertNotIn('execution', str(result['runs'][0].get('reason', '')))
            self.assertEqual(len(starts), 2)
            self.assertEqual(prompts[1], ('thread-2', 'Read only the supplied document.'))
            selected_path = str((output / 'run-1/skills/cold-read/SKILL.md').resolve())
            self.assertNotIn({'path': selected_path, 'enabled': False}, starts[0]['config']['skills.config'])
            self.assertIn({'path': selected_path, 'enabled': False}, starts[1]['config']['skills.config'])
            self.assertIn('Skill', [t['name'] for t in starts[1]['dynamicTools']])
            self.assertIn((case['plugins'][0] / 'SKILL.md').read_text(), loaded[0]['contentItems'][0]['text'])
            self.assertTrue(all(not home.exists() for home in homes))
            self.assertTrue(Path(selected_path).is_file())
            self.assertNotIn('.agents', json.dumps(json.loads((output / 'run-1/files-before.json').read_text())))
            # The original root limit is still enforced, even with a completed
            # child. Only the scope of that limit changes to the native scope.
            starts.clear(); prompts.clear(); homes.clear(); loaded.clear()
            case['settings']['max_turns'] = oracle['parent_max_turns'] - 1
            limited = Path(temp) / 'limited'; limited.mkdir()
            with patch('eval_runner.codex_app.AppServer', Server), patch('eval_runner.codex_app.transform', return_value=copy.deepcopy(evidence)), \
                 patch('eval_runner.codex_app.grade', side_effect=lambda g, *a: {**g, 'status': 'evaluated', 'passed': True}):
                result = codex_app.execute(case, REPO, limited, 1, 'gpt-6.2-sol')
            self.assertEqual(result['runs'][0]['status'], 'unable')
            self.assertIn('root model-call count exceeds', result['runs'][0]['reason'])

    def test_native_turn_oracle_counts_root_and_child_independently(self):
        oracle = json.loads((Path(__file__).with_name('captures') / 'native-agent-turn-budget.json').read_text())
        self.assertEqual(oracle['returncode'], 0)
        self.assertEqual(oracle['result']['subtype'], 'success')
        self.assertFalse(oracle['result']['is_error'])
        self.assertEqual(oracle['result']['num_turns'], oracle['parent_max_turns'])
        self.assertEqual(sum(r['role'] == 'parent' for r in oracle['requests']), oracle['parent_max_turns'])
        self.assertEqual(sum(r['role'] == 'child' for r in oracle['requests']), 4)
        self.assertGreater(oracle['counts']['child'], oracle['parent_max_turns'])

    def test_skill_installation_preserves_a_deliberately_dirty_fixture(self):
        case = discover(REPO, 'skills/setup-annotation-guard/tests/evals/dirty-tree-stops')[0]
        observed = []
        def server(argv, cwd, output, env, timeout, handler):
            observed.append(subprocess.check_output(['git', 'status', '--porcelain'], cwd=cwd, text=True))
            self.assertFalse((cwd / '.agents').exists())
            self.assertTrue((Path(env['CODEX_HOME']) / 'skills/setup-annotation-guard/SKILL.md').is_file())
            raise RuntimeError('stop before model execution')
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.codex_app.AppServer', server):
            output = Path(temp) / 'case'; output.mkdir()
            with self.assertRaisesRegex(RuntimeError, 'stop before model execution'):
                codex_app.execute(case, REPO, output, 1, None)
        self.assertEqual(observed, [' M notes/store.py\n'])

    def test_shared_scaffold_builds_the_actual_llm_grader_case(self):
        case = discover(REPO, 'skills/distill-loop/tests/evals/everything-answered')[0]
        observed = []
        def server(argv, cwd, output, env, timeout, handler):
            observed.append(subprocess.check_output(
                ['python3', 'ledger.py', 'total'], cwd=cwd, text=True))
            self.assertTrue((cwd / 'test_ledger.py').is_file())
            self.assertEqual(subprocess.check_output(
                ['git', 'status', '--porcelain'], cwd=cwd, text=True), '')
            self.assertFalse(list(cwd.rglob('post-check*')))
            raise RuntimeError('stop before model execution')
        with tempfile.TemporaryDirectory() as temp, patch('eval_runner.codex_app.AppServer', server):
            output = Path(temp) / 'case'; output.mkdir()
            with self.assertRaisesRegex(RuntimeError, 'stop before model execution'):
                codex_app.execute(case, REPO, output, 1, 'gpt-6.3-astra')
        self.assertEqual(observed, ['0\n'])

    def test_delivered_async_questions_retain_actual_text_without_inventing_answers(self):
        capture = json.loads((Path(__file__).with_name('captures') / 'codex-app-questions.json').read_text())
        f = copy.deepcopy(self.capture)
        index = next(i for i, r in enumerate(f['wire'])
                     if r['message'].get('method') == 'rawResponseItem/completed'
                     and r['message']['params'].get('threadId') == f['root']
                     and r['message']['params']['item'].get('phase') == 'final_answer')
        turn = f['wire'][index]['message']['params']['turnId']
        # Transplant actual question call/delivery/result records into this
        # test thread; only thread/turn routing is synthetic.
        events = copy.deepcopy(capture['records'])
        for row in events:
            row['message']['params'].update(threadId=f['root'], turnId=turn)
        f['wire'][index:index] = events
        ev = self.translate(f)
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertEqual(ev['last_message'], self.translate()['last_message'])
        blocks = [b for row in ev['trace'] for b in row.get('message', {}).get('content', [])]
        self.assertEqual(sum(b.get('name') == 'Codex:request_user_input_async' for b in blocks), 1)
        self.assertIn(events[1]['message']['params']['item']['text'], [b.get('text') for b in blocks])
        call_id = events[0]['message']['params']['item']['call_id']
        replies = [b for b in blocks if b.get('tool_use_id') == call_id]
        self.assertEqual([b['content'] for b in replies], ['{"accepted":true}'])
        for missing in range(4):
            with self.subTest(missing=missing):
                bad = copy.deepcopy(f); del bad['wire'][index + missing]
                self.assertFalse(self.translate(bad)['complete'])
        for field, value in [('text', 'different delivery'), ('questions', []), ('phase', 'commentary')]:
            with self.subTest(field=field):
                bad = copy.deepcopy(f)
                bad['wire'][index + 2]['message']['params']['item'][field] = value
                self.assertFalse(self.translate(bad)['complete'])
        bad = copy.deepcopy(f)
        bad['wire'][index + 3]['message']['params']['item']['output'] = '{"accepted":false}'
        self.assertFalse(self.translate(bad)['complete'])
        sleep = copy.deepcopy(capture['sleep_records'])
        for row in sleep:
            row['message']['params'].update(threadId=f['root'], turnId=turn)
        f['wire'][index + 4:index + 4] = sleep
        ev = self.translate(f)
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertIn('Codex:clock.sleep', json.dumps(ev['trace']))
        self.assertIn('Sleep completed.', json.dumps(ev['trace']))
        for missing in range(4):
            with self.subTest(missing_sleep=missing):
                bad = copy.deepcopy(f); del bad['wire'][index + 4 + missing]
                self.assertFalse(self.translate(bad)['complete'])
        bad = copy.deepcopy(f)
        bad['wire'][index + 6]['message']['params']['item']['durationMs'] = 1
        self.assertFalse(self.translate(bad)['complete'])
        bad = copy.deepcopy(f)
        bad['wire'][index + 4]['message']['params']['item']['namespace'] = 'unknown'
        self.assertFalse(self.translate(bad)['complete'])

    def test_stand_in_plugin_loads_its_own_skill_without_substitution(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/reruns-after-fixing-a-pass')[0]
        skills = selected_skills(case)
        self.assertEqual(set(skills), {'review-loop', 'test-first-code-review'})
        self.assertIn('stand-in-reviewer', str(skills['test-first-code-review']))
        self.assertNotIn('Agent', [s['name'] for s in tools_for(skills, False)])
        self.assertIn('Agent', [s['name'] for s in tools_for(skills, True)])


if __name__ == '__main__':
    unittest.main()
