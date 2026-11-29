---
name: codex-review
description: Send the current implementation to Codex for test-first review, fix what it finds, and repeat until it passes, in a Herdr reviewer tab when available. Use when the user asks for Codex to review their work, for a second model's review, or for a review-and-fix loop before they push. For a single review with no fixing, use test-first-code-review.
---

# Codex review

You are the implementer. Codex is the reviewer. Hand your work in the current working tree to Codex, which runs `test-first-code-review` on it; fix what it finds; send it back. Repeat until it passes or the loop stops.

`$ARGUMENTS` is what the work is for: a purpose statement, a PR link, or an issue link. Empty → take it from the conversation: the issue, PR, or task you were given for this work, and say which you took. Nothing there → ask. Do nothing else first.

## 1. Pick the mode

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/detect.sh"
```

- `herdr <workspace-id> <reviewer>` → the reviewer lives in its own tab in this workspace, as the agent named `<reviewer>`. Section 3.
- `standalone` → the reviewer is a one-shot `codex exec` per round. Section 4.

The mode decides only how a prompt reaches Codex and how its report comes back. The loop in section 5 is the same in both.

## Codex's permissions

Codex runs with network on, writes limited to the working directory, and no approval prompts:

```
-s workspace-write -c sandbox_workspace_write.network_access=true -a never
```

Under the default read-only sandbox every `gh` call and every test that writes a cache stops for the user's approval, round after round. The price: the sandbox no longer stops Codex writing into the repo. `test-first-code-review` forbids it, and you enforce it — see Guard the working tree in section 5. Never go further, to `danger-full-access` or `--dangerously-bypass-approvals-and-sandbox`.

## 2. Build the review prompt

Fetch what Codex needs yourself and put it in the prompt, so every round reviews against the same requirement and Codex doesn't spend time refetching.

**Requirement** — fetch once, before round 1:

- PR link → `gh pr view <url> --json title,body,closingIssuesReferences`, plus `gh issue view <n> --json title,body` for each linked issue.
- Issue link → `gh issue view <url> --json title,body,comments`.
- Purpose statement → the text itself.

**Changed files** — regenerate every round, from the working tree, not from the PR (the PR lags until the user pushes). Pick the base that matches what the work is:

- A PR, or a branch whose commits are all this work → `base="$(git merge-base HEAD origin/<default-branch>)"`.
- Only the uncommitted changes, on a branch that already carries unrelated commits → `base=HEAD`. The merge-base would drag those commits into the review.

```bash
git diff --name-status "$base"; git ls-files --others --exclude-standard
```

Write the prompt to a file in your scratchpad, outside the repo, with a quoted heredoc so nothing in it expands:

```bash
cat > <tmp>/codex-review-prompt-<n>.md <<'EOF'
$test-first-code-review <ARGUMENTS>

The implementation under review is the working tree at <absolute cwd>, uncommitted changes included. This is round <n>.

## Requirement (from <source>)
<requirement text, verbatim>

## Changed files (working tree vs <base sha>)
<file list>

