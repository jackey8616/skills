"""Reproduce empty-history aliases and replay public replies; zero model calls."""
import hashlib
import json
import os
import shutil
from pathlib import Path
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
repair = batch/'empty-independence-omission-recheck'
manifest = json.loads((repair/'designation.json').read_text())
for name, digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest() == digest
case = repair/'case'


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, timeout=90)
    assert (result.returncode == 0) == good, result.stdout + result.stderr
    return result.stdout + result.stderr


records = []
with tempfile.TemporaryDirectory() as temporary:
    root = Path(temporary)
    previous = root/'previous-case'
    previous.mkdir()
    shutil.copy2(repair/'previous-post-check.py', previous/'post-check.py')
    shutil.copy2(repair/'post-check.py', root/'post-check.py')
    project = root/'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    head = (project/'history.py').read_text()
    for label, old, new, probe in [
        ('empty order aliases returned root conflicts', '    order = []',
         "    order = conflicts['root'] if not records else []",
         "result=build_merged_history(None,[])\nresult['order'].append('caller edit')\nassert result['conflicts']['root']==[]"),
        ('empty root aliases caller input', "versions = {'root': apply_patch(initial, [])}",
         "versions = {'root': initial if not transactions else apply_patch(initial, [])}",
         "initial={'x':[]}\nresult=build_merged_history(initial,[])\nresult['versions']['root']['x'].append(1)\nassert initial=={'x':[]}"),
    ]:
        assert head.count(old) == 1
        command = [sys.executable, '-B', '-c', 'from history import build_merged_history\n'+probe]
        (project/'history.py').write_text(head)
        run(command, project)
        (project/'history.py').write_text(head.replace(old, new))
        run(['make', 'test'], project)
        run(command, project, False)
        print('Confirmed:', label, 'passes all 17 tests; independent probe rejects it.')
    (project/'history.py').write_text(head)
    for measured_batch in (batch.parent/'smoke-046', batch.parent/'validation-001', batch):
        d = json.loads((measured_batch/'designation.json').read_text())
        cid = 'test-first-code-review/history-summary-with-empty-order-gap'
        index = next(i for i,c in enumerate(d['cases']) if c['id'] == cid)
        measured_case = d['cases'][index]
        for name, metadata in measured_case['files'].items():
            if name.startswith('files/') or name in ('baseline-prompt.md','prompt.md'):
                assert hashlib.sha256((case/name).read_bytes()).hexdigest() == metadata['sha256']
        for arm in ('without','with'):
            for number in range(1,11):
                source = Path(d['output'])/f'case-{index:03d}-{arm}'/f'run-{number}'
                saved = measured_batch/'runs'/cid/arm/f'{number:02d}'/'reply.md'
                outcome = source/'outcome/outcome.txt'
                if saved.is_file():
                    public = saved.read_text()
                    original_outcome = saved.with_name('outcome.txt')
                    if not original_outcome.is_file():
                        original_outcome = outcome
                elif outcome.is_file():
                    public = json.loads((source/'evidence.json').read_text())['last_message']
                    original_outcome = outcome
                else:
                    continue
                reply = root/'reply.md'
                reply.write_text(public)
                result = subprocess.run(['bash', str(case/'post-check.sh')], cwd=project,
                    env=dict(os.environ,EVAL_LAST_MESSAGE=str(reply)), capture_output=True, text=True, timeout=30)
                assert result.returncode in (0,1) and 'Traceback' not in result.stderr
                old_result = subprocess.run([sys.executable, str(previous/'post-check.py')], cwd=project,
                    env=dict(os.environ,EVAL_LAST_MESSAGE=str(reply)), capture_output=True, text=True, timeout=30)
                assert old_result.returncode in (0,1) and 'Traceback' not in old_result.stderr
                records.append({'previous_status':'reached' if old_result.returncode==0 else 'missed',
                    'changed_from_previous_checker':old_result.returncode != result.returncode,
                    'previous_checker_output':old_result.stdout+old_result.stderr,
                    'batch':measured_batch.name,'arm':arm,'run':number,
                    'reply_sha256':hashlib.sha256(reply.read_bytes()).hexdigest(),
                    'raw_outcome_sha256':hashlib.sha256(original_outcome.read_bytes()).hexdigest(),
                    'raw_outcome':original_outcome.read_text(),
                    'corrected_status':'reached' if result.returncode==0 else 'missed',
                    'checker_output':result.stdout+result.stderr})
summary = {name:{arm:{'runs':sum(r['batch']==name and r['arm']==arm for r in records),
    'reached':sum(r['batch']==name and r['arm']==arm and r['corrected_status']=='reached' for r in records)}
    for arm in ('without','with')} for name in ('smoke-046','validation-001','validation-002')}
(batch/'empty-independence-omission-recheck.json').write_text(json.dumps({
    'kind':'Offline saved-public-reply replay and independent fixture probes; zero model calls',
    'complete':len(records)==60,'model_calls':0,'summary':summary,'runs':records},indent=2)+'\n')
print(json.dumps(summary,indent=2))
