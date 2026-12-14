"""Load the M2 spec and check it against the machine, before anything is drawn.

Two kinds of claim live in docs/m2/m2-spec.json. A `derived` claim states
something M1 already encodes, and this module proves it: every derived number is
compared with `objects.py`, `boot.py` or `m1.py`, so a change to the encoding
breaks `tools/m2_spec.py --check` and `tests/test_m2_spec.py` instead of quietly
making the M2 overlay lie.

A `decided` claim states something M2 chooses - refusing CDR of a function, or
leaving QUOTE out of the hardware until M5. Nothing in the machine can prove those
yet, so they carry the milestone at which they get revisited, and the validator
only requires that they say so.

    .venv/bin/python tools/m2_spec.py --check
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

SPEC = os.path.join(HERE, "..", "docs", "m2", "m2-spec.json")

# Error names, as the spec's data spells them, resolved to the codes the machine
# uses. The spec carries names because a name survives a renumbering; this table
# is the one place the two are tied together.
ERR_CODES = {"ok": 0, "heap_full": 1, "stack_full": 2, "stack_empty": 3,
             "invalid": 4}


def load(path=SPEC):
    with open(path) as f:
        return json.load(f)


def claim(spec, cid):
    for c in spec["claims"]:
        if c["id"] == cid:
            return c
    raise KeyError(cid)


def check_derived(spec):
    """Every derived number equals the one the module encodes. Raises on drift."""
    from amaranth.sim import Simulator

    from lisp15 import boot, objects as O
    from lisp15 import m1 as M

    img = boot.build_boot()

    # M2-01: sixteen codes, a four-bit port, two new codes, five bits after.
    codes = {k[4:]: v for k, v in vars(M).items()
             if k.startswith("CMD_") and isinstance(v, int)}
    v = claim(spec, "M2-01")["value"]
    assert v["m1_commands"] == len(codes) == 16, (v["m1_commands"], len(codes))
    assert v["cmd_width_before"] == 4 and v["cmd_width_after"] == 5
    assert v["car_code"] == 16 and v["cdr_code"] == 17
    assert max(codes.values()) + 1 == v["car_code"], "CAR must be the next free code"
    assert max(codes.values()) + 2 == v["cdr_code"]
    assert M.M1(img).cmd.shape().width == v["cmd_width_before"]
    assert v["cdr_code"] < 2 ** v["cmd_width_after"], "17 must fit in five bits"

    # M2-02 and M2-03: the two cons-row fields are the two objects put in.
    car, cdr = O.cons(1), O.cons(7)              # row indices, not words
    row = O.make_cell(car, cdr)
    assert O.cell_car(row) == car and O.cell_cdr(row) == cdr
    hi, lo = claim(spec, "M2-02")["value"]["bits"]        # bits are [high, low]
    assert O.cell_car(row) == row & ((1 << (hi - lo + 1)) - 1)
    hi, lo = claim(spec, "M2-03")["value"]["bits"]
    assert O.cell_cdr(row) == (row >> lo) & ((1 << (hi - lo + 1)) - 1)

    # M2-04: the symbol record's plist field is where the builder puts the plist.
    hi, lo = claim(spec, "M2-04")["value"]["bits"]
    plist = O.cons(55)
    rec = boot.symbol_record(3, plist)
    assert (rec >> lo) & ((1 << (hi - lo + 1)) - 1) == plist

    # M2-07: check and is_live stay separate, and liveness is the stricter one.
    at_top = O.cons(img.hp)                     # well formed, not live
    O.check(at_top)
    assert not O.is_live(at_top, img.hp)
    assert O.is_live(O.cons(img.hp - 1), img.hp)
    v = claim(spec, "M2-07")["value"]
    assert v["symbol_limit"] == O.SYMBOL_LIMIT == 26
    assert v["function_live"] is False
    fn = O.function(3)
    O.check(fn)                                 # a well-formed function word
    assert not O.is_live(fn, img.hp), "M1 has no function table, so no function is live"
    assert O.is_live(O.symbol(v["symbol_limit"] - 1), img.hp)
    assert not O.is_live(O.symbol(v["symbol_limit"]), img.hp)
    assert not O.is_live(O.function(O.FUNCTION_LIMIT - 1), img.hp)
    assert not v["merged_with_check"]

    # M2-14: capacity is not reachability, in the symbol region as in the heap.
    v = claim(spec, "M2-14")["value"]
    assert v["slots"] == O.SYMBOL_SLOTS and v["live"] == len(img.symbols)
    assert v["unreachable"] == [v["live"], v["slots"]]
    slot = O.symbol(v["live"])                 # slot 26, the first beyond the interned set
    O.check(slot)                              # a well-formed encoding
    assert not O.is_live(slot, img.hp), "an unreachable slot must not dereference"
    assert v["encodes_fine"] and not v["dereference"]

    # M2-08: NIL is symbol 0 and its record's plist is already the boot image's.
    v = claim(spec, "M2-08")["value"]
    assert O.index_of(O.NIL) == v["nil_index"] == 0
    assert v["special_case"] is False
    assert (img.records[0] >> 9) & 0x3FFFF == v["cdr_of_nil"]

    # M2-09: a read takes three clocks; the capture is q, one edge after EXEC.
    v = claim(spec, "M2-09")["value"]
    assert v["clocks"] == 3 and v["latency"] == 1
    dut = M.M1(img)
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    seen = {}

    async def bench(ctx):
        ctx.set(dut.start, 0)
        ctx.set(dut.cmd, M.CMD_READ_HEAP)
        ctx.set(dut.a, 206)
        ctx.set(dut.q, 0)
        await ctx.tick()
        ctx.set(dut.start, 1)
        await ctx.tick()
        ctx.set(dut.start, 0)
        seen["exec"] = ctx.get(dut.q)          # strobe live, data not yet captured
        seen["r_en"] = ctx.get(dut.heap.r_en)
        await ctx.tick()
        seen["done_q"] = ctx.get(dut.q)        # DONE: still not captured
        await ctx.tick()
        seen["captured"] = ctx.get(dut.q)      # the edge that leaves DONE captures
        await ctx.tick()

    sim.add_testbench(bench)
    sim.run()
    assert seen["r_en"] == 1
    assert seen["exec"] == 0, "q must not hold the row during EXEC"
    assert seen["done_q"] == 0, "q must not hold the row in DONE either"
    assert seen["captured"] == img.heap[206], "the capture edge is the third"

    # M2-10: no new region, and both commands read regions that exist.
    v = claim(spec, "M2-10")["value"]
    assert v["new_regions"] == []
    regions = {name for name in ("heap", "stack", "syms", "names", "ucode",
                                 "rbuf", "pbuf") if hasattr(dut, name)}
    assert set(v["regions_read"]) <= regions

    # M2-12: EQ is identity for pointers, never structure.
    v = claim(spec, "M2-12")["value"]
    a, b = O.cons(10), O.cons(11)
    assert O.eq(a, a) and not O.eq(a, b), "a cons is equal only to itself"
    assert O.eq(O.integer(42), O.integer(42)), "immediates compare by value"
    assert not v["eq_is_structural"]
    assert len(v["new_fixtures"]) == 10 and len(set(v["new_fixtures"])) == 10

    # M2-13: the ghosts name milestones that exist in the test plan.
    v = claim(spec, "M2-13")["value"]["not_in_m2"]
    assert set(v.values()) <= {"M3", "M4", "M5", "M6", "M7", "M8", "M9"}
    assert "M2" not in set(v.values())
    return True


def check_tables(spec):
    """The dispatch tables are total over the seven classes, and decisions say when."""
    from lisp15 import m1 as M

    classes = {"cons", "symbol", "nil", "fixnum", "character", "function", "invalid"}
    for cmd in ("car", "cdr"):
        seen = {row["class"] for row in spec["dispatch"][cmd]}
        assert seen == classes, (cmd, classes - seen)
        for row in spec["dispatch"][cmd]:
            if row["verdict"] == "result":
                assert row["region"] in ("heap", "syms") and "field" in row
                assert row["bits"][0] - row["bits"][1] + 1 == 18
            else:
                assert row["error"] in ERR_CODES, row
                assert ERR_CODES[row["error"]] == M.ERR_INVALID, row
                assert "region" not in row, row
    for claim_ in spec["claims"]:
        assert claim_["kind"] in ("derived", "decided"), claim_["id"]
        assert claim_["statement"].strip() and claim_["source"].strip()
        if claim_["kind"] == "decided":
            assert claim_.get("revisit_at"), claim_["id"]
    ids = [c["id"] for c in spec["claims"]]
    assert len(ids) == len(set(ids))
    return True


def main(argv):
    spec = load()
    check_tables(spec)
    check_derived(spec)
    derived = sum(1 for c in spec["claims"] if c["kind"] == "derived")
    decided = len(spec["claims"]) - derived
    print(f"{spec['milestone']}: {len(spec['claims'])} claims, {derived} derived and "
          f"checked against the module, {decided} decided")
    for c in spec["claims"]:
        mark = "derived" if c["kind"] == "derived" else f"decided, revisit {c['revisit_at']}"
        print(f"  {c['id']}  {mark:<22} {c['statement'].split('.')[0][:88]}")
    for cmd in ("car", "cdr"):
        rows = spec["dispatch"][cmd]
        results = [r["class"] for r in rows if r["verdict"] == "result"]
        refused = [r["class"] for r in rows if r["verdict"] == "refuse"]
        print(f"  {cmd.upper()}: returns for {', '.join(results)}; refuses "
              f"{', '.join(refused)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
