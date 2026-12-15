"""Panel 2: the word plane. Every one of the 2^18 object words, by verdict.

The claim this drawing makes is exhaustive and cheap: `objects.check` and
`objects.is_live` run over the whole domain in a few seconds, so the picture is
not a sample. Four regions, nested:

    malformed            CHECK refuses the bits
    immediate            CHECK passes, the word is its own value
    well formed, dead    CHECK passes, DEREF refuses because of the machine's state
    live                 CHECK passes and DEREF permits access

The one cell that changes when the heap top moves from 207 to 208 is 0x100CF.
That is the M1 invariant drawn: liveness belongs to the word *and* the machine,
and moving the heap top changes exactly one word's answer.

Counts, coordinates and the flipped cell are asserted in tools/figures_model.py
before anything is drawn.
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
PX = 1                       # one pixel per word: 512 x 512
X0, Y0 = 210, 168
SIDE = 512
RIGHT = 790                  # the magnifier column
INK = d.INK

FILL = {F.MALFORMED: "#fee2e2",     # refused by CHECK
        F.IMMEDIATE: "#cbd5e1",     # the word is the value
        F.DEAD: "#fbbf24",          # well formed, nothing to follow
        F.LIVE: "#16a34a"}          # may be dereferenced
NAME = {F.MALFORMED: "refused by CHECK",
        F.IMMEDIATE: "immediate: the word is the value",
        F.DEAD: "well formed, refused by DEREF",
        F.LIVE: "live: DEREF permits"}
BANDS = [("00  FIXNUM", 0), ("01  CONS", 128),
         ("10  SYMBOL / FUNC", 256), ("11  CHAR / SPECIAL", 384)]


def runs(plane):
    """Merge each row into constant-colour spans: 512 rows, a few spans each."""
    out = []
    for row in range(SIDE):
        base = row * SIDE
        start = 0
        prev = plane[base]
        for col in range(1, SIDE):
            code = plane[base + col]
            if code != prev:
                out.append((row, start, col - 1, prev))
                start, prev = col, code
        out.append((row, start, SIDE - 1, prev))
    return out


def plane_svg(plane):
    b = []
    for row, c0, c1, code in runs(plane):
        b.append(d.rect(X0 + c0 * PX, Y0 + row * PX, (c1 - c0 + 1) * PX, PX,
                        FILL[code], "none", rx=0))
    b.append(d.rect(X0, Y0, SIDE, SIDE, "none", "#334155", rx=0, sw=1.2))
    for label, row in BANDS:
        y = Y0 + row
        b.append(d.text(X0 - 14, y + 60, label, 9, INK, anchor="end", mono=True))
        if row:
            b.append(d.line(X0, y, X0 + SIDE, y, "#475569", 0.5, marker=False))
    b.append(d.text(X0 + SIDE / 2, Y0 - 12,
                    "column = word[8:0]      row = word[17:9]", 9, d.MUTED,
                    anchor="middle", mono=True))
    b.append(d.text(X0 + SIDE / 2, Y0 - 28, "every object word, one pixel each",
                    10, INK, anchor="middle"))
    return b


def outline(rows, cols):
    """The CHECK boundary: five boxes, and they never move."""
    row0, row1 = rows
    col0, col1 = cols
    x = X0 + col0 * PX
    y = Y0 + row0 * PX
    w = (col1 - col0 + 1) * PX
    h = (row1 - row0 + 1) * PX
    return d.rect(x - 1, y - 1, max(w, 1) + 2, max(h, 1) + 2, "none", "#0f172a",
                  rx=0, sw=1.4)


def leader(points, colour="#0f172a"):
    pts = " ".join(f"{x},{y}" for x, y in points)
    x, y = points[0]
    return (f"<polyline points='{pts}' fill='none' stroke='{colour}' "
            f"stroke-width='1' stroke-dasharray='3 3'/>"
            f"<circle cx='{x}' cy='{y}' r='2.6' fill='{colour}'/>")


def mag_cons(x, y, scale, planes):
    """The eight well formed cons rows twice: hp 207 above, hp 208 below."""
    rows, cols, rh = 8, 320, 9
    b = [d.text(x, y - 12, "CONS band: 8 rows of 128 pass CHECK, 207 cells live",
                10, INK, weight="bold")]
    for i, (hp, label) in enumerate(((207, "hp = 207, after boot"),
                                     (208, "hp = 208, after one CONS"))):
        plane = planes[hp]
        top = y + i * (rows * rh + 22)
        b.append(d.text(x, top - 4, label, 8, d.MUTED, mono=True))
        for row in range(rows):
            for col in range(cols):
                code = plane[0x10000 + row * SIDE + col]
                b.append(d.rect(x + col * scale, top + row * rh, scale, rh,
                                FILL[code], "none", rx=0))
        b.append(d.rect(x, top, cols * scale, rows * rh, "none", "#334155", rx=0,
                        sw=1))
        fx = x + hp * scale
        b.append(d.line(fx, top - 2, fx, top + rows * rh + 2, "#b91c1c", 1.2,
                        marker=False))
    return b


def mag_flip(x, y, planes):
    """Eight words around the frontier, big enough to count, at both heap tops."""
    cols = list(range(204, 212))
    cell_w, cell_h = 26, 22
    b = [d.text(x, y - 12, "eight words around the frontier, at both heap tops",
                10, INK, weight="bold")]
    for i, hp in enumerate((207, 208)):
        plane = planes[hp]
        top = y + i * (cell_h + 30)
        b.append(d.text(x, top - 5, f"hp = {hp}", 8, d.MUTED, mono=True))
        for j, col in enumerate(cols):
            word = 0x10000 + col
            code = plane[word]
            b.append(d.rect(x + j * cell_w, top, cell_w - 1, cell_h, FILL[code],
                            "#334155", rx=0, sw=0.8))
            b.append(d.text(x + j * cell_w + cell_w / 2 - 0.5, top + 8, f"{col}",
                            6.5, d.MUTED, anchor="middle", mono=True))
        verdict = "refused" if plane[0x100CF] != F.LIVE else "LIVE"
        b.append(d.rect(x + 3 * cell_w - 2, top - 2, cell_w + 2, cell_h + 4,
                        "none", "#0f172a", rx=0, sw=1.6))
        b.append(d.text(x + 8 * cell_w + 8, top + 6, "0x100CF", 7.5, d.MUTED,
                        mono=True))
        b.append(d.text(x + 8 * cell_w + 8, top + 18, verdict, 8.5,
                        "#b91c1c" if verdict == "refused" else "#15803d",
                        mono=True))
    return b


def mag_symbols(x, y, scale, plane):
    """Symbols 0-511 and functions 0-63: both well formed, only one ever live."""
    b = [d.text(x, y - 12, "SYMBOL / FUNCTION band: 576 pass CHECK, 26 live",
                10, INK, weight="bold")]
    cols = 96
    for row, base, label in ((0, 0x20000, "symbols 0-511"),
                             (1, 0x28000, "functions 0-63")):
        for col in range(cols):
            code = plane[base + col]
            b.append(d.rect(x + col * scale, y + row * 16, scale, 15, FILL[code],
                            "none", rx=0))
        b.append(d.text(x - 6, y + row * 16 + 11, label, 8, d.MUTED, anchor="end",
                        mono=True))
    b.append(d.rect(x, y, cols * scale, 31, "none", "#334155", rx=0, sw=1))
    for col, label, colour in ((26, "26 interned", "#0f766e"),
                               (64, "64 functions", "#4338ca")):
        b.append(d.line(x + col * scale, y - 3, x + col * scale, y + 34, colour,
                        1.1, "3 2", marker=False))
        b.append(d.text(x + col * scale, y + 46, label, 8, colour,
                        anchor="middle"))
    b.append(d.text(x + 82 * scale, y + 46, "past the store", 8, "#b91c1c",
                    anchor="middle"))
    return b


def legend(x, y, counts):
    b = [d.text(x, y, "what each colour means", 11, INK, weight="bold")]
    order = [(F.LIVE, counts[F.LIVE]), (F.DEAD, counts[F.DEAD]),
             (F.IMMEDIATE, counts[F.IMMEDIATE]), (F.MALFORMED, counts[F.MALFORMED])]
    for i, (code, n) in enumerate(order):
        yy = y + 20 + i * 19
        b.append(d.rect(x, yy - 10, 12, 12, FILL[code], "#334155", rx=1, sw=0.8))
        b.append(d.text(x + 20, yy, NAME[code], 9, INK))
        b.append(d.text(x + 370, yy, f"{n:>7}", 9, d.MUTED, anchor="end",
                        mono=True))
    yy = y + 20 + 4 * 19
    b.append(d.text(x + 20, yy, "total", 9, INK))
    b.append(d.text(x + 370, yy, f"{1 << 18:>7}", 9, d.MUTED, anchor="end",
                    mono=True))
    b.append(d.rect(x, yy + 7, 12, 12, "none", "#0f172a", rx=0, sw=1.4))
    b.append(d.text(x + 20, yy + 17, "the CHECK boundary: well formed", 9, INK))
    return b


def main():
    claims = F.plane_claims()
    planes = {207: F.word_plane(207), 208: F.word_plane(208)}
    flipped = claims["changed"]
    assert [c for c in range(1 << 18) if planes[207][c] != planes[208][c]] == [flipped]

    body = d.head(W, H, "M1 word plane: every object word, by verdict",
                  "one pixel per word; row is the high 9 bits, column the low 9; "
                  "green is the only region DEREF lets you follow")
    body += plane_svg(planes[207])
    for rows, cols in (((0, 127), (0, 511)),      # every fixnum
                       ((128, 135), (0, 511)),    # cons rows 0-4095
                       ((256, 256), (0, 511)),    # symbols 0-511
                       ((320, 320), (0, 63)),     # functions 0-63
                       ((384, 384), (0, 127))):   # characters 0-127
        body.append(outline(rows, cols))

    body += legend(RIGHT, 170, claims["hp207"])
    body.append(d.text(RIGHT, 300, "CHECK is a rule about bits: it cuts the plane",
                       9, d.MUTED))
    body.append(d.text(RIGHT, 313, "into five boxes and never moves. DEREF is a",
                       9, d.MUTED))
    body.append(d.text(RIGHT, 326, "rule about bits and the machine: it fills 233",
                       9, d.MUTED))
    body.append(d.text(RIGHT, 339, "of those 70336 well formed words green.",
                       9, d.MUTED))

    # leaders from the two hair-thin bands to the magnifiers that open them
    body.append(leader([(X0 + SIDE - 2, Y0 + 132), (RIGHT - 44, Y0 + 132),
                        (RIGHT - 44, 420), (RIGHT - 6, 420)]))
    body.append(leader([(X0 + SIDE - 2, Y0 + 259), (RIGHT - 22, Y0 + 259),
                        (RIGHT - 22, 716), (RIGHT - 6, 716)]))
    body += mag_cons(RIGHT, 396, 1.1, planes)
    body += mag_flip(RIGHT, 592, planes)
    body += mag_symbols(RIGHT, 700, 3.6, planes[207])

    body.append(d.text(40, 762,
                       "Pins: 0x100CF (cons row 207) is well formed and refused while hp "
                       "is 207; 0x1F0CF has bits 15:12 set and never passes CHECK, so it "
                       "has no row to point at;", 9, d.MUTED))
    body.append(d.text(40, 776,
                       "0x201FF is a well formed symbol that was never interned; 0x28020 "
                       "is a well formed function with no table to live in.", 9, d.MUTED))
    body.append(d.text(40, 798,
                       "A fixnum and a character are slate because an immediate is the "
                       "value, not a way to one: is_live never refuses them, but the "
                       "DEREF command, which must fetch a row or a record, does.", 9,
                       d.MUTED))
    body.append(d.text(40, 816,
                       "This is not a map of memory. It is a map of words that may name "
                       "memory; where a name lands is the floor plan's business.", 9,
                       d.MUTED))
    body.append(d.text(40, 848,
                       "computed by tools/figures_model.py: objects.check over all "
                       "262144 words at hp 207 and hp 208, and objects.is_live on the "
                       "well formed words that are not immediates (an immediate is a "
                       "value, so liveness adds nothing); the four totals and the single "
                       "flipped word are asserted before the figure is written",
                       8.5, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-wordplane.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
