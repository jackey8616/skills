#!/usr/bin/env bash
# Offline tests for .claude-plugin/, which makes this repo a Claude Code plugin
# and the marketplace that lists it: what `claude plugin validate` passes and
# an install then gets wrong, and what claude.ai refuses.
#
#   bash plugin.test.sh
set -uo pipefail
cd "$(dirname "$0")" || exit 1

python3 - <<'PY'
import json
import re
import subprocess
import sys
from pathlib import Path

results = []


def check(label, good, got=""):
    results.append(good)
    print(f"  ok   {label}" if good else f"  FAIL {label} — got: {got}")


plugin = json.loads(Path(".claude-plugin/plugin.json").read_text())
market = json.loads(Path(".claude-plugin/marketplace.json").read_text())
readme = Path("README.md").read_text()
entries = market["plugins"]
entry = entries[0]

print("the two manifests agree")
check("the marketplace lists one plugin", len(entries) == 1, entries)
check("under the plugin's own name: the skills' prefix and the install id are one word",
      entry["name"] == plugin["name"], (entry["name"], plugin["name"]))
check("from the repo's root, where skills/ is", entry["source"] == "./", entry["source"])

print("updates and source")
pinned = [w for w, d in (("plugin.json", plugin), ("the entry", entry)) if "version" in d]
check("no version is set, so each commit on main is a new one", not pinned, pinned)
repo = re.search(r'^REPO="(.+)"$', Path("install.sh").read_text(), re.M).group(1)
check("repository is install.sh's, where mine-deviation files its issues",
      plugin.get("repository") == f"https://github.com/{repo}", plugin.get("repository"))

print("every skill loads")
moved = [k for k in ("skills", "commands", "agents", "hooks") if k in plugin or k in entry]
check("no field moves a component off its default directory", not moved, moved)
hidden = [str(p) for p in Path("skills").iterdir() if p.is_dir() and not (p / "SKILL.md").is_file()]
check("every directory in skills/ holds a SKILL.md", not hidden, hidden)

print("claude.ai's limits")
tracked = subprocess.run(["git", "ls-files", "-z"], capture_output=True, text=True, check=True).stdout.split("\0")[:-1]
size = sum(Path(f).lstat().st_size for f in tracked if Path(f).is_symlink() or Path(f).exists())
check("no bin/ at the root: claude.ai refuses a plugin with one", not Path("bin").exists(), "bin/")
check("at most 5,000 files", len(tracked) <= 5000, len(tracked))
check("at most 200 MB", size <= 200_000_000, size)

print("README")
install = f"{plugin['name']}@{market['name']}"
check(f"gives the install id, {install}", install in readme, "absent")
check("gives the marketplace to add", f"claude plugin marketplace add {repo}" in readme, "absent")

failed = results.count(False)
print(f"\n{len(results) - failed} passed, {failed} failed")
sys.exit(bool(failed))
PY
