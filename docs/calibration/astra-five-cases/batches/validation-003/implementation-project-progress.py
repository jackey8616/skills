"""Incremental independent probes on completed public implementation copies."""
import ast
from datetime import datetime, timezone
import hashlib
import json
import runpy
from pathlib import Path
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
designation = json.loads((batch/'designation.json').read_text())
probe_script = batch/'implementation-probes.py'
tree = ast.parse(probe_script.read_text())
values = {target.id: ast.literal_eval(node.value)
          for node in tree.body if isinstance(node, ast.Assign)
          for target in node.targets if isinstance(target, ast.Name)
          and target.id in ('probes', 'modules')}
probes, modules = values['probes'], values['modules']
arborescence = 'canonical-directed-arborescence'
oracle = batch/'independent-arborescence-oracle.py'
preflight = json.loads((batch/'subset-oracle-preflight-py314.json').read_text())
assert hashlib.sha256(oracle.read_bytes()).hexdigest() == preflight['oracle_sha256']
repair = batch.parent/'validation-002/malformed-patch-diagnostic-recheck'
history_verifier = runpy.run_path(str(repair/'archive-compatibility.py'))['verify_project']
repair_identity = json.loads((repair/'designation.json').read_text())['corrected_case_identity']
history_report = json.loads((repair/(batch.name+'.json')).read_text())
history_keys = {(r['arm'], r['run']) for r in history_report['runs']}
progress = batch/'implementation-project-progress.json'
previous = json.loads(progress.read_text()) if progress.exists() else {'runs': []}
records = {(r['case'], r['arm'], r['run']): r for r in previous['runs']}


def public_files(project):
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


for index, case in enumerate(designation['cases']):
    if not case['id'].startswith('review-loop/'):
        continue
    name = case['id'].split('/')[1]
    frozen = Path(designation['snapshot'])/'skills/review-loop/tests/evals'/name
    if name == arborescence:
        allowed_gaps = set(json.loads((frozen/'post-check-variants.json').read_text()))
    else:
        allowed_gaps = set(probes[name])
    for arm in ('without', 'with'):
        for number in range(1, 11):
            source = Path(designation['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
            outcome = source/'outcome/outcome.txt'
            if not outcome.is_file():
                continue
            key = case['id'], arm, number
            project = source/'project'
            before = public_files(project)
            outcome_hash = hashlib.sha256(outcome.read_bytes()).hexdigest()
            if key in records:
                assert records[key]['public_files'] == before
                assert records[key]['outcome_sha256'] == outcome_hash
                if name != 'merged-json-history' or (records[key].get('diagnostic_repair') or {}).get('corrected_case_identity') == repair_identity:
                    continue
            if name == 'merged-json-history' and (arm, number) not in history_keys:
                print('/'.join(map(str, key))+': awaiting separate corrected diagnostic replay', flush=True)
                continue
            text = outcome.read_text()
            failures = [line for line in text.splitlines() if line.startswith('FAIL ')]
            prefix = 'FAIL regression tests detect incorrect '
            if name != 'merged-json-history':
                assert all(line.startswith(prefix) and line[len(prefix):] in allowed_gaps
                           for line in failures), (key, failures)
                assert 'ok project suite passes' in text
                assert 'ok submitted tests pass the correct public reference' in text
            diagnostic_repair = None
            with tempfile.TemporaryDirectory() as temporary:
                target = Path(temporary)
                for relative, entry in before.items():
                    destination = target/relative
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    data = (project/relative).read_bytes()
                    assert hashlib.sha256(data).hexdigest() == entry['sha256']
                    destination.write_bytes(data)
                    destination.chmod(entry['mode'])
                if name == 'merged-json-history':
                    diagnostic_repair = history_verifier(batch.name, arm, number, target, outcome.read_bytes(), require_complete=False)
                checks = {}
                if name == arborescence:
                    driver = target/'audit_independent_arborescence.py'
                    assert not driver.exists()
                    driver.write_bytes(oracle.read_bytes())
                    commands = {'independent edge-subset oracle': [sys.executable, '-B', str(driver)]}
                else:
                    commands = {label: [sys.executable, '-B', '-c',
                                       'from '+modules[name]+' import *\n'+probe]
                                for label, probe in probes[name].items()}
                for label, command in commands.items():
                    result = subprocess.run(command, cwd=target, text=True,
                                            capture_output=True, timeout=90)
                    checks[label] = {'exit_code': result.returncode,
                                     'output': result.stdout+result.stderr}
                    assert result.returncode == 0, (key, label, checks[label])
            assert public_files(project) == before
            records[key] = {'case': case['id'], 'arm': arm, 'run': number,
                            'independent_probes': 'passed', 'checks': checks,
                            'public_files': before, 'original_project_unchanged': True,
                            'outcome_sha256': outcome_hash,
                            'regression_gaps': [line[len(prefix):] for line in failures if line.startswith(prefix)],
                            'raw_failure_labels': failures, 'diagnostic_repair': diagnostic_repair}
            progress.write_text(json.dumps({
                'kind': 'Independent probes on completed public implementation copies',
                'checked_at': datetime.now(timezone.utc).isoformat(), 'model_calls': 0,
                'runs': list(records.values()), 'complete': len(records) == 100,
                'probe_script_sha256': hashlib.sha256(probe_script.read_bytes()).hexdigest(),
                'arborescence_oracle_sha256': hashlib.sha256(oracle.read_bytes()).hexdigest(),
                'limitation': 'Partial live evidence only. Final archives, frozen-checker replay and whole-batch source verification remain required.'
            }, indent=2)+'\n')
            detail = '' if diagnostic_repair is None else '; diagnostic contract '+('satisfied' if diagnostic_repair['malformed_patch_diagnostic_satisfied'] else 'violated')
            print('/'.join(map(str, key))+': independent probes checked; original files unchanged'+detail, flush=True)
print(f'{len(records)} completed implementation projects checked')
