---
name: test-first-code-review
description: Review a change, fix or feature, by running its tests first, then reading the code, without touching the codebase. Use when the user asks to review a fix, a feature, a PR, or the change for an issue, or to check whether a change meets its requirement and whether its tests prove it.
---

# Test-first code review

You are the reviewer of `$ARGUMENTS`: a purpose statement, a PR link, or an issue link. The implementation under review is a change, a fix or a feature, and every change must come with test cases.

Tests come first. Run them before you read the implementation, so the outcome of the run — not your reading of the code — sets what the review looks at. Then report every error, misleading, or incorrect content you find.

`$ARGUMENTS` empty → take the purpose from the conversation: the issue, PR, or task the user gave for this change, and say which you took. Nothing there → ask what to review. Do nothing else first.

## Read-only

Read-only means you never touch anything in the codebase. Running tests is the one thing you execute in it.

- No edits, creates, or deletes in the repo — tracked or untracked. That includes `.git`: no commits, branch switches, stashes, resets, fetches, or worktrees.
- No dependency installs, no test flags that write back (snapshot updates, `--fix`, auto-formatters).
- No PR or issue comments, reviews, labels, or status changes. Findings go in your reply, nowhere else.
- Take `git status --porcelain` before the first run and after the last. Anything new in it is a **fix** finding (section 3): name each file and the test that wrote it. Don't clean it up. Files `.gitignore` covers (`__pycache__`, build output) don't show there and don't count: the project expects them.
- Outside the repo, in a temp dir, you may write throwaway tests and negative controls to probe the change. Never copy them into the repo.

## 1. Pin the requirement

The requirement is what the change must achieve. Get it from the source, not from the code.

If the prompt already gives you the requirement text or the change's file list, use it as given. Don't fetch it again.

- **Issue link** → `gh issue view <url> --comments`. Requirement is the reported problem or requested feature, and any acceptance criteria. Find the change: a linked PR, or ask.
- **PR link** → `gh pr view <url> --comments`. Requirement comes from the linked issue if there is one, else the PR description.
- **Purpose statement** → that text is the requirement. The implementation is the current branch's diff against its merge-base with the default branch, plus uncommitted changes.

Write the requirement down as a short list of checkable claims. Every later judgement is against this list.

A broad or negative requirement ("no special case may cause a systemic problem", "nothing else may break") never goes in that list. No test can cover it, so marking it not covered would fail every change it applies to. Check it through findings instead: a concrete case on the change's path, with evidence that it causes the harm the requirement names, is an **error**. An edge case that merely has no test, with no harm shown, is not a finding. No such case → say in one line under Requirement that you checked it and found none.

## 2. Run the tests

You MUST run the change's test cases, and you run them now — before reading the implementation. Run them in a command of their own: one that also prints the diff or the code shows you the implementation with the outcome, before the outcome can set what you look at. For the same reason, wait for the outcome before you ask for any of the code. A read sent in the same turn as the test run was chosen before the outcome existed.

- Find them from the change's file list (from the prompt, `gh pr view <url> --json files`, or `git diff --name-only <merge-base>`): the test files it adds or changes. Read test names, not the code under test.
- **No tests in the change → stop.** Verdict is "Does not meet requirement", with one **error** finding: the change has no tests. Don't run other tests, don't review the code — without tests there is nothing to measure it against. Go to section 4.
- Use the project's own runner and commands (package scripts, Makefile, CI config). Run the specific tests first, then the suite they live in.
- Tests exist but can't run (missing dependency, no access) → stop. Verdict is "Cannot determine"; name what's missing and the command the user would run.
- Record each command, revision, exit status, and pass/fail counts. Quote failure output verbatim — trimmed, not paraphrased.
- When feasible, run the new tests against the base revision too. A test that passes without the change doesn't prove the change. Extract the base outside the repo with `git archive <base-rev> | tar -x -C <tmp-dir>` — it reads local `.git` only, no network. Put the change's tests in the extract and run them from inside it, so the base code is what gets imported; run from the repo and you test the change twice. A new test that passes on the base is a finding, so first make sure the base really ran: the imported module's path, or a probe whose result differs between the two. Only when the revision you need isn't in the local repo (an unfetched PR head), clone into a temp dir instead: `gh repo clone <repo> <tmp-dir>`. Delete temp dirs when done.
- Make the temp dir with a template, `mktemp -d "${TMPDIR:-/tmp}/review.XXXXXX"`: some sandboxes refuse a bare `mktemp -d` and allow the named one. Some make `$TMPDIR` and home read-only; then try `/tmp`, then `/var/tmp`. Some give each command a fresh `/tmp`, so a dir made there is gone by the next one: make it, extract, run the tests, and delete it in a single command.
- In a macOS sandbox, `/usr/bin/git` (the xcrun shim) can fail with exit 72. git is still there: call `/Library/Developer/CommandLineTools/usr/bin/git` directly, even if listing that directory is refused. Don't report git as missing until that fails too.
- No writable directory outside the repo → run the base in memory instead: in one process, load the base's version of each changed source file from `git show <base-rev>:<path>` in place of the working tree's, then run the change's tests against it. In Python, exec the source into a module, put it in `sys.modules` under the module's name before importing the tests, and run with `PYTHONDONTWRITEBYTECODE=1`. Show the base ran, as above. Can't do either → say in Test runs that the base run was skipped and why, and claim nothing about how the new tests do on the base.

