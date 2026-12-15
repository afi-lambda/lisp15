"""Panel 3: the boot image as a graph, not as a table.

The 207 rows are not storage that happens to be full. They are 26 property
lists laid down by one bump pointer, in table order, each block being its name
characters followed by its PLIST cells. Each cdr points at the next row of the
same property list and the last one holds NIL; the only links that travel are the
26 car pointers from each symbol's PLIST cell back to its name list.

What the picture has to make obvious: the blocks are contiguous and owned, the
name list is shared by the PLIST through that one back pointer, and 207 is a
sum, not a constant.

Every number and every chip label comes from `tools/figures_model.boot_rows`,
which asserts the layout, the block boundaries, the adjacency of every cdr that
is itself a cons, the NIL that ends each block's name list and each PLIST chain
walked from its symbol's record, and the target of every back pointer, before
anything is drawn.
"""

import math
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
X0, X1 = 90, 1140
STRIP_Y, CAR_H, CDR_H = 306, 26, 26

CAR_FILL = {"character": "#dbeafe", "symbol": "#e0e7ff", "cons": "#fde68a",
            "fixnum": "#ccfbf1", "nil": "#f1f5f9"}
CDR_FILL = {"cons": "#fde68a", "nil": "#f8fafc", "symbol": "#e0e7ff"}
KIND_NAME = {"character": "a character", "symbol": "an indicator or a value",
             "cons": "a pointer to the name list", "fixnum": "an opcode",
             "nil": "empty"}


def cell_w(data):
    return (X1 - X0) / data["hp"]


def cx(data, row):
    w = cell_w(data)
    return X0 + (row + 0.5) * w


def strip(data):
    b = []
    w = cell_w(data)
    for r in data["rows"]:
        x = X0 + r["row"] * w
        b.append(d.rect(x, STRIP_Y, max(w - 0.35, 0.4), CAR_H,
                        CAR_FILL.get(r["car_kind"], "#e2e8f0"), "none", rx=0))
        b.append(d.rect(x, STRIP_Y + CAR_H + 1, max(w - 0.35, 0.4), CDR_H,
                        CDR_FILL.get(r["cdr_kind"], "#f8fafc"), "none", rx=0))
    for o in data["owners"]:
        x = X0 + o["start"] * w
        b.append(d.line(x, STRIP_Y, x, STRIP_Y + CAR_H + CDR_H, "#475569", 0.5,
                        marker=False))
    # the block the cutaway below expands
    car = next(o for o in data["owners"] if o["name"] == "CAR")
    hx, hw = X0 + car["start"] * w, car["length"] * w
    b.append(d.rect(hx - 1, STRIP_Y - 3, hw + 2, CAR_H + CDR_H + 7, "none",
                    "#0f766e", rx=1, sw=1.6))
    b.append(d.line(hx + hw / 2, STRIP_Y + CAR_H + CDR_H + 6, hx + hw / 2, 494,
                    "#0f766e", 0.9, "3 3", marker=False))
    b.append(d.text(hx + hw / 2 + 6, 480, "expanded below", 8, "#0f766e"))
    b.append(d.rect(X0, STRIP_Y, X1 - X0, CAR_H + CDR_H + 1, "none", "#334155",
                    rx=0, sw=1))
    b.append(d.line(X0, STRIP_Y + CAR_H, X1, STRIP_Y + CAR_H, "#94a3b8", 0.6,
                    marker=False))
    b.append(d.text(X0 - 8, STRIP_Y + CAR_H - 6, "car", 9, d.MUTED, anchor="end",
                    mono=True))
    b.append(d.text(X0 - 8, STRIP_Y + CAR_H + CDR_H - 4, "cdr", 9, d.MUTED,
                    anchor="end", mono=True))
    return b


def arcs(data):
    """The 26 car pointers that travel: each PLIST cell back to its name list."""
    b = []
    for a in data["arcs"]:
        x1, x2 = cx(data, a["src"]), cx(data, a["dst"])
        span = abs(x2 - x1)
        lift = 18 + min(span * 0.85, 74)
        top = STRIP_Y - lift
        b.append(f"<path d='M{x1},{STRIP_Y - 2} Q{(x1 + x2) / 2},{top} "
                 f"{x2},{STRIP_Y - 2}' fill='none' stroke='#b45309' "
                 f"stroke-width='1.1'/>")
        b.append(f"<circle cx='{x2}' cy='{STRIP_Y - 2}' r='2' fill='#b45309'/>")
    b.append(d.text(X0, STRIP_Y - 96, "the 26 links that travel: each PLIST cell's "
                                      "car points back to its own name list", 10,
                    "#b45309"))
    b.append(d.text(X0, STRIP_Y - 82, "every cdr but the last of each list points at the next "
                                      "row, which is what one bump pointer leaves "
                                      "behind", 9, d.MUTED))
    return b


