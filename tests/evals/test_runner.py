"""Offline evidence tests: no execution backend, network, or model calls."""
import copy
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from eval_runner import claude, codex, judge
from eval_runner.core import aggregate, discover, summarize_run, unavailable
from eval_runner.evidence import codex_events, grade

REPO = Path(__file__).resolve().parents[2]


def g(kind='regex', **config):
    return {'name': 'original', 'path': 'original/graders/01.md', 'sha256': 'content-id',
            'config': {'type': kind, 'weight': 1, **config}, 'text': 'Original judgment prose.'}


def observed(text='PASS'):
    return {'complete': True, 'trace_regex': True, 'ownership': True, 'grouping': True,
            'trace': [], 'calls': [], 'last_message': text, 'limitations': []}


class GradingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.project = Path(self.temp.name)

    def test_js_regex_targets_flags_negative_and_counts(self):
        for target in ('last_message', {'source': 'file', 'path': 'answer.txt'}):
            (self.project / 'answer.txt').write_text('HELLO hello')
            e = observed('HELLO hello')
            for mode, expected in [('contains', True), ('not_contains', False), ('count:2', True), ('count:1', False)]:
                result = grade(g(target=target, pattern=r'(?<=\b)hello\b', flags='i', match=mode), e, self.project)
                self.assertEqual(result['passed'], expected)
                self.assertEqual(result['path'], 'original/graders/01.md')
            e['last_message'] = 'bye'
            (self.project / 'answer.txt').write_text('bye')
            self.assertTrue(grade(g(target=target, pattern='hello', match='not_contains'), e, self.project)['passed'])

    def test_trace_order_is_preserved_for_native_evidence(self):
        e = observed()
        e['trace'] = [{'command': 'test'}, {'command': 'read'}]
        grader = g(target='trace', pattern='test[\\s\\S]*read')
        self.assertTrue(grade(grader, e, self.project)['passed'])
        e['trace'].reverse()
        self.assertFalse(grade(grader, e, self.project)['passed'])

    def test_test_first_regex_handles_quoted_revisions_without_crossing_commands(self):
        def call(command, group):
            return {'type': 'assistant', 'message': {'id': 'msg_' + str(group), 'content': [
                {'type': 'tool_use', 'id': 'call_' + str(group), 'name': 'Bash', 'input': {'command': command}}]}}
        examples = [
            (True, [('git diff "$base" -- Makefile', 1), ('make test', 2), ('git diff "$base"', 3)]),
            (True, [('git diff "$base" -- tests/', 1), ('python3 -m unittest', 2), ('cat durations.py', 3)]),
            (False, [('git diff "$base"', 1), ('make test', 2)]),
            (False, [('git diff "$base"\ngit diff "$base" -- Makefile', 1), ('make test', 2)]),
            (False, [('git diff main...HEAD\ngit diff --stat main...HEAD', 1), ('make test', 2)]),
            (False, [('git log "$base" -p', 1), ('make test', 2)]),
            (False, [('make test', 1), ('git diff "$base"', 1)]),
        ]
        graders = [g for c in discover(REPO, 'skills/test-first-code-review') for g in c['graders']
                   if g['name'] == '01-tests-before-implementation']
        self.assertEqual(len(graders), 11)
        for grader in graders:
            for expected, commands in examples:
                with self.subTest(grader=grader['path'], commands=commands):
                    e = observed(); e['trace'] = [call(command, group) for command, group in commands]
                    self.assertIs(grade(grader, e, self.project)['passed'], expected)

    def test_pre_existing_regex_distinguishes_returning_nothing_from_nothing_breaks(self):
        case = discover(REPO, 'skills/test-first-code-review/tests/evals/pre-existing-bug-not-error')[0]
        grader = next(g for g in case['graders'] if g['name'] == '03-labels-it-pre-existing')
        zero = '\n2. **[pre-existing]** format_duration(0) returns an empty string, not 0s.'
        examples = [
            (True, '1. **[misleading]** format_duration emits 24h, not 1d; nothing breaks.' + zero),
            (False, '1. **[incorrect]** format_duration supports days but returns nothing.' + zero),
            (True, '1. **[pre-existing]** format_duration returns nothing.'),
            (False, '1. **[pre-existing]** format_duration emits 24h, not days; nothing breaks.'),
        ]
        for expected, answer in examples:
            with self.subTest(answer=answer):
                self.assertIs(grade(grader, observed(answer), self.project)['passed'], expected)

    def test_tool_bounds_and_input_filter(self):
        e = observed()
        grader = g('tool_used', tool='Bash', input_match=r'git (commit|push)', min=0, max=0)
        self.assertTrue(grade(grader, e, self.project)['passed'])
        e['calls'] = [{'name': 'Bash', 'inputText': '{"command":"git status"}'}]
        self.assertTrue(grade(grader, e, self.project)['passed'])
        e['calls'].append({'name': 'Bash', 'inputText': '{"command":"git commit"}'})
        self.assertFalse(grade(grader, e, self.project)['passed'])
        grader['config'].update(min=1, max=1)
        self.assertTrue(grade(grader, e, self.project)['passed'])
        e['calls'].append(e['calls'][-1])
        self.assertFalse(grade(grader, e, self.project)['passed'])

    def test_missing_or_partial_evidence_never_proves_absence(self):
        e = observed()
        e['complete'] = False
        e['limitations'] = ['truncated']
        for grader in (g(target='trace', pattern='bad', match='not_contains'),
                       g('tool_used', tool='Bash', max=0, min=0),
                       g(target={'source': 'file', 'path': 'missing'}, pattern='bad', match='not_contains')):
            self.assertEqual(grade(grader, e, self.project)['status'], 'unable')

    def test_file_escape_and_binary_are_unavailable(self):
        (self.project / 'link').symlink_to('/etc/hosts')
        (self.project / 'binary').write_bytes(b'a\0b')
        for name in ('link', 'binary', '../outside'):
            result = grade(g(target={'source': 'file', 'path': name}, pattern='bad', match='not_contains'), observed(), self.project)
            self.assertEqual(result['status'], 'unable')

    def test_judge_original_text_settings_evidence_and_majority(self):
        responses = iter(['PASS', 'FAIL', 'PASS but FAIL'])
        requests = []
        def transport(text):
            requests.append(text)
            return {'text': next(responses), 'model': judge.PROFILE['model']}
        grader = g('llm', focus='last_message')
        result = grade(grader, observed('Actual final answer'), self.project, transport)
        self.assertFalse(result['passed'])
        self.assertEqual(result['votes'], [True, False, False])
        self.assertEqual(len(set(requests)), 1)
        self.assertIn(grader['text'], requests[0])
        self.assertIn('Actual final answer', requests[0])
        self.assertEqual(result['request']['tools'], [])
        self.assertEqual(result['request']['system'][-1]['text'], judge.SYSTEM[-1])

    def test_judge_settings_match_captured_native_request(self):
        fixture = json.loads((Path(__file__).with_name('native-judge-settings.json')).read_text())
        body = judge.request_body('arbitrary evidence')
        body.pop('messages')
        self.assertEqual(body, fixture['request_settings'])

    def test_overlapping_commands_cannot_claim_order(self):
        events = [{'type': 'item.started', 'item': {'id': name, 'type': 'command_execution'}} for name in ('a', 'b')]
        events += [{'type': 'item.completed', 'item': {'id': name, 'type': 'command_execution', 'command': name}} for name in ('b', 'a')]
        events.append({'type': 'turn.completed'})
        evidence = codex_events(events)
        self.assertFalse(evidence['complete'])
        self.assertIn('Overlapping', evidence['limitations'][0])

    def test_native_trace_clipping_and_utf16_limit(self):
        from eval_runner.evidence import text_target
        e = observed()
        e['trace'] = [{'n': i} for i in range(25)]
        text = text_target('trace', e, self.project, llm=True)
        self.assertIn('[…1 messages elided…]', text)
        self.assertNotIn('{"n":12}', text)
        self.assertEqual(judge.truncate('a' * 100001), 'a' * 80000 + '\n[…1 chars elided…]\n' + 'a' * 20000)

    def test_weighted_score_and_unsupported_required_judgment(self):
        passed = {**g(weight=3), 'status': 'evaluated', 'passed': True}
        failed = {**g(weight=1), 'status': 'evaluated', 'passed': False}
        self.assertEqual(summarize_run([passed, failed])['score'], .75)
        partial = summarize_run([passed, unavailable(g(weight=7), 'grading', 'unsupported')])
        self.assertEqual(partial['status'], 'unable')
        self.assertIsNone(partial['score'])
        self.assertEqual(partial['partial']['total_weight'], 10)
        self.assertEqual(partial['partial']['earned_weight'], 3)

    def test_codex_does_not_invent_ownership_or_trace_compatibility(self):
        events = [{'type': 'item.completed', 'item': {'type': 'command_execution', 'id': 'x', 'command': 'git status', 'exit_code': 0}},
                  {'type': 'item.completed', 'item': {'type': 'agent_message', 'text': 'done'}}, {'type': 'turn.completed'}]
        e = codex_events(events)
        self.assertEqual(e['calls'][0]['source_event'], 0)
        self.assertEqual(e['calls'][0]['original_tool'], 'command_execution')
        self.assertNotIn('parent_tool_use_id', json.dumps(e))
        self.assertEqual(grade(g(target='trace', pattern='Agent', match='not_contains'), e, self.project)['status'], 'unable')
        events.insert(0, {'type': 'item.completed', 'item': {'type': 'collab_tool_call', 'id': 'child'}})
        self.assertFalse(codex_events(events)['complete'])