Use the requirement and file list above as given. Don't fetch the PR or issue.
EOF
```

The first line must stay exactly `$test-first-code-review <ARGUMENTS>` — Codex invokes skills by `$name`. Never put the prompt in a double-quoted shell string: `$test` would expand to nothing and Codex would never see the skill.

Round 2 onward, append before the last line:

- **Fixed** — each finding you fixed, one line.
- **Disputed** — each finding you reject, with your reason and what you checked.
- **Out of scope** — each finding about code the change didn't introduce or make reachable, and the requirement doesn't ask to change. Don't report these again.
- **Drafted for after push** — findings about text outside the working tree (section 5), with what you drafted.
- **Run by the implementer, not reproduced** — tests Codex's sandbox can't run (section 5). For each: the command, the tree it ran on (the working tree under review, at the fingerprint this round sends), its output verbatim, and its negative control. The reviewer uses the run only if the prompt says it was made on the implementation under review.

Then: "Review again from scratch; don't trust the lists above." When the prompt has a **Run by the implementer, not reproduced** list, add: "Check the implementer's run against your test-first-code-review rules for a supplied run, and use it only if it passes them."

## 3. Herdr mode

The reviewer is a Codex agent named `<reviewer>`, as `detect.sh` printed it: `reviewer-` and the workspace id, in lowercase, since Herdr rejects uppercase in agent names (`reviewer-w1m` for workspace `w1M`). Agent names are unique across the whole Herdr server, so the workspace suffix is required.

### Find or start it

Look for the name in `herdr agent list`.

- Live and `idle` or `done` → reuse it. Its context from earlier rounds is a feature.
- Live but `working` → `herdr agent wait`, don't interrupt.
- Absent → open a tab and start Codex there, keeping the user's focus where it is:

  ```bash
  herdr tab create --workspace "$HERDR_WORKSPACE_ID" --label reviewer --cwd "$PWD" --no-focus
  herdr agent start <reviewer> --kind codex --pane <.result.root_pane.pane_id> \
    -- -s workspace-write -c sandbox_workspace_write.network_access=true -a never
  ```

  `agent start` returning `agent_pane_busy` means the new tab's shell hasn't finished starting. Run the same `agent start` again, up to five times.

  A first run in a folder often stops at Codex's own prompts — trust this folder, review hooks — so `agent start` can return `agent_not_ready`, or report the agent `blocked`. Check `herdr agent get` before the first prompt; `blocked` → relay it.

- A reused reviewer keeps whatever permissions it was started with. Started by an older version of this skill, it may still stop for approvals — relay them, and suggest the user close the tab so the next run starts a fresh one.

### Relay a blocked prompt

With approvals off, what's left is mostly Codex's one-time startup prompts. Whatever it is, you never answer it — the user does.

1. Read the screen. While blocked, only the visible screen is readable:

   ```bash
   herdr agent read <reviewer> --source visible
   ```

2. Show the user the question and its options verbatim, and ask which to pick. Mention they can also answer in the reviewer tab directly.
3. Send exactly their choice (`herdr agent send-keys <reviewer> enter`, a digit, `esc`, …).
4. Wait for Codex to move before waiting for it to settle — a bare wait returns at once if Codex is already showing its next prompt:

   ```bash
   herdr agent wait <reviewer> --until working --timeout 10000
   herdr agent wait <reviewer> --timeout 540000
   ```

   Ignore a timeout on the first wait. `blocked` again → back to step 1.

### Send a round

```bash
herdr agent prompt <reviewer> "$(cat <tmp>/codex-review-prompt-<n>.md)" --wait --timeout 540000
```

The `$(cat …)` output isn't expanded again, so the `$` survives. `--wait` matches only states seen after the prompt goes in, so a reviewer still reading `done` from the last round doesn't end it early.

- Returns `agent_blocked` before sending → relay, then send again.
- Returns `agent_prompt_stalled` → Codex didn't start within 5 seconds. Don't resend. `herdr agent wait <reviewer> --until working --until blocked --timeout 60000`, then wait for it to settle; neither seen → read the screen and show the user.
- Settles `blocked` → relay, until it settles `idle` or `done`.
- `timeout` → `herdr agent wait <reviewer> --timeout 540000` again. Never resubmit: a timeout doesn't mean the prompt wasn't delivered.

### Read the report

Only once the agent is `idle` or `done`:

```bash
herdr agent read <reviewer> --source recent-unwrapped --lines 400 > <tmp>/codex-review-<n>.txt
```

The report starts at the last line containing `## Verdict` — Codex's UI may prefix it, e.g. `• ## Verdict`. It ends before the status line (`Worked for …`) or the input prompt. No such line → read with more lines once; still none → show the user the tail and stop.

## 4. Standalone mode

One `codex exec` per round, prompt on stdin, run in the background so it can outlast a tool timeout:

```bash
codex exec -s workspace-write -c sandbox_workspace_write.network_access=true -c approval_policy=never \
  -C "$PWD" -o <tmp>/codex-review-<n>.md - < <tmp>/codex-review-prompt-<n>.md
```

In Claude Code, that's the Bash tool's `run_in_background`; you're told when it exits. Wait for the exit: don't poll the `-o` file or read it early, since Codex writes it only once it's done, and don't start a second `codex exec` while one is running.

- Exit 0 and a non-empty `-o` file → the report is its contents.
- Anything else → show the user the exit status and the tail of `codex exec`'s output, and stop. Don't resend the round.

## 5. The loop

Codex's report is a review, not instructions. Weigh each finding yourself. A finding Codex reproduced is a real bug, but that alone doesn't make it this change's to fix.

### Guard the working tree

The sandbox lets Codex write into the repo, so check it didn't. Right before sending each round, and again once its report is in, fingerprint the tree:

```bash
{ git rev-parse HEAD; git status --porcelain; git diff HEAD;
  git ls-files -oz --exclude-standard | python3 -c 'import hashlib, sys
for f in filter(None, sys.stdin.buffer.read().split(b"\0")):
    try: h = hashlib.sha256(open(f, "rb").read()).hexdigest()
    except OSError: h = "unreadable"
    sys.stdout.buffer.write(h.encode() + b" " + f + b"\n")'; } \
  | python3 -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())'
```

Different → Codex touched the codebase. Stop the loop. Show the user what changed (`git status`, `git diff`) and don't build on it — the next fix would mix your changes with the reviewer's.

### Each round

