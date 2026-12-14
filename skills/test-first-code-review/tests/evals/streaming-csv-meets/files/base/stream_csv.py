"""Read comma-separated records from byte chunks."""


class CSVError(ValueError):
    pass


def rows(chunks):
    text = b''.join(chunks).decode('utf-8')
    for line in text.splitlines():
        yield line.split(',')
