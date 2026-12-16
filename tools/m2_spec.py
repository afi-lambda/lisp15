"""Load the M2 spec, classify every one of the 2^18 words, and check it against M1.

Three kinds of claim live in docs/m2/m2-spec.json:

  derived     a fact about M1. This module proves it against objects.py, boot.py
              or m1.py, so a change to the encoding breaks the check instead of
              quietly making the M2 panel lie.
  commitment  an M2 requirement that no machine can prove until M2 RTL exists. It
              carries `checked_by`, and the renderer must not mark anything
              "observed" until that check runs.
  decision    a choice whose alternative is real. It carries `revisit_at`.

The classifier is data, not prose: ordered rules over the 18-bit word, first match
wins. This module enumerates all 262144 words through the ordered list at the boot
state and requires each word to get exactly one class, then compares the well-formed and
live buckets with `objects.check` and `objects.is_live` word by word. It does not prove
the raw rules disjoint: a malformed cons whose low row bits are below `hp` satisfies the
malformed-cons rule and the raw live-cons rule both, and lands in `invalid` because the
malformed rule is tried first.

    .venv/bin/python tools/m2_spec.py --check
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

SPEC = os.path.join(HERE, "..", "docs", "m2", "m2-spec.json")

WORD_BITS = 18
CLASSES = ("fixnum", "live_cons", "dead_cons", "live_symbol", "dead_symbol", "nil",
           "function", "character", "invalid")


def load(path=SPEC):
    with open(path) as f:
        return json.load(f)


def claim(spec, cid):
    for c in spec["claims"]:
        if c["id"] == cid:
            return c
    raise KeyError(cid)


def err_codes(spec):
    return claim(spec, "M2-17")["value"]["codes"]


# --------------------------------------------------------------- the classifier

def fields_of(word):
    """The named fields the classifier's rules can read."""
    return {
        "tag": (word >> 16) & 0b11,
        "bit15": (word >> 15) & 1,
        "index": word & 0x7FFF,          # objects.index_of: bits 14:0, bit 15 excluded
        "subtag": (word >> 8) & 0b11,
        "payload": word & 0xFFFF,
        "row": word & 0xFFF,
    }


def state_of(spec):
    from lisp15 import objects as O
    return {"$hp": 207, "$interned": O.SYMBOL_LIMIT, "$symbol_slots": O.SYMBOL_SLOTS,
            "$function_limit": O.FUNCTION_LIMIT, "$char_limit": O.CHAR_LIMIT}


def _test(rule, f, state):
    field, op, want = rule["field"], rule["op"], rule["value"]
    if isinstance(want, str) and want.startswith("$"):
        want = state[want]
    got = f[field]
    if op == "eq":
        return got == (int(want, 2) if field == "tag" else want)
    if op == "lt":
        return got < want
    if op == "gte":
        return got >= want
    if op == "bits_nonzero":
        hi, lo = want
        return (f["payload"] >> lo) & ((1 << (hi - lo + 1)) - 1) != 0
    raise ValueError(op)


def classify(spec, word, state=None):
    """First matching rule wins; None means no rule matched, which is a bug."""
    state = state or state_of(spec)
    f = fields_of(word)
    for rule in spec["classifier"]["rules"]:
        if all(_test(t, f, state) for t in rule["all"]):
            return rule["class"]
    return None


def action(spec, command, cls):
    table = spec["actions"][command]
    return table.get(cls, table["*"])


# ------------------------------------------------------------------- the checks

