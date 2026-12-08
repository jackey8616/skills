"""Native files target: sorted new leaf paths, including ignored files and links."""
import os
import stat
from pathlib import Path


def snapshot(root):
    root = Path(root).absolute()
    paths, count = set(), 0

    def walk(directory, depth):
        nonlocal count
        before = directory.lstat()
        if depth > 32 or not stat.S_ISDIR(before.st_mode) or directory.resolve() != directory:
            raise ValueError('File evidence directory was replaced, linked, or exceeds depth 32')
        with os.scandir(directory) as listing:
            entries = list(listing)
        after = directory.lstat()
        if (before.st_dev, before.st_ino) != (after.st_dev, after.st_ino):
            raise ValueError('File evidence directory changed while being listed')
        count += len(entries)
        if count > 200000:
            raise ValueError('File evidence exceeds 200000 directory entries')
        for entry in entries:
            path = directory / entry.name
            if entry.is_dir(follow_symlinks=False):
                walk(path, depth + 1)
            else:
                paths.add(path.relative_to(root).as_posix())

    walk(root, 0)
    if any(p.split('/')[0].lower() == '.eval-artifacts' for p in paths) or (root / '.eval-artifacts').exists():
        raise ValueError('Reserved native artifact-publishing path exists in the run directory')
    identity = root.stat()
    return {'paths': sorted(paths, key=lambda p: p.encode('utf-16-be', 'surrogatepass')),
            'device': identity.st_dev, 'inode': identity.st_ino}


def created(before, after):
    if (before['device'], before['inode']) != (after['device'], after['inode']):
        raise ValueError('File evidence run directory was replaced')
    # Native JavaScript sort uses UTF-16 code units, not Unicode code points.
    return '\n'.join(sorted(set(after['paths']) - set(before['paths']),
                            key=lambda p: p.encode('utf-16-be', 'surrogatepass')))
