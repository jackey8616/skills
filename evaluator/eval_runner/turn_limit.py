"""A case's max_turns on a Codex run, kept while the run goes.

Claude Code runs a case with `--max-turns N`: after its Nth model response's
tool calls have run, it sends no further model request and ends the run. A
Codex app-server takes no turn limit, so the evaluator counts the root
thread's model responses as they end and stops the turn with `turn/interrupt`
at the same point: once every tool call the Nth root response asked for has
its output, or, when that response asked for none, at the first sign the
turn goes on, a Stop hook's `blocked` completion. An Agent child thread's
responses don't count, as a Claude Code subagent's don't. A suite case's
turns, each a further turn on the root thread, each get their own count, as
each Claude Code turn gets its own `--max-turns`: a fresh TurnLimit a turn
while it goes, and a replay of that turn's messages alone afterwards.

A tool call is what a response asks for: an `exec` code cell, or a `wait`,
`request_user_input_async` or `clock.sleep` call. It has ended when its
output reaches the model, as a Claude Code call ends at its tool_result. An
`exec` cell that yields returns its output while it still runs ("Script
running with cell ID …"), and may start operations after it.

After the stop and before the turn ends (its `turn/completed`, which is when
the interrupt has taken effect), an operation that starts is traced to the
one cell that may have started it: a cell with no output yet, or one that
yielded and that no `wait` call has since seen finish. Traced to a cell of the (N+1)th or a later response, or to no single
cell, it is late: a tool call after the limit started before the run stopped,
and the run is unable. Traced to a yielded cell of the Nth or an earlier
response, it isn't.

The same object watches the wire while the run goes (AppServer feeds it each
message it receives) and judges it afterwards, replayed from wire.jsonl.
"""
import json
import re

YIELDED = 'Script running with cell ID'
OPERATIONS = ('commandExecution', 'dynamicToolCall', 'fileChange', 'mcpToolCall')
CALLS = ('custom_tool_call', 'function_call')
OUTPUTS = ('custom_tool_call_output', 'function_call_output')


def output_text(output):
    """The text of a call's output, a string or a list of text items."""
    if isinstance(output, str):
        return output
    if isinstance(output, list):
        return ''.join(i.get('text', '') for i in output if isinstance(i, dict))
    return ''


class TurnLimit:
    def __init__(self, root_id, max_turns, turn_id=None):
        self.root, self.max, self.turn = root_id, max_turns, turn_id
        self.responses = 0
        self.current = []
        self.calls = {}
        self.limit_calls = None
        self.due = False
        self.ended = False
        self.started = set()
        self.late = []
        self.yielded = []

    def observe(self, message):
        """Read one message the app-server sent, in the order it sent them."""
        if not isinstance(message, dict):
            return
        method, params = message.get('method'), message.get('params')
        if not isinstance(params, dict) or params.get('threadId') != self.root or self.ended:
            return
        turn = params.get('turnId') or (params['turn'].get('id') if isinstance(params.get('turn'), dict) else None)
        if self.turn is not None and turn is not None and turn != self.turn:
            return
        if method == 'rawResponseItem/completed':
            item = params.get('item') or {}
            kind = item.get('type')
            if kind in CALLS:
                self.calls[item.get('call_id')] = {
                    'response': self.responses + 1, 'exec': kind == 'custom_tool_call' and item.get('name') == 'exec',
                    'ended': False, 'yielded': False, 'cell': None, 'waits_on': self._waits_on(item)}
                self.current.append(item.get('call_id'))
            elif kind in OUTPUTS and item.get('call_id') in self.calls:
                call = self.calls[item['call_id']]
                call['ended'] = True
                text = output_text(item.get('output'))
                running = text.startswith(YIELDED)
                if call['exec']:
                    call['yielded'] = running
                    call['cell'] = re.match(re.escape(YIELDED) + r' (\S+)', text)[1] if running else None
                elif call['waits_on'] is not None and not running:
                    # A wait that saw its cell finish: that cell starts nothing more.
                    for cell in self.calls.values():
                        if cell['exec'] and cell['yielded'] and cell['cell'] == call['waits_on']:
                            cell['yielded'] = False
                self._check()
        elif method == 'rawResponse/completed':
            self.responses += 1
            if self.responses == self.max:
                self.limit_calls = list(self.current)
            self.current = []
            self._check()
        elif method == 'hook/completed':
            run = params.get('run') or {}
            if self.limit_calls == [] and run.get('status') == 'blocked':
                self.due = True
        elif method in ('item/started', 'item/tool/call'):
            item = params.get('item') or {}
            if method == 'item/started' and item.get('type') not in OPERATIONS:
                return
            identity = item.get('id') if method == 'item/started' else params.get('callId')
            if self.due and identity not in self.started:
                self._judge(identity, item.get('type') or 'dynamicToolCall')
            self.started.add(identity)
        elif method == 'turn/completed':
            self.ended = True

    @staticmethod
    def _waits_on(item):
        """The cell id a `wait` call resumes, else None."""
        if item.get('type') != 'function_call' or item.get('name') != 'wait':
            return None
        try:
            arguments = json.loads(item.get('arguments') or '{}')
        except ValueError:
            return None
        cell = arguments.get('cell_id') if isinstance(arguments, dict) else None
        return str(cell) if cell is not None else None

    def _check(self):
        if not self.due and self.limit_calls and all(self.calls[c]['ended'] for c in self.limit_calls):
            self.due = True

    def _judge(self, identity, kind):
        cells = [c for c, call in self.calls.items() if call['exec'] and (not call['ended'] or call['yielded'])]
        if len(cells) == 1 and self.calls[cells[0]]['response'] <= self.max:
            self.yielded.append({'operation': identity, 'type': kind, 'cell': cells[0],
                                 'response': self.calls[cells[0]]['response']})
            return
        self.late.append({'operation': identity, 'type': kind, 'cells': cells,
                          'responses': [self.calls[c]['response'] for c in cells]})

    def judged(self):
        """What the run's evidence keeps of the limit, as turn_limit; its record keeps none."""
        return {'max_turns': self.max, 'stopped': self.due, 'root_responses': self.responses,
                'late_operations': self.late, 'yielded_operations': self.yielded}

    @classmethod
    def replay(cls, wire, root_id, max_turns, turn_id=None):
        """The limit as wire.jsonl's received messages show it: of the root
        thread's one turn, or of turn_id alone, one turn of a suite case's
        several, each with its own max_turns."""
        limit = cls(root_id, max_turns, turn_id)
        for record in wire:
            if record.get('direction') == 'receive':
                limit.observe(record.get('message'))
        return limit
