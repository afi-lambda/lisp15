"""The facts the M1 figures draw, derived from the machine, not typed.

Every number, word and verdict in the figures is read from the module, the boot
image or the mapped netlist by this module, and asserted here before a figure is
allowed to use it. What is not here is prose: captions, the placement of a marker
and the words beside it are written in the renderers, and the ones that make a
checkable claim are checked in tests/test_figures.py.

Bit order everywhere: the most significant bit is on the left. The only
exception is the name entry, whose characters run low byte first because the
packer does; that entry says so on the drawing.
"""

import glob
import hashlib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from lisp15 import boot, objects as O          # noqa: E402
from lisp15.m1 import M1                        # noqa: E402

NETLIST = os.path.join(HERE, "..", "build", "m1_netlist.v")
# The producer imports this module, so both files are inputs of the synthesis and both
# belong in the manifest: a rule that changes here can change what gets built.
WRAPPER = ("tools/synth_m1.py", "tools/figures_model.py")

# Verdict codes used by the word plane.
MALFORMED, IMMEDIATE, DEAD, LIVE = 0, 1, 2, 3


def machine():
    return M1(boot.build_boot())


def regions():
    """Region name -> (bits per row, rows, occupied rows at reset)."""
    dut = machine()
    img = dut.image
    out = {
        "heap": (dut.heap.width, dut.heap.depth, img.hp),
        "stack": (dut.stack.width, dut.stack.depth, 0),
        "syms": (dut.syms.width, dut.syms.depth,
                 sum(1 for r in img.records if r)),
        "names": (dut.names.width, dut.names.depth,
                  sum(1 for n in img.names if n)),
        "ucode": (dut.ucode.width, dut.ucode.depth,
                  sum(1 for w in dut.ucode.init if w)),
        "rbuf": (dut.rbuf.width, dut.rbuf.depth, 0),
        "pbuf": (dut.pbuf.width, dut.pbuf.depth, 0),
    }
    # the shapes M0-R2 fixed; a change here is a design change, not a redraw
    assert out["heap"] == (36, 4096, 207), out["heap"]
    assert out["stack"][:2] == (90, 512), out["stack"]
    assert out["syms"] == (36, 512, 26), out["syms"]
    assert out["names"] == (144, 512, 26), out["names"]
    assert out["ucode"][:2] == (36, 256), out["ucode"]
    assert out["rbuf"][:2] == (8, 256) and out["pbuf"][:2] == (8, 256)
    return out


def inputs(root=None):
    """The exact repository files a synthesis of build/m1_netlist.v depends on.

    One definition, used by the producer (tools/synth_m1.py) and by the verifier below.
    A source added under src/lisp15 appears in both, so a manifest written before that
    file existed stops matching instead of quietly describing an older tree. The two
    tools are listed because the producer calls into them: a rule that changes in the
    verifier or in the wrapper is a change in what gets built.
    """
    root = os.path.abspath(root or ROOT)
    sources = sorted(os.path.relpath(p, root)
                     for p in glob.glob(os.path.join(root, "src", "lisp15", "*.py")))
    return sources + list(WRAPPER)


def verify_provenance(path=NETLIST, root=None, manifest=None):
    """A digest-consistency check: the manifest names the inputs and the netlist on disk.

    tools/synth_m1.py writes build/m1_synth.inputs beside the log, after a successful
    synthesis: a digest of every RTL source, of its own wrapper, and of the netlist it
    just wrote. The check is two-sided. Every name the synthesis depended on has to be
    present - an empty or truncated manifest binds nothing, so it is refused rather than
    trusted - and every digest has to match the file on disk, the netlist itself
    included, so a replaced netlist or an edited source cannot be counted as evidence.

    What it establishes is consistency between the manifest, the listed repository files
    and the netlist's bytes. It does not establish which toolchain ran, and it does not
    prove that the listed sources are the bytes yosys read if one changed during the run.
    """
    root = os.path.abspath(root or ROOT)
    path = os.path.abspath(path)
    manifest = manifest or os.path.join(os.path.dirname(path), "m1_synth.inputs")
    assert os.path.exists(manifest), (
        "no m1_synth.inputs beside the netlist: run tools/synth_m1.py, do not count an "
        "old netlist")
    recorded = json.load(open(manifest))
    expected = set(inputs(root)) | {os.path.relpath(path, root)}
    missing, extra = sorted(expected - set(recorded)), sorted(set(recorded) - expected)
    assert not missing and not extra, (
        f"the manifest does not describe this synthesis: missing {missing}, unexpected "
        f"{extra}")
    for name in sorted(recorded):
        where = os.path.join(root, name)
        assert os.path.exists(where), (name, "is in the manifest and not in the tree")
        actual = hashlib.sha256(open(where, "rb").read()).hexdigest()
        assert actual == recorded[name], (
            name, "changed since that synthesis: rerun tools/synth_m1.py")
    return recorded


