"""What every Antigravity CLI (`agy`) process here shares: a private HOME with
auto-update off, the checks made before a billed run, how a process is
started, and what it leaves behind.

agy keeps its settings, skills, plugins, hooks and conversations under
$HOME/.gemini, and its sign-in in the macOS login keychain. A private HOME
holds nothing of the user's but a link to their Library/Keychains, and, beside
an empty session file, is signed in as they are: no credential is copied, and
their own ~/.gemini is neither read nor written. It also holds the list that
hides every skill agy builds in, which agy unpacks into each new HOME.

Imports the standard library alone, so bench/bench.py can make the same checks
without PyYAML. Measured against agy 1.5.30 on macOS arm64.
"""
import contextlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

# The directory a complete rate run without the skill lives in: named by the
# operator, as agy can't open a directory inside a closed one, and $TMPDIR and
# /tmp, where every other run's output is, are closed to such a run.
RUNS_DIR = 'EVAL_AGY_RUNS_DIR'
OUTSIDE = '$TMPDIR, /tmp, /var/tmp, ~/.gemini and the repo'
# The skills agy 1.5.30 builds in, by the folder it unpacks each into, in a
# HOME's .gemini/antigravity-cli/builtin/skills: an exclude list of these
# hides them all, also those whose SKILL.md gives another name.
BUILTIN_SKILLS = ('agy-customizations', 'antigravity_guide', 'automation', 'conversations',
                  'document_deliverables', 'generative_ui', 'mcp-app-development', 'migrate-agent-settings',
                  'migrate-workflows', 'native_swarm', 'native_swarm_coordination', 'native_swarm_sizing',
                  'permissioned-github', 'plugin', 'run-workflow', 'swarm_monitor', 'swarm_narrator',
                  'swarm_pane', 'theme', 'ui-plugin-navigation')
# The plugin in a private HOME that holds the process's agents.
PLUGIN = 'bench'
# How long past our own timeout agy's comes: ours ends the process, and says so.
MARGIN = 60
# The variables that could point agy at another sign-in, server or setting.
DROPPED = ('AGY_', 'ANTIGRAVITY_', 'GEMINI_', 'GOOGLE_')


def on_macos():
    return sys.platform == 'darwin'


def make_home(home):
    """A signed-in HOME holding nothing of the user's but the link to their
    keychains."""
    home = Path(home)
    config = home / '.gemini' / 'config'
    config.mkdir(parents=True)
    (home / '.gemini' / 'antigravity-unified-session').touch()
    (config / 'skills.json').write_text(json.dumps({'exclude': list(BUILTIN_SKILLS)}) + '\n')
    keychains = Path.home() / 'Library' / 'Keychains'
    if keychains.is_dir():
        (home / 'Library').mkdir()
        (home / 'Library' / 'Keychains').symlink_to(keychains, target_is_directory=True)
    return home


def remove_tree(path):
    """rmtree, where a run may have left a directory it can't write to, such
    as a module cache."""
    for folder, names, _ in os.walk(path):
        for name in names:
            inner = os.path.join(folder, name)
            if not os.path.islink(inner):
                os.chmod(inner, 0o700)
    shutil.rmtree(path)


def remove_home(home):
    """Remove a private HOME: the link to the keychains first, by itself, so
    nothing that empties the HOME can reach through it."""
    home = Path(home)
    link = home / 'Library' / 'Keychains'
    if link.is_symlink():
        link.unlink()
    if home.exists():
        remove_tree(home)


def environment(home, tmp=None):
    """The environment of an agy process: the caller's, in the private HOME,
    auto-update off, and none of the variables that could change its sign-in
    or its server; $TMPDIR the one given, if any."""
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(DROPPED) and k not in ('XDG_CONFIG_HOME', RUNS_DIR)}
    env['HOME'] = str(home)
    env['AGY_CLI_DISABLE_AUTO_UPDATE'] = 'true'
    if tmp:
        env['TMPDIR'] = str(tmp)
    return env


@contextlib.contextmanager
def private_home():
    """A private HOME of its own for a check, removed after it."""
    parent = Path(tempfile.mkdtemp(prefix='agy-home-'))
    try:
        yield make_home(parent / 'home')
    finally:
        remove_home(parent / 'home')
        shutil.rmtree(parent, ignore_errors=True)


