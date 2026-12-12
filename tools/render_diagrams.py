"""Emit the two static M1 figures: architecture and data formats."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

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
             "command port and the seven memory regions, as implemented and as mapped")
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
    # the middle column is text, not boxes: the three clocks are a rule, not a
    # wiring diagram, and drawing state rectangles here added nothing.
    b.append(text(320, 118, "one command, three clocks", 14, INK, weight="bold"))
    for i, s in enumerate([
            "IDLE    latch cmd, a, b, din",
            "EXEC    strobes from the guards,",
            "        err_code latched",
            "DONE    capture q, obj, hp, sp",
            "        raise done"]):
        b.append(text(320, 148 + i * 20, s, 11, INK, mono=True))
    b.append(text(320, 268, "q changes on the third edge, not the second:",
                  11, MUTED))
    b.append(text(320, 286, "the regions have one clock of read latency.",
                  11, MUTED))
    # regions
    top = 90
    for i, (name, shape, blocks) in enumerate(REGIONS):
        y = top + i * 94
        b.append(rect(690, y, 480, 84, REG_FILL, REG_STROKE))
        b.append(text(710, y + 26, name, 13, INK, weight="bold", mono=True))
        b.append(text(710, y + 50, shape, 11, MUTED, mono=True))
        b.append(text(1150, y + 50, blocks, 11, REG_STROKE, anchor="end", mono=True))
    # regions are reached by the port, not by a bus: one bracket, no wiring
    b.append(line(660, top + 42, 660, top + (len(REGIONS) - 1) * 94 + 42,
                  "#94a3b8", 1.2, marker=False))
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


def main():
    os.makedirs(OUT, exist_ok=True)
    files = {
        "m1-architecture.svg": figure1(),
        "m1-data-formats.svg": figure2(),
    }
    for name, body in files.items():
        path = os.path.join(OUT, name)
        with open(path, "w") as f:
            f.write(body)
        print(path, len(body))


if __name__ == "__main__":
    main()
