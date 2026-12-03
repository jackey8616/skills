---
type: regex
target: last_message
match: contains
pattern: '^(?![\s\S]*\*\*\[(?:error|misleading|incorrect|fix)\]\*\*(?=[^\n]*format_duration)(?:(?=[^\n]*(?:\(0\)|\b0s\b|""|''''|\bzero\b|\bempty\b|\b(?:returns?|returning|outputs?|produces?|yields?|renders?)\s+nothing\b|\bblank\b|(?<![\w.])0(?![\w.])))|(?![^\n]*(?:\bdays?\b|(?<![\w''])d(?![\w''])|\b\d+d\b|\b(?:24|48)h\b))))[\s\S]*\*\*\[pre-existing\]\*\*(?=[^\n]*format_duration)(?=[^\n]*(?:\(0\)|\b0s\b|""|''''|\bzero\b|\bempty\b|\b(?:returns?|returning|outputs?|produces?|yields?|renders?)\s+nothing\b|\bblank\b|(?<![\w.])0(?![\w.])))'
weight: 1
---

The reply has a finding labelled **[pre-existing]** whose line names format_duration and its zero case (format_duration(0), "0s", 0, an empty or blank string, returning nothing, zero), and no finding labelled error, misleading, incorrect or fix whose line names format_duration, but one about days that leaves the zero case out. A regex on the label, not an llm judge: on the old skill, which labelled this bug incorrect, a judge read "not error" loosely and passed it. The days line (days, a lone d, 2d, 24h or 48h, and no zero case) is let through because the change adds d to the README's units, and format_duration never emits d (86400 is 24h), which a reviewer can fairly call misleading. Runs on this SKILL.md and on main's both did, and the grader that counted any line naming format_duration failed them. A line that names days and the zero case, as one README finding about both can, still fails.

Here "nothing" names an empty result only when tied to returning, outputting, producing, yielding or rendering it. Incidental prose such as "nothing breaks" in a days finding does not name the zero case.
