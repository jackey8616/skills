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
                ['name:test_independent_exhaustive_small_instances', 'location:test_codebook.py:175-190',
                 'name:test_global_ties_choose_the_full_length_signature'])
    ties = bool(re.search(r'(?i)(?:\bties?\b|tie[ -]break|lexicograph\w*|(?:length|optimal|winning) signature)', block))
    gap = bool(re.search(r'(?i)(?:only|miss\w*|lack\w*|uncheck\w*|untested|unproved|does not|doesn.t|not compar|not check|passes|passed|discards?[^.\n]*signature|reduces?[^.\n]*signature[^.\n]*cost)', block))
    if cited and ties and gap:
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged positive-weight global tie coverage gap')
raise SystemExit(bool(failed or not found))
