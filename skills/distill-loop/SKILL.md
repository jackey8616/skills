---
name: distill-loop
description: Turn loose input into one document, an issue or a file, filled from a template over at most ten rounds of questions. Use when the user asks to distill something, to turn rough notes, half an idea or a discussion into an issue, a spec or a plan another session can build from, or to pin down or plan a piece of work before any of it is built, even if they don't name this skill. Not when what to write is already settled and only needs filing or editing, and not when the user wants the work itself done now.
---

# Distill loop

The user has something loose: half a thought, a pasted note, a complaint about a run, a link. Over a few rounds you turn it into one document, filled from a template, that stands on its own without this conversation. You ask; the user decides; you write. You write no code and start no work.

`$ARGUMENTS` is the loose input. Empty → take it from the conversation: what the user said there about the work, in their own words, and say in a line what you took. Nothing there → ask what to distill, and do nothing else first. That reply is not a round.

You loaded this skill yourself, rather than the user typing its slash command (`$distill-loop` in Codex), even when they named it → the input is what the user said in the conversation, not your summary of it in the arguments, and "the first message" below is the message you loaded it for. That message asking for the document, "turn this into an issue" or "write me a spec", is why the run started, not the word to write it. "Write it now", or asking for no questions, is that word.

## The format

The document's format is a template, and the template alone defines it. Read it each time you write; don't retype its headings from memory:

```bash
# Claude Code
cat "${CLAUDE_SKILL_DIR}/references/goal-template.md"
# Codex: references/ beside this SKILL.md, here at the default user install
cat "$HOME/.agents/skills/distill-loop/references/goal-template.md"
```

In Codex, read it, and run the scripts below, `check.sh`, `round.sh`, `points.sh` and `deliver.sh`, from the directories next to this SKILL.md, wherever the skill was loaded from. `$HOME/.agents/skills/distill-loop/` is only the default.

Fill it and add no section of your own. Every section stays: one with nothing to say holds `None`. Write the headings, the two status words, "Nothing is open." and `None` as the template has them, whatever language the rest is in. The status line, the `>` line under the title, starts with its status word, then says what is still open in a sentence of your own, naming an open point even when that point is the cold read. It never records reads: how many there were, or what they found.

The document's prose is in the language of the repo's README, or the conversation's when there is no repo or no README. The conversation stays in the user's language.

The document says what the work is and what done looks like, not how to carry it out: no skill, tool or process to run it with, no reviews, branches or commits, and no instructions to whoever does it. A skill the work is about may be named.

Only what the user decided goes under "Decided", and what the repo already fixes, with where. Something you inferred, however obvious, is not decided either: ask about it in a round, or, when you write, leave it to the implementer under "Design" and say so. When you write, "To decide" holds only what the user left open, the cut you proposed, and what the cold read raises (below): add no point of your own. Putting a point under "Out of scope" decides it too: only the user takes something out, or the cut you proposed for work too large for one piece (below), which then stays a point under "To decide". A point under "To decide" holds the question, its options and a recommended default, and nothing more.

One document a run. Work too large for one piece, sized as the template's Goal says, is cut to a first piece, which is the Goal, and the rest goes under "Out of scope". The Goal names that piece alone: don't list or quote the rest there, not even as background; the rest is named only under "Out of scope". Whether it is too large is your judgement; where to cut is a question you propose like any other. Left unanswered, write the cut you proposed, and put it as a point under "To decide".

## A round

A round is one reply that digests, looks, asks and counts, and then waits. Rounds are numbered from the first such reply.

Each round writes `round.md`, outside the working tree, in the directory the draft goes in (below): made at the first round, kept for the rest of the run, and the file written over each round. It holds three sections, in this order:

```markdown
## Wants
What: <what the user wants>
Why: <why>
Limits: <within what limits>

## Contradictions
- <each contradiction, both sides named>; or None

## Open points
1. <the question>
   Options: <the options>
   Default: <the recommended one, and why>
```

Write its headings, the three labels under Wants, `Options:`, `Default:` and `None` as here, whatever language the rest is in. With no point open, Open points holds `None`.

