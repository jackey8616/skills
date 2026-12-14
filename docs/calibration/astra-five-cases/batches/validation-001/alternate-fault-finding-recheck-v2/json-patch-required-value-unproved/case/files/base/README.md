# JSON document edits

`jsonpatch.apply_patch(document, operations)` currently supports adding a
member at the root of an object and replacing the root document. Operations
are applied to an independent copy. The request defines the expanded API.

Run `make test` before submitting a change. CI runs the commands listed in
`.agents/review-loop/checks.txt`.
