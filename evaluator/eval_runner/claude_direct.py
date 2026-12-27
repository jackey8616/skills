"""The complete rate's Claude Code runs: Claude Code started directly, never
through `claude plugin eval`, on either side of a case: without the skill,
with no skill, hook, plugin or user setting; with the skill, with the case's
skill, the skills its `plugins:` list and their hooks, and nothing else.

Each run gets a fixture built by the case's scaffold, from a copy of the case
with every post-check* file left out, so neither the scaffold nor the agent
ever sees the outcome check. Claude Code runs in it as `claude -p`, sent the
case's baseline-prompt.md on stdin without the skill, its prompt.md's body,
as a user of the skill types it, with the skill, and on both sides with:

- a private HOME and CLAUDE_CONFIG_DIR, empty but for a copy of the
  signed-in credentials, so nothing installed on the machine
  (~/.claude/skills, ~/.claude/plugins, ~/.claude/settings.json,
  ~/.agents/skills and the like) is within reach; with the skill, that home
  also holds a copy of each of the case's skills as `install.sh` installs
  it, at ~/.claude/skills/<name>, its tests/ and every post-check* file left
  out;
- without the skill, `--setting-sources ""`, so no user, project or local
  settings, and `--disable-slash-commands`, so no skill, not even one the
  fixture holds; with the skill, `--setting-sources user`, the private home's
  alone, so the skills copied there load and prompt.md's slash command
  reaches them, and through `--settings` disableBundledSkills on and each of
  BUILTIN_SKILLS off, so no skill Claude Code builds in loads;
- none of the variables through which a hosted session syncs its own skills
  and plugins into a child (SYNC_VARIABLES);
- `--strict-mcp-config` with no server;
- `--tools` naming the only tools it has, the ones the same case's follow
  rate runs are given: the case's own allowed_tools, and Bash, Write, Edit
  and Agent, which the follow rate grants on top of them (Task, Agent's older
  name, as Claude Code's init event may list it), and with the skill Skill
  too, so a skill can load the skill its `plugins:` lists by name;
- through `--settings`, its own sandbox turned on, Bash allowed inside it,
  and every plugin Claude Code builds in turned off, so no plugin's hook or
  skill loads either; with the skill, the hooks of the case's plugins, each
  command run with CLAUDE_PLUGIN_ROOT naming a copy of its plugin;
- the case's max_turns, and its timeout_seconds (600 where it names none).

A suite's case, a set of skills measured together, sends its side with the
skill several turns, prompt.md's then each of its turns/ in order, to one
session: turn 1 a `claude -p` process as a skill case's is, but keeping its
session, each later turn a `claude -p --resume <id>` process in the same
private HOME, the id read from turn 1's init event. timeout_seconds is the
budget of every turn together, from turn 1's start; each process gets what
is left of it. A turn that would make a single-turn run unable makes the run
unable, with no outcome check; one that ends other than cleanly (its last
result outside a subagent not a success ending its turn) ends the run, and the
outcome check runs on the tree as it stands. Its record names each turn's
prompt, trace and process under `turns`, and its tokens are the last turn's,
whose modelUsage holds the session's so far. Its side without the skill is a
skill case's: one turn, its baseline prompt.

The run's stream-json trace is kept; its last message and token counts are
read from it, and the outcome check is run on a copy of the final tree.
No grader runs. A run whose init event lists a plugin, a skill, an MCP
server or a tool beyond those is unable, the case's own skills on the side
with the skill excepted: a Claude Code that builds in a plugin or skill this
list doesn't name can't pass for a run with none.
"""
import copy
import json
import os
import shlex
import shutil
import time
from pathlib import Path

from . import outcome
from .claude import last_message
from .core import front
from .process import run
from .usage import claude_usage

# The tools every run is granted on top of the case's own allowed_tools.
TOOLS = ['Bash', 'Write', 'Edit', 'Agent']
# The case's two sides: sent its baseline prompt with no skill, or its
# prompt.md with its skills and hooks.
SIDES = ('without', 'with')
# The plugins Claude Code builds in, as its init event names them; a
# built-in plugin can't be left out by --setting-sources, only turned off.
BUILTIN_PLUGINS = ['cc-plugin-agents-md', 'cc-plugin-telemetry', 'cc-plugin-privacy',
                   'cc-plugin-plugin-authoring']
