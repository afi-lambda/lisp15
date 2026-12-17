"""M3 panel: symbols and properties, drawn from the M3 fixture table.

The validator and fixture check run before drawing. Key numbers (q, hp, S, record, rows,
guard errors, present/miss values, synthesis counts) are read from
docs/m3/m3-fixtures.json or m3-spec.json; the remaining row labels and explanatory
annotations are handwritten and checked by tests/test_figures.py::FIG-18.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import render_diagrams as d          # noqa: E402
import m3_fixtures as F              # noqa: E402
import m3_spec as S                  # noqa: E402

OUT = os.environ.get("LISP15_FIGURE_OUT") or os.path.join(HERE, "..", "docs", "arch")
W, H = 1180, 760
INK = d.INK
BLUE = "#2563eb"
GREEN = "#15803d"
RED = "#b91c1c"
FILL = "#fff7ed"
STROKE = "#c2410c"


def box(x, y, w, h, title, sub):
    return [d.rect(x, y, w, h, FILL, STROKE),
            d.text(x + 10, y + 20, title, 12, INK, weight="bold", mono=True),
            d.text(x + 10, y + 38, sub, 11, d.MUTED, mono=True)]


def main():
    table = F.load()
    assert F.check(table)
    spec = S.load()
    assert S.check_derived(spec)
    by = {f["id"]: f for f in table["fixtures"]}
    intern = by["M3SIM-03"]["cases"][0]
    ins = by["M3SIM-08"]["cases"][0]
    rep = by["M3SIM-09"]["cases"][1]
    spec_by = {c["id"]: c for c in spec["claims"]}
    errors = table["errors"]
    look = {(c["a"], c["b"]): c["q"] for c in by["M3SIM-05"]["cases"]}
    present_nil = look[("NIL", "APVAL")]
    miss_nil = look[("NIL", "CAR")]

    body = d.head(W, H, "M3 — symbols and properties",
                  f"status: {spec['status']}; board 22/22 (docs/m3/M3-HARDWARE.md)")
    body.append(d.text(30, 92, 'INTERN "A": q = %s, hp %d, S %d; record %s; plist %s'
                       % (intern["q"], intern["hp"], intern["s"],
                          intern["record"], "0x100d0"), 13, INK, mono=True))
    body += box(30, 115, 250, 70, "record 26 = %s" % intern["record"],
                "name index 26 in 8:0; plist 0x100d0 in 26:9")
    body += box(330, 115, 250, 70, "PNAME pair rows 208..209",
                "indicator PNAME(2) -> value -> name list row 207")
    body += box(630, 115, 520, 70, "name entry 26: bytes 41, length 1",
                "PNAME value = (65 . NIL): fixnum 65 in row 207")
    body.append(d.line(280, 150, 330, 150, BLUE))
    body.append(d.line(580, 150, 630, 150, BLUE))

    body.append(d.text(30, 235, "Alternating list (NIL after PROPERTY_PUT CAR=7): rows %s"
                       % ", ".join(str(w[1]) for w in ins["writes"] if w[0] == "heap"),
                       13, INK, mono=True))
    hrows = [w[1] for w in ins["writes"] if w[0] == "heap"]
    body += box(30, 255, 520, 80, "row %d: CAR(8) . cons(%d)" % (hrows[0], hrows[1]),
                "indicator row; cdr points to its value row %d" % hrows[1])
    body += box(600, 255, 550, 80, "row %d: 7 . cons(3)" % hrows[1],
                "value row; cdr chains the old head row 3")
    body.append(d.text(30, 375, "after insert: hp %d, record 0 = %s"
                       % (ins["hp"], "0x%09x" % int(ins["writes"][2][2], 0)),
                       12, GREEN, mono=True))
    body.append(d.text(30, 405, "replace NIL CAR=9: one heap write on row %d, hp unchanged %d"
                       % (rep["writes"][0][1], ins["hp"]), 12, GREEN, mono=True))

    body.append(d.text(30, 460, "Guards and priority", 14, INK, weight="bold"))
    body.append(d.text(30, 485, "APVAL_SET on NIL or T -> err %d" % errors["READ_ONLY"],
                       12, RED, mono=True))
    body.append(d.text(30, 505, "PROPERTY_PUT on any PNAME -> err %d" % errors["READ_ONLY"],
                       12, RED, mono=True))
    body.append(d.text(30, 525, "malformed operands -> err %d before err %d"
                       % (errors["INVALID"], errors["READ_ONLY"]), 12, RED, mono=True))
    body.append(d.text(30, 545, "INTERN miss at S=512 -> err %d before heap err %d"
                       % (errors["SYMBOL_FULL"], errors["HEAP_FULL"]), 12, RED, mono=True))
    body.append(d.text(30, 565, "PROPERTY_GET present NIL -> %s; miss -> %s"
                       % (present_nil, miss_nil), 12, INK, mono=True))

    body.append(d.text(30, 615, "M3-04: intern validates, scans, misses, publishes; "
                       "M3-05: walker/insert/replace", 11, d.MUTED))
    body.append(d.text(30, 635, "M3-06 synthesis: %d cells, %d LUT4, %d DP16KD, "
                       "%d TRELLIS_DPR16X4 (names/syms block RAM)"
                       % (spec_by["M3-06"]["value"]["cells"],
                          spec_by["M3-06"]["value"]["LUT4"],
                          spec_by["M3-06"]["value"]["DP16KD"],
                          spec_by["M3-06"]["value"]["TRELLIS_DPR16X4"]),
                       11, d.MUTED))
    body.append(d.text(30, 655, "Board 22/22 checks (docs/m3/M3-HARDWARE.md); Appendix B and listing citations (M3-09)",
                       11, d.MUTED))

    path = os.path.join(OUT, "m3-symbols.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print("wrote", path)


if __name__ == "__main__":
    main()