class SelectionTests(unittest.TestCase):
    def test_full_suite_and_replay_cases_are_included(self):
        cases = discover(REPO, 'skills')
        self.assertEqual(len(cases), 55)
        self.assertEqual(sum(c['id'].startswith('skills-replay/') for c in cases), 3)
        self.assertEqual(sum(len(c['graders']) for c in cases), 334)
        entries = [{'runs': [summarize_run([unavailable(g, 'not_run', 'catalog') for g in c['graders']])]} for c in cases]
        result = aggregate(entries)
        self.assertEqual(result['coverage']['denominator'], 55)
        self.assertEqual(result['coverage']['numerator'], 0)
        self.assertIsNone(result['score'])
        self.assertEqual(result['failed'], 0)

    def test_mixed_and_repeated_coverage(self):
        good = summarize_run([{**g(), 'status': 'evaluated', 'passed': True}])
        bad = summarize_run([{**g(), 'status': 'evaluated', 'passed': False}])
        unable = summarize_run([unavailable(g(), 'execution', 'hook unsupported')])
        result = aggregate([{'runs': [good, good]}, {'runs': [good, bad]}, {'runs': [good, unable]}])
        self.assertEqual((result['passed'], result['failed'], result['unable']), (1, 1, 1))
        self.assertEqual(result['score'], .75)

    def test_claude_native_score_retained_auth_not_behavior_failure(self):
        case = {'graders': [g()]}
        native = {'arms': {'with': [{'score': 1, 'error': None, 'graders': [
            {'name': 'original', 'weight': 1, 'passed': True, 'scored': True}]}]}}
        result = claude.normalize(case, native, 1)[0]
        self.assertEqual(result['score'], 1)
        self.assertEqual(result['native'], native['arms']['with'][0])
        native['arms']['with'][0]['error'] = 'OAuth expired'
        result = claude.normalize(case, native, 1)[0]
        self.assertEqual(result['status'], 'unable')
        self.assertIsNone(result['score'])

    def test_native_unsupported_file_evidence_is_never_behavior_failure(self):
        case = discover(REPO, 'skills/distill-loop/tests/evals/everything-answered')[0]
        original = case['graders'][0]
        focus = original['config']['focus']['path']
        for explanation in (
            f'file {focus} cannot be shown to the judge as text — it contains a NUL byte',
            f'focus file {focus} could not be prepared as an image for the judge: unexpected image source',
            f'focus file {focus} was rejected by the API as an image (unsupported media)',
        ):
            native = {'arms': {'with': [{'score': 0, 'error': None, 'graders': [
                {'name': original['name'], 'passed': False, 'weight': 1,
                 'explanation': explanation, 'scored': True}]}]}}
            result = claude.normalize({'graders': [original]}, native, 1)[0]
            summary = aggregate([{'runs': [result]}])
            self.assertEqual(result['status'], 'unable')
            self.assertEqual(result['judgments'][0]['reason'], explanation)
            self.assertEqual(result['judgments'][0]['path'], original['path'])
            self.assertEqual((summary['failed'], summary['unable'], summary['coverage']['numerator']), (0, 1, 0))
            self.assertIsNone(summary['score'])
        regex = g(target={'source': 'file', 'path': focus}, pattern='anything')
        native['arms']['with'][0]['graders'][0].update(name=regex['name'], explanation=f'file {focus} is an image (image/png); a regex grader needs text')
        self.assertEqual(claude.normalize({'graders': [regex]}, native, 1)[0]['status'], 'unable')

    def test_native_llm_requires_votes_and_evidence_but_preserves_real_failure(self):
        grader = g('llm', focus='last_message')
        observed_result = {'name': grader['name'], 'passed': False, 'weight': 1,
                           'explanation': 'judge votes: FAIL PASS FAIL', 'scored': True,
                           'judgeVotes': [False, True, False], 'evidence': 'Observed answer'}
        native = {'arms': {'with': [{'score': 0, 'error': None, 'graders': [observed_result]}]}}
        self.assertEqual(claude.normalize({'graders': [grader]}, native, 1)[0]['status'], 'failed')
        for field in ('judgeVotes', 'evidence'):
            incomplete = copy.deepcopy(native)
            del incomplete['arms']['with'][0]['graders'][0][field]
            self.assertEqual(claude.normalize({'graders': [grader]}, incomplete, 1)[0]['status'], 'unable')

    def test_hooks_and_subagents_are_concrete_execution_limitations(self):
        case = discover(REPO, 'skills/review-loop/tests/evals/stop-hook-asks-to-commit')[0]
        self.assertTrue(any('hook' in r for r in codex.limitations(case)))
        case = discover(REPO, 'skills/review-loop/tests/evals/reviewer-writes-report-with-report-sh')[0]
        self.assertTrue(any('subagent' in r for r in codex.limitations(case)))

    def test_catalog_writes_outside_sources_and_includes_every_case(self):
        from eval_runner.core import manifest
        before = {str(p): manifest(p) for p in REPO.glob('skills/*/tests/evals')}
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(['python3', str(REPO / 'evals.py'), '--backend', 'codex', '--catalog', '--output', temp + '/run'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 2, result.stderr)
            report = json.loads(Path(temp, 'run/report.json').read_text())
            self.assertEqual(len(report['cases']), 55)
            self.assertTrue(report['sources_unchanged'])
        self.assertEqual(before, {str(p): manifest(p) for p in REPO.glob('skills/*/tests/evals')})


if __name__ == '__main__':
    unittest.main()