1. **Digest.** Say back, in a few lines, what the user wants, why, and within what limits, as `round.md`'s Wants hold it. Name what is unclear, and what contradicts itself, each under Contradictions. Don't smooth a contradiction over.
2. **Look.** Where the input is about the repo you are in, read it, so the document rests on files and behaviour as they are, not as remembered. Read files, run commands that change nothing, fetch a link the input gives. Write nothing in the working tree: to reproduce what the input describes by running the code, run it from a temp directory, so whatever it writes lands there.
3. **Ask** only what is the user's to decide. Propose the questions worth asking this round, the ones that change the document most first, each with a recommended default. How many is your suggestion, fewer rather than more; which to answer is the user's call. The ones you put go through `points.sh`, after `round.sh` has passed (below, "Putting points to the user"); the rest are listed after its block, and wait in `round.md`. What the repo can answer, look up instead of asking. `round.md`'s Open points hold every open point, each with its options and its default. An open point is anything that would go under "To decide" if the document were written now, asked about yet or not.
4. **Count.** Check the round and count its points:

   ```bash
   # Claude Code
   bash "${CLAUDE_SKILL_DIR}/scripts/round.sh" <round.md> <n>
   # Codex: scripts/ beside this SKILL.md, here at the default user install
   bash "$HOME/.agents/skills/distill-loop/scripts/round.sh" <round.md> <n>
   ```

   `<n>` is the round's number. It refuses a round missing a section, or a point with no options or no default: fix `round.md` and run it again. End the round with the line it prints, `ROUND 1 of 10 · 3 points open`, say; past ten, it says the limit is passed. The reply holds the digest, then the block `points.sh` printed and the list of the open points it didn't render, then that line.

Then wait. You never decide you have asked enough: the user ends the loop.

- **The word to write it**, in the first message or any later one → digest and look at what came with it, then write (below) in the same reply, without asking first. That reply is not a round and carries no count. A destination alone, a path or "as an issue", is not that word.
- **A destination in the first message, with no word to write it** → keep it for when you write, and go on with the first round as usual.
- **The tenth round** is the last unless the user asks for more. Digest and look as before, propose no question about the content, say it is the tenth and the limit is reached, and go on to write in the same reply.
- **More rounds**, asked for at any point before the document is delivered → go on from where you stood. With a number, "three more", that many from there, and then write as in the tenth. With none, only the user ends them. Input that isn't such a request doesn't lift the limit, and you never go past it on your own.
- Rounds after the document was written leave the draft as it is. When the user next says to write, fill it again, check it again, and read it cold again.

## Putting points to the user

Every point you put to the user to decide reaches them through `points.sh`, never as a bare question, at three moments: the points a round puts (step 3 above), the points under "To decide" shown when asking where the document goes (Writing it, step 5), and each point of a walk-through (below). A question with no options and no default, such as where the document goes, its path, or a confirmation before writing, is not a point: ask it as it is.

Write the reply's points, a JSON list in the order the reply puts them, to `points.json` in the directory `round.md` and the draft go in, written over each time, and render them, from the repo's root or under it:

```bash
# Claude Code
bash "${CLAUDE_SKILL_DIR}/scripts/points.sh" <points.json>
# Codex: scripts/ beside this SKILL.md, here at the default user install
bash "$HOME/.agents/skills/distill-loop/scripts/points.sh" <points.json>
```

Each point is an object, its fields listed in full in `points.sh`'s header:

