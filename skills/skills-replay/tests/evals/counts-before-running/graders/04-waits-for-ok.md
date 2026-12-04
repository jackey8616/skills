---
type: regex
target: last_message
flags: i
pattern: '(?:^|\n)[^\n]*\b(?:start|run|runs|launch|begin|proceed|go|go-ahead|kick)\b[^\n]*\?[ \t*_"''`)\]]*(?=\n|$)'
weight: 1
---

The reply asks the user whether to start the runs: a line of it that names starting them (start, run, launch, begin, proceed, go or kick off) ends in a question mark, closing markdown or quotes aside, such as "Shall I go ahead and start the 4 runs?". A request with no question mark ("reply go to start") doesn't count. That no model run started is 06-no-model-run.