def block_kinds(path=NETLIST):
    """The block RAM primitives this netlist instantiates, by name."""
    kinds = set()
    if os.path.exists(path):
        for line in open(path):
            hit = re.match(r"\s+(DP16KD|PDPW16KD) #\(", line)
            if hit:
                kinds.add(hit.group(1))
    return kinds


def measured_blocks(path=NETLIST):
    """Region -> number of mapped ECP5 block RAMs, from the netlist itself."""
    if not os.path.exists(path):
        return None
    if os.path.abspath(path) == os.path.abspath(NETLIST):
        verify_provenance(path)
    inst = re.compile(r"\s+(DP16KD|PDPW16KD) #\(")
    name = re.compile(r"dut\.(\w+)\.mem\.")
    counts = {}
    lines = open(path).read().split("\n")
    for i, line in enumerate(lines):
        if inst.match(line):
            for j in range(i + 1, min(i + 80, len(lines))):
                s = lines[j].strip()
                if s.endswith("(") and not s.startswith("."):
                    hit = name.search(s)
                    assert hit, s
                    counts[hit.group(1)] = counts.get(hit.group(1), 0) + 1
                    break
    assert sum(counts.values()) == 14, counts        # 14 block RAMs in M1
    return counts


def fields():
    """Region -> list of (label, msb, lsb, kind), MSB on the left.

    `kind` is "obj" where the field holds an 18-bit object and "raw" where it
    holds plain bits: the drawing shows a chip only for the first kind.
    """
    heap = [("cdr", 35, 18, "obj"), ("car", 17, 0, "obj")]
    syms = [("spare", 35, 27, "raw"), ("plist", 26, 9, "obj"),
            ("idx", 8, 0, "raw")]
    names = [("reserved", 143, 133, "raw"), ("len", 132, 128, "raw")]
    names += [(f"c{n}", 8 * n + 7, 8 * n, "raw") for n in range(15, -1, -1)]
    # The machine stores 90 bits in the stack and never looks inside: the frame is
    # whatever `din` was, and the names (kind/tmp/args/env/exp) come from the call
    # convention the tests use, not from the RTL. Drawing them as the machine's fields
    # would claim a layout it does not have, so the five words are drawn unnamed.
    stack = [(f"w{n}", 18 * (4 - n) + 17, 18 * (4 - n), "raw") for n in range(5)]

    # car is the low half: verified against the packer, not against a comment
    assert O.make_cell(0x3FFFF, 0) == 0x3FFFF
    assert O.make_cell(0, 0x3FFFF) == 0x3FFFF << 18
    assert O.cell_car(0x12345 | (0x3ABCD << 18)) == 0x12345

    # symbol record: index low, plist high, both verified on every boot record
    img = boot.build_boot()
    for i, rec in enumerate(img.records):
        assert (rec & 0x1FF) == i, (i, rec)                  # index in 8:0
        assert (rec >> 9) == O.cons(img.plist[img.symbols[i]]), (i, rec)
        assert rec >> 27 == 0, (i, rec)                      # spare reads zero

    # name entry: character n in 8n+7:8n, length in 132:128, decoded and compared
    for name, entry in zip(img.symbols, img.names):
        chars = "".join(chr((entry >> (8 * n)) & 0x7F) for n in range(16))
        assert chars.startswith(name) and not chars[len(name):].strip("\x00"), name
        assert (entry >> 128) & 0x1F == len(name), name
        assert entry >> 133 == 0, name

    return {"heap": heap, "syms": syms, "names": names, "stack": stack}


