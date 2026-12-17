"""Bounded subprocesses with durable, unmodified stdout/stderr evidence."""
import json
import os
import shutil
import signal
import subprocess
import threading
from pathlib import Path

from .pins import AST_GREP_VERSION

# Children run in their own sessions, so a terminal's Ctrl-C reaches only this
# process. With cases running on worker threads, the main thread stops every
# live child group here, and no new child starts once it has.
_live = set()
_lock = threading.Lock()
_stopping = threading.Event()


def start(argv, **kwargs):
    """Popen in a new session, tracked so stop_all() can end it."""
    with _lock:
        if _stopping.is_set():
            raise KeyboardInterrupt
        p = subprocess.Popen(argv, start_new_session=True, **kwargs)
        _live.add(p)
    return p


def resume():
    """Allow children again, once every worker that stop_all() stopped has ended."""
    _stopping.clear()


def forget(p):
    with _lock:
        _live.discard(p)


def stop_all():
    """Refuse new children and SIGTERM every live child's process group."""
    with _lock:
        _stopping.set()
        live = list(_live)
    for p in live:
        try:
            os.killpg(p.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass


def run(argv, cwd, output, timeout, env=None, stdin=None):
    output.mkdir(parents=True, exist_ok=True)
    (output / 'command.json').write_text(json.dumps(argv, indent=2) + '\n')
    with (output / 'stdout').open('w') as stdout, (output / 'stderr').open('w') as stderr:
        p = start(argv, cwd=cwd, env=env, stdin=subprocess.PIPE,
                  stdout=stdout, stderr=stderr, text=True)
        timed_out = False
        try:
            p.communicate(stdin, timeout=timeout)
        except (subprocess.TimeoutExpired, KeyboardInterrupt) as exc:
            timed_out = isinstance(exc, subprocess.TimeoutExpired)
            os.killpg(p.pid, signal.SIGTERM)
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGKILL)
                p.wait()
            if isinstance(exc, KeyboardInterrupt):
                raise
        finally:
            forget(p)
    result = {'argv': argv, 'returncode': p.returncode, 'timeout': timed_out,
              'stdout': str(output / 'stdout'), 'stderr': str(output / 'stderr')}
    (output / 'process.json').write_text(json.dumps(result, indent=2) + '\n')
    return result


def version(program):
    try:
        p = subprocess.run([program, '--version'], capture_output=True, text=True, timeout=10)
        return p.stdout.strip() if p.returncode == 0 else 'unavailable'
    except (OSError, subprocess.TimeoutExpired):
        return 'unavailable'


def machine_refusals(repo):
    """Every reason a billed run can't start here, whatever its vendor:
    ast-grep at another version, or $TMPDIR in the wrong place."""
    found = []
    if not shutil.which('ast-grep'):
        found.append(f"ast-grep not found on PATH (setup-annotation-guard's evals need {AST_GREP_VERSION}; "
                     'README.md, under Benchmark, says how to install it)')
    elif (got := version('ast-grep')) != f'ast-grep {AST_GREP_VERSION}':
        found.append(f"ast-grep on PATH is {'not a working ast-grep' if got == 'unavailable' else got!r}, not "
                     f'{AST_GREP_VERSION} (README.md, under Benchmark, says how to install it)')
    tmp = os.environ.get('TMPDIR')
    if not tmp:
        return [*found, 'TMPDIR is not set; point it at an existing directory outside /tmp, /var/tmp and the repo']
    real = Path(tmp).resolve()
    # By the folder itself: macOS takes its name in any case.
    above = [p for p in (real, *real.parents) if p.exists()]
    bad = [p.resolve() for p in (Path('/tmp'), Path('/var/tmp'), repo)
           if p.exists() and any(p.samefile(folder) for folder in above)]
    if bad:
        found.append(f'TMPDIR={tmp} lies under {bad[0]}; point it outside /tmp, /var/tmp and the repo')
    elif not real.is_dir():
        found.append(f'TMPDIR={tmp} is not an existing directory')
    return found