# The skills Claude Code builds in that its disableBundledSkills setting
# leaves on, as its init event names them; each is turned off by name.
BUILTIN_SKILLS = ['design', 'doctor']
# The variables through which a hosted Claude Code session hands a child its
# own synced skills and plugins: none reaches a run.
SYNC_VARIABLES = ('CLAUDE_CODE_SYNC_SKILLS', 'CLAUDE_CODE_SYNC_PLUGINS',
                  'CLAUDE_CODE_HOST_SKILL_CATALOG', 'CLAUDE_CODE_SYNC_SESSION_REFS')
SETTINGS = {'sandbox': {'enabled': True, 'autoAllowBashIfSandboxed': True, 'allowUnsandboxedCommands': False},
            'enabledPlugins': {f'{name}@builtin': False for name in BUILTIN_PLUGINS}}


def credentials():
    """The signed-in credentials file, where Claude Code keeps one, else None
    (an API key or token in the environment is used as it is)."""
    config = Path(os.environ.get('CLAUDE_CONFIG_DIR') or Path.home() / '.claude')
    path = config / '.credentials.json'
    return path if path.is_file() else None


def tools_for(case, side='without'):
    """The run's tools: the case's allowed_tools, then the four every run is
    granted, and with the skill Skill, each once, in that order."""
    return list(dict.fromkeys([*case['settings'].get('allowed_tools', []), *TOOLS,
                               *(['Skill'] if side == 'with' else [])]))


def case_skills(case):
    """{name: directory} of the case's skill and of every skill its plugins:
    list: a skill directory as it is, a plugin's skills/<name>/."""
    result = {}
    for plugin in case['plugins']:
        if (plugin / 'SKILL.md').is_file():
            paths = [plugin]
        else:
            paths = sorted(p.parent for p in (plugin / 'skills').glob('*/SKILL.md'))
        for path in paths:
            name = front(path / 'SKILL.md')[0].get('name', path.name)
            if name in result or not isinstance(name, str) or '/' in name or name in ('', '.', '..'):
                raise ValueError('Ambiguous or invalid selected skill name')
            result[name] = path
    return result


def case_hooks(case):
    """[(plugin, its hooks.json's hooks)] for each of the case's plugins with one."""
    found = []
    for plugin in case['plugins']:
        path = plugin / 'hooks' / 'hooks.json'
        if not path.is_file():
            continue
        data = json.loads(path.read_text())
        if not isinstance(data, dict) or not isinstance(data.get('hooks'), dict):
            raise ValueError(f'{path}: no hooks object')
        found.append((plugin, data['hooks']))
    return found


def as_installed(skill):
    """shutil.copytree's ignore for a skill copied as install.sh installs it:
    its own tests/ left out, and every post-check* file under a tests/."""
    skill = Path(skill)

    def ignore(directory, names):
        left = set(outcome.hidden(directory, names))
        if Path(directory) == skill:
            left |= {n for n in names if n == 'tests'}
        return left
    return ignore


def install_skills(skills, home):
    """Copy each skill into home's ~/.claude/skills/<name>; the copies' root."""
    root = home / '.claude' / 'skills'
    root.mkdir(parents=True, exist_ok=True)
    for name, path in skills.items():
        shutil.copytree(path, root / name, ignore=as_installed(path))
    return root


def hook_settings(hooks, root):
    """The settings' hooks: each plugin's hooks, every command run with
    CLAUDE_PLUGIN_ROOT naming a copy of its plugin under root, as Claude Code
    runs a plugin's hook; {} with none."""
    merged = {}
    for number, (plugin, events) in enumerate(hooks):
        copied = (root / 'hook-plugins' / str(number)).resolve()
        shutil.copytree(plugin, copied, ignore=outcome.hidden)
        for event, groups in copy.deepcopy(events).items():
            for group in groups if isinstance(groups, list) else []:
                for handler in group.get('hooks', []) if isinstance(group, dict) else []:
                    if isinstance(handler, dict) and isinstance(handler.get('command'), str):
                        handler['command'] = ('env CLAUDE_PLUGIN_ROOT=' + shlex.quote(str(copied))
                                              + ' bash -c ' + shlex.quote(handler['command']))
            merged.setdefault(event, []).extend(groups if isinstance(groups, list) else [])
    return merged


