"""Offline protocol and evidence regressions; live accuracy is measured separately."""
import json
import io
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import evals
from eval_runner import evidence, judge, regrade, structured_judge as structured
import test_agent_trace
import test_adapters


def llm_repo(root, case, graders, also=()):
    """A throwaway repo whose copy of the case has exactly these graders.

    Main's cases are graded by regex and tool counts now, so the llm paths
    regrading must still take are tested on a copy, never the sources."""
    repo = root / 'repo'
    skill = case.split('/tests/')[0]
    for name in (skill, *also):
        shutil.copytree(test_agent_trace.REPO / name, repo / name, symlinks=True)
    folder = repo / case / 'graders'
    shutil.rmtree(folder)
    folder.mkdir()
    for name, text in graders.items():
        (folder / name).write_text(text)
    return repo


class StructuredJudgeTests(unittest.TestCase):
    def response(self, verdict='PASS', quote='observed answer', source='E1'):
        return {'text': json.dumps({'verdict': verdict, 'reason': 'Evidence supports this criterion.',
                                   'citations': [{'source_id': source, 'quote': quote}]}),
                'model': structured.SETTINGS['model']}

    def test_strict_majority_with_abstention_and_no_word_scanning(self):
        for votes, expected in [(('PASS', 'PASS', 'UNABLE'), True),
                                (('FAIL', 'FAIL', 'PASS'), False),
                                (('PASS', 'FAIL', 'UNABLE'), None)]:
            answers = iter(self.response(v) for v in votes)
            def transport(text):
                response = next(answers)
                obj = json.loads(response['text'])
                obj['reason'] = 'The word FAIL in this explanation is not the verdict.'
                return {**response, 'text': json.dumps(obj)}
            result = judge.grade('criterion', 'last_message', 'observed answer', transport, 'evidence-v1')
            self.assertIs(result['passed'], expected)
            self.assertEqual(result['votes'], list(votes))
            self.assertEqual(result['judge']['protocol'], 'evidence-v1')

    def test_bad_json_invalid_citations_and_incomplete_responses_are_unavailable(self):
        invalid = ['PASS', '```json\n{}\n```', '{}', '[]',
                   '{"verdict":"PASS","verdict":"FAIL","reason":"x","citations":[]}',
                   self.response(quote='invented evidence')['text'],
                   self.response(source='E99')['text'],
                   self.response(quote=' ')['text'],
                   json.dumps({'verdict': 'PASS', 'reason': 'x', 'citations': []})]
        for raw in invalid:
            with self.subTest(raw=raw):
                result = judge.grade('criterion', 'last_message', 'observed answer',
                                     lambda _: {'text': raw}, 'evidence-v1')
                self.assertIsNone(result['passed'])
                self.assertIn('unavailable', result)
                self.assertEqual(result['responses'], [{'text': raw}])

    def test_citations_cannot_borrow_another_event_or_metadata(self):
        sources = structured.sources('trace', '\n'.join(json.dumps(x) for x in [
            {'type': 'assistant', 'text': 'first'}, {'type': 'user', 'text': 'second'}]))
        structured.parse(self.response(quote='second', source='E2')['text'], sources)
        for quote, source in [('second', 'E1'), ('trace_event', 'E1'), ('E1', 'E1')]:
            with self.assertRaises(ValueError):
                structured.parse(self.response(quote=quote, source=source)['text'], sources)

    def test_extra_citation_field_invalidates_even_a_third_pass_vote(self):
        malformed = json.loads(self.response()['text'])
        malformed['citations'][0]['command'] = None
        answers = iter([self.response(), self.response(), {'text': json.dumps(malformed)}])
        requests = []
        def transport(text):
            requests.append(text)
            return next(answers)
        result = judge.grade('criterion', 'last_message', 'observed answer', transport, 'evidence-v2')
        self.assertIsNone(result['passed'])
        self.assertEqual(result['unavailable'], 'Malformed evidence citation')
        self.assertEqual(len(result['responses']), 3)
        self.assertEqual(len(result['verdicts']), 2)
        self.assertIn('exactly two keys: source_id and quote', requests[0])
        self.assertIn('Additional keys are forbidden', requests[0])

    def test_single_json_fence_is_allowed_but_prose_and_multiple_answers_are_not(self):
        sources = structured.sources('last_message', 'observed answer')
        raw = self.response()['text']
        self.assertEqual(structured.parse('```json\n' + raw + '\n```', sources)['verdict'], 'PASS')
        for text in ['Here is my verdict:\n' + raw, raw + raw,
                     '```json\n' + raw + '\n```\nAnother answer',
                     '```json\n' + raw + '\n```\n```json\n' + raw + '\n```']:
            with self.assertRaises(ValueError):
                structured.parse(text, sources)

    def test_task_context_is_preserved_but_cannot_be_cited_as_observed_evidence(self):
        context = 'The five tasks are A, B, C, D and E.'
        def transport(text):
            payload = json.loads(text.rsplit('\n', 1)[-1])
            self.assertEqual(payload['task_context'], context)
            self.assertEqual(payload['criterion'], 'Those five are addressed.')
            return self.response(quote=context)
        result = judge.grade('Those five are addressed.', 'last_message', 'observed answer',
                             transport, 'evidence-v1', context)
        self.assertIsNone(result['passed'])
        self.assertIn('Citation is not', result['unavailable'])

    def test_pinned_model_matches_cli_api_and_observed_response(self):
        expected = 'claude-opus-5-5'
        transport = judge.CLIJudge(Path('/unused'), 'evidence-v1')
        self.assertEqual(transport.argv[transport.argv.index('--model') + 1], expected)
        api = judge.APIJudge('evidence-v1')
        self.assertEqual(api.request('text')['model'], expected)
        with patch('eval_runner.judge.call', return_value={'text': 'raw'}) as call:
            api('text')
            call.assert_called_once_with('text', 'evidence-v1')
        with tempfile.TemporaryDirectory() as temp:
            def process(argv, cwd, output, timeout, env=None, stdin=None):
                output.mkdir(parents=True)
                body = test_adapters.AdapterTests.cli_result(self.response()['text'])
                usage = body['modelUsage'].pop(judge.PROFILE['model'])
                usage['canonicalModel'] = expected
                body['modelUsage'][expected] = usage
                (output / 'stdout').write_text(json.dumps(body))
                return {'stdout': str(output / 'stdout'), 'returncode': 0, 'timeout': False}
            with patch('eval_runner.judge.version', return_value='2.1.314 (Claude Code)'), patch('eval_runner.judge.run', process):
                result = judge.grade('criterion', 'last_message', 'observed answer',
                                     judge.CLIJudge(Path(temp), 'evidence-v1'), 'evidence-v1')
            self.assertTrue(result['passed'])
            self.assertEqual({r['model'] for r in result['responses']}, {expected})
        wrong = lambda _: self.response() | {'model': judge.PROFILE['model']}
        self.assertIsNone(judge.grade('criterion', 'last_message', 'observed answer', wrong, 'evidence-v1')['passed'])

    def test_api_request_and_response_use_the_selected_model_without_fallback(self):
        for returned, expected in [('claude-opus-5-5', True), ('claude-haiku-5-5', None)]:
            requests = []
            def urlopen(request, timeout):
                body = json.loads(request.data)
                requests.append(body)
                self.assertEqual(body['model'], 'claude-opus-5-5')
                self.assertEqual(body['tools'], [])
                events = [
                    {'type': 'message_start', 'message': {'model': returned}},
                    {'type': 'content_block_delta', 'delta': {'type': 'text_delta', 'text': self.response()['text']}},
                    {'type': 'message_delta', 'delta': {'stop_reason': 'end_turn'}},
                    {'type': 'message_stop'}]
                return io.BytesIO(''.join('data: ' + json.dumps(e) + '\n' for e in events).encode())
            with patch.dict(os.environ, {'ANTHROPIC_API_KEY': 'offline-test-only'}), patch('eval_runner.judge.urllib.request.urlopen', urlopen):
                result = judge.grade('criterion', 'last_message', 'observed answer', scoring='evidence-v1')
            self.assertIs(result['passed'], expected)
            self.assertEqual(result['request']['model'], 'claude-opus-5-5')
            self.assertEqual(len(requests), 3 if expected else 1)

    def test_complete_trace_keeps_middle_and_decoded_tool_results(self):
        events = [{'type': 'assistant', 'message': {'content': [{'type': 'text', 'text': 'outer'}]}}
                  for _ in range(30)]
        events[15] = {'type': 'user', 'parent_tool_use_id': 'child', 'message': {'content': [
            {'type': 'tool_result', 'tool_use_id': 'actual-call', 'content': 'middle "result"\nnext'}]}}
        ev = {'complete': True, 'trace_regex': True, 'ownership': True, 'trace': events}
        grader = {'text': 'The actual middle result occurred.', 'config': {'type': 'llm', 'focus': 'trace'}}
        calls = []
        def transport(text):
            payload = json.loads(text.rsplit('\n', 1)[-1])
            calls.append(payload)
            self.assertEqual(len(payload['sources']), 30)
            self.assertEqual(payload['sources'][15]['record'], events[15])
            return self.response(quote='middle "result"\nnext', source='E16')
        result = evidence.grade(grader, ev, Path('/unused'), transport, 'evidence-v1')
        self.assertTrue(result['passed'])
        self.assertEqual(len(calls), 3)
        self.assertNotIn('middle', evidence.text_target('trace', ev, Path('/unused'), True))
        ev['complete'] = False;ev['limitations'] = ['incomplete capture']
        evidence.grade(grader, ev, Path('/unused'), transport, 'evidence-v1')
        self.assertEqual(len(calls), 3)

    def test_oversized_and_elided_trace_are_unavailable_without_calls(self):
        for target, text in [('last_message', 'x' * (structured.LIMIT + 1)),
                             ('trace', '{"type":"assistant"}\n[…10 messages elided…]')]:
            with patch('eval_runner.judge.call') as transport:
                result = judge.grade('criterion', target, text, transport, 'evidence-v1')
                self.assertIsNone(result['passed'])
                transport.assert_not_called()

    def test_authoritative_file_metadata_and_native_profile_remain_distinct(self):
        source = structured.sources({'source': 'file', 'path': 'calc.py'}, 'file contents')[0]
        self.assertEqual(source, {'id': 'E1', 'kind': 'final_file', 'path': 'calc.py', 'text': 'file contents'})
        self.assertNotIn('protocol', judge.profile('claude-cli'))
        self.assertEqual(judge.profile('claude-cli', 'evidence-v1')['protocol'], 'evidence-v1')
        with tempfile.TemporaryDirectory() as temp, self.assertRaises(SystemExit):
            evals.main(['--backend', 'claude', '--judge-profile', 'evidence-v1', '--output', temp + '/new'])

    def test_regrade_uses_saved_answer_and_complete_trace_without_execution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            repo = llm_repo(root, 'skills/cold-read/tests/evals/no-document-asks', {
                '01-asks.md': '---\ntype: llm\nfocus: last_message\nweight: 1\n---\n\nThe reply asks which document to read.\n',
                '02-no-reader.md': '---\ntype: llm\nfocus: trace\nweight: 1\n---\n\nThe run starts no reader.\n'})
            source, old = test_agent_trace.RegradeTests().source(root, repo)
            original_bytes = source.read_bytes()
            def transport(text):
                payload = json.loads(text.rsplit('\n', 1)[-1])
                source = payload['sources'][0]
                if source['kind'] == 'final_answer':
                    self.assertEqual(source['text'], 'original retained evidence')
                    quote = source['text']
                else:
                    quote = source['record']['type']
                return self.response(quote=quote)
            transport.profile = judge.profile('claude-cli', 'evidence-v1')
            with patch('eval_runner.regrade.CLIJudge', return_value=transport), patch('eval_runner.codex.execute') as execute:
                self.assertEqual(regrade.run(source, repo, root / 'new', 'claude-cli', 'evidence-v1'), 0)
                execute.assert_not_called()
            result = json.loads((root / 'new/report.json').read_text())
            self.assertEqual(result['cases'][0]['judge']['protocol'], 'evidence-v1')
            self.assertEqual([g['status'] for g in result['cases'][0]['runs'][0]['judgments']], ['evaluated', 'evaluated'])
            self.assertTrue(all(g['judge']['protocol'] == 'evidence-v1' for g in result['cases'][0]['runs'][0]['judgments'] if g['config']['type'] == 'llm'))
            self.assertEqual(source.read_bytes(), original_bytes)
            self.assertTrue(result['capture_files_unchanged'])

    def test_regrade_file_uses_capture_even_if_project_changed_or_disappeared(self):
        for missing in (False, True):
            with self.subTest(missing=missing), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                case = 'skills/distill-loop/tests/evals/too-big-no-cut'
                first = (test_agent_trace.REPO / case / 'graders/01-goal-is-one-piece.md').read_text()
                repo = llm_repo(root, case, {'01-goal-is-one-piece.md': first, '02-file.md':
                    '---\ntype: llm\nfocus: { source: file, path: docs/next-step.md }\nweight: 1\n---\n\nThe document keeps one goal.\n'},
                    also=['skills/cold-read'])
                source, old = test_agent_trace.RegradeTests().source(root, repo)
                original = test_agent_trace.discover(repo, case)[0]
                for key in ('id', 'identity', 'skills', 'settings'):
                    old[key] = original[key]
                old['runs'][0]['judgments'] = [
                    {**g, 'status': 'evaluated', 'passed': True, 'evidence': {'text': 'captured file'}}
                    for g in original['graders']]
                if missing:
                    del old['runs'][0]['judgments'][1]['evidence']
                source.write_text(json.dumps({'cases': [old], 'sources_unchanged': True}))
                project = source.parent / 'project'
                (project / 'docs').mkdir(parents=True)
                (project / 'docs/next-step.md').write_text('mutated project file')
                def transport(text):
                    payload = json.loads(text.rsplit('\n', 1)[-1])
                    self.assertEqual(payload['task_context'], original['prompt'])
                    self.assertEqual(payload['sources'][0]['kind'], 'final_file')
                    self.assertEqual(payload['sources'][0]['text'], 'captured file')
                    return self.response(quote='captured file')
                with patch('eval_runner.regrade.CLIJudge', return_value=transport):
                    regrade.run(source, repo, root / 'new', 'claude-cli', 'evidence-v1')
                record = json.loads((root / 'new/report.json').read_text())['cases'][0]
                judgment = record['runs'][0]['judgments'][1]
                self.assertIs(judgment['passed'], None if missing else True)
                self.assertEqual(judgment['status'], 'unable' if missing else 'evaluated')
                if missing:
                    self.assertIn('not captured', judgment['reason'])
                self.assertEqual(record['judge'], record['runs'][0]['judge'])

    def test_regrade_cannot_label_new_scoring_as_native(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            source, old = test_agent_trace.RegradeTests().source(root)
            old['judge'] = judge.profile('claude-cli', 'evidence-v1') | {'requested_model': 'opus'}
            source.write_text(json.dumps({'cases': [old], 'sources_unchanged': True}))
            with patch('eval_runner.regrade.CLIJudge') as transport, self.assertRaisesRegex(ValueError, 'as native'):
                regrade.run(source, test_agent_trace.REPO, root / 'new', 'claude-cli')
            transport.assert_not_called()
            self.assertFalse((root / 'new').exists())

    def test_cli_forwards_profile_and_chooses_its_pinned_model(self):
        with tempfile.TemporaryDirectory() as temp:
            with patch('eval_runner.codex.execute', return_value={}) as execute, patch('evals.version', return_value='codex-cli 0.166.0'):
                evals.main(['skills/cold-read/tests/evals/no-document-asks', '--backend', 'codex',
                            '--judge-profile', 'evidence-v1', '--output', temp + '/new'])
            self.assertEqual(execute.call_args.args[-1], 'opus')
            self.assertEqual(execute.call_args.kwargs['scoring'], 'evidence-v1')
            with patch('eval_runner.regrade.run', return_value=0) as regrade_run:
                evals.main(['--backend', 'codex', '--judge-profile', 'evidence-v1',
                            '--regrade-agent-trace', temp + '/source.json', '--output', temp + '/newer'])
            self.assertEqual(regrade_run.call_args.args[-1], 'evidence-v1')


if __name__ == '__main__':
    unittest.main()