def check_classifier(spec):
    """Every word lands in one class by first match, and the buckets agree with M1.

    What this is: an exhaustive run of the ordered rule list over all 262144 words at the
    boot state, checking that each word gets exactly one class and that the well-formed and
    live buckets agree with `objects.check` and `objects.is_live` word for word.

    What it is not: a proof that the raw rules are disjoint. A malformed cons with low row
    bits below `hp` satisfies the malformed-cons rule and the raw live-cons rule both; the
    reason it lands in `invalid` is that the malformed rule is tried first. The count sum
    follows from incrementing one bucket per word, not from the rules partitioning the space.
    """
    from lisp15 import objects as O

    state = state_of(spec)
    counts = {c: 0 for c in CLASSES}
    live = dead = malformed = 0
    for word in range(1 << WORD_BITS):
        cls = classify(spec, word, state)
        assert cls in CLASSES, (hex(word), cls)
        counts[cls] += 1

        try:
            O.check(word)
            well_formed = True
        except O.InvalidObject:
            well_formed = False
        assert well_formed == (cls != "invalid"), hex(word)
        if not well_formed:
            malformed += 1
            continue
        if O.is_live(word, state["$hp"], state["$interned"]):
            live += 1
            assert cls in ("fixnum", "live_cons", "live_symbol", "nil", "character"), \
                (hex(word), cls)
        else:
            dead += 1
            assert cls in ("dead_cons", "dead_symbol", "function"), (hex(word), cls)
    assert sum(counts.values()) == 1 << WORD_BITS
    assert malformed and live and dead
    return {"counts": counts, "malformed": malformed, "live": live, "dead": dead}


def check_actions(spec):
    """Every class has one action per command; accepts name a region and a field."""
    v = claim(spec, "M2-10")["value"]
    for command in ("car", "cdr"):
        table = spec["actions"][command]
        assert "*" in table and "refuse" in table["*"], command
        regions = set()
        for cls in CLASSES:
            act = action(spec, command, cls)
            assert ("result" in act) != ("refuse" in act), (command, cls, act)
            if "result" in act:
                regions.add(act["result"])
                assert act["result"] in ("heap", "syms"), act
                assert act["field"] in ("car", "cdr", "plist"), act
                hi, lo = act["bits"]
                assert hi - lo + 1 == 18, act
            else:
                assert act["refuse"] in err_codes(spec), act
        expected = v["car_regions"] if command == "car" else v["cdr_regions"]
        assert sorted(regions) == sorted(expected), (command, regions, expected)
        # and each class must land in the region its own tag implies, not just in the
        # union: a swap of car and cdr between heap and syms would pass the union test
        for cls in CLASSES:
            act = action(spec, command, cls)
            if "result" not in act:
                continue
            tag = [t["value"] for t in rule_of(spec, cls) if t["field"] == "tag"]
            wants = "heap" if tag and tag[0] == "01" else "syms"
            assert act["result"] == wants, (command, cls, act["result"], wants)

    # NIL is an instance of symbol, not a branch: the same action, the same field.
    assert action(spec, "cdr", "nil") == action(spec, "cdr", "live_symbol")
    assert action(spec, "car", "nil") == action(spec, "car", "*")
    return True


def _quiet():
    """Amaranth warns about every probe it is asked to lay out and never elaborate."""
    import contextlib
    import warnings

    from amaranth.hdl._ir import UnusedElaboratable

    @contextlib.contextmanager
    def ctx():
        with warnings.catch_warnings():
            warnings.filterwarnings("ignore", category=UnusedElaboratable)
            yield
    return ctx()


def rule_of(spec, cls):
    """A class's own condition, as the classifier states it."""
    for rule in spec["classifier"]["rules"]:
        if rule["class"] == cls:
            return rule["all"]
    raise KeyError(cls)


