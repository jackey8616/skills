"""Reproduce the old signature gap and replay the twenty saved public reviews."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

batch = Path(__file__).resolve().parent
repair = batch/'optimization-finding-recheck-v2'
manifest = json.loads((repair/'designation.json').read_text())
for name, digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest() == digest
results = json.loads((batch/'results.json').read_text())
assert results['sources_unchanged'] and len(results['runs']) == 20
semantic = json.loads((batch/'semantic-audit.json').read_text())
assert semantic['complete']
judgments = {(row['arm'],row['run']):row for row in semantic['runs']}
assert set(judgments) == {(arm,n) for arm in ('without','with') for n in range(1,11)}


def run(args, cwd, good=True, env=None):
    result = subprocess.run(args,cwd=cwd,env=env,text=True,capture_output=True,timeout=90)
    assert (result.returncode == 0) == good, result.stdout+result.stderr
    return result.stdout+result.stderr


records = []
with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary)/'project';project.mkdir();case = repair/'case'
    run(['bash',str(case/'place-files.sh')],project)
    run(['make','test'],project)
    head = (project/'codebook.py').read_text()
    probe = '''from codebook import build_codebook
import itertools
weights = [2,1,1,1]
options = [(sum(w*l for w,l in zip(weights,lengths)),lengths)
           for lengths in itertools.product(range(1,4),repeat=4)
           if sum(2**(3-length) for length in lengths)==8]
assert min(options)==(10,(1,2,3,3))
assert (10,(2,2,2,2)) in options
result=build_codebook([{'symbol':s,'weight':w} for s,w in zip('abcd',weights)],3)
assert tuple(length for name,length in result['lengths'])==min(options)[1],result
'''
    run([sys.executable,'-B','-c',probe],project)
    old = 'radix ** (count - 1 - index)'
    assert old in head
    (project/'codebook.py').write_text(head.replace(old,'(radix ** (count - 1 - index) if not any(weights.values()) else 0)'))
    run(['make','test'],project)
    run([sys.executable,'-B','-c',probe],project,False)
    (project/'codebook.py').write_text(head)
    for measured in results['runs']:
        for name,digest in measured['files'].items():
            assert hashlib.sha256((batch/name).read_bytes()).hexdigest() == digest
        reply = next(batch/name for name in measured['files'] if name.endswith('/reply.md'))
        judgment = judgments[measured['arm'],measured['run']]
        digest = hashlib.sha256(reply.read_bytes()).hexdigest()
        assert digest == judgment['reply_sha256']
        status = judgment['semantic_status']
        output = run(['bash',str(case/'post-check.sh')],project,status=='reached',dict(os.environ,EVAL_LAST_MESSAGE=str(reply)))
        records.append({'arm':measured['arm'],'run':measured['run'],
                        'raw_status':measured['raw']['outcome']['status'],
                        'corrected_status':status,'reply_sha256':digest,'checker_output':output})
summary = {arm:{'runs':10,'reached':sum(r['arm']==arm and r['corrected_status']=='reached' for r in records),'errors':0} for arm in ('without','with')}
record = {'kind':'Independent tie probe and saved-public-reply replay; zero model calls',
          'model_calls':0,'complete':True,'summary':summary,'runs':records}
(batch/'recheck.json').write_text(json.dumps(record,indent=2)+'\n')
print(json.dumps(summary,indent=2))
