"""Text judge profile measured against Claude Code 2.1.314's native evaluator.

The profile is shared by both backend selections. Authentication never enters
artifacts. Unsupported models/settings must not silently select another judge.
"""
import json
import os
import re
import shutil
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from .pins import BACKEND_VERSIONS, CODEX_JUDGE_EFFORT, CODEX_JUDGE_MODEL, JUDGE_CLI_VERSION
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


# A Codex period's own judge: the native profile's criterion, prompt, three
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


def profile(transport='api', scoring='native'):
    if transport == 'codex':
        if scoring != 'native':
            raise ValueError('The Codex judge runs the native profile only')
        return dict(CODEX_PROFILE)
    result = {**PROFILE, 'transport': transport,
            'engine': 'claude -p' if transport == 'claude-cli' else 'Anthropic Messages API',
            **({'cli_version': JUDGE_CLI_VERSION, 'additional_context': CLI_CONTEXT}
               if transport == 'claude-cli' else {})}
    if scoring in ('evidence-v1', 'evidence-v2'):
        from .structured_judge import SETTINGS, SETTINGS_V2
        result.update(SETTINGS_V2 if scoring == 'evidence-v2' else SETTINGS)
        if transport == 'claude-cli':
            result['additional_context'] = ('Claude Code adds environment, model identity and date context; '
                                            f'{scoring} uses its own criterion/evidence protocol, not native scoring.')
    elif scoring != 'native':
        raise ValueError('Unknown judge profile')
    return result


class CLIJudge:
    """Three independent, tool-free CLI calls can use an existing subscription.

    The CLI owns authentication. No credential is read, copied or exported here.
    Its ambient context is disclosed separately from the retained judge profile.
    """

    def __init__(self, output, scoring='native'):
        self.output = output
        self.profile = profile('claude-cli', scoring)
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

    def __init__(self, output, scoring='native'):
        self.output = output
        self.profile = profile('codex', scoring)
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


class APIJudge:
    def __init__(self, scoring):
        self.scoring = scoring
        self.profile = profile('api', scoring)

    def request(self, text):
        return request_body(text, self.scoring)

    def __call__(self, text):
        return call(text, self.scoring)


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


def request_body(text, scoring='native'):
    settings = profile(scoring=scoring)
    return {'model': settings['model'], 'system': [{'type': 'text', 'text': t} for t in SYSTEM],
            'messages': [{'role': 'user', 'content': [{'type': 'text', 'text': text}]}],
            'tools': [], 'max_tokens': PROFILE['max_tokens'],
            'output_config': PROFILE['output_config'], 'stream': True}


def call(text, scoring='native'):
    settings = profile(scoring=scoring)
    key = os.environ.get('ANTHROPIC_API_KEY')
    if not key:
        raise ValueError('Codex LLM grading needs ANTHROPIC_API_KEY for the pinned Claude judge; no backend-model fallback')
    # API credentials go only to Anthropic, never to a case-controlled URL.
    request = urllib.request.Request('https://api.anthropic.com/v1/messages',
                                    data=json.dumps(request_body(text, scoring)).encode(),
                                    headers={'x-api-key': key, 'anthropic-version': '2023-06-01',
                                             'content-type': 'application/json'})
    chunks, model, ended, stop_reason = [], None, False, None
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            for line in response:
                if not line.startswith(b'data: '):
                    continue
                event = json.loads(line[6:])
                if event['type'] == 'error':
                    raise ValueError('Judge API returned an error')
                if event['type'] == 'message_start':
                    model = event['message']['model']
                if event['type'] == 'content_block_delta' and event['delta']['type'] == 'text_delta':
                    chunks.append(event['delta']['text'])
                if event['type'] == 'message_delta':
                    stop_reason = event['delta'].get('stop_reason', stop_reason)
                if event['type'] == 'message_stop':
                    ended = True
    except urllib.error.HTTPError as exc:
        raise ValueError(f'Judge API HTTP {exc.code}') from None
    if not ended or model != settings['model'] or stop_reason != 'end_turn':
        raise ValueError('Judge response incomplete or model differs from pinned profile')
    return {'text': ''.join(chunks), 'model': model}


def grade(criteria, focus, evidence, transport=call, scoring='native', task_prompt=None, artifacts=None):
    if scoring in ('evidence-v1', 'evidence-v2'):
        from .structured_judge import grade as structured_grade
        if transport is call:
            transport = APIJudge(scoring)
        return structured_grade(criteria, focus, evidence, transport, task_prompt, scoring, artifacts)
    if scoring != 'native':
        raise ValueError('Unknown judge profile')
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
