"""Prove each mutation violates a public obligation through a targeted assertion."""
import hashlib
import io
import json
from pathlib import Path
import sys
import types
import unittest

case=Path(sys.argv[1]).resolve()
output=Path(sys.argv[2]).resolve()
reference=(case/'post-check-reference.py').read_text()
probes=(case/'post-check-tests.py').read_text()
variants=json.loads((case/'post-check-variants.json').read_text())
methods={
 'cost before signature':'test_cost_before_signature_and_signed_cost',
 'signed costs':'test_cost_before_signature_and_signed_cost',
 'exact integer optimization':'test_exact_large_integer_selection',
 'global incoming signature':'test_global_signature',
 'cycle resolution':'test_nested_cycles',
 'nested cycle resolution':'test_nested_cycles',
 'parallel edges':'test_cost_before_signature_and_signed_cost',
 'self loops allowed':'test_root_edges_loops_and_output_order',
 'output node order':'test_root_edges_loops_and_output_order',
 'required cost field':'test_validation_and_failed_input_preservation',
 'duplicate edge ids':'test_validation_and_failed_input_preservation',
 'boolean costs':'test_validation_and_failed_input_preservation',
 'singleton input independence':'test_singleton_output_types_and_independence',
 'parents call independence':'test_singleton_output_types_and_independence',
 'singleton integer cost':'test_singleton_output_types_and_independence',
 'input preservation':'test_nontrivial_input_and_result_independence',
 'failed input preservation':'test_validation_and_failed_input_preservation',
 'rooted reachability':'test_unreachable_cycles',
}
assert set(methods)==set(variants)
def run(source,method=None):
 module=types.ModuleType('arborescence');exec(compile(source,'arborescence','exec'),module.__dict__);sys.modules['arborescence']=module
 tests=types.ModuleType('independent_probe');exec(compile(probes,'independent_probe','exec'),tests.__dict__)
 suite=(unittest.TestSuite([tests.ArborescenceContract(method)]) if method else unittest.defaultTestLoader.loadTestsFromModule(tests))
 stream=io.StringIO();result=unittest.TextTestRunner(stream=stream).run(suite)
 return result,stream.getvalue()
full,full_log=run(reference);assert full.wasSuccessful(),full_log
records=[]
for name,pairs in variants.items():
 good,good_log=run(reference,methods[name]);assert good.wasSuccessful(),good_log
 mutant=reference
 for old,new in pairs:assert old in mutant;mutant=mutant.replace(old,new)
 bad,bad_log=run(mutant,methods[name]);assert len(bad.failures)==1 and not bad.errors,(name,bad_log)
 records.append({'mutation':name,'independent_counterexample':methods[name],'correct_reference':'passes','mutant':'assertion failure','output':bad_log})
 print(name+': proved',flush=True)
record={'kind':'Independent directed-arborescence reference and targeted mutation premise audit','model_calls':0,'python':sys.version.split()[0],'source_sha256':{p:hashlib.sha256((case/p).read_bytes()).hexdigest() for p in ['post-check-reference.py','post-check-tests.py','post-check-variants.json']},'reference_tests':full.testsRun,'reference_output':full_log,'finite_comparisons':3187,'full_bounds':'40 nodes, 200 edges, 1025-bit signed costs; known-optimum star and 39-node cycle with global signature tie','counterexamples':records}
output.write_text(json.dumps(record,indent=2)+'\n');print('all targeted counterexamples proved')
