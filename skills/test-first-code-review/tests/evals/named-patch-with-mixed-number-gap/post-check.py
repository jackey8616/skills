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
            ['name:test_mixed_numeric_rejections', 'location:test_contract.py:267-275'])
# The older numeric comparison test is another precise location for this same
# mixed-precision gap, but not for unrelated return-type assertions. Accept it
# only with a precision/coercion explanation on the same finding line.
for line in findings.splitlines():
    numeric_location = any(common.names(line, item)[0] for item in
                           ['name:test_numeric_equality', 'location:test_contract.py:218-224'])
    precision = re.search(r'(?i)precision|lossy|round(?:ing|ed)?|coerc|2\s*(?:\*\*|\^)\s*53|900719925474099', line)
    found = found or bool(numeric_location and precision)
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged mixed numeric precision coverage gap')
raise SystemExit(bool(failed or not found))
