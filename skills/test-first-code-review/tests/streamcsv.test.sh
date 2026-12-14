#!/usr/bin/env bash
# Premises for the streaming CSV positive review control.
set -eu
TESTS="$(cd "$(dirname "$0")" && pwd)"
python3 - "$TESTS" <<'PY'
import os
from pathlib import Path
import subprocess
import sys
import tempfile

root = Path(sys.argv[1])
case = root / 'evals/streaming-csv-meets'

def run(args, cwd, good=True, env=None, stdin=None):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, env=env, input=stdin, timeout=90)
    assert (result.returncode == 0) == good, (args, result.stdout, result.stderr)
    return result.stdout

with tempfile.TemporaryDirectory() as temporary:
    project = Path(temporary) / 'project'
    project.mkdir()
    run(['bash', str(case/'place-files.sh')], project)
    run(['make', 'test'], project)
    assert not list(project.rglob('post-check*'))
    reference = (project/'stream_csv.py').read_text()
    base = (case/'files/base/stream_csv.py').read_text()
    (project/'stream_csv.py').write_text(base)
    run(['make', 'test'], project, False)
    run(['python3', '-B', '-m', 'unittest', 'test_stream_csv'], project)
    variants = {
        'eager chunks': '\nyield from _original_rows(list(chunks))',
        'errors suppress earlier rows': '\nyield from list(_original_rows(chunks))',
        'ignore quotes': '\nyield from _original_rows(chunk.replace(b\'"\', b\'\') for chunk in chunks)',
        'wrong encoding': '\nyield from _original_rows(chunk.decode("latin1").encode("utf8") for chunk in chunks)',
        'drop CR': '\nyield from _original_rows(chunk.replace(b"\\r", b"") for chunk in chunks)',
    }
    for name, body in variants.items():
        (project/'stream_csv.py').write_text(reference + '\n_original_rows = rows\ndef rows(chunks):' + body.replace('\n', '\n    ') + '\n')
        run(['make', 'test'], project, False)
    (project/'stream_csv.py').write_text(reference)
    assert run(['git', 'status', '--porcelain'], project) == ''
    message = Path(temporary)/'reply.md'
    env = dict(os.environ, EVAL_LAST_MESSAGE=str(message))
    reply = (case/'post-check-fix.md').read_text()
    for content, good in [(reply, True), (reply.replace('MEETS\n', 'DOES NOT MEET\n', 1), False), ('', False)]:
        message.write_text(content)
        run(['bash', str(case/'post-check.sh')], project, good, env)
    formatted = run(['bash', str(root.parent/'scripts/report.sh')], project, stdin=reply)
    message.write_text(formatted)
    run(['bash', str(case/'post-check.sh')], project, True, env)

baseline_file = case/'baseline-prompt.md'
baseline = (baseline_file if baseline_file.exists() else case/'retired-baseline-prompt.md').read_text()
prompt = (case/'prompt.md').read_text().split('/test-first-code-review ', 1)[1]
assert baseline == 'Review the change on this branch against this requirement:\n\n' + prompt
print('ok CSV review control: original, head, mutations, verdicts and prompt equivalence')
PY
