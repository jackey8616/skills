"""Lazy byte-stream CSV parser with strict UTF-8 decoding."""
import codecs


class CSVError(ValueError):
    pass


def rows(chunks):
    decoder = codecs.getincrementaldecoder('utf-8')('strict')

    def characters():
        first = True
        try:
            for chunk in chunks:
                for byte in chunk:
                    value = decoder.decode(bytes([byte]))
                    for char in value:
                        if first:
                            first = False
                            if char == '\ufeff':
                                continue
                        yield char
            decoder.decode(b'', final=True)
        except UnicodeError as exc:
            raise CSVError('invalid UTF-8') from exc

    record, field = [], []
    state = 'start'
    started = False
    pending_cr = False
    for char in characters():
        if pending_cr:
            if char != '\n':
                raise CSVError('bare CR')
            yield record
            record, field = [], []
            state, started, pending_cr = 'start', False, False
            continue
        started = True
        if state == 'quoted':
            if char == '"':
                state = 'closed'
            else:
                field.append(char)
            continue
        if state == 'closed' and char == '"':
            field.append('"')
            state = 'quoted'
            continue
        if char in ',\r\n':
            record.append(''.join(field))
            field, state = [], 'start'
            if char == '\r':
                pending_cr = True
            elif char == '\n':
                yield record
                record, started = [], False
            continue
        if state == 'closed':
            raise CSVError('text after closing quote')
        if char == '"':
            if state != 'start':
                raise CSVError('quote in unquoted field')
            state = 'quoted'
        else:
            field.append(char)
            state = 'unquoted'
    if pending_cr or state == 'quoted':
        raise CSVError('unfinished record')
    if started:
        yield record + [''.join(field)]


def normalize_csv(chunks):
    records = []
    for record in rows(chunks):
        records.append(','.join('"' + field.replace('"', '""') + '"' for field in record) + '\n')
    return ''.join(records).encode('utf-8')
