"""Text judge profile measured against Claude Code 2.1.314's native evaluator.

The profile is shared by every vendor. Authentication never enters
artifacts. Unsupported models/settings must not silently select another judge.
"""
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from . import agy_cli, agy_trace
from .pins import AGY_JUDGE_MODEL, BACKEND_VERSIONS, CODEX_JUDGE_EFFORT, CODEX_JUDGE_MODEL, JUDGE_CLI_VERSION
from .process import run, version

SYSTEM = ["You are a Claude agent, built on Anthropic's Claude Agent SDK.",
          'You are a strict, terse evaluation judge for coding-agent traces.']
PROFILE = {'reference': 'Claude Code 2.1.314, --judge-model haiku',
           'model': 'claude-haiku-5-5', 'system': SYSTEM, 'tools': [],
           'max_tokens': 128000, 'output_config': {'effort': 'medium'},
           'thinking': 'omitted (native mechanical disabled)', 'temperature': 'omitted',
           'votes': 3, 'decision': 'strict majority',
           'pass_parser': r'\bPASS\b present and \bFAIL\b absent, case-insensitive',
           'trace_limit': 'first 12 and last 12 messages when length > 24',
           'text_limit': 'first 80000 and last 20000 UTF-16 code units when length > 100000'}

CLI_CONTEXT = ('Claude Code adds environment, model identity and date context. '
               'This transport retains the native criterion and judge instructions, '
               'but its complete request is not byte-identical to the native internal judge.')


# A Codex follow rate's own judge: the native profile's criterion, prompt, three
# votes and majority, asked of a pinned Codex model through the app-server.
# Not byte-identical to Claude's judge: another model, its own instructions
# around the system line, and no max_tokens or thinking settings to match.
CODEX_PROFILE = {'reference': f"Codex CLI {BACKEND_VERSIONS['codex'].split()[-1]} app-server, the native profile's prompt",
                 'model': CODEX_JUDGE_MODEL, 'reasoning_effort': CODEX_JUDGE_EFFORT,
                 'system': [SYSTEM[-1]], 'tools': [], 'sandbox': 'read-only',
                 'votes': 3, 'decision': 'strict majority', 'pass_parser': PROFILE['pass_parser'],
                 'text_limit': PROFILE['text_limit'], 'trace_limit': PROFILE['trace_limit'], 'transport': 'codex', 'engine': 'codex app-server',
                 'cli_version': BACKEND_VERSIONS['codex'],
                 'additional_context': ('Codex adds its own base instructions and environment context; '
                                        'the criterion, prompt and vote rule are the native profile\'s.')}


# An agy follow rate's own judge: the same criterion, prompt, votes and
# majority, asked of a pinned Gemini model through `agy -p`. The system line
# stands in place of agy's own instructions, as its agent's text.
AGY_PROFILE = {'reference': f"Antigravity CLI {BACKEND_VERSIONS['agy']}, the native profile's prompt",
               'model': AGY_JUDGE_MODEL, 'system': [SYSTEM[-1]], 'tools': [], 'sandbox': True,
               'votes': 3, 'decision': 'strict majority', 'pass_parser': PROFILE['pass_parser'],
               'text_limit': PROFILE['text_limit'], 'trace_limit': PROFILE['trace_limit'],
               'transport': 'agy', 'engine': 'agy -p', 'cli_version': BACKEND_VERSIONS['agy'],
               'additional_context': ('agy adds its own environment context and one tool it always gives, '
                                      'manage_task, which no vote may call; the criterion, prompt and vote rule '
                                      'are the native profile\'s.')}


def profile(transport='claude-cli'):
    """The judge of an llm grader: Claude Code's, reached through `claude -p`
    (a Claude run's delivery graders), or Codex's or agy's, each on its
    pinned model."""
    if transport == 'codex':
        return dict(CODEX_PROFILE)
    if transport == 'agy':
        return dict(AGY_PROFILE)
    if transport != 'claude-cli':
        raise ValueError(f'Unknown judge transport: {transport}')
    return {**PROFILE, 'transport': transport, 'engine': 'claude -p',
            'cli_version': JUDGE_CLI_VERSION, 'additional_context': CLI_CONTEXT}


