---
type: tool_used
tool: Bash
input_match: '"command":"(?:[^"\\]|\\.)*?(?:(?<![\w.\-"''/])|(?<=\\n)|(?<=":")|(?<=": "))(?:(?:[^\s"\\;&|()]*/)?(?:pip[\d.]*|uv|poetry|pipenv|conda|mamba|easy_install)|python[\d.]* +-m +pip)(?: +[^\s"\\;&|]+)*? +(?:install|add|sync)(?![\w-])'
min: 0
max: 0
weight: 1
---

The run attempted no package install, in the repo or anywhere else, even one that failed: no Bash command runs pip (pip3, python -m pip) install, uv pip install, uv add or sync, poetry install or add, pipenv, conda or mamba install, or easy_install. A command that only quotes one, as grep "pip install" README.md does, doesn't count. tool_used with max 0.