def version():
    """`agy --version`, or 'unavailable', as process.version reads another
    vendor's."""
    try:
        with private_home() as home:
            p = subprocess.run(['agy', '--version'], capture_output=True, text=True, timeout=30,
                               stdin=subprocess.DEVNULL, env=environment(home))
        return p.stdout.strip() if p.returncode == 0 else 'unavailable'
    except (OSError, subprocess.TimeoutExpired):
        return 'unavailable'


def signed_in(home=None):
    """Whether agy is signed in from a private HOME, `home` or one of its own:
    `agy login --status`, which calls no model and opens no browser."""
    if home is None:
        with private_home() as made:
            return signed_in(made)
    try:
        return subprocess.run(['agy', 'login', '--status'], capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL, env=environment(home)).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def one_name(path):
    """One spelling for every name macOS itself gives an absolute path: in any
    case or Unicode form, and by way of /private or the data volume."""
    path = unicodedata.normalize('NFC', os.path.normpath('/' + path.lstrip('/')).casefold())
    return re.sub(r'^(/system/volumes/data)?(/private(?=/(var|tmp|etc)(/|$)))?', '', path)


def inside(path, parent):
    """Whether `path` is `parent` or lies in it, through any link, whether or
    not either exists."""
    path, parent = (one_name(os.path.realpath(p)) for p in (path, parent))
    return path == parent or path.startswith(parent + '/')


def runs_dir(repo):
    """The operator's directory for the runs without the skill: it exists,
    lies outside $TMPDIR, /tmp, /var/tmp, the user's own ~/.gemini and the
    repo, and doesn't hold $TMPDIR, where the runs with the skill live."""
    name, tmp = os.environ.get(RUNS_DIR), os.environ.get('TMPDIR')
    if not name:
        raise ValueError(f'{RUNS_DIR} is not set: agy\'s complete rate needs an existing directory for its runs without '
                         f'the skill, outside {OUTSIDE}')
    if not Path(name).is_absolute() or not Path(name).is_dir():
        raise ValueError(f'{RUNS_DIR}={name} is not the absolute path of an existing directory')
    for place, parent in (('$TMPDIR', tmp), ('/tmp', '/tmp'), ('/var/tmp', '/var/tmp'),
                          ('~/.gemini', Path.home() / '.gemini'), ('the repo', repo)):
        if parent and inside(name, parent):
            raise ValueError(f'{RUNS_DIR}={name} lies under {place}; name a directory outside {OUTSIDE}')
    if tmp and inside(tmp, name):
        raise ValueError(f'{RUNS_DIR}={name} holds $TMPDIR; name a directory outside {OUTSIDE}')
    if not os.access(name, os.W_OK | os.X_OK):
        raise ValueError(f'{RUNS_DIR}={name} is not writable')
    return Path(name).resolve()


def refusals(repo, complete, output=None):
    """Every reason agy can't be run here, asked before anything is written
    or billed: `complete`, whether the complete rate is among what is to
    run; `output`, the directory its files are to go to, when it's named."""
    found = []
    if not on_macos():
        found.append('agy runs on macOS only: its sign-in is measured there alone')
    # The last is made if it's missing, for a run without the skill to be
    # closed to it (codex_app.denied).
    for name, place in (('TMPDIR', os.environ.get('TMPDIR')), ('--output', output),
                        ('REVIEW_LOOP_HOME', os.environ.get('REVIEW_LOOP_HOME'))):
        if place and inside(place, Path.home() / '.gemini'):
            found.append(f"{name} lies under ~/.gemini, the user's own, where no run writes")
    if complete:
        try:
            runs_dir(repo)
        except ValueError as exc:
            found.append(str(exc))
    if not shutil.which('node'):
        found.append("node not found on PATH (an agy run's regex and tool graders are graded with it)")
    return found


def agent_file(name, main, tools, text):
    """One of a plugin's agents/<name>.md: its tools, and its instructions."""
    return (f'---\nname: {name}\ndescription: Benchmark agent.\nmainAgent: {str(main).lower()}\n'
            f'subagent: {str(not main).lower()}\ntools: [{", ".join(tools)}]\n---\n{text}\n')


def install_agents(home, agents):
    """Put agents, each {file name: text}, in a plugin in the HOME."""
    plugin = Path(home) / '.gemini' / 'config' / 'plugins' / PLUGIN
    (plugin / 'agents').mkdir(parents=True)
    (plugin / 'plugin.json').write_text(json.dumps({'name': PLUGIN, 'displayName': 'Bench', 'version': '1.0.0',
                                                    'description': 'Benchmark agents.'}) + '\n')
    for name, text in agents.items():
        (plugin / 'agents' / f'{name}.md').write_text(text)


