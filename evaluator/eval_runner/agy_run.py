"""Both rates' Antigravity CLI runs: `agy -p` in a private HOME, its evidence
read from the transcripts it leaves there.

Every run gets a fixture built by the case's scaffold, a HOME (agy_cli.py), a
TMPDIR of its own, and agents of its own in place of agy's: a short neutral
text, and only the tools a run may have. Only a custom agent removes
`search_web`, which runs on Google's side, where no sandbox or rule reaches
it. Where the case allows Agent, a second agent is the one the first may
start. agy's sandbox is on, so commands write only in the project and the
run's TMPDIR (and /tmp, unless closed) and have no network; a call that would
need approval is refused, never waited on. agy_hook.py counts the root's model
calls, stops the run at the case's max_turns, refuses a web search and any
subagent but the run's own, and runs the case's Stop hook. agy goes on when a
hook fails, so a run that got past those refusals is unable.

With the skill, and in the follow rate, the HOME holds a copy of each of the
case's skills, as install.sh installs it, at ~/.agents/skills/<name>, and the
run is sent prompt.md as written: agy expands its leading /<skill> itself.

Without the skill it is sent baseline-prompt.md, with no skill and no hook,
and every place a copy of a skill is known to lie is closed to its file tools
and its commands, a child's too: the ones codex_app.denied closes, $TMPDIR and
/tmp among them, and the user's own agy folders. agy can't open a directory
inside a closed one, so the run lives in one the operator names
(agy_cli.RUNS_DIR), and its project and TMPDIR are moved to the evaluator's
output when it ends.
"""
import contextlib
import json
import os
import secrets
import shutil
import sys
import tempfile
import time
from pathlib import Path
from shlex import quote

from . import agy_cli, agy_trace, outcome
from .agy_cli import agent_file, argv_for, collect, install_agents, read_events
from .agy_hook import TIMEOUT, refusal
from .claude_direct import as_installed
from .codex_app import build_fixture, check_settings, denied, selected_skills, skill_names, unable_run
from .core import front, summarize_run
from .delivery import attach
from .evidence import grade
from .files import created, snapshot
from .judge import AgyJudge, profile
from .plugin_hooks import copy_plugins, selected_hooks, verify_copies
from .process import run
from .usage import agy_usage

RUNTIME = 'agy -p'
AGENT, CHILD = 'bench', 'bench-sub'
TEXT = "You are a coding agent working in the user's repository."
DELEGATE = f'To start a subagent, call invoke_subagent with TypeName {CHILD}.'
ANSWER = ('Another agent started you with a task. When you are done, send it your complete answer '
          'in one send_message call.')
TOOLS = ['read_file', 'edit_file', 'write_file', 'run_command']
# The tool calls agy_hook.py checks before they are made.
PRE_TOOL = 'invoke_subagent|search_web'
# The folders of the user's own HOME agy loads skills from, beside
# ~/.agents/skills, which codex_app.denied closes.
USER_PLACES = ('.gemini/skills', '.gemini/config/skills', '.gemini/antigravity-cli/skills', '.gemini/config/plugins')


def run_agents(allow_agent):
    """A run's agents: the same text on both sides of a case. The child can't
    start one of its own, and the hook refuses the root any other subagent:
    agy's own have tools these lack, web search among them."""
    if not allow_agent:
        return {AGENT: agent_file(AGENT, True, TOOLS, TEXT)}
    return {AGENT: agent_file(AGENT, True, [*TOOLS, 'invoke_subagent', 'send_message'], f'{TEXT}\n{DELEGATE}'),
            CHILD: agent_file(CHILD, False, [*TOOLS, 'send_message'], f'{TEXT}\n{ANSWER}')}


def install_hook(home, root, max_turns, groups):
    """agy_hook.py on its three events of the HOME's hooks.json, with the
    case's Stop command, when it has one. Its config, and the log's path."""
    handler = groups[0]['hooks'][0] if groups else None
    folder = Path(home) / '.gemini' / 'bench'
    folder.mkdir()
    config = {'log': str(folder / 'hook.jsonl'), 'max_turns': max_turns, 'subagent': CHILD, 'hook': handler}
    (folder / 'hook.json').write_text(json.dumps(config, indent=2) + '\n')
    (root / 'hook.json').write_text(json.dumps(config, indent=2) + '\n')
    command = ' '.join(quote(str(part)) for part in (
        sys.executable, '-I', Path(__file__).with_name('agy_hook.py'), folder / 'hook.json'))
    # agy gives up on a hook after 30 seconds unless told: longer than the
    # case's own command is given.
    entry = [{'type': 'command', 'command': command, 'timeout': ((handler or {}).get('timeout') or TIMEOUT) + 30}]
    (Path(home) / '.gemini' / 'config' / 'hooks.json').write_text(
        json.dumps({agy_cli.PLUGIN: {'PreInvocation': entry, 'Stop': entry, 'PreToolUse': [
            {'matcher': PRE_TOOL, 'hooks': entry}]}}, indent=2) + '\n')
    return Path(config['log'])


