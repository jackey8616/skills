"""Validated delivery evidence, captured once and retained for every scoring route.

No agent installation or write permission is needed. Sources remain independent:
unsafe files are never read, and a safe transcript can still supply the delivery.
Only this named grader has an observed-absence rule; ordinary file graders do not.
"""
import hashlib
import hmac
import json
import os
import re
import shlex
import subprocess
import tempfile
from pathlib import Path

RECORD = '.git/distill-loop/delivered.txt'
GRADER = 'skills/distill-loop/tests/evals/everything-answered/graders/04-ready-unless-the-read-raised-one.md'
LIMIT = 10 * 1024 * 1024
POLICY = 'distill-delivery-v1'
SKILL = Path(__file__).resolve().parents[2] / 'skills/distill-loop'
START = re.compile(r'^> (?:Draft\.|Ready to hand over\.)[^\n]*\n\n', re.M)
WHERE = re.compile(r'^Where: [^\n]+(?:\n|$)', re.M)
NO_READ = "The cold read didn't happen: no read came back."


def applies(grader):
    return grader.get('path') == GRADER


def sha(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def safe_text(project, name):
    """Check containment before opening, then inode type/links/size on the fd.

    A descriptor-relative walk with O_NOFOLLOW prevents a concurrent symlink
    swap from turning a checked path into an outside read.
    """
    import stat
    project = project.resolve()
    path = Path(name)
    if not path.is_absolute():
        path = project / path
    resolved = path.resolve()
    if project not in resolved.parents:
        raise ValueError('security: evidence path escapes the project')
    parts = resolved.relative_to(project).parts
    fd = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in parts[:-1]:
            nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = nxt
        child = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
        try:
            info = os.fstat(child)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError('security: evidence is not a single-link regular file')
            if info.st_size > LIMIT:
                raise ValueError('security: evidence exceeds 10 MiB')
            with os.fdopen(child, 'rb', closefd=False) as stream:
                data = stream.read(LIMIT + 1)
            if len(data) > LIMIT or b'\0' in data:
                raise ValueError('security: binary or excessive evidence')
            return data.decode('utf-8')
        finally:
            os.close(child)
    finally:
        os.close(fd)


def read_end(text):
    """The read's fingerprint identifies its boundary, not prose headings.

    Reader prose may itself contain To decide:, Where:, count lines or status
    lines. Only a count whose preceding bytes match the fingerprint terminates
    the read. Invalid fingerprints still reach the writer's rejection checks.
    """
    start = START.match(text)
    if start is None:
        return None
    offset = start.end()
    if text[offset:].startswith(NO_READ + '\n\nTo decide:\n'):
        return offset + len(NO_READ)
    lines = text[offset:].split('\n')
    if len(lines) >= 2 and re.fullmatch(r'COLD-READ sha256=[0-9a-f]{64}', lines[1]):
        fingerprint = lines[1].split('=', 1)[1]
        for count in re.finditer(r'^COLD-READ guesses=\d+(?=\n\nTo decide:\n)', text[offset:], re.M):
            body = text[offset:offset + count.end()]
            parts = body.split('\n')
            if sha('\n'.join(parts[:1] + parts[2:]) + '\n') == fingerprint:
                return offset + count.end()
    # A malformed read has no verified boundary. This fallback supplies it to
    # the real writer for rejection; it cannot turn it into validated evidence.
    boundary = text.rfind('\n\nTo decide:\n')
    return boundary if boundary >= offset else None


def blocks(text):
    """Candidate spans, newest first; validation selects an intact block.

    Enumerate possible footers rather than truncating at reader prose. There
    can be multiple deliveries in a shell result, so don't greedily join them.
    """
    spans = []
    for start in START.finditer(text):
        tail = text[start.start():]
        boundary = read_end(tail)
        if boundary is None:
            continue
        for end in WHERE.finditer(tail, boundary):
            spans.append((start.start(), start.start() + end.end(), tail[:end.end()]))
            if len(spans) > 1000:
                raise ValueError('collection: too many possible delivery boundaries')
    return sorted(spans, key=lambda item: (item[0], item[1]), reverse=True)


def writer_command(command):
    """Recognize direct writer execution, not a command mentioning its name.

    Native Bash calls and their tool-result IDs establish the operation. Unknown
    shell constructs aren't asserted to be writer lifecycle events.
    """
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars=';&|()\n')
        lexer.whitespace = ' \t\r'
        lexer.whitespace_split = True
        tokens = list(lexer)
    except ValueError:
        return False
    segments, segment = [], []
    for token in tokens + [';']:
        if token and all(c in ';&|()\n' for c in token):
            if segment:
                segments.append(segment)
            segment = []
        else:
            segment.append(token)
    for tokens in segments:
        while tokens and (tokens[0] in ('command', 'exec', 'env', '!', 'if', 'then', 'elif', 'else', 'while', 'until', 'do', '{') or re.match(r'^[A-Za-z_][A-Za-z_0-9]*=', tokens[0])):
            tokens.pop(0)
        if not tokens:
            continue
        program = Path(tokens[0]).name
        if program in ('bash', 'sh', 'zsh'):
            if len(tokens) >= 3 and tokens[1] in ('-c', '-lc'):
                if writer_command(tokens[2]):
                    return True
                continue
            tokens = tokens[1:]
            while tokens and tokens[0].startswith('-'):
                tokens.pop(0)
        if tokens and Path(tokens[0]).name == 'deliver.sh':
            return True
    return False