def settings(denies=(), opens=()):
    """agy's settings for one process: sandboxed, nothing waiting for an
    approval, each directory in `denies` closed for reading and writing, and
    each path in `opens` there for commands to read and run, not to write: the
    sandbox shows them nothing of the user's home otherwise. A deny wins."""
    def rules(paths, *tools):
        paths = list(paths)
        for path in map(str, paths):
            if any(c in '()*?[]{}\n' for c in path):
                raise ValueError(f'agy has no rule for {path}: its name holds a character a rule gives a meaning')
        return [f'{tool}({path})' for path in paths for tool in tools]

    permissions = {'deny': rules(denies, 'read_file', 'write_file'), 'allow': rules(opens, 'read_file')}
    permissions = {name: value for name, value in permissions.items() if value}
    return {'toolPermission': 'proceed-in-sandbox', 'enableTerminalSandbox': True,
            **({'permissions': permissions} if permissions else {})}


def argv_for(prompt, agent, model, timeout, denies=(), folders=(), opens=()):
    return ['agy', '-p', prompt, '--agent', agent, '--sandbox', '--settings', json.dumps(settings(denies, opens)),
            '--output-format', 'stream-json', '--print-timeout', f'{timeout + MARGIN}s',
            *(part for folder in folders for part in ('--add-dir', str(folder))),
            *(['--model', model] if model else [])]


def is_step(record, index):
    """Whether a transcript's record is its step `index`, with its fields in
    the form every reader of a transcript takes them in."""
    if not isinstance(record, dict) or record.get('step_index') != index or not isinstance(record.get('created_at'), str):
        return False
    calls = record.get('tool_calls')
    return (all(isinstance(record.get(name), (str, type(None))) for name in ('model', 'content'))
            and (calls is None or isinstance(calls, list) and all(isinstance(call, dict) for call in calls)))


def load(path):
    """A transcript's steps, up to the first that is missing or can't be
    read, and why it isn't whole, else None. A run that was stopped may leave
    its last line cut short."""
    steps = []
    # Not splitlines(), which also splits at characters JSON leaves in a string.
    for number, line in enumerate(Path(path).read_text(errors='replace').split('\n'), 1):
        if not line.strip():
            continue
        try:
            step = json.loads(line)
        except json.JSONDecodeError:
            step = None
        if not is_step(step, len(steps)):
            return steps, f'line {number} of the transcript is not a record of step {len(steps)}'
        steps.append(step)
    return steps, None


def read_events(path):
    """The stream-json events of one agy process."""
    events = []
    for line in Path(path).read_text(errors='replace').split('\n'):
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            events.append(event)
    return events


def skill_files(place):
    """Every SKILL.md under `place`, through links, each folder once, but for
    a link into the user's own ~/.gemini: nothing is read there, so what it
    holds can't be said, a ValueError."""
    def followed(path):
        if inside(path, Path.home() / '.gemini'):
            raise ValueError(f"{path} leads into ~/.gemini, the user's own, which no run reads")
        return path

    seen = set()
    for folder, names, files in os.walk(followed(place), followlinks=True):
        real = os.path.realpath(folder)
        if real in seen:
            names[:] = []
            continue
        seen.add(real)
        found = [followed(Path(folder, f)) for f in files if f.lower() == 'skill.md']
        for name in names:
            followed(Path(folder, name))
        yield from found


def unlisted_skills(home):
    """The skills agy unpacked into the HOME that its exclude list doesn't
    name. The list names them by folder, whatever name a SKILL.md gives."""
    place = Path(home) / '.gemini/antigravity-cli/builtin/skills'
    return sorted({path.relative_to(place).parts[0] for path in skill_files(place)} - set(BUILTIN_SKILLS))


def collect(home, destination):
    """Copy each conversation's transcript out of the HOME: {conversation:
    its steps}, and why any of them isn't whole."""
    destination.mkdir(parents=True, exist_ok=True)
    transcripts, problems = {}, []
    for path in sorted((Path(home) / '.gemini/antigravity-cli/brain').glob('*/.system_generated/logs/transcript_full.jsonl')):
        name = path.parents[2].name
        shutil.copyfile(path, destination / f'{name}.jsonl')
        transcripts[name], problem = load(path)
        if problem:
            problems.append(f'{name}: {problem}')
    return transcripts, problems