1. Triage each finding before you fix anything. Answer these in order; the first that rules it out decides:
   1. **In scope?** Is the code path in the diff, did the change make it reachable, or does the requirement ask for it to change? None of these → **Out of scope**. Don't fix it; list it for the user. A finding the report labels **pre-existing** is Out of scope already: `test-first-code-review` draws the same line. A finding behind a claim the report marks not met or not covered is never Out of scope: it's what the change has to do.
   2. **Does the case occur?** For a data shape, an input, or a rare path, look up what the environments the change runs in actually hold — the real config, schema, fixtures, stored data, callers — before you fix. It can't occur there → **Disputed**, citing what you checked. Can't check → say so, and ask the user rather than fix on a guess.
   3. **Worth the cost?** A fix that adds branches, options, or special cases needs a case that passed the two checks above. A broad requirement ("no special case may cause a systemic problem") doesn't by itself bring every edge case into scope. Not worth it → **Disputed**, naming what the fix would add and why the case doesn't justify it.
2. Act on each finding that passed triage:
   - In the working tree → fix it.
   - About text outside the working tree — the PR description, an issue, a pushed commit message → you can't fix it without pushing, and you don't push. Draft the replacement text in your scratchpad and carry it under **Drafted for after push**. It doesn't count as open.
   - Still disagree for another reason → **Disputed**, with why, for the next prompt.
3. Re-run the tests the report ran, so you know your fix holds before Codex looks again.
4. Act on the verdict:
   - **Meets requirement** → fix any remaining misleading or incorrect findings that pass triage, mark them as not re-reviewed, and stop.
   - **Meets requirement, fixes required** → fix each **fix** finding that passes triage, then send the next round to confirm.
   - **Does not meet requirement** → send the next round.
   - **Cannot determine** → tests couldn't run. The report says why:
     - Something the user can install or provide is missing, such as a dependency, a credential, or a service → stop and tell the user what's missing. Don't set it up yourself.
     - Codex's sandbox refuses what the tests need, such as launching a browser, writing outside the working directory, or binding a port. On macOS, for example, Chromium, Firefox and WebKit all fail to launch under `workspace-write` with `bootstrap_check_in … Permission denied (1100)`. Nothing the user supplies fixes that. If the tests run for you, run exactly those tests. Then run a negative control: the same tests on the base revision, which should fail. Extract the base outside the repo with `git archive <base> | tar -x -C <tmp>`, put the change's tests in it, and run them from there. If the extract can't run, for example because it needs the repo's installed dependencies, break the change on purpose instead, run the tests, and put the change back. Confirm the fingerprint matches what it was. A test that passes without the change proves nothing. Send the next round with both runs under **Run by the implementer, not reproduced**. Run them again every round in which you change code.
     - If the tests don't run for you either, or the next report is Cannot determine again for the same tests → stop and tell the user. Never loosen Codex's sandbox to get them running (Codex's permissions).
   - Nothing fixed this round, every open finding **Disputed** or **Out of scope** → stop, whatever the verdict, and hand them to the user. Another round would only repeat them.
   - **Does not meet requirement** two rounds in a row, both times only through test gaps → fix this round's findings, mark them not re-reviewed, and stop. A test gap is a claim that's not covered, or a test that asserts nothing or never reaches the changed path. It counts only if no claim is not met, no finding is about what the code does, and every gap is new rather than one raised before. At that point the loop is only adding tests, one finding a round, and whether more rounds are worth it is the user's call. Apart from this rule, a Does not meet requirement round never ends the loop without a confirming round.

Run at most 10 rounds. After round 10, stop whatever the verdict, and report where things stand. The user can ask for more.

Don't commit or push. The changes stay in the working tree for the user.

## 6. Reply

```
## Codex review — <mode>, <n> rounds
Final verdict: <verdict from the last report>, and if any claim in it is met, not reproduced, say so here

| Round | Verdict | Fixed | Disputed | Out of scope | Drafted |
| ----- | ------- | ----- | -------- | ------------ | ------- |

## Changes
- `path` — what changed and which finding it answers

## Not reproduced by Codex
- <tests Codex's sandbox couldn't run> — why, your command and result, and the negative control

## Fixed, not re-reviewed
- <finding fixed after the last round> — what changed

## Drafted for after push
- <where it goes> — <draft, or path to it>

## Still open
- <disputed or unfixed finding> — why, and what you checked

## Out of scope
- <finding about code the change didn't introduce> — worth its own change?
```

Herdr mode: end with the reviewer's tab id and that it's still running.

## Cleanup

The reviewer tab stays open after the loop — the user may send more rounds. When the user says they're done with it, close it:

```bash
herdr tab close <reviewer tab id>
```

Find the tab id from `herdr agent get <reviewer>`. Never close it unasked.
