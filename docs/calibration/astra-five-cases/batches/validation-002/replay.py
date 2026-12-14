"""Replay frozen outcome checks offline; optional args: batch, project archive dir."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile

batch = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(__file__).resolve().parent
evidence = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else batch
designation = json.loads((batch / 'designation.json').read_text())
results = json.loads((batch / 'results.json').read_text())
submitted = json.loads((evidence / 'submitted-projects.json').read_text())
assert submitted['schema_version'] == 2
if not results['sources_unchanged']:
    subprocess.run([sys.executable, '-B', str(batch/'source-integrity-audit.py')], check=True)
for name in ('designation', 'results'):
    assert hashlib.sha256((batch / (name + '.json')).read_bytes()).hexdigest() == submitted[name + '_sha256']


def unpack(archive, digest, entries, target):
    assert hashlib.sha256(archive.read_bytes()).hexdigest() == digest
    seen = set()
    with tarfile.open(archive) as tar:
        for member in tar:
            relative = Path(member.name)
            assert member.isfile() and not relative.is_absolute() and '..' not in relative.parts
            assert member.name not in seen
            seen.add(member.name)
            data = tar.extractfile(member).read()
            assert hashlib.sha256(data).hexdigest() == entries[member.name]['sha256']
            assert member.mode == entries[member.name]['mode']
            path = target / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            path.chmod(member.mode)
    assert seen == set(entries)


raw_runs = {(r['case'], r['arm'], r['run']): r for r in results['runs']}
assert len(raw_runs) == len(submitted['runs'])
assert set(raw_runs) == {(r['case'], r['arm'], r['run']) for r in submitted['runs']}
assert all(r['prefix'] == f"{r['case']}/{r['arm']}/{r['run']:02d}" for r in submitted['runs'])
records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    unpack(batch / 'source.tar.gz', designation['archive']['sha256'],
           designation['archive']['files'], root / 'source')
    unpack(evidence / 'submitted-projects.tar.gz', submitted['archive_sha256'],
           submitted['files'], root / 'projects')
    for saved in submitted['runs']:
        raw = raw_runs[saved['case'], saved['arm'], saved['run']]
        for relative, digest in raw['files'].items():
            assert hashlib.sha256((batch / relative).read_bytes()).hexdigest() == digest
        status = (raw['raw'].get('outcome') or {}).get('status', 'unable')
        assert status == saved['raw_status']
        record = {key: saved[key] for key in ('case', 'arm', 'run', 'raw_status')}
        if status not in ('reached', 'missed'):
            record.update(replay_status='not_replayed', agrees_with_raw=None,
                          reason='Preserved execution error; not reclassified as a miss')
            records.append(record)
            continue
        assert saved['project_available']
        skill, name = saved['case'].split('/')
        case = root / 'source/skills' / skill / 'tests/evals' / name
        project = root / 'replay'
        project.mkdir()
        scaffold = subprocess.run(['bash', str(case / 'place-files.sh')], cwd=project,
                                  text=True, capture_output=True)
        assert scaffold.returncode == 0, scaffold.stdout + scaffold.stderr
        # Keep only the scaffold's git history, then restore the exact public
        # final tree. Removing all other files also preserves submitted deletions.
        for child in project.iterdir():
            if child.name == '.git':
                continue
            if child.is_dir() and not child.is_symlink():
                shutil.rmtree(child)
            else:
                child.unlink()
        public = root / 'projects' / saved['prefix']
        if public.exists():
            shutil.copytree(public, project, dirs_exist_ok=True)
        reply = next((batch / p for p in raw['files'] if p.endswith('/reply.md')), None)
        env = dict(os.environ)
        env.pop('EVAL_LAST_MESSAGE', None)
        if reply is not None:
            env['EVAL_LAST_MESSAGE'] = str(reply)
        # Frozen checkers retain their individual probe deadlines.
        checked = subprocess.run(['bash', str(case / 'post-check.sh')], cwd=project,
                                 env=env, text=True, capture_output=True)
        output = checked.stdout + checked.stderr
        replay_status = ('reached' if checked.returncode == 0 else
                         'missed' if checked.returncode == 1 else 'error')
        record.update(replay_status=replay_status, agrees_with_raw=replay_status == status,
                      checker_exit_code=checked.returncode, checker_output=output)
        records.append(record)
        print(f"{saved['prefix']}: raw={status} replay={replay_status}", flush=True)
        shutil.rmtree(project)
summary = {}
for case in designation['cases']:
    summary[case['id']] = {}
    for arm in ('without', 'with'):
        rows = [r for r in records if r['case'] == case['id'] and r['arm'] == arm]
        summary[case['id']][arm] = {
            'runs': len(rows), 'reached': sum(r['replay_status'] == 'reached' for r in rows),
            'missed': sum(r['replay_status'] == 'missed' for r in rows),
            'errors_or_unreplayed': sum(r['replay_status'] not in ('reached', 'missed') for r in rows),
            'mismatches': sum(r['agrees_with_raw'] is False for r in rows)}
record = {'kind': 'Frozen-checker replay of saved public projects/replies; zero new model calls',
          'limitation': 'Grade reproducibility only; semantic review and oracle validity require separate evidence.',
          'summary': summary, 'runs': records}
(evidence / 'replay.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps(summary, indent=2))
raise SystemExit(any(r['replay_status'] not in ('reached', 'missed') or
                     r['agrees_with_raw'] is False for r in records))