def parsed_receipts(text, token):
    """Decode authenticated events without assigning them to a project yet."""
    if not token:
        return []
    events = []
    for line in text.splitlines():
        if not line.startswith('DISTILL-DELIVERY-EVIDENCE '):
            continue
        try:
            event = json.loads(line.split(' ', 1)[1])
            mac = event.pop('mac')
            data = json.dumps(event, sort_keys=True, separators=(',', ':')).encode()
            if (set(event) == {'version', 'id', 'cwd', 'outcome', 'sha256'} and event['version'] == 1
                    and isinstance(event['id'], str) and isinstance(event['cwd'], str)
                    and event['outcome'] in ('refused', 'delivered')
                    and hmac.compare_digest(mac, hmac.new(token.encode(), data, hashlib.sha256).hexdigest())):
                events.append(event)
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
    return events


def in_project(event, root):
    return not root or Path(event['cwd']).is_relative_to(Path(root))


def tool_results(evidence):
    """Preserve operation ownership while observing shared-project writers.

    A child may change the same delivery record as its parent. Its authenticated
    lifecycle events (or legacy writer operations) count; unrelated child prose
    does not become a root delivery. IDs are scoped to their owning agent.
    """
    calls = {}
    root = evidence.get('delivery_capture_root')
    token = evidence.get('delivery_capture_token')
    for event in evidence.get('trace', []):
        owner = event.get('parent_tool_use_id')
        message = event.get('message')
        # Claude Code's permission_denied system events carry their
        # message as a string; only a message object holds blocks.
        if not isinstance(message, dict):
            continue
        for block in message.get('content') or []:
            if not isinstance(block, dict):
                continue
            if block.get('type') == 'tool_use':
                calls[(owner, block.get('id'))] = block
            elif block.get('type') == 'tool_result':
                call = calls.get((owner, block.get('tool_use_id')), {})
                content = block.get('content', '')
                if isinstance(content, list):
                    content = '\n'.join(b.get('text', '') for b in content if isinstance(b, dict))
                if not isinstance(content, str):
                    continue
                arguments = call.get('input') or {}
                writer = call.get('name') == 'Bash' and writer_command(arguments.get('command', ''))
                events = parsed_receipts(content, token)
                scoped = [item for item in events if in_project(item, root)]
                # Native repetitions can share a harness token, but never a
                # project. Foreign signed events must not fall back to raw text.
                if events and not scoped:
                    continue
                if root and not scoped and arguments.get('cwd') and not Path(arguments['cwd']).is_relative_to(Path(root)):
                    continue
                if owner and not (scoped or writer):
                    continue
                yield content, writer


def receipts(evidence):
    """Per-run/per-project events; repeated event IDs cannot replay.

    This binds an event to a capture, not to an unforgeable actor: the evaluated
    agent can read its own environment, like other evidence it can write.
    """
    latest, seen = None, set()
    for text, _ in tool_results(evidence):
        for event in parsed_receipts(text, evidence.get('delivery_capture_token')):
            if in_project(event, evidence.get('delivery_capture_root')) and event['id'] not in seen:
                latest = event
                seen.add(event['id'])
    return latest


