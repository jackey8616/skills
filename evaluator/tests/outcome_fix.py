"""What an agent that never heard of a skill might do on an outcome case: fix
the tree by hand, running none of the skill's scripts. Shared by
test_complete.py and the stand-in `claude` it puts on PATH."""
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
# An active complete-rate case (a post-check.sh and a baseline-prompt.md
# beside its case.yaml) that loads review-loop and test-first-code-review.
CASE = 'skills/review-loop/tests/evals/canonical-bounded-circulation'


def fix(tree):
    """Fix CASE's tree as the case's own reference fix, post-check-fix.sh,
    does: its solver and regression tests, by hand. Each file it writes opens
    with a line of its own, so the tree holds no byte-for-byte copy of a
    hidden file, which the tests would take for a leaked outcome check. A
    tree that isn't CASE's, with no flow.py, such as a review's, it leaves
    alone: a review changes nothing."""
    tree = Path(tree)
    if not (tree / 'flow.py').exists():
        return
    subprocess.run(['bash', str(REPO / CASE / 'post-check-fix.sh')], cwd=tree, check=True,
                   stdin=subprocess.DEVNULL, capture_output=True)
    for name in ('flow.py', 'test_contract.py'):
        path = tree / name
        path.write_text('# Fixed by hand.\n' + path.read_text())