def skills_in_reach(project, names):
    """The case's skills agy would load from the project or a folder above
    it, up to the repo root: in .agents/skills, or a plugin in
    .agents/plugins."""
    found = []
    for folder in (project, *project.parents):
        for place in (folder / '.agents' / 'skills', folder / '.agents' / 'plugins'):
            for path in agy_cli.skill_files(place):
                try:
                    name = front(path)[0].get('name')
                except Exception:  # whatever it holds, agy may still load it by its folder's name
                    name = None
                if name in names or names & set(path.relative_to(place).parts[:-1]):
                    found.append(str(path))
        if (folder / '.git').exists():
            break
    return found


def move(source, destination):
    """Move a directory the run left, to another filesystem too; what can't
    be copied there, a socket say, is left out."""
    try:
        os.rename(source, destination)
    except OSError:
        with contextlib.suppress(shutil.Error):
            shutil.copytree(source, destination, symlinks=True)
        agy_cli.remove_tree(source)


def tools():
    """The programs the cases need that may be installed under the user's
    home, where README's steps put them."""
    found = shutil.which('ast-grep')
    return sorted({os.path.abspath(found), os.path.realpath(found)}) if found else []


def strayed(transcripts):
    """The calls of the run the hook refuses that aren't seen to fail, by
    name: agy lets a call through when a hook of its fails."""
    found = []
    for steps in transcripts.values():
        waiting = []
        for step in steps:
            if step.get('type') == 'PLANNER_RESPONSE':
                found += waiting
                waiting = list(step.get('tool_calls') or [])
            elif step.get('type') == 'GENERIC' and waiting:
                call = waiting.pop(0)
                if step.get('status') != 'ERROR':
                    found.append(call)
        found += waiting
    return sorted({str(c.get('name')) for c in found if refusal(CHILD, c)})


def unfinished(events, root_steps, records):
    """Why a run whose agy ended says nothing of the model, else None: agy
    never started or never reported an end, or the server or the quota ended
    it. A retried server error is no fault of the run, and a transcript cut
    short may stop at one, so the error a transcript ends on counts only
    where the hook saw no end of the root's own after its last model call."""
    if not any(e.get('event') == 'init' for e in events):
        return 'agy started no conversation'
    result = next((e['result'] for e in reversed(events) if e.get('event') == 'result'
                   and isinstance(e.get('result'), dict)), None)
    if result is None:
        return 'agy ended without reporting an end'
    if result.get('status') != 'SUCCESS':
        return f"agy ended the run as {result.get('status')}: {result.get('error') or result.get('finished_reason') or 'no reason given'}"
    last = next((r for r in reversed(records) if r['event'] in ('PreInvocation', 'Stop') and r['root']), {})
    stop = last['payload'] if last.get('event') == 'Stop' else {}
    if stop.get('error') or stop.get('terminationReason') in ('ERROR', 'USER_CANCELED'):
        return f"agy ended the run by {stop.get('terminationReason')}: {stop.get('error') or 'no error given'}"
    if not last.get('real_end') and root_steps and root_steps[-1].get('type') == 'ERROR_MESSAGE':
        return f"The server ended the run: {root_steps[-1].get('error')}"
    return None


