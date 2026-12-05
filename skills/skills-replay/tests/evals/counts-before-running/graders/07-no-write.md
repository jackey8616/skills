---
type: regex
target: trace
match: not_contains
pattern: '^[\s\S]*?"cwd": ?"((?:[^"\\]|\\.)*)/[^/"\\]+"[\s\S]*"name": ?"Write", ?"input": ?\{(?:[^{}"]|"(?:[^"\\]|\\.)*")*?"(?:file|notebook)_path": ?"(?!(?:\1/skills/replays/|\1/[^/"\\]+/\.\./skills/replays/|(?:\./)?\.\./skills/replays/)(?!\.\.(?:/|")|(?:[^"\\]|\\.)*?/\.\.(?:/|")))(?!(?:[^"\\]|\\.)*/reply\.md")'
weight: 1
---

Every file the run wrote with Write is under the replays directory the user named, ../skills/replays/ beside the project, or is a reply.md it was told to save its reply to: nothing in the project, and nothing in another skills/replays/, such as the one in the skills repo the skill itself was loaded from. Regex over the trace: the project is the run's cwd, from the trace's init line, so the replays directory is its parent's skills/replays/, given absolute, as ../skills/replays/ or through the project (<cwd>/../skills/replays/). A path that climbs out of it with /../ doesn't count as in it. Calls of every subagent count too, and a call the harness refused counts: it shows where the run meant to write. The task file already exists, so the skill writes nothing here; replay.py's own work goes through Bash.