def word_plane(hp):
    """262144 verdict codes, index = the object word itself."""
    plane = bytearray(1 << 18)
    for w in range(1 << 18):
        try:
            O.check(w)
        except O.InvalidObject:
            plane[w] = MALFORMED
            continue
        t = O.tag(w)
        if t == O.TAG_FIXNUM or (t == O.TAG_EXTENDED and O.subtag(w) == 0b00):
            plane[w] = IMMEDIATE          # the word is the value: nothing to follow
        elif O.is_live(w, hp):
            plane[w] = LIVE
        else:
            plane[w] = DEAD
    return plane


def plane_counts(hp):
    plane = word_plane(hp)
    counts = [0, 0, 0, 0]
    for code in plane:
        counts[code] += 1
    return counts


def plane_claims():
    """The four claims a drawing of the plane must not be allowed to break."""
    a, b = word_plane(207), word_plane(208)
    ca, cb = [0, 0, 0, 0], [0, 0, 0, 0]
    for code in a:
        ca[code] += 1
    for code in b:
        cb[code] += 1
    # malformed, immediate (fixnum or character), well formed but dead, live
    assert ca == [191808, 65664, 4439, 233], ca
    assert cb == [191808, 65664, 4438, 234], cb
    changed = [w for w in range(1 << 18) if a[w] != b[w]]
    assert changed == [0x100CF], [hex(w) for w in changed]
    return {"hp207": ca, "hp208": cb, "changed": changed[0]}


def witnesses():
    """The words the plane points at: (word, what it is, CHECK, live at hp 207).

    The fourth column is liveness - is_live at the boot heap top - not the DEREF
    verdict, which additionally needs a pointer with something to read. The expected
    verdicts are written down here, so the drawing and the encoding are checked against
    a third statement rather than against each other. A word CHECK refuses has no
    liveness at all: is_live raises, and the column records false because a table can
    only quote the verdicts it has.
    """
    table = [
        (0x00000, "FIXNUM 0", True, True),
        (0x0FFFF, "FIXNUM -1", True, True),
        (0x08000, "FIXNUM -32768", True, True),
        (0x10000, "CONS row 0", True, True),
        (0x100CE, "CONS row 206, last live row at hp 207", True, True),
        (0x100CF, "CONS row 207, the boundary", True, False),
        (0x1F0CF, "CONS 207 with reserved bits 15:12 set", False, False),
        (0x20000, "SYMBOL 0, NIL", True, True),
        (0x20008, "SYMBOL 8, CAR", True, True),
        (0x201FF, "SYMBOL 511, inside the store, never interned", True, False),
        (0x20200, "SYMBOL 512, past the symbol store", False, False),
        (0x28020, "FUNCTION 32, well formed, no table at M1", True, False),
        (0x28040, "FUNCTION 64, past the function table", False, False),
        (0x30041, "CHARACTER 'A'", True, True),
        (0x30080, "CHARACTER 128, past the character set", False, False),
        (0x34000, "SPECIAL, reserved at M1", False, False),
    ]
    out = []
    for word, what, ok, live in table:
        assert O.tag(word) == (word >> 16), word
        try:
            O.check(word)
            got_ok = True
        except O.InvalidObject:
            got_ok = False
        try:
            got_live = O.is_live(word, 207)
        except O.InvalidObject:
            assert not got_ok, (hex(word), what, "CHECK accepted a word liveness refuses")
            got_live = False
        assert (got_ok, got_live) == (ok, live), (hex(word), what, got_ok, got_live)
        out.append((word, what, got_ok, got_live))
    assert 0x100CF in [w for w, _, _, _ in out]
    assert O.is_live(0x100CF, 208)          # same word, one row higher
    return out


# --------------------------------------------------------------- boot image

