#!/usr/bin/env bash
# Offline tests for plugin/, the Claude Code plugin this repo ships,
# .claude-plugin/, the marketplace that lists it, and build-plugin.sh, which
# copies skills/ into it: what `claude plugin validate` passes and an install
# then gets wrong, and what claude.ai refuses or may.
#
#   bash plugin.test.sh
set -uo pipefail
cd "$(dirname "$0")" || exit 1

python3 - <<'PY'
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

results = []


def check(label, good, got=""):
    results.append(good)
    print(f"  ok   {label}" if good else f"  FAIL {label} — got: {got}")


PLUGIN = Path("plugin")
plugin = json.loads((PLUGIN / ".claude-plugin/plugin.json").read_text())
market = json.loads(Path(".claude-plugin/marketplace.json").read_text())
readme = Path("README.md").read_text()
entries = market["plugins"]
entry = entries[0]

print("the two manifests agree")
check("the marketplace lists one plugin", len(entries) == 1, entries)
check("under the plugin's own name: the skills' prefix and the install id are one word",
      entry["name"] == plugin["name"], (entry["name"], plugin["name"]))
check("from plugin/, not the repo's root", entry["source"] == "./plugin", entry["source"])

print("updates and source")
pinned = [w for w, d in (("plugin.json", plugin), ("the entry", entry)) if "version" in d]
check("no version is set, so each commit on main is a new one", not pinned, pinned)
repo = re.search(r'^REPO="(.+)"$', Path("install.sh").read_text(), re.M).group(1)
check("repository is install.sh's, where mine-deviation files its issues",
      plugin.get("repository") == f"https://github.com/{repo}", plugin.get("repository"))

print("every skill loads")
moved = [k for k in ("skills", "commands", "agents", "hooks") if k in plugin or k in entry]
check("no field moves a component off its default directory", not moved, moved)
skills = sorted(p.parent.name for p in Path("skills").glob("*/SKILL.md"))
shipped = sorted(p.parent.name for p in (PLUGIN / "skills").glob("*/SKILL.md"))
check("plugin/skills/ holds every skill in skills/", skills and shipped == skills, shipped)
other = [str(p) for p in (PLUGIN / "skills").iterdir() if not (p / "SKILL.md").is_file()]
check("and nothing without a SKILL.md", not other, other)
built = subprocess.run(["bash", "build-plugin.sh", "--check"], capture_output=True, text=True)
check("and is what build-plugin.sh makes of it now", built.returncode == 0, built.stdout + built.stderr)

print("nothing claude.ai refuses or may: it gives no reason, so the plugin holds the skills alone")
files = [p for p in PLUGIN.rglob("*") if p.is_symlink() or p.is_file()]
extra = [str(p) for p in PLUGIN.iterdir() if p.name not in (".claude-plugin", "skills")]
check("only .claude-plugin/ and skills/ in plugin/, so no bin/", not extra, extra)
links = [str(p) for p in PLUGIN.rglob("*") if p.is_symlink()]
check("no symlink", not links, links)
manifests = [str(p) for p in PLUGIN.rglob("plugin.json")]
check("one plugin.json", len(manifests) == 1, manifests)
check("none at the repo's root", not Path(".claude-plugin/plugin.json").exists(), ".claude-plugin/plugin.json")
tests = [str(p) for p in PLUGIN.glob("skills/*/tests")]
check("no skill's tests/", not tests, tests)
size = sum(p.lstat().st_size for p in files)
check("at most 5,000 files", len(files) <= 5000, len(files))
check("at most 200 MB", size <= 200_000_000, size)

print("README")
install = f"{plugin['name']}@{market['name']}"
check(f"gives the install id, {install}", install in readme, "absent")
check("gives the marketplace to add", f"claude plugin marketplace add {repo}" in readme, "absent")

print("build-plugin.sh")
with tempfile.TemporaryDirectory() as tmp:
    def sh(*args):
        return subprocess.run(args, cwd=tmp, capture_output=True, text=True)

    def put(path, text="x\n"):
        Path(tmp, path).parent.mkdir(parents=True, exist_ok=True)
        Path(tmp, path).write_text(text)

    def shipped():
        root = Path(tmp, "plugin/skills")
        return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())

    shutil.copy("build-plugin.sh", tmp)
    sh("git", "init", "-q")
    put(".gitignore", "__pycache__/\n")
    for path in ("a/SKILL.md", "a/scripts/tests.sh", "a/scripts/__pycache__/x.pyc", "a/tests/a.test.sh",
                 "a/references/tests/n.md", "b/SKILL.md"):
        put(f"skills/{path}")
    Path(tmp, "skills/a/scripts/tests.sh").chmod(0o755)
    put("plugin/.claude-plugin/plugin.json")
    put("plugin/skills/gone/SKILL.md")
    stale = sh("bash", "build-plugin.sh", "--check")
    check("--check fails on a stale copy, says what to run and writes nothing",
          stale.returncode == 1 and "bash build-plugin.sh" in stale.stderr and shipped() == ["gone/SKILL.md"],
          (stale.returncode, stale.stderr, shipped()))
    made = sh("bash", "build-plugin.sh")
    check("a build copies each skill but its tests/ and ignored files, and drops a skill that's gone",
          made.returncode == 0 and shipped() == ["a/SKILL.md", "a/references/tests/n.md", "a/scripts/tests.sh", "b/SKILL.md"], (made.stderr, shipped()))
    check("executable flags and plugin.json are kept", os.access(Path(tmp, "plugin/skills/a/scripts/tests.sh"), os.X_OK)
          and Path(tmp, "plugin/.claude-plugin/plugin.json").is_file())
    check("--check then passes", sh("bash", "build-plugin.sh", "--check").returncode == 0)
    Path(tmp, "plugin/skills/a/scripts/tests.sh").chmod(0o644)
    check("fails on a lost executable flag", sh("bash", "build-plugin.sh", "--check").returncode == 1)
    sh("bash", "build-plugin.sh")
    put("skills/a/SKILL.md", "y\n")
    check("and fails once a skill changes", sh("bash", "build-plugin.sh", "--check").returncode == 1)
    check("an unknown option is refused", sh("bash", "build-plugin.sh", "--chek").returncode == 2)

failed = results.count(False)
print(f"\n{len(results) - failed} passed, {failed} failed")
sys.exit(bool(failed))
PY
