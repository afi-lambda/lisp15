"""Emit the three M1 architecture diagrams as SVG."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from lisp15 import boot  # noqa: E402

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import test_inventory as inv  # noqa: E402

OUT = os.path.join(os.path.dirname(__file__), "..", "docs", "arch")
INK = "#1f2933"
MUTED = "#616e7c"
BLUE = "#2563eb"
REG_FILL = "#fff7ed"
REG_STROKE = "#c2410c"
MONO = "font-family='DejaVu Sans Mono, Menlo, monospace'"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def rect(x, y, w, h, fill, stroke="none", rx=6, sw=1.2, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' "
            f"fill='{fill}' stroke='{stroke}' stroke-width='{sw}'{d}/>")


def text(x, y, s, size=12, fill=INK, anchor="start", weight="normal", mono=False):
    m = MONO if mono else "font-family='DejaVu Sans, Helvetica, sans-serif'"
    return (f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' "
            f"text-anchor='{anchor}' font-weight='{weight}' {m}>{esc(s)}</text>")


def line(x1, y1, x2, y2, stroke=INK, sw=1.4, dash=None, marker=True):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    m = " marker-end='url(#arrow)'" if marker else ""
    return (f"<line x1='{x1}' y1='{y1}' x2='{x2}' y2='{y2}' stroke='{stroke}' "
            f"stroke-width='{sw}'{d}{m}/>")


def head(w, h, title, sub):
    return [
        rect(0, 0, w, h, "#ffffff", "none", rx=0),
        text(30, 38, title, 20, INK, weight="bold"),
        text(30, 60, sub, 12, MUTED),
    ]


DEFS = ("<defs><marker id='arrow' viewBox='0 0 10 10' refX='9' refY='5' "
        "markerWidth='7' markerHeight='7' orient='auto'>"
        f"<path d='M 0 0 L 10 5 L 0 10 z' fill='{INK}'/></marker></defs>")


def svg(w, h, body):
    return ("<?xml version='1.0' encoding='UTF-8'?>\n"
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{w}' height='{h}' "
            f"viewBox='0 0 {w} {h}'>" + DEFS + "".join(body) + "</svg>\n")


# ---------------------------------------------------------------- figure 1

REGIONS = [
    ("heap", "4096 rows × 36 b", "8 × DP16KD (measured)"),
    ("stack", "512 frames × 90 b", "3 × DP16KD (measured)"),
    ("syms", "512 records × 36 b", "1 × DP16KD (measured)"),
    ("names", "512 entries × 144 b", "2 × DP16KD (trimmed)"),
    ("ucode", "256 words × 36 b", "LUTRAM"),
    ("rbuf", "256 chars × 8 b", "reader buffer"),
    ("pbuf", "256 chars × 8 b", "printer buffer"),
]


def figure1():
    b = head(1200, 800, "LISP 1.5 on ECP5 — M1 architecture",
             "command port, controller and the seven memory regions as implemented")
    # host
    b.append(rect(30, 90, 240, 330, "#eef2f7", "#94a3b8"))
    b.append(text(50, 118, "HOST / testbench", 14, INK, weight="bold"))
    ports_in = ["start", "cmd[3:0]", "a[17:0]", "b[17:0]", "din[89:0]"]
    ports_out = ["q[143:0]", "obj[17:0]", "err[2:0]", "hp[12:0]", "sp[9:0]", "done"]
    y = 146
    for p in ports_in:
        b.append(text(50, y, p, 12, INK, mono=True))
        y += 20
    b.append(line(50, y + 2, 250, y + 2, "#cbd5e1", 1, marker=False))
    y += 22
    for p in ports_out:
        b.append(text(50, y, p, 12, BLUE, mono=True))
        y += 20
    # controller
    b.append(rect(320, 90, 280, 150, "#e8f0fe", "#3b82f6"))
    b.append(text(340, 118, "M1 controller", 14, INK, weight="bold"))
    for i, name in enumerate(["IDLE", "EXEC", "DONE"]):
        b.append(rect(340 + i * 95, 140, 80, 34, "#ffffff", "#3b82f6"))
        b.append(text(380 + i * 95, 162, name, 11, INK, anchor="middle", mono=True))
        if i < 2:
            b.append(line(420 + i * 95, 157, 435 + i * 95, 157))
    b.append(text(340, 218, "one command per start pulse", 11, MUTED))
    b.append(text(340, 234, "CAPTURE loads q, obj, err, hp, sp", 11, MUTED))
    # results
    b.append(rect(320, 270, 280, 150, "#f3f6fb", "#94a3b8"))
    b.append(text(340, 298, "Result registers", 14, INK, weight="bold"))
    for i, p in enumerate(["q <- region r_data", "obj ← allocated row", "err ← 0..4",
                           "hp, sp ← pointers", "done ← 1 cycle"]):
        b.append(text(340, 320 + i * 20, p, 11, INK, mono=True))
    # links
    b.append(line(270, 180, 320, 180))
    b.append(text(295, 172, "cmd", 10, MUTED, anchor="middle"))
    b.append(line(320, 350, 270, 350))
    b.append(text(295, 342, "result", 10, MUTED, anchor="middle"))
    b.append(line(460, 240, 460, 270))
    # regions
    top = 90
    for i, (name, shape, blocks) in enumerate(REGIONS):
        y = top + i * 94
        b.append(rect(690, y, 480, 84, REG_FILL, REG_STROKE))
        b.append(text(710, y + 26, name, 13, INK, weight="bold", mono=True))
        b.append(text(710, y + 50, shape, 11, MUTED, mono=True))
        b.append(text(1150, y + 50, blocks, 11, REG_STROKE, anchor="end", mono=True))
    # bus
    b.append(line(600, 165, 660, 165, marker=False))
    b.append(line(660, 90 + 42, 660, 90 + 6 * 94 + 42, marker=False))
    b.append(line(660, 165, 660, 165, marker=False))
    for i in range(len(REGIONS)):
        y = top + i * 94 + 42
        b.append(line(660, y, 690, y))
    b.append(text(30, 780,
                  "Declared shapes. Yosys packs the read-only regions by content; "
                  "measured mapped counts are shown in orange.",
                  11, MUTED))
    return svg(1200, 800, b)


# ---------------------------------------------------------------- figure 2

def bits_bar(x, y, w, fields, total):
    """fields: list of (label, nbits, fill, dark_text_bool)"""
    out = []
    px = x
    for f in fields:
        label, n, fill = f[0], f[1], f[2]
        inside = f[3] if len(f) > 3 else False
        fw = w * n / total
        out.append(rect(px, y, fw, 34, fill, "#475569", rx=2))
        if inside and label:
            out.append(text(px + fw / 2, y + 22, label, 10, INK, anchor="middle"))
        px += fw
    out.append(rect(x, y, w, 34, "none", "#475569", rx=2, sw=1.2))
    return out


def figure2():
    b = head(1200, 780, "M1 data formats",
             "object word, heap cell, symbol record, name entry and stack frame")
    left, right = 270, 1120
    w = right - left

    def row(y, title, sub, fields, total, note, ticks=()):
        b.append(text(30, y + 20, title, 13, INK, weight="bold"))
        b.append(text(30, y + 38, sub, 11, MUTED))
        b.extend(bits_bar(left, y, w, fields, total))
        for frac, lbl in ticks:
            b.append(text(left + w * frac, y + 52, lbl, 10, MUTED,
                          anchor="middle" if 0 < frac < 1 else ("start" if frac == 0 else "end")))
        b.append(text(left, y + 74, note, 11, MUTED))

    row(90, "object word", "18 bits",
        [("tag", 2, "#dbeafe", False), ("payload 16", 16, "#e0f2fe", True)],
        18, "tag 17:16 · 00 FIXNUM · 01 CONS, 12-bit row index · 10 SYMBOL / FUNCTION · "
           "11 CHARACTER / SPECIAL / BOXED / reserved",
        ((0, "17"), (1, "0")))

    row(240, "cons row", "36 bits, two banks, one address",
        [("car 18", 18, "#fde68a", True), ("cdr 18", 18, "#fcd34d", True)],
        36, "CAR in 17:0, CDR in 35:18 · one read returns both, each bank written alone",
        ((0, "35"), (0.5, "17"), (1, "0")))

    row(390, "symbol record", "36 bits, 27 used",
        [("idx", 9, "#c7d2fe", False), ("plist 18", 18, "#e0e7ff", True),
         ("zero", 9, "#f1f5f9", False)],
        36, "8:0 symbol index · 26:9 plist cons · no length field, the name entry owns it", ())

    names = [("c0", 8, "#d1fae5"), ("c1", 8, "#a7f3d0")]
    names += [("", 8, "#d1fae5") for _ in range(7)]
    names += [("c9", 8, "#a7f3d0"), ("", 8, "#d1fae5")]
    names += [("", 8, "#f1f5f9") for _ in range(5)]
    names += [("len", 5, "#c7d2fe"), ("", 11, "#f1f5f9")]
    row(540, "name entry", "144 bits, 16 characters", names, 144,
        "ASCII, character i at 8i+7:8i · length in 132:128 · DIFFERENCE is 10 characters",
        ((0, "byte 0"), (9.5 / 16, "byte 9"), (1, "byte 15")))

    row(655, "stack frame", "90 bits",
        [("w1 exp", 18, "#fee2e2", True), ("w2 env", 18, "#fecaca", True),
         ("w3 args", 18, "#fca5a5", True), ("w4 tmp", 18, "#fecaca", True),
         ("w5 kind", 18, "#fee2e2", True)],
        90, "KIND uses 3:0 · EVAL/EVCON/APPLY/PROG = 0b0011, EVLIS = 0b1101")

    b.append(text(30, 762, "Fixnums are 16-bit two's complement: -32768 to 32767. "
                           "Overflow promotes to a boxed 32-bit integer at M8.",
                  11, MUTED))
    return svg(1200, 780, b)


# ---------------------------------------------------------------- figure 3

def figure3():
    img = boot.build_boot()
    b = head(1200, 900, "M1 boot image",
             "26 symbols, 207 heap rows, HP = 207, first CONS returns row 207")

    x0, x1 = 60, 1090
    scale = (x1 - x0) / 4096
    b.append(text(30, 100, "heap", 13, INK, weight="bold"))
    used_w = 207 * scale
    b.append(rect(x0, 108, x1 - x0, 48, "#f1f5f9", "#94a3b8", rx=4))
    b.append(rect(x0, 108, used_w, 48, "#fed7aa", REG_STROKE, rx=4))
    b.append(text(x0 + used_w + 120, 138, "free — 3 889 cells", 11, MUTED))
    b.append(line(x0 + used_w / 2, 108, x0 + used_w / 2, 84, INK, 1))
    b.append(text(x0 + used_w / 2 + 8, 80, "boot image: 207 cells", 11, INK))
    b.append(text(x0, 176, "0", 10, MUTED))
    b.append(text(x0 + used_w + 4, 176, "207 = HP", 11, REG_STROKE, weight="bold"))
    b.append(text(x1, 176, "4095", 10, MUTED, anchor="end"))
    b.append(line(x0 + used_w, 108, x0 + used_w, 156, REG_STROKE, 1, marker=False))

    # table
    rows = []
    hp = 0
    for i, (name, props) in enumerate(boot.SYMBOLS):
        n = len(name)
        cells = n + 2 + (2 if props else 0)
        kind = ""
        if props:
            kind = {boot.APVAL_IND: "APVAL", boot.SUBR_IND: "SUBR",
                    boot.FSUBR_IND: "FSUBR"}[props[0][0]]
        rows.append((i, name, n, cells, hp, kind))
        hp += cells
    assert hp == 207, hp

    ty = 236
    b.append(text(60, ty, "idx", 11, MUTED, weight="bold"))
    b.append(text(110, ty, "symbol", 11, MUTED, weight="bold"))
    b.append(text(280, ty, "chars", 11, MUTED, weight="bold", anchor="end"))
    b.append(text(350, ty, "cells", 11, MUTED, weight="bold", anchor="end"))
    b.append(text(420, ty, "range", 11, MUTED, weight="bold"))
    b.append(text(540, ty, "property", 11, MUTED, weight="bold"))
    b.append(line(60, ty + 8, 1140, ty + 8, "#cbd5e1", 1, marker=False))

    y = ty + 30
    for i, name, n, cells, base, kind in rows:
        if i % 2 == 0:
            b.append(rect(52, y - 15, 1088, 20, "#f8fafc", "none", rx=3))
        b.append(text(60, y, str(i), 11, INK, mono=True))
        b.append(text(110, y, name, 11, INK, mono=True))
        b.append(text(280, y, str(n), 11, MUTED, anchor="end", mono=True))
        b.append(text(350, y, str(cells), 11, MUTED, anchor="end", mono=True))
        b.append(text(420, y, f"{base}–{base + cells - 1}", 11, MUTED, mono=True))
        b.append(text(540, y, kind, 11, REG_STROKE if kind else MUTED, mono=True))
        y += 22

    b.append(line(60, y + 6, 1140, y + 6, "#cbd5e1", 1, marker=False))
    b.append(text(60, y + 28, "each symbol: one cell per name character, then a two-cell "
                              "PNAME pair, then a two-cell property pair when present",
                  11, MUTED))
    b.append(text(60, y + 48, "NIL is symbol 0 and T is symbol 1; a symbol object is "
                              "0x20000|index", 11, MUTED))
    return svg(1200, 900, b)



# ---------------------------------------------------------------- figure 4

def wrap(s, width):
    words, lines, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = (cur + " " + w).strip()
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def figure4():
    groups = inv.grouped()
    counts = inv.counts()
    total = sum(counts.values())
    row_h = 34
    H = 250 + len(groups) * row_h + 90
    b = head(1400, H, "M1 test map",
             f"{total} tests in {len(counts)} files; each row is one fixture and the "
             "tests that carry it")

    cards = [
        ("1", "HEAP-05 first", "pytest -q tests/test_m1.py::test_heap_05_first", "1 passed"),
        ("2", "full suite", "pytest -q", f"{total} passed"),
        ("3", "independent gate", "sh tools/gate_sim.sh  (Verilator)", "GATE SIM OK"),
    ]
    for i, (n, title, cmd, result) in enumerate(cards):
        x = 40 + i * 450
        b.append(rect(x, 84, 410, 92, "#eef2f7", "#94a3b8"))
        b.append(text(x + 16, 112, n + "  " + title, 13, INK, weight="bold"))
        b.append(text(x + 16, 136, cmd, 10, MUTED, mono=True))
        b.append(text(x + 16, 160, result, 11, BLUE, weight="bold"))
        if i < 2:
            b.append(line(x + 412, 130, x + 446, 130))

    cols = [(40, "fixture"), (160, "RTL tests (test_m1.py)"),
            (640, "model tests (objects, boot, golden)"), (1010, "what it asserts")]
    ty = 214
    for x, name in cols:
        b.append(text(x, ty, name, 11, MUTED, weight="bold"))
    b.append(line(40, ty + 8, 1360, ty + 8, "#94a3b8", 1, marker=False))

    y = ty + 30
    for i, (fx, tests) in enumerate(groups.items()):
        if i % 2 == 0:
            b.append(rect(34, y - 16, 1332, row_h - 2, "#f8fafc", "none", rx=3))
        t = inv.pick(tests)
        rtl = inv.names(tests, rtl=True) or "-"
        model = inv.names(tests, rtl=False) or "-"
        b.append(text(40, y, fx, 10, REG_STROKE, weight="bold", mono=True))
        b.append(text(160, y, rtl, 9, INK, mono=True))
        for line_i, chunk in enumerate(wrap(model, 38)[:2]):
            b.append(text(640, y + line_i * 12, chunk, 9, MUTED, mono=True))
        for line_i, chunk in enumerate(wrap(t["claims"], 62)[:2]):
            b.append(text(1010, y + line_i * 12, chunk, 9, MUTED))
        y += row_h

    b.append(line(40, y + 2, 1360, y + 2, "#94a3b8", 1, marker=False))
    parts = " · ".join(f"{k.replace('test_', '').replace('.py', '')} {v}"
                       for k, v in sorted(counts.items()))
    b.append(text(40, y + 24, parts + f" = {total} tests", 11, INK))
    b.append(text(40, y + 44, "titles and claims come from the test docstrings, so this "
                              "table follows tests/ rather than a copy of it", 11, MUTED))
    return svg(1400, H, b)


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "m1-architecture.svg": figure1(),
        "m1-data-formats.svg": figure2(),
        "m1-boot-image.svg": figure3(),
        "m1-tests.svg": figure4(),
    }
    for name, body in files.items():
        path = os.path.join(OUT, name)
        with open(path, "w") as f:
            f.write(body)
        print(path, len(body))


if __name__ == "__main__":
    main()
