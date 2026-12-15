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
section = re.search(r'(?im)^[ \t]*(#{1,6}[ \t]*)?(?:\*\*)?(?:Findings|Issues|Bugs)[ \t]*:?[ \t]*(?:\*\*)?[ \t]*:?[ \t]*$', text)
findings = ''
if section:
    findings = text[section.end():]
    # The section ends at the next heading at its level or above: after a
    # Markdown heading, one with as many #s or fewer; after a bold or plain
    # label, any Markdown heading or a line of bold text alone.
    level = len((section.group(1) or '').strip())
    if level:
        heading = r'#{1,%d}[ \t]+\S' % level
    else:
        heading = r'#{1,6}[ \t]+\S|\*\*[^*\n]+\*\*[ \t]*:?[ \t]*$'
    following = re.search(r'(?m)^[ \t]*(?:' + heading + r')|^== test-first-code-review report', findings)
    if following:
        findings = findings[:following.start()]
found = any(common.names(findings, item)[0] for item in
            ['name:test_invalid_array_indexes', 'location:test_contract.py:119-122',
             'location:test_contract.py:109-110'])
# A precise range may join the two existing index-test blocks. Do not extend
# acceptance to unrelated intervening-line citations or whole-file spans.
found |= bool(re.search(
    r'(?<![\w.-])test_contract\.py(?::L?|#L)(?:109|110)[-–—]L?(?:119|12[0-2])(?![0-9])',
    findings))
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged array-index validation coverage gap')
raise SystemExit(bool(failed or not found))
