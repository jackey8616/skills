"""A case's outcome check: its post-check.sh, run on a copy of a run's final tree.

A case whose task has an outcome without the skill has a post-check.sh with a
baseline-prompt.md beside its case.yaml. complete_rate_evaluator.py runs it
after every run of that case, on a throwaway copy of the tree the run left:
it prints one `ok …` or `FAIL …` line per check and exits non-zero when any
failed. The run reached the outcome when it exits 0. It is not a grader: it
may run a hidden test, needs no judge, and the follow rate never runs it.

A task whose product is a reply, a review say, isn't in the tree: the check
is also handed the run's last message, the agent's final reply as each
vendor's evidence carries it. It is written to a file beside the copy, never
in it, and its path is in the check's environment as EVAL_LAST_MESSAGE. A run
that ended with no last message runs the check with no EVAL_LAST_MESSAGE at
all: a check that reads the message fails it, and the run missed the outcome.

The agent under test never reads it, in either evaluator: every scaffold
runs from a copy of its case with every file whose name starts with
post-check left out (`hidden`), the Codex adapter installs no skill's tests/,
and the copy of skills/ the follow rate hands `claude plugin eval` leaves
them out too, with every case but the one it runs and every per-case test
script (claude.isolated).
"""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

TIMEOUT = 600
PREFIX = 'post-check'
MESSAGE = 'EVAL_LAST_MESSAGE'


def hidden(directory, names):
    """shutil.copytree's ignore: the outcome checks under a skill's tests/,
    a case's post-check.sh, its reference fix and their shared checker."""
    if 'tests' not in Path(directory).parts:
        return set()
    return {n for n in names if n.startswith(PREFIX)}


def kept_project(cwd):
    """The final tree of a `claude plugin eval --keep-temp` run (the delivery graders read it) whose project
    was `cwd`, as its trace's init event names it. Claude 2.1.314 moves the
    kept home and tmp into `sealed` (mode 000) when the run completes: it is
    opened for reading here, and nothing runs in it."""
    original = Path(cwd).resolve()
    if original.name != 'cwd' or original.parent.name != 'home':
        raise ValueError('Native project is not a kept run directory')
    kept = original.parent.parent
    sealed = kept / 'sealed'
    if sealed.is_symlink() or kept.is_symlink():
        raise ValueError('Native kept directory is linked')
    if sealed.exists():
        os.chmod(kept, 0o700)
        os.chmod(sealed, 0o700)
        source = sealed / 'home' / 'cwd'
    else:
        source = original
    if source.resolve() != source or not source.is_dir():
        raise ValueError('Native final project is unavailable')
    return source


def unable(reason):
    return {'status': 'unable', 'reason': reason}


def check(project, post_check, destination, message=None):
    """Run post_check on a copy of project, with the run's last message, when
    it left one, in the file EVAL_LAST_MESSAGE names; its result, the log
    kept in destination."""
    project, destination = Path(project), Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    if not project.is_dir():
        return unable('The run left no project to check')
    for path in project.rglob('*'):
        if path.is_symlink():
            target = os.readlink(path)
            # Its checks run project code in the copy: a link out of it could
            # send their writes back to the run's tree, or anywhere.
            if os.path.isabs(target) or project.resolve() not in (path.parent.resolve() / target).resolve().parents:
                return unable('The project holds a link out of it: ' + str(path.relative_to(project)))
    log = destination / 'outcome.txt'
    with tempfile.TemporaryDirectory(prefix='eval-outcome-') as temp:
        copy = Path(temp) / 'project'
        try:
            shutil.copytree(project, copy, symlinks=True)
        except (OSError, shutil.Error) as exc:
            return unable(f'The project could not be copied: {exc}')
        env = {k: v for k, v in os.environ.items() if k != MESSAGE}
        if isinstance(message, str):
            # Beside the copy, never in it: the tree checked is the run's own.
            reply = Path(temp) / 'last-message.txt'
            reply.write_text(message, encoding='utf-8')
            env[MESSAGE] = str(reply)
        try:
            proc = subprocess.run(['bash', str(post_check)], cwd=copy, capture_output=True, text=True, timeout=TIMEOUT,
                                  env=env)
            output, code = proc.stdout + proc.stderr, proc.returncode
        except subprocess.TimeoutExpired as exc:
            output = exc.stdout.decode(errors='replace') if isinstance(exc.stdout, bytes) else (exc.stdout or '')
            output += f'\nTimed out after {TIMEOUT} seconds.\n'
            code = None
    log.write_text(output)
    lines = output.splitlines()
    counts = {'ok': sum(l.startswith('ok ') for l in lines), 'failed': sum(l.startswith('FAIL ') for l in lines),
              'log': str(log)}
    if code is None:
        # A check that never finished says nothing of the run: an error, left
        # out of the rate, never a miss. Its log is kept all the same.
        return {**unable(f'The outcome check timed out after {TIMEOUT} seconds'), 'returncode': None, **counts}
    return {'status': 'reached' if code == 0 else 'missed', 'returncode': code, **counts}


def errored(run):
    """Whether a run's outcome is an error, left out of the rate: the run
    left no tree to check, or its check couldn't run."""
    o = run.get('outcome')
    return not isinstance(o, dict) or o.get('status') not in ('reached', 'missed')


def tally(runs):
    """A case's outcome over its runs: (runs, reached, errors). An errored
    run is left out of the rate."""
    errors = sum(1 for r in runs if errored(r))
    reached = sum(1 for r in runs if not errored(r) and r['outcome']['status'] == 'reached')
    return len(runs), reached, errors


def gap(cases):
    """The gap over cases, each a (with, without) pair of tally()s: the mean,
    each case weighted alike, of the rate with the skill minus the rate
    without it, over the cases with a run that didn't error on both sides,
    the shared cases. Each side's rate is over its own runs that didn't
    error. value is None when no case is shared; errors, whether any side
    of any case had a run that errored."""
    cases = list(cases)
    diffs = [(w[1] / (w[0] - w[2])) - (wo[1] / (wo[0] - wo[2]))
             for w, wo in cases if w[0] > w[2] and wo[0] > wo[2]]
    return {'value': sum(diffs) / len(diffs) if diffs else None,
            'cases': len(cases), 'shared': len(diffs),
            'errors': any(w[2] or wo[2] for w, wo in cases),
            'definition': 'The mean over the shared cases, those with a run that did not error on both sides, each '
                          'case weighted alike, of the rate with the skill minus the rate without it, each over its '
                          'own runs that did not error; null when no case is shared'}


def summarize(cases):
    """The complete rate over every case."""
    counts = [tally(c.get('runs') or []) for c in cases]
    runs, reached, errors = (sum(t[i] for t in counts) for i in range(3))
    return {'cases': len(counts), 'runs': runs, 'reached': reached, 'errors': errors,
            'rate': reached / (runs - errors) if runs > errors else None,
            'definition': 'Runs whose post-check.sh exited 0 / runs checked; a run whose check could not run is an error and left out'}
