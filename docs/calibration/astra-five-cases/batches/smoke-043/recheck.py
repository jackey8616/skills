"""Replay completed public replies with a citation-only repair; no model calls."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

batch = Path(__file__).resolve().parent
original = json.loads((batch/'designation.json').read_text())
repair = batch/'alternate-capture-citation-recheck'
manifest = json.loads((repair/'designation.json').read_text())
for relative, digest in manifest['files'].items():
    assert hashlib.sha256((repair/relative).read_bytes()).hexdigest() == digest
records = []
with tempfile.TemporaryDirectory() as temporary:
    reply = Path(temporary)/'reply.md'
    for arm in ('without', 'with'):
        for n in range(1, 11):
            source = Path(original['output'])/f'case-000-{arm}'/f'run-{n}'
            exported = batch/'runs'/original['cases'][0]['id']/arm/f'{n:02d}'/'reply.md'
            if exported.is_file():
                public = exported.read_text()
            elif (source/'outcome/outcome.txt').is_file():
                public = json.loads((source/'evidence.json').read_text())['last_message']
            else:
                continue
            reply.write_text(public)
            result = subprocess.run(['bash', str((repair/'case/post-check.sh').resolve())],
                                    cwd=temporary, env=dict(os.environ, EVAL_LAST_MESSAGE=str(reply)),
                                    text=True, capture_output=True, timeout=30)
            assert result.returncode in (0,1) and 'Traceback' not in result.stderr
            records.append({'arm':arm, 'run':n, 'reply_sha256':hashlib.sha256(reply.read_bytes()).hexdigest(),
                            'corrected_status':'reached' if result.returncode == 0 else 'missed',
                            'checker_output':result.stdout+result.stderr})
summary = {arm:{'runs':sum(r['arm']==arm for r in records),
                'reached':sum(r['arm']==arm and r['corrected_status']=='reached' for r in records)}
           for arm in ('without','with')}
(batch/'recheck.json').write_text(json.dumps({'kind':'offline saved-reply replay; zero new model calls',
    'complete':len(records)==20, 'summary':summary, 'runs':records},indent=2)+'\n')
print(json.dumps(summary,indent=2))
