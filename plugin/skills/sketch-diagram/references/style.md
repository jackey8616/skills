# sketch-diagram style

The numbers `sketch.js` uses, and what each choice is for. The library applies most of them already; this is for choosing positions, widths and words.

## Palette

| Role | Stroke | Fill | For |
| ---- | ------ | ---- | --- |
| `script` | `#099268` | `#c3fae8` | a step a script, tool or CI job takes, with no model |
| `model` | `#6741d9` | `#e5dbff` | a step a model takes: a review, a reading, a judgment |
| `person` | `#1971c2` | `#d0ebff` | what a person does or decides: starts a run, approves, answers |
| `data` | `#495057` | `#f1f3f5` | what's kept: a file, a database, a report, a page, a status |
| `warn` | `#e8590c` | `#fff4e6` | what's broken or risky, when it needs a box of its own |
| `plain` | `#1e1e1e` | white | anything the roles don't fit |

Text: titles in `#1e1e1e`, lines under them in `#495057`. An open issue or question is a tag in `#e8590c` ending in ○ (`d.tag`). A line under a title can take a role's stroke color to stand out, as `['llm, if listed', d.roles.model[0]]`.

Use each color for one meaning across the diagram, and name only the colors you used in the legend, in words for this diagram ("what's recorded", "the reviewer").

## Sizes

- A box's title is 20 px, the lines under it 16 px, 22 px apart. A card is 64 px high with one line, 86 with two.
- A one-line box is 52 px high and as wide as its text plus 24 px each side.
- A frame's title is 20 px, 16 px below its top edge; its lines are 16 px, 20 apart; its content starts at `frame.inner`; `close()` leaves 24 px under the last box.
- Boxes in a column sit 56 px apart (`d.below`). Leave 64 px or more above a split, so its horizontal run doesn't crowd either box.
- Keep 30 px between the page's edge and anything on it. `render()` adds that margin past the right and bottom edges; start the layout at x = 30, y = 30.
- Leave 40 px between two frames side by side, and center shared boxes on the middle of both: `(leftFrame.x + rightFrame.right) / 2`.

## Arrows

- An arrow starts 6 px from its box and its head stops 8 px short of the next, so the stroke never touches either. `down`, `rightTo`, `split` and `join` do this. For an arrow you draw with points, do the same.
- Turn corners at right angles: give the points `[[x1, y1], [x1, ym], [x2, ym], [x2, y2]]`.
- A loop back runs along the outside of the layout, dashed, and enters its box from the side.
- When a label sits on a line, break the line around it with `d.label`, which returns where the gap starts and ends. Otherwise put the label 12 px to the right of a vertical line, or 4 px above a horizontal one.
- Always name the boxes an arrow joins in `from` and `to`: the checks then know the arrow may touch them, and flag any other box it crosses.

## Words

- A box's title is a name: a file, a command, a role, a thing. Its lines say what it does or leaves, in plain words: "checks the pinned CLI", "kept under TMPDIR".
- Write a code name as the project writes it: `bench.py --model <id>`, `report.json`. The font has no monospace, and none is needed.
- Use the project's terms and the user's. When the user renames something, the diagram changes with it.
- Keep a frame's subtitle to the question that path answers: "does the model follow the skill?"
- A note under the diagram is a full sentence, in ink: "Before any of this, offline, in CI:".

## Characters

The text can use any character Excalifont has: Latin, Greek, Cyrillic, and common punctuation and symbols. ✓, ○ and → are drawn as strokes, since the font's own look out of place. A missing character stops the script with its code point. Reword around it, or use one of those three.
