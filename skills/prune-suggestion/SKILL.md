---
name: prune-suggestion
description: Survey a scope for code that can be deleted, helpers written more than once, and stacked logic a refactor could simplify, back each candidate with evidence a script produced, and write the ones you pick as one issue or one file.
disable-model-invocation: true
---

# Prune suggestion

Earlier changes leave things behind: a helper whose last caller went, two helpers that do the same thing, an old path kept beside the new one, conditions stacked where one would do. You survey a scope the user names, nominate candidates of three kinds, and have a script back each one with evidence or reject it. The user picks; you write what was picked, and nothing else, as one document: an issue or a file. That document is input the user can give to `distill-loop` next, or do anything else with: what comes after it is theirs.

You delete, refactor and commit nothing. The only thing you write in the working tree is the document, at the path the user names.

`$ARGUMENTS` is the scope: one or more paths, files or directories, from the repo's top or the working directory, or `.` for the whole repo, with anything the user adds about what to look for. Empty → ask which scope, and do nothing else first.

## The evidence script

Every candidate's evidence comes from `scripts/evidence.py`, never from your own account of the code. Run it with the working directory inside the user's repo, its top is simplest: the repo it searches is the one that directory is in, and a `PATH` you give it is relative to that directory.

```bash
# Claude Code
python3 -B "${CLAUDE_SKILL_DIR}/scripts/evidence.py" <kind> <args>
# Codex: scripts/ beside this SKILL.md, here at the default user install
python3 -B "$HOME/.agents/skills/prune-suggestion/scripts/evidence.py" <kind> <args>
```

In Codex, the script is the one in the `scripts/` directory next to this SKILL.md, wherever the skill was loaded from: call it by that path, from the user's repo, never with `scripts/` as the working directory, or it searches the repo the skill sits in. `$HOME/.agents/skills/prune-suggestion/` is only the default. It needs git and python3, and nothing outside its own directory.

It writes nothing in the repo or under `.git/`. Its last line says what it found; `EVIDENCE error <why>`, exit 2, means an argument it can't use, such as a path that isn't a file or lines past a file's end: fix the nomination and run it again. A `PATH:START-END` is a range of lines, `PATH:N` one line. Paths it prints are from the repo's top.

The name search it runs for every kind finds a fixed string with no letter, digit or underscore on either side, in every file of the working tree that git tracks or that no `.gitignore` in the repo covers, binary files included. `.git/info/exclude` and a global excludes file hide nothing, so the same tree gives the same answer on every machine. A name `parse` is never found in `parse_all`.

## 1. Survey and nominate

Read the scope. Read, and run only commands that change nothing. Nominate candidates of three kinds, each with its names and line ranges:

- **Deletion**: named definitions (function, class, constant), whole files, or both, that nothing still needs. Give, with the code, the tests that go with it, as line ranges or whole files: a function and the only test that calls it are one candidate.
- **Redundant helper**: two or more helpers that take the same, or nearly the same, input and give similar output, so that part could be written once.
- **Stacked logic**: a piece, a line range inside a named unit (a function, a method, a class), that a refactor could simplify: nested conditions, a path kept beside the one that replaced it, steps that undo each other.

Show at most ten candidates in one list, the ones most worth the user's time first; say when you left others out, and that a narrower scope finds them.

## 2. Back each nomination

Run the script on every nomination before you write anything, so the document you write is never among what it searches.

**Deletion.** One run per candidate, every name it removes and every range and file it covers, its tests among them:

```bash
evidence.py deletion --name <name>... --range <path:start-end>... --file <path>...
```

Each `--name` must occur in the candidate's own lines; a name defined in a whole file is listed too. A `--file` is searched for its path and for its file name without extension as well. It prints `name <name> at <path:line>`, the last commit of each range (`own`) and file (`own-file`), as sha, date and subject, with `uncommitted` after it when some line has no commit, `uncommitted` alone when none has, or `no lines` for an empty file, each `occurrence <term> <path:line>` outside the candidate, and each `test-path <path> deleted` (a whole file, by `--file` or by ranges covering every line) or `partly-deleted` the work would delete, or `test-path none`. Last line:

- `DELETION offered occurrences=0 tests=<n>` → a candidate.
- `DELETION not-offered reason=occurrences …` → something outside it still names it. Don't widen the candidate to swallow the occurrences unless they are truly part of it, a test of it say.
- `DELETION not-offered reason=name-not-in-candidate …` → a name isn't in its own lines: fix a range you got wrong and run again; a name that isn't there is no candidate.

**Redundant helper.** Pick inputs that cover what the helpers' callers and tests pass, edge cases among them, and write them as a JSON list to a file outside the repo: in the session's scratchpad where the harness has one, otherwise in a directory made with `mktemp -d "${TMPDIR:-/tmp}/prune-suggestion.XXXXXX"`. For each helper, a harness command, in whatever language the helper is written, that reads one input on stdin, calls the helper, and prints what it returns. A string in the list reaches stdin as its raw text, not JSON-quoted: `"Corner Shop"` arrives as `Corner Shop`, so the harness reads stdin as text (`sys.stdin.read()`) and decodes nothing. Any other value, a number or an object, arrives as its JSON, for the harness to decode. Where the helpers take nearly the same input, each harness adapts the one input to its helper's signature. The harness runs from a temp directory with `PRUNE_REPO` set to the repo's top and `PYTHONDONTWRITEBYTECODE=1`; it must write nothing in the repo, and its files live outside it, beside the inputs.

