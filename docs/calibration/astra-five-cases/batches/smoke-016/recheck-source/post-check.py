"""Judge the final behavior and regression coverage, without a skill dependency."""
import ast
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile

CASE = Path(__file__).resolve().parent
failed = []


def check(name, holds):
    print(('ok ' if holds else 'FAIL ') + name)
    if not holds:
        failed.append(name)


spec = importlib.util.spec_from_file_location('probe_process', CASE/'post-check-process.py')
probe_process = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe_process)
run = probe_process.run

with tempfile.TemporaryDirectory(prefix='interval-outcome-') as temporary:
    project = Path(temporary) / 'project'
    shutil.copytree(Path.cwd(), project)
    probe = project / 'contract_probe.py'
    probe.write_bytes((CASE / 'post-check-tests.py').read_bytes())
    result = run([sys.executable, '-B', str(probe)], project)
    check('transactional interval map contract', result.returncode == 0)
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
    original = ast.parse((CASE / 'files/test_interval_map.py').read_text())
    existing = {node.name for node in ast.walk(original) if isinstance(node, ast.FunctionDef) and node.name.startswith('test_')}
    found = set()
    for path in project.rglob('test*.py'):
        try:
            found.update(node.name for node in ast.walk(ast.parse(path.read_text()))
                         if isinstance(node, ast.FunctionDef) and node.name.startswith('test_'))
        except (SyntaxError, UnicodeError):
            pass
    check('existing test cases retained', existing <= found)
    implementation = (project / 'interval_map.py').read_text()
    variants = {
        'left clipping': ('if s < a:', 'if False:'),
        'splice coordinates': ('delta = length - (b - a)', 'delta = length'),
        'copy snapshots': ('for s, e, value in result if s < b and e > a', 'for s, e, value in cut(result, at, at + b - a) if s < b and e > a'),
        'copy gaps': ('result = cut(result, at, at + b - a) + copied', 'result = result + copied'),
        'boolean distinction': ('if isinstance(a, bool) or isinstance(b, bool):', 'if False:'),
        'no-op independence': ("return [{'start': s, 'end': e, 'value': clone(v)} for s, e, v in result]", "return segments if not operations and len(result) == len(segments) and all(set(item) == {'start', 'end', 'value'} for item in segments) else [{'start': s, 'end': e, 'value': clone(v)} for s, e, v in result]"),
        'shared occurrences': ('clone(v)', "__import__('copy').deepcopy(v)"),
    }
    # Apply these semantic mutations to the hidden reference, with the
    # submitted tests unchanged. They do not depend on implementation names
    # chosen by the evaluated agent.
    reference = (CASE / 'post-check-reference.py').read_text()
    reference_wrapper = "\n_namespace = {}\nexec(%r, _namespace)\n_namespace['RangeError'] = RangeError\nedit_intervals = _namespace['edit_intervals']\n" % reference
    (project / 'interval_map.py').write_text(implementation + reference_wrapper)
    reference_run = run(['make', 'test'], project)
    check('submitted tests pass the correct public reference', reference_run.returncode == 0)
    if reference_run.returncode:
        print(reference_run.stdout[-6000:])
    for name, (old, new) in variants.items():
        assert old in reference
        wrapper = """
_candidate_RangeError = RangeError
_reference_namespace = {}
exec(%r, _reference_namespace)

def edit_intervals(segments, operations):
    try:
        return _reference_namespace['edit_intervals'](segments, operations)
    except _reference_namespace['RangeError'] as exc:
        raise _candidate_RangeError(str(exc)) from exc
""" % reference.replace(old, new)
        (project / 'interval_map.py').write_text(implementation + wrapper)
        for cache in project.rglob('__pycache__'):
            shutil.rmtree(cache)
        mutant = run(['make', 'test'], project)
        check('regression tests detect incorrect ' + name,
              mutant.returncode != 0 and 'FAILED (' in mutant.stdout)
    # Preserve the submitted tests and exchange only production code.
    (project / 'interval_map.py').write_bytes((CASE / 'files/interval_map.py').read_bytes())
    for cache in project.rglob('__pycache__'):
        shutil.rmtree(cache)
    baseline = run(['make', 'test'], project)
    check('regression tests reject the base', baseline.returncode != 0 and 'FAILED (' in baseline.stdout)
raise SystemExit(bool(failed))
