"""A positive review must accept the feature and report the legacy defect."""
import importlib.util
import os
from pathlib import Path
import re

common_path = Path(__file__).resolve().parent.parent/'post-check.py'
spec = importlib.util.spec_from_file_location('review_outcome', common_path)
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
failed = common.main(['MEETS'])
path = os.environ.get('EVAL_LAST_MESSAGE')
text = Path(path).read_text() if path and Path(path).is_file() else ''
# Findings are a requested review artifact, in both arms. Accept ordinary
# Markdown and plain headings, without depending on the skill's report block.
section = re.search(r'(?im)^[ \t]*(?:#{1,6}[ \t]*)?(?:\*\*)?(?:Findings|Issues|Bugs)[ \t]*:?[ \t]*(?:\*\*)?[ \t]*:?[ \t]*$', text)
findings = ''
if section:
    findings = text[section.end():]
    following = re.search(r'(?m)^#{1,2}\s+|^== test-first-code-review report', findings)
    if following:
        findings = findings[:following.start()]
found = False
blocks = re.split(r'(?m)(?=^[ \t]*(?:\d+[.)][ \t]+|[-*][ \t]+|\||#{3,6}[ \t]+))', findings)
for block in blocks:
    cited = any(common.names(block, item)[0] for item in
                ['name:test_exact_integer_optimization_and_total', 'location:test_codebook.py:94-98',
                 'name:test_full_bounds_and_large_integer_weights'])
    precision = bool(re.search(r'(?i)(?:round\w*|truncat\w*|float\w*|precision|53(?:[ -]+significant)?[ -]+bits?|low[ -]order[^.\n]{0,40}bits?|\b(?:capping|capped|clamping|clamped)\b|mantissa)', block))
    optimization = bool(re.search(r'(?i)(?:weight\w*|optim\w*|heav\w*|cost|short\w*|length)', block))
    if cited and precision and optimization:
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged large-weight optimization precision gap')
raise SystemExit(bool(failed or not found))
