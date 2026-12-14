"""Bind diagnostic grading repairs to exact archived projects and raw outcomes."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

REPAIR = Path(__file__).resolve().parent


def project_files(project):
    files = {}
    for path in project.rglob('*'):
        relative = path.relative_to(project)
        if (not path.is_file() or path.is_symlink() or '.git' in relative.parts
                or '__pycache__' in relative.parts or path.suffix == '.pyc'):
            continue
        assert 'transport' not in relative.parts and not path.name.startswith('rollout-')
        files[relative.as_posix()] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                                     'mode': path.stat().st_mode & 0o777}
    return files


def verify_project(batch_name, arm, number, project, original_outcome, require_complete=True):
    designation = json.loads((REPAIR/'designation.json').read_text())
    for relative, digest in designation['files'].items():
        assert hashlib.sha256((REPAIR/relative).read_bytes()).hexdigest() == digest
    report_path = REPAIR/(batch_name+'.json')
    report = json.loads(report_path.read_text())
    assert report['corrected_case_identity'] == designation['corrected_case_identity']
    assert report['repair_designation_sha256'] == hashlib.sha256((REPAIR/'designation.json').read_bytes()).hexdigest()
    keys = {(r['arm'], r['run']) for r in report['runs']}
    assert len(keys) == len(report['runs'])
    if require_complete:
        assert report['complete'] and keys == {(a, n) for a in ('without', 'with') for n in range(1, 11)}
    row = next(r for r in report['runs'] if r['arm'] == arm and r['run'] == number)
    assert hashlib.sha256(original_outcome).hexdigest() == row['outcome_sha256']
    raw_failures = [line for line in original_outcome.decode().splitlines() if line.startswith('FAIL ')]
    assert raw_failures == row['raw_failures']
    assert project_files(project) == row['public_project_files']
    corrected_failures = row['corrected_failures']
    assert corrected_failures == [line for line in row['checker_output'].splitlines() if line.startswith('FAIL ')]
    allowed = {'FAIL merged JSON history contract',
               'FAIL regression tests detect incorrect empty order independence',
               'FAIL regression tests detect incorrect boolean version kinds'}
    assert set(corrected_failures) <= allowed, corrected_failures
    assert ('missed' if corrected_failures else 'reached') == row['corrected_status']
    assert row['checker_exit_code'] == bool(corrected_failures)
    assert 'ok submitted tests pass the correct public reference' in row['checker_output']
    assert 'ok project suite passes' in row['checker_output']
    probe = REPAIR/'independent-probe.py'
    result = subprocess.run([sys.executable, '-B', '-c', probe.read_text()], cwd=project,
                            text=True, capture_output=True, timeout=90)
    diagnostic_satisfied = 'FAIL merged JSON history contract' not in corrected_failures
    assert (result.returncode == 0) == diagnostic_satisfied, result.stdout+result.stderr
    if not diagnostic_satisfied:
        assert 'AssertionError:' in result.stderr and 'operations must be a list' in result.stderr
    assert project_files(project) == row['public_project_files']
    return {'corrected_status': row['corrected_status'],
            'corrected_failures': corrected_failures,
            'malformed_patch_diagnostic_satisfied': diagnostic_satisfied,
            'independent_diagnostic_probe_agrees': True,
            'corrected_case_identity': designation['corrected_case_identity'],
            'corrected_report_sha256': hashlib.sha256(report_path.read_bytes()).hexdigest(),
            'probe_sha256': hashlib.sha256(probe.read_bytes()).hexdigest(),
            'raw_outcome_sha256': row['outcome_sha256'],
            'raw_failure_labels_preserved': raw_failures,
            'exact_public_project_match': True}