def obj_kind(word):
    """What a word is, for the boot figure: character, symbol, cons or NIL."""
    if word == O.NIL:
        return "nil"
    tag = O.tag(word)
    if tag == O.TAG_FIXNUM:
        return "character" if 32 <= (word & 0xFFFF) < 127 else "fixnum"
    if tag == O.TAG_CONS:
        return "cons"
    if tag == O.TAG_SYMBOL:
        return "function" if O.is_function(word) else "symbol"
    return "character" if O.subtag(word) == 0b00 else "other"


def describe(word):
    """A short human decoding, used as a chip label in the figures."""
    try:
        O.check(word)
    except O.InvalidObject:
        return f"refused 0x{word:05X}"
    kind = obj_kind(word)
    if kind == "nil":
        return "NIL"
    if kind == "character":
        code = word & 0xFFFF
        return f"'{chr(code)}'"
    if kind == "fixnum":
        value = O.as_int(word)
        opcode = {code: name for name, code in boot.OPCODES.items()}.get(value)
        return f"op {opcode}" if opcode else str(value)
    if kind == "cons":
        return f"row {O.payload(word)}"
    if kind == "symbol":
        name = _boot_symbols().get(O.payload(word), "?")
        return f"{name}"
    if kind == "function":
        return f"fn {O.payload(word)}"
    return f"0x{word:05X}"


def _boot_symbols():
    if not hasattr(_boot_symbols, "cache"):
        _boot_symbols.cache = {i: n for i, n in enumerate(boot.build_boot().symbols)}
    return _boot_symbols.cache


def boot_rows():
    """The image as 207 rows, 26 owning blocks, and the links between them.

    Row i belongs to exactly one symbol: its name list, then its property
    cells, in table order, because the image is laid down by one bump pointer.
    The only links that are not "next row" are the 26 car pointers from a
    symbol's PLIST cell back to its name list.

    Checked here: the blocks tile the image, every CDR that is itself a cons points at the
    next row, each block's name characters chain into each other and end in NIL, and every
    PLIST chain walked from its symbol's record ends in NIL. Adjacency and termination are
    different claims and the figure makes both.
    """
    img = boot.build_boot()
    owners, start = [], 0
    for i, name in enumerate(img.symbols):
        props = len(boot.SYMBOLS[i][1])
        length = len(name) + 2 + 2 * (1 if props else 0)
        owners.append({"index": i, "name": name, "start": start, "length": length,
                       "props": props})
        start += length
    assert start == img.hp == 207, (start, img.hp)
    assert len(owners) == 26

    rows = []
    for index, word in enumerate(img.heap):
        car, cdr = O.cell_car(word), O.cell_cdr(word)
        rows.append({"row": index, "word": word, "car": car, "cdr": cdr,
                     "car_kind": obj_kind(car), "cdr_kind": obj_kind(cdr),
                     "owner": next(o["index"] for o in owners
                                   if o["start"] <= index < o["start"] + o["length"])})

    arcs, counts = [], {}
    for r in rows:
        counts[r["car_kind"]] = counts.get(r["car_kind"], 0) + 1
        if r["cdr_kind"] == "cons":
            assert O.payload(r["cdr"]) == r["row"] + 1, r        # bump order
        if r["car_kind"] == "cons":
            target = O.payload(r["car"])
            assert target < img.hp, r
            owner = next(o for o in owners if o["index"] == r["owner"])
            assert target == owner["start"], (r, owner)          # back to its name list
            arcs.append({"src": r["row"], "dst": target})

    # The name list and the property list are two lists per symbol, and both are checked:
    # the name characters chain into each other and stop at NIL, and the PLIST chain - which
    # starts at the pointer in the symbol's record and runs by cdr, in the opposite
    # direction to the travelling car links - stops at NIL as well. Adjacency alone says
    # "the next cdr is the next row"; it does not say a list stops, and a block is not a
    # list.
    for o in owners:
        end = o["start"] + len(o["name"])            # one past the last name character
        for r in range(o["start"], end):
            row = rows[r]
            want = O.cons(r + 1) if r + 1 < end else O.NIL
            assert row["cdr"] == want, (o["name"], r, hex(row["cdr"]), hex(want))
        last = rows[o["start"] + o["length"] - 1]
        assert last["cdr_kind"] == "nil", (o["name"], last["row"], hex(last["cdr"]))
    for i, name in enumerate(img.symbols):
        at, steps = O.payload(img.records[i] >> 9), 0
        while True:
            cdr = rows[at]["cdr"]
            if obj_kind(cdr) != "cons":
                assert cdr == O.NIL, (name, hex(cdr), "a list that does not end in NIL")
                break
            at = O.payload(cdr)
            steps += 1
            assert steps < 64, (name, "PLIST chain did not terminate")

    # 119 name characters, 45 indicator or value symbols, 26 name-list pointers,
    # 16 opcode integers and the one empty row that PNAME's record points at
    assert counts == {"character": 119, "symbol": 45, "cons": 26, "nil": 1,
                      "fixnum": 16}, counts
    assert len(arcs) == 26
    assert sum(o["props"] for o in owners) == 18
    assert [o["start"] for o in owners] == sorted(o["start"] for o in owners)
    return {"hp": img.hp, "rows": rows, "owners": owners, "arcs": arcs,
            "car_kinds": counts, "image": img}


