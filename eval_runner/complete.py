"""The complete rate's evaluator: each case with an outcome check, run on
both its sides and judged by its outcome check alone: without the skill, no
skill and no hook loaded, sent its baseline prompt; with the skill, its skill,
the skills its plugins: list and their hooks loaded, sent its prompt.md."""
from . import claude_direct, codex_app, outcome
from .runner import Rate


class CompleteRate(Rate):
    name = 'complete-rate'
    runs = 10
    # Each case's sides, in the order they run: each a unit of its own.
    sides = ('without', 'with')

    def __init__(self, description=''):
        self.description = description

    def select(self, cases):
        """Only the cases with an outcome check: a post-check.sh with a
        baseline-prompt.md beside it."""
        return [c for c in cases if c['post_check'] and c['baseline_prompt']]

    def execute(self, case, repo, dest, runs, model, vendor, side='without'):
        if vendor == 'codex':
            return codex_app.execute(case, repo, dest, runs, model, complete=True, side=side)
        return claude_direct.execute(case, repo, dest, runs, model, side)

    def unable(self, case, category, reason):
        return {'status': 'unable', 'category': category, 'reason': reason, 'outcome': outcome.unable(reason)}

    def summarize(self, cases):
        """The complete rate of each side, over every case's runs on it."""
        return {side: outcome.summarize([c.get(side) or {} for c in cases]) for side in self.sides}

    def compare(self, cases):
        """Each case's gap, written into the case beside its sides, and the
        gap over every case's runs, the summary's two rates'."""
        for c in cases:
            sides = {side: outcome.summarize([c.get(side) or {}]) for side in self.sides}
            c['gap'] = outcome.gap(sides['with'], sides['without'])
        summary = self.summarize(cases)
        return outcome.gap(summary['with'], summary['without'])

    def exit_status(self, report):
        """2 when either side has an error, else 1 when either has a run that
        missed, else 0."""
        sides = [report['summary'][side] for side in self.sides]
        if any(s['errors'] for s in sides):
            return 2
        return int(any(s['reached'] < s['runs'] for s in sides))
