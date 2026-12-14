"""Replay all twenty saved public replies under the documented grading repair."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
results = json.loads((batch/'results.json').read_text())
semantic = json.loads((batch/'semantic-audit.json').read_text())
assert results['sources_unchanged'] and semantic['complete']
expected = {(arm, n) for arm in ('without', 'with') for n in range(1, 11)}
judgments = {(r['arm'], r['run']): r for r in semantic['runs']}
assert len(results['runs']) == len(semantic['runs']) == 20
assert set(judgments) == {(r['arm'], r['run']) for r in results['runs']} == expected
repair = batch/'present-null-recheck-v4'
repair_record = json.loads((repair/'designation.json').read_text())
assert repair_record['measured_case_identity'] == designation['cases'][0]['identity']
assert {p.relative_to(repair).as_posix() for p in repair.rglob('*') if p.is_file()
        and p != repair/'designation.json'} == set(repair_record['files'])
for relative, digest in repair_record['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
archive = batch/'source.tar.gz'
assert hashlib.sha256(archive.read_bytes()).hexdigest() == designation['archive']['sha256']
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    seen = set()
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen
            seen.add(member.name)
            data = tar.extractfile(member).read()
            entry = designation['archive']['files'][member.name]
            assert hashlib.sha256(data).hexdigest() == entry['sha256'] and member.mode == entry['mode']
            target = root/'source'/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(member.mode)
    assert seen == set(designation['archive']['files'])
    case = root/'source/skills/test-first-code-review/tests/evals/history-summary-with-single-absence-gap'
    project = root/'project'
    project.mkdir()
    subprocess.run(['bash', str(case/'place-files.sh')], cwd=project,
                   check=True, capture_output=True, timeout=90)
    for measured in results['runs']:
        assert measured['raw']['outcome']['status'] in ('reached', 'missed'), 'Execution errors are not misses'
        for relative, digest in measured['files'].items():
            assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
        reply = next(batch/p for p in measured['files'] if p.endswith('/reply.md'))
        judgment = judgments[measured['arm'], measured['run']]
        assert hashlib.sha256(reply.read_bytes()).hexdigest() == judgment['reply_sha256']
        status = judgment['semantic_status']
        assert status in ('reached', 'missed')
        outcome = subprocess.run(['bash', str(repair/'case/post-check.sh')], cwd=project,
                                 env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply)),
                                 text=True, capture_output=True, timeout=90)
        assert outcome.returncode in (0, 1), outcome.stdout + outcome.stderr
        assert (outcome.returncode == 0) == (status == 'reached'), (judgment, outcome.stdout, outcome.stderr)
        records.append({'arm': measured['arm'], 'run': measured['run'],
                        'raw_status': measured['raw']['outcome']['status'],
                        'corrected_status': status, 'reply_sha256': judgment['reply_sha256'],
                        'checker_output': outcome.stdout + outcome.stderr})
summary = {arm: {'runs': 10, 'reached': sum(r['arm'] == arm and r['corrected_status'] == 'reached'
                                          for r in records), 'errors': 0} for arm in ('without', 'with')}
record = {'kind': 'Saved-public-reply replay with independently proved present-null alternative',
          'model_calls': 0, 'complete': True, 'repair': 'present-null-recheck-v4/designation.json',
          'runs': records, 'summary': summary}
(batch/'recheck.json').write_text(json.dumps(record, indent=2)+'\n')
print(json.dumps(summary, indent=2))