def argv_for(case, model, side='without', hooks=None, session=None, persist=False):
    """The run's command line: a skill case's, or a suite case's turn on the
    side with the skill, which keeps its session (persist) and, after turn 1,
    resumes it (session)."""
    tools = tools_for(case, side)
    settings = {**SETTINGS, 'permissions': {'allow': tools}}
    if side == 'with':
        settings['disableBundledSkills'] = True
        settings['skillOverrides'] = {name: 'off' for name in BUILTIN_SKILLS}
    if hooks:
        settings['hooks'] = hooks
    argv = ['claude', '-p', '--output-format', 'stream-json', '--verbose',
            '--setting-sources', 'user' if side == 'with' else '', '--settings', json.dumps(settings),
            *(['--disable-slash-commands'] if side == 'without' else []),
            '--strict-mcp-config', '--mcp-config', '{"mcpServers":{}}',
            *([] if persist else ['--no-session-persistence']), *(['--resume', session] if session else []),
            '--max-turns', str(case['settings'].get('max_turns', 20)),
            '--tools', ','.join(tools), '--allowedTools', ','.join(tools)]
    if model:
        argv += ['--model', model]
    return argv


def environment(home):
    """The run's environment: the caller's, its HOME and Claude Code's config
    directory private, and nothing that points Claude Code at another one."""
    env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CONFIG_DIR', 'XDG_CONFIG_HOME', *SYNC_VARIABLES)}
    env['HOME'] = str(home)
    env['CLAUDE_CONFIG_DIR'] = str(home / '.claude')
    return env


def within_reach(init, tools, skills=()):
    """What the init event shows the run had beyond its tools and, with the
    skill, the case's own skills: each plugin, skill, MCP server and other
    tool, one entry a kind. Agent may show as Task, its older name."""
    loaded = []
    for key in ('plugins', 'skills', 'mcp_servers'):
        names = [p.get('name', str(p)) if isinstance(p, dict) else str(p) for p in init.get(key) or []]
        if key == 'skills':
            names = [n for n in names if n not in skills]
        if names:
            loaded.append(f"{key}: {', '.join(names)}")
    names = set(tools) | ({'Task'} if 'Agent' in tools else set())
    extra = [t for t in init.get('tools') or [] if t not in names]
    if extra:
        loaded.append(f"tools: {', '.join(extra)}")
    return loaded


def one_run(case, repo, output, number, model, side='without'):
    """The run `number`, from 1, of one side of the case on Claude Code, in a
    fixture of its own: its result, with its outcome reached, missed or
    unable. Every file it writes lies under output/run-<number>, output
    being the side's directory."""
    if not (case.get('post_check') and case.get('baseline_prompt')):
        raise ValueError('The complete rate runs only a case with an outcome check and a baseline prompt')
    if side not in SIDES:
        raise ValueError(f'No side {side!r}; a case has {" and ".join(SIDES)}')
    root = output / f'run-{number}'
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
    skills, hooks = {}, {}
    if side == 'with':
        skills = case_skills(case)
        install_skills(skills, home)
        hooks = hook_settings(case_hooks(case), root)
    if (found := credentials()):
        shutil.copyfile(found, home / '.claude' / '.credentials.json')
        (home / '.claude' / '.credentials.json').chmod(0o600)
    multi = bool(case.get('suite')) and side == 'with'
    try:
        if multi:
            ended = turns_run(case, model, root, project, home, skills, hooks, record)
        else:
            prompt = case['prompt'] if side == 'with' else case['baseline_prompt']
            process = run(argv_for(case, model, side, hooks), project, root / 'process',
                          case['settings'].get('timeout_seconds', 600), environment(home), prompt + '\n')
    finally:
        # The credentials' copy never outlives the run.
        (home / '.claude' / '.credentials.json').unlink(missing_ok=True)
    if multi:
        reason, events = ended
        if reason:
            return unable(reason)
        checked = outcome.check(project, case['post_check'], root / 'outcome', last_message(events))
        record['duration_seconds'] = round(time.monotonic() - started, 3)
        return {'status': checked['status'], 'outcome': checked, **record}
    record['process'] = str(root / 'process')
    trace = root / 'trace.jsonl'
    shutil.copyfile(process['stdout'], trace)
    record['trace'] = str(trace)
    events = read_events(trace)
    init = next((e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), None)
    record['execution_model'] = init.get('model') if init else None
    record['usage'] = claude_usage(events)
    if (reason := turn_unable(case, process, events, init, root / 'process', tools_for(case, side), skills)):
        return unable(reason)
    checked = outcome.check(project, case['post_check'], root / 'outcome', last_message(events))
    record['duration_seconds'] = round(time.monotonic() - started, 3)
    return {'status': checked['status'], 'outcome': checked, **record}