def check_derived(spec):
    """Every derived claim equals what M1 encodes. Raises on drift."""
    from lisp15 import boot, objects as O
    from lisp15 import m1 as M

    img = boot.build_boot()

    # M2-01: sixteen codes, a four-bit port - the machine's own list, so M2's two
    # extra codes cannot be counted here by accident.
    codes = dict(M.M1.COMMANDS)
    v = claim(spec, "M2-01")["value"]
    assert len(codes) == v["commands"] == 16, (len(codes), v["commands"])
    assert min(codes.values()) == v["lowest"] == 0
    assert max(codes.values()) == v["highest"] == 15
    assert M.M1(img).cmd.shape().width == v["cmd_width"] == 4

    # M2-02 is a commitment, but the codes it claims must still be the next two, and the
    # class that decodes them must be the only one that does.
    v2 = claim(spec, "M2-02")["value"]
    assert v2["car"] == v["highest"] + 1 and v2["cdr"] == v["highest"] + 2
    assert v2["cdr"] < 2 ** v2["cmd_width_after"] == 32
    assert dict(M.M2.COMMANDS)["CAR"] == v2["car"]
    assert dict(M.M2.COMMANDS)["CDR"] == v2["cdr"]
    # the widened port, measured on the elaborator: five bits, and exactly two commands
    # added to the machine's own table rather than to a copy of it
    with _quiet():
        m2_width = M.M2(img).cmd.shape().width
    assert m2_width == v2["cmd_width_after"] == 5, (m2_width, v2["cmd_width_after"])
    added = {name: code for name, code in M.M2.COMMANDS
             if name not in dict(M.M1.COMMANDS)}
    assert added == {"CAR": v2["car"], "CDR": v2["cdr"]}, added
    assert len(M.M2.COMMANDS) == v2["commands_after"] if "commands_after" in v2 else True
    assert M.M2(img).cmd.shape().width == v2["cmd_width_after"]

    # M2-03: the layouts are the module's own.
    car, cdr = O.cons(1), O.cons(7)
    row = O.make_cell(car, cdr)
    assert O.cell_car(row) == car and O.cell_cdr(row) == cdr
    v3 = claim(spec, "M2-03")["value"]
    hi, lo = v3["cons"]["car"]
    assert O.cell_car(row) == row & ((1 << (hi - lo + 1)) - 1)
    hi, lo = v3["cons"]["cdr"]
    assert O.cell_cdr(row) == (row >> lo) & ((1 << (hi - lo + 1)) - 1)
    hi, lo = v3["record"]["plist"]
    plist = O.cons(55)
    rec = boot.symbol_record(3, plist)
    assert (rec >> lo) & ((1 << (hi - lo + 1)) - 1) == plist
    hi, lo = v3["record"]["index"]
    assert (rec >> lo) & ((1 << (hi - lo + 1)) - 1) == 3
    assert v3["row_width"] == 36 and v3["object_width"] == 18

    # M2-05: bit 15 separates symbol from function, and the hazard is real.
    v5 = claim(spec, "M2-05")["value"]
    assert v5["discriminator"]["bit"] == 15 and v5["aliasing_hazard"] is True
    sym, fn = O.symbol(3), O.function(3)
    assert (sym >> 15) & 1 == 0 and (fn >> 15) & 1 == 1
    assert classify(spec, fn) == "function", "bit 15 must be tested before the index"
    assert classify(spec, O.function(0)) == "function", \
        "a function word with index 0 must not alias NIL"

    # M2-06: liveness is stricter than the encoding test, on both kinds.
    v6 = claim(spec, "M2-06")["value"]
    at_top = O.cons(img.hp)
    O.check(at_top)
    assert classify(spec, at_top) == "dead_cons"
    assert not O.is_live(at_top, img.hp)
    assert classify(spec, O.cons(img.hp - 1)) == "live_cons"
    assert O.is_live(O.symbol(v6["symbol_limit"] - 1), img.hp)
    assert not O.is_live(O.symbol(v6["symbol_limit"]), img.hp)
    assert classify(spec, O.symbol(v6["symbol_limit"])) == "dead_symbol"
    assert not O.is_live(O.function(3), img.hp) and v6["function_live"] is False
    assert v6["symbol_limit"] == O.SYMBOL_LIMIT

    # M2-07: capacity is not reachability.
    v7 = claim(spec, "M2-07")["value"]
    assert v7["heap_rows"] == O.HEAP_CELLS and img.hp == v7["heap_live_at_boot"] == 207
    assert v7["symbol_slots"] == O.SYMBOL_SLOTS == 512
    assert v7["symbol_live"] == len(img.symbols) == 26
    assert v7["outside_interned_range"] == [v7["symbol_live"], v7["symbol_slots"]]

    # M2-08: CDR(NIL) lands on record 0's plist, with no branch.
    v8 = claim(spec, "M2-08")["value"]
    assert classify(spec, O.NIL) == "nil" and O.index_of(O.NIL) == v8["nil_index"] == 0
    assert (img.records[0] >> 9) & 0x3FFFF == v8["cdr_of_nil"] == v8["overrun_result"]
    assert v8["special_case"] is False

    # M2-09: three edges for every command shape, err one edge before done.
    v9 = claim(spec, "M2-09")["value"]
    measured = _measure_timing(img, M)
    assert set(measured["done_edges"].values()) == {v9["done_edge"]}, measured
    errored = {k: e for k, e in measured["err_edges"].items() if e}
    assert list(errored.values()) == [v9["err_edge"]] == [2], measured["err_edges"]
    assert list(errored) == ["REFUSED_DEREF"], "only a refusal raises err"
    assert v9["one_edge_class"] is False

    # M2-11: no new region claimed, and the M1 netlist's block count is the one named.
    v11 = claim(spec, "M2-11")["value"]
    assert v11["new_regions"] == []
    assert v11["m1_block_rams"] == _m1_block_rams()
    if v11.get("measured_delta") is not None:
        m1, m2 = _m1_block_rams(), _m2_block_rams()
        assert m1 == v11["m1_blocks"] and m2 == v11["m2_blocks"], (m1, m2, v11)
        assert v11["measured_delta"] == m2 - m1, (v11["measured_delta"], m2 - m1)

    # M2-16: CONS exists and is the allocating write the fixtures need.
    v16 = claim(spec, "M2-16")["value"]
    assert v16["cons_exists"] is True and v16["cons_code"] == M.CMD_CONS

    # M2-17: the error names resolve to the machine's codes.
    v17 = err_codes(spec)
    assert v17["ok"] == M.ERR_OK and v17["heap_full"] == M.ERR_HEAP_FULL
    assert v17["stack_full"] == M.ERR_STACK_FULL and v17["stack_empty"] == M.ERR_STACK_EMPTY
    assert v17["invalid"] == M.ERR_INVALID == 4

    # M2-18: EQ is identity for pointers, value for immediates.
    v18 = claim(spec, "M2-18")["value"]
    a, b = O.cons(10), O.cons(11)
    assert O.eq(a, a) and not O.eq(a, b), "two distinct conses must not be eq"
    assert O.eq(O.integer(42), O.integer(42))
    assert v18["eq_is_structural"] is False
    assert len(v18["new_fixtures"]) == len(set(v18["new_fixtures"])) == 11

    # M2-19: every ghost names a real milestone, and none of them is M2.
    ghosts = claim(spec, "M2-19")["value"]["not_in_m2"]
    assert set(ghosts.values()) <= {"M3", "M4", "M5", "M6", "M7", "M8", "M9"}
    assert "M2" not in set(ghosts.values())
    assert ghosts["prog"] == ghosts["setq"] == "M6", "the review caught M6 missing"
    assert ghosts["quote"] == "M4", "QUOTE belongs with EVCON at M4"
    return True


