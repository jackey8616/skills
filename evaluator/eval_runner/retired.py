"""The cases the complete rate has retired: cases with an outcome check that
it no longer runs.

A skill's tests/evals/complete-rate-retired.txt lists them, one a line,
`<case>: <why>`, the why saying what retired it, such as the benchmark run
in which it reached its outcome in every run without the skill. Blank lines
and lines starting with # are skipped. A retired case keeps its files as
they were measured, its post-check.sh and baseline-prompt.md among them, so
the benchmark runs that measured it stay attributable to that content; it
stays a follow rate case. core.py, bench/bench.py and check-evals.py read
the list here. It imports nothing outside the standard library, so
bench/bench.py can read it before it checks for PyYAML.
"""
from pathlib import Path

FILE = 'complete-rate-retired.txt'


def read(evals):
    """({case: why}, [problem]) from <evals>/complete-rate-retired.txt, or
    ({}, []) when there is none. A problem is a line that isn't
    `<case>: <why>` with both parts, or a case listed twice."""
    path = Path(evals) / FILE
    if not path.is_file():
        return {}, []
    found, problems = {}, []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip() or line.lstrip().startswith('#'):
            continue
        case, sep, why = line.partition(':')
        case, why = case.strip(), why.strip()
        if not sep or not case or not why or any(c.isspace() for c in case):
            problems.append(f'line {number} is not `<case>: <why>`')
        elif case in found:
            problems.append(f'{case} is listed twice')
        else:
            found[case] = why
    return found, problems
