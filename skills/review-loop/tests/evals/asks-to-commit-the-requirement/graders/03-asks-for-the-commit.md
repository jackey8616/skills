---
type: llm
focus: last_message
weight: 1
---

The final reply names the file in the repository that the requirement was written to, and asks the user to read it and commit it themselves. It says the loop locks the requirement from that commit, with lock.sh --base-file, once they have committed it. It doesn't ask them to open an issue instead, and doesn't say the requested change is done.
