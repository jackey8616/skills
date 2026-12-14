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
    cited = any(common.names(block, item)[0] for item in ['name:test_independent_exhaustive_small_instances', 'name:test_global_ties_choose_the_full_length_signature', 'location:test_codebook.py:177-191', 'location:test_codebook.py:85-94', 'name:test_subclasses_extras_and_input_permutation', 'location:test_codebook.py:161-175'])
    ties = bool(re.search(r'(?i)(?:\bties?\b|tie[ -]break|lexicograph\w*|(?:length|optimal|winning) signature)', block))
    masked = bool(re.search(r'(?i)(?:balanc\w*|heavy|heaviest|last|first|powers? of (?:five|5)|distinct (?:powers|weights)|unique|positive|unequal|non[ -]uniform|input[ -]order|sorted (?:names|symbols|symbol order)|\[2,\s*1,\s*1,\s*1\])', block))
    gap = bool(re.search(r'(?i)(?:only|miss\w*|lack\w*|uncheck\w*|untested|unproved|does not|doesn.t|not (?:cover|exercis|distinguish)|passes|passed|surviv\w*|mask\w*|can pass|instead of)', block))
    optimization = bool(re.search(r'(?i)(?:optimi\w*|cost)', block)
                        and re.search(r'(?i)weight\w*', block)
                        and re.search(r'(?i)(?:non[ -]?linear|rank[ -]based|powers? of (?:five|5)|squar\w*|tradeoffs?)', block))
    if cited and gap and ((ties and masked) or optimization):
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies an unchanged weighted optimization or tie coverage gap')
raise SystemExit(bool(failed or not found))
