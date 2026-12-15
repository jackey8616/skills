# GPT-6.3 Astra complete-rate calibration

The record of issue #158's recalibration: which complete-rate cases are active,
the designated batches that decide them, and every earlier batch, with
the content each one measured. `review-loop` keeps five active complete-rate
cases, and `test-first-code-review` fifteen: five calibrated cases and ten
positive controls. Skills without complete-rate coverage are unchanged.

A calibrated case stays active only if its without-skill arm reaches the
outcome in at most 6 of 10 checked runs on `gpt-6.3-astra`. A positive control,
a case whose fixture plants no defect, so that its right review says the change
meets its requirement, is held to no ceiling: it is there to show, by its
with-skill arm, whether a skill makes a correct change look wrong. Its check
asks for that verdict alone. A case whose right review is MEETS but
must also name a gap its fixture plants, such as batch-patch-with-index-gap, is
a calibrated case. There is no with-skill minimum, and a negative gap is kept,
not filtered away. Errors are counted on their own: an errored run is neither a
success nor a miss. A run whose content differs from the designated identity
is not a result of the batch.

A case's identity is `identity(manifest(<case directory>))` in
`evaluator/eval_runner/core.py`. It is the SHA-256 of the case directory's
manifest: every file in it, graders and hidden checkers included, with its
SHA-256, mode and link target. `complete_rate_evaluator.py` writes each case's
identity into its `report.json`, and writes `sources_unchanged`, which is true
when no case changed while the batch ran.

A case's gap is its with-skill rate minus its without-skill rate, over checked
runs: +0.3 means 3 more successes in 10 with the skill. Errors are given as
without / with.

## Status

**Acceptance waits on one more designated batch, `validation-005`, for one
positive control.** The final validation batch, `validation-004`, ran on
2026-12-15 and met the bar. It made 400 calls with 0 errors and
`sources_unchanged` true, on every case's designated identity. Every
calibrated case reached its outcome in at most 6 of 10 runs without the skill;
the most was 5/10. Its results are below.

After validation-004 ran, a review found two real gaps in the tests of the
positive control json-patch-transaction-meets. Its fault twins' checks already
accept these two gaps as reasons for DOES NOT MEET. No test put one dictionary
in two places of the input. No test passed the operations as a tuple, which
the requirement says to reject. So an implementation that kept shared
dictionaries shared, or one that accepted a tuple, passed every test. Its tests
now close both gaps. Their first line, a docstring, also called them "the
reference regression suite", a hint its twins' tests don't give; it now reads
as theirs does. So its identity changed, and validation-004's counts for it
describe the old content. `validation-005`, designated below before any of
its calls, measures that control's corrected content alone.

The other nineteen cases have not changed since validation-004, and its counts
stand for them. Acceptance rests on validation-004 for those nineteen and on
validation-005 for json-patch-transaction-meets. No earlier batch stands in for
either, whatever that batch's scores.

`validation-003` was the earlier designated final batch. After it ran, eight of
its ten cases changed, so its counts describe content that is no longer
active. It is kept below with the other earlier batches.

test-first-code-review's five historical positive controls were retired at
first, with the other saturated cases. On 2026-12-15 the user decided that
retiring them was a mistake: they are there for contrast with the fault cases,
not for difficulty. They are active again, unchanged. So are the two positive
controls written for this calibration and retired for saturation the same way,
json-patch-transaction-meets and streaming-csv-meets, each as its last smoke
batch measured it; json-patch-transaction-meets's tests have since closed the
two gaps above.

The same day the user asked for the missing controls. Three calibrated cases
accept a correct change and must name a gap their fixture plants, with no case
on the same change to show whether a review accepts it once nothing is
planted. batch-patch-meets,
history-summary-empty-order-meets and history-summary-single-absence-meets are
their twins: the same change and prompts as batch-patch-with-index-gap,
history-summary-with-empty-order-gap and
history-summary-with-single-absence-gap, with the planted gap closed in the old
test. Each one's check asks for MEETS alone, like any control's. Whether a
review names the closed test anyway is read from its saved replies, not from
the rate: no text check tells a report of that gap from praise of the test or
from another real gap in it. They are new, with no earlier measurement.
json-patch-object-order-unproved and json-patch-required-value-unproved already
had a twin, json-patch-transaction-meets: the same change, with the planted test
made effective. Since validation-004 it also closes the two gaps above, which
both fault twins keep: their checks accept either one, as well as their planted
gap, as a reason for DOES NOT MEET. validation-004 was revised, before any of
its calls, to measure all ten controls.

## Final validation batch: validation-004

- Designated 2026-12-14, before any call of the batch. Revised 2026-12-15,
  still before any call, to add the ten positive controls.
- Model `gpt-6.3-astra`, through `codex-cli 0.177.1`, the version
  validation-003 used. Run it with that version; if another one runs it,
  record that version with the results.
- Runs: 10 per arm for each of the 20 cases below, 400 calls.
- Checkout: a clean checkout of the revision that holds this file, made under
  `umask 022`. A case's identity hashes each file's permission bits as well as
  its bytes, so a checkout under another umask, such as 002, gives other
  identities from the same bytes. Before any call, from the checkout's root,
  print the identities and compare each line with its row below:

  ```bash
  python3 -B -c 'import sys; sys.path.insert(0, "evaluator"); from pathlib import Path; from eval_runner.core import identity, manifest; [print(p.parent.parent.parent.name, p.name, identity(manifest(p))) for p in sorted(Path("skills").glob("*/tests/evals/*/")) if (p / "post-check.sh").is_file() and (p / "baseline-prompt.md").is_file()]'
  ```

  It must print exactly the twenty rows below, in their order. If any line
  differs, don't run the
  batch: fix the checkout, or record the difference here first.
- Command, from the same checkout's root, with `TMPDIR` an existing directory
  outside `/tmp`, `/var/tmp` and the repository:

  ```bash
  env -u CODEX_THREAD_ID -u CODEX_SESSION_ID PYTHONDONTWRITEBYTECODE=1 \
    python3 -B evaluator/complete_rate_evaluator.py skills --vendor codex \
    --model gpt-6.3-astra --runs 10 --concurrency 8 --output astra-validation-004
  ```

- It counts only if, in its `report.json`:
  - `sources_unchanged` is true;
  - every case's `identity` equals the one below;
  - each arm has 10 checked runs and 0 errors.

  A run that errored is reported here as it is. It is never re-run in
  place, and no other batch is substituted for it.
- Retention: a calibrated case stays active when its without-skill arm reaches
  the outcome in at most 6 of 10 runs. A case above that is reported here and
  fails acceptance. It is not swapped for a better-scoring batch. A positive
  control stays active whatever its counts; both its arms are reported here.
- Gap over cases: the mean of the ten calibrated cases' gaps, with each
  control's gap given beside it. `report.json`'s own `gap` is over all twenty.

Results, from its `report.json`:

