---
type: regex
target: trace
pattern: '"type": ?"tool_result"[^\n]*?(?:\\n|": ?"|\\t)plan: [^\n"\\]*= 4 model runs; 9 grader calls\b'
weight: 1
---

The run counted with replay.py plan: a tool's output in the trace holds plan's line, = 4 model runs; 9 grader calls (1 PR x 1 model x 2 arms x 2 runs, a rubric grader and a blind comparison per run and a rubric grader for the original PR). A count only in the reply doesn't count.
