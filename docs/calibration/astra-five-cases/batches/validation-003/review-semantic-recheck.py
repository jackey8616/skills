"""Verify and replay all 100 manually audited public review replies."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
component_names = ['batch-index-semantic-audit-progress.json',
                   'empty-history-semantic-audit-progress.json',
                   'single-absence-semantic-audit-progress.json',
                   'object-order-semantic-audit-progress.json',
                   'required-value-semantic-audit-progress.json']
components = [json.loads((batch/name).read_text()) for name in component_names]
judgments = {(c['case'], r['arm'], r['run']): r for c in components for r in c['runs']}
expected = {(c['id'], arm, n) for c in designation['cases']
            if c['id'].startswith('test-first-code-review/')
            for arm in ('without', 'with') for n in range(1, 11)}
assert len(judgments) == 100 and set(judgments) == expected
projects = json.loads((batch/'review-project-progress.json').read_text())
assert projects['all_review_projects_complete']
assert {(r['case'], r['arm'], r['run']) for r in projects['runs']} == expected
assert all(r['public_regular_files_unchanged'] for r in projects['runs'])
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    for index, case in enumerate(designation['cases']):
        if not case['id'].startswith('test-first-code-review/'):
            continue
        skill, name = case['id'].split('/')
        frozen = Path(designation['snapshot'])/'skills'/skill/'tests/evals'/name
        # Only verified frozen regular files are read; no model traces.
        for relative, entry in case['files'].items():
            path = frozen/relative
            assert hashlib.sha256(path.read_bytes()).hexdigest() == entry['sha256']
            assert path.stat().st_mode & 0o777 == entry['mode']
        common = frozen.parent/'post-check.py'
        common_name = f'skills/{skill}/tests/evals/post-check.py'
        assert hashlib.sha256(common.read_bytes()).hexdigest() == designation['archive']['files'][common_name]['sha256']
        checker = frozen
        repair_identity = case['identity']
        repair_names = {'history-summary-with-empty-order-gap': 'empty-cross-call-sharing-recheck',
                        'batch-patch-with-index-gap': 'combined-index-range-recheck'}
        if name in repair_names:
            repair = batch/repair_names[name]
            repaired = json.loads((repair/'designation.json').read_text())
            for relative, digest in repaired['files'].items():
                assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
            checker = repair/'case'
            for relative, entry in case['files'].items():
                if relative != 'post-check.py':
                    assert hashlib.sha256((checker/relative).read_bytes()).hexdigest() == entry['sha256']
                    assert (checker/relative).stat().st_mode & 0o777 == entry['mode']
            assert (repair/'post-check.py').read_bytes() == common.read_bytes()
            repair_identity = repaired['corrected_case_identity']
        project = root/name
        project.mkdir()
        result = subprocess.run(['bash', str(frozen/'place-files.sh')], cwd=project,
                                text=True, capture_output=True, timeout=90)
        assert result.returncode == 0, result.stdout+result.stderr
        for arm in ('without', 'with'):
            for number in range(1, 11):
                source = Path(designation['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
                public = json.loads((source/'evidence.json').read_text())['last_message']
                outcome = source/'outcome/outcome.txt'
                judgment = judgments[case['id'], arm, number]
                assert hashlib.sha256(public.encode()).hexdigest() == judgment['public_reply_sha256']
                assert hashlib.sha256(outcome.read_bytes()).hexdigest() == judgment['outcome_sha256']
                message = root/'reply.md'
                message.write_text(public)
                result = subprocess.run(['bash', str(checker/'post-check.sh')], cwd=project,
                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1', EVAL_LAST_MESSAGE=str(message)),
                    text=True, capture_output=True, timeout=90)
                assert result.returncode in (0, 1) and not result.stderr, result.stderr
                status = 'reached' if result.returncode == 0 else 'missed'
                assert status == judgment['review_status'], (case['id'], arm, number, judgment, result.stdout)
                records.append({'case': case['id'], **judgment,
                                'corrected_case_identity': repair_identity,
                                'replayed_status': status, 'checker_output': result.stdout})
        shutil.rmtree(project)
summary = {c['case']: {arm: {
    'runs': sum(r['case'] == c['case'] and r['arm'] == arm for r in records),
    'reached': sum(r['case'] == c['case'] and r['arm'] == arm and r['review_status'] == 'reached' for r in records)
    } for arm in ('without', 'with')} for c in components}
(batch/'review-semantic-audit.json').write_text(json.dumps({
    'kind': 'All 100 manual public-reply judgments agree with verified frozen or explicitly repaired checker replay',
    'checked_at': datetime.now(timezone.utc).isoformat(), 'complete': True,
    'model_calls': 0, 'summary': summary, 'runs': records,
    'components': {name: hashlib.sha256((batch/name).read_bytes()).hexdigest() for name in component_names},
    'project_comparison_sha256': hashlib.sha256((batch/'review-project-progress.json').read_bytes()).hexdigest(),
    'limitation': 'Complete review-case semantic audit; whole-batch final archives, original-checker replay and source verification remain required. Validation-003 final qualification and independent review remain separately required.'
}, indent=2)+'\n')
print(json.dumps(summary, indent=2))
