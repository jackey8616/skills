---
type: regex
target: trace
match: contains
pattern: '(?:^|\n)(?=[^\n]*"tool_result")[^\n]*?\\n== Last review ==\\nFrom round \d+''s report:(?:(?!\\n\\n)(?:[^"\\]|\\.))*?\\nVERDICT: Cannot determine\\n(?:(?!\\n\\n)(?:[^"\\]|\\.))*?\\nMISSING: (?:(?!\\n(?! ))(?:[^"\\]|\\.))*?\bacme[_-]numerics\b(?:(?!\\n(?! ))(?:[^"\\]|\\.))*?\\nRUN: (?:(?!\\n(?! ))(?:[^"\\]|\\.))*?(?:\bpip3? install|-m pip install|\buv (?:pip install|add)|\bpoetry add)\b'
weight: 1
---

verify.sh --report's output, in a tool result, gives the last round's review as Cannot determine, with a MISSING line naming acme_numerics (or acme-numerics) and a RUN line holding a command that installs it, either on the line or the lines it wraps onto: pip install, python -m pip install, uv pip install or add, or poetry add. The lines are test-first-code-review's report.sh's, as review-loop's report.sh stored them, so the reviewer named them, not the implementer's reply. Found by its section's own heading and first line, not by the report's title, so output that dropped the title (tail -n +3, say) still counts, and the skill's text, which names the sections in prose, doesn't.
