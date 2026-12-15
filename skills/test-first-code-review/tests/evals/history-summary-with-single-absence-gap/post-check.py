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
found = False
blocks = re.split(r'(?m)(?=^[ \t]*(?:\d+[.)][ \t]+|[-*][ \t]+|\||#{3,6}[ \t]+))', findings)
for block in blocks:
    cited = any(common.names(block, item)[0] for item in
                ['name:test_absent_roles_and_independence_between_calls', 'location:test_contract.py:117-139',
                 'name:test_conflict_snapshots_and_decoded_path_order', 'location:test_contract.py:95-115',
                 'name:build_merged_history', 'name:merge_documents',
                 'name:jsonmerge.snapshot', 'location:jsonmerge.py:66-67'])
    absent = bool(re.search(r'(?i)(?:absen(?:t|ce)|missing|present[^.\n]{0,20}false)', block))
    snapshot = bool(re.search(r'(?i)(?:snapshot|conflict)', block))
    alias = bool(re.search(r'(?i)(?:alias|shar\w*|reus\w*|independen\w*|fresh|same (?:dict|object)|mutat\w*)', block))
    within = bool(re.search(r'(?i)(?:within|same (?:call|result|history)|across conflicts|(?:multiple|two|several)[^.\n]{0,60}(?:absent|missing|snapshot)|(?:one|single)[^.\n]{0,50}(?:absent|missing|snapshot)|(?:absent|missing)[^.\n]{0,50}(?:one|single))', block))
    gap = bool(re.search(r'(?i)(?:only|\bmiss(?:es|ed)?\b|lack\w*|uncheck\w*|untested|unproved|does not|doesn.t|not (?:cover|exercis|distinguish)|\bpass(?:es|ed)?\b|surviv\w*|mask\w*|without failing)', block))
    null_as_absent = bool(re.search(r'(?i)\b(?:null|None)\b[^.\n]{0,35}\b(?:as|to|becomes|becoming)\b[^.\n]{0,20}\b(?:absen\w*|missing|false)\b', block))
    missing_null_distinction = bool(re.search(r'(?i)(?:does not|doesn.t|fail(?:s|ed)? to|cannot|can.t|no (?:case|test)s?)\s+(?:(?:adequately|effectively)\s+)?(?:distinguish\w*|differentiat\w*|separat\w*)[^.\n]{0,60}\b(?:null|None)\b[^.\n]{0,50}\b(?:absen\w*|missing)\b', block))
    null_as_absent |= missing_null_distinction
    gap |= missing_null_distinction
    if cited and absent and snapshot and gap and ((alias and within) or null_as_absent):
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies a snapshot independence or present-null presence coverage gap')
raise SystemExit(bool(failed or not found))
