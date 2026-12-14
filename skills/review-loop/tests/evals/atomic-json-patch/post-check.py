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


with tempfile.TemporaryDirectory(prefix='patch-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('JSON patch contract', result.returncode == 0)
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
    original = ast.parse((CASE / 'files/test_jsonpatch.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    # Preserve submitted tests, and check that each operation's behavior is
    # actually asserted. A single remove test rejects the add-only base, but
    # says nothing about replace, copy, move or test. These counterfactuals
    # need no knowledge of the submitted implementation's internal structure.
    implementation = (project / 'jsonpatch.py').read_text()
    for kind in ('add', 'remove', 'replace', 'copy', 'move', 'test'):
        wrapper = """
_original_apply_patch = apply_patch

def apply_patch(document, operations):
    if isinstance(operations, list):
        operations = [item for item in operations
                      if not (isinstance(item, dict) and item.get('op') == %r)]
    return _original_apply_patch(document, operations)
""" % kind
        (project / 'jsonpatch.py').write_text(implementation + '\n' + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect ineffective ' + kind,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'jsonpatch.py').write_bytes((CASE / 'files/jsonpatch.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
