---
name: sketch-diagram
description: Draw a hand-drawn diagram, as one SVG, of how something really works, from its code and docs, checked by script and by eye before it's handed over.
disable-model-invocation: true
---

# sketch-diagram

Draw one diagram in a hand-drawn style: rough, slightly wobbly strokes and Excalifont's handwriting, on a white page. The output is one SVG whose text is drawn as glyph outlines, so it needs no font and looks the same on GitHub, in a browser or in a doc. A small layout script beside it redraws it byte for byte, and is what you edit when the diagram changes.

The arguments say what to draw and, often, where the SVG goes: `/sketch-diagram how a nightly import runs, into docs/import.svg`. With no arguments, ask what to draw and stop there.

A diagram is only worth drawing if it shows the real mechanism: the steps that actually run, who or what runs each one, and what passes between them. Most of the work is finding that out and laying it out so it reads at a glance. The drawing library below does the strokes, the text, the arrows and a check of the layout.

## 1. Set up

```bash
bash ${CLAUDE_SKILL_DIR}/scripts/setup.sh
```

The first run fetches rough.js and Excalifont from the npm registry, each tarball checked against a pinned sha512, and reads the font's outlines with fontTools in a throwaway venv. After that it only checks. Its last line is the status:

- `SETUP ok home=<dir> glyphs=<n>`: go on.
- `SETUP unavailable reason=<why>` or `SETUP refused reason=integrity pkg=<name>`: tell the user the line and stop. Don't draw in another style instead; that's a different diagram from the one they asked for.

## 2. Find out what really happens

Read what does the thing: the scripts, the code, the config, the docs, the PR that introduced it. Write down, in your own notes:

- each step, and what runs it: a script or tool, a model, a person, or something kept (a file, a database, a page, a status);
- what goes from one step to the next, where the flow splits, where paths meet again, what loops back, and where it ends, including how it ends badly;
- the names the project uses: file names, commands, flags, and the words the user uses for things. When the user has dropped a term or renamed something in this conversation, use the new word everywhere, in the diagram and in your reply.

When a step is unclear, read more or ask. Don't draw a guess. If the user asks for a design that differs from what the code does today, draw what they asked for and say in the reply which parts aren't built yet.

## 3. Plan the layout

Sketch it in a few lines of notes before writing code. These are the rules that made this style read well, and why:

- **Top to bottom.** One reading direction. A loop back is the only arrow that goes up, and it runs along the side, dashed.
- **One idea per box.** A title, which is the thing's name (`route.py`, `the reviewer`, `orders.db`), and one or two short lines under it: what it does, what it leaves behind. If a box needs three lines, it's probably two boxes.
- **Color says who acts.** Green for a script or tool, purple for a model, blue for a person, grey for what's kept, orange for what's open or broken. Add a legend with only the colors you used, named for this diagram ("what's recorded", not "data").
- **Parallel paths side by side.** When two flows share a page, put each in its own dashed frame with a title and a one-line question it answers. Put a shared start above them and a shared end below them, centered across both. Split into them and join out of them with `split` and `join`.
- **Rows line up.** Boxes in the same row across frames get the same number of lines, so their tops and bottoms align. Give boxes in a column one width.
- **Notes below.** Put things outside the flow under it in plain text: a one-time setup, an offline check, a rule that holds throughout. Put open issues next to the box they're about, as orange tags.
- **Few words.** A reader should get the shape in five seconds and the detail in thirty. Long explanations go in the doc around the diagram, not in the boxes.

See [references/style.md](references/style.md) for the palette, sizes and spacing. Read it before your first layout in a session.

## 4. Write the layout script

Start from the example, which has a start, two framed paths, a join, a loop back, a tag, a note and a legend:

```bash
cp ${CLAUDE_SKILL_DIR}/assets/example.js <dir>/<name>.sketch.js
```

Keep the script where it can be found the next time the diagram changes. By default that's beside the SVG with the same base name (`docs/import.svg` and `docs/import.sketch.js`). For a one-off image, use your scratchpad. Say where it is in your reply.

The script loads the library from `SKETCH_JS`, so it doesn't hold a path to this skill. Run it as `SKETCH_JS=${CLAUDE_SKILL_DIR}/scripts/sketch.js node <name>.sketch.js <out.svg>`, and say so in a comment at its top.

