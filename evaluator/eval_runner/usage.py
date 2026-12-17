"""A run's token counts, the same three for every backend.

input_tokens counts every input token, cache reads and writes included;
cached_input_tokens the cache reads among them; output_tokens every output
token, reasoning included. None when the run's record holds no count.
"""


def _total(items):
    items = list(items)
    if not items:
        return None
    return {k: sum(i[k] for i in items) for k in ('input_tokens', 'cached_input_tokens', 'output_tokens')}


def _int(value):
    return value if type(value) is int and value >= 0 else 0


def claude_usage(events):
    """From a Claude Code stream-json trace: its last result event's
    modelUsage, which counts every model the session called, subagents
    included, else its usage."""
    result = next((e for e in reversed(events) if isinstance(e, dict) and e.get('type') == 'result'), None)
    if result is None:
        return None
    models = result.get('modelUsage')
    if isinstance(models, dict) and models:
        return _total({'input_tokens': _int(m.get('inputTokens')) + _int(m.get('cacheReadInputTokens'))
                       + _int(m.get('cacheCreationInputTokens')),
                       'cached_input_tokens': _int(m.get('cacheReadInputTokens')),
                       'output_tokens': _int(m.get('outputTokens'))}
                      for m in models.values() if isinstance(m, dict))
    usage = result.get('usage')
    if not isinstance(usage, dict):
        return None
    return {'input_tokens': _int(usage.get('input_tokens')) + _int(usage.get('cache_read_input_tokens'))
            + _int(usage.get('cache_creation_input_tokens')),
            'cached_input_tokens': _int(usage.get('cache_read_input_tokens')),
            'output_tokens': _int(usage.get('output_tokens'))}


def codex_usage(wire):
    """From a Codex app-server wire log: every model response's usage, on
    every thread, the delegated ones included. Codex's inputTokens already
    counts its cached input."""
    return _total({'input_tokens': _int(u.get('inputTokens')),
                   'cached_input_tokens': _int(u.get('cachedInputTokens')),
                   'output_tokens': _int(u.get('outputTokens'))}
                  for record in wire if isinstance(record, dict) and record.get('direction') == 'receive'
                  for message in [record.get('message') or {}]
                  if message.get('method') == 'rawResponse/completed'
                  for u in [(message.get('params') or {}).get('usage')] if isinstance(u, dict))


def agy_usage(transcripts):
    """From an agy run's transcripts, the root's and every child's: every
    model call's counts. agy's input_tokens leaves out the cache reads, and
    its output_tokens includes thinking."""
    return _total({'input_tokens': _int(s.get('input_tokens')) + _int(s.get('cache_read_tokens')),
                   'cached_input_tokens': _int(s.get('cache_read_tokens')),
                   'output_tokens': _int(s.get('output_tokens'))}
                  for steps in transcripts for s in steps if s.get('type') == 'PLANNER_RESPONSE')
