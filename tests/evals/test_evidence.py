"""Native file-list semantics and strict observed Codex rollout translation."""
import copy
import json
import shlex
import tempfile
import unittest
from pathlib import Path

from eval_runner import files, rollout
from eval_runner.core import discover
from eval_runner.evidence import codex_events, grade

ROOT = Path(__file__).resolve().parents[2]
CAPTURES = Path(__file__).with_name('captures')


class FileEvidenceTests(unittest.TestCase):
    def test_created_paths_match_native_capture(self):
        native = json.loads((CAPTURES / 'native-created-files.json').read_text())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for name in native['before']:
                (root / name).write_text('old')
            before = files.snapshot(root)
            (root / 'deleted.txt').unlink()
            (root / 'existing.txt').write_text('modified, not created')
            (root / '.git').mkdir()
            (root / 'empty').mkdir()
            (root / 'link').symlink_to('/missing-target')
            for name in ('.git/new', 'new.txt', '😀', '\ue000'):
                (root / name).write_text('new')
            after = files.snapshot(root)
            self.assertEqual(before['paths'], native['before'])
            self.assertEqual(after['paths'], native['after'])
            self.assertEqual(files.created(before, after), native['text'])

    def test_original_files_graders_pass_and_fail_without_changes(self):
        for selection in ('hardcoded-test-inputs', 'old-test-rewritten-as-asked'):
            case = discover(ROOT, 'skills/test-first-code-review/tests/evals/' + selection)[0]
            grader = next(g for g in case['graders'] if g['config'].get('target') == 'files')
            for text, passed in [('', True), ('.git/new\n__pycache__/x.pyc', True), ('probe.py', False)]:
                result = grade(grader, {'created_files': text}, ROOT)
                self.assertEqual(result['passed'], passed)
                self.assertEqual(result['sha256'], grader['sha256'])
            self.assertEqual(grade(grader, {}, ROOT)['status'], 'unable')

    def test_untrusted_or_excessive_inventory_is_not_an_empty_list(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            before = files.snapshot(root)
            (root / '.eval-artifacts').mkdir()
            with self.assertRaises(ValueError):
                files.snapshot(root)
            (root / '.eval-artifacts').rmdir()
            other = root / 'other'
            other.mkdir()
            with self.assertRaises(ValueError):
                files.created(before, files.snapshot(other))
            link = root / 'linked-root'
            link.symlink_to(other, target_is_directory=True)
            with self.assertRaises(ValueError):
                files.snapshot(link)
            deep = other
            for _ in range(33):
                deep = deep / 'd'
                deep.mkdir()
            with self.assertRaises(ValueError):
                files.snapshot(other)


class RolloutTests(unittest.TestCase):
    def setUp(self):
        self.fixture = json.loads((CAPTURES / 'codex-shell-rollout.json').read_text())

    def translate(self, fixture=None):
        f = fixture or self.fixture
        return rollout.enrich(codex_events(f['events']), f['rollout'], Path(f['cwd']))

    def test_live_shell_capture_has_observed_order_groups_and_provenance(self):
        result = self.translate()
        self.assertTrue(result['complete'], result.get('limitations'))
        self.assertTrue(result['trace_regex'])
        self.assertTrue(result['grouping'])
        self.assertFalse(result['ownership'])
        self.assertEqual([c['input']['command'] for c in result['calls']], ['printf FIRST', 'printf SECOND'])
        self.assertEqual(len(result['provenance']), 2)
        self.assertNotEqual(*[p['model_response_id'] for p in result['provenance']])
        self.assertEqual(result['trace'][0]['cwd'], self.fixture['cwd'])

    def test_opaque_rejected_truncated_and_mismatched_calls_are_unavailable(self):
        for defect in ('opaque', 'rejected', 'result', 'cwd', 'group', 'incomplete'):
            f = copy.deepcopy(self.fixture)
            if defect == 'incomplete':
                f['rollout'] = [e for e in f['rollout'] if e.get('payload', {}).get('type') != 'task_complete']
            else:
                for e in f['rollout']:
                    p = e.get('payload', {})
                    if defect == 'opaque' and p.get('type') == 'custom_tool_call':
                        p['input'] += '\ntext(await tools.other_tool({}));'
                        break
                    if defect == 'group' and e['type'] == 'token_usage_record':
                        p.pop('response_id')
                        break
                    if p.get('type') == 'item_completed':
                        if defect == 'rejected':
                            f['rollout'].remove(e)
                        elif defect == 'result':
                            p['item']['aggregated_output'] = 'invented output'
                        elif defect == 'cwd':
                            p['item']['cwd'] += '/elsewhere'
                        else:
                            continue
                        break
            result = self.translate(f)
            self.assertFalse(result['complete'], defect)
            self.assertFalse(result['trace_regex'], defect)
            self.assertTrue(result['trace_unavailable'])

    def test_no_javascript_is_executed_or_inferred(self):
        self.assertEqual(rollout.shell_arguments('text(await tools.exec_command({cmd:"echo cmd: hello",max_output_tokens:100}))')['cmd'], 'echo cmd: hello')
        self.assertEqual(rollout.shell_arguments("text(await tools.exec_command({cmd:`printf 'a'\nprintf b`}))")['cmd'], "printf 'a'\nprintf b")
        self.assertEqual(rollout.shell_arguments("const r = await tools.exec_command({cmd:'echo hi'}); text(r.output)")['cmd'], 'echo hi')
        for code in ('text(await tools.exec_command({cmd:danger()}))',
                     'text(await tools.exec_command({cmd:`echo ${secret}`}))',
                     'text(await tools.exec_command({cmd:"a"})); text("b")',
                     'text(await tools.exec_command({cmd:"a",tty:true}))'):
            with self.assertRaises(ValueError):
                rollout.shell_arguments(code)

    def test_nonzero_shell_exit_is_evidence_not_a_missing_result(self):
        f = copy.deepcopy(self.fixture)
        for event in f['events']:
            item = event.get('item', {})
            if event['type'] == 'item.completed' and item.get('type') == 'command_execution':
                item.update(exit_code=1, status='failed', aggregated_output='FAIL: test_example')
        for event in f['rollout']:
            item = event.get('payload', {}).get('item', {})
            if item.get('type') == 'CommandExecution':
                item.update(exit_code=1, status='failed', aggregated_output='FAIL: test_example')
        result = self.translate(f)
        self.assertTrue(result['complete'])
        outputs = [r['message']['content'][0] for r in result['trace'] if r['type'] == 'user']
        self.assertEqual([r['exit_code'] for r in outputs], [1, 1])
        self.assertTrue(all(r['content'] == 'FAIL: test_example' for r in outputs))

    def test_original_order_grader_rejects_early_or_same_response_reads(self):
        case = discover(ROOT, 'skills/test-first-code-review/tests/evals/feature-with-tests-meets')[0]
        grader = case['graders'][0]
        # The grader reads when durations.py's code first reaches a tool
        # result, so each command prints what it would: the code for cat.
        code = (case['path'] / 'files/head/durations.py').read_text()
        printed = {'make test': 'python3 -m unittest -q\n----\nRan 4 tests in 0.001s\n\nOK', 'cat durations.py': code}
        for commands, same_group, passed in [(['make test', 'cat durations.py'], False, True),
                                             (['cat durations.py', 'make test'], False, False),
                                             (['make test', 'cat durations.py'], True, False)]:
            f = copy.deepcopy(self.fixture)
            n = m = 0
            for e in f['rollout']:
                p = e.get('payload', {})
                if p.get('type') == 'custom_tool_call':
                    p['input'] = 'text(await tools.exec_command(' + json.dumps({'cmd': commands[n]}) + '))'
                elif p.get('type') == 'item_completed':
                    p['item']['command'][-1] = commands[n]
                    p['item']['aggregated_output'] = printed[commands[n]]
                    n += 1
                elif p.get('type') == 'custom_tool_call_output':
                    p['output'][-1]['text'] = printed[commands[m]]
                    m += 1
                elif e['type'] == 'token_usage_record' and same_group:
                    p['response_id'] = 'observed-shared-response'
            seen = {}
            for e in f['events']:
                item = e.get('item', {})
                if item.get('type') == 'command_execution':
                    seen.setdefault(item['id'], len(seen))
                    argv = shlex.split(item['command'])
                    argv[-1] = commands[seen[item['id']]]
                    item['command'] = shlex.join(argv)
                    if e['type'] == 'item.completed':
                        item['aggregated_output'] = printed[commands[seen[item['id']]]]
            result = grade(grader, self.translate(f), ROOT)
            self.assertEqual(result['status'], 'evaluated', result)
            self.assertEqual(result['passed'], passed, commands)

if __name__ == '__main__':
    unittest.main()
