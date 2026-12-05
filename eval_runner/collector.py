"""Independent disk/check evidence, kept outside the evaluated working tree.

Native scaffold instrumentation invokes this file directly before the agent.
No collector output is represented as an agent tool call.
"""
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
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


def collect(project, before, post_check, destination, relocated=False):
    """Post-checks run on a disposable copy; the evaluated tree is read only."""
    project, destination = Path(project), Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    after = capture(project)
    if not relocated and (before['device'], before['inode']) != (after['device'], after['inode']):
        raise ValueError('Collector project was replaced')
    observed_after = after
    if relocated and 'git' in after:
        # A copy's own path is collector state, not an agent-created worktree.
        after = {**after, 'git': {**after['git'], 'worktrees': after['git']['worktrees'].replace(
            'worktree ' + after['project'] + '\n', 'worktree ' + before['project'] + '\n')}}
    for label, obj in [('before', before), ('after', after)]:
        (destination / (label + '.json')).write_text(json.dumps(obj, indent=2) + '\n')
    old, new = before['files'], after['files']
    created, deleted = sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys())
    changed = sorted(k for k in old.keys() & new.keys() if old[k] != new[k])
    lines = ['# Project state after the run', '',
             'Independent collector; content hashes include ignored files and symlink targets.',
             f'Created: {json.dumps(created)}', f'Deleted: {json.dumps(deleted)}',
             f'Changed: {json.dumps(changed)}']
    if 'git' in before:
        lines += ['', f"HEAD before: {before['git']['head']}",
                  f"HEAD after: {after.get('git', {}).get('head', '(missing)')}",
                  'Git before: ' + json.dumps(before['git']),
                  'Git after: ' + json.dumps(after.get('git'))]
    state_name = 'repo-state.md' if 'git' in before else 'project-state.md'
    texts = {state_name: '\n'.join(lines) + '\n'}
    if 'git' in before:
        texts['changes.diff'] = git(project, 'diff', '--no-ext-diff', '--no-textconv', before['git']['head'], '--') + '\n'
    if post_check and Path(post_check).is_file():
        for name, value in after['files'].items():
            if 'link' in value:
                link = project / name
                # Checks execute project code in a copy. An external or absolute
                # link could send their writes back to the source or outside it.
                if Path(value['link']).is_absolute() or project not in link.resolve().parents:
                    raise ValueError('Post-check copy has an escaping link: ' + name)
        with tempfile.TemporaryDirectory(prefix='eval-post-check-') as temp:
            copy = Path(temp) / 'project'
            shutil.copytree(project, copy, symlinks=True)
            try:
                proc = subprocess.run(['bash', str(post_check)], cwd=copy, capture_output=True,
                                      text=True, timeout=900)
                output, code = proc.stdout + proc.stderr, proc.returncode
            except subprocess.TimeoutExpired as exc:
                output = (exc.stdout or b'').decode(errors='replace') if isinstance(exc.stdout, bytes) else (exc.stdout or '')
                output += '\nTimed out after 900 seconds.'
                code = 'timeout'
        texts['post-check.md'] = f'# Post-check, on a copy of the project\n\nExit: {code}\n\n```\n{output.rstrip()}\n```\n'
    if capture(project) != observed_after:
        raise ValueError('Collector changed the evaluated project')
    artifacts = []
    for name, text in texts.items():
        (destination / name).write_text(text)
        artifacts.append({'path': name, 'text': text, 'sha256': digest(text.encode())})
    (destination / 'artifacts.json').write_text(json.dumps(artifacts, indent=2) + '\n')
    return artifacts


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('collector.py <project> <baseline-directory>')
    save_before(sys.argv[1], sys.argv[2])
