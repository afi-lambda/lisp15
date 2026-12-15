"""Which words are objects, and which may be dereferenced: a verdict table.

This is the appendix to the word plane: the same sixteen witness words, one row
each, with a column per question. The plane shows the whole domain and cannot
be quoted; this table can be scanned.

The rows are not written here. They come from `tools/figures_model.py`, which
states the expected verdicts, checks them against `objects.check` and
`objects.is_live`, and asserts the claims the figure makes. A row that stops
behaving moves the script to a non-zero exit instead of redrawing the lie.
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

GREEN, RED = "#15803d", "#b91c1c"
HP = 207                                  # the heap top after the boot image
INTERESTING = 0x100CF                      # the one word whose answers differ


def kind_follows(word):
    """Whether the word's kind gives DEREF anything to read. Half of the answer, not all.

    is_live answers "is this pointer dead"; the command also has to be handed
    something it can follow. An immediate is live - it is a value, not a stale
    pointer - and DEREF refuses it, because a fixnum has nothing to read. This
    function is that tag test alone: the caller still adds ``CHECK`` passing and the
    pointer being live at the heap top. Naming it ``dereferenceable`` claimed the whole
    verdict, which it never computed.
    """
    O = F.O
    kind = (word >> O.TAG_SHIFT) & 0b11
    if kind == O.TAG_CONS:
        return True
    if kind == O.TAG_SYMBOL:
        return not ((word >> 15) & 1)
    return False


def row_of(word, what, ok, live):
    """The verdicts at both heap tops, plus the sentence the three imply."""
    # is_live is undefined for a word CHECK refuses - it raises - so the drawing shows
    # the verdict the table can quote: false. The mask is a drawing convention, and
    # claims() below checks the predicate itself rather than this value.
    next_live = F.O.is_live(word, HP + 1) if ok else False
    follows = ok and kind_follows(word)
    if not ok:
        shows = "not an encoding: refused on the bits alone"
    elif follows and live:
        shows = "well formed, live, and DEREF accepts it"
    elif follows and next_live:
        shows = "the boundary: well formed, and follows once hp passes it"
    elif follows:
        shows = "well formed and dead: DEREF refuses it"
    elif live:
        shows = "well formed and live, but an immediate: no pointer to follow"
    else:
        shows = "well formed, nothing to follow"
    return word, what, ok, live, next_live, shows, follows


def claims(rows, live=F.O.is_live):
    """The table's claims, checked against the predicate instead of against itself.

    The first version asserted ``live <= ok`` after computing both values as false
    whenever CHECK failed, which cannot fail: it checked the mask. This asks the
    predicate directly. Every well formed word has to be answered at both heap tops
    with the value the row states, and every malformed word has to be refused by
    raising - if it answers one of those, the table is wrong and this stops.
    """
    for word, what, ok, live_v, next_live, _shows, follows in rows:
        # the pointer-kind term, recomputed here from the tags rather than taken from the
        # row: a table that mislabels a symbol as a function has to fail this
        tag = F.O.tag(word)
        wants = ok and (tag == F.O.TAG_CONS
                        or (tag == F.O.TAG_SYMBOL and not (word >> 15) & 1))
        assert follows == wants, f"{what}: pointer kind"
        if ok:
            assert live(word, HP) == live_v, f"{what}: live at hp {HP}"
            assert live(word, HP + 1) == next_live, f"{what}: live at hp {HP + 1}"
            continue
        for top in (HP, HP + 1):
            try:
                answered = live(word, top)
            except F.O.InvalidObject:
                continue
            raise AssertionError(f"{what}: liveness answered {answered} at hp {top} for a "
                                 "word CHECK refuses, so the row's 0 is a mask and not a "
                                 "verdict")


def dot(b, x, y, ok):
    colour = GREEN if ok else RED
    b.append(f"<circle cx='{x}' cy='{y - 4}' r='8' fill='{colour}'/>")
    b.append(d.text(x, y, "1" if ok else "0", 10, "#ffffff", anchor="middle",
                    weight="bold", mono=True))


def main():
    rows = [row_of(w, what, ok, live) for w, what, ok, live in F.witnesses()]
    # rows: (word, what, ok, live, next_live, shows, follows)

    # the table is a claim about the module
    boundary = [r for r in rows if r[0] == INTERESTING]
    assert len(boundary) == 1, "the boundary word must be in the table"
    assert boundary[0][2] and not boundary[0][3] and boundary[0][4], boundary[0]
    assert any(r[2] and not r[3] and not r[4] and "FUNCTION" in r[1] for r in rows), \
        "a function must be shown well formed and never dereferenceable"
    claims(rows)

    row_h, top = 32, 150
    W = 1220
    H = top + len(rows) * row_h + 170
    b = d.head(W, H, "Which words are objects, and which may be dereferenced",
               "CHECK reads the bits; DEREF also needs the heap top, which is "
               f"{HP} after the boot image")

    cols = [(40, "word"), (150, "decodes to"), (470, "CHECK"),
            (560, f"DEREF, hp {HP}"), (690, f"DEREF, hp {HP + 1}"), (810, "so")]
    for x, name in cols:
        b.append(d.text(x, 130, name, 11, d.MUTED, weight="bold"))
    b.append(d.line(40, 140, 1180, 140, "#94a3b8", 1, marker=False))

    for i, (word, what, ok, live, next_live, shows, follows) in enumerate(rows):
        y = top + i * row_h
        if i % 2 == 0:
            b.append(d.rect(34, y - 16, 1150, row_h - 2, "#f8fafc", "none", rx=3))
        b.append(d.text(40, y, f"0x{word:05X}", 11, d.INK, mono=True))
        b.append(d.text(150, y, what, 11, d.INK, mono=True))
        # DEREF needs CHECK to pass and a pointer to follow, so the two DEREF columns
        # are dereferenceability at this heap top and at the next one - not liveness
        # DEREF needs CHECK to pass, a pointer to follow, and a row that exists at that
        # heap top - dropping the liveness term made row 207 and symbol 511 look readable
        dot(b, 490, y, ok)
        dot(b, 600, y, follows and live)
        dot(b, 730, y, follows and next_live)
        b.append(d.text(810, y, shows, 9,
                        RED if word == INTERESTING else d.MUTED))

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
            "Only 0x100CF changes answer down the page: well formed at both heap tops, "
            "dereferenceable only once hp has passed it."]):
        b.append(d.text(40, y + 50 + i * 22, "\u2022  " + s, 11, d.INK))
    b.append(d.text(40, H - 18, "words and verdicts at the boot heap top come from "
                                "tools/figures_model.py, which asserts them before "
                                "drawing; the second top and the pointer-kind term are "
                                "derived here and checked against the predicate in "
                                "claims(); the whole domain is the word plane",
                    10, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-legality.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
