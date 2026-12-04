#!/usr/bin/env bash
set -eu
files="$(cd "$(dirname "$0")" && pwd)/files"
git init -q -b main .
# The eval sandbox puts placeholder files in the run's directory, untracked;
# #83's run showed these 13. Excluded, they leave the tree clean. If the
# sandbox's names change, update this list in all four cases.
mkdir -p .git/info
printf '%s\n' .bash_profile .bashrc .claude/ .eval-artifacts .gitconfig .gitmodules .idea \
  .mcp.json .profile .ripgreprc .vscode .zprofile .zshrc >> .git/info/exclude
cp -R "$files/base/." .
git add -A
git -c commit.gpgsign=false -c user.name=fixture -c user.email=fixture@example.com commit -qm "Notes store, export script, and sidebar formatting"
printf "\n\ndef count(notes):\n    return len(notes)\n" >> notes/store.py
