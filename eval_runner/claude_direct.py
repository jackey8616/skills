"""The complete rate's Claude Code runs: Claude Code started directly, never
through `claude plugin eval`, with no skill, hook, plugin or user setting.

Each run gets a fixture built by the case's scaffold, from a copy of the case
with every post-check* file left out, so neither the scaffold nor the agent
ever sees the outcome check. Claude Code runs in it as `claude -p`, sent the
case's baseline-prompt.md on stdin, with:

- a private HOME and CLAUDE_CONFIG_DIR, empty but for a copy of the
  signed-in credentials, so nothing installed on the machine
  (~/.claude/skills, ~/.claude/plugins, ~/.claude/settings.json,
  ~/.agents/skills and the like) is within reach;
- `--setting-sources ""`, so no user, project or local settings, and
  `--disable-slash-commands`, so no skill, not even one the fixture holds;
- `--strict-mcp-config` with no server;
- `--tools` naming the only tools it has, the ones the same case's follow
  rate runs are given: the case's own allowed_tools, and Bash, Write, Edit
  and Agent, which the follow rate grants on top of them (Task, Agent's older
  name, as Claude Code's init event may list it);
- through `--settings`, its own sandbox turned on, Bash allowed inside it,
  and every plugin Claude Code builds in turned off, so no plugin's hook or
  skill loads either;
- the case's max_turns, and its timeout_seconds (600 where it names none).

The run's stream-json trace is kept; its last message and token counts are
read from it, and the outcome check is run on a copy of the final tree.
No grader runs. A run whose init event lists a plugin, a skill, an MCP
server or a tool beyond those is unable: a Claude Code that builds in a
plugin this list doesn't name can't pass for a run with none.
"""
import json
import os
import shutil
import time
from pathlib import Path

from . import outcome
from .claude import last_message
from .process import run
from .usage import claude_usage

# The tools every run is granted on top of the case's own allowed_tools.
TOOLS = ['Bash', 'Write', 'Edit', 'Agent']
# The plugins Claude Code builds in, as its init event names them; a
# built-in plugin can't be left out by --setting-sources, only turned off.
BUILTIN_PLUGINS = ['cc-plugin-agents-md', 'cc-plugin-telemetry', 'cc-plugin-privacy',
                   'cc-plugin-plugin-authoring']
SETTINGS = {'sandbox': {'enabled': True, 'autoAllowBashIfSandboxed': True, 'allowUnsandboxedCommands': False},
            'enabledPlugins': {f'{name}@builtin': False for name in BUILTIN_PLUGINS}}


def credentials():
    """The signed-in credentials file, where Claude Code keeps one, else None
    (an API key or token in the environment is used as it is)."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    path = config / '.credentials.json'
    return path if path.is_file() else None


def tools_for(case):
    """The run's tools: the case's allowed_tools, then the four every run is
    granted, each once, in that order."""
    return list(dict.fromkeys([*case['settings'].get('allowed_tools', []), *TOOLS]))


def argv_for(case, model):
    tools = tools_for(case)
    settings = {**SETTINGS, 'permissions': {'allow': tools}}
    argv = ['claude', '-p', '--output-format', 'stream-json', '--verbose',
            '--setting-sources', '', '--settings', json.dumps(settings),
            '--disable-slash-commands', '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
            '--no-session-persistence', '--max-turns', str(case['settings'].get('max_turns', 20)),
            '--tools', ','.join(tools), '--allowedTools', ','.join(tools)]
    if model:
        argv += ['--model', model]
    return argv


def environment(home):
    """The run's environment: the caller's, its HOME and Claude Code's config
    directory private, and nothing that points Claude Code at another one."""
    env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CONFIG_DIR', 'XDG_CONFIG_HOME')}
    env['HOME'] = str(home)
    env['CLAUDE_CONFIG_DIR'] = str(home / '.claude')
    return env


def within_reach(init, tools):
    """What the init event shows the run had beyond its tools: each plugin,
    skill, MCP server and other tool, one entry a kind. Agent may show as
    Task, its older name."""
    loaded = []
    for key in ('plugins', 'skills', 'mcp_servers'):
        names = [p.get('name', str(p)) if isinstance(p, dict) else str(p) for p in init.get(key) or []]
        if names:
            loaded.append(f"{key}: {', '.join(names)}")
    names = set(tools) | ({'Task'} if 'Agent' in tools else set())
    extra = [t for t in init.get('tools') or [] if t not in names]
    if extra:
        loaded.append(f"tools: {', '.join(extra)}")
    return loaded


def one_run(case, root, model):
    """One run: its result, with its outcome reached, missed or unable."""
    started = time.monotonic()
    record = {'execution_model': None, 'usage': None, 'duration_seconds': None, 'runtime': 'claude -p'}

    def unable(reason):
        record['duration_seconds'] = round(time.monotonic() - started, 3)
        return {'status': 'unable', 'reason': reason, 'outcome': outcome.unable(reason), **record}

    project = (root / 'project').resolve()
    project.mkdir(parents=True)
    script = case['meta'].get('context', {}).get('scaffold_script')
    if script:
        source = root / 'case'
        shutil.copytree(case['path'], source, ignore=outcome.hidden)
        scaffold = run(['bash', str(source / script)], project, root / 'scaffold', 120)
        if scaffold['returncode'] or scaffold['timeout']:
            return unable('Scaffold failed; see scaffold logs')
    home = (root / 'home').resolve()
    (home / '.claude').mkdir(parents=True)
    if (found := credentials()):
        shutil.copyfile(found, home / '.claude' / '.credentials.json')
        (home / '.claude' / '.credentials.json').chmod(0o600)
    try:
        process = run(argv_for(case, model), project, root / 'process',
                      case['settings'].get('timeout_seconds', 600), environment(home), case['baseline_prompt'] + '\n')
    finally:
        # The credentials' copy never outlives the run.
        (home / '.claude' / '.credentials.json').unlink(missing_ok=True)
    record['process'] = str(root / 'process')
    trace = root / 'trace.jsonl'
    shutil.copyfile(process['stdout'], trace)
    record['trace'] = str(trace)
    events = []
    for line in trace.read_text(errors='replace').splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    init = next((e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), None)
    record['execution_model'] = init.get('model') if init else None
    record['usage'] = claude_usage(events)
    if process['timeout']:
        return unable(f"Timed out after {case['settings'].get('timeout_seconds', 600)} seconds")
    if init is None:
        return unable(f"Claude Code started no session (exit {process['returncode']}); see {root / 'process'}")
    if not any(e.get('type') == 'result' and not e.get('parent_tool_use_id') for e in events):
        return unable(f"Claude Code ended with no result (exit {process['returncode']}); see {root / 'process'}")
    if (loaded := within_reach(init, tools_for(case))):
        return unable('The run had within reach what the complete rate leaves out: ' + '; '.join(loaded))
    checked = outcome.check(project, case['post_check'], root / 'outcome', last_message(events))
    record['duration_seconds'] = round(time.monotonic() - started, 3)
    return {'status': checked['status'], 'outcome': checked, **record}


def execute(case, repo, output, repetitions, model):
    """The case's runs on Claude Code, each in a fixture of its own."""
    if not (case.get('post_check') and case.get('baseline_prompt')):
        raise ValueError('The complete rate runs only a case with an outcome check and a baseline prompt')
    runs = [one_run(case, output / f'run-{i}', model) for i in range(1, repetitions + 1)]
    return {'runs': runs, 'execution_model': [r['execution_model'] for r in runs], 'runtime': 'claude -p'}