The library, `scripts/sketch.js`, at a glance (`d = new Sketch({ title })`). Every shape returns an object with `x y w h left right top bottom cx cy`. Widths, positions and sizes are in px.

| Call | Draws |
| ---- | ----- |
| `d.card(title, lines, { x or cx, y, w, role })` | a box with a title and lines under it; `w` defaults to the widest line plus padding; a line given as `[text, color]` takes that color |
| `d.box(text, { x or cx, y, w, role })` | a one-line box |
| `d.chip(text, { x or cx, y, w, role })` | a small label box, 30 high |
| `d.frame({ x, y, w, title, lines })` | a dashed frame; its content starts at `frame.inner`; `d.close(frame, lastShape)` sets its height |
| `d.down(a, b)`, `d.rightTo(a, b)` | a straight arrow between two shapes |
| `d.split(a, [b, c])`, `d.join([a, b], c, { y })` | one into several, several into one |
| `d.arrow(points, { dashed, from, to })`, `d.line(points)` | an arrow or line through `[[x, y], ...]`; name the shapes it joins in `from` and `to` |
| `d.label(text, cx, cy)` | a label a line breaks around; returns `{ left, right }`, where the line stops and starts |
| `d.text(text, x, y, { size, color, align, w })` | plain text; `align` is left, center (in `x..x+w`) or right |
| `d.tag(text, x, y)` | an orange open-issue tag, with ○ |
| `d.legend(x, y, [[label, role], ...])` | swatches and what they mean |
| `d.width(text, size)` | how wide text is drawn; measure before you choose a width |
| `d.below(shape, gap)` | where the next box in a column starts (gap 56) |
| `d.render(file)` | writes the SVG and runs the checks |

The roles are `script`, `model`, `person`, `data`, `warn` and `plain`. The text can use any character Excalifont has, plus ✓, ○ and →, which are drawn as strokes. A character the font lacks stops the script with its code point; reword around it.

Lay out from named constants (column centers, frame edges, widths) and place each box from the one above it with `d.below()`. Then moving one row moves everything under it.

## 5. Render, check and look

```bash
SKETCH_JS=${CLAUDE_SKILL_DIR}/scripts/sketch.js node <name>.sketch.js <out.svg>
```

It prints `SVG <file> <w>x<h> items=<n> problems=<k>`, then a `PROBLEM` line for each layout fault it can see, and exits 1 if there are any:

- `overflow`: a line doesn't fit in its box. Widen the box or shorten the line.
- `overlap`, `text-over-box`, `text-overlap`: two things on top of each other.
- `frame`: a box crosses a frame's edge.
- `line-through-box`, `line-through-text`: an arrow runs through a box or a label it doesn't belong to.
- `off-page`: something left of x = 0 or above y = 0.

Fix every one. They are real faults, not style notes. Then look at the render, because the checks can't see everything:

```bash
node ${CLAUDE_SKILL_DIR}/scripts/shot.js <out.svg> <out.png>
```

Read the PNG. Check that each arrow points at the box it means, that a split looks even, that rows line up across frames, that nothing is cramped, and that the reading order matches the flow. For a dense part, look closer with `--clip x,y,w,h`. Change the script, render again, and look again until it's right. Don't tell the user it's done before you've looked at the last render.

If `shot.js` can't run (it needs Playwright), say so and give the user the SVG to open. Don't claim you checked it by eye.

## 6. Hand it over

- Put the SVG where the user asked. If the project has a doc that explains the diagram (a README section, a glossary, a design doc), update that text in the same change, with the same names the diagram uses. A diagram and its text that disagree are worse than either alone.
- When the user asks for the whole image, send a PNG at `--scale 2` with the SVG.
- In the reply, say what the diagram shows in a sentence or two, where the SVG and its layout script are, how to redraw it, and anything drawn that isn't built yet.

## 7. Change it later

Edit the layout script, never the SVG, and render it again. Each shape's wobble is seeded from what it is and where it sits, so shapes you didn't touch come out byte for byte the same, and the SVG's diff shows only what changed. If the user dislikes a wobble, `new Sketch({ seed: 2 })` redraws everything with others.
