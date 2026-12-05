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

## The scripts

Two scripts print the lines a run ends in, so a caller reads them as the scripts wrote them. Run them from `scripts/` beside this SKILL.md:

```bash
# Claude Code
bash "${CLAUDE_SKILL_DIR}/scripts/resolve.sh" "<arguments>"
# Codex: scripts/ beside this SKILL.md, here at the default user install
bash "$HOME/.agents/skills/cold-read/scripts/resolve.sh" "<arguments>"
```

- **`resolve.sh "<arguments>"`** decides which document is read. Give it `$ARGUMENTS` as they came, as one quoted word, empty when there are none; `--no-reader` before it when there is no fresh reader; `--into <dir>` before it to fetch an issue into the session's scratchpad. It prints one line: `DOCUMENT <absolute path>`; `COLD-READ unavailable reason=<no-file|not-a-document|fetch-failed|no-reader>`; or `ASK reason=<none|several>`.
- **`pass.sh <document>`** reads the reader's reply on stdin and passes it on: a line naming the document read, a `COLD-READ sha256=` line fingerprinting the rest, the reply verbatim, and its last line, `COLD-READ guesses=<n>`, checked. `--second` before the path when a second reader gave the reply. A reply that doesn't end in that line is refused, with `PASS refused:`.

## A run

`$ARGUMENTS` is the document: a file's path, or an issue.

**First, before anything else:** no fresh reader in this harness → run `resolve.sh --no-reader ""`, end the reply with the line it prints, `COLD-READ unavailable reason=no-reader`, and do nothing more, whatever was given.

1. **Which document.** Run `resolve.sh` on `$ARGUMENTS` before you read anything, every run, a plain file path included: its line, not your own look at the path, decides. Go by it:
   - `DOCUMENT <path>` → that file is the document. An issue is fetched to a file outside the working tree, its title as a `# ` line, a blank line, then its body: give `--into` the session's scratchpad where the harness has one; without it, the script makes a directory under `$TMPDIR`, else `/tmp`. Leave the file there afterwards.
   - `COLD-READ unavailable reason=<why>` → say why in a line of your own (no file at the path; a pull request or something else that isn't a document this skill reads; the issue can't be fetched), and end the reply with the script's line. Start no reader.
   - `ASK reason=none` → no arguments. The user's message names exactly one document → run `resolve.sh` again on that one, say which you took, and go by its line. None named, or more than one → ask which document, and start no reader.
   - `ASK reason=several` → not one file or one issue: text of more than one word pasted into the message, two paths, or a directory. One word is taken for a path, and one with no file behind it is `reason=no-file`. The arguments or the user's message name exactly one file or issue, with words of the conversation around it → run `resolve.sh` again on that one alone, say which you took, and go by its line; the words around it stay out of the reader's prompt. Otherwise ask which document, and start no reader.
2. **Start a fresh reader.** Its prompt is the text of `reader-prompt.md` as the file has it, then one line, `The document: <absolute path>`, the path from `DOCUMENT`. Nothing else: no summary, no background, no hint at what to look for, nothing of the conversation, even where the caller's message answers something in the document. The reader starts in the session's working directory, and the repo there is the one it reads. Find no other repo for it: where the document is about somewhere else, the pointers it can't follow show up in its list.
3. **Pass its reply through `pass.sh`.** Give it the reader's whole reply on stdin, as the reader wrote it, through a quoted heredoc whose delimiter the reply doesn't hold, and nothing of the harness's after the reply, such as an agent id:

   ```bash
   bash "${CLAUDE_SKILL_DIR}/scripts/pass.sh" <document> <<'COLD_READ_REPLY'
   <the reader's reply>
   COLD_READ_REPLY
   ```

   When the document lies outside the working tree, as a draft another skill hands over or an issue fetched to a file does, keep the output beside it too, for the caller: `| tee "<document>.cold-read.txt"`. Never inside the working tree.
   - Refused → start one more fresh reader, once, with the same prompt, and pass its reply through `pass.sh --second <document>`. Refused again → say no read came back, and end the reply with the line it printed last, `COLD-READ unavailable reason=no-read`. Never pass on a reply `pass.sh` refused.
4. **Pass it on.** The reply is `pass.sh`'s output, whole and unchanged, and nothing of yours after its last line. Add no verdict on any item, drop none, merge none, fix nothing, and give no answer of your own to whether the document can be handed over: the list is the answer. Typed by the user, that ends the reply. Called by another skill, that skill carries on from there.

You may know the document, as a caller that wrote it does. What you never do is list guesses of your own, in the reader's place or beside its list.

A run ends one of three ways, and a caller can tell them apart without reading the wording:

- a read, ending in `COLD-READ guesses=<n>`, as `pass.sh` printed it;
- no read, ending in `COLD-READ unavailable reason=<why>`, as a script printed it;
- a question about which document, after `ASK`, ending in neither.

A run is one read. Reading again, after the document changed, is another run and the caller's choice.

## Never

- Write anything in the working tree. An issue's text goes to a file outside it.
- Edit the document, comment on an issue, or open one.