def _stat_block(text):
    """The cell table of the final `=== top ===` statistics block, bounded at its end.

    Yosys prints several `=== ... ===` sections; the previous reader scanned from the last
    `=== top ===` to the end of the file and would take any later section's numbers as
    part of it. This returns the block up to the next heading and the parsed counts.
    """
    import re
    marker = text.rfind("=== top ===")
    assert marker >= 0, "no === top === section in the synthesis log"
    section = text[marker:]
    nxt = re.search(r"^=== .* ===\s*$", section[len("=== top ==="):], re.M)
    if nxt:
        section = section[:len("=== top ===") + nxt.start()]
    m = re.search(r"Number of cells:\s*(\d+)", section)
    assert m, "the final statistics block has no Number of cells line"
    total = int(m.group(1))
    cells = {}
    for line in section.splitlines():
        hit = re.match(r"^\s+(\S+)\s+(\d+)\s*$", line)
        if hit and hit.group(1) != "Number":
            cells[hit.group(1)] = int(hit.group(2))
    assert cells, "the final statistics block has no cell table"
    # the printed total and the table are two statements about the same cells; a block
    # that says 9 cells and lists 14 DP16KD among them is not a statistics block
    assert total == sum(cells.values()), \
        ("the printed cell total is not the sum of the cell table", total, sum(cells.values()))
    return {"cells": total, "kinds": cells}


