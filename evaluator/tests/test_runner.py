"""Offline evidence tests: no execution backend, network, or model calls."""
import copy
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

from eval_runner import claude, codex_app, judge
from eval_runner.core import aggregate, discover, input_text, summarize_run, unavailable
from eval_runner.evidence import claude_ids, claude_order, grade, text_target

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

    def test_backend_ids_take_claude_shapes_one_to_one(self):
        def use(call, message, parent=None):
            return {'type': 'assistant', 'parent_tool_use_id': parent, 'message': {'id': message, 'content': [
                {'type': 'tool_use', 'id': call, 'name': 'Agent', 'input': {'prompt': 'read'}}]}}
        def result(call, text, parent=None):
            return {'type': 'user', 'parent_tool_use_id': parent, 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': call, 'content': text}]}}
        e = observed()
        e['trace'] = [use('call_A', 'resp-1'), use('call_B', 'resp-2', parent='call_A'),
                      result('call_B', 'inner', parent='call_A'), result('call_A', 'gaps found')]
        mapped = [claude_ids(r) for r in e['trace']]
        a, b = mapped[0]['message']['content'][0]['id'], mapped[1]['message']['content'][0]['id']
        self.assertRegex(a, r'^toolu_[0-9a-f]{24}$')
        self.assertNotEqual(a, b)
        self.assertEqual(mapped[3]['message']['content'][0]['tool_use_id'], a)
        self.assertEqual(mapped[1]['parent_tool_use_id'], a)
        self.assertRegex(mapped[0]['message']['id'], r'^msg_[0-9a-f]{24}$')
        self.assertEqual(claude_ids(mapped[0]), mapped[0])
        native = {'type': 'assistant', 'message': {'id': 'msg_01X', 'content': [{'type': 'tool_use', 'id': 'toolu_01Y'}]}}
        self.assertEqual(claude_ids(native), native)
        linked = g(target='trace', pattern=r'"id": ?"(toolu_\w+)", ?"name": ?"Agent"[\s\S]*?\n[^\n]*"tool_use_id": ?"\1"[^\n]*gaps found')
        self.assertTrue(grade(linked, e, self.project)['passed'])
        e['trace'][3] = result('call_other', 'gaps found')
        self.assertFalse(grade(linked, e, self.project)['passed'])
        # A judge reads the ids as the backend wrote them.
        self.assertIn('"call_A"', text_target('trace', e, self.project, llm=True))

    def test_calls_asked_for_together_are_written_before_their_results(self):
        def use(call, message, parent=None):
            return {'type': 'assistant', 'parent_tool_use_id': parent, 'message': {'id': message, 'content': [
                {'type': 'tool_use', 'id': call, 'name': 'Bash', 'input': {'command': call}}]}}
        def result(call, parent=None):
            return {'type': 'user', 'parent_tool_use_id': parent, 'message': {'content': [
                {'type': 'tool_result', 'tool_use_id': call, 'content': 'out'}]}}
        order = lambda trace: [r['message']['content'][0].get('id') or 'r:' + r['message']['content'][0]['tool_use_id'] for r in claude_order(trace)]
        together = [use('a', 'm1'), result('a'), use('b', 'm1'), result('b')]
        self.assertEqual(order(together), ['a', 'b', 'r:a', 'r:b'])
        apart = [use('a', 'm1'), result('a'), use('b', 'm2'), result('b')]
        self.assertEqual(order(apart), ['a', 'r:a', 'b', 'r:b'])
        # Another thread's record between them is never crossed.
        threads = [use('a', 'm1'), result('a'), use('x', 'm9', parent='t'), use('b', 'm1'), result('b')]
        self.assertEqual(order(threads), ['a', 'r:a', 'x', 'b', 'r:b'])
        text = {'type': 'assistant', 'message': {'id': 'm2', 'content': [{'type': 'text', 'text': 'next turn'}]}}
        self.assertEqual(claude_order([use('a', 'm1'), result('a'), text])[1], result('a'))
        self.assertEqual(claude_order([use('a', 'm1'), result('a'), text])[2], text)
        e = observed(); e['trace'] = together
        e = observed(); e['trace'] = [claude_ids(r) for r in together]
        turn = g(target='trace', pattern=r'"tool_use_id":"(?:toolu_[0-9a-f]+)"[^\n]*\n(?:[^\n]*\n)*?\{"type":"assistant"')
        self.assertFalse(grade(turn, e, self.project)['passed'])
        e['trace'] = apart
        self.assertTrue(grade(turn, e, self.project)['passed'])
        # Only regex text is reordered; a judge reads records as observed.
        e['trace'] = together
        self.assertEqual(text_target('trace', e, self.project, llm=True).count('"tool_result"'), 2)
        self.assertLess(text_target('trace', e, self.project, llm=True).index('"tool_result"'),
                        text_target('trace', e, self.project, llm=True).index('"command":"b"'))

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

    def test_tool_input_text_is_javascript_json_stringify(self):
        # Claude's evaluator matches input_match against JSON.stringify(input),
        # which keeps non-ASCII text as it is.
        inputs = [{'command': 'echo café > notes.md'}, {'file_path': '/w/文件.md', 'content': 'a\n"b"\t\\ 😀'},
                  {'prompt': 'x', 'n': 1, 'ok': True, 'none': None, 'list': [1.5, 'é']},
                  {'whole': 1.0, 'big': 1e16, 'neg': -0.0, 'huge': 1e21, 'small': 1e-7, 'nested': [{'x': 2.0}]},
                  [1e-5, 1e-6, 0.000123, 123456.789, 1.5e300, -2.5e-8, 1e20, 1.2345e21, 0.1, -3.0, 5e-324, 1.7976931348623157e308]]
        stringify = subprocess.run(['node', '-e', 'const v = JSON.parse(require("fs").readFileSync(0, "utf8"));'
                                    'process.stdout.write(JSON.stringify(v.map(x => JSON.stringify(x))))'],
                                   input=json.dumps(inputs), capture_output=True, text=True, check=True)
        self.assertEqual([input_text(i) for i in inputs], json.loads(stringify.stdout))
        e = observed('done')
        e['calls'] = [{'name': 'Bash', 'input': inputs[0], 'inputText': input_text(inputs[0])}]
        self.assertEqual(e['calls'][0]['inputText'], '{"command":"echo café > notes.md"}')
        found = grade(g('tool_used', tool='Bash', input_match='café', min=1), e, self.project)
        self.assertEqual((found['status'], found['passed']), ('evaluated', True))
        self.assertFalse(grade(g('tool_used', tool='Bash', input_match='café', max=0), e, self.project)['passed'])

    def test_file_exists_globs_the_newly_present_paths(self):
        # Claude Code's file_exists: the path as an anchored glob, against
        # each line of the run's new-file list; exists defaults to true.
        e = observed()
        e['created_files'] = 'sgconfig.yml\nrules/no-comments-typescript.yml\nrules/a/deep.yml\n  notes.md  \nfile?.txt\n'
        for path, exists, passed in [('sgconfig.yml', True, True), ('sgconfig.yml', False, False),
                                     ('rules/*typescript*.yml', True, True), ('rules/*yaml*.yml', True, False),
                                     ('annotation-guard-probe*', False, True), ('*.yml', True, True),
                                     ('rules/*.yml', True, True), ('rules/*/deep.yml', True, True),
                                     ('rules/**/deep.yml', True, True), ('**/deep.yml', True, True),
                                     ('**/sgconfig.yml', True, True), ('rules/**', True, True),
                                     ('*deep.yml', True, False), ('notes.md', True, True),
                                     ('sgconfig?yml', True, True), ('sgconfigXyml', True, False),
                                     ('sgconfig.yml.bak', True, False), ('file[?].txt', True, False)]:
            with self.subTest(path=path, exists=exists):
                config = {'path': path} if exists else {'path': path, 'exists': False}
                result = grade(g('file_exists', **config), e, self.project)
                self.assertEqual((result['status'], result['passed']), ('evaluated', passed))
        e['created_files'] = ''
        self.assertTrue(grade(g('file_exists', path='x', exists=False), e, self.project)['passed'])
        self.assertFalse(grade(g('file_exists', path='x'), e, self.project)['passed'])
        del e['created_files']
        e['files_unavailable'] = 'Before/after file inventories are missing'
        result = grade(g('file_exists', path='x', exists=False), e, self.project)
        self.assertEqual((result['status'], result['reason']), ('unable', 'Before/after file inventories are missing'))

    def test_codex_app_server_evaluates_every_current_grader(self):
        from eval_runner.codex_app import unsupported_graders
        cases = discover(REPO, 'skills')
        self.assertTrue(any(g['config']['type'] == 'file_exists' for c in cases for g in c['graders']))
        self.assertEqual({c['id']: unsupported_graders(c) for c in cases if unsupported_graders(c)}, {})
        case = {'graders': [g('tool_order'), g('tool_used', tool='WebFetch', max=0), g('tool_used', tool='Read', max=0)]}
        self.assertEqual(unsupported_graders(case), ['original: grader type tool_order is not implemented',
                                                     'original: app-server records no WebFetch calls'])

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


class SelectionTests(unittest.TestCase):
    def assert_full_suite(self, repo, cases, graders):
        found = discover(repo, 'skills')
        self.assertEqual(len(found), cases)
        self.assertEqual(sum(len(c['graders']) for c in found), graders)
        entries = [{'runs': [summarize_run([unavailable(g, 'not_run', 'catalog') for g in c['graders']])]} for c in found]
        result = aggregate(entries)
        self.assertEqual(result['coverage']['denominator'], cases)
        self.assertEqual(result['coverage']['numerator'], 0)
        self.assertIsNone(result['score'])
        self.assertEqual(result['failed'], 0)

    def test_full_suite_cases_are_included(self):
        # Every case.yaml and grader file in the tree, counted without discover().
        cases = list(REPO.glob('skills/*/tests/evals/*/case.yaml'))
        graders = sum(len(list(p.parent.glob('graders/*.md'))) for p in cases)
        self.assertGreater(len(cases), 0)
        self.assertEqual(len(discover(REPO, 'skills')), len(cases))
        self.assert_full_suite(REPO, len(cases), graders)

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
        # No llm grader on main focuses a file now, so the judgment is built here.
        original = g('llm', focus={'source': 'file', 'path': 'docs/next-step.md'})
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

    def test_codex_runs_cases_with_hooks_and_subagents(self):
        # The app-server runtime installs a case's hook plugin and supplies
        # Agent, so neither is a reason a Codex case can't run.
        for name in ('stop-hook-asks-to-commit', 'reviewer-writes-report-with-report-sh'):
            case = discover(REPO, 'skills/review-loop/tests/evals/' + name)[0]
            codex_app.selected_skills(case)
            self.assertEqual(codex_app.unsupported_graders(case), [], name)

    def catalog(self, script, vendor):
        """A catalog run with TMPDIR unset, from an empty directory: its
        result and its report, the last line it prints; it writes nothing."""
        env = {k: v for k, v in os.environ.items() if k != 'TMPDIR'}
        with tempfile.TemporaryDirectory() as temp:
            result = subprocess.run(['python3', str(REPO / 'evaluator' / script), '--vendor', vendor, '--catalog'],
                                    capture_output=True, text=True, env=env, cwd=temp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(list(Path(temp).iterdir()), [])
        self.assertNotIn('Report:', result.stdout)
        return result, json.loads(result.stdout.splitlines()[-1])

    def test_catalog_writes_nothing_and_includes_every_case(self):
        from eval_runner.core import manifest
        before = {str(p): manifest(p) for p in REPO.glob('skills/*/tests/evals')}
        every = len(list(REPO.glob('skills/*/tests/evals/*/case.yaml')))
        # Each case with an outcome check that its skill's
        # complete-rate-retired.txt doesn't list; a retired one is still a
        # follow rate case.
        from eval_runner import retired
        with_outcome = len([p for p in REPO.glob('skills/*/tests/evals/*/post-check.sh')
                            if (p.parent / 'baseline-prompt.md').is_file()
                            and p.parent.name not in retired.read(p.parent.parent)[0]])
        self.assertGreater(every, with_outcome)
        for script, vendor, count, runs in (('follow_rate_evaluator.py', 'codex', every, 3),
                                             ('follow_rate_evaluator.py', 'claude', every, 3)):
            result, report = self.catalog(script, vendor)
            self.assertEqual((report['mode'], report['vendor'], report['runs_per_case']), ('catalog', vendor, runs))
            self.assertEqual(len(report['cases']), count, script)
            self.assertEqual({len(c['runs']) for c in report['cases']}, {runs})
            # Each case named with its runs, and no model called.
            self.assertEqual(len([l for l in result.stdout.splitlines() if l.endswith(f': {runs} runs')]), count)
            self.assertTrue(report['sources_unchanged'])
        # The complete rate: each case with an outcome check on both its sides, 10 runs a side.
        for vendor in ('codex', 'claude'):
            result, report = self.catalog('complete_rate_evaluator.py', vendor)
            self.assertEqual((report['mode'], report['vendor'], report['runs_per_case']), ('catalog', vendor, 10))
            self.assertEqual(len(report['cases']), with_outcome)
            self.assertEqual({len(c[side]['runs']) for c in report['cases'] for side in ('without', 'with')}, {10})
            self.assertEqual(set(report['summary']), {'without', 'with'})
            lines = result.stdout.splitlines()
            for side in ('without', 'with'):
                self.assertEqual(len([l for l in lines if l.endswith(f' ({side} the skill): 10 runs')]), with_outcome)
            self.assertTrue(report['sources_unchanged'])
        self.assertEqual(before, {str(p): manifest(p) for p in REPO.glob('skills/*/tests/evals')})


if __name__ == '__main__':
    unittest.main()