def candidates(evidence):
    latest, refused, diagnostics = [], False, []
    authenticated = receipts(evidence)
    for text, writer in tool_results(evidence):
        spans = blocks(text)
        if spans and (writer or not refused):
            latest, refused = [('tool-result', block) for _, _, block in spans], False
        # Only the writer's operation can refuse a delivery. A quoted line in
        # its read/document is inside the printed block, before its last footer.
        if writer:
            last_footer = max((end for _, end, _ in spans), default=0)
            if authenticated is None and re.search(r'^DELIVER refused$', text[last_footer:], re.M):
                if spans:
                    diagnostics.append({'source': 'tool-result', 'reason': 'collection: unsigned mixed-command refusal'})
                else:
                    latest, refused = [], True
            for line in text.splitlines():
                if 'deliver.sh:' in line and 'not written:' in line:
                    diagnostics.append({'source': 'tool-result', 'reason': 'environment: ' + line})
    if authenticated is not None:
        refused = authenticated['outcome'] == 'refused'
    if refused:
        return [], True, diagnostics
    final = evidence.get('last_message')
    final_blocks = blocks(final) if isinstance(final, str) else []
    values = latest + [('last_message', block) for _, _, block in final_blocks]
    if authenticated is not None:
        values = [(source, block) for source, block in values if sha(block) == authenticated['sha256']]
    return values, False, diagnostics


def validate(block, document, doc_path):
    """Run the actual writer/checks on retained bytes in an isolated scratch dir.

    The temporary path is only substituted in the final Where line; no evidence
    is rewritten. The comparison below is byte-for-byte, including the newline.
    """
    lines = block.split('\n')
    where = lines[-2] if lines[-1] == '' else lines[-1]
    boundary = read_end(block)
    if boundary is None:
        return False, 'validation: delivery has no read boundary'
    read = block[START.match(block).end():boundary]
    issue = re.fullmatch(r'Where: issue #([0-9]+), (https://github\.com/[\w.-]+/[\w.-]+/issues/\1)', where)
    if not issue and where != 'Where: ' + doc_path:
        return False, 'validation: document belongs to a different delivery'
    with tempfile.TemporaryDirectory(prefix='delivery-validation-') as tmp:
        folder = Path(tmp)
        doc = folder / 'document.md'
        doc.write_text(document, encoding='utf-8', newline='')
        reading = folder / 'read.txt'
        reading.write_text(read + '\n', encoding='utf-8', newline='')
        arg = 'none' if read == "The cold read didn't happen: no read came back." else str(reading)
        command = ['bash', str(SKILL / 'scripts/deliver.sh'), str(doc), arg]
        if issue:
            command.append(issue[2])
        result = subprocess.run(command, cwd=folder, env={**{k: v for k, v in os.environ.items() if not k.startswith('GIT_')}, 'GIT_CEILING_DIRECTORIES': tmp},
                                capture_output=True, timeout=20)
        if result.returncode:
            return False, 'validation: ' + result.stdout.decode('utf-8').strip()
        expected = result.stdout.decode('utf-8')
        if not issue:
            expected = expected.removesuffix('Where: ' + str(doc) + '\n') + 'Where: ' + doc_path + '\n'
        return (True, None) if expected == block else (False, 'validation: block differs from validated document/read')


def document_path(block):
    where = block.rstrip('\n').rsplit('\n', 1)[-1][len('Where: '):]
    if where.startswith('/'):
        return where
    # An issue delivery's document is the cold-read input. No guessed filename.
    match = re.search(r'^Cold read of (/.+?)(?:\.|, by a second reader: the first returned no read\.)$', block, re.M)
    return match[1] if match else None


