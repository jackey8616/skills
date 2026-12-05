"""Observed delegation graphs, opaque inputs, and immutable-capture regrading."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner.agent_trace import transform
from eval_runner.core import discover, digest
from eval_runner.evidence import grade
from eval_runner import judge, regrade

REPO = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')


def grader(kind='regex', **cfg):
    return {'name': 'probe', 'path': 'original/probe.md', 'sha256': 'probe',
            'config': {'type': kind, 'weight': 1, **cfg}, 'text': 'Original criterion.'}


class AgentTraceTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((CAPTURES / 'codex-agent-tree.json').read_text())

    def translate(self, f=None):
        f = f or self.fixture
        return transform(f['events'], f['rollouts'], Path(f['cwd']))

    def test_real_encrypted_delegation_retains_ownership_but_not_prompt_scores(self):
        result = self.translate()
        self.assertTrue(result['graph']['complete'])
        self.assertTrue(result['ownership'])
        self.assertTrue(result['grouping'])
        self.assertTrue(result['calls_complete'])
        self.assertFalse(result['complete'])
        edge = result['graph']['edges'][0]
        self.assertFalse(edge['prompt_available'])
        self.assertIn('encrypted', result['limitations'][0])
        for record, provenance in zip(result['trace'][1:], result['provenance']):
            self.assertEqual(record['parent_tool_use_id'], edge['spawn_call_id'] if provenance['session_id'] == edge['child'] else None)
        uses = [c for c in result['calls'] if c['name'] == 'Agent']
        self.assertEqual(len(uses), 1)
        self.assertIsNone(uses[0]['input']['prompt'])
        self.assertEqual(grade(grader(target='trace', pattern='secret', match='not_contains'), result, REPO)['status'], 'unable')
        self.assertTrue(grade(grader('tool_used', tool='Agent', min=1, max=1), result, REPO)['passed'])
        self.assertEqual(grade(grader('tool_used', tool='Agent', input_match='secret', min=0, max=0), result, REPO)['status'], 'unable')
        self.assertTrue(grade(grader('tool_used', tool='Bash', min=3, max=3), result, REPO)['passed'])

    def test_plaintext_test_double_keeps_original_prompt_and_never_invents_skill_calls(self):
        f = copy.deepcopy(self.fixture)
        prompt = 'You will be handed this document and nothing else.\nThe document: docs/dedupe.md'
        for raw in f['rollouts']:
            for event in raw:
                p = event.get('payload', {})
                if p.get('type') == 'function_call' and p['name'] == 'spawn_agent':
                    args = json.loads(p['arguments']);args['message'] = prompt;p['arguments'] = json.dumps(args)
                if p.get('type') == 'agent_message' and any(c.get('type') == 'encrypted_content' for c in p['content']):
                    p['content'] = [p['content'][0], {'type': 'input_text', 'text': prompt}]
        result = self.translate(f)
        self.assertTrue(result['complete'], result['limitations'])
        original = discover(REPO, 'skills/cold-read/tests/evals/finds-planted-gaps')[0]['graders'][0]
        self.assertTrue(grade(original, result, REPO)['passed'])
        self.assertFalse(any(c['name'] == 'Skill' for c in result['calls']))
        self.assertEqual(grade(grader(target='trace', pattern='"name":"Skill"'), result, REPO)['status'], 'unable')
        child_id = result['graph']['edges'][0]['spawn_call_id']
        replies = [r['message']['content'][0] for r in result['trace'] if r['type'] == 'user'
                   and r['message']['content'][0]['tool_use_id'] == child_id]
        self.assertEqual(len(replies), 1)
        self.assertIn('COLD-READ guesses=9', replies[0]['content'][0]['text'])

    def test_missing_or_contradictory_child_evidence_never_becomes_an_absent_agent(self):
        for defect in ('missing', 'parent', 'reply', 'duplicate', 'completion', 'root_stdout', 'version', 'execution_error', 'child_final'):
            f = copy.deepcopy(self.fixture)
            if defect == 'missing':
                f['rollouts'].pop()
            elif defect == 'duplicate':
                f['rollouts'].append(copy.deepcopy(f['rollouts'][1]))
            elif defect == 'parent':
                f['rollouts'][1][0]['payload']['source']['subagent']['thread_spawn']['parent_thread_id'] = 'wrong-parent'
            elif defect == 'version':
                f['rollouts'][1][0]['payload']['cli_version'] = 'unknown'
            elif defect == 'execution_error':
                f['events'].insert(1, {'type': 'error', 'message': 'execution error'})
            elif defect == 'child_final':
                next(e['payload'] for e in f['rollouts'][1] if e.get('payload', {}).get('type') == 'task_complete')['last_agent_message'] += ' changed'
            elif defect == 'completion':
                f['rollouts'][1] = [e for e in f['rollouts'][1] if e.get('payload', {}).get('type') != 'task_complete']
            elif defect == 'root_stdout':
                next(e['item'] for e in f['events'] if e.get('type') == 'item.completed' and e['item']['type'] == 'command_execution')['aggregated_output'] = 'wrong'
            else:
                for e in f['rollouts'][0]:
                    p = e.get('payload', {})
                    if p.get('type') == 'agent_message':
                        p['content'][0]['text'] += ' changed'
            result = self.translate(f)
            self.assertFalse(result['graph']['complete'], defect)
            self.assertFalse(result['calls_complete'], defect)
            self.assertEqual(grade(grader('tool_used', tool='Agent', min=0, max=0), result, REPO)['status'], 'unable')

    def test_opaque_code_and_missing_groups_keep_distinct_capability_limits(self):
        f = copy.deepcopy(self.fixture)
        call = next(e['payload'] for e in f['rollouts'][1] if e.get('payload', {}).get('type') == 'custom_tool_call')
        call['input'] += '\ntext(await tools.unknown({}));'
        result = self.translate(f)
        self.assertTrue(result['graph']['complete'])
        self.assertFalse(result['calls_complete'])
        f = copy.deepcopy(self.fixture)
        event = next(e for e in f['rollouts'][0] if e['type'] == 'token_usage_record')
        event['payload'].pop('response_id')
        result = self.translate(f)
        self.assertTrue(result['graph']['complete'])
        self.assertFalse(result['grouping'])

    def test_live_no_child_capture_can_prove_no_reader_started(self):
        f = json.loads((CAPTURES / 'codex-agent-no-child.json').read_text())
        result = self.translate(f)
        self.assertTrue(result['complete'], result['limitations'])
        self.assertEqual(result['graph']['edges'], [])
        original = discover(REPO, 'skills/cold-read/tests/evals/no-document-asks')[0]['graders'][1]
        self.assertTrue(grade(original, result, REPO)['passed'])

    def test_child_interaction_with_parent_keeps_graph_but_not_message_semantics(self):
        # Synthetic message on the measured tree: activity belongs to the sender,
        # while its target is the parent, not a newly spawned child.
        f = copy.deepcopy(self.fixture)
        raw = f['rollouts'][1]
        index = next(i for i, e in enumerate(raw) if e['type'] == 'token_usage_record')
        stamp = raw[index]['timestamp']
        root_id = f['rollouts'][0][0]['payload']['id']
        payloads = [
            ('response_item', {'type': 'function_call', 'name': 'send_message', 'call_id': 'test-message',
                               'arguments': json.dumps({'target': '/root', 'message': 'Observed message'})}),
            ('event_msg', {'type': 'item_completed', 'item': {'type': 'SubAgentActivity', 'kind': 'interacted',
                'id': 'test-message', 'agent_thread_id': root_id, 'agent_path': '/root'}}),
            ('response_item', {'type': 'function_call_output', 'call_id': 'test-message', 'output': ''}),
        ]
        raw[index:index] = [{'type': kind, 'timestamp': stamp, 'payload': p} for kind, p in payloads]
        result = self.translate(f)
        self.assertTrue(result['graph']['complete'], result['limitations'])
        self.assertTrue(result['ownership'])
        self.assertEqual(len(result['graph']['edges']), 1)
        self.assertFalse(result['complete'])
        self.assertTrue(any('interaction is not normalized' in s for s in result['limitations']))
        for key, value in [('id', 'missing-call'), ('agent_thread_id', 'missing-session'), ('agent_path', '/wrong')]:
            broken = copy.deepcopy(f)
            broken['rollouts'][1][index + 1]['payload']['item'][key] = value
            result = self.translate(broken)
            self.assertFalse(result['graph']['complete'])
            self.assertIn('Interaction activity disagrees', result['limitations'][-1])


class RegradeTests(unittest.TestCase):
    def source(self, root, repo=REPO):
        original = discover(repo, 'skills/cold-read/tests/evals/no-document-asks')[0]
        capture = root / 'capture'
        capture.mkdir()
        fixture = json.loads((CAPTURES / 'codex-agent-no-child.json').read_text())
        fixture = json.loads(json.dumps(fixture).replace(fixture['cwd'], str(capture / 'project')))
        (capture / 'stdout').write_text(''.join(json.dumps(e) + '\n' for e in fixture['events']))
        (capture / 'rollout.jsonl').write_text(''.join(json.dumps(e) + '\n' for e in fixture['rollouts'][0]))
        judgments = [{**g, 'status': 'unable' if g['config'].get('target', g['config'].get('focus')) == 'trace' else 'evaluated',
                      'passed': None if g['config'].get('target', g['config'].get('focus')) == 'trace' else True,
                      'evidence': {'text': 'original retained evidence'}} for g in original['graders']]
        old = {'id': original['id'], 'identity': original['identity'], 'skills': original['skills'], 'settings': original['settings'],
               'backend': 'codex', 'backend_version': 'codex-cli 0.166.0', 'judge': {**judge.profile('claude-cli'), 'requested_model': 'haiku'},
               'runs': [{'agent_experiment': True, 'judgments': judgments, 'execution_model': 'gpt-6.2-sol', 'model_turns': 2,
                         'process': {'stdout': str(capture / 'stdout'), 'returncode': 0, 'timeout': False,
                                     'argv': ['codex', 'exec', '-c', 'features.multi_agent=true']},
                         'sessions': [{'path': str(capture / 'rollout.jsonl')}], 'evidence_path': str(capture / 'evidence.json')}]}
        path = capture / 'report.json'
        path.write_text(json.dumps({'cases': [old], 'sources_unchanged': True}))
        return path, old

    def test_regrade_uses_saved_trace_preserves_nontrace_results_and_does_not_execute(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve();source, old = self.source(root)
            original_bytes = source.read_bytes()
            def vote(prompt):
                return {'text': 'PASS', 'model': judge.PROFILE['model']}
            vote.profile = judge.profile('claude-cli')
            with patch('eval_runner.regrade.CLIJudge', return_value=vote), patch('eval_runner.codex.execute') as execute:
                # Exit 2: a judgment stays unable, so the case isn't fully evaluated.
                self.assertEqual(regrade.run(source, REPO, root / 'new', 'claude-cli'), 2)
                execute.assert_not_called()
            result = json.loads((root / 'new/report.json').read_text())
            judgments = {j['name']: j for j in result['cases'][0]['runs'][0]['judgments']}
            # The trace judgments are graded from the saved trace: the captured
            # run started no reader, and never ran resolve.sh, which the case
            # asks for now. A Read count needs tool calls exec never shows.
            self.assertEqual((judgments['02-starts-no-reader']['status'], judgments['02-starts-no-reader']['passed']), ('evaluated', True))
            self.assertEqual((judgments['03-resolve-asks']['status'], judgments['03-resolve-asks']['passed']), ('evaluated', False))
            self.assertEqual((judgments['04-reads-no-document']['status'], judgments['04-reads-no-document']['passed']), ('unable', None))
            self.assertEqual(result['summary']['coverage']['numerator'], 0)
            self.assertEqual((result['summary']['failed'], result['summary']['unable']), (0, 1))
            self.assertTrue(result['capture_files_unchanged'])
            self.assertTrue(result['sources_unchanged'])
            kept = result['cases'][0]['runs'][0]['judgments'][0]
            self.assertEqual(kept['evidence'], old['runs'][0]['judgments'][0]['evidence'])
            self.assertEqual(kept['retained_from'], str(source))
            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertEqual(result['source_report_sha256'], digest(original_bytes))

    def test_wrong_source_profile_or_changed_grader_is_rejected_before_judging(self):
        for defect in ('profile', 'grader'):
            with tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve();source, old = self.source(root)
                data = json.loads(source.read_text())
                if defect == 'profile':
                    data['cases'][0]['judge']['votes'] = 1
                else:
                    data['cases'][0]['runs'][0]['judgments'][0]['text'] = 'changed'
                source.write_text(json.dumps(data))
                with patch('eval_runner.regrade.CLIJudge') as called, self.assertRaises(ValueError):
                    regrade.run(source, REPO, root / 'new', 'claude-cli')
                called.assert_not_called()

    def test_interrupted_regrade_keeps_the_full_selected_denominator(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve();source, old = self.source(root)
            with patch('eval_runner.regrade.CLIJudge', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                regrade.run(source, REPO, root / 'new', 'claude-cli')
            result = json.loads((root / 'new/report.json').read_text())
            self.assertEqual(result['summary']['coverage'], {'numerator': 0, 'denominator': 1,
                'definition': 'Cases with every required judgment evaluated in every requested repetition / all selected cases'})
            self.assertEqual(len(result['cases'][0]['runs'][0]['judgments']), len(old['runs'][0]['judgments']))


if __name__ == '__main__':
    unittest.main()
