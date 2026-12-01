---
name: cold-read
description: Hand one document, a file or a GitHub issue, to a fresh reader with none of the conversation, and pass back its list of what it would have to guess. Use when the user asks for a cold read, or asks whether a document (an issue, a plan, a spec, a handover) can be handed to another session as it is, or when another skill hands a document over for a cold read.
---

# Cold read

A document written to hand work to another session reads as complete to the session that wrote it: that session fills every gap from the conversation. The session that picks the work up has none of it, and guesses what it can't find. This skill hands the document to a fresh reader that has only the document and the repo, and passes back the reader's list of what it would have to guess.

It lists guesses and judges nothing: whether the design is good is not its question. It changes nothing: the reader only reads, and you fix nothing in the document. What to do with a guess is the caller's.

**The caller** is the user, who typed the skill's name or whose message set it off, or the skill that handed the document over. A skill hands a document over the way a user would: its path as the argument.

## The reader's prompt

The prompt is defined in one place, `references/reader-prompt.md` beside this SKILL.md. Read it from there each run; don't retype it or keep a copy.

```bash
# Claude Code
cat "${CLAUDE_SKILL_DIR}/references/reader-prompt.md"
# Codex: references/ beside this SKILL.md, here at the default user install
cat "$HOME/.agents/skills/cold-read/references/reader-prompt.md"
```

In Codex, read it from the `references/` directory next to this SKILL.md, wherever the skill was loaded from. `$HOME/.agents/skills/cold-read/` is only the default.

## A fresh reader

A fresh reader is a subagent with a context of its own, started in the foreground, since the next step needs its reply:

- **Claude Code** → the Agent tool (named Task in some versions), a general-purpose subagent.
- **Codex** → ask for one subagent, and wait for it.

A harness with neither has no fresh reader. You are never the reader: you have the conversation.

## A run

`$ARGUMENTS` is the document: a file's path, or an issue.

**First, before anything else:** no fresh reader in this harness → say so, end the reply with `COLD-READ unavailable`, and do nothing more, whatever was given.

Which document:

- Arguments that name one file or one issue → that one.
- `$ARGUMENTS` empty → the document the user's message names, when it names exactly one, and say which you took. None named, or more than one → ask which document, and start no reader.
- Something that is not one file or one issue, such as text pasted into the message, two paths, or a directory → ask which document, and start no reader.

Then:

1. **Get the document into a file.**
   - A path → that file, as it is. No file there → say so, and end with `COLD-READ unavailable`.
   - An issue, given as `#<n>`, `<owner>/<repo>#<n>`, or its github.com URL. `#<n>` alone means the repo `origin` points to. Fetch it with `gh api repos/<owner>/<repo>/issues/<n>`, not the `gh issue` commands, which some cloud sessions refuse. Write it to a file outside the working tree: the title as a `# ` line, a blank line, then the body. Put the file in the session's scratchpad where the harness has one, otherwise in a temp directory made with `mktemp -d "${TMPDIR:-/tmp}/cold-read.XXXXXX"` (some sandboxes refuse a bare `mktemp -d`). Leave it there afterwards. Can't be fetched → say so, and end with `COLD-READ unavailable`.
   - Anything else, such as a bare number, a host other than github.com, or a pull request (the issues endpoint answers for one with a `pull_request` key) → it isn't a document this skill reads. Say so, and end with `COLD-READ unavailable`.
2. **Start a fresh reader.** Its prompt is the text of `reader-prompt.md` as the file has it, then one line, `The document: <absolute path>`. Nothing else: no summary, no background, no hint at what to look for, nothing of the conversation, even where the caller's message answers something in the document. The reader starts in the session's working directory, and the repo there is the one it reads. Find no other repo for it: where the document is about somewhere else, the pointers it can't follow show up in its list.
3. **Take its reply.** A read is a reply whose last line that isn't blank is `COLD-READ guesses=<n>`, with `n` a number, with or without backticks around the line. A read → go on. Not a read → start one more fresh reader, once, with the same prompt. Still not a read → say no read came back, and end with `COLD-READ unavailable`. Never pass on a reply that wasn't a read.
4. **Pass it on.** One line first: which document was read, and that it took a second reader when it did. Then the reader's whole reply, unchanged: every item, in its order, in its words, down to its last line, and nothing of yours after that line. Add no verdict on any item, drop none, merge none, fix nothing, and give no answer of your own to whether the document can be handed over: the list is the answer. Typed by the user, that ends the reply. Called by another skill, that skill carries on from there.

You may know the document, as a caller that wrote it does. What you never do is list guesses of your own, in the reader's place or beside its list.

A run ends one of three ways, and a caller can tell them apart without reading the wording:

- a read, ending in `COLD-READ guesses=<n>`;
- no read, ending in `COLD-READ unavailable`;
- a question about which document, ending in neither.

A run is one read. Reading again, after the document changed, is another run and the caller's choice.

## Never

- Write anything in the working tree. An issue's text goes to a file outside it.
- Edit the document, comment on an issue, or open one.
