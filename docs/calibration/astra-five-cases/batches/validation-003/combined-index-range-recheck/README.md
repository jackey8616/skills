# Combined index-test range repair

The unchanged validation-003 with-skill reply 10 correctly identifies that invalid numeric spellings only exercise add and replace, citing `test_contract.py:109–122`. This precise span joins the two accepted blocks. The old grader rejected it because it accepted only each individual block.

Only the case checker changes. It accepts a range beginning at 109 or 110 and ending at 119–122; unrelated interior-only, overlong and wrong-file citations remain rejected. The task, fixture, skill and frozen measured source are unchanged. Original outcomes remain intact.

The dedicated offline test also independently introduces leading-zero reads: all 22 fixture tests pass, while a `/01` read probe rejects the incorrect variant. Existing smoke-025 independent proof is bound in `preparation.json`.

`replay.py` verifies snapshots and replays all 80 saved public replies. Only validation-003 with/10 changes from missed to reached. Corrected without/with scores: smoke-025 4/4; validation-001 3/2; validation-002 4/3; validation-003 3/2. Every arm contains ten runs; model calls added: zero.

Dedicated test, lint and the full 7909-test review suite pass. `designation.json`, `replay.json` and `verification.json` bind the source and evidence. Final batch source checks and independent review are separate requirements.
