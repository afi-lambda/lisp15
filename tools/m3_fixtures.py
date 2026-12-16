"""Validate the M3 fixture table against the approved layout and boot image.

    .venv/bin/python tools/m3_fixtures.py --check
    .venv/bin/python tools/m3_fixtures.py --write

The table is the record of the M3SIM fixtures; the RTL never generates its own
expected words.  This validator checks the transcribed literals against the
object encoders, the decoded boot image and the approved M3 layout rules.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from lisp15 import boot, objects as O       # noqa: E402

FIXTURES = os.path.join(HERE, "..", "docs", "m3", "m3-fixtures.json")
TABLE = os.path.join(HERE, "..", "docs", "m3", "M3-FIXTURES.md")

IDS = ["M3SIM-01", "M3SIM-02", "M3SIM-03", "M3SIM-04", "M3SIM-05",
       "M3SIM-06", "M3SIM-07", "M3SIM-08", "M3SIM-09", "M3SIM-10",
       "M3SIM-11"]


def load(path=FIXTURES):
    with open(path) as f:
        return json.load(f)


def val(s):
    if isinstance(s, int):
        return s
    return int(s, 0)


def check(table):
    assert [f["id"] for f in table["fixtures"]] == IDS
    by = {f["id"]: f for f in table["fixtures"]}

    # command and error codes are the machine's contract
    assert table["commands"] == {"INTERN": 18, "PROPERTY_GET": 19,
                                 "PROPERTY_PUT": 20, "APVAL_GET": 21,
                                 "APVAL_SET": 22}
    assert table["errors"] == {"OK": 0, "HEAP_FULL": 1, "INVALID": 4,
                               "NO_SUCH_COMMAND": 5, "SYMBOL_FULL": 6,
                               "READ_ONLY": 7}

    img = boot.build_boot()
    assert len(img.symbols) == 26 and img.hp == 207
    assert boot.image_checksum(img) == \
        "5b3fc49a0416121e7ac512373215f7d5e284c2a98050becaf80e56754f1d561b"

    # M3SIM-02: NIL and T rows of the accepted boot image
    c2 = {c["name"]: c for c in by["M3SIM-02"]["cases"]}
    assert val(c2["NIL"]["q"]) == O.symbol(0) == 0x20000
    assert val(c2["NUMBERP"]["q"]) == O.symbol(25) == 0x20019
    assert val(c2["CDR NIL"]["q"]) == O.cons(3) == 0x10003
    assert val(c2["ATOM NIL"]["q"]) == O.TRUE == 0x20001
    assert val(c2["NULL NIL"]["q"]) == O.TRUE == 0x20001
    assert O.cell_car(img.heap[3]) == O.symbol(boot.PNAME_IND)
    assert O.cell_cdr(img.heap[5]) == O.cons(6)
    assert O.cell_car(img.heap[6]) == O.NIL

    # M3SIM-03: first miss for A at hp 207, length 1
    c3 = by["M3SIM-03"]["cases"][0]
    assert c3["name"] == "A" and val(c3["q"]) == O.symbol(26)
    rows = [O.make_cell(O.integer(ord("A")), O.nil()),
            O.make_cell(O.symbol(boot.PNAME_IND), O.cons(209)),
            O.make_cell(O.cons(207), O.nil())]
    assert [val(x) for x in c3["row_values"]] == rows
    assert val(c3["record"]) == (26 | (O.cons(208) << 9))
    assert val(c3["name_entry"]) == boot.name_entry("A")
    c16 = [c for c in by["M3SIM-03"]["cases"] if c["name"] == "ABCDEFGHIJKLMNOP"][0]
    assert val(c16["name_entry"]) == boot.name_entry("ABCDEFGHIJKLMNOP")
    fill = by["M3SIM-03"]["full_fill"]
    assert val(fill["last_name_entry"]) == boot.name_entry("A485")
    assert val(fill["last_q"]) == O.symbol(511)
    assert fill["hp"] == 207 + fill["count"] * 6

    # M3SIM-05: boot property values read from the image's own rows
    c5 = {(c["a"], c["b"]): val(c["q"]) for c in by["M3SIM-05"]["cases"]}
    assert c5[("NIL", "PNAME")] == (1 << 18) | O.cons(0)          # row 4 car
    assert c5[("NIL", "APVAL")] == (1 << 18) | O.NIL              # row 6 car
    assert c5[("NIL", "CAR")] == O.NIL
    assert c5[("T", "PNAME")] == (1 << 18) | O.cons(7)            # row 11 car
    assert c5[("CAR", "PNAME")] == (1 << 18) | O.cons(52)         # row 56 car
    assert c5[("CAR", "SUBR")] == (1 << 18) | O.integer(0)        # row 58 car

    # M3SIM-06: APVAL_GET results
    c6 = {c["a"]: val(c["q"]) for c in by["M3SIM-06"]["cases"]}
    assert c6 == {"NIL": (1 << 18) | O.NIL, "T": (1 << 18) | O.TRUE,
                  "LAMBDA": O.NIL}

    # M3SIM-08: insert head (CAR . 7) on NIL, old head cons(3)
    ins = by["M3SIM-08"]["cases"][0]
    assert val(ins["q"]) == 7 and ins["hp"] == 209
    assert val(ins["writes"][0][2]) == O.make_cell(O.symbol(8), O.cons(208))
    assert val(ins["writes"][1][2]) == O.make_cell(O.integer(7), O.cons(3))
    assert val(ins["writes"][2][2]) == (0 | (O.cons(207) << 9))

    # M3SIM-09: replace CAR SUBR (row 58) preserving cdr NIL
    rep = by["M3SIM-09"]["cases"][0]
    assert val(rep["writes"][0][2]) == O.make_cell(O.integer(9), O.nil())
    assert val(rep["writes"][0][1]) == 58

    # M3SIM-10: APVAL_SET CAR inserts after CAR's plist head cons(55)
    s10 = by["M3SIM-10"]["cases"][0]
    assert val(s10["writes"][0][2]) == O.make_cell(O.symbol(boot.APVAL_IND),
                                                    O.cons(208))
    assert val(s10["writes"][1][2]) == O.make_cell(O.integer(3), O.cons(55))
    assert val(s10["writes"][2][2]) == (8 | (O.cons(207) << 9))

    # M3SIM-01: every malformed packet is err 4, q preserved and no writes
    c1 = by["M3SIM-01"]
    assert len(c1["cases"]) == 4 and all(c["expect_err"] == 4 for c in c1["cases"])
    assert c1["expect"] == {"q_preserved": True, "writes": 0}
    assert sorted(c1["cases"][0]) != [] and c1["cases"][0]["length"] == 0
    assert c1["cases"][1]["length"] == 17
    assert c1["cases"][2]["reserved"] == 1 and c1["cases"][3]["slot3"] == 88

    # M3SIM-03 boundaries: one short (1), exact fit (0 to 4096), hit at full,
    # both full (symbol-full 6 wins)
    b3 = by["M3SIM-03"]["boundaries"]
    assert b3[0]["expect_err"] == 1 and b3[0]["hp"] == 4094
    assert b3[1]["expect_err"] == 0 and b3[1]["hp_after"] == 4096
    assert b3[2]["expect_err"] == 0 and b3[2]["name"] == "NIL"
    assert b3[3]["expect_err"] == 6 and b3[3]["s"] == 512 and b3[3]["hp"] == 4094
    assert b3[4]["expect_err"] == 6 and b3[4]["s"] == 512
    assert "hp" not in b3[4]

    # M3SIM-04: before publication refused, after publication record/plist
    assert by["M3SIM-04"]["cases"][0]["expect_err"] == 4
    assert by["M3SIM-04"]["cases"][1]["q"] == "0x201a01a"
    assert by["M3SIM-04"]["cases"][2]["q"] == "0x100d0"

    # M3SIM-05 refusals: cons subject, cons indicator, dead indicator, dead
    # subject, FUNCTION subject
    assert by["M3SIM-05"]["refusals"] == ["cons subject", "cons indicator",
                                          "dead indicator", "dead subject",
                                          "FUNCTION subject"]

    # M3SIM-06 ignores b, M3SIM-07 guards are read-only 7 with malformed 4 first
    assert by["M3SIM-06"]["ignores_b"] is True
    guards = by["M3SIM-07"]["cases"]
    assert all(c["expect_err"] == 7 for c in guards)
    assert by["M3SIM-07"]["priority"].startswith("malformed err 4 before read-only err 7")
    for g in guards:
        if g["cmd"] == "APVAL_SET":
            assert g["a"] in ("NIL", "T")
        elif g["b"] == "APVAL":
            assert g["a"] in ("NIL", "T")
        else:
            assert g["b"] == "PNAME"

    # M3SIM-08 boundaries and M3SIM-09 full-heap replacement
    b8 = by["M3SIM-08"]["cases"]
    assert b8[1]["expect_err"] == 1 and b8[1]["hp"] == 4095
    assert b8[2]["expect_err"] == 0 and b8[2]["hp"] == 4094
    assert b8[2]["hp_after"] == 4096
    b9 = by["M3SIM-09"]["cases"]
    assert b9[0]["writes"][0][1] == 58 and b9[1]["writes"][0][1] == 208
    assert b9[2]["hp"] == 4096 and b9[2]["expect_err"] == 0

    # M3SIM-10: replacement write and the five coexistence results
    c10 = by["M3SIM-10"]["cases"]
    assert val(c10[1]["writes"][0][2]) == O.make_cell(O.nil(), O.cons(55))
    assert c10[2]["coexist"] == ["EXPR", "FEXPR", "SUBR", "FSUBR", "APVAL"]
    assert c10[2]["hp"] == 218 and len(c10[2]["q_values"]) == 5
    assert c10[2]["q_values"][0] == "0x500CF" and c10[2]["q_values"][4] == "0x40005"

    # M3SIM-11: publication trace writes and pre/done state
    c11 = by["M3SIM-11"]["cases"]
    assert [list(w) for w in c11[0]["writes"]] == [
        ["heap", 207, "0x800000041"], ["heap", 208, "0x403460002"],
        ["heap", 209, "0x8000100cf"],
        ["names", 26, "0x100000000000000000000000000000041"],
        ["syms", 26, "0x201a01a"]]
    assert c11[0]["pre_done"] == {"hp": 207, "s": 26}
    assert c11[0]["done_cycle"] == {"hp": 210, "s": 27, "q": "0x2001A"}
    assert c11[1]["done_seen"] == [1] and c11[1]["q_after"] == ["0x20000", "0x20019"]
    # error priority: read-only is 7, malformed 4, capacity 6 before 1
    assert table["errors"]["READ_ONLY"] == 7
    assert table["errors"]["INVALID"] == 4
    assert table["errors"]["SYMBOL_FULL"] == 6
    assert table["errors"]["HEAP_FULL"] == 1
    return True


def render(table):
    lines = ["# M3 fixtures — symbols and properties", "",
             "Status: implemented in simulation. Machine-readable twin:",
             "`docs/m3/m3-fixtures.json`; validator `tools/m3_fixtures.py --check`.",
             "This is a representative table: `--check` validates **selected**",
             "transcribed literals and boundary/refusal fields against the M0-R2 layout and the",
             "decoded boot image, and checks this Markdown matches the JSON. The",
             "behavioral tests carry their own transcribed literals and do not execute",
             "this JSON.", "",
             "| fixture | title | representative expectations |", "|---|---|---|"]
    for f in table["fixtures"]:
        first = f["cases"][0] if f.get("cases") else {}
        rep = ", ".join(f"{k}={v}" for k, v in first.items())
        lines.append(f"| {f['id']} | {f['title']} | {rep} |")
    lines.append("")
    for f in table["fixtures"]:
        lines += [f"## {f['id']} — {f['title']}", ""]
        for key, value in f.items():
            if key in ("id", "title"):
                continue
            lines.append(f"- `{key}`: `{json.dumps(value)}`")
        lines.append("")
    return "\n".join(lines)


def main(argv):
    table = load()
    assert check(table)
    if "--write" in argv:
        with open(TABLE, "w") as f:
            f.write(render(table) + "\n")
        print("wrote", TABLE)
    else:
        assert os.path.exists(TABLE), "run tools/m3_fixtures.py --write"
        assert open(TABLE).read().strip() == render(table).strip(), \
            "docs/m3/M3-FIXTURES.md does not match the JSON table; run --write"
    print("m3 fixtures ok:", len(table["fixtures"]), "fixtures")


if __name__ == "__main__":
    main(sys.argv[1:])
