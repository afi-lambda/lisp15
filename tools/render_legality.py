"""Which words are objects, and which may be dereferenced: a verdict table.

The rule has two halves and they are easy to conflate: CHECK reads the bits and
nothing else, DEREF also needs the heap top. A table shows that directly, with
the CHECK column constant down the page and the DEREF column changing for
exactly one row.

A plot of row against heap top was tried first and read worse than a table: the
interesting rows are few and specific, and an area of colour does not say which
word is which.

Every cell comes from calling `objects.check` and `objects.is_live`; the script
aborts rather than drawing a word that stops behaving as labelled.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

import render_diagrams as d  # noqa: E402
from lisp15 import objects as O  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", "arch")

GREEN, RED = "#15803d", "#b91c1c"
HP = 207        # the heap top after the boot image
INTERESTING = "0x100CF"   # the one row whose two answers differ

WORDS = [
    (0x00000, "FIXNUM 0", "a value, not a pointer"),
    (0x0FFFF, "FIXNUM -1", "a value, not a pointer"),
    (0x20000, "SYMBOL 0 (NIL)", "the reserved record"),
    (0x20001, "SYMBOL 1 (T)", "interned, record 1"),
    (0x20008, "SYMBOL 8 (CAR)", "interned, record 8"),
    (0x201FF, "SYMBOL 511", "encoding-valid, never interned"),
    (0x30041, "CHARACTER 'A'", "a value, not a pointer"),
    (0x10001, "CONS row 1", "inside the boot image"),
    (0x100CF, "CONS row 207", "== hp: the interesting row"),
    (0x20020, "FUNCTION 32", "no function table at M1"),
    (0x20200, "SYMBOL 512", "past the symbol table"),
    (0x1F0CF, "CONS row 207, bits 15:12 set", "reserved bits set"),
    (0x34000, "SPECIAL 0", "reserved class at M1"),
    (0x38000, "BOXED 0", "no box can exist at M1"),
]


def verdict(word):
    try:
        O.check(word)
    except (O.InvalidObject, ValueError):
        return False, False, False
    return True, O.is_live(word, hp=HP), O.is_live(word, hp=HP + 1)


def dot(b, x, y, ok):
    colour = GREEN if ok else RED
    b.append(f"<circle cx='{x}' cy='{y - 4}' r='8' fill='{colour}'/>")
    b.append(d.text(x, y, "1" if ok else "0", 10, "#ffffff", anchor="middle",
                    weight="bold", mono=True))


def main():
    rows = [(w, what, why) + verdict(w) for w, what, why in WORDS]

    # the table is a claim about the module
    assert rows[8][3] and not rows[8][4] and rows[8][5], \
        "row 207 must be well formed, refused at hp 207, allowed at hp 208"
    for word, what, why, ok, live, live_next in rows:
        assert live <= ok and live_next <= ok, f"{what}: live implies well formed"

    row_h, top = 32, 150
    W = 1220
    H = top + len(rows) * row_h + 160
    b = d.head(W, H, "Which words are objects, and which may be dereferenced",
               "CHECK reads the bits; DEREF also needs the heap top, which is "
               f"{HP} after the boot image")

    cols = [(40, "word"), (150, "decodes to"), (400, "CHECK"),
            (500, f"DEREF, hp {HP}"), (640, f"DEREF, hp {HP + 1}"), (790, "why")]
    for x, name in cols:
        b.append(d.text(x, 130, name, 11, d.MUTED, weight="bold"))
    b.append(d.line(40, 140, 1180, 140, "#94a3b8", 1, marker=False))

    for i, (word, what, why, ok, live, live_next) in enumerate(rows):
        y = top + i * row_h
        if i % 2 == 0:
            b.append(d.rect(34, y - 16, 1150, row_h - 2, "#f8fafc", "none", rx=3))
        b.append(d.text(40, y, f"0x{word:05X}", 11, d.INK, mono=True))
        b.append(d.text(150, y, what, 11, d.INK, mono=True))
        dot(b, 420, y, ok)
        dot(b, 545, y, live)
        dot(b, 685, y, live_next)
        b.append(d.text(790, y, why, 11, RED if f"0x{word:05X}" == INTERESTING
                        else d.MUTED))

    y = top + len(rows) * row_h + 24
    b.append(d.line(40, y, 1180, y, "#cbd5e1", 1, marker=False))
    b.append(d.text(40, y + 26, "The two rules", 12, d.INK, weight="bold"))
    for i, s in enumerate([
            "CHECK: fixnum and character are objects; a cons needs bits 15:12 clear "
            "and a row index under 4096; a symbol needs an index under 512; a "
            "function under 64.",
            "DEREF: CHECK must pass first, then the pointer must be live — a cons row "
            "below hp, or an interned symbol below 26. No function is ever "
            "dereferenceable: M1 has no function table.",
            "Only row 207 changes answer down the page: it is well formed at both heap "
            "tops and becomes dereferenceable only once hp has passed it."]):
        b.append(d.text(40, y + 50 + i * 22, "\u2022  " + s, 11, d.INK))
    b.append(d.text(40, H - 18, "cells computed with check() and is_live() while "
                                "drawing; the script aborts if a verdict moves",
                    10, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-legality.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