def blocks(data):
    """Ownership brackets and names under the strip: 26 blocks, no gaps."""
    b = []
    w = cell_w(data)
    for o in data["owners"]:
        x = X0 + o["start"] * w
        bw = o["length"] * w
        colour = "#0f172a" if o["index"] % 2 else "#475569"
        b.append(d.line(x, STRIP_Y + 56, x + bw, STRIP_Y + 56, colour, 1.0,
                        marker=False))
        b.append(d.line(x, STRIP_Y + 52, x, STRIP_Y + 60, colour, 1.0, marker=False))
        b.append(d.line(x + bw, STRIP_Y + 52, x + bw, STRIP_Y + 60, colour, 1.0,
                        marker=False))
        label = o["name"] if o["length"] >= len(o["name"]) + 3 else o["name"][:3]
        b.append(f"<g transform='translate({x + bw / 2 + 2},{STRIP_Y + 66}) "
                 f"rotate(-90)'>"
                 + d.text(0, 0, label, 6.8, d.INK, anchor="end", mono=True)
                 + "</g>")
        b.append(d.text(x + bw / 2, STRIP_Y + 50, str(o["start"]), 6.2, d.MUTED,
                        anchor="middle", mono=True))
    b.append(d.text(X0, STRIP_Y + 150,
                    "26 blocks in table order: name characters, then the PLIST "
                    "cells. The number under each block is its first row, so the "
                    "blocks tile 0..206 with no gaps.", 9, d.MUTED))
    return b


def legend(data):
    b = [d.text(X0, 130, "what a cell holds", 11, INK, weight="bold")]
    order = [("character", data["car_kinds"]["character"], "car"),
             ("symbol", data["car_kinds"]["symbol"], "car"),
             ("fixnum", data["car_kinds"]["fixnum"], "car"),
             ("cons", data["car_kinds"]["cons"], "car"),
             ("nil", data["car_kinds"]["nil"], "car")]
    for i, (kind, n, where) in enumerate(order):
        x = X0 + i * 190
        b.append(d.rect(x, 142, 12, 12, CAR_FILL[kind], "#334155", rx=1, sw=0.8))
        b.append(d.text(x + 18, 152, f"{n} x {KIND_NAME[kind]}", 9, INK))
    b.append(d.text(X0, 176,
                    "207 rows in all: 119 name characters + 45 indicators and "
                    "values + 26 name-list pointers + 16 opcodes + 1 empty row",
                    9, d.MUTED))
    return b


def chip(x, y, row, wide=132, tall=54):
    """One heap row as a row of two halves: what the car is, what the cdr is."""
    kind_c, kind_d = row["car_kind"], row["cdr_kind"]
    b = [d.rect(x, y, wide, tall, "#ffffff", "#334155", rx=3, sw=1)]
    b.append(d.rect(x, y, wide, tall / 2, CAR_FILL.get(kind_c, "#e2e8f0"),
                    "none", rx=3))
    b.append(d.rect(x, y + tall / 2, wide, tall / 2, CDR_FILL.get(kind_d, "#f8fafc"),
                    "none", rx=3))
    b.append(d.rect(x, y, wide, tall, "none", "#334155", rx=3, sw=1))
    b.append(d.text(x + 6, y + 13, F.describe(row["car"]), 9.5, INK, mono=True))
    b.append(d.text(x + 6, y + 29, F.describe(row["cdr"]), 9.5, INK, mono=True))
    b.append(d.text(x + wide - 6, y + 13, "car", 6.5, d.MUTED, anchor="end"))
    b.append(d.text(x + wide - 6, y + 29, "cdr", 6.5, d.MUTED, anchor="end"))
    b.append(d.text(x + 6, y - 5, f"row {row['row']}", 8, d.MUTED, mono=True))
    return b


