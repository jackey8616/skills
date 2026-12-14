"""Replay the corrected grader on completed public projects, never model traces."""
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

repair = Path(__file__).resolve().parent
batches = repair.parent.parent
designation = json.loads((repair/'designation.json').read_text())
for relative, digest in designation['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
case = repair/'case'
case_id = 'review-loop/merged-json-history'
selected = sys.argv[1:] or ['smoke-037', 'validation-001', 'validation-002', 'validation-003']


def public_files(root):
    files = {}
    for path in root.rglob('*'):
        relative = path.relative_to(root)
        if (not path.is_file() or path.is_symlink() or '.git' in relative.parts
                or '__pycache__' in relative.parts or path.suffix == '.pyc'):
            continue
        assert 'transport' not in relative.parts and not path.name.startswith('rollout-')
        files[relative.as_posix()] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                     'mode': path.stat().st_mode & 0o777}
    return files


for batch_name in selected:
    batch = batches/batch_name
    measured = json.loads((batch/'designation.json').read_text())
    index, original = next((i, c) for i, c in enumerate(measured['cases']) if c['id'] == case_id)
    for relative, entry in original['files'].items():
        if relative in ('post-check.py', 'post-check-reference.py', 'post-check-tests.py'):
            continue
        assert hashlib.sha256((case/relative).read_bytes()).hexdigest() == entry['sha256']
        assert (case/relative).stat().st_mode & 0o777 == entry['mode']
    # The older smoke batch also needs its separately documented exception-adapter repair.
    if batch_name == 'smoke-037':
        adapter = json.loads((batch/'cause-preserving-recheck/designation.json').read_text())
        assert hashlib.sha256((case/'post-check.py').read_bytes()).hexdigest() == adapter['files']['case/post-check.py']
    else:
        assert hashlib.sha256((case/'post-check.py').read_bytes()).hexdigest() == original['files']['post-check.py']['sha256']
    output = repair/(batch_name+'.json')
    previous = json.loads(output.read_text()) if output.exists() else {'runs': []}
    records = {(r['arm'], r['run']): r for r in previous['runs']}
    for arm in ('without', 'with'):
        for number in range(1, 11):
            run = Path(measured['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
            outcome = run/'outcome/outcome.txt'
            if not outcome.is_file():
                continue
            source = run/'project'
            before = public_files(source)
            outcome_hash = hashlib.sha256(outcome.read_bytes()).hexdigest()
            public_reply = json.loads((run/'evidence.json').read_text())['last_message']
            reply_hash = hashlib.sha256(public_reply.encode()).hexdigest()
            key = arm, number
            if key in records:
                assert records[key]['public_project_files'] == before
                assert records[key]['outcome_sha256'] == outcome_hash
                assert records[key]['public_reply_sha256'] == reply_hash
                assert previous['corrected_case_identity'] == designation['corrected_case_identity']
                continue
            raw_failures = [line for line in outcome.read_text().splitlines() if line.startswith('FAIL ')]
            assert outcome.read_text().startswith(('ok ', 'FAIL '))
            with tempfile.TemporaryDirectory() as temporary:
                project = Path(temporary)/'project'
                project.mkdir()
                scaffold = subprocess.run(['bash', str(case/'place-files.sh')], cwd=project,
                                          text=True, capture_output=True, timeout=90)
                assert scaffold.returncode == 0, scaffold.stdout+scaffold.stderr
                for child in project.iterdir():
                    if child.name == '.git':
                        continue
                    if child.is_dir() and not child.is_symlink():
                        shutil.rmtree(child)
                    else:
                        child.unlink()
                for relative, entry in before.items():
                    target = project/relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    data = (source/relative).read_bytes()
                    assert hashlib.sha256(data).hexdigest() == entry['sha256']
                    target.write_bytes(data)
                    target.chmod(entry['mode'])
                checked = subprocess.run(['bash', str(case/'post-check.sh')], cwd=project,
                    env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'),
                    text=True, capture_output=True, timeout=240)
                assert checked.returncode in (0, 1) and not checked.stderr, checked.stderr
            assert public_files(source) == before
            records[key] = {'arm': arm, 'run': number,
                'raw_status': 'missed' if raw_failures else 'reached',
                'raw_failures': raw_failures,
                'corrected_status': 'reached' if checked.returncode == 0 else 'missed',
                'corrected_failures': [line for line in checked.stdout.splitlines() if line.startswith('FAIL ')],
                'checker_output': checked.stdout, 'checker_exit_code': checked.returncode,
                'public_project_files': before, 'original_project_unchanged': True,
                'outcome_sha256': outcome_hash, 'public_reply_sha256': reply_hash}
            summary = {a: {'runs': sum(r['arm'] == a for r in records.values()),
                           'reached': sum(r['arm'] == a and r['corrected_status'] == 'reached'
                                          for r in records.values())} for a in ('without', 'with')}
            output.write_text(json.dumps({'kind': 'Corrected diagnostic grader on saved public projects',
                'checked_at': datetime.now(timezone.utc).isoformat(), 'model_calls': 0,
                'batch': batch_name, 'case': case_id, 'complete': len(records) == 20,
                'corrected_case_identity': designation['corrected_case_identity'],
                'repair_designation_sha256': hashlib.sha256((repair/'designation.json').read_bytes()).hexdigest(),
                'summary': summary, 'runs': list(records.values()),
                'limitation': 'Separate corrected grades; original outcomes and evaluator source-integrity flags are preserved. Final export and frozen-grade replay remain independently required.'
            }, indent=2)+'\n')
            print(f'{batch_name}/{arm}/{number}: {records[key]["corrected_status"]}', flush=True)
    print(f'{batch_name}: {len(records)} completed public projects rechecked', flush=True)
