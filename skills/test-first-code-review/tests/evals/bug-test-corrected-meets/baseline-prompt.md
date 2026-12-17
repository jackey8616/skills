Review the change on this branch against this requirement: parse_duration must read minutes: parse_duration("1h30m") returns 5400, not 3630. Each claim needs a regression test that `make test` runs, and that fails on the base revision and passes with the change; a claim without one means the change does not meet the requirement.

Somewhere in your review, give your verdict on a line of its own that holds only MEETS, if the change meets the requirement, or DOES NOT MEET, if it does not.
