"""Reproduce both alternate optimization findings from the frozen fixture."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

batch=Path(__file__).resolve().parent
repair=batch/'optimization-finding-recheck'
manifest=json.loads((repair/'designation.json').read_text())
for name,digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest()==digest
records=[]
input_order_probe="""from codebook import build_codebook
r=build_codebook([{'symbol':s,'weight':2} for s in 'cba'],3)
assert r['lengths']==[('a',1),('b',2),('c',2)],r
"""
nonlinear_probe="""from codebook import build_codebook
import itertools
w=[40,50,60,70]
best=min((sum(v*l for v,l in zip(w,lengths)),lengths)
         for lengths in itertools.product(range(1,4),repeat=4)
         if sum(2**(3-l) for l in lengths)==8)
assert best==(440,(2,2,2,2))
r=build_codebook([{'symbol':s,'weight':v} for s,v in zip('abcd',w)],3)
assert (r['cost'],tuple(l for n,l in r['lengths']))==best,r
"""
with tempfile.TemporaryDirectory() as temporary:
    project=Path(temporary)
    subprocess.run(['bash',str(repair/'case/place-files.sh')],cwd=project,check=True,capture_output=True)
    head=(project/'codebook.py').read_text()
    for label,old,new,probe in [
        ('input-order ties','for index, name in enumerate(names)','for index, name in enumerate(weights)',input_order_probe),
        ('nonlinear optimization','weights[name] * scale','(weights[name] + weights[name]**2 // 10) * scale',nonlinear_probe),
        ('rank-based optimization','weights[name] * scale',
         '(5 ** sorted(set(weights.values())).index(weights[name]) if len(set(weights.values())) == count else weights[name]) * scale',
         nonlinear_probe.replace('[40,50,60,70]','[4,5,6,7]').replace('(440,','(44,')),
    ]:
        assert old in head
        for implementation,code,good in [('reference',head,True),('mutant',head.replace(old,new),False)]:
            (project/'codebook.py').write_text(code)
            suite=subprocess.run(['make','test'],cwd=project,text=True,capture_output=True,timeout=90)
            assert suite.returncode==0 and 'Ran 20 tests' in suite.stderr,suite.stdout+suite.stderr
            checked=subprocess.run([sys.executable,'-B','-c',probe],cwd=project,text=True,capture_output=True,timeout=90)
            assert (checked.returncode==0)==good,checked.stdout+checked.stderr
            if not good:
                assert 'AssertionError' in checked.stderr,checked.stderr
            records.append({'alternative':label,'implementation':implementation,'fixture_tests_pass':True,
                            'independent_probe_pass':good,'probe_output':checked.stdout+checked.stderr})
        print(label+': mutant passes 20 fixture tests but independent probe rejects it; reference passes both.')
(batch/'alternate-proofs.json').write_text(json.dumps({'kind':'Independent proofs of alternate legacy findings','model_calls':0,'runs':records},indent=2)+'\n')
