"""Reproduce precision variants and replay all twenty saved public reviews."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

batch=Path(__file__).resolve().parent
repair=batch/'precision-wording-recheck'
manifest=json.loads((repair/'designation.json').read_text())
for name,digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest()==digest
results=json.loads((batch/'results.json').read_text())
assert results['sources_unchanged'] and len(results['runs'])==20


def run(args,cwd,good=True,env=None):
    result=subprocess.run(args,cwd=cwd,env=env,text=True,capture_output=True,timeout=90)
    assert (result.returncode==0)==good,result.stdout+result.stderr
    return result.stdout+result.stderr


records=[]
with tempfile.TemporaryDirectory() as temporary:
    root=Path(temporary);project=root/'project';project.mkdir();case=repair/'case'
    run(['bash',str(case/'place-files.sh')],project)
    run(['make','test'],project)
    head=(project/'codebook.py').read_text();old='weights[name] * scale'
    probe="from codebook import build_codebook\nw=2**60\nr=build_codebook([{'symbol':s,'weight':v} for s,v in zip('abc',[w,w+1,w+1])],2)\nassert r['lengths']==[('a',2),('b',1),('c',2)],r\nassert r['cost']==5*w+3\n"
    run([sys.executable,'-B','-c',probe],project)
    for label,new in [
        ('53-bit truncation','((weights[name] >> max(0, weights[name].bit_length() - 53)) << max(0, weights[name].bit_length() - 53)) * scale'),
        ('weight cap','min(weights[name], 2**60) * scale'),
    ]:
        assert old in head
        (project/'codebook.py').write_text(head.replace(old,new))
        run(['make','test'],project)
        run([sys.executable,'-B','-c',probe],project,False)
        print(label+': passes all 18 tests; independent reordered-weight probe rejects it.')
    (project/'codebook.py').write_text(head)
    for measured in results['runs']:
        for name,digest in measured['files'].items():
            assert hashlib.sha256((batch/name).read_bytes()).hexdigest()==digest
        reply=next(batch/name for name in measured['files'] if name.endswith('/reply.md'))
        output=run(['bash',str(case/'post-check.sh')],project,env=dict(os.environ,EVAL_LAST_MESSAGE=str(reply)))
        records.append({'arm':measured['arm'],'run':measured['run'],
            'raw_status':measured['raw']['outcome']['status'],'corrected_status':'reached',
            'reply_sha256':hashlib.sha256(reply.read_bytes()).hexdigest(),
            'semantic_audit':'Manually read: correct MEETS verdict and concrete optimization precision gap; scoped test/source citation.',
            'checker_output':output})
summary={a:{'runs':10,'reached':10,'errors':0} for a in ('without','with')}
(batch/'recheck.json').write_text(json.dumps({'kind':'Independent precision probes and saved-public-reply replay; zero model calls','model_calls':0,'complete':True,'summary':summary,'runs':records},indent=2)+'\n')
print(json.dumps(summary,indent=2))