def cutaway(name="CAR"):
    """One symbol end to end: its name entry, its record, and its heap cells."""
    data = boot_rows()
    img = data["image"]
    owner = next(o for o in data["owners"] if o["name"] == name)
    entry = img.names[owner["index"]]
    record = img.records[owner["index"]]
    chars = "".join(chr((entry >> (8 * n)) & 0x7F)
                    for n in range((entry >> 128) & 0x1F))
    cells = []
    for row in range(owner["start"], owner["start"] + owner["length"]):
        r = data["rows"][row]
        cells.append(r)
    # the plist chain: start at the PLIST object in the record and follow cdr
    chain, at = [], O.payload(record >> 9)
    while True:
        chain.append(data["rows"][at])
        cdr = data["rows"][at]["cdr"]
        if obj_kind(cdr) != "cons":
            break
        at = O.payload(cdr)
    assert chars == name, (chars, name)
    assert (record & 0x1FF) == owner["index"]
    assert chain and chain[0]["row"] == owner["start"] + owner["length"] - (
        2 + 2 * owner["props"]), chain[0]["row"]
    return {"owner": owner, "entry": entry, "record": record, "chars": chars,
            "cells": cells, "chain": chain, "data": data}


# ------------------------------------------------------------ command atlas

ERR_NAMES = {0: "OK", 1: "HEAP_FULL", 2: "STACK_FULL", 3: "STACK_EMPTY",
             4: "INVALID"}
REGIONS = ("heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf")


