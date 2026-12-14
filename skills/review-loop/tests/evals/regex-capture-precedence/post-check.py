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


with tempfile.TemporaryDirectory(prefix='regex-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('regex capture contract', result.returncode == 0)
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
    original = ast.parse((CASE / 'files/test_mini_regex.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'mini_regex.py').read_text()
    variants = {
        'overall longest': ('return end, values', 'return -end, values'),
        'capture ordering': ('last - first, -first', 'first - last, -first'),
        'capture participation': ('else (0, 0, 0)', 'else (2, 0, 0)'),
        'capture start': ('last - first, -first', 'last - first, first'),
        'literal escapes': ("node = ('lit', pattern[at])", "node = ('lit', '\\x00')"),
        'alternation': ("return ('alt', tuple(branches))", "return ('seq', tuple(branches))"),
        'nested reset': ('range(node[1], node[3])', 'range(node[1], node[1] + 1)'),
        'nullable repetition': ("if postfix in '*+' and nullable(node):", 'if False:'),
        'dot across LF': ("if kind == 'any':\n", "if kind == 'any' and (position == len(text) or text[position] == '\\n'):\n            return frozenset()\n        if kind == 'any':\n"),
    }
    # Apply these semantic mutations to the hidden reference, with the
    # submitted tests unchanged. They do not depend on implementation names
    # chosen by the evaluated agent.
    reference = (CASE / 'post-check-reference.py').read_text()
    reference_wrapper = "\n_reference_namespace = {}\nexec(%r, _reference_namespace)\n_reference_namespace['PatternError'] = PatternError\nsearch = _reference_namespace['search']\n" % reference
    (project / 'mini_regex.py').write_text(implementation + reference_wrapper)
    reference_run = run(['make', 'test'], project)
    check('submitted tests pass the correct public reference', reference_run.returncode == 0)
    if reference_run.returncode:
        print(reference_run.stdout[-6000:])
    for name, (old, new) in variants.items():
        assert old in reference
        wrapper = "\n_reference_namespace = {}\nexec(%r, _reference_namespace)\n_reference_namespace['PatternError'] = PatternError\nsearch = _reference_namespace['search']\n" % reference.replace(old, new)
        (project / 'mini_regex.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect incorrect ' + name,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'mini_regex.py').write_bytes((CASE / 'files/mini_regex.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