def cutaway(y):
    """CAR end to end: name entry, record, name list, PLIST, and the back link."""
    c = F.cutaway("CAR")
    o = c["owner"]
    b = [d.text(40, y, "one symbol, end to end: CAR", 13, INK, weight="bold")]
    b.append(d.text(40, y + 16,
                    f"block {o['start']}..{o['start'] + o['length'] - 1}, record "
                    f"{o['index']} of syms, entry {o['index']} of names", 9, d.MUTED))

    # name entry, 144 bits
    nx, nw = 40, 470
    ny = y + 34
    b.append(d.text(nx, ny - 6, "name entry 8 of names", 9, INK, weight="bold"))
    b.append(d.rect(nx, ny, nw, 26, "#f0fdf4", "#15803d", rx=1, sw=1))
    char_w = nw * 128 / 144
    for j, ch in enumerate(c["chars"]):
        cw = char_w / 16
        b.append(d.rect(nx + j * cw, ny, cw, 26, "#dcfce7", "#15803d", rx=0, sw=0.6))
        b.append(d.text(nx + j * cw + cw / 2, ny + 17, ch, 10, INK,
                        anchor="middle", mono=True))
    b.append(d.rect(nx + char_w, ny, nw * 5 / 144, 26, "#e0e7ff", "#4338ca", rx=0,
                    sw=0.8))
    b.append(d.text(nx + char_w + nw * 2.5 / 144, ny + 17, str(len(c["chars"])), 9,
                    INK, anchor="middle", mono=True))
    b.append(d.rect(nx + char_w + nw * 5 / 144, ny, nw * 11 / 144, 26, "#f8fafc",
                    "#94a3b8", rx=0, sw=0.8))
    b.append(d.text(nx, ny + 38,
                    "16 characters at 8 bits in 128 bits, character 0 lowest; "
                    "low byte first", 8, d.MUTED))
    b.append(d.text(nx + nw, ny + 38, "len 132:128, reserved 143:133", 8, d.MUTED,
                    anchor="end"))

    # record, 36 bits
    ry = ny + 62
    b.append(d.text(nx, ry - 6, "record 8 of syms", 9, INK, weight="bold"))
    b.append(d.rect(nx, ry, nw, 26, "#ffffff", "#334155", rx=1, sw=1))
    spans = [(35, 27, "#f8fafc", "spare"), (26, 9, "#fff7ed", "plist"),
             (8, 0, "#e0e7ff", "idx")]
    for msb, lsb, fill, label in spans:
        fx = nx + (35 - msb) * nw / 36
        fw = (msb - lsb + 1) * nw / 36
        b.append(d.rect(fx, ry, fw, 26, fill, "#94a3b8", rx=0, sw=0.8))
        b.append(d.text(fx + fw / 2, ry + 17, label, 9, INK, anchor="middle",
                        mono=True))
    b.append(d.text(nx, ry + 38,
                    "the record does not hold the name: it holds "
                    f"0x{c['record'] >> 9:05X}, the PLIST object at row "
                    f"{(c['record'] >> 9) & 0xFFF:03d}", 8, d.MUTED))

    # the name list, rows 52..54
    lx, ly = 560, y + 48
    b.append(d.text(lx, ly - 18, "name list: one cell per character", 9, INK,
                    weight="bold"))
    for j, row in enumerate(c["cells"][:len(c["chars"])]):
        b += chip(lx + j * 148, ly, row, 132, 44)
        if j:
            b.append(d.line(lx + j * 148 - 14, ly + 33, lx + j * 148 - 2, ly + 33,
                            "#b45309", 1.2))

    # the PLIST chain, rows 55..58
    py = y + 160
    b.append(d.text(lx, py - 18, "PLIST: the cons the record points at", 9, INK,
                    weight="bold"))
    for j, row in enumerate(c["chain"]):
        b += chip(lx + j * 148, py, row, 132, 44)
        if j:
            b.append(d.line(lx + j * 148 - 14, py + 33, lx + j * 148 - 2, py + 33,
                            "#b45309", 1.2))
    # the back pointer: cell 56's car is the name list
    first = c["cells"][0]
    x_src = lx + 148 + 64          # cell 56, car half
    x_dst = lx + 64                # cell 52, cdr half
    y_src, y_dst = py, ly + 44
    mid = (y_src + y_dst) / 2
    b.append(f"<path d='M{x_src},{y_src} C{x_src},{mid + 14} "
             f"{x_dst},{mid - 14} {x_dst},{y_dst}' fill='none' stroke='#0f766e' "
             f"stroke-width='1.4' stroke-dasharray='4 3'/>")
    b.append(f"<circle cx='{x_dst}' cy='{y_dst}' r='2.6' fill='#0f766e'/>")
    b.append(d.text(790, (ly + 44 + py) / 2 - 12, f"car = row {first['row']}:",
                    9, "#0f766e"))
    b.append(d.text(790, (ly + 44 + py) / 2, "the name list above,", 9, "#0f766e"))
    b.append(d.text(790, (ly + 44 + py) / 2 + 12, "shared, not copied", 9,
                    "#0f766e"))
    b.append(d.text(lx, py + 92,
                    "PNAME is a pair whose car is the indicator PNAME and whose "
                    "cdr is a second pair holding the pointer to the name list.",
                    9, d.MUTED))
    b.append(d.text(lx, py + 106,
                    "That is why the name is not in the record: one record points at "
                    "a name list of any length.", 9, d.MUTED))
    b.append(d.text(40, py + 152,
                    "So a lookup is four steps and no search: symbol word, then its "
                    "record, then the PLIST object, then the cdr chain. M1 stores "
                    "all of it; it has no command yet that walks it.", 9.5, INK))
    return b


def main():
    data = F.boot_rows()
    body = d.head(W, H, "The boot image is 26 property lists, not 207 rows of data",
                  "one cell per heap row, in address order; blocks are owned by "
                  "the symbol whose record points at them")
    body += legend(data)
    body += arcs(data)
    body += strip(data)
    body += blocks(data)
    body += cutaway(500)

    body.append(d.text(40, 844,
                       "decoded by tools/figures_model.boot_rows from the image the "
                       "RTL is initialised with: block boundaries, the adjacency of "
                       "every cdr, the target of every back pointer and the five "
                       "cell counts are asserted before drawing", 8.5, d.MUTED))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-bootimage.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
