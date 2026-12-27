#!/usr/bin/env python3
"""Write a font's glyph outlines and advances as the JSON sketch.js draws text with.

    python3 glyphs.py <font file or directory of fonts> <out.json>

Reads .woff2, .woff, .ttf and .otf files. A font split into several files by
Unicode range, as Excalifont is, is read file by file in name order, and the
first outline of each character wins. The outlines are flipped so y grows
downward, as in SVG, with the baseline at y = 0.

WOFF2 needs a Brotli decoder. Without the brotli or brotlicffi module, the
one in Node's zlib is used, so fontTools is the only Python requirement.
Prints one line, GLYPHS <count> <out.json>, and exits 1 with a reason if the
fonts can't be read.
"""

import json
import subprocess
import sys
import types
from pathlib import Path

NODE_DECOMPRESS = (
    "const z=require('zlib');const lim=+process.argv[1];"
    "const b=z.brotliDecompressSync(require('fs').readFileSync(0),lim?{maxOutputLength:lim}:{});"
    "process.stdout.write(b)"
)
NODE_COMPRESS = (
    "const z=require('zlib');const m=+process.argv[1];"
    "process.stdout.write(z.brotliCompressSync(require('fs').readFileSync(0),"
    "{params:{[z.constants.BROTLI_PARAM_MODE]:m}}))"
)


def node(script, data, arg):
    run = subprocess.run(["node", "-e", script, str(arg)], input=data, capture_output=True)
    if run.returncode != 0:
        raise ValueError("node zlib failed: " + run.stderr.decode(errors="replace").strip()[-200:])
    return run.stdout


class NodeDecompressor:
    """What fontTools asks of brotli.Decompressor, done in one call to Node."""

    def __init__(self):
        self.done = False

    def process(self, data, output_buffer_limit=None):
        if self.done:
            return b""
        self.done = True
        return node(NODE_DECOMPRESS, data, output_buffer_limit or 0)

    def is_finished(self):
        return self.done

    def can_accept_more_data(self):
        return not self.done


def use_node_brotli():
    """Give fontTools a brotli module backed by Node's zlib, if it has none."""
    for name in ("brotli", "brotlicffi"):
        try:
            __import__(name)
            return False
        except ImportError:
            pass
    mod = types.ModuleType("brotli")
    mod.MODE_GENERIC, mod.MODE_TEXT, mod.MODE_FONT = 0, 1, 2
    mod.Decompressor = NodeDecompressor
    mod.decompress = lambda data: node(NODE_DECOMPRESS, data, 0)
    mod.compress = lambda data, mode=0, **_: node(NODE_COMPRESS, data, mode)
    sys.modules["brotli"] = mod
    return True


def fonts(src):
    p = Path(src)
    if p.is_dir():
        found = sorted(f for f in p.iterdir() if f.suffix.lower() in (".woff2", ".woff", ".ttf", ".otf"))
        if not found:
            sys.exit(f"glyphs.py: no .woff2, .woff, .ttf or .otf in {p}")
        return found
    if not p.is_file():
        sys.exit(f"glyphs.py: no font at {p}")
    return [p]


def compact(d):
    return d.replace(" -", "-")


def extract(files):
    use_node_brotli()
    try:
        from fontTools.pens.svgPathPen import SVGPathPen
        from fontTools.pens.transformPen import TransformPen
        from fontTools.ttLib import TTFont
    except ImportError:
        sys.exit("glyphs.py: needs fontTools; pip install --require-hashes -r requirements.txt")
    glyphs, upm = {}, None
    for f in files:
        font = TTFont(f)
        units = font["head"].unitsPerEm
        if upm is None:
            upm = units
        elif units != upm:
            sys.exit(f"glyphs.py: {f.name} has {units} units per em, the others {upm}")
        gs, hmtx = font.getGlyphSet(), font["hmtx"]
        for cp, name in sorted(font.getBestCmap().items()):
            if str(cp) in glyphs:
                continue
            pen = SVGPathPen(gs, ntos=lambda v: str(round(v)))
            gs[name].draw(TransformPen(pen, (1, 0, 0, -1, 0, 0)))
            glyphs[str(cp)] = {"d": compact(pen.getCommands()), "adv": hmtx[name][0]}
    return {"unitsPerEm": upm, "glyphs": glyphs}


def main(argv):
    if len(argv) != 3:
        sys.exit(__doc__.strip().splitlines()[2].strip())
    out = extract(fonts(argv[1]))
    Path(argv[2]).write_text(json.dumps(out, separators=(",", ":"), sort_keys=True))
    print(f"GLYPHS {len(out['glyphs'])} {argv[2]}")


if __name__ == "__main__":
    main(sys.argv)
