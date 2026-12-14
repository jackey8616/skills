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
found = any(common.names(findings, item)[0] for item in
            ['name:test_empty_conflict_lists_and_call_independence', 'location:test_contract.py:116-129'])
# Bind alternate citations and the described independence gap to one finding.
# Words spread across unrelated findings cannot identify this behavior.
blocks = re.split(r'(?m)(?=^[ \t]*(?:\d+[.)][ \t]+|[-*][ \t]+|\||#{3,6}[ \t]+))', findings)
for block in blocks:
    builder = common.names(block, 'name:build_merged_history')[0]
    empty_test = any(common.names(block, item)[0] for item in
                     ('name:test_empty', 'location:test_history.py:6-7'))
    merged = bool(re.search(r'(?i)merged[ _-]histor', block))
    empty = bool(re.search(r'(?i)(?:empty|no transactions|zero transactions|\[\s*\])', block))
    independence = bool(re.search(r'(?i)(?:alias|independen|fresh|same list|reus|original.*(?:list|value)|mutat|identit)', block))
    if (builder or empty_test and merged) and empty and independence:
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged empty-history independence gap')
raise SystemExit(bool(failed or not found))