def _m2_block_rams(root=None):
    """Block RAMs counted from M2's synthesis log, and the log has to be the one built.

    The count is read from the bounded final statistics block, and every statistic the
    manifest recorded - the cell total, DP16KD and PDPW16KD - is compared with it; the log's
    header has to name the exact script and yosys version the manifest records, and the
    manifest has to name the log, the Amaranth output it was built from and every source.
    """
    import glob
    import hashlib
    import json
    import os as _os
    import sys as _sys
    root = root or os.path.join(HERE, "..")
    path = os.path.join(root, "build", "m2_synth.log")
    inputs = os.path.join(root, "build", "m2_synth.inputs")
    if not os.path.exists(path) or not os.path.exists(inputs):
        raise AssertionError("run tools/synth_m2.py: its log and input digests are missing")
    record = json.load(open(inputs))
    assert set(record) == {"tool", "stat", "files"}, \
        ("the manifest does not record the tool, the statistics and the files", sorted(record))
    files, tool, stat = record["files"], record["tool"], record["stat"]
    for rel, digest in files.items():
        full = os.path.join(root, rel)
        assert os.path.exists(full), (rel, "is in the manifest and not in the tree")
        now = hashlib.sha256(open(full, "rb").read()).hexdigest()
        assert now == digest, f"{rel} changed since build/m2_synth.log was written"
    assert "build/m2_synth.log" in files, \
        "the manifest does not name the log the statistics come from"
    assert "build/m2.v" in files, \
        "the manifest does not name the Amaranth output the synthesis read"
    current = sorted(os.path.relpath(p, root)
                     for p in glob.glob(os.path.join(root, "src/lisp15/*.py")))
    current += ["tools/synth_m2.py", "tools/synth_m1.py"]
    sources_recorded = {k for k in files if not k.startswith("build/")}
    assert set(current) == sources_recorded, \
        ("the file set changed since that synthesis",
         sorted(set(current) ^ sources_recorded))
    if _os.path.dirname(__file__) not in _sys.path:
        _sys.path.insert(0, _os.path.dirname(__file__))
    import synth_m2
    assert tool.get("script") == synth_m2.SCRIPT, \
        ("the manifest's script is not the producer's", tool.get("script"), synth_m2.SCRIPT)
    text = open(path).read()
    header = text.splitlines()[:2]
    assert header and header[0] == f"# cmd: yosys -p {synth_m2.SCRIPT}", \
        ("the log does not record the command the manifest names", header[:1])
    assert header[1] == f"# yosys: {tool['yosys']}" and tool["yosys"], \
        ("the log does not record the tool version the manifest names", header[1:2])
    block = _stat_block(text)
    assert block["cells"] == stat.get("cells"), \
        ("the log's cell total and the manifest's disagree", block["cells"], stat.get("cells"))
    for kind in ("DP16KD", "PDPW16KD"):
        assert block["kinds"].get(kind, 0) == stat.get(kind), \
            ("the log and the manifest disagree on", kind, block["kinds"].get(kind, 0),
             stat.get(kind))
    return block["kinds"].get("DP16KD", 0) + block["kinds"].get("PDPW16KD", 0)


def _fixtures():
    """Fixture id -> the claim it cites, from the fixture table."""
    import json
    path = os.path.join(HERE, "..", "docs", "m2", "m2-fixtures.json")
    with open(path) as f:
        table = json.load(f)
    return {f_["id"]: f_["claim"] for f_ in table["fixtures"]}


