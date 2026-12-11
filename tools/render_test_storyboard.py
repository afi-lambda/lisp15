"""Storyboard: what each M1 test does, one panel per fixture.

The panel set, the titles and the claims come from `test_inventory`, which
reads the test docstrings, so the figure follows the suite. Only the picture
per fixture is written here; a fixture without a picture gets a visible
placeholder instead of disappearing.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import test_inventory as inv  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "arch")
INK = "#1f2933"
MUTED = "#616e7c"
OK = "#15803d"
BAD = "#b91c1c"
BORDER = "#cbd5e1"
MONO = "font-family='DejaVu Sans Mono, Menlo, monospace'"
SANS = "font-family='DejaVu Sans, Helvetica, sans-serif'"


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rect(x, y, w, h, fill, stroke="none", rx=5, sw=1.1, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='{sw}'{d}/>")


def text(x, y, s, size=11, fill=INK, anchor="start", weight="normal", mono=False):
    f = MONO if mono else SANS
    return (f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' "
            f"text-anchor='{anchor}' font-weight='{weight}' {f}>{esc(s)}</text>")


def arrow(x1, y1, x2, y2, color=INK, sw=1.3):
    return (f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{color}' "
            f"stroke-width='{sw}' marker-end='url(#arrow)'/>")


def cross(x, y, s=7, color=BAD):
    return (f"<path d='M {x - s} {y - s} L {x + s} {y + s} M {x - s} {y + s} "
            f"L {x + s} {y - s}' stroke='{color}' stroke-width='2'/>")


def tick(x, y, s=7, color=OK):
    return (f"<path d='M {x - s} {y} L {x - 2} {y + s - 1} L {x + s} {y - s}' "
            f"fill='none' stroke='{color}' stroke-width='2.2'/>")


def heapbar(x, y, w, h, used, total, marks=()):
    out = [rect(x, y, w, h, "#f1f5f9", "#94a3b8", rx=3)]
    if used:
        out.append(rect(x, y, w * used / total, h, "#fed7aa", "#c2410c", rx=3))
    for cell, label, color in marks:
        cx = x + w * (cell + 0.5) / total
        out.append(rect(cx - 3, y - 3, 6, h + 6, color, "none", rx=1))
        out.append(text(cx, y + h + 14, label, 9, color, anchor="middle", mono=True))
    return out


def cell(x, y, w, h, car, cdr):
    return [rect(x, y, w / 2, h, "#fde68a", "#b45309", rx=2),
            rect(x + w / 2, y, w / 2, h, "#fcd34d", "#b45309", rx=2),
            text(x + w / 4, y + h / 2 + 4, car, 9, INK, anchor="middle", mono=True),
            text(x + 3 * w / 4, y + h / 2 + 4, cdr, 9, INK, anchor="middle", mono=True)]


def chip(x, y, w, h, label, fill="#e8f0fe", stroke="#3b82f6", size=9):
    return [rect(x, y, w, h, fill, stroke, rx=4),
            text(x + w / 2, y + h / 2 + size * 0.35, label, size, INK,
                 anchor="middle", mono=True)]


# ---------------------------------------------------------------- pictures

def p_heap05(b, x, y):
    b.extend(chip(x, y, 120, 24, "CONS(NIL,NIL)"))
    b.append(arrow(x + 60, y + 24, x + 60, y + 62))
    b.extend(heapbar(x, y + 64, 352, 26, 207, 4096, [(207, "207", "#c2410c")]))
    b.append(text(x + 160, y + 78, "boot image (0-206)", 9, MUTED))


def p_heap01(b, x, y):
    b.extend(chip(x, y, 100, 24, "CONS(NIL,NIL)"))
    b.extend(chip(x + 116, y, 100, 24, "CONS(NIL,NIL)"))
    b.extend(heapbar(x, y + 64, 352, 26, 209, 4096,
                     [(207, "207", "#c2410c"), (208, "208", "#c2410c")]))
    b.append(arrow(x + 50, y + 24, x + 50, y + 60))
    b.append(arrow(x + 166, y + 24, x + 166, y + 60))


def p_heap02(b, x, y):
    b.extend(chip(x, y, 210, 24, "CONS(0x10000FFF, 0x200001FF)"))
    b.append(arrow(x + 105, y + 24, x + 105, y + 58))
    b.extend(cell(x, y + 60, 230, 30, "0x10000FFF", "0x200001FF"))
    b.append(text(x + 240, y + 80, "READ_HEAP 207", 9, MUTED, mono=True))


def p_heap03(b, x, y):
    b.append(text(x, y + 6, "1st: CONS(a,b)", 9, MUTED, mono=True))
    b.append(text(x + 140, y + 6, "2nd: CONS(b,a)", 9, MUTED, mono=True))
    b.extend(heapbar(x, y + 40, 352, 26, 209, 4096,
                     [(207, "207 = (a.b)", "#c2410c"), (208, "208", "#c2410c")]))
    b.extend(cell(x + 20, y + 90, 160, 24, "a", "b"))
    b.append(text(x + 190, y + 106, "cell 207 unchanged", 9, OK))


def p_heap04(b, x, y):
    b.extend(heapbar(x, y + 30, 352, 26, 4096, 4096, [(4095, "4095", "#c2410c")]))
    b.append(text(x + 120, y + 18, "3 889 successful allocations", 9, MUTED))
    b.append(arrow(x + 340, y + 90, x + 340, y + 62, BAD))
    b.append(cross(x + 340, y + 100))


def p_cons01(b, x, y):
    b.extend(chip(x, y, 150, 24, "CONS(X, NIL)"))
    b.append(arrow(x + 75, y + 24, x + 75, y + 56))
    b.extend(cell(x, y + 58, 220, 30, "X", "NIL"))
    b.append(text(x + 232, y + 78, "car -> X", 9, MUTED, mono=True))


def p_cons02(b, x, y):
    b.extend(chip(x, y, 150, 24, "CONS(X, Y)"))
    b.append(arrow(x + 75, y + 24, x + 75, y + 56))
    b.extend(cell(x, y + 58, 220, 30, "X", "Y"))
    b.append(text(x + 232, y + 78, "car, cdr", 9, MUTED, mono=True))


def p_cons03(b, x, y):
    b.extend(cell(x, y + 10, 200, 28, "X", "208"))
    b.extend(cell(x + 60, y + 78, 200, 28, "Y", "NIL"))
    b.append(arrow(x + 150, y + 38, x + 160, y + 76))
    b.append(text(x + 230, y + 26, "outer = 207", 9, MUTED, mono=True))
    b.append(text(x + 230, y + 94, "inner = 208", 9, MUTED, mono=True))


def p_consx(b, x, y):
    b.extend(chip(x, y, 210, 24, "CONS(0x00000001, NIL)", "#fee2e2", "#dc2626"))
    b.append(arrow(x + 105, y + 24, x + 105, y + 62, BAD))
    b.append(cross(x + 105, y + 74))
    b.extend(heapbar(x, y + 92, 352, 22, 207, 4096))


def p_consy(b, x, y):
    b.extend(chip(x, y + 10, 120, 24, "write -> 207"))
    b.extend(chip(x + 150, y + 10, 140, 24, "read -> 0", "#f1f5f9", "#94a3b8"))
    b.append(arrow(x + 60, y + 34, x + 60, y + 70))
    b.append(cross(x + 220, y + 58))
    b.append(text(x + 232, y + 62, "must not strobe", 9, BAD))
    b.extend(heapbar(x, y + 84, 352, 22, 208, 4096, [(207, "207", "#c2410c")]))


def p_stk01(b, x, y):
    b.extend(chip(x, y, 90, 22, "PUSH"))
    b.extend(chip(x + 110, y, 90, 22, "READ 0"))
    b.extend(chip(x + 220, y, 90, 22, "POP"))
    for dx in (45, 155, 265):
        b.append(arrow(x + dx, y + 22, x + dx, y + 58))
    for i, w in enumerate(["exp", "env", "args", "tmp", "kind"]):
        b.append(rect(x + i * 62, y + 60, 58, 26, "#fee2e2", "#b91c1c", rx=2))
        b.append(text(x + i * 62 + 29, y + 77, w, 9, INK, anchor="middle", mono=True))
    b.append(text(x, y + 108, "one frame, 160 bits, SP 0 -> 1 -> 0", 9, MUTED))


def p_stk02(b, x, y):
    b.extend(heapbar(x, y + 30, 352, 24, 512, 512, [(511, "511", "#c2410c")]))
    b.append(text(x + 90, y + 18, "512 pushes, SP follows each one", 9, MUTED))
    b.append(arrow(x + 340, y + 92, x + 340, y + 60, BAD))
    b.append(cross(x + 340, y + 102))


def p_obj01(b, x, y):
    words = [("0x00000000", True), ("0x00000001", False), ("0x20000000", False),
             ("0x20000001", True), ("0x100000CF", True), ("0x10001000", False),
             ("0x40000000", False)]
    for i, (w, good) in enumerate(words):
        cx = x + (i % 4) * 88
        cy = y + (i // 4) * 40
        b.append(rect(cx, cy, 92, 26, "#f8fafc", OK if good else BAD, rx=3))
        b.append(text(cx + 40, cy + 17, w, 8, INK, anchor="middle", mono=True))
        b.append(tick(cx + 84, cy + 13, 4.5) if good else cross(cx + 84, cy + 13, 4.5))


def p_obj02(b, x, y):
    b.extend(chip(x, y + 6, 120, 24, "record 1", "#e0e7ff", "#4f46e5"))
    b.extend(chip(x + 150, y + 6, 110, 24, "PNAME . 7", "#e0e7ff", "#4f46e5"))
    b.extend(chip(x + 290, y + 6, 60, 24, "(84)", "#e0e7ff", "#4f46e5"))
    b.append(arrow(x + 120, y + 18, x + 148, y + 18))
    b.append(arrow(x + 260, y + 18, x + 288, y + 18))
    b.append(text(x, y + 60, "APVAL . T", 9, MUTED, mono=True))
    b.append(text(x, y + 82, "record = name 1 | plist | len 1", 9, MUTED, mono=True))


def p_obj03(b, x, y):
    b.append(arrow(x, y + 40, x + 340, y + 40))
    b.append(text(x, y + 62, "-2^27", 9, MUTED, mono=True))
    b.append(text(x + 170, y + 62, "0", 9, MUTED, anchor="middle", mono=True))
    b.append(text(x + 340, y + 62, "2^27-1", 9, MUTED, anchor="end", mono=True))
    b.append(text(x + 170, y + 26, "28-bit payload", 9, MUTED, anchor="middle"))


def p_obj04(b, x, y):
    for i in range(12):
        cx = x + i * 29
        b.append(rect(cx, y + 14, 25, 25, "#fee2e2", "#dc2626", rx=3))
        b.append(text(cx + 12, y + 31, str(i + 4), 9, INK, anchor="middle", mono=True))
        b.append(cross(cx + 12, y + 54, 5))


def p_obj05(b, x, y):
    pairs = [("NIL,NIL", True), ("T,T", True), ("c207,c207", True),
             ("c207,c208", False), ("SYM,CONS", False), ("1,1", True), ("1,2", False)]
    for i, (p, same) in enumerate(pairs):
        cx = x + (i % 4) * 88
        cy = y + (i // 4) * 40
        b.append(rect(cx, cy, 92, 26, "#f8fafc", OK if same else BAD, rx=3))
        b.append(text(cx + 40, cy + 17, p, 8, INK, anchor="middle", mono=True))
        b.append(tick(cx + 84, cy + 13, 4.5) if same else cross(cx + 84, cy + 13, 4.5))


def p_name(b, x, y):
    for i, ch in enumerate("DIFFERENCE"):
        b.append(rect(x + i * 34, y + 20, 32, 26, "#d1fae5", "#047857", rx=2))
        b.append(text(x + i * 34 + 16, y + 37, ch, 11, INK, anchor="middle", mono=True))
    b.append(text(x, y + 66, "0x45434E45524546464944", 9, MUTED, mono=True))
    b.append(text(x, y + 86, "10 chars, 79 bits", 9, MUTED))


def p_region(b, x, y):
    for i, label in enumerate(("syms 1", "names 1", "ucode 0")):
        b.extend(chip(x + i * 120, y + 6, 100, 40, label, "#f1f5f9", "#94a3b8"))
    b.append(text(x, y + 66, "0x0000022000001001 / 0x54 / 0x0", 9, MUTED, mono=True))


def p_boot(b, x, y):
    stats = [("symbols", "26"), ("name chars", "119"), ("cells", "207"), ("HP", "207")]
    for i, (k, v) in enumerate(stats):
        cx = x + i * 88
        b.append(rect(cx, y + 10, 82, 46, "#eef2f7", "#94a3b8", rx=4))
        b.append(text(cx + 41, y + 30, v, 14, INK, anchor="middle", weight="bold", mono=True))
        b.append(text(cx + 41, y + 46, k, 8, MUTED, anchor="middle"))
    b.append(text(x, y + 80, "two builds compare equal", 9, MUTED))


def p_golden(b, x, y):
    b.append(rect(x, y + 8, 160, 74, "#f8fafc", "#94a3b8", rx=4))
    for i in range(4):
        b.append(rect(x + 10, y + 18 + i * 16, 140, 11, "#e2e8f0", "none", rx=2))
    b.append(text(x + 80, y + 100, "frozen table", 9, MUTED, anchor="middle"))
    b.append(text(x + 176, y + 30, "26 records", 9, MUTED, mono=True))
    b.append(text(x + 176, y + 48, "26 names", 9, MUTED, mono=True))
    b.append(text(x + 176, y + 66, "207 cells", 9, MUTED, mono=True))


DRAW = {
    "HEAP-05": p_heap05, "HEAP-01": p_heap01, "HEAP-02": p_heap02,
    "HEAP-03": p_heap03, "HEAP-04": p_heap04,
    "CONS-01": p_cons01, "CONS-02": p_cons02, "CONS-03": p_cons03,
    "CONS-X": p_consx, "CONS-Y": p_consy,
    "STK-01": p_stk01, "STK-02": p_stk02,
    "OBJ-01": p_obj01, "OBJ-02": p_obj02, "OBJ-03": p_obj03,
    "OBJ-04": p_obj04, "OBJ-05": p_obj05,
    "NAME": p_name, "REGION": p_region, "BOOT": p_boot, "GOLDEN": p_golden,
}


def render():
    groups = inv.grouped()
    cols, pw, ph, gap = 3, 400, 196, 12
    rows = (len(groups) + cols - 1) // cols
    W = 30 + cols * (pw + 15)
    H = 84 + rows * (ph + gap) + 10

    body = ["<defs><marker id='arrow' viewBox='0 0 10 10' refX='9' refY='5' "
            "markerWidth='6.5' markerHeight='6.5' orient='auto'>"
            "<path d='M 0 0 L 10 5 L 0 10 z' fill='#1f2933'/></marker></defs>",
            rect(0, 0, W, H, "#ffffff", "none", rx=0),
            text(30, 38, "What each M1 test does", 20, INK, weight="bold"),
            text(30, 60, f"{len(groups)} fixtures, one panel each; titles and claims "
                         "are read from the test docstrings", 12, MUTED)]

    for i, (fx, tests) in enumerate(groups.items()):
        x = 30 + (i % cols) * (pw + 15)
        y = 84 + (i // cols) * (ph + gap)
        t = inv.pick(tests)
        body.append(rect(x, y, pw, ph, "#ffffff", BORDER))
        body.append(text(x + 14, y + 24, f"{fx} - {t['title']}", 11.5, INK, weight="bold"))
        body.append(rect(x + 14, y + 32, pw - 28, 1, "#e2e8f0", "none", rx=0))
        draw = DRAW.get(fx)
        if draw:
            draw(body, x + 14, y + 44)
        else:
            body.append(rect(x + 14, y + 50, pw - 28, 60, "#f8fafc", BAD, dash="4 4"))
            body.append(text(x + pw / 2, y + 85, "no picture for this fixture",
                             11, BAD, anchor="middle"))
        n = len(tests)
        body.append(text(x + 14, y + ph - 30, f"{n} test{'' if n == 1 else 's'}",
                         9, MUTED))
        body.append(text(x + 14, y + ph - 14, "\u2713 " + t["claims"], 9.5, OK))

    return ("<?xml version='1.0' encoding='UTF-8'?>\n"
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' "
            f"viewBox='0 0 {W} {H}'>" + "".join(body) + "</svg>\n")


def main():
    path = os.path.join(OUT, "m1-test-storyboard.svg")
    with open(path, "w") as f:
        f.write(render())
    print(path)


if __name__ == "__main__":
    main()
