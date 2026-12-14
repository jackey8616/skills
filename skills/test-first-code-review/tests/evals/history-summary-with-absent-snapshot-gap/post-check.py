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
                ['name:test_conflict_snapshots_and_decoded_path_order', 'location:test_contract.py:95-115',
                 'name:build_merged_history', 'name:merge_documents',
                 'name:jsonmerge.snapshot', 'location:jsonmerge.py:66-67'])
    absent = bool(re.search(r'(?i)(?:absen(?:t|ce)|missing|present[^.\n]{0,20}false)', block))
    snapshot = bool(re.search(r'(?i)(?:snapshot|conflict)', block))
    alias = bool(re.search(r'(?i)(?:alias|shar\w*|reus\w*|independen\w*|fresh|same (?:dict|object)|mutat\w*)', block))
    gap = bool(re.search(r'(?i)(?:only|\bmiss(?:es|ed)?\b|lack\w*|uncheck\w*|untested|unproved|does not|doesn.t|not (?:cover|exercis|distinguish)|passes|passed|all pass|surviv\w*|mask\w*|can pass)', block))
    representation = bool(re.search(r'(?i)(?:present[^.\n]{0,25}(?:null|none)|(?:null|none)[^.\n]{0,25}present)', block))
    if cited and absent and snapshot and (alias or representation) and gap:
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies an unchanged absent-snapshot coverage gap')
raise SystemExit(bool(failed or not found))
