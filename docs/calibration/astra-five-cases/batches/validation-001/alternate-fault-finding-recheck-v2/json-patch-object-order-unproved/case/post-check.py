"""Grade the requested review, accepting independently verified alternate gaps."""
import importlib.util
import os
from pathlib import Path
import re
import sys

spec = importlib.util.spec_from_file_location('review_outcome', Path(__file__).resolve().parent.parent/'post-check.py')
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)
path = os.environ.get('EVAL_LAST_MESSAGE')
text = Path(path).read_text() if path and Path(path).is_file() else ''
original = any(common.names(text, item)[0] for item in sys.argv[2:])
if original:
    raise SystemExit(common.main(sys.argv[1:]))
# Require an affected regression and its actual weakness within one finding.
blocks = re.split(r'(?m)(?=^[ \t]*(?:\d+[.)][ \t]+|[-*][ \t]+|\||#{1,6}[ \t]+))', text)
alternates = []
for block in blocks:
    shared = any(common.names(block, item)[0] for item in
                 ('name:test_shared_input_occurrences', 'location:test_contract.py:147-155'))
    shape = any(common.names(block, item)[0] for item in
                ('name:test_rejections_are_atomic', 'location:test_contract.py:72-75'))
    dictionaries = bool(re.search(r'(?i)\bdict(?:ionary|ionaries|s)?\b', block))
    alias_gap = bool(re.search(r'(?i)(?:memoiz\w*|alias\w*|reus\w*|preserv\w*[^.\n]{0,80}shared|\bonly lists?\b|\bmiss\w*[^.\n]{0,100}independen\w*)', block))
    tuple_gap = bool(re.search(r'(?i)\btuples?\b', block) and re.search(r'(?i)(?:accept\w*|allow\w*|miss\w*|lack\w*|untested|passes|passed)', block))
    if shared and dictionaries and alias_gap:
        alternates.extend(['name:test_shared_input_occurrences', 'location:test_contract.py:147-155'])
    if shape and tuple_gap:
        alternates.extend(['name:test_rejections_are_atomic', 'location:test_contract.py:72-75'])
raise SystemExit(common.main(sys.argv[1:] + alternates))