```bash
evidence.py helpers --inputs <json> --helper <name> <path:start-end> '<command>' --helper <name> <path:start-end> '<command>' [...]
```

It prints `helper <name> at <path:start-end>` and each `call <name> <path:line>` outside the definition, imports, docs and configuration included, then for each input every helper's result, its stdout as a quoted string, and `equal` or `not-equal`. A harness that exits non-zero or times out has no result: its line reads `failed exit <n>` or `failed timeout`, the input is `not-compared`, and it counts in neither `equal` nor `differ`. Fix the harness and run it again; an input left `not-compared` is no evidence either way. Last line `HELPERS helpers=<n> inputs=<n> equal=<n> differ=<n> failed=<n>`. Nothing rejects a pair: whether the results are similar enough is the user's to judge. `harness-changed-repo` lines mean your harness wrote in the repo: undo what it wrote, fix the harness, and run it again. The check sees a file added, removed or changed, an already changed one included, but of an ignored file only whether it is there: no such line doesn't prove a harness wrote nothing, so keep its files outside the repo.

**Stacked logic.** The unit's whole range, and each piece inside it:

```bash
evidence.py stacked --unit <name> <path:start-end> --piece <path:start-end>...
```

It prints `unit <name> at …`, each `call <name> <path:line>` outside the unit, and each `piece <path:start-end> in <name> last-commit …`. Last line `STACKED units=<n> pieces=<n> calls=<n>`. Nothing rejects a piece whose lines exist.

## 3. List them, and wait

One reply, the candidates numbered, each with:

- its kind and a title of a few words;
- its locations as `path:line` of their first line, ranges as `path:start-end`, each definition and piece by name;
- its evidence, from the script's output: for a deletion, the occurrences (zero) and each range's last commit, sha, date and subject; for helpers, each helper's call sites and each input's results, equal or not; for stacked logic, the call sites and each piece's last commit;
- for a deletion, the test paths the work would delete, `partly-deleted` ones marked so; for the other two kinds, that the list is decided when the work is done.

Then, under a heading of its own, **Not offered**: each deletion nomination the script rejected, with why, and every occurrence as `path:line`. These can't be picked; they show the user why.

Claim nothing about behaviour being kept. Whether behaviour changed is for the test results to say when the work is done.

End by asking which to write: at least one, or several the user sees as related, written together into one document. Then wait.

- A pick in the first message, by name or by what it is ("the unused report function") → survey, back and list as above, then write the candidate that matches it in the same reply, as long as the script offered it. A pick the script rejected, or one that matches nothing listed → say so, and ask again.
- No pick, or only "not offered" ones → write nothing, and ask again. Nothing is written until at least one is picked.
- Several the user calls related → one document holding all of them. Several you think unrelated → say so once; the user's call stands.
- A new scope or more to look for → survey again, from step 1.

## 4. Write what was picked

The document, in the language of the repo's README, or the conversation's when there is none:

```markdown
# <title: what the picked candidates are, in a line>

<one or two sentences: what was found and in which scope>

## <n>. <kind>: <candidate title>
- Locations: <each `path:line` or `path:start-end`, with its name>
- Evidence: <the script's findings for it, in a fenced block as it printed them>
- Test paths the work would delete: <each path, `partly-deleted` marked; for a redundant helper or stacked logic: none listed — what a rewrite deletes is decided when the work is done>
```

One `## <n>.` section per picked candidate, and nothing about those not picked: not their names, locations or evidence. No `review-loop-allow:` line: an allow line is the requirement author's to write, and the test paths are listed so the user can decide whether to write one. Nothing about how to carry the work out, or what to do next.

Draft it in a file outside the working tree, in the scratchpad or the `mktemp -d` directory above.

## 5. Ask where it goes

Unless the user already said: a file, or an issue on the repo `origin` points to, named in the question as `<owner>/<repo>` from `git remote get-url origin`. With no `origin`, or one not on github.com over https or ssh, offer only the file, and say an issue can't be opened here. There is no default. Show the titles of the picked candidates; the whole document only when the user asks for it.

- An answer about the picked candidates in place of a destination, a pick changed say → rewrite the draft from it, and ask again. With a destination in the same message, rewrite it and deliver.
- New input in place of a destination, a new scope or more to look for → survey again, from step 1.
- **A file** → ask the path if it wasn't given. A relative one is from the session's working directory; make missing directories. A file already there → ask before writing over it. Write it, and leave it uncommitted.
- **An issue** → answering "an issue" to a question that named `<owner>/<repo>` is the yes. Chosen before the repo was named, in the first message say → ask once more, naming `<owner>/<repo>`, and open nothing until the user says yes. The title line, without its `#`, becomes the issue's title; the body is the rest, in a file outside the working tree. `gh issue create -R <owner>/<repo> --title "<title>" --body-file <body>`; where `gh issue` is refused, as in some cloud sessions, `gh api repos/<owner>/<repo>/issues -f title=… -F body=@<body>`. Can't be opened → say so, and offer the file.

End the reply with where the document is: the file's path, or the issue's number and link. Say nothing of what to do with it next. Delivery ends the run.

## Never

- Delete, refactor, or change any file but the document, at the path the user named.
- Commit, or write a `review-loop-allow:` line.
- Write a candidate the user didn't pick, or one the script didn't offer.
- Open an issue the user hasn't approved.
- Put a harness, an inputs file or a draft in the working tree.