def _m1_block_rams():
    """DP16KD instances in the M1 netlist, which must be the netlist that build wrote."""
    import hashlib
    import json
    root = os.path.join(HERE, "..")
    manifest = os.path.join(root, "build", "m1_synth.inputs")
    if not os.path.exists(manifest):
        raise AssertionError("run tools/synth_m1.py: its input digests are missing")
    recorded = json.load(open(manifest))
    for rel, digest in recorded.items():
        full = os.path.join(root, rel)
        now = hashlib.sha256(open(full, "rb").read()).hexdigest()
        assert now == digest, f"{rel} changed since build/m1_netlist.v was written"
    with open(os.path.join(root, "build", "m1_netlist.v")) as f:
        text = f.read()
    return text.count("DP16KD") + text.count("PDPW16KD")


def _m1_block_rams(root=None):
    """Block RAM instances in the M1 mapped netlist, bound by the exact-set manifest check.

    The manifest is verified by `figures_model.verify_provenance`: every repository input
    the synthesis depended on, plus the netlist itself, present and matching, and nothing
    else. Then the instances are counted structurally - one line per instantiated primitive
    - rather than by counting a substring, which also sees a name in a comment or a type
    string.
    """
    import os as _os
    import re
    import sys as _sys
    root = root or os.path.join(HERE, "..")
    if _os.path.dirname(__file__) not in _sys.path:
        _sys.path.insert(0, _os.path.dirname(__file__))
    import figures_model
    netlist = os.path.join(root, "build", "m1_netlist.v")
    manifest = os.path.join(root, "build", "m1_synth.inputs")
    if not os.path.exists(manifest):
        raise AssertionError("run tools/synth_m1.py: its input digests are missing")
    # the exact set, not just a digest of whatever the manifest happens to name: a
    # netlist-only manifest used to be accepted here
    figures_model.verify_provenance(path=netlist, root=root, manifest=manifest)
    with open(netlist) as f:
        text = f.read()
    return len(re.findall(r"^\s+(?:DP16KD|PDPW16KD)\s+#\(", text, re.M))


def _measure_timing(img, M):
    """Every command shape, driven alike: which edge does done rise on, and err?"""
    from amaranth.sim import Simulator

    probes = [("CHECK", M.CMD_CHECK, 0x10001, 0), ("ATOM", M.CMD_ATOM, 0x10001, 0),
              ("NULL", M.CMD_NULL, 0x20000, 0), ("EQ", M.CMD_EQ, 0x10001, 0x10001),
              ("READ_HEAP", M.CMD_READ_HEAP, 206, 0), ("DEREF", M.CMD_DEREF, 0x10003, 0),
              ("REFUSED_DEREF", M.CMD_DEREF, 0x1F0CF, 0), ("NOP", M.CMD_NOP, 0, 0)]
    out = {"done_edges": {}, "err_edges": {}}
    for name, cmd, a, b in probes:
        dut = M.M1(img)
        sim = Simulator(dut)
        sim.add_clock(1e-6)
        seen = {}

        async def bench(ctx, cmd=cmd, a=a, b=b):
            ctx.set(dut.start, 0)
            ctx.set(dut.cmd, cmd)
            ctx.set(dut.a, a)
            ctx.set(dut.b, b)
            await ctx.tick()
            ctx.set(dut.start, 1)
            for i in range(1, 5):
                await ctx.tick()
                if i == 1:
                    ctx.set(dut.start, 0)
                if ctx.get(dut.done) and "done" not in seen:
                    seen["done"] = i
                if ctx.get(dut.err) and "err" not in seen:
                    seen["err"] = i

        sim.add_testbench(bench)
        sim.run()
        out["done_edges"][name] = seen.get("done")
        out["err_edges"][name] = seen.get("err") or 0
    return out


