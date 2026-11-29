"""The JSON, hashing, and process control stop-gate.sh and pre-bash.sh need,
in python3's standard library, so the gate needs bash, git, and python3 alone.
Python 3.6 or later: stop-gate.sh checks it can run this file before anything else.

    python3 gate.py field <key.path> [default]   JSON on stdin; prints the value, no newline
    python3 gate.py block <reason>               {"decision":"block","reason":…}
    python3 gate.py codex-cwd                    validate a Codex Stop event, print its cwd
    python3 gate.py deny <command>               a PreToolUse deny naming the command
    python3 gate.py typed-line <transcript>      line number of the last prompt the user typed
    python3 gate.py bash-commands                transcript lines on stdin; Bash commands not denied
    python3 gate.py claude-report <events>       a claude -p stream-json run's result text
    python3 gate.py claude-commands <events>     the Bash commands it ran
    python3 gate.py codex-errors <events>   CLI error messages from a codex exec --json run
    python3 gate.py codex-commands <events> [--all]   the commands a codex exec --json run ran
    python3 gate.py sha256 <file>…               `<hex>  <file>` per file, as shasum -a 256 prints
    python3 gate.py sha256 -z                    the same, for NUL-separated names on stdin
    python3 gate.py sha256                       the hex digest of stdin
    python3 gate.py sha256-check <ledger>        names in the ledger whose file changed or is gone
    python3 gate.py run <seconds> <command>…     run it as a new process group; 124 on timeout
"""
import hashlib
import io
import json
import os
import re
import signal
import stat
import sys
import time


def text(v):
    """A value as jq -r prints it: strings raw, anything else as compact JSON."""
    return v if isinstance(v, str) else json.dumps(v, separators=(",", ":"), ensure_ascii=False)


def stream(path):
    """The JSON values in a file, one after another, as jq reads them. Stops at
    the first one that doesn't parse, as jq does."""
    try:
        data = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return
    dec, i = json.JSONDecoder(), 0
    while True:
        while i < len(data) and data[i] in " \t\r\n":
            i += 1
        if i >= len(data):
            return
        try:
            v, i = dec.raw_decode(data, i)
        except ValueError:
            return
        yield v


def lines(data):
    """Raw lines, as jq -R reads them: a last line without a newline still counts."""
    out = data.split("\n")
    if out and out[-1] == "":
        out.pop()
    return out


def parse(line):
    try:
        return json.loads(line)
    except ValueError:
        return None


def get(v, *keys):
    for k in keys:
        v = v.get(k) if isinstance(v, dict) else None
    return v


def field(path, default=""):
    v = parse(sys.stdin.read())
    v = get(v, *path.split("."))
    sys.stdout.write(default if v is None or v is False else text(v))


def emit(obj):
    print(json.dumps(obj, ensure_ascii=False))