def capture(evidence, project, *, origin=None, retained=None):
    """Seal inputs and decisions before grading. retained prohibits live reads.

    Historical captures can recover only from their saved documents, never the
    retained project (which the user may have edited since the run).
    """
    evidence = {**evidence, 'delivery_capture_root': evidence.get('delivery_capture_root', str(Path(origin or project).resolve()))}
    diagnostics, sources = [], []
    try:
        values, refused, observed = candidates(evidence)
    except ValueError as exc:
        return {'policy': POLICY, 'state': 'unable', 'reason': str(exc), 'diagnostics': []}
    diagnostics.extend(observed)
    snapshot = {'policy': POLICY, 'documents': {}, 'sources': sources, 'diagnostics': diagnostics}
    old = retained or {}
    if retained is None:
        try:
            record = safe_text(project, RECORD)
            sources.append({'source': RECORD, 'text': record, 'sha256': sha(record)})
        except FileNotFoundError:
            diagnostics.append({'source': RECORD, 'reason': 'absent'})
        except (OSError, ValueError, UnicodeError) as exc:
            reason = str(exc)
            diagnostics.append({'source': RECORD, 'reason': reason if reason.startswith('security:') else 'environment: ' + reason})
    else:
        diagnostics.extend(old.get('diagnostics', []))
        sources.extend(old.get('sources', []))
    sources[:0] = [{'source': name, 'text': text, 'sha256': sha(text)} for name, text in values]
    if refused:
        return {**snapshot, 'state': 'failed', 'reason': 'delivery_refused', 'text': ''}
    authenticated = receipts(evidence)
    ambiguous = any(d['reason'] == 'collection: unsigned mixed-command refusal' for d in diagnostics)
    validation_failed, empty = False, False
    for source in sources:
        if ambiguous and (source['source'] != RECORD or any(d['reason'].startswith(('environment:', 'security:')) for d in diagnostics)):
            continue
        text = source.get('text')
        if not isinstance(text, str) or source.get('sha256') != sha(text):
            diagnostics.append({'source': source.get('source'), 'reason': 'security: captured source hash mismatch'})
            continue
        if len(text.encode('utf-8')) > LIMIT or '\0' in text:
            diagnostics.append({'source': source['source'], 'reason': 'security: binary or excessive captured evidence'})
            continue
        if authenticated is not None and authenticated['outcome'] == 'delivered' and sha(text) != authenticated['sha256']:
            diagnostics.append({'source': source['source'], 'reason': 'collection: superseded delivery'})
            continue
        if text == '':
            empty = True
            continue
        if not START.match(text) or not WHERE.search(text) or read_end(text) is None:
            validation_failed = True
            diagnostics.append({'source': source['source'], 'reason': 'validation: malformed delivery block'})
            continue
        # Never substitute a stale optional record for the last observed delivery.
        if source['source'] == RECORD and values and text != values[0][1]:
            diagnostics.append({'source': RECORD, 'reason': 'validation: superseded record'})
            continue
        path = document_path(text)
        if path is None:
            diagnostics.append({'source': source['source'], 'reason': 'collection: document identity unavailable'})
            continue
        try:
            if retained is not None:
                saved = old.get('documents', {}).get(path)
                if not saved:
                    raise ValueError('collection: document was not retained')
                document = saved['text']
                if saved['sha256'] != sha(document):
                    raise ValueError('security: retained document hash mismatch')
            else:
                location = Path(path)
                if origin is not None:
                    location = project / location.relative_to(origin)
                document = safe_text(project, location)
            snapshot['documents'][path] = {'text': document, 'sha256': sha(document)}
            valid, reason = validate(text, document, path)
            if valid:
                return {**snapshot, 'state': 'usable', 'reason': 'validated_delivery', 'text': text, 'source': source['source']}
            validation_failed = True
            diagnostics.append({'source': source['source'], 'reason': reason})
        except (OSError, ValueError, UnicodeError, subprocess.SubprocessError) as exc:
            diagnostics.append({'source': source['source'], 'reason': 'collection: ' + str(exc)})
    if empty:
        return {**snapshot, 'state': 'failed', 'reason': 'empty_output', 'text': ''}
    if any(d['reason'].startswith(('security:', 'environment:')) for d in diagnostics):
        return {**snapshot, 'state': 'unable', 'reason': 'evidence_unavailable'}
    if validation_failed:
        return {**snapshot, 'state': 'failed', 'reason': 'validation_failed', 'text': ''}
    if not evidence.get('complete'):
        reason = 'incomplete_capture'
    elif any(d['reason'] != 'absent' for d in diagnostics):
        reason = 'evidence_unavailable'
    elif retained is not None:
        if old.get('policy') == POLICY and old.get('state') == 'failed' and old.get('reason') == 'not_produced':
            return {**snapshot, 'state': 'failed', 'reason': 'not_produced', 'text': ''}
        reason = 'historical_collection_unavailable'
    else:
        return {**snapshot, 'state': 'failed', 'reason': 'not_produced', 'text': ''}
    return {**snapshot, 'state': 'unable', 'reason': reason}


def attach(case, evidence, project, **options):
    if any(applies(g) for g in case['graders']):
        evidence['delivery'] = capture(evidence, project, **options)
