# CSV records

`stream_csv.rows(chunks)` accepts byte chunks and yields lists of fields.
The current implementation handles plain, comma-separated records.
Run `make test`; CI also uses `.agents/review-loop/checks.txt`.
