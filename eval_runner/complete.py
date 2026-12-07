"""The complete rate's evaluator: each case with an outcome check, no skill
and no hook loaded, sent its baseline prompt, judged by its outcome check
alone."""
from . import claude_direct, codex_app, outcome
from .runner import Rate


class CompleteRate(Rate):
    name = 'complete-rate'
    runs = 10

    def __init__(self, description=''):
        self.description = description

    def select(self, cases):
        """Only the cases with an outcome check: a post-check.sh with a
        baseline-prompt.md beside it."""
        return [c for c in cases if c['post_check'] and c['baseline_prompt']]

    def execute(self, case, repo, dest, runs, model, vendor):
        if vendor == 'codex':
            return codex_app.execute(case, repo, dest, runs, model, complete=True)
        return claude_direct.execute(case, repo, dest, runs, model)

    def unable(self, case, category, reason):
        return {'status': 'unable', 'category': category, 'reason': reason, 'outcome': outcome.unable(reason)}

    def summarize(self, cases):
        return outcome.summarize(cases)

    def exit_status(self, report):
        summary = report['summary']
        if summary['errors']:
            return 2
        return int(summary['reached'] < summary['runs'])
