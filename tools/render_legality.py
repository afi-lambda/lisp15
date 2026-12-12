"""The heap-pointer legality map: what CHECK accepts against what DEREF permits.

A canonical cons pointer is always a well-formed object; whether it may be
dereferenced depends on the heap top. Plotting the row index against the heap
top is the one picture this machine cannot be read off the code for, because
the two rules only separate when one is drawn against the other.

The left panel is the whole heap, schematic. The right panel is the same rule
near the boot-image boundary at a scale where one row of heap is visible: at
4096 rows across a page, hp 207 and hp 208 are a fifth of a pixel apart, and
the whole point of the picture is that those two heap tops disagree.

It refuses to redraw the tag table, and the malformed witness sits outside the
plot so it cannot be mistaken for another address.

Every case it marks is asserted against the RTL first; if the machine and the
figure ever disagree, this script exits non-zero instead of drawing.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

import render_diagrams as d  # noqa: E402
from lisp15 import objects as O  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", "arch")

ROW = 207                      # the word followed through both panels
WORD = 0x100CF                 # 01 | row 207
WITNESS = 0x1F0CF              # 01 | row 207 with bits 15:12 set
GREEN, RED = "#15803d", "#b91c1c"
GREEN_FILL, RED_FILL = "#dcfce7", "#fee2e2"


def verify():
    """The figure is a claim about the module; check it before drawing."""
    assert O.check(WORD) == WORD, "a canonical pointer must be well formed"
    assert not O.is_live(WORD, hp=ROW), "row == hp must be refused"
    assert O.is_live(WORD, hp=ROW + 1), "row < hp must be allowed"
    assert not O.is_live(O.cons(4095), hp=4095), "the top row is refused at hp 4095"
    assert O.is_live(O.cons(4095), hp=4096), "the top row is allowed when hp 4096"
    try:
        O.check(WITNESS)
    except O.InvalidObject:
        pass
    else:
        raise SystemExit("the witness is supposed to be malformed")


def panel(b, x0, x1, y0, y1, lo, hi, tick_rows, tick_hp, title):
    """One plot: row on x, heap top on y, allowed above the diagonal."""
    def px(v): return x0 + (x1 - x0) * (v - lo) / (hi - lo)
    def py(v): return y1 - (y1 - y0) * (v - lo) / (hi - lo)

    b.append(f"<polygon points='{x0},{y0} {x1},{y0} {x1},{y1}' fill='{GREEN_FILL}'/>")
    b.append(f"<polygon points='{x0},{y0} {x0},{y1} {x1},{y1}' fill='{RED_FILL}'/>")
    b.append(d.line(px(lo), py(lo), px(hi), py(hi), "#334155", 1.6, marker=False))
    b.append(d.line(x0, y1, x1, y1, "#334155", 1.2, marker=False))
    b.append(d.line(x0, y0, x0, y1, "#334155", 1.2, marker=False))
    for v in tick_rows:
        b.append(d.text(px(v), y1 + 20, str(v), 10, d.MUTED, anchor="middle", mono=True))
    for v in tick_hp:
        b.append(d.text(x0 - 8, py(v) + 4, str(v), 10, d.MUTED, anchor="end", mono=True))
    b.append(d.text((x0 + x1) / 2, y0 - 14, title, 12, d.INK, anchor="middle",
                    weight="bold"))
    return px, py


def main():
    verify()
    W, H = 1240, 720
    b = d.head(W, H, "What CHECK accepts, what DEREF permits",
               "a canonical cons pointer is always well formed; it may be "
               "dereferenced only below the heap top")
    n = O.HEAP_CELLS

    # ---- left: the whole heap, schematic
    px, py = panel(b, 110, 560, 150, 600, 0, n, (0, 2048, 4096), (0, 2048, 4096),
                   "the whole heap")
    b.append(d.text(330, 172, "DEREF allowed", 11, GREEN, anchor="middle", weight="bold"))
    b.append(d.text(140, 300, "refused", 11, RED, anchor="start", weight="bold"))
    b.append(d.text(140, 318, "row \u2265 hp", 10, RED, anchor="start", mono=True))
    b.append(d.line(110, py(ROW), 560, py(ROW), "#94a3b8", 1, "4 4", marker=False))
    b.append(d.text(554, py(ROW) - 6, "hp = 207 after boot", 9, d.MUTED, anchor="end"))
    # where the detail panel is looking: too small to draw a box around
    b.append(f"<circle cx='{px(ROW)}' cy='{py(ROW)}' r='4' fill='#0f172a'/>")
    b.append(d.line(px(ROW) + 4, py(ROW) - 4, 260, 470, "#0f172a", 1))
    b.append(d.text(266, 466, "the right panel looks here, one row per 12 px",
                    10, d.INK, mono=True))
    b.append(d.text(335, 640, "every point in this square is a well-formed CONS "
                              "object: CHECK = 1", 10, d.MUTED, anchor="middle"))

    # ---- right: the boundary, a row of heap to a whole dot
    lo, hi = 200, 216
    px, py = panel(b, 800, 1180, 150, 600, lo, hi, (200, 204, 212, 216),
                   (200, 204, 208, 216), "the same rule at the boundary")
    b.append(d.text(990, 172, "DEREF allowed", 11, GREEN, anchor="middle", weight="bold"))
    b.append(d.text(830, 580, "refused", 11, RED, weight="bold"))

    xr = px(ROW)
    b.append(d.line(xr, 150, xr, 600, "#0f172a", 1, "3 3", marker=False))
    b.append(d.text(xr, 616, "row 207", 10, d.INK, anchor="middle", mono=True))
    for hp, colour in ((ROW, RED), (ROW + 1, GREEN)):
        b.append(d.line(800, py(hp), 1180, py(hp), colour, 1, "2 3", marker=False))
        b.append(d.text(806, py(hp) - 6, f"hp {hp}", 10, colour, mono=True))
    b.append(f"<circle cx='{xr}' cy='{py(ROW)}' r='6' fill='{RED}'/>")
    b.append(d.text(xr + 16, py(ROW) + 20, "refused: row == hp", 11, RED, weight="bold"))
    b.append(f"<circle cx='{xr}' cy='{py(ROW + 1)}' r='6' fill='{GREEN}'/>")
    b.append(d.text(xr + 16, py(ROW + 1) - 12, "allowed: row < hp", 11, GREEN,
                    weight="bold"))

    # ---- what is being followed, and what is not on the map at all
    b.append(d.rect(600, 300, 170, 108, "#f8fafc", "#cbd5e1", rx=6))
    b.append(d.text(614, 322, "the word", 10, d.MUTED, weight="bold"))
    for i, s in enumerate(["0x100CF", "01 | row 207", "CHECK = 1 always",
                           "DEREF = 0, then 1"]):
        b.append(d.text(614, 344 + i * 17, s, 10, d.INK, mono=True))

    b.append(d.rect(110, 656, 520, 48, "#f8fafc", "#cbd5e1", rx=6))
    b.append(d.text(124, 676, "not on this map: 0x1F0CF, a cons word with bits 15:12",
                    10, d.INK))
    b.append(d.text(124, 694, "set. CHECK = 0, so it names no row at all.", 10, d.INK))

    b.append(d.text(660, 676, "is_live(word, hp) is true exactly above the diagonal,",
                    10, d.MUTED))
    b.append(d.text(660, 694, "never on it: the boundary row is still unallocated.",
                    10, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-legality.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