def codex_cwd():
    event = parse(sys.stdin.read())
    session = get(event, "session_id")
    cwd = get(event, "cwd")
    if (get(event, "hook_event_name") != "Stop"
            or not isinstance(session, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", session)
            or not isinstance(cwd, str) or not os.path.isabs(cwd) or "\0" in cwd):
        sys.exit(1)
    # NUL termination preserves a cwd ending in a newline.
    sys.stdout.write(cwd + "\0")


def typed_line(path):
    """Hook feedback is isMeta and tool results aren't typed, so neither counts."""
    try:
        data = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return
    last = None
    for n, line in enumerate(lines(data), 1):
        x = parse(line)
        if not isinstance(x, dict) or x.get("type") != "user" or x.get("isMeta") not in (None, False):
            continue
        content = get(x, "message", "content")
        items = content.values() if isinstance(content, dict) else content if isinstance(content, list) else []
        if isinstance(content, str) or not any(get(i, "type") == "tool_result" for i in items):
            last = n
    if last is not None:
        print(last)


def items_of(record, role):
    content = get(record, "message", "content") if get(record, "type") == role else None
    return [i for i in content if isinstance(i, dict)] if isinstance(content, list) else []


def bash_commands():
    """Commands pre-bash.sh denied never ran, so they're left out."""
    records = [r for r in (parse(l) for l in lines(sys.stdin.read())) if r is not None and r is not False]
    denied = {i.get("tool_use_id") for r in records for i in items_of(r, "user")
              if i.get("type") == "tool_result" and "review-gate: blocked" in text(i.get("content"))}
    for r in records:
        for i in items_of(r, "assistant"):
            if i.get("type") == "tool_use" and i.get("name") == "Bash" and i.get("id") not in denied:
                c = get(i, "input", "command")
                if c is not None and c is not False:
                    print(text(c))


def claude_report(path):
    for e in stream(path):
        if get(e, "type") == "result":
            r = get(e, "result")
            if r is not None and r is not False:
                print(text(r))


def claude_commands(path):
    for e in stream(path):
        for i in items_of(e, "assistant"):
            if i.get("type") == "tool_use" and i.get("name") == "Bash":
                c = get(i, "input", "command")
                if c is not None and c is not False:
                    print(text(c))


WORD = re.compile(r"""'[^']*'|"(?:\\.|[^"\\])*"|\\.|[^'"\\]+""")
WRAP = re.compile(r"[^ ]*sh -l?c ")


def shellword(s):
    r"""One shell word, unquoted: '...' runs are literal; "..." runs take \\ \" \$ \`
    and a backslash-newline as escapes; outside quotes a backslash escapes the
    next character."""
    out = []
    for w in WORD.findall(s):
        if w.startswith("'"):
            out.append(w[1:-1])
        elif w.startswith('"'):
            out.append(re.sub(r'\\([\\"$`\n])', r"\1", w[1:-1]))
        elif w.startswith("\\"):
            out.append(w[1:])
        else:
            out.append(w)
    return "".join(out)


def unwrap(c):
    """Codex runs each command as `<shell> -lc <word>`. Unquoted the way a shell
    would, or the install pattern never sees the command."""
    s = " ".join("" if x is None else text(x) for x in c) if isinstance(c, list) else "null" if c is None else text(c)
    m = WRAP.match(s)
    return shellword(s[m.end():]) if m else s


def every_command(v):
    """Every "command" field anywhere, for when codex's event shape changes."""
    if isinstance(v, dict):
        c = v.get("command")
        if c is not None and c is not False:
            yield c
        for x in v.values():
            yield from every_command(x)
    elif isinstance(v, list):
        for x in v:
            yield from every_command(x)


def codex_commands(path, everything=False):
    for e in stream(path):
        if everything:
            found = list(every_command(e))
        elif get(e, "type") == "item.started" and get(e, "item", "type") == "command_execution":
            found = [get(e, "item", "command")]
        else:
            found = []
        for c in found:
            print(unwrap(c))


def codex_errors(path):
    for event in stream(path):
        event_type = get(event, "type")
        if event_type == "error":
            message = get(event, "message")
        elif event_type == "turn.failed":
            message = get(event, "error", "message")
        else:
            continue
        if isinstance(message, str):
            print(message)


def digest(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sha256(args):
    if not args:
        print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())
        return
    if args == ["-z"]:
        # Names stay bytes: a file name needn't be UTF-8, and one that isn't
        # mustn't stop the rest being hashed.
        for n in filter(None, sys.stdin.buffer.read().split(b"\0")):
            try:
                mode = os.lstat(n).st_mode
                if stat.S_ISLNK(mode):
                    value = hashlib.sha256(os.readlink(n)).hexdigest()
                elif stat.S_ISREG(mode):
                    value = digest(n)
                else:
                    value = ""
                sys.stdout.buffer.write(f"{mode} {value}".encode() + b"\0" + n + b"\0")
            except FileNotFoundError:
                sys.stdout.buffer.write(b"missing\0" + n + b"\0")
        return
    for n in args:
        try:
            print(f"{digest(n)}  {n}")
        except OSError:
            pass


def sha256_check(ledger):
    for line in lines(open(ledger, encoding="utf-8").read()):
        want, sep, name = line.partition("  ")
        if not sep:
            continue
        try:
            ok = digest(name) == want
        except OSError:
            ok = False
        if not ok:
            print(name)


def run(seconds, cmd):
    """No helper process may keep the hook's stdout open: Claude Code waits for it
    to close. So it leads a new process group, and on the deadline kills that
    group and exits 124. setsid and timeout would do it, but macOS ships neither."""
    os.setpgrp()
    pid = os.fork()
    if pid == 0:
        signal.signal(signal.SIGPIPE, signal.SIG_DFL)
        try:
            os.execvp(cmd[0], cmd)
        except OSError as e:
            print(f"exec {cmd[0]}: {e}", file=sys.stderr)
            os._exit(127)

    def deadline(*_):
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        os.killpg(os.getpid(), signal.SIGTERM)
        for _ in range(10):
            if os.waitpid(pid, os.WNOHANG)[0]:
                break
            time.sleep(1)
        else:
            os.killpg(os.getpid(), signal.SIGKILL)
        os._exit(124)

    signal.signal(signal.SIGALRM, deadline)
    signal.alarm(int(seconds))
    _, status = os.waitpid(pid, 0)
    sys.exit(128 + os.WTERMSIG(status) if os.WIFSIGNALED(status) else os.WEXITSTATUS(status))


def main(argv):
    if not argv:
        sys.exit(__doc__)
    # Claude Code's JSON is UTF-8 whatever the locale. Python 3.6 under a C
    # locale, or PYTHONIOENCODING, would read and write ASCII, and block()
    # would fail on the first non-ASCII character, letting the stop through.
    sys.stdin = io.TextIOWrapper(sys.stdin.buffer, encoding="utf-8", errors="replace")
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace", newline="\n")
    cmd, args = argv[0], argv[1:]
    if cmd == "field":
        field(*args)
    elif cmd == "block":
        emit({"decision": "block", "reason": args[0]})
    elif cmd == "notice":
        emit({"systemMessage": args[0]})
    elif cmd == "codex-cwd":
        codex_cwd()
    elif cmd == "deny":
        emit({"hookSpecificOutput": {
            "hookEventName": "PreToolUse", "permissionDecision": "deny",
            "permissionDecisionReason": "review-gate: blocked a command that installs or fetches a package: " + args[0]
            + "\nDon't set up the environment to make tests run; say what is missing and let the review report Cannot determine."}})
    elif cmd == "typed-line":
        typed_line(args[0])
    elif cmd == "bash-commands":
        bash_commands()
    elif cmd == "claude-report":
        claude_report(args[0])
    elif cmd == "claude-commands":
        claude_commands(args[0])
    elif cmd == "codex-errors":
        codex_errors(args[0])
    elif cmd == "codex-commands":
        codex_commands(args[0], args[1:] == ["--all"])
    elif cmd == "sha256":
        sha256(args)
    elif cmd == "sha256-check":
        sha256_check(args[0])
    elif cmd == "run":
        run(args[0], args[1:])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
