"""Panel 5: sixteen command footprints. What each code touches, and can raise.

One cell per command, in code order: the seven regions as seven equal boxes -
untouched, read (blue), written (orange) - then what the command captures, which
pointer it moves, and the errors the machine actually produced when it was run
against seven operand contexts.

The boxes are equal on purpose. The floor plan already answers "how big is each
region"; this panel answers "which of them does this code touch", and a bar chart
would turn that question into a size comparison it is not.

None of it is transcribed from the command table. `figures_model.command_sweep`
runs the sixteen commands in the Amaranth simulator over contexts that include an
invalid operand, a bad second operand, a full heap and a full and empty stack,
reads the strobes during EXEC, and collects the errors as they are latched. The
table in `check_figure_contract.py` remains, but as the coverage gate: it names a
fixture per command, which a picture cannot do.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import render_diagrams as d          # noqa: E402
import figures_model as F            # noqa: E402

OUT = os.environ.get("LISP15_FIGURE_OUT") or os.path.join(HERE, "..", "docs", "arch")
# the panel gate points this at a temporary directory so it can compare a render with
# the committed bytes without writing into the working tree

W, H = 1220, 880
INK = d.INK
BLUE, ORANGE, GREEN, RED = "#2563eb", "#c2410c", "#15803d", "#b91c1c"

CW, CH = 280, 132
GX, GY = 40, 104
PITCH_X, PITCH_Y = 292, 142

ORDER = ["heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf"]
SHORT = {"heap": "H", "stack": "S", "syms": "Y", "names": "N", "ucode": "U",
         "rbuf": "R", "pbuf": "P"}
SHORT3 = {"heap": "heap", "stack": "stk", "syms": "sym", "names": "name",
          "ucode": "ucd", "rbuf": "rbuf", "pbuf": "pbuf"}


def cell(x, y, code, name, rec):
    b = [d.rect(x, y, CW, CH, "#ffffff", "#e2e8f0", rx=6, sw=1)]
    b.append(d.text(x + 14, y + 21, f"{code}  {name}", 11, INK, weight="bold"))

    # seven equal boxes: the question is which one, not how big
    bx, bw, bh, gap = x + 14, 30, 34, 7
    for region in ORDER:
        touched_read = region in rec["reads"]
        touched_write = region in rec["writes"]
        if touched_write:
            fill, stroke, sw, ink = "#fed7aa", ORANGE, 1.6, ORANGE
        elif touched_read:
            fill, stroke, sw, ink = "#dbeafe", BLUE, 1.6, BLUE
        else:
            fill, stroke, sw, ink = "#f8fafc", "#e2e8f0", 0.9, "#94a3b8"
        b.append(d.rect(bx, y + 30, bw, bh, fill, stroke, rx=3, sw=sw))
        b.append(d.text(bx + bw / 2, y + 52, SHORT[region], 9, ink,
                        anchor="middle", mono=True))
        b.append(d.text(bx + bw / 2, y + 74, SHORT3[region], 6, d.MUTED,
                        anchor="middle", mono=True))
        bx += bw + gap

    # what it captured and what it moved
    caps = []
    if rec["q"]:
        caps.append("q")
    if rec["obj"]:
        caps.append("obj")
    if rec["moves_hp"]:
        caps.append("hp+1")
    if rec["moves_sp"]:
        caps.append("sp+1" if 1 in rec["sp"] else "sp-1")
    b.append(d.text(x + 14, y + 96, "captures", 7, d.MUTED, mono=True))
    b.append(d.text(x + 62, y + 96, "  ".join(caps) if caps else "nothing", 8.5,
                    INK if caps else d.MUTED, mono=True))

    errs = sorted(rec["errors"])
    b.append(d.text(x + 14, y + 112, "raises", 7, d.MUTED, mono=True))
    if errs:
        b.append(d.text(x + 62, y + 112, ", ".join(e.replace("_", " ").title()
                                                   for e in errs), 8, RED,
                        mono=True))
    else:
        b.append(d.text(x + 62, y + 112, "nothing", 8, GREEN, mono=True))
    return b


def summary(x, y, sweep):
    """Three verbs and one null: the sentence the grid exists to let you say."""
    writes = [n for n, r in sweep.items() if r["writes"]]
    reads = [n for n, r in sweep.items() if r["reads"]]
    decides = [n for n, r in sweep.items() if not r["reads"] and not r["writes"]
               and (r["q"] or r["errors"])]
    nothing = [n for n, r in sweep.items()
               if not r["reads"] and not r["writes"] and not r["q"]
               and not r["obj"] and not r["moves_hp"] and not r["moves_sp"]]
    rows = [
        ("write a region", writes, ORANGE),
        ("read a region", reads, BLUE),
        ("decide, no memory", decides, "#4338ca"),
        ("do nothing", nothing, d.MUTED),
    ]
    b = [d.text(x, y, "what the sixteen codes come to", 11, INK, weight="bold")]
    for i, (verb, names, colour) in enumerate(rows):
        yy = y + 22 + i * 15
        b.append(d.text(x, yy, verb, 8.5, d.MUTED, mono=True))
        b.append(d.text(x + 120, yy, ", ".join(names), 8.5, colour, mono=True))
    return b


def main():
    sweep = F.command_sweep()
    body = d.head(W, H, "Sixteen command footprints, measured on the machine",
                  "one cell per code: which of the seven regions the command "
                  "strobes, what it captures, what it moves, what it can raise")

    for i, (code, name) in enumerate(F.commands()):
        body += cell(GX + (i % 4) * PITCH_X, GY + (i // 4) * PITCH_Y,
                     code, name, sweep[name])

    n_read = sum(1 for r in sweep.values() if r["reads"])
    n_write = sum(1 for r in sweep.values() if r["writes"])
    n_decide = sum(1 for r in sweep.values() if not r["reads"] and not r["writes"]
                   and (r["q"] or r["errors"]))
    n_none = sum(1 for r in sweep.values() if not any(
        (r["reads"], r["writes"], r["q"], r["obj"], r["moves_hp"], r["moves_sp"])))
    body += summary(40, 700, sweep)
    body.append(d.text(660, 700, "read the four bands, not the sixteen cells:", 10,
                       INK, weight="bold"))
    body.append(d.text(660, 722,
                       f"{n_write} write, each into exactly one region: CONS into the "
                       f"heap, PUSH into the stack. {n_read} read: seven read one named", 9,
                       d.MUTED))
    body.append(d.text(660, 735,
                       "region into q, POP reads the stack top, and DEREF reads "
                       "whichever region its operand's tag names - which is why its", 9,
                       d.MUTED))
    body.append(d.text(660, 748,
                       f"cell shows two. {n_decide} decide from the word alone and never "
                       "touch memory, and still take the same three edges: the capture", 9,
                       d.MUTED))
    body.append(d.text(660, 761,
                       "waits for DONE whether the answer came from a region or from the "
                       "bits. NOP does nothing at all, in the same three edges.", 9,
                       d.MUTED))
    body.append(d.text(40, 790,
                       "The error row is a measurement over seven contexts: a "
                       "canonical cons, a symbol, an invalid word, a bad second "
                       "operand, a full heap, a full stack and an empty stack. A "
                       "command showing nothing raised nothing in any of them.", 9,
                       d.MUTED))
    body.append(d.text(40, 806,
                       "The predicates can raise INVALID and nothing else. NOP raises "
                       "nothing at all - it does not read, does not write and cannot "
                       "fail. The write-only commands have their own: HEAP FULL belongs "
                       "to CONS alone, and the two stack errors to PUSH and POP alone.", 9,
                       d.MUTED))
    body.append(d.text(40, 834,
                       "measured by tools/figures_model.command_sweep in the Amaranth "
                       "simulator: strobes sampled in EXEC, captures and pointer moves "
                       "after DONE, errors as latched. The sweep asserts that each",
                       8.5, d.MUTED))
    body.append(d.text(40, 848,
                       "the seven READ commands strobe the region their own names "
                       "promise, that CONS writes only the heap and PUSH only the "
                       "stack, that DEREF reads both pointer regions, and that NOP "
                       "touches nothing at all.", 8.5, d.MUTED))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-commands.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
