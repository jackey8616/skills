"""Offline pinned-protocol MCP evidence and capability boundaries, never a model run."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from eval_runner.app_trace import transform
from eval_runner.evidence import grade
from eval_runner.core import discover, summarize_run, with_only
from eval_runner import regrade
from test_app_trace import CAPTURES, REPO, app_source

MCP = json.loads((CAPTURES / 'codex-app-mcp.json').read_text())


def fixture(outcome='approval_denial', child=False):
    f = json.loads((CAPTURES / 'codex-app-agent.json').read_text())
    tid = f['links'][0]['child'] if child else f['root']
    index = next(i for i, r in enumerate(f['wire'])
                 if r['message'].get('method') == 'rawResponseItem/completed'
                 and r['message']['params'].get('threadId') == tid
                 and r['message']['params']['item'].get('phase') == 'final_answer')
    turn = f['wire'][index]['message']['params']['turnId']
    def event(method, **params):
        return {'direction': 'receive', 'message': {'method': method,
            'params': {'threadId': tid, 'turnId': turn, **params}}}
    start = copy.deepcopy(MCP['start'])
    if outcome == 'api_failure':
        start.update(tool='github.search_issues', arguments={'query': 'synthetic query'})
    events = [
        event('rawResponseItem/completed', item={'type': 'custom_tool_call', 'name': 'exec',
              'call_id': 'mcp-exec', 'input': 'opaque executed code; not parsed for evidence'}),
        event('rawResponse/completed', responseId='mcp-response'),
        event('item/started', item=start),
        event('item/completed', item={**start, **copy.deepcopy(MCP['outcomes'][outcome])}),
        event('rawResponseItem/completed', item={'type': 'custom_tool_call_output',
              'call_id': 'mcp-exec', 'output': json.dumps(MCP['outcomes'][outcome])})]
    f['wire'][index:index] = events
    return f


def translate(f):
    return transform(f['wire'], f['root'], f['links'], f['process'], Path(f['cwd']),
                     [r['message'] for r in f['wire'] if r['direction'] == 'receive'])


def grader(cfg, ev, project=REPO):
    return grade({'name': 'synthetic', 'text': 'synthetic', 'config': cfg}, ev, project)


def write_capture(folder, f):
    (folder / 'wire.jsonl').write_text(''.join(json.dumps(r) + '\n' for r in f['wire']))
    (folder / 'stdout').write_text(''.join(json.dumps(r['message']) + '\n' for r in f['wire'] if r['direction'] == 'receive'))


class MCPTests(unittest.TestCase):
    def test_outcomes_ownership_order_arguments_and_provenance(self):
        for outcome in MCP['outcomes']:
            for child in (False, True):
                with self.subTest(outcome=outcome, child=child):
                    f = fixture(outcome, child); ev = translate(f)
                    self.assertTrue(ev['complete'], ev['limitations'])
                    self.assertTrue(ev['calls_complete'])
                    self.assertFalse(ev['trace_regex'])
                    call, = ev['mcp_calls']
                    start = f['wire'][call['start_wire_index']]['message']['params']
                    end = f['wire'][call['end_wire_index']]['message']['params']
                    for key in ('server', 'tool', 'arguments'):
                        self.assertEqual(call[key], start['item'][key])
                    for key in ('status', 'error', 'result'):
                        self.assertEqual(call[key], MCP['outcomes'][outcome][key])
                    self.assertEqual(call['thread_id'], start['threadId'])
                    self.assertEqual(call['turn_id'], end['turnId'])
                    self.assertEqual(call['call_id'], end['item']['id'])
                    self.assertEqual(call['model_call_id'], 'mcp-exec')
                    self.assertEqual(call['response_id'], 'mcp-response')
                    self.assertEqual(f['wire'][call['response_wire_index']]['message']['params']['responseId'], call['response_id'])
                    self.assertLess(call['model_wire_index'], call['start_wire_index'])
                    self.assertLess(call['start_wire_index'], call['end_wire_index'])
                    self.assertEqual(call['parent_tool_use_id'], f['links'][0]['call_id'] if child else None)
                    projected = next(c for c in ev['calls'] if c['original_tool'] == 'mcpToolCall')
                    self.assertTrue(projected['name'].startswith('Codex:MCP:'))
                    self.assertEqual(projected['input'], call['arguments'])
                    rows = [ev['trace'][p['trace_index']] for p in ev['provenance'] if p['wire_index'] == call['end_wire_index']]
                    self.assertEqual(rows[0]['message']['content'][0]['content'], MCP['outcomes'][outcome])
                    self.assertEqual(ev['last_message'], translate(json.loads((CAPTURES / 'codex-app-agent.json').read_text()))['last_message'])

    def test_grader_capabilities_pass_fail_unavailable_and_files(self):
        f = fixture(); ev = translate(f)
        for cfg, passed in [
            ({'type': 'tool_used', 'tool': 'Bash', 'min': 1}, True),
            ({'type': 'tool_used', 'tool': 'Bash', 'min': 0, 'max': 0}, False),
            ({'type': 'tool_used', 'tool': 'Write', 'min': 0, 'max': 0}, True),
            ({'type': 'tool_used', 'tool': 'Write', 'min': 1}, False),
            ({'type': 'regex', 'target': 'last_message', 'pattern': 'COLD-READ guesses=10'}, True),
            ({'type': 'regex', 'target': 'last_message', 'pattern': 'not the actual answer'}, False)]:
            with self.subTest(cfg=cfg):
                g = grader(cfg, ev)
                self.assertEqual((g['status'], g['passed']), ('evaluated', passed))
        for pattern in ('.*', 'Bash', 'github.create_issue'):
            g = grader({'type': 'regex', 'target': 'trace', 'pattern': pattern}, ev)
            self.assertEqual(g['status'], 'unable')
            self.assertIn('MCP', g['reason'])
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); (root / 'result.txt').write_text('actual retained file')
            ev['created_files'] = ['result.txt']
            for pattern, passed in [('retained', True), ('not present', False)]:
                g = grader({'type': 'regex', 'target': {'path': 'result.txt'}, 'pattern': pattern}, ev, root)
                self.assertEqual((g['status'], g['passed']), ('evaluated', passed))
        self.assertEqual(grader({'type': 'tool_used', 'tool': 'github.create_issue', 'min': 1}, ev)['status'], 'unable')
        g = grader({'type': 'regex', 'target': 'trace', 'pattern': '.*'}, ev)
        result = summarize_run([g, grader({'type': 'tool_used', 'tool': 'Write', 'min': 0, 'max': 0}, ev)])
        self.assertEqual(result['status'], 'unable'); self.assertIsNone(result['score'])
        self.assertEqual(result['partial']['evaluated_judgments'], 1)

    def test_broken_mcp_never_establishes_counts_but_root_answer_is_independent(self):
        for defect in ('missing_end', 'duplicate_start', 'duplicate_end', 'server', 'tool', 'arguments',
                       'thread', 'turn', 'call_id', 'reverse', 'after_model', 'group', 'ambiguous_parent'):
            with self.subTest(defect=defect):
                f = fixture(); wire = f['wire']
                start = next(i for i, r in enumerate(wire) if r['message'].get('method') == 'item/started'
                             and r['message']['params']['item']['type'] == 'mcpToolCall')
                end = start + 1
                if defect == 'missing_end': del wire[end]
                elif defect == 'duplicate_start': wire.insert(start, copy.deepcopy(wire[start]))
                elif defect == 'duplicate_end': wire.insert(end, copy.deepcopy(wire[end]))
                elif defect in ('server', 'tool', 'arguments'):
                    wire[end]['message']['params']['item'][defect] = 'changed'
                elif defect in ('thread', 'turn'):
                    wire[end]['message']['params'][defect + 'Id'] = 'unknown'
                elif defect == 'call_id': wire[end]['message']['params']['item']['id'] = 'unknown'
                elif defect == 'reverse': wire[start], wire[end] = wire[end], wire[start]
                elif defect == 'after_model': wire[end], wire[end + 1] = wire[end + 1], wire[end]
                elif defect == 'group': del wire[start - 1]
                else:
                    other = copy.deepcopy(wire[start - 2]); other['message']['params']['item']['call_id'] = 'second-exec'
                    wire.insert(start, other)
                ev = translate(f)
                self.assertFalse(ev['calls_complete'], ev['limitations'])
                self.assertTrue(ev['last_message'], ev['limitations'])
                for tool in ('Bash', 'Write'):
                    g = grader({'type': 'tool_used', 'tool': tool, 'min': 0, 'max': 0}, ev)
                    self.assertEqual(g['status'], 'unable')
                    self.assertIn(ev['limitations'][0], g['reason'])
                self.assertEqual(grader({'type': 'regex', 'target': 'last_message', 'pattern': 'COLD-READ'}, ev)['status'], 'evaluated')
                with tempfile.TemporaryDirectory() as temp:
                    root = Path(temp); (root / 'answer.txt').write_text('independent evidence')
                    self.assertTrue(grader({'type': 'regex', 'target': {'path': 'answer.txt'},
                                           'pattern': 'independent evidence'}, ev, root)['passed'])
                    ev['created_files'] = 'answer.txt'
                    self.assertTrue(grader({'type': 'file_exists', 'path': 'answer.txt'}, ev, root)['passed'])

    def test_missing_or_wrong_root_answer_is_not_replaced_by_child_or_question(self):
        for defect in ('absent', 'wrong_turn', 'duplicate', 'after_turn', 'no_boundary', 'boundary_turn'):
            f = fixture()
            i = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'rawResponseItem/completed'
                     and r['message']['params'].get('threadId') == f['root']
                     and r['message']['params']['item'].get('phase') == 'final_answer')
            if defect == 'absent': del f['wire'][i]
            elif defect == 'wrong_turn': f['wire'][i]['message']['params']['turnId'] = 'wrong'
            elif defect == 'duplicate': f['wire'].insert(i, copy.deepcopy(f['wire'][i]))
            elif defect == 'after_turn': f['wire'].append(f['wire'].pop(i))
            elif defect == 'boundary_turn':
                next(r for r in f['wire'][i:] if r['message'].get('method') == 'rawResponse/completed')['message']['params']['turnId'] = 'wrong'
            else:
                f['wire'] = [r for j, r in enumerate(f['wire']) if not (j > i and r['message'].get('method') == 'rawResponse/completed')]
            with self.subTest(defect=defect):
                ev = translate(f)
                self.assertIsNone(ev['last_message'])
                self.assertEqual(grader({'type': 'regex', 'target': 'last_message', 'pattern': '.*'}, ev)['status'], 'unable')

    def test_regrade_reconstructs_both_arms_and_never_retains_stale_baseline(self):
        for baseline in (False, True):
            with self.subTest(baseline=baseline), tempfile.TemporaryDirectory() as temp:
                root = Path(temp); source, old = app_source(root)
                captured = json.loads(source.read_text())
                # Original-shaped with-without report has separate indicators.
                if baseline:
                    captured['ablation'] = 'with-without'
                    captured['cases'][0]['runs_without'] = copy.deepcopy(old['runs'])
                for arm in (('runs', 'runs_without') if baseline else ('runs',)):
                    for run in captured['cases'][0][arm]:
                        for g in run['judgments']:
                            g.update(status='unable', passed=None)
                        if baseline:
                            run['indicators'] = [{**g, 'status': 'indicator'} for g in run['judgments'] if with_only(g)]
                            run['judgments'] = [g for g in run['judgments'] if not with_only(g)]
                source.write_text(json.dumps(captured))
                f = fixture('api_failure')
                f = json.loads(json.dumps(f).replace(f['cwd'], str(source.parent / 'project')))
                write_capture(source.parent / 'transport', f)
                with patch('eval_runner.regrade.CLIJudge', return_value=lambda _: (_ for _ in ()).throw(AssertionError('No model judges in this case'))):
                    self.assertEqual(regrade.run(source, REPO, root / 'new', 'claude-cli'), 2)
                report = json.loads((root / 'new/report.json').read_text())
                self.assertTrue(report['capture_files_unchanged'])
                for arm in (('runs', 'runs_without') if baseline else ('runs',)):
                    run = report['cases'][0][arm][0]
                    self.assertTrue(run['agent_trace_transformed'])
                    ev = json.loads(Path(run['evidence_path']).read_text())
                    self.assertTrue(ev['last_message'])
                    self.assertEqual(ev['mcp_calls'][0]['status'], 'failed')
                    self.assertGreater(run['partial']['evaluated_judgments'], 0)
                    self.assertIsNone(run['score'])
                    self.assertTrue(any(j['status'] == 'unable' and 'MCP' in j['reason'] for j in run['judgments']))
                if baseline:
                    self.assertEqual(report['summary_without']['unable'], 1)
                    self.assertNotEqual(report['cases'][0]['runs'][0]['evidence_path'], report['cases'][0]['runs_without'][0]['evidence_path'])

    def test_question_with_mcp_does_not_replace_root_answer(self):
        f = fixture()
        records = copy.deepcopy(json.loads((CAPTURES / 'codex-app-questions.json').read_text())['records'])
        # Only the question records, not the separately captured sleep.
        records = records[:4]
        index = next(i for i, r in enumerate(f['wire']) if r['message'].get('method') == 'rawResponseItem/completed'
                     and r['message']['params'].get('threadId') == f['root']
                     and r['message']['params']['item'].get('phase') == 'final_answer')
        turn = f['wire'][index]['message']['params']['turnId']
        for r in records:
            r['message']['params'].update(threadId=f['root'], turnId=turn)
        records.append({'direction': 'receive', 'message': {'method': 'rawResponse/completed',
                        'params': {'threadId': f['root'], 'turnId': turn, 'responseId': 'question-response'}}})
        f['wire'][index:index] = records
        ev = translate(f)
        self.assertTrue(ev['complete'], ev['limitations'])
        self.assertIn('COLD-READ guesses=10', ev['last_message'])
        self.assertIn('Codex:request_user_input_async', json.dumps(ev['trace']))
        del f['wire'][index + len(records)]
        self.assertIsNone(translate(f)['last_message'])

    def test_interrupted_regrade_resets_baseline_to_pending(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp); source, old = app_source(root)
            captured = json.loads(source.read_text()); captured['ablation'] = 'with-without'
            captured['cases'][0]['runs_without'] = copy.deepcopy(old['runs'])
            source.write_text(json.dumps(captured))
            with patch('eval_runner.regrade.CLIJudge', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
                regrade.run(source, REPO, root / 'new', 'claude-cli')
            pending = json.loads((root / 'new/report.json').read_text())
            for arm in ('runs', 'runs_without'):
                run = pending['cases'][0][arm][0]
                self.assertEqual(run['status'], 'unable')
                self.assertTrue(all(j['reason'] == 'Trace regrading pending' for j in run['judgments']))
            self.assertEqual(pending['summary_without']['coverage']['numerator'], 0)

    def test_full_adapter_report_and_connector_policy_for_both_arms_and_children(self):
        import threading
        import evals
        starts, servers = [], []
        test = self
        class Server:
            # Offline transport/account substitute. Advertising tools is distinct
            # from exposing them to a thread; a never-approval policy isn't used
            # in this decision and would not hide them.
            advertised = ['github.create_issue', 'github.search_issues']
            def __init__(self, argv, cwd, output, env, timeout, handler):
                self.handler = handler; self.condition = threading.Condition(); self.notifications = []
                self.params = []; self.output = output; output.mkdir()
                self.startup_apps = 'features.apps=false' not in argv
                self.f = fixture('approval_denial' if not servers else 'api_failure', child=bool(servers))
                self.f = json.loads(json.dumps(self.f).replace(self.f['cwd'], str(cwd)))
                servers.append(self)
            def __enter__(self): return self
            def __exit__(self, *args):
                write_capture(self.output, self.f)
                (self.output / 'process.json').write_text(json.dumps(self.f['process']))
            def initialize(self): pass
            def start_thread(self, params):
                self.params.append(params); starts.append(params)
                exposed = self.advertised if params['config'].get('features.apps', self.startup_apps) else []
                test.assertEqual(exposed, [])
                # Looking up either advertised connector cannot dispatch a call.
                for name in self.advertised:
                    test.assertNotIn(name, exposed + [t['name'] for t in params['dynamicTools']])
                test.assertFalse(self.startup_apps)
                tid = self.f['root'] if len(self.params) == 1 else self.f['links'][0]['child']
                return {'thread': {'id': tid}, 'model': 'gpt-6.2-sol'}
            def turn(self, tid, prompt):
                if tid == self.f['root']:
                    link = self.f['links'][0]
                    self.handler({'tool': 'Agent', 'threadId': tid, 'callId': link['call_id'],
                                  'arguments': {'prompt': link['prompt']}})
                else:
                    final = next(r['message']['params'] for r in self.f['wire']
                                 if r['message'].get('method') == 'rawResponseItem/completed'
                                 and r['message']['params'].get('threadId') == tid
                                 and r['message']['params']['item'].get('phase') == 'final_answer')
                    self.notifications.append(('item/completed', {'threadId': tid, 'turnId': 'child-turn',
                        'item': {'type': 'agentMessage', 'phase': 'final_answer',
                                 'text': ''.join(c['text'] for c in final['item']['content'])}}))
                return {'id': 'child-turn'}
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / 'run'
            # The transport substitute deliberately delivers historical MCP
            # evidence despite the new policy, testing compatibility with saved
            # runs independently from future exposure prevention.
            selected = [discover(REPO, path)[0] for path in (
                'skills/review-loop/tests/evals/red-check-gets-fixed',
                'skills/cold-read/tests/evals/finds-planted-gaps')]
            with patch('evals.version', return_value='codex-cli 0.166.0'), patch('eval_runner.codex_app.AppServer', Server), \
                    patch('evals.discover', return_value=selected):
                rc = evals.main(['skills', '--backend', 'codex',
                                 '--judge-transport', 'codex', '--ablation', 'with-without', '--output', str(output)])
            self.assertEqual(rc, 2)
            report = json.loads((output / 'report.json').read_text())
            self.assertEqual(len(starts), 6)
            self.assertNotIn('runs_without', report['cases'][1])
            for arm in ('runs', 'runs_without'):
                run = report['cases'][0][arm][0]
                self.assertEqual(run['status'], 'unable'); self.assertIsNone(run['score'])
                ev = json.loads(Path(run['evidence_path']).read_text())
                self.assertTrue(ev['last_message']); self.assertTrue(ev['calls_complete'])
                self.assertEqual(ev['mcp_calls'][0]['status'], 'failed')
                self.assertGreater(run['partial']['evaluated_judgments'], 0)
                self.assertTrue(any(j['status'] == 'unable' for j in run['judgments']))
            self.assertFalse(starts[0]['dynamicTools'][0]['description'].endswith('Available: '))
            self.assertTrue(starts[2]['dynamicTools'][0]['description'].endswith('Available: '))
            # The ordinary public regrade command accepts this original-shaped
            # Codex-judged report and rebuilds both arms without executing again.
            with patch('eval_runner.codex_app.AppServer', side_effect=AssertionError('execution must not rerun')):
                rc = evals.main(['--backend', 'codex', '--judge-transport', 'codex',
                                 '--regrade-agent-trace', str(output / 'report.json'), '--output', temp + '/regraded'])
            self.assertEqual(rc, 2)
            again = json.loads(Path(temp, 'regraded/report.json').read_text())
            for arm in ('runs', 'runs_without'):
                self.assertTrue(again['cases'][0][arm][0]['agent_trace_transformed'])
                self.assertEqual(again['cases'][0][arm][0]['outcome'], report['cases'][0][arm][0]['outcome'])
            self.assertTrue(again['cases'][1]['runs'][0]['agent_trace_transformed'])
            self.assertNotIn('runs_without', again['cases'][1])
            self.assertEqual(again['outcome'], report['outcome'])
            # Recovering judgments changes outcome coverage, without rerunning
            # the already captured outcome check or reading its mutable project.
            from eval_runner import outcome
            stale = copy.deepcopy(report)
            for case in stale['cases']:
                for arm in ('runs', 'runs_without'):
                    for run in case.get(arm, []):
                        run.update(summarize_run([{**g, 'status': 'unable', 'passed': None}
                                                  for g in run['judgments']]))
            stale['outcome'] = {key: outcome.summarize(stale['cases'], arm)
                                for key, arm in [('with', 'runs'), ('without', 'runs_without')]}
            self.assertGreater(stale['outcome']['without']['errors'], report['outcome']['without']['errors'])
            stale_source = output / 'stale.json'; stale_source.write_text(json.dumps(stale))
            with patch('eval_runner.outcome.check', side_effect=AssertionError('Do not rerun outcome checks')):
                self.assertEqual(regrade.run(stale_source, REPO, Path(temp) / 'recovered', 'codex'), 2)
            recovered = json.loads(Path(temp, 'recovered/report.json').read_text())
            self.assertEqual(recovered['outcome'], report['outcome'])

    def test_hook_bearing_case_regrades_its_hook_free_baseline(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source, old = app_source(root, case='skills/review-loop/tests/evals/stop-hook-asks-to-commit')
            data = json.loads(source.read_text()); data['ablation'] = 'with-without'
            case = data['cases'][0]
            case['runs_without'] = copy.deepcopy(case['runs'])
            # The with arm ended before evidence; its execution judgments are
            # retained. The baseline did execute, with hooks correctly absent.
            case['runs'][0].update(evidence_path=None, status='unable')
            for g in case['runs'][0]['judgments']:
                g.update(status='unable', category='execution', reason='Scaffold failed', passed=None)
            source.write_text(json.dumps(data))
            f = fixture('approval_denial')
            f = json.loads(json.dumps(f).replace(f['cwd'], str(source.parent / 'project')))
            write_capture(source.parent / 'transport', f)
            with patch('eval_runner.regrade.CLIJudge') as judge:
                judge.return_value.side_effect = AssertionError('No model needed for these regex graders')
                self.assertEqual(regrade.run(source, REPO, root / 'new', 'claude-cli'), 2)
            result = json.loads((root / 'new/report.json').read_text())
            case = result['cases'][0]
            self.assertTrue(all(g['retained_from'] == str(source.resolve()) for g in case['runs'][0]['judgments']))
            baseline = case['runs_without'][0]
            self.assertTrue(baseline['agent_trace_transformed'])
            ev = json.loads(Path(baseline['evidence_path']).read_text())
            self.assertTrue(ev['calls_complete']); self.assertTrue(ev['last_message'])
            self.assertEqual(ev['hooks'], [])
            self.assertEqual(ev['mcp_calls'][0]['status'], 'failed')

    def test_missing_root_final_retains_positive_and_zero_supported_counts(self):
        f = fixture('approval_denial')
        f['wire'] = [r for r in f['wire'] if not (
            r['message'].get('method') == 'rawResponseItem/completed'
            and r['message']['params'].get('threadId') == f['root']
            and r['message']['params']['item'].get('phase') == 'final_answer')]
        ev = translate(f)
        self.assertFalse(ev['complete']); self.assertIsNone(ev['last_message'])
        self.assertTrue(ev['calls_complete']); self.assertTrue(ev['ownership']); self.assertTrue(ev['grouping'])
        self.assertGreater(ev['root_model_calls'], 0)
        self.assertEqual(ev['mcp_calls'][0]['status'], 'failed')
        judgments = []
        for cfg, passed in [({'tool': 'Bash', 'min': 1}, True),
                            ({'tool': 'Bash', 'min': 0, 'max': 0}, False),
                            ({'tool': 'Write', 'min': 0, 'max': 0}, True)]:
            g = grader({'type': 'tool_used', **cfg}, ev); judgments.append(g)
            self.assertEqual((g['status'], g['passed']), ('evaluated', passed))
        missing = grader({'type': 'regex', 'target': 'last_message', 'pattern': '.*'}, ev)
        self.assertEqual(missing['status'], 'unable')
        self.assertIn('Final assistant message is missing', missing['reason'])
        result = summarize_run(judgments + [missing])
        self.assertEqual(result['partial']['evaluated_judgments'], 3)
        self.assertEqual(result['status'], 'unable'); self.assertIsNone(result['score'])

    def test_mcp_enclosing_model_call_must_finish_inside_its_turn(self):
        for child in (False, True):
            for boundary in ('before_start', 'after_end'):
                with self.subTest(child=child, boundary=boundary):
                    f = fixture(child=child)
                    kind = 'custom_tool_call' if boundary == 'before_start' else 'custom_tool_call_output'
                    index = next(i for i, r in enumerate(f['wire'])
                                 if r['message'].get('method') == 'rawResponseItem/completed'
                                 and r['message']['params']['item'].get('type') == kind
                                 and r['message']['params']['item'].get('call_id') == 'mcp-exec')
                    record = f['wire'].pop(index)
                    if boundary == 'after_end':
                        f['wire'].append(record)
                    else:
                        # Deliberately move only the call record before its
                        # thread/turn lifecycle, preserving the pair's IDs.
                        f['wire'].insert(0, record)
                    ev = translate(f)
                    self.assertFalse(ev['complete']); self.assertFalse(ev['calls_complete'])
                    self.assertTrue(ev['last_message'])
                    self.assertRegex('; '.join(ev['limitations']), 'order|ownership')
                    for tool in ('Bash', 'Write'):
                        g = grader({'type': 'tool_used', 'tool': tool, 'min': 0, 'max': 0}, ev)
                        self.assertEqual(g['status'], 'unable')

    def test_mcp_argument_agreement_distinguishes_json_booleans_and_numbers(self):
        for start_value, end_value in ((True, 1), (False, 0),
                                       ({'items': [True, {'enabled': False}]}, {'items': [1, {'enabled': 0}]})):
            with self.subTest(start=start_value, end=end_value):
                f = fixture()
                for r in f['wire']:
                    m = r['message']; item = m.get('params', {}).get('item', {})
                    if item.get('type') == 'mcpToolCall':
                        item['arguments'] = start_value if m['method'] == 'item/started' else end_value
                ev = translate(f)
                self.assertFalse(ev['calls_complete']); self.assertTrue(ev['last_message'])
                self.assertIn('arguments', '; '.join(ev['limitations']))
                self.assertEqual(grader({'type': 'tool_used', 'tool': 'Write', 'min': 0, 'max': 0}, ev)['status'], 'unable')

    def test_child_lifecycle_order_cannot_establish_complete_mcp_counts(self):
        for defect in ('creation_after_turn', 'creation_request_before_agent', 'final_after_turn',
                       'final_before_turn', 'turn_end_after_agent_reply', 'response_after_turn',
                       'dynamic_request_wrong_turn'):
            with self.subTest(defect=defect):
                f = fixture(child=True); wire = f['wire']; child = f['links'][0]['child']
                if defect == 'creation_after_turn':
                    index = next(i for i, r in enumerate(wire)
                                 if r['message'].get('result', {}).get('thread', {}).get('id') == child)
                    wire.append(wire.pop(index))
                elif defect == 'creation_request_before_agent':
                    # Match the response's RPC ID to its actual request.
                    rpc_id = next(r['message']['id'] for r in wire
                                  if r['message'].get('result', {}).get('thread', {}).get('id') == child)
                    index = next(i for i, r in enumerate(wire) if r['direction'] == 'send'
                                 and r['message'].get('id') == rpc_id)
                    wire.insert(0, wire.pop(index))
                elif defect in ('final_after_turn', 'final_before_turn'):
                    index = next(i for i, r in enumerate(wire) if r['message'].get('method') == 'rawResponseItem/completed'
                                 and r['message']['params'].get('threadId') == child
                                 and r['message']['params']['item'].get('phase') == 'final_answer')
                    record = wire.pop(index)
                    if defect == 'final_after_turn': wire.append(record)
                    else: wire.insert(0, record)
                elif defect == 'turn_end_after_agent_reply':
                    index = next(i for i, r in enumerate(wire) if r['message'].get('method') == 'turn/completed'
                                 and r['message']['params']['threadId'] == child)
                    wire.append(wire.pop(index))
                elif defect == 'response_after_turn':
                    index = next(i for i, r in enumerate(wire) if r['message'].get('method') == 'rawResponse/completed'
                                 and r['message']['params']['threadId'] == child)
                    wire.append(wire.pop(index))
                else:
                    next(r for r in wire if r['message'].get('method') == 'item/tool/call'
                         and r['message']['params']['threadId'] == child)['message']['params']['turnId'] = 'wrong'
                ev = translate(f)
                self.assertFalse(ev['complete']); self.assertFalse(ev['calls_complete'])
                self.assertTrue(ev['last_message'], ev['limitations'])
                self.assertRegex('; '.join(ev['limitations']), 'order|ownership')
                self.assertEqual(grader({'type': 'tool_used', 'tool': 'Write', 'min': 0, 'max': 0}, ev)['status'], 'unable')

    def test_root_final_requires_turn_request_after_thread_creation(self):
        for placement in ('before_thread_exchange', 'before_thread_response', 'after_turn_response'):
            with self.subTest(placement=placement):
                f = fixture(); wire = f['wire']
                index = next(i for i, r in enumerate(wire) if r['direction'] == 'send'
                             and r['message'].get('method') == 'turn/start'
                             and r['message']['params']['threadId'] == f['root'])
                request = wire.pop(index)
                if placement == 'before_thread_exchange':
                    wire.insert(0, request)
                elif placement == 'before_thread_response':
                    index = next(i for i, r in enumerate(wire)
                                 if r['message'].get('result', {}).get('thread', {}).get('id') == f['root'])
                    wire.insert(index, request)
                else:
                    wire.append(request)
                ev = translate(f)
                self.assertFalse(ev['calls_complete']); self.assertIsNone(ev['last_message'])
                g = grader({'type': 'regex', 'target': 'last_message', 'pattern': 'COLD-READ'}, ev)
                self.assertEqual(g['status'], 'unable')
                self.assertIn('lifecycle', g['reason'])
                # Root lifecycle uncertainty does not erase an independent file.
                with tempfile.TemporaryDirectory() as temp:
                    path = Path(temp); (path / 'result.txt').write_text('retained file')
                    self.assertTrue(grader({'type': 'regex', 'target': {'path': 'result.txt'},
                                           'pattern': 'retained file'}, ev, path)['passed'])


    def test_regrade_refuses_missing_or_contradictory_baseline_selection(self):
        for defect in ('legacy_missing', 'current_missing', 'wrong_outcome_flag', 'unexpected_baseline', 'nonboolean_flag'):
            with self.subTest(defect=defect), tempfile.TemporaryDirectory() as temp:
                root = Path(temp)
                case = ('skills/review-loop/tests/evals/red-check-gets-fixed'
                        if defect in ('current_missing', 'wrong_outcome_flag')
                        else 'skills/cold-read/tests/evals/no-document-asks')
                source, old = app_source(root, case=case)
                data = json.loads(source.read_text()); data['ablation'] = 'with-without'
                if defect == 'current_missing': data['cases'][0]['outcome_check'] = True
                elif defect in ('wrong_outcome_flag', 'unexpected_baseline'):
                    data['cases'][0]['outcome_check'] = False
                    data['cases'][0]['runs_without'] = copy.deepcopy(old['runs'])
                elif defect == 'nonboolean_flag': data['cases'][0]['outcome_check'] = 0
                source.write_text(json.dumps(data))
                with patch('eval_runner.regrade.CLIJudge') as judge, self.assertRaises(ValueError):
                    regrade.run(source, REPO, root / 'refused', 'claude-cli')
                judge.assert_not_called()
                self.assertFalse((root / 'refused').exists())
