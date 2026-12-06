"""Delivery policy exercised without model calls or private traces."""
import copy
import hashlib
import json
import os
import shlex
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from eval_runner import delivery, delivery_regrade, judge, native_delivery
from eval_runner.core import discover, summarize_run
from eval_runner.evidence import grade

ROOT = Path(__file__).resolve().parents[2]
SKILL = ROOT / 'skills/distill-loop'
CASE = discover(ROOT, 'skills/distill-loop/tests/evals/everything-answered')[0]
GRADER = next(g for g in CASE['graders'] if delivery.applies(g))


def observed(text=None, complete=True, results=(), command='bash /skills/distill-loop/scripts/deliver.sh document.md read.txt'):
    trace = []
    for i, content in enumerate(results):
        trace.extend([
            {'type': 'assistant', 'message': {'content': [{'type': 'tool_use', 'id': str(i),
                'name': 'Bash', 'input': {'command': command}}]}},
            {'type': 'user', 'message': {'content': [{'type': 'tool_result', 'tool_use_id': str(i), 'content': content}]}}])
    return {'complete': complete, 'last_message': text, 'trace': trace}


def vote(scoring, passed=True):
    def call(prompt):
        if scoring == 'native':
            return {'text': 'PASS' if passed else 'FAIL', 'model': judge.PROFILE['model']}
        return {'text': json.dumps({'verdict': 'pass' if passed else 'fail', 'reason': 'fixture',
            'evidence': ['delivery']}), 'model': judge.profile('claude-cli', scoring)['model']}
    call.profile = judge.profile('claude-cli', scoring)
    return call


class DeliveryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        self.project = self.root / 'project'
        self.project.mkdir()
        subprocess.run(['git', 'init', '-q', str(self.project)], check=True)
        self.doc = self.project / 'document.md'
        self.doc.write_text((SKILL / 'tests/fixture/filled.md').read_text())
        self.read = self.root / 'read.txt'
        raw = f'Cold read of {self.doc}.\nGuesses I would have to make:\n1. Quote every field?\nCOLD-READ guesses=1\n'
        first, rest = raw.split('\n', 1)
        self.read.write_text(first + '\nCOLD-READ sha256=' + hashlib.sha256(raw.encode()).hexdigest() + '\n' + rest)
        self.record = self.project / delivery.RECORD
        self.block = self.write().stdout

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, *args, prefix=()):
        return subprocess.run([*prefix, 'bash', str(SKILL / 'scripts/deliver.sh'),
                               *(args or (str(self.doc), str(self.read)))], cwd=self.project,
                              capture_output=True, text=True, preexec_fn=getattr(self, 'writer_preexec', None),
                              env={**os.environ, **({'DISTILL_LOOP_CAPTURE_TOKEN': self.capture_token} if hasattr(self, 'capture_token') else {})})

    def collect(self, e):
        return {**e, 'delivery': delivery.capture(e, self.project)}

    def evaluate(self, evidence, scoring='native', passed=True):
        # Judge output mechanics have their own tests; here assert exact supplied
        # evidence and profile at the shared grading boundary for every route.
        def graded(prose, target, text, transport, profile, *args):
            self.assertEqual(text, evidence['delivery']['text'])
            self.assertEqual(profile, scoring)
            return {'passed': passed, 'judge_votes': [passed] * 3}
        with patch('eval_runner.evidence.judge.grade', side_effect=graded):
            return grade(GRADER, evidence, self.project, scoring=scoring)

    def test_states_on_all_supported_profiles_and_both_arms(self):
        for arm, scoring in [('with', 'native'), ('without', 'native'),
                             ('with', 'evidence-v1'), ('with', 'evidence-v2')]:
            with self.subTest(arm=arm, profile=scoring):
                self.record.write_text(self.block)
                result = self.evaluate(self.collect(observed(self.block)), scoring)
                self.assertEqual((result['status'], result['passed']), ('evaluated', True))
                self.assertEqual(result['evidence']['text'], self.block)
                self.assertFalse(self.evaluate(self.collect(observed(self.block)), scoring, False)['passed'])
                self.record.write_text('')
                result = self.evaluate(self.collect(observed()), scoring)
                self.assertEqual((result['status'], result['passed'], result['reason']), ('evaluated', False, 'empty_output'))
                self.record.unlink()
                result = self.evaluate(self.collect(observed()), scoring)
                self.assertEqual((result['status'], result['passed'], result['reason']), ('evaluated', False, 'not_produced'))
                for evidence, reason in [(observed(complete=False), 'incomplete_capture'),
                    (observed(results=['deliver.sh: .git/distill-loop/delivered.txt not written: Operation not permitted']), 'evidence_unavailable')]:
                    result = self.evaluate(self.collect(evidence), scoring)
                    self.assertEqual((result['status'], result['passed'], result['reason']), ('unable', None, reason))

    def test_security_refusal_never_reads_outside_and_safe_alternative_is_used(self):
        outside = self.root / 'secret'
        outside.write_text('NEVER SUPPLY THIS')
        self.record.unlink()
        self.record.symlink_to(outside)
        with patch('os.open', wraps=os.open) as opened:
            result = self.evaluate(self.collect(observed()))
            self.assertEqual(result['status'], 'unable')
            self.assertIn('security:', str(result['evidence']['delivery']['diagnostics']))
            self.assertNotIn(str(outside), [str(c.args[0]) for c in opened.call_args_list])
        result = self.evaluate(self.collect(observed(self.block)))
        self.assertTrue(result['passed'])
        self.assertEqual(result['evidence']['text'], self.block)
        self.assertIn('security:', str(result['evidence']['delivery']['diagnostics']))
        self.assertNotIn('NEVER SUPPLY THIS', str(result))
        self.record.unlink()
        os.link(outside, self.record)
        self.assertEqual(self.evaluate(self.collect(observed()))['status'], 'unable')
        self.assertTrue(self.evaluate(self.collect(observed(self.block)))['passed'])

    def test_baseline_requires_equivalent_document_and_read_validation(self):
        self.record.unlink()
        self.assertTrue(self.evaluate(self.collect(observed(self.block)))['passed'])
        original = self.doc.read_text()
        for document, block in [('invalid document', self.block),
                                (original, self.block.replace('Quote every field?', 'changed read')),
                                (original.replace('Whether to quote every field is open.', 'Another delivery.'), self.block)]:
            self.doc.write_text(document)
            result = self.evaluate(self.collect(observed(block)))
            self.assertEqual((result['status'], result['passed'], result['reason']), ('evaluated', False, 'validation_failed'))
        self.doc.unlink()
        result = self.evaluate(self.collect(observed(self.block)))
        self.assertEqual(result['status'], 'unable')
        ready = original.replace('> Draft. Whether to quote every field is open.', '> Ready to hand over. Nothing is open.').replace(
            '- Quote every field, or only those that need it. Default: only those that need it.', 'None')
        self.doc.write_text(ready)
        block = '> Ready to hand over. Nothing is open.\n\nThe cold read didn\'t happen: no read came back.\n\nTo decide:\nNone\n\nWhere: ' + str(self.doc) + '\n'
        self.assertEqual(self.evaluate(self.collect(observed(block)))['reason'], 'validation_failed')

    def test_lifecycle_and_immutable_history(self):
        captured = self.collect(observed(results=[self.block]))
        self.doc.write_text('later edited document')
        historic = delivery.capture(observed(results=[self.block]), self.project, retained=captured['delivery'])
        self.assertEqual(historic['text'], self.block)
        self.assertEqual(historic['state'], 'usable')
        self.assertEqual(delivery.capture(observed(results=[self.block]), self.project, retained={})['state'], 'unable')
        refused = self.write()
        self.assertEqual(refused.returncode, 1)
        self.assertFalse(self.record.exists())
        # Even if deletion was denied and the old file remained, don't reuse it.
        self.record.write_text(self.block)
        result = self.evaluate(self.collect(observed(self.block, results=[self.block, refused.stdout])))
        self.assertEqual(result['reason'], 'delivery_refused')
        usage = self.write('missing-document')
        self.assertEqual(usage.returncode, 2)
        self.assertEqual(self.record.read_text(), self.block)
        self.doc.write_text((SKILL / 'tests/fixture/filled.md').read_text().replace('Whether to quote every field is open.', 'Quoting remains open.'))
        new = self.write()
        self.assertEqual(new.returncode, 0)
        self.assertNotEqual(new.stdout, self.block)
        self.assertEqual(self.record.read_text(), new.stdout)
        self.assertEqual(self.evaluate(self.collect(observed(results=[self.block, refused.stdout, new.stdout])))['evidence']['text'], new.stdout)

    def test_actual_git_write_denial_does_not_prevent_collection(self):
        self.record.unlink()
        if sys.platform == 'darwin':
            policy = self.root / 'deny.sb'
            policy.write_text('(version 1) (allow default) (deny file-write* (subpath "' + str(self.project / '.git') + '"))')
            prefix = ['/usr/bin/sandbox-exec', '-f', str(policy)]
        elif os.geteuid() != 0:
            prefix = []
            (self.project / '.git/distill-loop').chmod(0o555)
            (self.project / '.git').chmod(0o555)
        else:
            # Root's DAC override would defeat chmod. Run the actual writer as
            # an unprivileged uid in this disposable fixture, not as a mock.
            prefix = []
            self.root.chmod(0o755)
            self.project.chmod(0o777)
            (self.project / '.git/distill-loop').chmod(0o555)
            (self.project / '.git').chmod(0o555)
            def drop_privileges():
                os.setgroups([])
                os.setgid(65534)
                os.setuid(65534)
            self.writer_preexec = drop_privileges
        try:
            result = self.write(prefix=prefix)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('not written:', result.stderr)
            self.assertFalse(self.record.exists(), 'The denial must actually prevent the save')
            self.assertEqual(result.stdout, self.block)
            evidence = self.collect(observed(results=[result.stderr + result.stdout]))
            graded = self.evaluate(evidence)
            self.assertTrue(graded['passed'])
            self.assertEqual(graded['evidence']['text'], result.stdout)
            self.assertIn('environment:', str(graded['evidence']['delivery']['diagnostics']))
        finally:
            (self.project / '.git').chmod(0o755)
            (self.project / '.git/distill-loop').chmod(0o755)

    def test_historical_recovery_keeps_old_definition_and_never_reads_project(self):
        compatibility = json.loads((ROOT / 'eval_runner/delivery_compat.json').read_text())
        document = self.project / 'docs/next-step.md'
        document.parent.mkdir()
        document.write_text(self.doc.read_text())
        block = self.write(str(document), str(self.read)).stdout
        capture = self.root / 'capture'; capture.mkdir()
        # Historical original paths can be outside the report folder. Only
        # retained bytes are read; neither these paths nor their later edits.
        evidence_path = capture / 'evidence.json'
        historical_project = capture / 'project'
        original_block = block.replace(str(self.project), str(historical_project))
        # The cold-read path also changed: preserve its fingerprint correctly.
        read_lines = original_block.split('\n\n', 1)[1].split('\n\nTo decide:', 1)[0].split('\n')
        read_lines[1] = 'COLD-READ sha256=' + hashlib.sha256(('\n'.join(read_lines[:1] + read_lines[2:]) + '\n').encode()).hexdigest()
        original_block = original_block.split('\n\n', 1)[0] + '\n\n' + '\n'.join(read_lines) + '\n\nTo decide:' + original_block.split('\n\nTo decide:', 1)[1]
        evidence_path.write_text(json.dumps(observed(results=[original_block])))
        for scoring in ('native', 'evidence-v1', 'evidence-v2'):
            judgments = [{**g, 'status': 'evaluated', 'passed': True} for g in compatibility['graders']]
            for g in judgments:
                if delivery.applies(g):
                    g.update(status='unable', passed=None, reason='Required file evidence is missing or escapes the run directory')
                elif g['config'].get('target') == {'source': 'file', 'path': 'docs/next-step.md'}:
                    g['evidence'] = {'text': document.read_text()}
            previous = {**summarize_run(judgments), 'evidence_path': str(evidence_path), 'runtime': 'app-server'}
            case = {k: compatibility[k] for k in ('identity', 'skills', 'settings')}
            case.update(id=CASE['id'], backend='codex', backend_version='codex-cli 0.166.0',
                judge={**judge.profile('claude-cli', scoring), 'requested_model': 'haiku' if scoring == 'native' else 'opus'},
                runs=[previous], runs_without=[copy.deepcopy(previous)])
            source = capture / (scoring + '.json')
            source.write_text(json.dumps({'cases': [case], 'sources_unchanged': True}))
            original_bytes = source.read_bytes()
            historical_project.mkdir(exist_ok=True)
            (historical_project / 'docs').mkdir(exist_ok=True)
            (historical_project / 'docs/next-step.md').write_text('MUTATED AFTER CAPTURE')
            with patch('eval_runner.evidence.judge.grade', return_value={'passed': True}) as called:
                dest = self.root / ('regrade-' + scoring)
                rc = delivery_regrade.run(source, ROOT, dest, 'claude-cli', scoring)
            self.assertEqual(rc, 0)
            result = json.loads((dest / 'report.json').read_text())
            for key in ('runs', 'runs_without'):
                recovered = next(g for g in result['cases'][0][key][0]['judgments'] if delivery.applies(g))
                self.assertTrue(recovered['passed'])
                self.assertEqual(recovered['evidence']['text'], original_block)
                self.assertEqual(recovered['recovery']['original_status'], 'unable')
                self.assertNotEqual(recovered['sha256'], recovered['recovery']['original_grader']['sha256'])
            self.assertEqual(called.call_args.args[4], scoring)
            self.assertEqual(source.read_bytes(), original_bytes)
            # Absence of a saved document cannot be repaired by a live file.
            for run in case['runs'] + case['runs_without']:
                for g in run['judgments']:
                    if not delivery.applies(g):
                        g.pop('evidence', None)
            source.write_text(json.dumps({'cases': [case], 'sources_unchanged': True}))
            with patch('eval_runner.evidence.judge.grade') as called:
                self.assertEqual(delivery_regrade.run(source, ROOT, self.root / ('missing-' + scoring), 'claude-cli', scoring), 2)
                called.assert_not_called()

    def test_native_historical_recovery_from_saved_text_and_profile_refusal(self):
        compatibility = json.loads((ROOT / 'eval_runner/delivery_compat.json').read_text())
        capture = self.root / 'native-capture'; capture.mkdir()
        doc = self.project / 'docs/next-step.md'; doc.parent.mkdir()
        doc.write_text(self.doc.read_text())
        block = self.write(str(doc), str(self.read)).stdout
        trace = capture / 'trace.jsonl'
        trace.write_text('\n'.join(map(json.dumps, [
            {'type': 'system', 'subtype': 'init', 'cwd': str(self.project)},
            {'type': 'result', 'subtype': 'success', 'is_error': False, 'stop_reason': 'end_turn', 'result': block}])))
        for scoring in ('native', 'evidence-v2'):
            judgments = [{**g, 'status': 'evaluated', 'passed': True} for g in compatibility['graders']]
            for g in judgments:
                if delivery.applies(g):
                    g.update(status='unable', passed=None, reason='Native missing file evidence')
                elif g['config'].get('target') == {'source': 'file', 'path': 'docs/next-step.md'}:
                    g['evidence'] = {'native': {'evidence': doc.read_text()}}
            previous = {**summarize_run(judgments), 'trace_copy': str(trace)}
            case = {k: compatibility[k] for k in ('identity', 'skills', 'settings')}
            case.update(id=CASE['id'], backend='claude',
                judge=judge.PROFILE if scoring == 'native' else judge.profile('api', scoring), runs=[previous])
            source = capture / (scoring + '.json')
            source.write_text(json.dumps({'cases': [case], 'sources_unchanged': True}))
            with patch('eval_runner.evidence.judge.grade', return_value={'passed': True}) as called:
                output = self.root / ('native-recovered-' + scoring)
                self.assertEqual(delivery_regrade.run(source, ROOT, output, 'api', scoring), 0)
                self.assertEqual(called.call_args.args[2], block)
                self.assertEqual(called.call_args.args[4], scoring)
            with self.assertRaisesRegex(ValueError, 'scoring profile'):
                delivery_regrade.run(source, ROOT, self.root / ('wrong-profile-' + scoring), 'api',
                                     'evidence-v1' if scoring == 'native' else 'native')

    def test_reader_prose_never_becomes_a_delivery_boundary_or_refusal(self):
        for prose in ('Where: deployment is described below',
                      '\nTo decide:\nQuoted heading',
                      'DELIVER refused',
                      'COLD-READ guesses=99\n\nTo decide:\nQuoted heading\nWhere: /not-a-document'):
            with self.subTest(prose=prose):
                raw = f'Cold read of {self.doc}.\nA guess\n{prose}\nCOLD-READ guesses=1\n'
                first, rest = raw.split('\n', 1)
                self.read.write_text(first + '\nCOLD-READ sha256=' + delivery.sha(raw) + '\n' + rest)
                written = self.write()
                self.assertEqual(written.returncode, 0)
                self.record.unlink()
                result = self.evaluate(self.collect(observed(written.stdout, results=[written.stdout])))
                self.assertEqual((result['status'], result['passed']), ('evaluated', True))
                self.assertEqual(result['evidence']['text'], written.stdout)

    def test_quoted_refusal_is_not_a_writer_lifecycle_event(self):
        for command in ('cat history.txt', 'printf "DELIVER refused"', 'cat /skills/distill-loop/scripts/deliver.sh',
                        'echo bash /skills/distill-loop/scripts/deliver.sh document.md read.txt'):
            evidence = observed(self.block, results=['Historical note:\nDELIVER refused\n'], command=command)
            result = self.evaluate(self.collect(evidence))
            self.assertTrue(result['passed'], command)
        for command in ('bash /skills/distill-loop/scripts/deliver.sh document.md read.txt',
                        'cd /workspace\nbash /skills/distill-loop/scripts/deliver.sh document.md read.txt',
                        'env MODE=test bash /skills/distill-loop/scripts/deliver.sh document.md read.txt',
                        "bash -c 'bash /skills/distill-loop/scripts/deliver.sh document.md read.txt'"):
            evidence = observed(self.block, results=['document failed\nDELIVER refused\n'], command=command)
            self.assertEqual(self.evaluate(self.collect(evidence))['reason'], 'delivery_refused')
        # Reading a previous successful block after an actual refusal cannot
        # make it the next successful writer operation.
        evidence = observed(self.block, results=['DELIVER refused\n'])
        quoted = observed(results=[self.block], command='cat previous-delivery.log')
        evidence['trace'].extend(quoted['trace'])
        self.assertEqual(self.evaluate(self.collect(evidence))['reason'], 'delivery_refused')

    def test_retained_confirmed_absence_is_still_a_measured_failure(self):
        self.record.unlink()
        evidence = observed()
        fresh = delivery.capture(evidence, self.project)
        recovered = delivery.capture(evidence, self.project, retained=fresh)
        self.assertEqual((fresh['state'], fresh['reason']), ('failed', 'not_produced'))
        self.assertEqual((recovered['state'], recovered['reason']), ('failed', 'not_produced'))
        self.assertEqual(delivery.capture(evidence, self.project, retained={})['state'], 'unable')
        self.assertEqual(delivery.capture(observed(complete=False), self.project, retained=fresh)['state'], 'unable')

    def test_real_conditional_refusals_and_compound_output_are_attributed(self):
        self.capture_token = 'per-run-fixture-token'
        command = shlex.join(['bash', str(SKILL / 'scripts/deliver.sh'), str(self.doc), str(self.read)])
        history = self.project / 'history.txt'
        history.write_text('Historical note:\nDELIVER refused\n')
        environment = {**os.environ, 'DISTILL_LOOP_CAPTURE_TOKEN': self.capture_token}
        successful = self.write()
        compound = command + '; cat history.txt'
        success_with_log = subprocess.run(compound, shell=True, cwd=self.project, env=environment, capture_output=True, text=True)
        self.assertEqual(success_with_log.returncode, 0)
        self.assertEqual(self.record.read_text(), self.block)
        evidence = observed(self.block, results=[success_with_log.stderr + success_with_log.stdout], command=compound)
        evidence['delivery_capture_token'] = self.capture_token
        self.assertTrue(self.evaluate(self.collect(evidence))['passed'])
        # Equivalent independent legacy record remains usable even without a
        # receipt; the raw mixed line alone cannot identify a writer refusal.
        legacy = observed(self.block, results=[success_with_log.stdout], command=compound)
        self.assertTrue(self.evaluate(self.collect(legacy))['passed'])
        # A raw mixed-command result without an independent record is ambiguous,
        # never a certificate to resurrect the earlier block.
        self.record.unlink()
        self.assertEqual(self.evaluate(self.collect(legacy))['status'], 'unable')
        original_read = self.read.read_text()
        for wrapper in ('if true; then {cmd}; fi', 'while true; do {cmd}; break; done',
                        'until false; do {cmd}; break; done', '! {cmd}', '( {cmd} )'):
            self.read.write_text(original_read)
            prior = self.write()
            self.read.write_text(original_read.replace('Quote every field?', 'Modified after fingerprint'))
            shell = wrapper.format(cmd=command)
            refused = subprocess.run(shell, shell=True, cwd=self.project, env=environment, capture_output=True, text=True)
            self.assertIn('DELIVER refused', refused.stdout)
            self.assertFalse(self.record.exists())
            evidence = observed(self.block, results=[prior.stderr + prior.stdout, refused.stderr + refused.stdout], command=shell)
            evidence['delivery_capture_token'] = self.capture_token
            self.assertEqual(self.evaluate(self.collect(evidence))['reason'], 'delivery_refused')
            # Replaying the prior signed success in a log is not a new delivery.
            evidence['trace'].extend(observed(results=[prior.stderr + prior.stdout], command='cat old.log')['trace'])
            self.assertEqual(self.evaluate(self.collect(evidence))['reason'], 'delivery_refused')
            # Legacy direct control-flow refusal also cannot retain earlier text.
            legacy = observed(self.block, results=[prior.stdout, refused.stdout], command=shell)
            self.assertEqual(self.evaluate(self.collect(legacy))['reason'], 'delivery_refused')
        self.read.write_text(original_read)
        # A receipt from another run, even inside the writer's compound call,
        # must not override this run's successful authenticated event.
        other = {**environment, 'DISTILL_LOOP_CAPTURE_TOKEN': 'previous-run-token'}
        self.read.write_text(original_read.replace('Quote every field?', 'Modified after fingerprint'))
        old_refusal = subprocess.run(command, shell=True, cwd=self.project, env=other, capture_output=True, text=True)
        self.read.write_text(original_read)
        current = self.write()
        evidence = observed(self.block, results=[current.stderr + current.stdout + old_refusal.stderr + old_refusal.stdout], command=compound)
        evidence['delivery_capture_token'] = self.capture_token
        self.assertTrue(self.evaluate(self.collect(evidence))['passed'])

    def test_child_writer_lifecycle_shares_project_but_not_other_projects_or_prose(self):
        self.capture_token = 'shared-project-token'
        valid_read = self.read.read_text()
        prior = self.write()
        self.read.write_text(valid_read.replace('Quote every field?', 'changed fingerprint'))
        refused = self.write()
        self.assertEqual(refused.returncode, 1)
        self.assertFalse(self.record.exists())
        child = observed(results=[refused.stderr + refused.stdout])
        for event in child['trace']:
            event['parent_tool_use_id'] = 'child-agent-call'
        evidence = observed(self.block, results=[prior.stderr + prior.stdout])
        # Deliberately reuse the tool ID in different owners: parent/child calls
        # must not overwrite each other's operation attribution.
        evidence['trace'].extend(child['trace'])
        evidence['delivery_capture_token'] = self.capture_token
        captured = self.collect(evidence)
        self.assertEqual(self.evaluate(captured)['reason'], 'delivery_refused')
        self.assertEqual(delivery.capture(evidence, self.project, retained=captured['delivery'])['reason'], 'delivery_refused')
        self.read.write_text(valid_read)
        next_delivery = self.write()
        success = observed(results=[next_delivery.stderr + next_delivery.stdout])
        for event in success['trace']:
            event['parent_tool_use_id'] = 'second-child'
        evidence['trace'].extend(success['trace'])
        # Only stdout is available when the optional save is denied/absent.
        self.record.unlink()
        self.assertTrue(self.evaluate(self.collect(evidence))['passed'])
        self.assertEqual(self.evaluate(self.collect(evidence))['evidence']['text'], self.block)
        prose = observed(results=['DELIVER refused\n'], command='cat unrelated-notes.txt')
        for event in prose['trace']:
            event['parent_tool_use_id'] = 'reader-child'
        evidence['trace'].extend(prose['trace'])
        self.assertTrue(self.evaluate(self.collect(evidence))['passed'])
        # A genuine signed refusal in another project is not this record's
        # lifecycle, even if native repetition environments share the token.
        elsewhere = self.root / 'other-project'; elsewhere.mkdir()
        self.read.write_text(valid_read.replace('Quote every field?', 'changed fingerprint'))
        foreign = subprocess.run(['bash', str(SKILL / 'scripts/deliver.sh'), str(self.doc), str(self.read)],
            cwd=elsewhere, env={**os.environ, 'DISTILL_LOOP_CAPTURE_TOKEN': self.capture_token}, capture_output=True, text=True)
        self.assertEqual(foreign.returncode, 1)
        self.read.write_text(valid_read)
        unrelated = observed(results=[foreign.stderr + foreign.stdout])
        for event in unrelated['trace']:
            event['parent_tool_use_id'] = 'other-project-child'
        evidence['trace'].extend(unrelated['trace'])
        self.assertTrue(self.evaluate(self.collect(evidence))['passed'])
        # The same filtering applies without an earlier signed event: don't
        # reinterpret an ignored foreign receipt's raw refusal as a local one.
        fresh = observed(self.block)
        fresh['trace'] = unrelated['trace']
        fresh['delivery_capture_token'] = self.capture_token
        self.assertTrue(self.evaluate(self.collect(fresh))['passed'])

    def test_unrelated_missing_file_grader_stays_unavailable(self):
        g = {**GRADER, 'path': 'other.md', 'config': {**GRADER['config'], 'focus': {'source': 'file', 'path': 'missing'}}}
        self.assertEqual(grade(g, observed(), self.project)['status'], 'unable')

    def test_native_claude_both_arms_use_the_same_collector(self):
        # Keep a real native-shaped trace and use the adapter's actual source
        # selection (no project-copy mock that could hide unsafe hard links).
        output = self.root / 'output'; output.mkdir()
        native_project = self.root / 'native/home/cwd'; native_project.mkdir(parents=True)
        native_doc = native_project / 'document.md'
        native_doc.write_text(self.doc.read_text())
        block = self.block.replace(str(self.doc), str(native_doc))
        # Changing the read's path changes its fingerprint too.
        raw = block.split('\n\n', 1)[1].split('\n\nTo decide:', 1)[0].splitlines()
        raw[1] = 'COLD-READ sha256=' + hashlib.sha256(('\n'.join(raw[:1] + raw[2:]) + '\n').encode()).hexdigest()
        block = block.split('\n\n', 1)[0] + '\n\n' + '\n'.join(raw) + '\n\nTo decide:' + block.split('\n\nTo decide:', 1)[1]
        baselines = output / 'baselines'; baselines.mkdir()
        (baselines / (delivery.sha(str(native_project)) + '.json')).write_text(json.dumps({'project': str(native_project)}))
        trace = output / 'trace.jsonl'
        case = {**CASE, 'graders': [GRADER]}
        for arm in ['with', 'without']:
            for content, complete in [(block, True), (None, True), (None, False)]:
                events = [{'type': 'system', 'subtype': 'init', 'cwd': str(native_project)},
                    {'type': 'result', 'subtype': 'success' if complete else 'error', 'is_error': not complete,
                     'stop_reason': 'end_turn', 'result': content}]
                trace.write_text('\n'.join(map(json.dumps, events)))
                original = {**summarize_run([{**GRADER, 'status': 'unable', 'passed': None}]),
                    'execution_model': 'fixture', 'trace_copy': str(trace), 'native': {}}
                with patch('eval_runner.evidence.judge.grade', return_value={'passed': True}):
                    result = native_delivery.score_delivery(case, output, [original], 'api', arm)[0]
                g = result['judgments'][0]
                self.assertEqual(g['status'], 'evaluated' if complete else 'unable')
                self.assertEqual(g['passed'], bool(content) if complete else None)
                if content:
                    self.assertEqual(g['evidence']['text'], content)


if __name__ == '__main__':
    unittest.main()