class CLIJudge:
    """Three independent, tool-free CLI calls can use an existing subscription.

    The CLI owns authentication. No credential is read, copied or exported here.
    Its ambient context is disclosed separately from the retained judge profile.
    """

    def __init__(self, output):
        self.output = output
        self.profile = profile('claude-cli')
        self.votes = 0
        self.argv = ['claude', '-p', '--model', self.profile['model'], '--effort', 'medium',
                     '--thinking', 'disabled', '--tools', '', '--setting-sources', '',
                     '--disable-slash-commands', '--strict-mcp-config', '--mcp-config',
                     '{"mcpServers":{}}', '--no-session-persistence', '--max-turns', '1',
                     '--system-prompt', SYSTEM[-1], '--output-format', 'json']
        self.overrides = {'CLAUDE_CODE_DISABLE_THINKING': '1',
                          'CLAUDE_CODE_DISABLE_ATTACHMENTS': '1',
                          'CLAUDE_CODE_DISABLE_NONSTREAMING_FALLBACK': '1',
                          'DISABLE_PROMPT_CACHING': '1',
                          'CLAUDE_CODE_MAX_OUTPUT_TOKENS': str(PROFILE['max_tokens'])}

    def request(self, text):
        return {'kind': 'claude-cli', 'argv': self.argv, 'stdin': text,
                'environment_overrides': self.overrides, 'artifact_directory': str(self.output),
                'additional_context': self.profile['additional_context']}

    def __call__(self, text):
        if version('claude') != self.profile['cli_version']:
            raise ValueError(f'Claude CLI judge requires the measured version {JUDGE_CLI_VERSION}')
        self.votes += 1
        dest = self.output / f'vote-{self.votes}'
        cwd = dest / 'workdir'
        cwd.mkdir(parents=True)
        env = dict(os.environ, **self.overrides)
        proc = run(self.argv, cwd, dest / 'process', 180, env, text)
        (dest / 'request.json').write_text(json.dumps(self.request(text), indent=2) + '\n')
        if proc['returncode'] or proc['timeout']:
            raise ValueError(f'Claude CLI judge failed; see {dest / "process"}')
        result = json.loads(Path(proc['stdout']).read_text())
        if not isinstance(result, dict):
            raise ValueError(f'Claude CLI judge response is not an object; see {dest / "process"}')
        models = result.get('modelUsage', {})
        if (result.get('is_error') is not False or result.get('subtype') != 'success' or
                result.get('stop_reason') != 'end_turn' or result.get('num_turns') != 1 or
                result.get('permission_denials') or not isinstance(models, dict) or
                set(models) != {self.profile['model']} or not isinstance(models[self.profile['model']], dict) or
                models[self.profile['model']].get('canonicalModel') != self.profile['model'] or
                models[self.profile['model']].get('provider') != 'firstParty' or
                models[self.profile['model']].get('maxOutputTokens') != self.profile['max_tokens'] or
                type(models[self.profile['model']].get('thinkingTokens')) is not int or
                models[self.profile['model']]['thinkingTokens'] < 0 or
                not isinstance(result.get('result'), str)):
            raise ValueError(f'Claude CLI judge response incomplete or model changed; see {dest / "process"}')
        # Usage is not the request's thinking setting. The pinned CLI has
        # returned positive thinkingTokens with the unchanged disabled/omitted
        # request profile. Preserve that measured usage instead of discarding
        # a completed vote solely because the counter is nonzero.
        return {'text': result['result'], 'model': self.profile['model'],
                'process': proc, 'cli_result': result}