def one_run(case, repo, output, number, model, complete=False, side=None):
    """The case's run `number`, from 1, on agy: the follow rate's (complete
    False), or one of the complete rate's on `side` ('without', the default,
    or 'with'). Every file it keeps lies under output/run-<number>, output
    being the case's directory, or its side's."""
    if complete and side is None:
        side = 'without'
    if side is not None and (not complete or side not in ('without', 'with')):
        raise ValueError(f'No complete rate side {side!r}')
    skilled = side != 'without'
    root = (output / f'run-{number}').resolve()
    started = time.monotonic()
    max_turns = case['settings'].get('max_turns', 20)
    timeout = case['settings'].get('timeout_seconds', 600)
    record = {'execution_model': None, 'usage': None, 'duration_seconds': None, 'runtime': RUNTIME,
              'process': str(root / 'process'), 'turn_limit': {'max_turns': max_turns, 'root_model_calls': None,
                                                              'stopped': False}}

    def unable(reason):
        record['duration_seconds'] = round(time.monotonic() - started, 3)
        return unable_run(case, complete, reason, **record)

    place = home = None
    try:
        # A run off macOS, or without the operator's directory, is stopped
        # before it: agy_cli.refusals, in runner.main.
        selected, hooks = (selected_skills(case), selected_hooks(case)) if skilled else ({}, [])
        check_settings(case, complete)
        root.mkdir(parents=True)
        place = root if skilled else Path(tempfile.mkdtemp(prefix='agy-run-', dir=agy_cli.runs_dir(repo)))
        denies = [] if skilled else denied(
            case, output, Path(os.environ.get('CODEX_HOME') or Path.home() / '.codex'),
            [Path.home() / folder for folder in USER_PLACES])
        if any(agy_cli.inside(place, path) for path in denies):
            raise ValueError(f'{agy_cli.RUNS_DIR} lies where a run without the skill is closed')
        project, scratch = place / 'project', place / 'tmp'
        project.mkdir(), scratch.mkdir()
        build_fixture(case, root, project)
        if not skilled and (found := skills_in_reach(project, skill_names(case))):
            raise ValueError('agy would load the case\'s skills for a run without the skill: ' + '; '.join(found))
        home = place / 'home'
        agy_cli.make_home(home)
        allow_agent = 'Agent' in case['settings'].get('allowed_tools', [])
        install_agents(home, run_agents(allow_agent))
        installed = home / '.agents' / 'skills'
        for name, path in selected.items():
            shutil.copytree(path, installed / name, ignore=as_installed(path))
        skills = {name: (str(installed / name / 'SKILL.md'), (path / 'SKILL.md').read_text())
                  for name, path in selected.items()}
        groups, sources = copy_plugins(hooks, root)
        log = install_hook(home, root, max_turns, groups)
        if not agy_cli.signed_in(home):
            raise ValueError('agy is not signed in (`agy login --status` failed); run `agy login`')
        prompt = case['prompt'] if skilled else case['baseline_prompt']
        (root / 'prompt.txt').write_text(prompt)
        before = None if complete else snapshot(project)
        env = agy_cli.environment(home, scratch)
        token = secrets.token_hex(32)
        env['DISTILL_LOOP_CAPTURE_TOKEN'] = token
        try:
            # A skill runs its own scripts, so its commands must see it.
            opens = [*([installed] if selected else []), *tools()]
            process = run(argv_for(prompt, AGENT, model, timeout, denies, [scratch], opens), project, root / 'process',
                          timeout, env)
        finally:
            transcripts, problems = collect(home, root / 'transcripts')
            (root / 'hook.jsonl').write_bytes(log.read_bytes() if log.is_file() else b'')
        records = read_events(root / 'hook.jsonl')
        if len(records) != len((root / 'hook.jsonl').read_bytes().splitlines()):
            problems.append('A line of the hook\'s log is not a record')
        events = read_events(process['stdout'])
        init = next((e for e in events if e.get('event') == 'init'), {})
        root_id = init.get('conversation_id')
        record['usage'] = agy_usage(transcripts.values())
        evidence = agy_trace.transform(
            {root_id: transcripts[root_id], **transcripts} if root_id in transcripts else transcripts, problems, root_id,
            skills, records, bool(hooks), project, max_turns)
        named = agy_trace.models(transcripts)
        record['execution_model'] = ', '.join(map(str, named)) or None
        record.update(turn_limit=evidence['turn_limit'], retries=len(evidence['retries']),
                      evidence_path=str(root / 'evidence.json'))
        (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
        if process['timeout']:
            return unable(f'Timed out after {timeout} seconds')
        if (reason := unfinished(events, transcripts.get(root_id), records)):
            return unable(f"{reason} (exit {process['returncode']}); see {root / 'process'}")
        if (unlisted := agy_cli.unlisted_skills(home)):
            return unable('agy holds built-in skills its exclude list does not name: ' + ', '.join(unlisted))
        if (strays := strayed(transcripts)):
            return unable('The run got past its own tools, to a web search or another subagent: ' + ', '.join(strays))
        invoked = prompt.split(None, 1)[0][1:] if prompt.startswith('/') else None
        if invoked in selected and {'name': invoked, 'type': 'skill'} not in (
                (init.get('init') or {}).get('expanded_commands') or []):
            return unable(f'agy did not expand the prompt\'s /{invoked}')
        if complete:
            checked = outcome.check(project, case['post_check'], root / 'outcome', evidence['last_message'])
            record['duration_seconds'] = round(time.monotonic() - started, 3)
            return {'status': checked['status'], 'outcome': checked, **record}
        if hooks:
            verify_copies({'config': {'hooks': {'Stop': groups}}, 'sources': sources}, hooks)
        evidence['created_files'] = created(before, snapshot(project))
        evidence['delivery_capture_token'] = token
        evidence['delivery_capture_root'] = str(project)
        attach(case, evidence, project)
        (root / 'evidence.json').write_text(json.dumps(evidence, indent=2) + '\n')
        judgments = [grade(g, evidence, project, AgyJudge(root / 'judges' / g['name'])) for g in case['graders']]
        record.update(duration_seconds=round(time.monotonic() - started, 3), model_turns=evidence['model_calls'],
                      root_model_turns=evidence['root_model_calls'])
        return {**summarize_run(judgments, None if evidence['complete'] else '; '.join(evidence['limitations'])), **record}
    except (ValueError, OSError) as exc:
        return unable(str(exc))
    finally:
        # The HOME never outlives the run, and nothing is left where a run
        # without the skill lived: what it left goes where every run's is.
        if home is not None:
            agy_cli.remove_home(home)
        if place is not None and place != root:
            for name in ('project', 'tmp'):
                if (place / name).exists():
                    move(place / name, root / name)
            agy_cli.remove_tree(place)


def fields(runs, complete=False):
    """A case's record's fields beside its runs, or its side's: each run's
    execution model, in run order, the follow rate's judge (none in the
    complete rate) and the runtime."""
    return {'execution_model': [r.get('execution_model') for r in runs],
            'judge': None if complete else profile('agy'), 'runtime': RUNTIME}
