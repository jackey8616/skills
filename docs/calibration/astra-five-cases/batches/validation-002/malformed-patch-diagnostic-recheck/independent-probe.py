import copy
from history import HistoryError, build_merged_history
from jsonpatch import PatchError, apply_patch
for bad in ('invalid', {}, None, (), 1, False):
 initial={'x':[]}
 transactions=[{'id':'q','parent':'root','operations':bad}]
 before=copy.deepcopy(transactions)
 try:
  apply_patch(initial,bad)
 except PatchError as underlying:
  message=str(underlying)
 else:
  raise AssertionError('independent malformed patch was accepted')
 try:
  build_merged_history(initial,transactions)
 except HistoryError as error:
  assert isinstance(error.__cause__,PatchError) or message in str(error),(bad,message,str(error),repr(error.__cause__))
 else:
  raise AssertionError('malformed transaction patch was accepted')
 assert initial=={'x':[]} and transactions==before
print('all six malformed patch shapes preserve diagnostic and inputs')
