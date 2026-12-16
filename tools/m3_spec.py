"""Validate the M3 spec claims against the machine, boot image and evidence.

    .venv/bin/python tools/m3_spec.py --check
"""

import ast
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from lisp15 import boot, objects as O       # noqa: E402
from lisp15 import m3                       # noqa: E402
from lisp15 import m1                       # noqa: E402

SPEC = os.path.join(HERE, "..", "docs", "m3", "m3-spec.json")
PROSE = os.path.join(HERE, "..", "docs", "m3", "M3-SPEC.md")
TESTS = os.path.join(HERE, "..", "tests", "test_m3.py")


def load(path=SPEC):
    with open(path) as f:
        return json.load(f)


def check_derived(spec):
    by = {c["id"]: c for c in spec["claims"]}
    v1 = by["M3-01"]["value"]
    assert len(m1.M2_COMMANDS) == v1["m2_commands"] == 18
    assert len(m3.M3_COMMANDS) == v1["m3_commands"] == 23
    assert m3.M3().cmd.shape().width == v1["cmd_width"] == 5
    for name, code in v1["codes"].items():
        assert dict(m3.M3_COMMANDS)[name] == code
    assert (m3.ERR_OK, m3.ERR_HEAP_FULL, m3.ERR_INVALID, m3.ERR_NO_SUCH_COMMAND,
            m3.ERR_SYMBOL_FULL, m3.ERR_READ_ONLY) == (0, 1, 4, 5, 6, 7)
    assert m3.ERR_SYMBOL_FULL == v1["errors"]["SYMBOL_FULL"]
    assert m3.ERR_READ_ONLY == v1["errors"]["READ_ONLY"]

    v2 = by["M3-02"]["value"]
    assert O.symbol(0) == v2["symbol_base"] == 0x20000
    assert O.cons(0) == v2["cons_base"] == 0x10000
    rec = boot.symbol_record(0x1A, O.cons(0x37))
    assert ((rec >> 9) & 0x3FFFF) == O.cons(0x37)
    assert (rec & 0x1FF) == 0x1A
    assert (rec >> 27) == 0
    entry = boot.name_entry("A")
    assert ((entry >> 128) & 0x1F) == 1 and (entry >> 133) == 0
    assert (entry & 0xFF) == ord("A") and ((entry >> 8) & ((1 << 120) - 1)) == 0
    assert O.cell_cdr(O.make_cell(0x41, 0x20000)) == 0x20000

    v3 = by["M3-03"]["value"]
    img = boot.build_boot()
    assert len(img.symbols) == v3["symbols"] == 26
    assert img.hp == len(img.heap) == v3["rows"] == 207
    assert boot.image_checksum(img) == v3["checksum"]
    assert O.cons(3) == v3["cdr_nil"] == 0x10003
    assert O.cons(207) == v3["first_cons"] == 0x100CF
    dut = m3.M3()
    assert dut.s_count.init == 26 and dut.hp.init == 207
    return True


def check_kinds(spec):
    with open(TESTS) as f:
        tree = ast.parse(f.read())
    fixture_ids = set()
    for node in tree.body:
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
            doc = ast.get_docstring(node) or ""
            m = re.match(r"^(\S+) - ", doc)
            if m:
                fixture_ids.add(m.group(1))
    ids = [c["id"] for c in spec["claims"]]
    assert len(ids) == len(set(ids))
    for c in spec["claims"]:
        assert c["kind"] in ("derived", "simulated", "synthesis", "commitment",
                            "decision"), c["id"]
        assert c["statement"].strip() and c["source"].strip(), c["id"]
        if c["kind"] == "simulated":
            assert c["verified_by"] and c.get("verified_how"), c["id"]
            for fid in c["verified_by"]:
                assert fid in fixture_ids, (c["id"], fid)
        if c["kind"] == "commitment":
            assert c.get("checked_by"), c["id"]
        if c["kind"] == "decision":
            assert c.get("revisit_at"), c["id"]
    synth = next(c for c in spec["claims"] if c["id"] == "M3-06")
    manifest = os.path.join(HERE, "..", "build", "m3_synth.inputs")
    if os.path.exists(manifest):
        with open(manifest) as f:
            got = json.load(f)["stat"]
        assert got["cells"] == synth["value"]["cells"]
        assert got["DP16KD"] == synth["value"]["DP16KD"]
    assert spec["status"] == "implemented-in-simulation"
    assert hasattr(m3, "M3") and m3.M3().cmd.shape().width == 5
    return True


def check_prose(spec):
    with open(PROSE) as f:
        text = f.read()
    ids = {c["id"] for c in spec["claims"]}
    in_prose = set(re.findall(r"\bM3-\d\d\b", text))
    assert ids <= in_prose, f"missing from prose: {sorted(ids - in_prose)}"
    assert in_prose <= ids, f"prose names unknown claims: {sorted(in_prose - ids)}"
    return True


def main(argv):
    spec = load()
    assert check_derived(spec)
    assert check_kinds(spec)
    assert check_prose(spec)
    print("m3 spec ok:", len(spec["claims"]), "claims")


if __name__ == "__main__":
    main(sys.argv[1:])
