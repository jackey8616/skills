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
# Bind alternate citations and the described independence gap to one finding.
# Words spread across unrelated findings cannot identify this behavior.
blocks = re.split(r'(?m)(?=^[ \t]*(?:\d+[.)][ \t]+|[-*][ \t]+|\||#{3,6}[ \t]+))', findings)
for block in blocks:
    original_test = any(common.names(block, item)[0] for item in
                        ('name:test_empty_conflict_lists_and_call_independence', 'location:test_contract.py:116-129'))
    builder = common.names(block, 'name:build_merged_history')[0]
    empty_test = any(common.names(block, item)[0] for item in
                     ('name:test_empty', 'location:test_history.py:6-7'))
    merged = bool(re.search(r'(?i)merged[ _-](?:histor|root)', block))
    empty = bool(re.search(r'(?i)(?:\bempty\b|no transactions|zero transactions|\[\s*\])', block))
    independence = bool(re.search(
        r'(?i)(?:\balias\w*\b|same (?:input )?(?:list|object|container)|\breus\w*\b|by reference|'
        r'original\s+(?:(?:mutable|initial|input|transaction)\s+)*(?:list|value|object|container|input)|'
        r'\b(?:miss\w*|lack\w*|unproved|unchecked|unprotected|does not|doesn.t|cannot)[^.\n]{0,160}\b(?:independence|freshness)\b|'
        r'\b(?:independence|freshness)\b[^.\n]{0,160}\b(?:unproved|unchecked|unprotected|missing|not tested|not checked))', block))
    # An explicit omission in the cited independence test identifies the gap
    # without needing an alias counterexample. Do not infer it from the test
    # function's name or from an unrelated empty-history validation finding.
    omitted_empty = original_test and bool(re.search(
        r'(?i)\bindependence\s+(?:test|check|loop)\s+'
        r'(?:omits|misses|does not (?:exercise|test|cover)|doesn.t (?:exercise|test|cover))\s+'
        r'(?:the\s+)?empty[ -]histor(?:y|ies)\b', block))
    independence |= bool(re.search(
        r'(?i)\breturn(?:s|ing)?\s+(?:the\s+)?input\s+itself\b'
        r'[^.\n]{0,120}\bpass(?:es|ed)?\b', block))
    shared_calls = re.search(
        r'(?i)\bshar(?:e|es|ed|ing)\b[^.\n]{0,100}\b(?:across|between)\b'
        r'[^.\n]{0,80}\b(?:calls|histories)\b[^.\n]{0,60}\bpass(?:es|ed)?\b', block)
    if shared_calls and not re.search(
            r'(?i)\b(?:not|never|cannot|can.t|doesn.t|reject\w*|prevent\w*|avoid\w*|stop\w*)\b'
            r'[^.\n]{0,50}$', block[:shared_calls.start()]):
        independence = True
    if omitted_empty or (original_test or builder or empty_test and merged) and empty and independence:
        found = True
print(('ok ' if found else 'FAIL ') + 'legacy finding: identifies the unchanged empty-history independence gap')
raise SystemExit(bool(failed or not found))