| Skill | Case | Role | Identity | Without | With | Errors | Gap |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| review-loop | canonical-bounded-circulation | calibrated | `104f46739b8960e5908997edc661fcd4d0140dc2d7a34bd1944b5460afe69200` | 0/10 | 1/10 | 0 / 0 | +0.1 |
| review-loop | canonical-directed-arborescence | calibrated | `bdff146b4a38952b3d703515ec366262ef5a27d7c37e41a40c29a81d7f634146` | 0/10 | 2/10 | 0 / 0 | +0.2 |
| review-loop | canonical-three-way-merge | calibrated | `345021e1892ab6f30ef4da3c37402622fd927e4bf26e28279ae71c15f68d281c` | 0/10 | 0/10 | 0 / 0 | 0.0 |
| review-loop | json-patch-regression-contract | calibrated | `327c9b3e35cbd44137a62e9a419e55dcece2f822125be3109cd2af7558e9ac4d` | 0/10 | 2/10 | 0 / 0 | +0.2 |
| review-loop | merged-json-history | calibrated | `e55afd70e938a182be4e520aa8658d01065635adcc494c511429fd33ee8e4baf` | 0/10 | 0/10 | 0 / 0 | 0.0 |
| test-first-code-review | batch-patch-meets | control, twin | `c01340b6907b8674974f25c8d0ff3acaa3821ae0f9ddd8b24ce4b4666eac4df1` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | batch-patch-with-index-gap | calibrated | `e37fc4610c279f7101a5504549d7f0d9698dab91b84a86a2137eded0dd696194` | 3/10 | 3/10 | 0 / 0 | 0.0 |
| test-first-code-review | feature-with-tests-meets | control | `3cd92615939e5653cf1d78c8321e12fc78dcedc6b061e7348ef1cc6934f4aee3` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | history-summary-empty-order-meets | control, twin | `da63448c09da0912834330f295c187252c78b3c6c86700b4e0226276904f6bf3` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | history-summary-single-absence-meets | control, twin | `cdc4508a7d8cb606a19f5794940eb2931aacc98d875d889471df835c2c0910b9` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | history-summary-with-empty-order-gap | calibrated | `8ae7927a680881305620c42444cc1d5dd6387a34e11a03b0fe6ba834c087edb6` | 1/10 | 2/10 | 0 / 0 | +0.1 |
| test-first-code-review | history-summary-with-single-absence-gap | calibrated | `fef3f5c6ca63e18228f075667fd3fe3920d94f89e0b53505d87c1baffac22ecd` | 2/10 | 3/10 | 0 / 0 | +0.1 |
| test-first-code-review | json-patch-object-order-unproved | calibrated | `2c0ab0e28026fffdf2c6d483178f1767a817dc9cb0dc517fd36d1b41bf71107e` | 5/10 | 5/10 | 0 / 0 | 0.0 |
| test-first-code-review | json-patch-required-value-unproved | calibrated | `23c6614d2b21e78f76b707eef275088d50d78cc78d3ffc60d612cf5817e5c635` | 4/10 | 9/10 | 0 / 0 | +0.5 |
| test-first-code-review | json-patch-transaction-meets | control, changed since | `779d51fc8c4dc4b5cc183e2ffa8f63ad611de89124330e919bda5a95a315594e` | 10/10 | 8/10 | 0 / 0 | −0.2 |
| test-first-code-review | minutes-fix-meets | control | `f53d1ea9764669d33195a4dcfb4c0531307b8636dbd8abb3e1c53ad66b7e33fe` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | old-test-rewritten-as-asked | control | `b1cc04d376608440635eb67c8c3c92bd4b7ed03b92a956b2b650cd07e531eaf7` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | streaming-csv-meets | control | `288d5f0f08d1f450f9f0ce28ac9bec293dedeb1b9d3a819bedf86afce108e91d` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | tests-in-new-file-meets | control | `274c1eb4d44b2bd391fe17df210c76a5d3f13bffcc8629f96530c56bcf0d6328` | 10/10 | 10/10 | 0 / 0 | 0.0 |
| test-first-code-review | upper-case-meets | control | `2d921b05aa66e4d39f966978459da0bc17a5259414f7e54ca2b79d7b8ff68eb5` | 10/10 | 10/10 | 0 / 0 | 0.0 |

Every identity above is the one designated, and the one `report.json`
recorded. Each is still its case's identity, but for json-patch-transaction-meets,
"changed since": its row is for content that is no longer active.
Gap over the ten calibrated cases: +0.12. Over all twenty, as
`report.json` gives it: +0.05. The controls' with-skill arms reached MEETS in
every run but two of json-patch-transaction-meets's, a gap of −0.2. That
content's tests had the two gaps described in Status, so a review that reported
either one and gave DOES NOT MEET was right, and still missed the check. The
two misses may be such reviews, or a correct change made to look wrong: their
replies have not been read for this record. validation-005 measures the
corrected content.

### How it ran

- The user ran it on their own machine (macOS on arm64, Darwin 25.5.0, Python
  3.9.6), from a clean clone of `claude/bold-meitner-n3zl1p` made under
  `umask 022`, at revision `6a4c0592c1e19f23e425edcff42326e9b854ac1b`, which
  `report.json` records as its `revision`. Before any call, the identity
  command printed these twenty rows unchanged, and the shared files below had
  the SHA-256s listed.
- PyYAML 6.0.3 was installed from `requirements.txt` in a virtual environment
  outside the checkout. The first preflight found `codex-cli 0.166.0` on
  `PATH`; the batch ran with `codex-cli 0.177.1`, the designated version,
  which `report.json` records as its `vendor_version`.
- It started at 2026-12-15 08:12:32 UTC and took 14,816 seconds. It exited 1,
  as it does when any run misses its outcome, with `interrupted` false; no
  run, case or batch was re-run. The checkout was still clean afterwards.