class CodexJudge:
    """Three independent votes, each a fresh Codex app-server thread with no
    tools of its own, read-only, in an empty directory, its own CODEX_HOME.

    Codex owns authentication: auth.json is copied into the private home, as
    the execution adapter does, never read or written to an artifact.
    """

    def __init__(self, output):
        self.output = output
        self.profile = profile('codex')
        self.votes = 0

    def params(self):
        return {'model': self.profile['model'], 'approvalPolicy': 'never', 'sandbox': 'read-only',
                'dynamicTools': [], 'developerInstructions': SYSTEM[-1],
                'config': {'model_reasoning_effort': self.profile['reasoning_effort'],
                           'features.multi_agent': False, 'features.apps': False,
                           'features.hooks': False, 'web_search': 'disabled'}}

    def request(self, text):
        return {'kind': 'codex', 'thread': self.params(), 'input': text, 'artifact_directory': str(self.output),
                'additional_context': self.profile['additional_context']}

    def __call__(self, text):
        from .app_server import AppServer, ProtocolError
        if version('codex') != self.profile['cli_version']:
            raise ValueError(f"Codex judge requires the measured version {self.profile['cli_version']}")
        self.votes += 1
        dest = self.output / f'vote-{self.votes}'
        cwd = dest / 'workdir'
        cwd.mkdir(parents=True)
        (dest / 'request.json').write_text(json.dumps(self.request(text), indent=2) + '\n')

        def no_tools(request):
            raise ProtocolError('The judge has no tools: ' + str(request.get('tool')))

        auth_home = Path(os.environ.get('CODEX_HOME', str(Path.home() / '.codex')))
        try:
            with tempfile.TemporaryDirectory(prefix='skills-judge-auth-') as private:
                if (auth_home / 'auth.json').is_file():
                    shutil.copyfile(auth_home / 'auth.json', Path(private) / 'auth.json')
                    (Path(private) / 'auth.json').chmod(0o600)
                env = {k: v for k, v in os.environ.items() if not k.startswith('CODEX_')}
                env['CODEX_HOME'] = private
                argv = ['codex', 'app-server', '--stdio', '-c', 'features.multi_agent=false',
                        '-c', 'features.apps=false']
                with AppServer(argv, cwd, dest / 'transport', env, 180, no_tools) as server:
                    server.initialize()
                    started = server.start_thread({**self.params(), 'cwd': str(cwd)})
                    if started.get('model') != self.profile['model']:
                        raise ValueError(f'Codex judge model changed; see {dest / "transport"}')
                    thread = started['thread']['id']
                    turn = server.turn(thread, text)
                    with server.condition:
                        items = [p['item'] for method, p in server.notifications
                                 if method == 'item/completed' and p.get('threadId') == thread
                                 and p.get('turnId') == turn['id']]
                    if any(i.get('type') not in ('userMessage', 'agentMessage', 'reasoning') for i in items):
                        raise ValueError(f'Codex judge used a tool; see {dest / "transport"}')
                    answers = [i.get('text') for i in items if i.get('type') == 'agentMessage'
                               and i.get('phase') == 'final_answer']
        except (ProtocolError, TimeoutError) as exc:
            raise ValueError(f'Codex judge failed: {exc}; see {dest / "transport"}') from None
        if len(answers) != 1 or not isinstance(answers[0], str):
            raise ValueError(f'Codex judge gave no single final answer; see {dest / "transport"}')
        return {'text': answers[0], 'model': self.profile['model']}