def read_events(trace):
    """A stream-json trace's events, each line that is a JSON object."""
    events = []
    for line in Path(trace).read_text(errors='replace').splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def turn_unable(case, process, events, init, logs, tools, skills):
    """Why a process's run, or turn, is unable, or None: it timed out,
    started no session, ended with no result, or had more within reach than
    the complete rate leaves it."""
    if process['timeout']:
        return f"Timed out after {case['settings'].get('timeout_seconds', 600)} seconds"
    if init is None:
        return f"Claude Code started no session (exit {process['returncode']}); see {logs}"
    if not any(e.get('type') == 'result' and not e.get('parent_tool_use_id') for e in events):
        return f"Claude Code ended with no result (exit {process['returncode']}); see {logs}"
    if (loaded := within_reach(init, tools, set(skills))):
        return 'The run had within reach what the complete rate leaves out: ' + '; '.join(loaded)
    return None


def ended_cleanly(events):
    """Whether a turn ended as a complete Claude Code run does: its last
    result outside a subagent a success, no error, its turn ended."""
    ends = [e for e in events if e.get('type') == 'result' and not e.get('parent_tool_use_id')]
    return bool(ends) and ends[-1].get('subtype') == 'success' and ends[-1].get('is_error') is False \
        and ends[-1].get('stop_reason') == 'end_turn'


def turns_run(case, model, root, project, home, skills, hooks, record):
    """A suite case's turns with the skills, each sent in order to one
    session, until one ends the run or the last has been sent: (why the run
    is unable, or None, and the last turn's events), each turn's files in
    record['turns']. The caller runs the outcome check, on the tree as it
    stands, given the last turn's message."""
    prompts = [case['prompt'], *(t['text'] for t in case['turns'])]
    budget = case['settings'].get('timeout_seconds', 600)
    tools = tools_for(case, 'with')
    record['turns'] = []
    session, events, begun = None, [], None
    for number, prompt in enumerate(prompts, 1):
        where = root / f'turn-{number}'
        where.mkdir()
        (where / 'prompt.txt').write_text(prompt)
        begun = begun if begun is not None else time.monotonic()
        # Every turn's together: what is left of the budget since turn 1 began.
        left = budget - (time.monotonic() - begun)
        if left <= 0:
            return f'Timed out after {budget} seconds', events
        process = run(argv_for(case, model, 'with', hooks, session, persist=True), project, where / 'process',
                      left, environment(home), prompt + '\n')
        trace = where / 'trace.jsonl'
        shutil.copyfile(process['stdout'], trace)
        record['turns'].append({'prompt': str(where / 'prompt.txt'), 'trace': str(trace),
                                'process': str(where / 'process')})
        events = read_events(trace)
        init = next((e for e in events if e.get('type') == 'system' and e.get('subtype') == 'init'), None)
        if number == 1:
            record['execution_model'] = init.get('model') if init else None
        # The session's tokens so far: a resumed turn's modelUsage holds
        # every turn's, so the last turn's are the run's.
        record['usage'] = claude_usage(events)
        if (reason := turn_unable(case, process, events, init, where / 'process', tools, skills)):
            return reason, events
        if number == 1:
            session = init.get('session_id')
            if not isinstance(session, str) or not session:
                return f"Claude Code started no session to resume; see {where / 'process'}", events
        if not ended_cleanly(events):
            break
    return None, events


def fields(runs):
    """A side's record's fields beside its runs: each run's execution model,
    in run order, and the runtime."""
    return {'execution_model': [r.get('execution_model') for r in runs], 'runtime': 'claude -p'}
