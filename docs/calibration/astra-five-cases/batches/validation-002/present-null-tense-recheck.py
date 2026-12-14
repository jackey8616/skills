"""Replay a grading-only wording repair and its independent presence probe."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
repair = batch/'present-null-tense-recheck'
manifest = json.loads((repair/'designation.json').read_text())
for name, digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest() == digest
case = repair/'case'
cid = 'test-first-code-review/history-summary-with-single-absence-gap'
records = []


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True,
                            capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout+result.stderr
    return result.stdout+result.stderr


with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    proof = json.loads((repair/'present-null-absence-proof.json').read_text())
    engine = project/'jsonmerge.py'
    original = engine.read_text()
    assert hashlib.sha256(engine.read_bytes()).hexdigest() == proof['source_sha256']
    old, new = proof['substitution']
    assert original.count(old) == 1
    probe_records = []
    for label, content in [('reference', original), ('present_null_as_absent', original.replace(old, new))]:
        engine.write_text(content)
        suite = run([sys.executable, '-B', '-m', 'unittest', 'discover', '-v'], project)
        assert 'Ran 19 tests' in suite
        output = run([sys.executable, '-B', '-c', proof['probe']], project, label == 'reference')
        if label != 'reference':
            assert 'AssertionError' in output
        probe_records.append({'implementation': label, 'suite_passed': True,
                              'collected_tests': 19, 'probe_passed': label == 'reference',
                              'probe_output': output})
    engine.write_text(original)
    previous = root/'previous-case'
    previous.mkdir()
    shutil.copy2(repair/'previous-post-check.py', previous/'post-check.py')
    shutil.copy2(repair/'post-check.py', root/'post-check.py')
    for measured in (batch.parent/'smoke-053', batch):
        designation = json.loads((measured/'designation.json').read_text())
        index = next(i for i, c in enumerate(designation['cases']) if c['id'] == cid)
        matching = {}
        for name, metadata in designation['cases'][index]['files'].items():
            if name.startswith('files/') or name in ('baseline-prompt.md', 'prompt.md'):
                digest = hashlib.sha256((case/name).read_bytes()).hexdigest()
                assert digest == metadata['sha256'], (measured.name, name)
                matching[name] = digest
        for arm in ('without', 'with'):
            for number in range(1, 11):
                source = Path(designation['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
                saved = measured/'runs'/cid/arm/f'{number:02d}'/'reply.md'
                outcome = source/'outcome/outcome.txt'
                if saved.is_file():
                    public = saved.read_text()
                    if saved.with_name('outcome.txt').exists():
                        outcome = saved.with_name('outcome.txt')
                elif outcome.is_file():
                    public = json.loads((source/'evidence.json').read_text())['last_message']
                else:
                    continue
                message = root/'reply.md'
                message.write_text(public)
                outputs = []
                for checker in (previous/'post-check.py', case/'post-check.py'):
                    result = subprocess.run([sys.executable, str(checker)], cwd=project,
                        env=dict(os.environ, EVAL_LAST_MESSAGE=str(message)),
                        text=True, capture_output=True, timeout=30)
                    assert result.returncode in (0, 1) and not result.stderr, result.stderr
                    outputs.append({'status': 'reached' if result.returncode == 0 else 'missed',
                                    'output': result.stdout})
                records.append({'batch': measured.name, 'arm': arm, 'run': number,
                    'reply_sha256': hashlib.sha256(message.read_bytes()).hexdigest(),
                    'raw_outcome_sha256': hashlib.sha256(outcome.read_bytes()).hexdigest(),
                    'raw_outcome': outcome.read_text(), 'previous_status': outputs[0]['status'],
                    'corrected_status': outputs[1]['status'],
                    'changed_from_previous_checker': outputs[0]['status'] != outputs[1]['status'],
                    'previous_checker_output': outputs[0]['output'],
                    'checker_output': outputs[1]['output'],
                    'matching_fixture_and_prompt_hashes': matching})
summary = {name: {arm: {
    'runs': sum(r['batch'] == name and r['arm'] == arm for r in records),
    'reached': sum(r['batch'] == name and r['arm'] == arm and r['corrected_status'] == 'reached' for r in records)
    } for arm in ('without', 'with')} for name in ('smoke-053', 'validation-002')}
(batch/'present-null-tense-recheck.json').write_text(json.dumps({
    'kind': 'Offline saved-public-reply replay and independent fixture probe',
    'model_calls': 0, 'complete': len(records) == 40, 'summary': summary,
    'probe_records': probe_records, 'runs': records}, indent=2)+'\n')
print(json.dumps(summary, indent=2))
print('Changed replies:', [(r['batch'], r['arm'], r['run']) for r in records
                          if r['changed_from_previous_checker']])
