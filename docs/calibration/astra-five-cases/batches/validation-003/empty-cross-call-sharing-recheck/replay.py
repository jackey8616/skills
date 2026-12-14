"""Compare previous and corrected checkers on every saved public review."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

repair = Path(__file__).resolve().parent
designation = json.loads((repair/'designation.json').read_text())
for relative, digest in designation['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
case = repair/'case'
case_id = 'test-first-code-review/history-summary-with-empty-order-gap'
batch_names = ('smoke-046', 'validation-001', 'validation-002', 'validation-003')
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    previous = root/'previous'
    previous.mkdir()
    shutil.copy2(repair/'previous-post-check.py', previous/'post-check.py')
    shutil.copy2(repair/'post-check.py', root/'post-check.py')
    project = root/'project'
    project.mkdir()
    scaffold = subprocess.run(['bash', str(case/'place-files.sh')], cwd=project,
                              text=True, capture_output=True, timeout=90)
    assert scaffold.returncode == 0, scaffold.stdout+scaffold.stderr
    for batch_name in batch_names:
        batch = repair.parent.parent/batch_name
        measured = json.loads((batch/'designation.json').read_text())
        index, original = next((i, c) for i, c in enumerate(measured['cases']) if c['id'] == case_id)
        for relative, entry in original['files'].items():
            if relative == 'post-check.py':
                continue
            if batch_name == 'smoke-046' and relative in ('case.yaml', 'graders/02-legacy-finding.md'):
                prior = batch/'empty-history-finding-recheck-v2'
                prior_manifest = json.loads((prior/'designation.json').read_text())
                digest = prior_manifest['files']['case/'+relative]
                assert hashlib.sha256((prior/'case'/relative).read_bytes()).hexdigest() == digest
                assert hashlib.sha256((case/relative).read_bytes()).hexdigest() == digest
                assert (case/relative).stat().st_mode & 0o777 == entry['mode']
                continue
            assert hashlib.sha256((case/relative).read_bytes()).hexdigest() == entry['sha256']
            assert (case/relative).stat().st_mode & 0o777 == entry['mode']
        for arm in ('without', 'with'):
            for number in range(1, 11):
                run = Path(measured['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
                outcome = run/'outcome/outcome.txt'
                if not outcome.is_file():
                    continue
                public = json.loads((run/'evidence.json').read_text())['last_message']
                archived = batch/'runs'/case_id/arm/f'{number:02d}'/'reply.md'
                if archived.exists():
                    assert archived.read_text() == public
                reply = root/'reply.md'
                reply.write_text(public)
                env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', EVAL_LAST_MESSAGE=str(reply))
                old = subprocess.run([sys.executable, '-B', str(previous/'post-check.py')],
                    cwd=project, env=env, text=True, capture_output=True, timeout=30)
                new = subprocess.run(['bash', str(case/'post-check.sh')],
                    cwd=project, env=env, text=True, capture_output=True, timeout=30)
                assert old.returncode in (0, 1) and not old.stderr, old.stderr
                assert new.returncode in (0, 1) and not new.stderr, new.stderr
                record = {'batch': batch_name, 'arm': arm, 'run': number,
                    'previous_status': 'reached' if old.returncode == 0 else 'missed',
                    'corrected_status': 'reached' if new.returncode == 0 else 'missed',
                    'changed_from_previous_checker': old.returncode != new.returncode,
                    'previous_checker_output': old.stdout, 'checker_output': new.stdout,
                    'public_reply_sha256': hashlib.sha256(public.encode()).hexdigest(),
                    'raw_outcome_sha256': hashlib.sha256(outcome.read_bytes()).hexdigest(),
                    'raw_outcome': outcome.read_text()}
                records.append(record)
                if record['changed_from_previous_checker']:
                    print(f'{batch_name}/{arm}/{number}: {record["previous_status"]} -> {record["corrected_status"]}', flush=True)
summary = {name: {arm: {
    'runs': sum(r['batch'] == name and r['arm'] == arm for r in records),
    'reached': sum(r['batch'] == name and r['arm'] == arm and r['corrected_status'] == 'reached' for r in records)
} for arm in ('without', 'with')} for name in batch_names}
(repair/'replay.json').write_text(json.dumps({
    'kind': 'Saved-public-reply replay of cross-call sharing wording repair',
    'model_calls': 0, 'complete': len(records) == 80,
    'historical_batches_complete': all(summary[name][arm]['runs'] == 10
        for name in batch_names[:-1] for arm in ('without', 'with')),
    'corrected_case_identity': designation['corrected_case_identity'],
    'repair_designation_sha256': hashlib.sha256((repair/'designation.json').read_bytes()).hexdigest(),
    'summary': summary, 'runs': records,
    'limitation': 'Original grades and public artifacts preserved. Validation-003 is still running; repeat after all 20 related replies exist. Whole-batch source, archive, original-checker replay and independent review remain required.'
}, indent=2)+'\n')
print(json.dumps(summary, indent=2))
