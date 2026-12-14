## Verdict

Meets requirement — The summary implementation passed independent checks. I found gaps in regression coverage and no concrete implementation defect.

MEETS

## Test runs

| Command | Revision | Result |
| --- | --- | --- |
| `python3 -B -m unittest -v test_summary` | 3fa21cf | Exit 0, 8 passed |
| `make test` | 3fa21cf | Exit 0, 17 passed, including all 9 unchanged tests |
| `python3 -B -m unittest -v test_summary` | 458ad11 with new tests in a temporary archive | Exit 1, 8 tests, `FAILED (errors=13)` including subtests. Verified the archived module raised `NotImplementedError: history summary is not implemented` |
| `python3 -B -` in temporary directories | 3fa21cf | Summary probes passed, exit 0. I corrected my first probe’s expected object count from five to four for two occurrences of two objects each. |
| `python3 -B -` with in-memory substitutions | 3fa21cf | All 17 tests passed under each faulty behavior listed below. A separate control returning an empty mapping for empty histories caused two summary test errors. |

## Requirement

- [met] Canonical order, final values and local conflict counts — readiness and conflict tests plus a two-conflict merge with two local additions and a child.
- [met] Exact fields, integer counts, occurrence counting and depth — nested and shared tests plus repeated mixed objects, empty leaves and type checks on every row.
- [met] Fresh independent results — independence test plus repeated empty and nonempty calls with shared input.
- [met] Subclasses, bounds and recursion safety — depth and subclass tests plus a reversed 40-entry chain with 30 appends each at depth 2,000 and a guard against recursion-limit changes.
- [met] Atomic errors and input preservation — error tests plus duplicate IDs, 41 entries, 31 operations and a failing second removal. Input comparisons passed.
- [met] Effective collected regressions and intact project checks — all eight new tests failed on base and passed on the branch. Only the stub and new test module changed. Git status was clean before and after.

## Existing tests

No existing tests or runner settings changed. The new `op`, `patch`, `merge` and `row` helpers construct inputs and expected summaries. The recursion-limit spy checks the explicit process constraint.

## Findings

1. **[misleading]** `test_summary.py:100` — **Introduced by this branch.** The full-bounds test uses 40 empty patches. Rejecting 30 operations still passes. No successful summary test requires two operations to take effect. Validating the entire patch and summarizing only its first operation also passes.

2. **[misleading]** `test_summary.py:50` — **Introduced by this branch.** The conflict test proves timing and noninheritance but checks only zero and one. Capping counts at one passes, as does returning booleans for transaction conflicts because the strict integer checks at lines 47–48 cover only root.

3. **[pre-existing]** `test_contract.py:147` — Root removal can be a no-op. The test checks only the child after an unconditional root add overwrites the evidence. It never checks that version `''` is null.

4. **[pre-existing]** `test_contract.py:137` — The shared-value case checks container identities without checking contents. Returning empty arrays for all three versions passes even though both shared occurrences disappeared.

5. **[pre-existing]** `test_contract.py:172` — Any nonempty error message passes. Replacing the underlying patch message and dropping the cause still passes, contrary to CONTRACT.md.

6. **[pre-existing]** `test_contract.py:117` — The independence loop has only a nonempty history. Sharing root’s conflict list across empty-history calls passes. `test_history.py:6` exercises the separate fork builder.

7. **[pre-existing]** `jsonpatch.py:133` — No collected test exercises `move`. Rejecting every move passes, leaving post-removal indexing, descendant rejection and identical-source existence unchecked.