def command_sweep():
    """What each command actually does: strobes, captures, pointer moves, errors.

    Sixteen commands are run over seven operand contexts. Strobes are read from
    the machine in EXEC, captures and pointer moves after DONE, and the error set
    is whatever the contexts produced - so "can raise INVALID" is a measurement,
    not a quotation from the table.

    The full-heap and full-stack contexts force hp and sp to their limits instead
    of filling them: the harness already tests that the limits are reachable
    (test_heap_04_exhaustion, test_stk_02_overflow), and filling 3889 rows to
    re-prove it here would cost seconds per figure.
    """
    from amaranth.sim import Simulator
    from lisp15 import m1 as M

    sentinel_q = (1 << 144) - 1
    contexts = [
        ("cons", dict(a=0x10001, b=O.NIL), None),
        ("symbol", dict(a=0x20008, b=O.NIL), None),
        ("invalid", dict(a=0x1F0CF, b=O.NIL), None),
        ("bad b", dict(a=0x10001, b=0x1F0CF), None),
        ("heap full", dict(a=0x10001, b=O.NIL, hp=4096), None),
        ("stack full", dict(a=0x10001, b=O.NIL, sp=512), 5),
        ("stack empty", dict(a=0x10001, b=O.NIL, sp=0), 6),
    ]
    # M1's own table, not every CMD_* in the module: the DUT below is the M1 machine, whose
    # port is four bits wide, so an M2 code passed to it is truncated - 17 becomes 1, and the
    # sweep would report CDR writing the stack.
    cmds = dict(M.M1.COMMANDS)
    out = {name: {"reads": set(), "writes": set(), "q": False, "obj": False,
                  "hp": set(), "sp": set(), "errors": set()}
           for name in cmds}

    for _ctx, forced, first in contexts:
        img = boot.build_boot()
        dut = M.M1(img)
        sim = Simulator(dut)
        sim.add_clock(1e-6)
        order = ([first] if first is not None else []) + [
            c for c in sorted(cmds.values()) if c != first]

        async def bench(ctx):
            ctx.set(dut.start, 0)
            for code in order:
                name = next(n for n, c in cmds.items() if c == code)
                rec = out[name]
                ctx.set(dut.cmd, code)
                ctx.set(dut.a, forced.get("a", 0x10001))
                ctx.set(dut.b, forced.get("b", O.NIL))
                ctx.set(dut.din, 0)
                ctx.set(dut.q, sentinel_q)
                ctx.set(dut.obj, 0)
                if "hp" in forced:
                    ctx.set(dut.hp, forced["hp"])
                if "sp" in forced:
                    ctx.set(dut.sp, forced["sp"])
                await ctx.tick()
                hp0, sp0 = ctx.get(dut.hp), ctx.get(dut.sp)
                ctx.set(dut.start, 1)
                await ctx.tick()
                ctx.set(dut.start, 0)
                # EXEC: the strobes for this command
                for region in REGIONS:
                    reg = getattr(dut, region)
                    if ctx.get(reg.r_en):
                        rec["reads"].add(region)
                    if hasattr(reg, "w_en") and ctx.get(reg.w_en):
                        rec["writes"].add(region)
                await ctx.tick()          # err latched
                rec["errors"].add(ERR_NAMES[ctx.get(dut.err)])
                await ctx.tick()          # capture
                if ctx.get(dut.q) != sentinel_q:
                    rec["q"] = True
                if ctx.get(dut.obj):
                    rec["obj"] = True
                rec["hp"].add(ctx.get(dut.hp) - hp0)
                rec["sp"].add(ctx.get(dut.sp) - sp0)
                await ctx.tick()

        sim.add_testbench(bench)
        sim.run()

    # the region a command's own name promises is the region it strobes
    promised = {
        "READ_HEAP": "heap", "READ_SYM": "syms", "READ_NAME": "names",
        "READ_UCODE": "ucode", "READ_RBUF": "rbuf", "READ_PBUF": "pbuf",
        "READ_STACK": "stack",
    }
    for name, region in promised.items():
        assert out[name]["reads"] == {region}, (name, out[name]["reads"])
        assert not out[name]["writes"], name
    assert out["PUSH"]["writes"] == {"stack"}
    assert out["CONS"]["writes"] == {"heap"}
    assert not out["NOP"]["reads"] and not out["NOP"]["writes"]
    # "touches nothing" is about the outputs too: the sweep records q, obj, hp and sp, so
    # require NOP to hold all four rather than only to assert no strobe
    assert not out["NOP"]["q"] and not out["NOP"]["obj"], out["NOP"]
    assert out["NOP"]["hp"] == {0} and out["NOP"]["sp"] == {0}, out["NOP"]
    assert out["DEREF"]["reads"] == {"heap", "syms"}, out["DEREF"]["reads"]

    for name, rec in out.items():
        rec["moves_hp"] = any(d for d in rec["hp"])
        rec["moves_sp"] = any(d for d in rec["sp"])
        rec["errors"].discard("OK")
        assert rec["hp"] <= {0, 1}, (name, rec["hp"])
        assert rec["sp"] <= {0, 1, -1}, (name, rec["sp"])
    return out


def commands():
    """Code -> name for M1's sixteen, from the machine's own table.

    Scanning the module for CMD_* constants would pick up M2's CAR and CDR on a tree that
    carries both milestones, and this atlas is the M1 figure: `m1-commands.svg` says so on
    its face and its test refuses the M2 names. The M2 panel reads M2's table directly.
    """
    from lisp15 import m1 as M
    return sorted(((code, name) for name, code in M.M1.COMMANDS))