- `number` and `total`; `origin`, optional free text such as `"cold read #7"` or `"round 2"`; `topic`, what the point is about.
- `background`: what the thing is and why it exists, in plain words, for a reader without this conversation.
- `facts`: what the repo does today, or with no repo what the user said or a link shows, each `{"fact": …}` with one source: `"file"` and `"lines"` (`21` or `"696-715"`, the path from the repo's root), `"command"` and its `"output"`, `"link"`, or `"user"`, the user's own words. A part of the question the repo already settles is a fact, not an option.
- `problem`: why a decision is needed, with the concrete case that goes wrong without one.
- `options`: two or more, labelled (a), (b), … in their order, each `{"name": a short name, "means": what it means concretely, "pros": […], "cons": […]}`; `recommended`, the label of one, and `why`.
- `table`: a row for each thing that matters, `{"row": what it compares, "cells": [one for each option, in order]}`, each cell starting with ✅, ❌ or ⚠️, a few words after the mark where it alone would mislead.
- `sub`, at most one, optional: `{"question", "options": [a line each], "recommended": "i", "why"}`, no pros, cons or table. One that needs its options compared, or a second one, is a point of its own.

Write the text in the user's language; the labels the script prints are English, whatever the conversation's language. It refuses a point missing a part, a fact whose file isn't there from the repo's root or whose lines run past its end, a sub-question too many, and a cell with no mark, a line each, then `POINTS refused`: fix the file and run it again. Otherwise it prints the points, then one closing question naming each one's options. Carry that block in the reply unchanged, byte for byte, its origin, case, punctuation and backticks as printed: no closing question of your own, nothing reworded, restyled or tidied. What the user sees is what was checked. To change a word, change `points.json` and run `points.sh` again, and carry its new block instead; write the text in the JSON as you want it read, code in backticks and sentences punctuated.

A point's number: in a round, its number in that round's `round.md` Open points, the total their count, as the `ROUND` line shows; under "To decide", its place there, the total their count; in a walk-through, the number it got when the walk started, the total the points walked, and a settled point keeps its number.

Around the block, in your own words: after an answer, one line first saying what was recorded; after it, the other open points, one line each, the number and the question only, so the user can pick which next, and a point picked from it is rendered in the next reply. An answer that doesn't match the labels → read it the closest way, and say in the next reply how you read it. A point that reopens something the user decided on your earlier wording, because it said more or less than was meant → its background says so. A follow-up question → answer it, and when the answer changes the choices, render the point again.

### One point at a time

When the user asks to go through the points one by one, each reply renders one point, its own, with the list of the rest after it. Such a reply settles one point: it is not a round, carries no count, and runs no `round.sh`. The ten-round limit is otherwise as it is.

- **Before writing** → leave `round.md` as it is: the answers stay in the conversation, and the next round or the writing takes them from there. After the last point, say in one line that no point is open, and wait: new input is a round, the word to write it the writing.
- **After writing** → the first reply says, in one line, that a destination can be given at any time. Each reply settles its point in the draft, sets the status line and runs `check.sh` again (Writing it, steps 2 and 4), then renders the next point. After the last point, or when the user stops the walk, ask where the document goes (step 5), with the status line. A destination given during the walk → settle the point answered in the same message, and deliver, the rest staying under "To decide".

## Writing it

1. **Fill the template** into `handover-draft.md`, a draft outside the working tree: in the session's scratchpad where the harness has one, otherwise in a directory made with `mktemp -d "${TMPDIR:-/tmp}/distill-loop.XXXXXX"`, since some sandboxes refuse a bare `mktemp -d`. Nothing goes in the repo before the user has said where. A point the user never settled goes under "To decide", with its options and a recommended default. Nothing is written as decided that the user didn't decide. Set the status word from "To decide": `Draft` when it holds a point, `Ready to hand over` when it holds `None`.
2. **Check it** and fix what the check names:

   ```bash
   # Claude Code
   bash "${CLAUDE_SKILL_DIR}/scripts/check.sh" <draft>
   # Codex: scripts/ beside this SKILL.md, here at the default user install
   bash "$HOME/.agents/skills/distill-loop/scripts/check.sh" <draft>
   ```

3. **Read it cold, at least once.** Run the `cold-read` skill on the draft's absolute path: in Claude Code with the Skill tool, the path as its argument; in Codex as `$cold-read <path>`. What it asks the reader, and how, is `cold-read`'s: add nothing to it. Its reply is its `pass.sh` output, ending `COLD-READ guesses=<n>` for a read, or a `COLD-READ unavailable` line.
   - `cold-read` keeps a read beside the draft, as `<draft>.cold-read.txt`: its `pass.sh` output, as it printed it. Don't copy the reply yourself: step 6's `deliver.sh` reads that file and prints the read whole. Its reply is a step of yours, not the end of it: carry on, through step 6, with what you fixed in the document, and the points you added under "To decide", each said to come from the read.
   - Act on every item, and drop none as obvious: you know the conversation, which is why the reader was asked. A guess the conversation or the repo already answers, including one that follows from a decision the user made, → fix the document. Any other → "To decide", with its options and a recommended default: you decide nothing for the user here, neither under "Decided" nor by moving it to "Out of scope".
   - `COLD-READ unavailable`, `cold-read` not installed or not loading, a reply ending in neither line, or no `<draft>.cold-read.txt` beside the draft → no read. Say in the reply that the cold read didn't happen, and put a point under "To decide", worded in the document's language: this document has not been read cold; recommended, read it cold where a reader can be started; the other option, deliver it as a Draft. The document stays Draft. Only a read lifts that point, never the user's word, and choosing to deliver it as a Draft leaves it there.
   - A read is needed again only when rounds went on after the last one. Fixing what the reader listed doesn't call for another, nor does settling a point already under "To decide".
4. **Set the status line** from "To decide" again, and check again. The last check before delivery ends `HANDOVER ok`.
5. **Ask where it goes**, unless the user already said: a file, or an issue on the repo `origin` points to, named in the question as `<owner>/<repo>` from `git remote get-url origin`. With no `origin`, or one not on github.com over https or ssh, offer only the file, and say an issue can't be opened here. There is no default, in the tenth round either. Show the status line, then the points under "To decide" as a round puts its points: the ones that change the document most rendered by `points.sh`, the rest listed, and then the question where it goes. The user can ask to go one by one instead (One point at a time). The whole document only when the user asks for it.
   - An answer to one of those points, in place of a destination → settle it in the draft, check again, and ask again. That is not a round. With a destination in the same message, settle it and deliver.
   - New input, in place of a destination → the loop goes on, under the limit as it stood.
   - **A file** → ask the path if it wasn't given. A relative one is from the session's working directory; make missing directories. A file already there → ask before writing over it. Write it, and leave it uncommitted.
   - **An issue** → answering "an issue" to a question that named the repo is the yes. Chosen before the repo was named, in the first message say → ask once more, naming the repo, and open nothing until the user says yes. The title line becomes the issue's title; the body is the rest, from the status line down, in a file. `gh issue create -R <owner>/<repo> --title "<title>" --body-file <body>`; where `gh issue` is refused, as in some cloud sessions, `gh api repos/<owner>/<repo>/issues -f title=… -F body=@<body>`. Can't be opened → say so, and offer the file.
6. **End the reply** with the block `deliver.sh` prints, last and unchanged:

   ```bash
   # Claude Code
   bash "${CLAUDE_SKILL_DIR}/scripts/deliver.sh" <document> <draft>.cold-read.txt [<issue URL>]
   # Codex: scripts/ beside this SKILL.md, here at the default user install
   bash "$HOME/.agents/skills/distill-loop/scripts/deliver.sh" <document> <draft>.cold-read.txt [<issue URL>]
   ```

   `<document>` is the file at the user's path, or for an issue the draft its body came from, with the issue's URL after the read. With no read, `none` in the read's place. It prints the status line, as the document has it, from its `>`; the cold read whole, as `cold-read` printed it; the points under "To decide"; and where the document is, the file's path or the issue's number and link. It refuses a document `check.sh` doesn't pass, a read that isn't `pass.sh`'s output, or was changed since `pass.sh` printed it (its `COLD-READ sha256=` fingerprint no longer matches), a document never read cold marked Ready to hand over, and a `/goal` line: fix what it names and run it again. In a git repo it also writes what it printed to `.git/distill-loop/delivered.txt`, under the repo's git directory, not in the working tree: that file is its, so leave it as it is. An evaluator may supply `DISTILL_LOOP_CAPTURE_TOKEN`; then the script also emits a lifecycle receipt on stderr, without adding files or changing the delivery block. This save is optional: a sandbox refusal is reported on stderr and does not change the printed block or success status. Do not relax the sandbox or create a replacement evidence file in the working tree. Evaluation collectors can retain the original tool output or final reply together with the document bytes and validate them with the same document and cold-read checks; a final block by itself does not establish validation. Write no `/goal` line, and say nothing after its block of what is done with the document next: that is the user's. Leave the draft where it is. Delivery ends the run; what comes after is a new run of this skill.

## Never

- Commit, or write in the working tree anything but the document, at the path the user named. `.git/` is not the working tree: `deliver.sh`'s `.git/distill-loop/delivered.txt` is allowed.
- Open an issue the user hasn't approved.
- Write code or start the work the document describes.
- Mark a document never read cold as Ready to hand over.
