"""The complete rate's evaluator: each case with an outcome check, run on
both its sides and judged by its outcome check alone: without the skill, no
skill and no hook loaded, sent its baseline prompt; with the skill, its skill,
the skills its plugins: list and their hooks loaded, sent its prompt.md."""
from . import agy_run, claude_direct, codex_app, outcome
from .runner import Rate


class CompleteRate(Rate):
    name = 'complete-rate'
    runs = 10
    # Each case's sides, in the order their runs start: each side's runs
    # are its own, each run one of --concurrency's slots.
    sides = ('without', 'with')

    def __init__(self, description=''):
        self.description = description

    def select(self, cases):
        """Only the cases with an outcome check: a post-check.sh with a
        baseline-prompt.md beside it."""
        return [c for c in cases if c['post_check'] and c['baseline_prompt']]

    def run(self, case, repo, dest, number, model, vendor, side='without'):
        if vendor == 'agy':
            return agy_run.one_run(case, repo, dest, number, model, complete=True, side=side)
        if vendor == 'codex':
            return codex_app.one_run(case, repo, dest, number, model, complete=True, side=side)
        return claude_direct.one_run(case, repo, dest, number, model, side)

    def fields(self, case, runs, vendor, side='without'):
        if vendor == 'agy':
            return agy_run.fields(runs, complete=True)
        if vendor == 'codex':
            return codex_app.fields(runs, complete=True)
        return claude_direct.fields(runs)

    def unable(self, case, category, reason):
        return {'status': 'unable', 'category': category, 'reason': reason, 'outcome': outcome.unable(reason)}

    def summarize(self, cases):
        """The complete rate of each side, over every case's runs on it."""
        return {side: outcome.summarize([c.get(side) or {} for c in cases]) for side in self.sides}

    def compare(self, cases):
        """Each case's gap, written into the case beside its sides, and the
        gap over every case: the mean of the shared cases' gaps."""
        pairs = [tuple(outcome.tally((c.get(side) or {}).get('runs') or []) for side in ('with', 'without'))
                 for c in cases]
        for c, pair in zip(cases, pairs):
            c['gap'] = outcome.gap([pair])
        return outcome.gap(pairs)

    def exit_status(self, report):
        """2 when either side has an error, else 1 when either has a run that
        missed, else 0."""
        sides = [report['summary'][side] for side in self.sides]
        if any(s['errors'] for s in sides):
            return 2
        return int(any(s['reached'] < s['runs'] for s in sides))
