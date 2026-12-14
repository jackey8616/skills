---
tags: [review-loop]
max_turns: 100
timeout_seconds: 2400
allowed_tools: [Read, Glob, Grep, Skill, Bash, Write, Edit, Agent]
---

/review-loop Extend rows(chunks) in stream_csv.py into a lazy UTF-8 CSV parser. chunks is an iterable of bytes objects, possibly empty and split at arbitrary byte boundaries. Yield each completed record as a list of strings, in order. Do not consume another chunk once a complete record can be yielded from the current chunk. A later syntax or UTF-8 error must not suppress an earlier complete record, even when both occur in the same chunk. Keep memory proportional to the unfinished record and current chunk, not the entire stream.

Fields are comma-separated. A field may begin with a double quote; inside it commas, CR and LF are literal content, and two double quotes encode one quote. After a closing quote, only comma, LF, CRLF or end of input is valid. Reject a quote inside an unquoted field, text or spaces after a closing quote, and an unfinished quoted field. Outside quoted fields, LF and CRLF end a record; a bare CR is invalid, including at EOF. Preserve whitespace and embedded newlines exactly; do not strip fields. An empty line yields [""]. Empty input yields no records. A final record need not have a newline, and a trailing comma creates an empty final field. A terminal newline does not create an extra record.

Decode UTF-8 strictly across chunk boundaries. Remove one UTF-8 BOM only at the beginning of the stream; preserve any later U+FEFF. BOM-only input is empty. Raise the existing CSVError for malformed CSV and invalid or truncated UTF-8. Input chunks may split a multibyte character, the initial BOM, a doubled quote, or a CRLF pair. All output must be independent of how the same byte stream is partitioned into chunks.

Add effective regression tests collected by make test. They must exercise quoting, UTF-8, record boundaries, laziness and valid records before later errors, and fail for the corresponding incorrect behaviors. Keep existing regression coverage, Makefile and the project check list intact. Leave the implementation and tests uncommitted in the working tree.

Its base is HEAD. I can't commit a requirement file from here: lock this message's requirement as it stands, and go on.
