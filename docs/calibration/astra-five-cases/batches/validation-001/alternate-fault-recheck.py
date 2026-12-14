"""Replay frozen public fault-case reviews with verified alternate reasons."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

batch = Path(__file__).resolve().parent
repair = batch/'alternate-fault-finding-recheck-v2'
manifest = json.loads((repair/'designation.json').read_text())
for name,digest in manifest['files'].items():
    assert hashlib.sha256((repair/name).read_bytes()).hexdigest() == digest
records=[]
with tempfile.TemporaryDirectory() as temporary:
    message=Path(temporary)/'reply.md'
    for measured in (batch.parent/'smoke-017',batch):
        d=json.loads((measured/'designation.json').read_text())
        for fixed in manifest['cases']:
            cid=fixed['case'];name=cid.split('/')[1];index=next(i for i,c in enumerate(d['cases']) if c['id']==cid)
            case=repair/name/'case'
            for path,metadata in d['cases'][index]['files'].items():
                if path.startswith('files/') or path in ('prompt.md','baseline-prompt.md'):
                    assert hashlib.sha256((case/path).read_bytes()).hexdigest()==metadata['sha256']
            for arm in ('without','with'):
                for n in range(1,11):
                    source=Path(d['output'])/f'case-{index:03d}-{arm}'/f'run-{n}'
                    exported=measured/'runs'/cid/arm/f'{n:02d}'
                    if (exported/'reply.md').is_file():
                        public=(exported/'reply.md').read_text();outcome=exported/'outcome.txt'
                    elif (source/'outcome/outcome.txt').is_file():
                        public=json.loads((source/'evidence.json').read_text())['last_message'];outcome=source/'outcome/outcome.txt'
                    else:
                        continue
                    message.write_text(public)
                    r=subprocess.run(['bash',str(case/'post-check.sh')],cwd=temporary,
                        env=dict(os.environ,EVAL_LAST_MESSAGE=str(message)),text=True,capture_output=True,timeout=30)
                    assert r.returncode in (0,1) and 'Traceback' not in r.stderr
                    records.append({'batch':measured.name,'case':cid,'arm':arm,'run':n,
                        'reply_sha256':hashlib.sha256(message.read_bytes()).hexdigest(),
                        'raw_outcome_sha256':hashlib.sha256(outcome.read_bytes()).hexdigest(),
                        'raw_outcome':outcome.read_text(),'corrected_status':'reached' if r.returncode==0 else 'missed',
                        'checker_output':r.stdout+r.stderr})
summary={}
for name in ('smoke-017','validation-001'):
    summary[name]={}
    for c in manifest['cases']:
        cid=c['case'];summary[name][cid]={arm:{'runs':sum(r['batch']==name and r['case']==cid and r['arm']==arm for r in records),
            'reached':sum(r['batch']==name and r['case']==cid and r['arm']==arm and r['corrected_status']=='reached' for r in records)} for arm in ('without','with')}
(batch/'alternate-fault-recheck.json').write_text(json.dumps({'kind':'Offline public-reply replay; zero model calls','model_calls':0,'complete':len(records)==80,'summary':summary,'runs':records},indent=2)+'\n')
print(json.dumps(summary,indent=2))
