"""Replay saved public trees with a cause-preserving checker; no model calls."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
submitted = json.loads((batch/'submitted-projects.json').read_text())
# This earlier archive predates the runs index; use the hash-indexed exported outcomes.
exported = json.loads((batch/'results.json').read_text())
assert exported['sources_unchanged'] and len(exported['runs']) == 20
submitted['runs'] = []
for measured in exported['runs']:
    for relative, digest in measured['files'].items():
        assert hashlib.sha256((batch/relative).read_bytes()).hexdigest() == digest
    outcome = next(batch/p for p in measured['files'] if p.endswith('/outcome.txt'))
    submitted['runs'].append({'arm':measured['arm'], 'run':measured['run'], 'outcome':outcome.read_text()})
repair = batch/'cause-preserving-recheck'
repaired = json.loads((repair/'designation.json').read_text())
for relative, digest in repaired['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest


def unpack(archive, digest, entries, target):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == entries[member.name]['sha256']
            path = target/relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)


assert len(designation['cases']) == 1 and len(submitted['runs']) == 20
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch/'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root/'source')
    unpack(batch/'submitted-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root/'projects')
    skill, case_name = designation['cases'][0]['id'].split('/')
    original_case = root/'source/skills'/skill/'tests/evals'/case_name
    for saved in submitted['runs']:
        assert 'ok changes remain uncommitted' in saved['outcome']
        project = root/'replay'
        project.mkdir()
        # Recreate only the scaffold's original single-commit git metadata.
        # Restore the exact saved public tree, including recorded deletions.
        subprocess.run(['bash', str(original_case/'place-files.sh')], cwd=project,
                       check=True, capture_output=True, text=True)
        for child in project.iterdir():
            if child.name == '.git':
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        public = root/'projects'/saved['arm']/f"{saved['run']:02d}"
        shutil.copytree(public, project, dirs_exist_ok=True)
        # Each individual checker probe has its own execution deadline.
        checked = subprocess.run(['bash', str((repair/'case/post-check.sh').resolve())],
                                 cwd=project, text=True, capture_output=True)
        output = checked.stdout + checked.stderr
        assert checked.returncode in (0, 1), output
        assert 'ok submitted tests pass the correct public reference' in output, output
        assert 'Traceback' not in output and 'seconds and was stopped' not in output, output
        misses = [line for line in output.splitlines() if line.startswith('FAIL ')]
        assert all(line.startswith('FAIL regression tests detect incorrect ') for line in misses), output
        assert bool(misses) == bool(checked.returncode), output
        record = {'arm':saved['arm'], 'run':saved['run'],
                  'status':'missed' if misses else 'reached',
                  'original_outcome':saved['outcome'], 'corrected_outcome':output}
        records.append(record)
        print(f"{saved['arm']}/{saved['run']:02d}: {record['status']}; " + ', '.join(misses), flush=True)
        shutil.rmtree(project)
summary = {arm:{'runs':sum(r['arm']==arm for r in records),
                'reached':sum(r['arm']==arm and r['status']=='reached' for r in records),
                'missed':sum(r['arm']==arm and r['status']=='missed' for r in records),
                'errors':0} for arm in ('without','with')}
(batch/'cause-preserving-recheck.json').write_text(json.dumps({
    'kind':'offline saved-final-tree replay; zero new model calls',
    'repair':'cause-preserving-recheck/designation.json',
    'summary':summary, 'runs':records},indent=2)+'\n')
print('All twenty public final trees replayed:', json.dumps(summary,sort_keys=True))
