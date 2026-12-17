"""The hook agy runs before every model call, before the tool calls a run may
not make, and at every stop of a run.

    python3 agy_hook.py <config.json>    # agy's hook payload on stdin

agy 1.5.30 has no turn limit of its own, and its Stop hook's payload and
answers differ from Claude Code's. Nor can an agent be kept from starting one
of agy's own subagents, whose tools are not the run's. One command, installed
in the run's private HOME for the three events, supplies what is missing:

- PreInvocation, before each model call: counts the root conversation's calls,
  over the whole run, and ends the run before the one that would exceed the
  config's `max_turns`. A child's calls are never counted, and neither is a
  call agy repeats after a server error: agy numbers a conversation's calls,
  and a retry keeps its number. Whether that number starts again after a stop
  isn't relied on: a number seen again after a stop is another call.
- PreToolUse, before a tool call hooks.json's matcher names, the root's or a
  child's: refuses a web search, and a subagent other than the config's
  `subagent`, the run's own. agy takes a hook that fails for one that allows,
  so this one refuses what it can't read.
- Stop: runs the case's own Stop hook, when the config has one, with Claude
  Code's Stop payload on stdin, and hands its answer to agy. Only at the
  root's real end: never for a child, while the root waits for one, or for a
  stop the limit made.

Every model call, tool call checked and stop is appended to the config's
`log`, one JSON record a line: the run's evidence of how it ended
(agy_trace.py reads it). Imports the standard library alone: agy starts it as
a script of its own.
"""
import contextlib
import fcntl
import json
import subprocess
import sys
from pathlib import Path

# How long Claude Code waits for a hook command that names no timeout.
TIMEOUT = 60


@contextlib.contextmanager
def locked(path):
    """The log's records so far, and a function that appends one: two
    conversations' hooks may run at once."""
    with open(path, 'a+') as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        log.seek(0)
        records = [json.loads(line) for line in log if line.strip()]

        def append(record):
            log.write(json.dumps(record) + '\n')
            log.flush()
        yield records, append


def is_root(payload):
    return payload.get('conversationId') == payload.get('rootConversationId')


def count(records, payload):
    """The number, from 1, of the root's model call `payload` announces."""
    calls, last = 0, None
    for record in records:
        if record['event'] == 'Stop' and record['root']:
            last = None
        elif record['event'] == 'PreInvocation' and record['root']:
            calls, last = record['call'], record['payload'].get('invocationNum')
    return calls if last is not None and payload.get('invocationNum') == last else calls + 1


def before_call(config, payload):
    with locked(config['log']) as (records, append):
        root = is_root(payload)
        call = count(records, payload) if root else None
        stop = root and call > config['max_turns']
        append({'event': 'PreInvocation', 'root': root, 'call': call, 'terminated': stop, 'payload': payload})
    return {'terminationBehavior': 'terminate'} if stop else {}


def refusal(subagent, call):
    """Why a run whose one subagent is `subagent` may not make this tool
    call, else None. agy_run.py asks it again of the calls a run made."""
    if call.get('name') == 'search_web':
        return 'This run has no web search.'
    if call.get('name') != 'invoke_subagent':
        return None
    args = call.get('args')
    # One call starts one subagent in the CLI; agy's docs show a list of them.
    asked = args['Subagents'] if isinstance(args, dict) and 'Subagents' in args else [args]
    if isinstance(asked, list) and asked and all(
            isinstance(a, dict) and a.get('TypeName') == subagent for a in asked):
        return None
    return f'This run has one subagent to start: call invoke_subagent with TypeName {subagent}.'


def before_tool(config, payload):
    try:
        reason = refusal(config['subagent'], payload['toolCall'])
        with locked(config['log']) as (_, append):
            append({'event': 'PreToolUse', 'root': is_root(payload), 'refused': reason, 'payload': payload})
    except Exception as exc:
        reason = f'The run could not check this call: {exc!r}'
    return {'decision': 'deny', 'reason': reason} if reason else {}


def real_end(payload):
    """Whether the root conversation ended by itself, with nothing of its own
    still running."""
    return (is_root(payload) and payload.get('fullyIdle') is True and not payload.get('error')
            and payload.get('terminationReason') == 'NO_TOOL_CALL')


def run_hook(hook, payload):
    """The case's hook command on this stop: what it answered, as Claude Code
    reads it. A `block` decision, or exit status 2 with its reason on stderr,
    blocks; any other answer, or a failure, lets the stop through."""
    stop = {'session_id': payload.get('conversationId'), 'transcript_path': payload.get('transcriptPath'),
            'cwd': payload.get('cwd'), 'hook_event_name': 'Stop',
            'stop_hook_active': bool(payload.get('continuationActive'))}
    result = {'input': stop, 'returncode': None, 'stdout': '', 'stderr': '', 'failed': None,
              'blocked': False, 'reason': None}
    try:
        p = subprocess.run(['bash', '-c', hook['command']], input=json.dumps(stop), capture_output=True, text=True,
                           cwd=stop['cwd'], timeout=hook.get('timeout') or TIMEOUT)
    except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
        return {**result, 'failed': str(exc)}
    result.update(returncode=p.returncode, stdout=p.stdout, stderr=p.stderr)
    if p.returncode == 2:
        return {**result, 'blocked': True, 'reason': p.stderr.strip()}
    if p.returncode:
        return {**result, 'failed': f'exit status {p.returncode}'}
    try:
        answer = json.loads(p.stdout)
    except ValueError:
        answer = None
    if isinstance(answer, dict) and answer.get('decision') == 'block':
        return {**result, 'blocked': True, 'reason': str(answer.get('reason') or '')}
    return result


def at_stop(config, payload):
    end = real_end(payload)
    with locked(config['log']) as (records, append):
        number = sum(r['event'] == 'Stop' for r in records)
        append({'event': 'Stop', 'stop': number, 'root': is_root(payload), 'real_end': end, 'payload': payload})
    # Outside the lock: the case's hook may take a while.
    hook = run_hook(config['hook'], payload) if end and config.get('hook') else None
    with locked(config['log']) as (_, append):
        append({'event': 'StopAnswer', 'stop': number, 'hook': hook})
    return {'decision': 'continue', 'reason': hook['reason']} if hook and hook['blocked'] else {}


def main(argv):
    config = json.loads(Path(argv[1]).read_text())
    payload = json.load(sys.stdin)
    handler = {'PreInvocation': before_call, 'PreToolUse': before_tool, 'Stop': at_stop}[payload['hookEventName']]
    print(json.dumps(handler(config, payload)))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
