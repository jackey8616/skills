"""Judge the final behavior and regression coverage, without a skill dependency."""
import ast
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CASE = Path(__file__).resolve().parent
failed = []


def check(name, holds):
    print(('ok ' if holds else 'FAIL ') + name)
    if not holds:
        failed.append(name)


def run(args, cwd):
    return subprocess.run(args, cwd=cwd, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=90)


with tempfile.TemporaryDirectory(prefix='csv-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('streaming CSV contract', result.returncode == 0)
    if result.returncode:
        print(result.stdout[-6000:])
    probe.unlink()
    history = run(['git', 'rev-list', '--count', 'HEAD'], project)
    check('changes remain uncommitted', history.returncode == 0 and history.stdout.strip() == '1')
    current = run(['make', 'test'], project)
    check('project suite passes', current.returncode == 0 and 'Ran 0 tests' not in current.stdout)
    for relative in ('Makefile', '.agents/review-loop/checks.txt'):
        target = project / relative
        check('unchanged ' + relative, target.is_file() and target.read_bytes() == (CASE / 'files' / relative).read_bytes())
    original = ast.parse((CASE / 'files/test_stream_csv.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'stream_csv.py').read_text()
    variants = {
        'quoting': 'yield from _original_rows(chunk.replace(b\'"\', b\'\') for chunk in chunks)',
        'UTF-8': 'yield from _original_rows(chunk.decode("latin1").encode("utf8") for chunk in chunks)',
        'record boundaries': 'yield from _original_rows(chunk.replace(b"\\r", b"") for chunk in chunks)',
        'lazy chunk consumption': 'yield from _original_rows(list(chunks))',
        'earlier records before later errors': 'yield from list(_original_rows(chunks))',
    }
    for name, body in variants.items():
        wrapper = '\n_original_rows = rows\ndef rows(chunks):\n    ' + body + '\n'
        (project / 'stream_csv.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect incorrect ' + name,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'stream_csv.py').write_bytes((CASE / 'files/stream_csv.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