def check_claims(spec):
    """Claims are well formed, and prose and JSON name the same set of ids."""
    with open(os.path.join(HERE, "..", "docs", "m2", "M2-SPEC.md")) as f:
        prose = f.read()
    ids = [c["id"] for c in spec["claims"]]
    assert len(ids) == len(set(ids)), "claim ids must be unique"
    for c in spec["claims"]:
        assert c["kind"] in ("derived", "simulated", "synthesis", "commitment",
                             "decision"), c["id"]
        assert c["statement"].strip() and c["source"].strip(), c["id"]
        if c["kind"] == "commitment":
            assert c.get("checked_by"), f"{c['id']} needs checked_by"
        if c["kind"] == "synthesis":
            # synthesis evidence names its builds and cites no fixture: a CAR/CDR
            # fixture cannot observe how many block RAMs the mapper used
            assert c.get("verified_how") and c.get("build"), c["id"]
            assert not c.get("verified_by"), \
                f"{c['id']} is synthesis evidence and cannot be cited by a fixture"
        if c["kind"] == "simulated":
            # the whole point of this kind: a claim that says simulation checked it has to
            # name fixtures, and the fixture table has to say the same thing back. A stub
            # with a five-bit port cannot satisfy this, because the fixtures would fail.
            assert c.get("verified_by"), f"{c['id']} claims simulation and names no fixture"
            assert c.get("verified_how"), f"{c['id']} must say how it was checked"
            table = _fixtures()
            allowed = {c["id"], *c.get("rests_on", [])}
            owned = 0
            for fid in c["verified_by"]:
                assert fid in table, (c["id"], fid)
                # a fixture cites one claim of its own; a claim may also lean on the
                # claims it rests on, which is how "the codes work" is shown by the lanes
                assert table[fid] in allowed, (c["id"], fid, table[fid], sorted(allowed))
                owned += table[fid] == c["id"]
            assert owned or c.get("rests_on"), \
                f"{c['id']} cites only other claims and names nothing it rests on"
        if c["kind"] == "decision":
            assert c.get("revisit_at"), f"{c['id']} needs revisit_at"
        assert c["id"] in prose, f"{c['id']} is missing from M2-SPEC.md"
    for cid in _ids_in(prose, "M2-"):
        assert cid in ids, f"M2-SPEC.md mentions {cid}, which the JSON does not carry"
    # The status is a claim about the world, so it is checked against the module rather
    # than trusted: a spec may not say "implemented" while the machine is not there.
    from lisp15 import boot as _boot
    from lisp15 import m1 as _M

    assert spec["status"] in ("proposed", "implemented-in-simulation", "implemented")
    # claims are one of three kinds, plus the one that says "checked in simulation"
    kinds = {c["kind"] for c in spec["claims"]}
    assert kinds <= {"derived", "simulated", "synthesis", "commitment", "decision"}, kinds
    _v2 = claim(spec, "M2-02")["value"]
    _img = _boot.build_boot()
    present = (hasattr(_M, "M2")
               and dict(_M.M2.COMMANDS).get("CAR") == _v2["car"]
               and _M.M2(_img).cmd.shape().width == _v2["cmd_width_after"])
    if spec["status"] != "proposed":
        assert present, "the spec claims implementation the module does not have"
        assert spec.get("status_note"), "an implementation status must say what is not done"
    return True


def _ids_in(text, prefix):
    out, i = [], 0
    while True:
        i = text.find(prefix, i)
        if i < 0:
            return out
        j = i + len(prefix)
        while j < len(text) and text[j].isdigit():
            j += 1
        out.append(text[i:j])
        i = j


def main(argv):
    spec = load()
    check_claims(spec)
    check_actions(spec)
    stats = check_classifier(spec)
    check_derived(spec)

    kinds = {k: sum(1 for c in spec["claims"] if c["kind"] == k)
             for k in ("derived", "commitment", "decision")}
    print(f"{spec['milestone']} v{spec['version']} ({spec['status']}): "
          f"{len(spec['claims'])} claims - {kinds['derived']} derived and proved, "
          f"{kinds['commitment']} commitments, {kinds['decision']} decisions")
    print(f"classifier: all {1 << WORD_BITS} words classified; {stats['malformed']} "
          f"malformed, {stats['live']} live, {stats['dead']} dead; "
          f"objects.check and objects.is_live agree on every one")
    for cls in CLASSES:
        print(f"  {cls:<12} {stats['counts'][cls]:>7}")
    for command in ("car", "cdr"):
        lanes = [f"{cls}->{a['result']}.{a['field']}"
                 for cls in CLASSES
                 if (a := action(spec, command, cls)).get("result")]
        print(f"  {command.upper()}: {len(lanes)} accepting lane(s): {lanes}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