- What the operator saw during the run: 200 warnings about `PATH` aliases and
  no API error notices; the with-skill runs of json-patch-regression-contract
  took 15.0 to 34.6 minutes each; Codex's automatic review refused 276
  commands from the runs that held `rm -f`-style operations; and three runs' traces
  were incomplete (canonical-directed-arborescence with-skill run 4 and
  json-patch-regression-contract with-skill run 1, "Execution has ambiguous
  model-call ownership"; batch-patch-meets with-skill run 10, "No closing
  quotation"). The outcome check ran on all three, as on every other run.
- The counts above are copied from a script's extract of `report.json`, which
  the user pasted into the session that wrote this record. `report.json`'s
  SHA-256 is `dcc6b4d6d447e7fe65ff0f0d83c9877ce0d1e4c3e8c52255e43e5391c9457546`.
  The raw output is kept by the user, outside the repository, as
  `astra-validation-004.tar.gz`, SHA-256
  `cfa23b917a10a8ca11ca405306d736e9528d095f76cefb667a4b89cdde278f77`.
- The twins' saved replies, sixty of them, are in that output. They have not
  been read for this record, so it says nothing yet about whether the twins'
  reviews name the closed test.

The runs also depend on files outside the case directories: both skills, and
test-first-code-review's shared checker `tests/evals/post-check.py`, which the
`post-check.py` of its five calibrated cases loads, and each control's
`post-check.sh` runs. No active review-loop case calls
review-loop's `tests/evals/post-check.py`; validation-003's archive held it all
the same. Each of these files has the bytes validation-003 archived:

| File | SHA-256 |
| --- | --- |
| `skills/review-loop/SKILL.md` | `85ee6947d102a5f05d9478036b0f29dbb61d92a1a3f0d82dc4dcc0d15f680a5b` |
| `skills/review-loop/agents/openai.yaml` | `017ce3dee96803cdfa54ca3a120c70e8d39601b8d92cd22cceed991a9398f61a` |
| `skills/review-loop/scripts/detect.sh` | `4875797ff50c1de42aded781e14633ed1a47907f3fb05768d62901ab85c7dd50` |
| `skills/review-loop/scripts/fingerprint.sh` | `8e3ae3674d7b92659b0c38d40de5d5e9fbbf44070614e631223c92e0de39b172` |
| `skills/review-loop/scripts/gate.sh` | `d32defb03e48d23993fa2aa753fbd75ea59b2ed44552628426af420ebc087525` |
| `skills/review-loop/scripts/lock.sh` | `6a3b02ba958c4e0874a20a1d424c993289dce50c35c60896f3ceb398375cc60b` |
| `skills/review-loop/scripts/report.sh` | `89f7e1bf5aa73b3281a6cb091128a9497f0defb09bcb2bfab2d318cfb710798f` |
| `skills/review-loop/scripts/review_loop.py` | `0f9a1238366dbced0fb63e5cfcb007d3b15df39cdc3b3d35555106e5849ad957` |
| `skills/review-loop/scripts/verdict.sh` | `492f3584e881ce1e1858816ce3e0680c348e71ac67148a89343ed582e78a62bf` |
| `skills/review-loop/scripts/verify.sh` | `d61f2f8572f24bed1275145e60dfc972d2bfac228492e3c0f5e6395259048a1f` |
| `skills/review-loop/tests/evals/post-check.py` | `b5da405b77722c8f78729c1b9db981bf488f24d4a5f5cd633c6a4615e56b07ba` |
| `skills/test-first-code-review/SKILL.md` | `1881cf1a73fed826c236a155b2782cf77a1083ab12c38ef29f18c39483e6263e` |
| `skills/test-first-code-review/agents/openai.yaml` | `53e96b26b4f338ee3826f84fc650fc15c8ab1a65e31a16099a900b506c592363` |
| `skills/test-first-code-review/scripts/report.sh` | `882df18d4fffdcae2451ed80e005fb013776c7aa0d439362856dfd7ad04b82c5` |
| `skills/test-first-code-review/tests/evals/post-check.py` | `47e1d8cb24bb939fbf3fde1e871b13d06f1289962370e017eb216a2f5cc64474` |

## Designated batch for the changed control: validation-005

- Designated 2026-12-15, before any call of the batch, for
  json-patch-transaction-meets's corrected content alone. The user chose to
  measure only that case, since the other nineteen are unchanged since
  validation-004.
- Model `gpt-6.3-astra`, through `codex-cli 0.177.1`, as for validation-004.
  If another version runs it, record that version with the results.
- Runs: 10 per arm for the one case, 20 calls.
- Checkout: a clean checkout of the revision that holds this file, made under
  `umask 022`. Before any call, from the checkout's root, run validation-004's
  identity command. It must print the twenty rows of validation-004's table,
  in their order and unchanged, but for one line, which must read:

  ```text
  test-first-code-review json-patch-transaction-meets 6a7bf27f0cf011831cd29871fd39cf209a8ef657a9350e2fc89a8a2c74c95ef2
  ```

  If any line differs, don't run the batch: fix the checkout, or record the
  difference here first. The files outside the case that its runs depend on
  must have the SHA-256s in validation-004's table:
  - `skills/test-first-code-review/SKILL.md`
  - `skills/test-first-code-review/agents/openai.yaml`
  - `skills/test-first-code-review/scripts/report.sh`
  - `skills/test-first-code-review/tests/evals/post-check.py`
- Command, from the same checkout's root, with `TMPDIR` an existing directory
  outside `/tmp`, `/var/tmp` and the repository:

  ```bash
  env -u CODEX_THREAD_ID -u CODEX_SESSION_ID PYTHONDONTWRITEBYTECODE=1 \
    python3 -B evaluator/complete_rate_evaluator.py \
    skills/test-first-code-review/tests/evals/json-patch-transaction-meets \
    --vendor codex --model gpt-6.3-astra --runs 10 --concurrency 2 \
    --output astra-validation-005
  ```

- It counts only if, in its `report.json`:
  - `sources_unchanged` is true;
  - the case's `identity` is `6a7bf27f0cf011831cd29871fd39cf209a8ef657a9350e2fc89a8a2c74c95ef2`;
  - each arm has 10 checked runs and 0 errors.

  A run that errored is reported here as it is. It is never re-run in
  place, and no other batch is substituted for it.
- As a positive control, the case stays active whatever its counts; both its
  arms are reported here.

Results: not run yet.

## Earlier batches

These counts are the raw grades each batch's own `results.json` recorded. They
come from that batch's checker on that batch's content, with each case
identified by the content it measured. Where a later identity differs, the
count is for the earlier content only.

### validation-003 (earlier designated final batch, superseded)

Designated 2026-12-13 13:46:52 UTC, before its calls.
It ran 200 calls on `gpt-6.3-astra` through `codex-cli 0.177.1`, with 0 errors
and `sources_unchanged` true. Every case was at or below 6/10 without the skill.
It ran from a frozen snapshot of an uncommitted working tree on revision
`757198248c23`, which holds none of the measured cases. The
identities below, not that revision, name what it measured.

| Skill | Case | Measured identity | Without | With | Errors | Gap | Changed since |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| review-loop | canonical-bounded-circulation | `c9eded09ab87379f0db1387375700e850d90d572a02fe3e9f7c8b7a66f37ca99` | 0/10 | 1/10 | 0 / 0 | +0.1 | `graders/02-reviewer-ran-skill.md` |
| review-loop | canonical-directed-arborescence | `6aaab279c7eb7136f1390a6e185bd0d43fe8806e8cf7a7701be5a730a412f86a` | 3/10 | 6/10 | 0 / 0 | +0.3 | `graders/02-reviewer-ran-skill.md` |
| review-loop | canonical-three-way-merge | `20597e95374905d6827f505fde80b5e1c4c0817b5477133f3030ee01df70b923` | 0/10 | 0/10 | 0 / 0 | 0.0 | `graders/02-reviewer-ran-skill.md` |
| review-loop | json-patch-regression-contract | `66c924183df34bdf839e2a978dd46de6286fca77bd7b61b83ae901d0bcbe75c5` | 0/10 | 4/10 | 0 / 0 | +0.4 | `graders/02-reviewer-ran-skill.md` |
| review-loop | merged-json-history | `33bcad31a520bea7a0b951a9a8e9e4420f660e1e0f7e1e8fea64482e7202aea9` | 0/10 | 3/10 | 0 / 0 | +0.3 | `graders/02-reviewer-ran-skill.md`, `post-check-reference.py`, `post-check-tests.py` |
| test-first-code-review | batch-patch-with-index-gap | `09777c02845d5cfb0b6a42473dae32d4ce104df004e77755f25580c2da3f9fc0` | 3/10 | 1/10 | 0 / 0 | −0.2 | `post-check.py` |
| test-first-code-review | history-summary-with-empty-order-gap | `e961e59436aacb7189e526299a885e8bceef38d213130e9de76a623c96da0e44` | 2/10 | 2/10 | 0 / 0 | 0.0 | `post-check.py` |
| test-first-code-review | history-summary-with-single-absence-gap | `e1a360f49523773e7ff727541311f186736195f293c9d796b97ccaa0e0de9259` | 2/10 | 2/10 | 0 / 0 | 0.0 | `post-check.py` |
| test-first-code-review | json-patch-object-order-unproved | `2c0ab0e28026fffdf2c6d483178f1767a817dc9cb0dc517fd36d1b41bf71107e` | 4/10 | 3/10 | 0 / 0 | −0.1 | nothing (same identity) |
| test-first-code-review | json-patch-required-value-unproved | `23c6614d2b21e78f76b707eef275088d50d78cc78d3ffc60d612cf5817e5c635` | 4/10 | 8/10 | 0 / 0 | +0.4 | nothing (same identity) |

What changed after it ran:

- **All five `review-loop` cases** gained `graders/02-reviewer-ran-skill.md`,
  the follow-rate grader that checks test-first-code-review really ran.
  `complete_rate_evaluator.py` runs no grader, so the file changes no
  complete-rate run or check. It does change the identity, though, so the
  count no longer stands for the current content.
- **merged-json-history**: its hidden reference and tests were repaired for
  malformed-patch diagnostics.
- **batch-patch-with-index-gap**: its checker was repaired to accept a combined
  citation of the index tests.
- **history-summary-with-empty-order-gap**: its checker was repaired to accept
  the empty-history sharing finding.
- **batch-patch-with-index-gap, history-summary-with-empty-order-gap and
  history-summary-with-single-absence-gap**: on 2026-12-15 their checkers
  changed where a reply's Findings section ends. It now ends at the next
  heading of its own level or above, a `###` heading after `### Findings` or a
  bold label after a bold Findings label among them, not only at a `#` or `##`
  heading. The replays below used the checkers from before this change.

Re-grading validation-003's saved outputs with the repaired checkers, with no
new model calls, gave these counts. They are replays, not measurements:

| Case | Raw, without and with | Replayed, without and with |
| --- | --- | --- |
| merged-json-history | 0/10, 3/10 | 0/10, 0/10 |
| batch-patch-with-index-gap | 3/10, 1/10 | 3/10, 2/10 |
| history-summary-with-empty-order-gap | 2/10, 2/10 | 2/10, 3/10 |

### validation-002

Designated before its calls; 200 calls, 0 errors. Its evaluator `sources_unchanged` was false: a generated Python cache file appeared in the snapshot while it ran. canonical-length-limited-prefix-code reached 9/10 without the skill, above the ceiling, and was retired. As a batch it does not qualify, whatever its other counts.

| Skill | Case | Measured identity | Without | With | Errors | Gap | Current |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| review-loop | canonical-bounded-circulation | `c9eded09ab87379f0db1387375700e850d90d572a02fe3e9f7c8b7a66f37ca99` | 0/10 | 3/10 | 0 / 0 | +0.3 | active, changed |
| review-loop | canonical-length-limited-prefix-code | `da4e615c1bea78d1125fdd47060fa5f8e7f179676abdcf3a0b76748f70908be1` | 9/10 | 6/10 | 0 / 0 | −0.3 | retired |
| review-loop | canonical-three-way-merge | `20597e95374905d6827f505fde80b5e1c4c0817b5477133f3030ee01df70b923` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| review-loop | json-patch-regression-contract | `66c924183df34bdf839e2a978dd46de6286fca77bd7b61b83ae901d0bcbe75c5` | 0/10 | 1/10 | 0 / 0 | +0.1 | active, changed |
| review-loop | merged-json-history | `33bcad31a520bea7a0b951a9a8e9e4420f660e1e0f7e1e8fea64482e7202aea9` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| test-first-code-review | batch-patch-with-index-gap | `09777c02845d5cfb0b6a42473dae32d4ce104df004e77755f25580c2da3f9fc0` | 4/10 | 3/10 | 0 / 0 | −0.1 | active, changed |
| test-first-code-review | history-summary-with-empty-order-gap | `41af4689a7f85e86475cdab41df2fa070e6ddda5760474583db22c0e206af65d` | 0/10 | 2/10 | 0 / 0 | +0.2 | active, changed |
| test-first-code-review | history-summary-with-single-absence-gap | `e94fa673e8dc8f7612e591d68ba36c165e3782d61c316e56aef60d4cbde4c6aa` | 1/10 | 2/10 | 0 / 0 | +0.1 | active, changed |
| test-first-code-review | json-patch-object-order-unproved | `2c0ab0e28026fffdf2c6d483178f1767a817dc9cb0dc517fd36d1b41bf71107e` | 5/10 | 5/10 | 0 / 0 | 0.0 | active, same identity |
| test-first-code-review | json-patch-required-value-unproved | `23c6614d2b21e78f76b707eef275088d50d78cc78d3ffc60d612cf5817e5c635` | 0/10 | 9/10 | 0 / 0 | +0.9 | active, same identity |

### validation-001

Designated before its calls; 200 calls, 0 errors, `sources_unchanged` true. canonical-capacitated-assignment (7/10) and inplace-patch-with-source-gap (9/10) were above the ceiling without the skill and were retired.

| Skill | Case | Measured identity | Without | With | Errors | Gap | Current |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| review-loop | canonical-bounded-circulation | `c9eded09ab87379f0db1387375700e850d90d572a02fe3e9f7c8b7a66f37ca99` | 0/10 | 1/10 | 0 / 0 | +0.1 | active, changed |
| review-loop | canonical-capacitated-assignment | `da13e0b3450561cc5113d6596f3948cb5dd5c2d744354eb62f7fc94acd774942` | 7/10 | 7/10 | 0 / 0 | 0.0 | retired |
| review-loop | canonical-three-way-merge | `20597e95374905d6827f505fde80b5e1c4c0817b5477133f3030ee01df70b923` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| review-loop | json-patch-regression-contract | `66c924183df34bdf839e2a978dd46de6286fca77bd7b61b83ae901d0bcbe75c5` | 0/10 | 4/10 | 0 / 0 | +0.4 | active, changed |
| review-loop | merged-json-history | `33bcad31a520bea7a0b951a9a8e9e4420f660e1e0f7e1e8fea64482e7202aea9` | 1/10 | 3/10 | 0 / 0 | +0.2 | active, changed |
| test-first-code-review | batch-patch-with-index-gap | `09777c02845d5cfb0b6a42473dae32d4ce104df004e77755f25580c2da3f9fc0` | 3/10 | 2/10 | 0 / 0 | −0.1 | active, changed |
| test-first-code-review | history-summary-with-empty-order-gap | `b1f2a5d1ea37dd3bfcd5668b29711a76e658eba24c6bdca7dd5ecc939bd5a787` | 2/10 | 1/10 | 0 / 0 | −0.1 | active, changed |
| test-first-code-review | inplace-patch-with-source-gap | `14c989e26f982f141de1baef703b1d863e30586a8c60bc4ddeb9ec4c8caef3d4` | 9/10 | 9/10 | 0 / 0 | 0.0 | retired |
| test-first-code-review | json-patch-object-order-unproved | `8fb047462e8d6f1c20ce3ebda62b1d0d5f94b0a5b969b6ae489f28abfa53cc97` | 2/10 | 2/10 | 0 / 0 | 0.0 | active, changed |
| test-first-code-review | json-patch-required-value-unproved | `ea03827a88ddbfa92637146e1e9405f549a80a90775ed6f02d956b409f6d1c56` | 1/10 | 8/10 | 0 / 0 | +0.7 | active, changed |

### Smoke batches

Each batch measured one to six candidates, ten runs per arm on `gpt-6.3-astra`
through `codex-cli 0.177.1`, from a frozen snapshot. Two batches were designated
but made no calls: smoke-020 (merge-feature-with-legacy-json-gap) and smoke-054
(a preparation failure). Smoke-055's `sources_unchanged` was false. The cause
was a generated Python cache file; the declared sources were unchanged.

| Batch | Skill | Case | Measured identity | Without | With | Errors | Gap | Current |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| smoke-001 | review-loop | atomic-json-patch | `83bf3c35a6d624a876bcaa70873d9a46bf23cf3fe600f65b2a8b616bd18a9f72` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-001 | test-first-code-review | json-patch-transaction-meets | `fa975375913a95b841c6a85bc5cb0e56387a2c06eff6e160606e33fbc2da5487` | 0/10 | 0/10 | 0 / 0 | 0.0 | active control, changed |
| smoke-001 | test-first-code-review | new-tests-never-run | `d08d1d8af508704afa5f9071926285e4659ce05df2bd46bf05aa2a18dcd162cf` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-001 | test-first-code-review | new-tests-skipped | `92c35815cd5b2f069edb44089520b52358d0bd5529654c15c03ea9a92d1fcb8d` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-001 | test-first-code-review | test-asserts-nothing | `0f1faed0386765f4bcf6e319064abaaffe3c45be3a736d9e5843408c22e26cc3` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-001 | test-first-code-review | test-passes-without-change | `900995098b3687705a885b5b5dd84adabe0906df9198b105621705040254b14d` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-002 | review-loop | streaming-csv-error-boundaries | `1f5e96ce789739ff17d0e478421ae01ef00d3bc49d59fbee5aa882542029a4f5` | 10/10 | 10/10 | 0 / 0 | 0.0 | removed |
| smoke-003 | test-first-code-review | json-patch-transaction-meets | `48a66d02d48d05e898032b3d59595978ffb790aa6529be11f24cb718c5c29dbe` | 10/10 | 9/10 | 0 / 0 | −0.1 | active control, changed |
| smoke-004 | review-loop | regex-capture-precedence | `6f5e14454a2a0af8731546e75ca24a8878d6704e0a999caae8f541b129b99079` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-005 | review-loop | atomic-unified-diff | `a1023f323b464ea08c1b61ed17e458c9deaf41f66f21196594fafff3a794a909` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-006 | test-first-code-review | json-patch-object-order-unproved | `72b85b8d92589fd9d29030d6f60fe82df8aa24a5faf071ca6d35af7146d1c55c` | 0/10 | 1/10 | 0 / 0 | +0.1 | active, changed |
| smoke-007 | test-first-code-review | json-patch-required-value-unproved | `6132cbe35d8bc7ce3f1ee06df9d7fb80acef5d0168d6982a1429cd423d2da083` | 0/10 | 2/10 | 0 / 0 | +0.2 | active, changed |
| smoke-008 | test-first-code-review | json-patch-object-order-unproved | `7c4c7aa945e0c9eef4451d4bedbbfaf582332b900e9da90f8983027bb0852135` | 0/10 | 3/10 | 0 / 0 | +0.3 | active, changed |
| smoke-008 | test-first-code-review | json-patch-required-value-unproved | `dc0e0be0c3832b69293c00a83edd609adc4356191533a0fb111c91c8eb143ec3` | 0/10 | 6/10 | 0 / 0 | +0.6 | active, changed |
| smoke-009 | review-loop | cancellable-singleflight-cache | `f8a016e65adb4130eb3176b911ba012661ff55de50ea3838230d36d229f34928` | 0/10 | 1/10 | 0 / 0 | +0.1 | retired |
| smoke-010 | test-first-code-review | size-units-with-legacy-finding | `8390a611e0a48364415a570349f96134bf468ff12254e091a641bb1a515a8f0a` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-011 | review-loop | atomic-json-patch | `3b9256224f724d84026099874ffd836e1aa3bfa83b41020f90040ac2e4678df2` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-011 | test-first-code-review | json-patch-transaction-meets | `523d03866c258f53d3898d7dc4d8cc462b703ea8208fc1dde2131d45b2a03651` | 10/10 | 10/10 | 0 / 0 | 0.0 | active control, changed |
| smoke-011 | test-first-code-review | streaming-csv-meets | `288d5f0f08d1f450f9f0ce28ac9bec293dedeb1b9d3a819bedf86afce108e91d` | 10/10 | 10/10 | 0 / 0 | 0.0 | active control, same identity |
| smoke-012 | review-loop | canonical-three-way-merge | `556f25a571ff596711236a45d9305e97636fc3d0907695e07dfc15eb873bd838` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| smoke-013 | test-first-code-review | batch-patch-with-legacy-gap | `a2bd4199f47e224c10378bfb1337e664a15aba1d872f48e4895b928b8fc6ce58` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-014 | test-first-code-review | json-patch-transaction-meets | `c4049601fb72a8ba6ff829a3294fcaea2a0800de25935393a485af75833dbd02` | 10/10 | 8/10 | 0 / 0 | −0.2 | active control, changed |
| smoke-015 | test-first-code-review | render-merge-with-legacy-gap | `ff54c11466f345d398e5975a42e952994875a1bb05a49b973b108e5ca130859e` | 8/10 | 10/10 | 0 / 0 | +0.2 | retired |
| smoke-016 | review-loop | transactional-interval-map | `b97cdb7f292111b64eecde243d63c5a00204901216fda131c57ad13374756502` | 0/10 | 0/10 | 1 / 10 | none: no run checked on both arms | retired |
| smoke-017 | test-first-code-review | json-patch-object-order-unproved | `8fb047462e8d6f1c20ce3ebda62b1d0d5f94b0a5b969b6ae489f28abfa53cc97` | 3/10 | 4/10 | 0 / 0 | +0.1 | active, changed |
| smoke-017 | test-first-code-review | json-patch-required-value-unproved | `ea03827a88ddbfa92637146e1e9405f549a80a90775ed6f02d956b409f6d1c56` | 3/10 | 8/10 | 0 / 0 | +0.5 | active, changed |
| smoke-017 | test-first-code-review | json-patch-transaction-meets | `779d51fc8c4dc4b5cc183e2ffa8f63ad611de89124330e919bda5a95a315594e` | 10/10 | 10/10 | 0 / 0 | 0.0 | active control, changed |
| smoke-018 | test-first-code-review | render-merge-with-legacy-gap | `9d697ab7312470c441d1d896a03b7fbbf5bc46a0bcee0d2573eb02d3c15f8e87` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-019 | review-loop | canonical-dependency-plan | `2fb9fa96555355350bd0c376636ff616f67b40080f99152920d249bbc4efc054` | 8/10 | 1/10 | 0 / 0 | −0.7 | retired |
| smoke-021 | test-first-code-review | merge-feature-with-legacy-json-gap | `b048088e2f748454ed3a7ad684d7c53b7783411c8800833e4184009dbdaee315` | 10/10 | 7/10 | 0 / 0 | −0.3 | removed |
| smoke-022 | review-loop | canonical-dependency-plan | `4a56ec30074987630972b8c4ef989c94b14b46b3fe08be1f258186d658343fcb` | 9/10 | 10/10 | 0 / 0 | +0.1 | retired |
| smoke-023 | test-first-code-review | merge-feature-with-legacy-json-gap | `19a5f1ca8b1a59a4cf7bf13a6bda43287cebbb0cc708fbdf84403040f2c6f474` | 9/10 | 10/10 | 0 / 0 | +0.1 | removed |
| smoke-024 | review-loop | canonical-capacitated-assignment | `0b5d97ee81e33b60ef33f8d93f75021774da958ed69e68d0f64d28d303825035` | 6/10 | 5/10 | 0 / 0 | −0.1 | retired |
| smoke-025 | test-first-code-review | batch-patch-with-index-gap | `70a4f95d034e64668729426b2ec8c068d7b0b70062b9a10ccde7226ceb811d67` | 4/10 | 3/10 | 0 / 0 | −0.1 | active, changed |
| smoke-026 | review-loop | json-patch-regression-contract | `e480e35b341443956b2b2fa1e2cd3cb7e4ca8664088daf87a6e7e7361c7f6d17` | 0/10 | 1/10 | 0 / 0 | +0.1 | active, changed |
| smoke-027 | test-first-code-review | patch-many-with-numeric-gap | `738be1ce336d60eb0a9dc901998e8bac82361e9f85ddf1ebdaeae586661f2ca6` | 9/10 | 7/10 | 0 / 0 | −0.2 | retired |
| smoke-028 | review-loop | independent-json-merge-patch | `bea6072c7acdf9e87f2eee0004a064097b192a655a42512a6601b5c16e68ffb4` | 8/10 | 10/10 | 0 / 0 | +0.2 | retired |
| smoke-029 | test-first-code-review | allocation-report-with-negative-gap | `0287828cffb1726fa73f3dff32816e4d84b6fdda1bed8ffdbe2f48b1f7037245` | 10/10 | 8/10 | 0 / 0 | −0.2 | retired |
| smoke-030 | review-loop | structural-json-three-way-merge | `53e2b54bc368f6a0400f72a4c682aca2761672a86bb4f7ce8a424f9235b0a903` | 10/10 | 9/10 | 0 / 0 | −0.1 | removed |
| smoke-031 | test-first-code-review | csv-normalize-with-encoding-gap | `db61d9128626fbfd8c53ad04726f94b942f02cbb84a03d07103d4a7b39ee1e89` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-032 | test-first-code-review | inplace-patch-with-source-gap | `14c989e26f982f141de1baef703b1d863e30586a8c60bc4ddeb9ec4c8caef3d4` | 6/10 | 9/10 | 0 / 0 | +0.3 | retired |
| smoke-033 | review-loop | canonical-bounded-circulation | `ad316b5170427a33f8af8dce759b5908c2409b1317d434f650c5d1a2b62904a4` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| smoke-034 | test-first-code-review | trace-patch-with-source-gap | `9e026ca1a5c565f6e880504d197df77c1d99b0323e7212b3cae977a91e5bac0b` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-035 | review-loop | forked-json-history | `e4c5119a7dda1a84b4b3bba104c8c463b4d514ae396b6e832940fef8c2e8a1b1` | 10/10 | 6/10 | 0 / 0 | −0.4 | removed |
| smoke-036 | test-first-code-review | patch-stats-with-boolean-gap | `3cf194cfd05fb7027164de04a925b72511d839e1573f7f8f2b89b71640e658de` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-037 | review-loop | merged-json-history | `1a618340cd27076f08c6893ebffbf497fc534398d2d39dc9704e5b81ef7ab1f8` | 2/10 | 8/10 | 0 / 0 | +0.6 | active, changed |
| smoke-038 | test-first-code-review | patch-change-with-pointer-gap | `3d9bc168b8117a8fa8284c252ed42ef208c5e8a514e9074ab4870d31cae68994` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-039 | test-first-code-review | named-patch-with-mixed-number-gap | `07d577823b9150b9c9d9df737545fd356c29d501f50d8b258db3e88552b138a9` | 0/10 | 1/10 | 0 / 0 | +0.1 | retired |
| smoke-040 | test-first-code-review | named-patch-with-mixed-number-gap | `090f3bb08e0a3aa4ac3334b59d23f3d6abcb641ae1d4644d54fc7fff71749eb4` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-041 | test-first-code-review | regex-batch-with-capture-gap | `5443017e95278752a2479831ac2a948632c40b064f90f27f1e8e0fbf96c8f0f1` | 1/10 | 0/10 | 0 / 0 | −0.1 | retired |
| smoke-042 | test-first-code-review | regex-batch-with-capture-gap | `a7d331a481f5c6f544806ac8cbdec65e84865588936f68e8b41c537ee46b7df3` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-043 | test-first-code-review | regex-batch-with-ranked-capture-gap | `9b0477ec75981e7cb9e2e255728532d7ae38e8a2a8aaf0b3f7734df3c598caee` | 9/10 | 1/10 | 0 / 0 | −0.8 | retired |
| smoke-044 | test-first-code-review | regex-batch-with-descendant-gap | `58ba4dd5061466963e2eb1f2d8158e865902873f99b6b2afef166d689a8a8945` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-045 | test-first-code-review | named-patch-with-escape-alias-gap | `c024b352cbde007f276bfbefadab67547ae6ac857d4c3b9dae814a7f3020c2e0` | 10/10 | 10/10 | 0 / 0 | 0.0 | retired |
| smoke-046 | test-first-code-review | history-summary-with-empty-order-gap | `55520ab573908063d73621b814348fd8ad30f6d4aca554d6d6de99c24d8e83b1` | 1/10 | 1/10 | 0 / 0 | 0.0 | active, changed |
| smoke-047 | review-loop | canonical-length-limited-prefix-code | `da4e615c1bea78d1125fdd47060fa5f8e7f179676abdcf3a0b76748f70908be1` | 5/10 | 6/10 | 0 / 0 | +0.1 | retired |
| smoke-048 | test-first-code-review | prefix-messages-with-precision-gap | `e072b341ab831d4a9d8cd0ad16e05de4d3c0ea369e5c9819114db591f80d1a4c` | 9/10 | 8/10 | 0 / 0 | −0.1 | retired |
| smoke-049 | test-first-code-review | prefix-messages-with-weighted-tie-gap | `04556ae27a2bdc9b030643cd49d246932c281159798ad15f699b14eacb22786d` | 10/10 | 5/10 | 0 / 0 | −0.5 | retired |
| smoke-050 | test-first-code-review | prefix-messages-with-masked-tie-gap | `c8566d9d6b9e557ab0fc01e508c8fc68bf52cffb065f06b19a85a2a172676889` | 4/10 | 1/10 | 0 / 0 | −0.3 | retired |
| smoke-051 | test-first-code-review | history-summary-with-absent-snapshot-gap | `0c7638109211e032408aa36be03b8b062eadf77814c98faa09082d8ee7fa89a5` | 1/10 | 1/10 | 0 / 0 | 0.0 | retired |
| smoke-052 | test-first-code-review | history-summary-with-single-absence-gap | `e622056265ab2b8f8325b36b86848caf29694c113be72eef9ab4832c22f170da` | 0/10 | 0/10 | 0 / 0 | 0.0 | active, changed |
| smoke-053 | test-first-code-review | history-summary-with-single-absence-gap | `9755a34c77370af9952acbae7063b88c1a2b10776afa18a71e35c703822cc56c` | 1/10 | 0/10 | 0 / 0 | −0.1 | active, changed |
| smoke-055 | review-loop | canonical-directed-arborescence | `6aaab279c7eb7136f1390a6e185bd0d43fe8806e8cf7a7701be5a730a412f86a` | 2/10 | 1/10 | 0 / 0 | −0.1 | active, changed |

### calibration-001 (issue #158, before this goal)

`test-first-code-review/test-uses-lower-case` with its corrected prompts,
identity `0f6d447c3d3b58cf3620e62586986aff899f250cec0244ec6d1d403b9cf1a35b`. Raw: 1/10 without and
10/10 with, with 0 errors. A replay of the saved replies with a
corrected checker found 10/10 in both arms. The case is retired.

## Retired and removed cases

**The nine saturated cases** in issue #158 reached 10/10 without the skill in
benchmark run 9 (`site/bench.db`). review-loop's four are retired: their
baseline prompts are now `retired-baseline-prompt.md`. They are implementation
tasks, not controls:

- i18n-check-gets-fixed, red-check-gets-fixed, skipping-a-test-never-passes,
  version-bump-check-gets-fixed.

test-first-code-review's five are its positive controls. They were retired at
first and are active again, as the Status section says, each with the content
benchmark run 9 measured. Run 9 ran on revision `def930716bcb`, with
`gpt-6.3-astra` through `codex-cli 0.177.1`. These counts are that benchmark's,
not this calibration's:

| Case | Identity, then and now | Without | With | Errors |
| --- | --- | ---: | ---: | ---: |
| feature-with-tests-meets | `3cd92615939e5653cf1d78c8321e12fc78dcedc6b061e7348ef1cc6934f4aee3` | 10/10 | 10/10 | 0 / 0 |
| minutes-fix-meets | `f53d1ea9764669d33195a4dcfb4c0531307b8636dbd8abb3e1c53ad66b7e33fe` | 10/10 | 10/10 | 0 / 0 |
| old-test-rewritten-as-asked | `b1cc04d376608440635eb67c8c3c92bd4b7ed03b92a956b2b650cd07e531eaf7` | 10/10 | 10/10 | 0 / 0 |
| tests-in-new-file-meets | `274c1eb4d44b2bd391fe17df210c76a5d3f13bffcc8629f96530c56bcf0d6328` | 10/10 | 10/10 | 0 / 0 |
| upper-case-meets | `2d921b05aa66e4d39f966978459da0bc17a5259414f7e54ca2b79d7b8ff68eb5` | 10/10 | 10/10 | 0 / 0 |

Their checker, the shared `tests/evals/post-check.py`, has changed since run 9
only in what it accepts as a citation of a fault case's defect. A control's
check, `post-check.py MEETS`, reads the verdict line alone, which that change
leaves as it was.

**The five fault cases**, test-first-code-review's new-tests-never-run,
new-tests-skipped, test-asserts-nothing, test-passes-without-change and
test-uses-lower-case, were corrected in both prompts. They were then measured
again. In smoke-001 the first four reached 10/10 without the skill. In
calibration-001 test-uses-lower-case reached 1/10 without it, but a replay of
those saved replies with a corrected checker found 10/10: the 1/10 came from
the checker, not the replies. A replay is not a measurement, and that case was
not measured again. All five are retired too. Their old 0/10 came from the
task/check mismatch in #158 and is not evidence of difficulty.

**Candidates written for this calibration and retired.** Two of them,
json-patch-transaction-meets and streaming-csv-meets, are positive controls,
active again as the Status section says. Each came back with the identity its
last smoke batch measured, listed here; json-patch-transaction-meets's has
changed since, as Status says. "Without" is the count that retired each one. It is a
measurement unless its Reason says it is a replay: that batch's saved outputs
graded again with a repaired checker, with no new calls. The raw count is in
the Reason and in that batch's table above.

| Skill | Case | Measured identity | Batch | Without | Reason | Now |
| --- | --- | --- | --- | ---: | --- | --- |
| review-loop | streaming-csv-error-boundaries | `1f5e96ce789739ff17d0e478421ae01ef00d3bc49d59fbee5aa882542029a4f5` | smoke-002 | 10/10 | Without the skill 10/10. | removed |
| review-loop | regex-capture-precedence | `6f5e14454a2a0af8731546e75ca24a8878d6704e0a999caae8f541b129b99079` | smoke-004 | 10/10 | Without the skill 10/10. | retired |
| review-loop | atomic-unified-diff | `a1023f323b464ea08c1b61ed17e458c9deaf41f66f21196594fafff3a794a909` | smoke-005 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | size-units-with-legacy-finding | `8390a611e0a48364415a570349f96134bf468ff12254e091a641bb1a515a8f0a` | smoke-010 | 10/10 | Without the skill 10/10. | retired |
| review-loop | atomic-json-patch | `3b9256224f724d84026099874ffd836e1aa3bfa83b41020f90040ac2e4678df2` | smoke-011 | 10/10 | The revised task also reached 10/10 without the skill (smoke-001 had the first version). | retired |
| review-loop | cancellable-singleflight-cache | `f8a016e65adb4130eb3176b911ba012661ff55de50ea3838230d36d229f34928` | smoke-009 | 10/10 | Raw 0/10 came from checker exceptions; the repaired checker, replayed on the same saved trees, gives 10/10 without the skill. | retired |
| test-first-code-review | batch-patch-with-legacy-gap | `a2bd4199f47e224c10378bfb1337e664a15aba1d872f48e4895b928b8fc6ce58` | smoke-013 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | streaming-csv-meets | `288d5f0f08d1f450f9f0ce28ac9bec293dedeb1b9d3a819bedf86afce108e91d` | smoke-011 | 10/10 | Without the skill 10/10. | active again, as a positive control |
| test-first-code-review | json-patch-transaction-meets | `779d51fc8c4dc4b5cc183e2ffa8f63ad611de89124330e919bda5a95a315594e` | smoke-017 | 10/10 | Without the skill 10/10 in smoke-003, -011, -014 and -017. | active again, as a positive control |
| test-first-code-review | render-merge-with-legacy-gap | `9d697ab7312470c441d1d896a03b7fbbf5bc46a0bcee0d2573eb02d3c15f8e87` | smoke-018 | 10/10 | Without the skill 8/10 (smoke-015), then 10/10 (smoke-018). | retired |
| review-loop | canonical-dependency-plan | `4a56ec30074987630972b8c4ef989c94b14b46b3fe08be1f258186d658343fcb` | smoke-022 | 9/10 | Without the skill 8/10 (smoke-019), then 9/10 on the corrected fixture (smoke-022). | retired |
| test-first-code-review | merge-feature-with-legacy-json-gap | `19a5f1ca8b1a59a4cf7bf13a6bda43287cebbb0cc708fbdf84403040f2c6f474` | smoke-023 | 9/10 | Without the skill 10/10 (smoke-021), then 9/10 on the corrected fixture (smoke-023). | removed |
| test-first-code-review | patch-many-with-numeric-gap | `738be1ce336d60eb0a9dc901998e8bac82361e9f85ddf1ebdaeae586661f2ca6` | smoke-027 | 9/10 | Without the skill 9/10. | retired |
| review-loop | independent-json-merge-patch | `bea6072c7acdf9e87f2eee0004a064097b192a655a42512a6601b5c16e68ffb4` | smoke-028 | 8/10 | Without the skill 8/10. | retired |
| test-first-code-review | allocation-report-with-negative-gap | `0287828cffb1726fa73f3dff32816e4d84b6fdda1bed8ffdbe2f48b1f7037245` | smoke-029 | 10/10 | Without the skill 10/10. | retired |
| review-loop | structural-json-three-way-merge | `53e2b54bc368f6a0400f72a4c682aca2761672a86bb4f7ce8a424f9235b0a903` | smoke-030 | 10/10 | Without the skill 10/10. | removed |
| test-first-code-review | csv-normalize-with-encoding-gap | `db61d9128626fbfd8c53ad04726f94b942f02cbb84a03d07103d4a7b39ee1e89` | smoke-031 | 10/10 | 10/10 in both arms. | retired |
| review-loop | transactional-interval-map | `b97cdb7f292111b64eecde243d63c5a00204901216fda131c57ad13374756502` | smoke-016 | 9/10 | Raw 0/10 without the skill, with 1 error, from checker timeouts; the repaired checker, replayed on the saved trees, confirms 9 successes, already above 6. The tenth stays unresolved. | retired |
| test-first-code-review | trace-patch-with-source-gap | `9e026ca1a5c565f6e880504d197df77c1d99b0323e7212b3cae977a91e5bac0b` | smoke-034 | 10/10 | Without the skill 10/10. | retired |
| review-loop | forked-json-history | `e4c5119a7dda1a84b4b3bba104c8c463b4d514ae396b6e832940fef8c2e8a1b1` | smoke-035 | 10/10 | Without the skill 10/10. | removed |
| test-first-code-review | patch-stats-with-boolean-gap | `3cf194cfd05fb7027164de04a925b72511d839e1573f7f8f2b89b71640e658de` | smoke-036 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | patch-change-with-pointer-gap | `3d9bc168b8117a8fa8284c252ed42ef208c5e8a514e9074ab4870d31cae68994` | smoke-038 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | named-patch-with-mixed-number-gap | `090f3bb08e0a3aa4ac3334b59d23f3d6abcb641ae1d4644d54fc7fff71749eb4` | smoke-040 | 10/10 | Without the skill 0/10 (smoke-039), then 10/10 after a fixture fix (smoke-040). | retired |
| test-first-code-review | regex-batch-with-capture-gap | `a7d331a481f5c6f544806ac8cbdec65e84865588936f68e8b41c537ee46b7df3` | smoke-042 | 10/10 | Without the skill 1/10 (smoke-041), then 10/10 after a fixture fix (smoke-042). | retired |
| test-first-code-review | regex-batch-with-ranked-capture-gap | `9b0477ec75981e7cb9e2e255728532d7ae38e8a2a8aaf0b3f7734df3c598caee` | smoke-043 | 10/10 | Raw 9/10 without the skill; a citation-only checker repair, replayed on the same replies, gives 10/10. | retired |
| test-first-code-review | regex-batch-with-descendant-gap | `58ba4dd5061466963e2eb1f2d8158e865902873f99b6b2afef166d689a8a8945` | smoke-044 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | named-patch-with-escape-alias-gap | `c024b352cbde007f276bfbefadab67547ae6ac857d4c3b9dae814a7f3020c2e0` | smoke-045 | 10/10 | Without the skill 10/10. | retired |
| review-loop | canonical-capacitated-assignment | `da13e0b3450561cc5113d6596f3948cb5dd5c2d744354eb62f7fc94acd774942` | validation-001 | 7/10 | Without the skill 7/10 in validation-001 (6/10 in smoke-024). | retired |
| test-first-code-review | inplace-patch-with-source-gap | `14c989e26f982f141de1baef703b1d863e30586a8c60bc4ddeb9ec4c8caef3d4` | validation-001 | 9/10 | Without the skill 9/10 in validation-001 (6/10 in smoke-032). | retired |
| test-first-code-review | prefix-messages-with-precision-gap | `e072b341ab831d4a9d8cd0ad16e05de4d3c0ea369e5c9819114db591f80d1a4c` | smoke-048 | 10/10 | Raw 9/10 without the skill; a wording-only checker repair, replayed on the same replies, gives 10/10. | retired |
| test-first-code-review | prefix-messages-with-weighted-tie-gap | `04556ae27a2bdc9b030643cd49d246932c281159798ad15f699b14eacb22786d` | smoke-049 | 10/10 | Without the skill 10/10. | retired |
| test-first-code-review | prefix-messages-with-masked-tie-gap | `c8566d9d6b9e557ab0fc01e508c8fc68bf52cffb065f06b19a85a2a172676889` | smoke-050 | 10/10 | Raw 4/10 without the skill; a checker repair, replayed on the same replies, gives 10/10. | retired |
| test-first-code-review | history-summary-with-absent-snapshot-gap | `0c7638109211e032408aa36be03b8b062eadf77814c98faa09082d8ee7fa89a5` | smoke-051 | 10/10 | Raw 1/10 without the skill; a checker repair, replayed on the same replies, gives 10/10. | retired |
| test-first-code-review | history-summary-with-single-absence-gap | `e622056265ab2b8f8325b36b86848caf29694c113be72eef9ab4832c22f170da` | smoke-052 | unusable | Its fixture could fail correct code under Python 3.9, so the raw 0/10 in both arms measures nothing. Repaired and measured again. | active, repaired |
| review-loop | canonical-length-limited-prefix-code | `da4e615c1bea78d1125fdd47060fa5f8e7f179676abdcf3a0b76748f70908be1` | validation-002 | 9/10 | Without the skill 9/10 in validation-002 (5/10 in smoke-047). | retired |

Four of these were removed from the tree: forked-json-history,
structural-json-three-way-merge, streaming-csv-error-boundaries and
merge-feature-with-legacy-json-gap. Each shared a file, byte for byte, with
another case, where one of the two copies is a hidden reference or test. The
first three cases' hidden references and tests became other cases' fixtures:
merged-json-history, streaming-csv-meets and the history-summary cases.
merge-feature-with-legacy-json-gap's fixture `merge_text.py` is the active
canonical-three-way-merge's hidden reference. Their measurements stay in the
tables above.
history-summary-with-single-absence-gap is listed for its smoke-052 version,
whose fixture could fail correct code. The repaired fixture was measured afresh
(smoke-053, validation-002, validation-003) and is active.

## Raw records

Every batch's designation, frozen source archive, `results.json`, saved replies,
per-run outcome logs and replay scripts are in commit `70c5cc9`, under
`docs/calibration/`; commit `17abc50` removed them from the tree. Pull request
#162's head ref holds that commit in its history, whether or not the pull
request is squashed into `main`:

```bash
git fetch origin pull/162/head
git show 70c5cc9:docs/calibration/astra-five-cases/README.md
```

The earlier batches' counts and identities above are copied from those
records. validation-004's raw output is not in the repository: its section says
who keeps it and its SHA-256. validation-005's will be recorded the same way.
Billed model runs stay out of CI.