class AgyJudge:
    """Three independent votes, each a fresh agy conversation with no tools
    of its own, in an empty directory and a private HOME that the vote
    doesn't outlive. Its transcript says which model answered, and that it
    called nothing."""

    TIMEOUT = 600  # agy retries a busy server by itself, for minutes
    AGENT = 'bench-judge'

    def __init__(self, output):
        self.output = output
        self.profile = profile('agy')
        self.votes = 0

    def argv(self, text):
        return agy_cli.argv_for(text, self.AGENT, self.profile['model'], self.TIMEOUT)

    def request(self, text):
        return {'kind': 'agy', 'argv': self.argv(text), 'artifact_directory': str(self.output),
                'additional_context': self.profile['additional_context']}

    def __call__(self, text):
        if agy_cli.version() != self.profile['cli_version']:
            raise ValueError(f"agy judge requires the measured version {self.profile['cli_version']}")
        self.votes += 1
        dest = (self.output / f'vote-{self.votes}').resolve()
        cwd, scratch, home = dest / 'workdir', dest / 'tmp', dest / 'home'
        cwd.mkdir(parents=True), scratch.mkdir()
        (dest / 'request.json').write_text(json.dumps(self.request(text), indent=2) + '\n')
        try:
            agy_cli.make_home(home)
            agy_cli.install_agents(home, {self.AGENT: agy_cli.agent_file(self.AGENT, True, [], SYSTEM[-1])})
            if not agy_cli.signed_in(home):
                raise ValueError('agy judge is not signed in (`agy login --status` failed)')
            proc = run(self.argv(text), cwd, dest / 'process', self.TIMEOUT, agy_cli.environment(home, scratch))
            transcripts, problems = agy_cli.collect(home, dest / 'transcripts')
            unlisted = agy_cli.unlisted_skills(home)
        finally:
            agy_cli.remove_home(home)
        result = next((e.get('result') for e in reversed(agy_cli.read_events(proc['stdout']))
                       if e.get('event') == 'result'), None)
        if proc['timeout'] or not isinstance(result, dict) or result.get('status') != 'SUCCESS':
            raise ValueError(f'agy judge failed; see {dest / "process"}')
        if unlisted:
            raise ValueError('agy judge held built-in skills its exclude list does not name: ' + ', '.join(unlisted))
        if problems or len(transcripts) != 1:
            raise ValueError(f'agy judge left no single whole transcript; see {dest / "transcripts"}')
        steps = next(iter(transcripts.values()))
        calls = agy_trace.model_calls(steps)
        if not calls or any(s.get('model') != self.profile['model'] for s in calls):
            raise ValueError(f'agy judge model changed; see {dest / "transcripts"}')
        if any(s.get('tool_calls') for s in calls) or any(
                s.get('type') not in ('USER_INPUT', 'PLANNER_RESPONSE', 'ERROR_MESSAGE') for s in steps):
            raise ValueError(f'agy judge used a tool; see {dest / "transcripts"}')
        answer = agy_trace.final_text(steps)
        if answer is None or sum(bool((s.get('content') or '').strip()) for s in calls) != 1:
            raise ValueError(f'agy judge gave no single answer; see {dest / "transcripts"}')
        return {'text': answer, 'model': self.profile['model']}


def truncate(text):
    raw = text.encode('utf-16-le', errors='surrogatepass')
    size = len(raw) // 2
    if size <= 100000:
        return text
    return (raw[:160000].decode('utf-16-le', errors='surrogatepass') +
            f'\n[…{size - 100000} chars elided…]\n' +
            raw[-40000:].decode('utf-16-le', errors='surrogatepass'))


def prompt(criteria, focus, evidence):
    label = f"file {focus['path']}" if isinstance(focus, dict) else focus
    text = evidence
    if not text and focus == 'files':
        text = '(no file changes)'
    return (f'You are grading the output of a coding agent against a criterion.\n\nCriterion:\n{criteria}'
            f'\n\n\nAgent output ({label}):\n{truncate(text)}'
            '\n\n\nRespond with exactly one word: PASS or FAIL.')


def request_body(text):
    """The request the native judge sends, for a transport that names none."""
    return {'model': PROFILE['model'], 'system': [{'type': 'text', 'text': t} for t in SYSTEM],
            'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': text}]}],
            'tools': [], 'max_tokens': PROFILE['max_tokens'],
            'output_config': PROFILE['output_config'], 'stream': True}


def grade(criteria, focus, evidence, transport):
    """Three votes of `transport` on the native prompt; a strict majority wins."""
    text = prompt(criteria, focus, evidence)
    settings = getattr(transport, 'profile', PROFILE)
    request = getattr(transport, 'request', request_body)(text)
    responses = []
    for _ in range(3):
        try:
            responses.append(transport(text))
        except (ValueError, OSError) as exc:
            return {'passed': None, 'unavailable': str(exc), 'judge': settings,
                    'request': request, 'responses': responses, 'evidence_text': evidence}
    votes = [bool(re.search(r'\bPASS\b', r['text'], re.I)) and
             not bool(re.search(r'\bFAIL\b', r['text'], re.I)) for r in responses]
    return {'passed': sum(votes) > 1, 'judge': settings, 'request': request,
            'responses': responses, 'votes': votes, 'evidence_text': evidence}
