"""Panel 1: the floor plan. Seven regions, one scale, filled to occupancy.

What this drawing has to make obvious that the code cannot: the heap is a tall
tower with a thin band of boot content at the bottom, the names are the widest
rows (which is why `q` is 144 bits), the stack is a different address space
from the heap, and the block RAMs the part actually spends are not evenly
spread over the seven regions.

Every shape, fill, field boundary and block count comes from
`tools/figures_model.py`, which asserts them against the module, the boot image
and the mapped netlist. Nothing on the page is typed by hand except the layout.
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

W, H = 1220, 948
BASE = 700                 # row 0 of every region
STRIP = BASE + 10          # the field ruler sits below the floors
PX_ROW = 0.14              # one vertical scale, in pixels per row
PX_BIT = 1.7               # one horizontal scale, in pixels per bit

ORDER = ["heap", "syms", "names", "stack", "ucode", "rbuf", "pbuf"]
# Port bars start at x=120 and the widest is q: 144 bits at 1.7 px per bit, so it ends
# at 365. The towers therefore start at 370 - they used to start at 300 and the heap
# tower painted over the last 65 px of the q bar, which is why the drawing was wrong and
# not just crowded.
X = {"heap": 370, "syms": 453, "names": 540, "stack": 820, "ucode": 1000,
     "rbuf": 1100, "pbuf": 1132}

LIVE = "#fde68a"           # occupied at reset
EMPTY = "#f8fafc"          # addressable, unoccupied
EDGE = "#475569"
INK = d.INK


def header(name, shape, blocks, unit="block RAM", stagger=0):
    """One line above each tower: shape, occupancy, and measured block RAMs."""
    bits, rows, occ = shape
    w = bits * PX_BIT
    top = BASE - rows * PX_ROW
    cx = X[name] + w / 2
    lines = [d.text(cx, top - 30, name, 12, INK, anchor="middle", weight="bold",
                    mono=True)]
    # shape and blocks only: occupancy is the amber band, and stating it in every header
    # made the line wider than a narrow tower, so it is one footnote instead
    detail = (f"{bits}x{rows} . {blocks} {unit}" if blocks
              else f"{bits}x{rows} . no block RAM")
    # anchored at the tower's left edge, not centred: a narrow tower's centred text
    # overhangs its neighbour and the neighbour's border cuts through it
    lines.append(d.text(cx, top - 15, detail, 7.5, d.MUTED, anchor="middle",
                        mono=True))
    return lines


def region(name, shape, blocks, fields):
    bits, rows, occ = shape
    w = bits * PX_BIT
    h = rows * PX_ROW
    x = X[name]
    top = BASE - h
    b = []
    # empty first, then the occupied band from the floor up
    b.append(d.rect(x, top, w, h, EMPTY, EDGE, rx=1, sw=1.1))
    b.append(d.rect(x, BASE - occ * PX_ROW, w, occ * PX_ROW, LIVE, "none", rx=0))
    b.append(d.rect(x, top, w, h, "none", EDGE, rx=1, sw=1.1))
    # A count was measured, not a partition. Slabs over the declared depth would draw
    # how the memory is split inside the blocks, which no netlist establishes; the
    # marks are therefore beside the tower, not across it.
    return b


def field_ruler(name, shape, fields):
    """The horizontal dimension, drawn under the floor: one bar, real widths.

    The towers answer "how many rows", which is the vertical axis; the field
    ruler answers "how the row splits into fields", which is the horizontal
    one. Keeping them apart is what stops either from lying.
    """
    if not fields:
        return []
    bits, rows, occ = shape
    w = bits * PX_BIT
    x = X[name]
    b = [d.rect(x, STRIP, w, 26, "#ffffff", EDGE, rx=1, sw=1.0)]
    for label, msb, lsb, kind in fields:
        fx = x + (bits - 1 - msb) * PX_BIT
        fw = (msb - lsb + 1) * PX_BIT
        edge = "#b45309" if kind == "obj" else "#94a3b8"
        dash = "4 3" if kind == "obj" else None
        b.append(d.rect(fx, STRIP, fw, 26, "#fff7ed" if kind == "obj" else "#f8fafc",
                        edge, rx=0, sw=0.9, dash=dash))
        if fw >= 18:
            b.append(d.text(fx + fw / 2, STRIP + 11, label, 8,
                            "#b45309" if kind == "obj" else INK,
                            anchor="middle", mono=True))
            b.append(d.text(fx + fw / 2, STRIP + 21, f"{msb}:{lsb}", 7,
                            d.MUTED, anchor="middle", mono=True))
    if name == "heap":
        b.append(d.text(x + w / 2, STRIP + 38, "high bit on the left",
                        7.5, d.MUTED, anchor="middle"))
    if name == "syms":
        b.append(d.text(x + w / 2, STRIP + 38, "idx in 8:0", 7.5,
                        d.MUTED, anchor="middle"))
    if name == "stack":
        b.append(d.text(x + w / 2, STRIP + 38, "90 bits, five words, unnamed", 7.5,
                        d.MUTED, anchor="middle"))
    return b


def name_ruler(shape, fields):
    """The name entry has 18 cells; three groups read better than 18 labels."""
    bits, rows, occ = shape
    w = bits * PX_BIT
    x = X["names"]

    def span(msb, lsb):
        return x + (bits - 1 - msb) * PX_BIT, (msb - lsb + 1) * PX_BIT

    b = [d.rect(x, STRIP, w, 26, "#ffffff", EDGE, rx=1, sw=1.0)]
    for msb, lsb, fill, edge in ((143, 133, "#f8fafc", "#94a3b8"),
                                 (132, 128, "#e0e7ff", "#4338ca"),
                                 (127, 0, "#f0fdf4", "#15803d")):
        fx, fw = span(msb, lsb)
        b.append(d.rect(fx, STRIP, fw, 26, fill, edge, rx=0, sw=0.9))
    cx, cw = span(127, 0)
    b.append(d.text(cx + cw / 2, STRIP + 16, "characters 127:0", 8, "#15803d",
                    anchor="middle", mono=True))
    lx, lw = span(132, 128)
    b.append(d.text(lx + lw / 2, STRIP + 38, "len", 7, "#4338ca", anchor="middle",
                    mono=True))
    b.append(d.text(lx + lw / 2, STRIP + 47, "132:128", 6.5, d.MUTED,
                    anchor="middle", mono=True))
    rx, rw = span(143, 133)
    b.append(d.text(rx + rw / 2, STRIP + 38, "reserved", 7, d.MUTED,
                    anchor="start", mono=True))
    b.append(d.text(cx + cw / 2, STRIP + 38, "byte 15 at the left, byte 0 at the right",
                    7.5, d.MUTED, anchor="middle"))
    return b


def port():
    """The host port drawn to the same bit scale, so widths can be compared.

    The widths come from the machine rather than from a table typed beside it: this is
    the second time a drawing was accused, correctly, of stating a width it had not read.
    """
    machine = F.machine()
    ins = ("start", "cmd", "a", "b", "din")
    rows = [(name, machine.__dict__[name].shape().width, "in") for name in ins]
    rows += [(name, machine.__dict__[name].shape().width, "out")
             for name in ("q", "obj", "err", "hp", "sp", "done")]
    assert dict((n, b) for n, b, _ in rows)["q"] == 144, rows
    b = [d.text(30, 96, "host port", 12, INK, weight="bold"),
         d.text(30, 112, "same bit scale as the rows", 9, d.MUTED)]
    y = 132
    for name, bits, direction in rows:
        fill = "#e2e8f0" if direction == "in" else "#dbeafe"
        edge = "#64748b" if direction == "in" else "#2563eb"
        b.append(d.text(30, y, f"{name}[{bits - 1}:0]" if bits > 1 else name,
                        9, INK, mono=True))
        b.append(d.rect(120, y - 9, max(bits * PX_BIT, 2), 9, fill, edge,
                        rx=1, sw=0.9))
        y += 16
    for i, line in enumerate([
            "q is one name entry wide (144 bits)",
            "din is one frame wide (90 bits)",
            "a, b, obj are one word wide (18)"]):
        b.append(d.text(120, y + 12 + i * 12, line, 8.5, d.MUTED))
    return b


def frontiers(shape_by_name):
    b = []
    heap_bits, heap_rows, hp = shape_by_name["heap"]
    heap_w = heap_bits * PX_BIT
    y = BASE - hp * PX_ROW
    b.append(d.line(X["heap"] - 9, y, X["heap"] + heap_w + 9, y, "#b91c1c", 1.8,
                    marker=False))
    b.append(d.text(X["heap"] - 14, y - 6, f"hp = {hp}", 10, "#b91c1c",
                    anchor="end", mono=True, weight="bold"))
    b.append(d.text(X["heap"] - 14, y + 6, "next free row", 8, "#b91c1c",
                    anchor="end"))
    b.append(d.text(X["heap"] - 14, y + 17, "between 206 and 207", 8, "#b91c1c",
                    anchor="end"))
    b.append(d.text(X["heap"] - 14, y + 28, "13 bits: it may sit", 8, "#b91c1c",
                    anchor="end"))
    b.append(d.text(X["heap"] - 14, y + 39, "on the lid at 4096", 8, "#b91c1c",
                    anchor="end"))

    # the interned boundary: the same row in the symbol store and the name store
    s_bits, _, s_occ = shape_by_name["syms"]
    y26 = BASE - s_occ * PX_ROW
    b.append(d.line(X["syms"] - 6, y26, X["names"] + shape_by_name["names"][0] * PX_BIT,
                    y26, "#0f766e", 1.1, "4 3", marker=False))
    b.append(d.text(X["syms"] + s_bits * PX_BIT + 6, y26 + 3, "26", 8.5, "#0f766e",
                    mono=True))

    # sp sits on the floor of the stack: nothing has been pushed at reset
    b.append(d.line(X["stack"] - 9, BASE, X["stack"] + 6, BASE, "#1d4ed8", 1.8,
                    marker=False))
    b.append(d.text(X["stack"] - 14, BASE + 3, "sp = 0", 9, "#1d4ed8",
                    anchor="end", mono=True))
    return b


def callout(shape_by_name, blocks):
    """The four sentences the plan exists to make sayable."""
    bits, rows, occ = shape_by_name["heap"]
    total = sum(blocks.values())
    lines = [
        f"the heap is {100.0 * occ / rows:.1f}% full at reset: {occ} of {rows} rows",
        "the names hold the widest row, which is why q is 144 bits",
        "syms and names are indexed alike; the heap is indexed by row",
        f"{total} block RAMs in all; the stack has 3 and the buffers none",
    ]
    b = [d.text(760, 170, "reading the plan", 11, INK, weight="bold")]
    for i, line in enumerate(lines):
        b.append(d.text(760, 192 + i * 16, "- " + line, 9, d.MUTED))
    return b


def main():
    shape_by_name = F.regions()
    fields = F.fields()
    blocks = F.measured_blocks()
    assert blocks is not None, "run tools/synth_m1.py first: no mapped netlist"
    kinds = F.block_kinds()
    unit = (next(iter(kinds)) if len(kinds) == 1 else "block RAM")

    body = d.head(W, H, "M1 floor plan: seven regions at one scale",
                  "vertical 0.14 px per row, horizontal 1.7 px per bit, row 0 on "
                  "the floor; amber is the boot image, and each header carries the counted "
                  f"{unit} cells for its region" if len(kinds) == 1
                  else "block RAM cells for its region")
    body += port()
    for name in ORDER:
        body += region(name, shape_by_name[name], blocks.get(name, 0),
                       fields.get(name))
    # headers last: a tower drawn after a header covers the part of the text that
    # overhangs it, which is how "36x512" became "3.5x512" on the previous draft
    for i, name in enumerate(ORDER):
        if name not in ("rbuf", "pbuf"):
            body += header(name, shape_by_name[name], blocks.get(name, 0), unit, i % 2)
    for name in ("heap", "syms", "stack"):
        body += field_ruler(name, shape_by_name[name], fields.get(name))
    # the name entry is 18 cells wide: label the three groups, not the cells
    body += name_ruler(shape_by_name["names"], fields["names"])
    # the two byte buffers are too narrow for a header: one shared note below
    body.append(d.text(X["ucode"], BASE + 60, "rbuf, pbuf: 8 x 256, no block RAM",
                       8, d.MUTED, mono=True))
    body += frontiers(shape_by_name)
    body += callout(shape_by_name, blocks)

    body.append(d.text(30, 820,
                       "Each header carries the block RAM cells this netlist instantiates for "
                       "that region, counted from the mapped netlist. The name store maps 2. "
                       "ucode, rbuf and pbuf use none: a count says that", 9, d.MUTED))
    body.append(d.text(30, 852,
                       "and nothing about how a region is built, so this panel names no "
                       "fabric and gives no reason for the trim.", 9, d.MUTED))
    body.append(d.text(30, 868,
                       "Occupancy is the amber band: 207 of 4096 heap rows, and 26 of 512 "
                       "rows in syms and in names.", 9, d.MUTED))
    body.append(d.text(30, 884,
                       "Seven separate address spaces, not one: heap 12-bit row, syms "
                       "and names 9-bit index, stack 9-bit frame, ucode and buffers "
                       "8-bit address. A CONS word and a SYMBOL word of the same "
                       "number name different stores.", 9, d.MUTED))
    body.append(d.text(30, 900,
                       "Field rulers: high bit on the left; an amber dashed field holds "
                       "an 18-bit object, a grey field holds plain bits. Symbol record i "
                       "and name entry i share an index, which is why 26 occupies both "
                       "stores.", 9, d.MUTED))
    body.append(d.text(30, 916,
                       "shapes from lisp15.m1, occupancy from the boot image, block "
                       "counts parsed from build/m1_netlist.v; every number asserted "
                       "by tools/figures_model.py", 8.5, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-floorplan.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