## 3. Review the code

Now read the diff — the implementation and the tests — with the run results in hand.

- Every failure: trace it to its cause in the diff.
- Every pass: check the test actually exercises a requirement claim. A green test that asserts nothing, or never reaches the changed path, proves nothing. A throwaway negative control (section Read-only) is the way to show it.
- Each requirement claim gets one status:
  - **met** — a passing test exercises it.
  - **not met** — a test, yours or theirs, shows it failing.
  - **not covered** — it could be tested here, but no test does. That is an **error** finding. Never use it for a broad requirement (section 1).
  - **untestable** — it can't be exercised in this environment at all (a live third-party service, real hardware). Give the reason. This doesn't count against the change.

Then hunt for findings. A finding is in the change's scope when its code path is in the diff, the change made it reachable, or the requirement asks for it to change.

- **Error** — in scope: wrong behaviour, a failing or flaky test, an unhandled case the requirement implies, a test that asserts nothing meaningful, a claim not covered.
- **Misleading** — names, comments, test titles, commit messages, or PR text that claim something the code doesn't do. A test titled for a case it never reaches.
- **Incorrect** — factual mistakes in docs, comments, or the PR description: wrong APIs, wrong numbers, wrong explanations of the root cause.
- **Fix** — must be fixed before merge, though the requirement is met: files the test run leaves in the repo. A change can do exactly what was asked and still dirty every developer's tree on each run. That isn't a requirement failure, and it isn't fit to merge either.
- **Pre-existing** — a real bug outside the change's scope: code that was already there, that the change leaves alone and doesn't make reachable, and that the requirement doesn't ask to change. Report it, so it isn't lost, but it isn't this change's to fix. An old bug that the change newly makes reachable, or the bug the requirement asks to fix, is in scope: that's an **error**.

Every finding needs evidence: a `file:line`, a quoted test output, or a quoted line of the requirement. A failing throwaway test counts — quote its output. No evidence, no finding.

## 4. Verdict

Pick exactly one:

- **Meets requirement** — tests ran, every claim is met or untestable, and no **error** or **fix** findings.
- **Meets requirement, fixes required** — the same, except one or more **fix** findings stand. The change does what was asked; name what must be fixed before merge.
- **Does not meet requirement** — the change has no tests, or any claim is not met or not covered, or any **error** finding stands.
- **Cannot determine** — tests exist but couldn't run. Never use it for untestable claims or missing tests.

Misleading, incorrect, and pre-existing findings don't change the verdict on their own. Report them anyway. A **fix** finding never turns a met requirement into Does not meet.

## 5. Reply

```
## Verdict
Meets requirement | Meets requirement, fixes required | Does not meet requirement | Cannot determine — one-line reason

## Test runs
| Command | Revision | Result |
| ------- | -------- | ------ |

## Requirement
- [met | not met | not covered | untestable] <claim> — <which test shows it, or why untestable>

## Findings
1. **[error|fix|misleading|incorrect|pre-existing]** `path:line` — what is wrong, and the evidence.
```

Most severe finding first, pre-existing last. Nothing found → say so in one line under Findings. Stopped early for no tests → Test runs and Requirement say "not run". Don't pad with style nits or praise.
