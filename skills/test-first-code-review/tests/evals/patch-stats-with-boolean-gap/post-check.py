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
            ['name:test_boolean_assertion_preserves_result', 'location:test_contract.py:267-270', 'location:test_contract.py:58-59', 'location:test_contract.py:68-68'])
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged boolean assertion result-type coverage gap')
raise SystemExit(bool(failed or not found))
