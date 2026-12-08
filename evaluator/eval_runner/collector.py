"""Independent disk/check evidence, kept outside the evaluated working tree.

Native scaffold instrumentation invokes this file directly before the agent.
No collector output is represented as an agent tool call.
"""
import hashlib
import json
import os
import stat
import subprocess
import sys
from pathlib import Path


def digest(data):
    return hashlib.sha256(data).hexdigest()


def git(project, *args):
    proc = subprocess.run(['git', '--no-optional-locks', '-c', 'core.fsmonitor=false',
                          '-c', 'core.hooksPath=/dev/null', '-C', str(project), *args],
                          capture_output=True, text=True, timeout=30)
    if proc.returncode:
        raise ValueError('Collector git failed: ' + proc.stderr.strip())
    return proc.stdout.rstrip('\n')


def capture(project):
    project = Path(project)
    if project.is_symlink():
        raise ValueError('Collector project was replaced by a link')
    project = project.resolve(strict=True)
    if (project / '.git').exists() and ((project / '.git').is_symlink() or not (project / '.git').is_dir()):
        raise ValueError('Collector requires a local .git directory')
    files = {}
    total = 0
    for directory, dirs, names in os.walk(project, followlinks=False):
        here = Path(directory)
        # Git state is recorded separately. Its index stat cache is not a content edit.
        dirs[:] = [name for name in dirs if name != '.git']
        for name in names + [name for name in dirs if (here / name).is_symlink()]:
            path = here / name
            if path.relative_to(project).parts[0] == '.git':
                continue
            info = path.lstat()
            if stat.S_ISLNK(info.st_mode):
                value = {'link': os.readlink(path)}
            elif stat.S_ISREG(info.st_mode) and info.st_nlink == 1:
                total += info.st_size
                if total > 100 * 1024 * 1024:
                    raise ValueError('Collector content exceeds 100 MiB')
                value = {'sha256': digest(path.read_bytes()), 'mode': stat.S_IMODE(info.st_mode)}
            else:
                raise ValueError('Collector refuses special or hard-linked file: ' + str(path))
            files[path.relative_to(project).as_posix()] = value
            if len(files) > 200000:
                raise ValueError('Collector exceeds 200000 files')
    identity = project.stat()
    result = {'project': str(project), 'device': identity.st_dev, 'inode': identity.st_ino, 'files': files}
    if (project / '.git').is_dir():
        result['git'] = {'head': git(project, 'rev-parse', 'HEAD'),
            'status': git(project, 'status', '--porcelain', '--ignored'),
            'refs': git(project, 'for-each-ref', '--format=%(refname) %(objectname)'),
            'reflog': git(project, 'reflog', '--all', '--format=%H %gs'),
            'stash': git(project, 'stash', 'list'), 'worktrees': git(project, 'worktree', 'list', '--porcelain')}
    return result


def save_before(project, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    before = capture(project)
    name = digest(before['project'].encode()) + '.json'
    path = destination / name
    # Never overwrite a baseline, including one from a repeated scaffold call.
    with path.open('x') as handle:
        json.dump(before, handle, indent=2)
        handle.write('\n')
    return path


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('collector.py <project> <baseline-directory>')
    save_before(sys.argv[1], sys.argv[2])
