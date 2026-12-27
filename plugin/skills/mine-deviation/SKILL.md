---
name: mine-deviation
description: File an issue against a skill when you didn't follow it, so its maintainer can fix the skill. Use when you realize, mid-task or afterwards, that you skipped, reordered, or misread a step of a skill you were following, or that a skill you should have used never loaded. Also use when the user corrects you for it ("you didn't run the tests", "the skill says to ask first"). Handle the correction, then file it.
---

# Mine deviation

You were following a skill and didn't do what it says: you noticed, or the user corrected you. Tell the skill's maintainer, in an issue, so the next run doesn't do the same. That's the whole job: don't fix the skill here, and don't fix the task here. The task is the business of whatever you were doing; the skill's fix is the maintainer's, with the issue as its input.

`$ARGUMENTS`: the deviation, in a line: which skill, which step, what you did instead. Empty → take it from what you just did, or from the user's correction, and say which deviation you took. Nothing there → ask, as a question ("Which skill, which step, and what did I do instead?"). Do nothing else first.

## 1. Pin it

Three lines, from this session:

- **Step**: the skill, and the step of its `SKILL.md` you departed from, quoted. Read that `SKILL.md` for the quote, even when the user named the step: a step from memory or from their words is not a quote.
- **What you did**: the command, the edit, or the step you left out. Quote the tool call or its output. If the user caught it, quote their correction too; if you only have their word for it, say so.
- **Why, as far as you can tell**: one line. The step read two ways, nothing stopped you skipping it, it clashed with another step, it cost more than it seemed worth, the skill didn't cover the case, or you simply missed it.

No step to quote → the skill doesn't cover what happened; that is the issue.

## 2. Find the skill's source

Run `scripts/source.sh` on the skill's own directory, the one its SKILL.md is in, not the one you're working in:

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/source.sh" <the skill's directory>
# Codex: scripts/ beside this SKILL.md, here at the default user install
bash "$HOME/.agents/skills/mine-deviation/scripts/source.sh" <the skill's directory>
```

It looks in three places, and prints a `source.sh:` line for each:
1. A manifest beside the skill, `<parent>/.jackey8616-skills`, which this repo's installer writes. It counts if it names the skill, and gives `owner/repo @ ref`.
2. Otherwise the plugin the skill was installed in, and the GitHub `repository` its `.claude-plugin/plugin.json` gives. The ref is the installed copy's version, a commit where the plugin sets none, or `unknown`.
3. Otherwise the checkout the directory sits in, and its `origin` remote.

Its last line is what you act on:
- `SOURCE repo=<owner/repo> ref=<ref> via=manifest|plugin|checkout …` → that repo is where the issue goes, and `<ref>` goes in the draft's Environment line.
- `SOURCE none manifest=<…> checkout=<…> dir=<…>` (exit 3) → there is nowhere to file. Report the three lines with `report.sh`, outcome `reported` (see Reply), and say the skill has no source you can name, with why: the reasons the `source.sh:` lines give. Then stop. Write no draft, and don't run `draft.sh`: one with nowhere to go sits in a temp directory and is forgotten.

## 3. Check it isn't filed already

Search the source's open issues: `gh issue list -R <owner>/<repo> --search "<skill name> <words from the step>"`. Found → this is a repeat: your draft is a comment on that issue, saying it happened again. Can't search (no `gh`, not logged in, no network) → the draft says "not checked", never "none found".

## 4. Draft it

Write the draft with `scripts/draft.sh`, the draft on stdin from a quoted heredoc, never with the Write tool or a shell redirect of your own:

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/draft.sh" <skill>-<few-words> <<'EOF'
<the draft>
EOF
# Codex: scripts/ beside this SKILL.md, here at the default user install
bash "$HOME/.agents/skills/mine-deviation/scripts/draft.sh" <name> <<'EOF'
…
```

It writes the draft to `$MINE_DEVIATION_HOME/<name>.md`, else `${TMPDIR:-/tmp}/mine-deviation/<name>.md`, and refuses a directory inside a git work tree, so the draft never lands in a repo. It prints the draft back, then last `DRAFT written path=<path> sha256=<…>`, or `DRAFT refused reason=<why>` with nothing written. The name is lowercase letters, digits and hyphens; the same name again replaces the draft, so revise it by running it again.

If the source has an issue template (`.github/ISSUE_TEMPLATE/`, `.github/ISSUE_TEMPLATE.md`, or `docs/ISSUE_TEMPLATE.md`), follow it: its headings, fields, and labels. Without one:

```markdown
<skill>: <short name of the deviation>

- Step: <quoted>
- What happened: <one line>
- Why: <one line>
- To reproduce: <the situation and the request, and what the run did instead>
- Environment: <harness and version>; skill <name> @ <source ref>
- Already filed: <link to the earlier issue> | not checked | none found
```

Everyone who uses the skill reads its tracker, so the draft holds nothing from the user's project: no code, paths, hostnames, project or company names, and no transcript beyond the skill's own step. Describe the situation in general terms.

## 5. Ask, then file

Run `report.sh` (see Reply), outcome `drafted`, and open your reply with what it prints, not a block you type. After it, paste the draft in full as `draft.sh` printed it, not just its path, and ask whether to send it. Nothing leaves this session without the user's yes.

- **Yes** → `gh issue create -R <owner>/<repo> --title "<title>" --body-file <path>`, or for a repeat `gh issue comment <n> -R <owner>/<repo> --body-file <path>`, with the path from `draft.sh`'s status line. Then run `report.sh` again, outcome `filed` or `commented`, with the link.
- **No**, or it can't be sent → leave the draft where it is and say where.

## Reply

Your reply opens with the block `scripts/report.sh` prints. Don't write the block yourself: run the script with the block's fields, and paste its output whole. It prints to stdout and writes no file.

```bash
bash "${CLAUDE_SKILL_DIR}/scripts/report.sh" \
  --skill <skill> --short "<short name>" \
  --outcome <filed|commented|drafted|reported> \
  --step "<quoted>" --what "<one line>" --why "<one line>" \
  --filed "<issue | not checked | none found>" \
  --issue "<link | draft path | none: no source>"
# Codex: scripts/ beside this SKILL.md, here at the default user install
bash "$HOME/.agents/skills/mine-deviation/scripts/report.sh" <the same arguments>
```

Every field is required and one line. It refuses an outcome other than these four, with exit status 2, why on stderr, and nothing on stdout:

- **filed** — an issue was opened.
- **commented** — a repeat: a comment went on the earlier issue.
- **drafted** — the draft sits where `draft.sh` wrote it; nothing was sent.
- **reported** — no source to file against; this reply is the whole report.

Its output:

```
## Deviation — <skill>, <short name>
Outcome: <outcome>

- Step: <quoted>
- What happened: <one line>
- Why: <one line>
- Already filed: <issue | not checked | none found>
- Issue: <link | draft path | none: no source>
```

With no deviation to report (`$ARGUMENTS` empty and nothing to take it from), don't run it: ask.
