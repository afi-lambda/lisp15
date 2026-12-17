"""The figures are claims: this checks the claims, and where a claim is about a
position on the page, that position.

What is checked here, in increasing order of cost:

1. the numbers `figures_model` derives are the numbers the figures print;
2. the rule the word plane colours is the rule the RTL implements, word for
   word, over the witness set the plane points at;
3. the labels that used to drift (state names, function word, car and cdr) are
   still the labels the source uses;
4. the places a claim is a place: the trace's shade, its two marker lines and the
   height of the `start` row are read out of the SVG and compared with the
   samples, the legality rows are paired word by word with their decodings and
   dots, and the command table's rows are compared with the sweep.

A figure whose pixels move but whose claims hold is not a bug; a figure whose
claims move is. Between those two, the geometry above is checked because the
drawing made it a claim.
"""

import os
import re
import sys
import xml.etree.ElementTree as ET

import pytest
from amaranth.sim import Simulator

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, os.path.join(ROOT, "src"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import figures_model as F                      # noqa: E402
from lisp15 import boot, objects as O          # noqa: E402
from lisp15.m1 import CMD_CHECK, CMD_DEREF, ERR_OK, M1   # noqa: E402

# the panels under test. LISP15_FIGURE_DIR lets the mutation sweep point these tests at a
# copy of the bytes the gate verified, instead of at whatever the working tree holds.
ARCH = os.environ.get("LISP15_FIGURE_DIR") or os.path.join(ROOT, "docs", "arch")
IMG = boot.build_boot()


def svg(name):
    path = os.path.join(ARCH, name)
    assert os.path.exists(path), f"{name} is missing: run its generator"
    ET.parse(path)                       # well-formed XML or this raises
    return open(path).read()


def command(cmd, a, b=0):
    """Run one command and return what it latched: err, then the captured q."""
    dut = M1(IMG)
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    out = {}

    async def bench(ctx):
        ctx.set(dut.start, 0)
        ctx.set(dut.cmd, cmd)
        ctx.set(dut.a, a)
        ctx.set(dut.b, b)
        await ctx.tick()
        ctx.set(dut.start, 1)
        await ctx.tick()
        ctx.set(dut.start, 0)
        await ctx.tick()
        out["err"] = ctx.get(dut.err)
        await ctx.tick()
        out["q"] = ctx.get(dut.q)

    sim.add_testbench(bench)
    sim.run()
    return out


# ---------------------------------------------------------------- the model

def blocks_from_this_build():
    """Region -> block RAM count, from a netlist this build produced.

    The netlist is a build artifact keyed by the digest of every input, so editing any of
    them - `figures_model.py` included - makes it stale and `measured_blocks` refuses it.
    That is the point of the manifest; here it means the test rebuilds rather than
    asserting against a file that no longer describes the tree.
    """
    import subprocess

    try:
        return F.measured_blocks()
    except AssertionError as exc:
        if "changed since" not in str(exc):
            raise
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    run = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "synth_m1.py")],
                         capture_output=True, text=True, cwd=ROOT, env=env)
    assert run.returncode == 0, run.stderr[-800:]
    return F.measured_blocks()


def test_figure_model_numbers():
    """FIG-01 - the panels print derived numbers
    Claims: region shapes, occupancy and mapped block counts come from the module, the boot image and the netlist
    """
    regions = F.regions()
    assert regions["heap"] == (36, 4096, 207)
    assert regions["syms"] == (36, 512, 26)
    assert regions["names"] == (144, 512, 26)
    blocks = blocks_from_this_build()
    if blocks is not None:                       # needs build/m1_netlist.v
        assert blocks == {"heap": 8, "stack": 3, "names": 2, "syms": 1}


def test_plane_claims():
    """FIG-02 - four totals and one changed word
    Claims: 191808 malformed, 65664 immediate, 4439 dead and 233 live at hp 207; only 0x100CF changes at hp 208
    """
    claims = F.plane_claims()
    assert claims["hp207"] == [191808, 65664, 4439, 233]
    assert claims["hp208"] == [191808, 65664, 4438, 234]
    assert claims["changed"] == 0x100CF


def _synthesis_root(tmp_path):
    """A tree with the same relative layout as this repository, and a fake netlist."""
    import hashlib
    import shutil

    shutil.copytree(os.path.join(ROOT, "src", "lisp15"), tmp_path / "src" / "lisp15")
    os.makedirs(tmp_path / "tools")
    for name in ("synth_m1.py", "figures_model.py"):
        shutil.copy(os.path.join(ROOT, "tools", name), tmp_path / "tools")
    os.makedirs(tmp_path / "build")
    netlist = tmp_path / "build" / "m1_netlist.v"
    netlist.write_text("module top(); endmodule\n")

    def digest(name):
        return hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()

    manifest = {name: digest(name) for name in F.inputs(tmp_path)}
    manifest["build/m1_netlist.v"] = digest("build/m1_netlist.v")
    return netlist, manifest


def test_a_manifest_that_binds_nothing_is_refused(tmp_path):
    """FIG-14 - the netlist is evidence only if the manifest names it and its inputs
    Claims: an empty manifest, one missing a source, one missing the netlist entry, a replaced netlist and an edited source are each refused, while the complete manifest passes
    """
    import json

    netlist, complete = _synthesis_root(tmp_path)
    manifest = tmp_path / "build" / "m1_synth.inputs"

    manifest.write_text("{}")
    with pytest.raises(AssertionError):
        F.verify_provenance(netlist, root=tmp_path)

    for missing in ("src/lisp15/mem.py", "build/m1_netlist.v"):
        part = dict(complete)
        part.pop(missing)
        manifest.write_text(json.dumps(part))
        with pytest.raises(AssertionError):
            F.verify_provenance(netlist, root=tmp_path)

    manifest.write_text(json.dumps(complete))
    assert F.verify_provenance(netlist, root=tmp_path) == complete

    # the same manifest, but the file it vouches for was replaced afterwards
    netlist.write_text("module top(); /* another build */ endmodule\n")
    with pytest.raises(AssertionError, match="changed since"):
        F.verify_provenance(netlist, root=tmp_path)

    # and a source edited after the synthesis makes the manifest stale too. The netlist is
    # restored first, so the diagnostic that fires has to be the source's and not the
    # netlist's - both would otherwise report "changed since".
    netlist.write_text("module top(); endmodule\n")
    manifest.write_text(json.dumps(complete))
    (tmp_path / "src" / "lisp15" / "m1.py").write_text("# edited after the synthesis\n")
    with pytest.raises(AssertionError, match="m1.py"):
        F.verify_provenance(netlist, root=tmp_path)


def test_a_failed_synthesis_publishes_no_manifest(tmp_path):
    """FIG-15 - the manifest describes a synthesis that finished
    Claims: when yosys fails on a tree that already holds an older netlist, tools/synth_m1.py exits non-zero, leaves no netlist behind and writes no manifest - so the old file cannot be stamped with the new inputs
    """
    import shutil
    import subprocess

    shutil.copytree(os.path.join(ROOT, "src", "lisp15"), tmp_path / "src" / "lisp15")
    os.makedirs(tmp_path / "tools")
    for name in ("synth_m1.py", "figures_model.py"):
        shutil.copy(os.path.join(ROOT, "tools", name), tmp_path / "tools")
    # an older netlist and its manifest, whose bytes the failing run must not be able to
    # vouch for, and which it must not leave behind either
    os.makedirs(tmp_path / "build")
    (tmp_path / "build" / "m1_netlist.v").write_text("module top(); /* the old build */ endmodule\n")
    (tmp_path / "build" / "m1_synth.inputs").write_text('{"stale": "manifest"}\n')
    os.makedirs(tmp_path / "bin")
    # amaranth itself shells out to yosys to emit Verilog, so the stub has to serve that
    # call and fail only the synthesis whose output this script publishes
    real = shutil.which("yosys")
    assert real, "these tests need the real yosys for amaranth's own conversion"
    failing = tmp_path / "bin" / "yosys"
    # The failing branch writes to the destination the producer asked for - parsed out of
    # the yosys script, not hard-coded - and records it. A stub that always writes the same
    # path would prove only that the stub ran, not that the producer asked for that path:
    # a producer that wrote the final netlist directly would still pass.
    failing.write_text("#!/bin/sh\n"
                       "set -e\n"                       # a failed write must stop the stub
                       'case "$*" in *synth_ecp5*)\n'
                       '  rest=${*#*write_verilog }\n'
                       '  dest=${rest%%;*}\n'
                       '  echo "module top(); /* partial */ endmodule" > "$dest"\n'
                       '  test -s "$dest"\n'             # the write really happened
                       '  wc -c < "$dest" > build/stub_size\n'
                       '  echo "$dest" > build/stub_dest\n'
                       "  touch build/stub_ran\n"
                       '  echo "fake: synthesis failed" >&2\n'
                       "  exit 1;;\n"
                       "esac\n"
                       f'exec "{real}" "$@"\n')
    failing.chmod(0o755)

    env = dict(os.environ, PATH=f"{tmp_path / 'bin'}:{os.environ['PATH']}",
               PYTHONPATH=str(tmp_path / "src"))
    run = subprocess.run([sys.executable, "tools/synth_m1.py"], cwd=tmp_path, env=env,
                         capture_output=True, text=True)
    assert run.returncode != 0, run.stdout
    assert (tmp_path / "build" / "stub_ran").exists(), "the stub never reached the failure"
    wrote = (tmp_path / "build" / "stub_dest").read_text().strip()
    assert wrote == "build/m1_netlist.v.partial", \
        f"the producer asked yosys to write {wrote}, not a partial file"
    # the stub really wrote: a stub that only records a destination would prove nothing
    # about what a failure after write_verilog leaves behind
    assert int((tmp_path / "build" / "stub_size").read_text().strip()) > 0, \
        "the stub recorded a destination without writing to it"
    assert not (tmp_path / "build" / "m1_netlist.v").exists(), "a failed run left a netlist"
    assert not (tmp_path / "build" / "m1_netlist.v.partial").exists(), \
        "a failed run left its partial output behind"
    assert not (tmp_path / "build" / "m1_synth.inputs").exists(), \
        "a failed run published a manifest claiming it built the netlist"


# ------------------------------------------------------- the model vs the RTL

def test_plane_rule_is_the_rtl_rule():
    """FIG-03 - the plane's colours are the machine's answers
    Claims: CHECK accepts exactly the well formed words and DEREF exactly the live ones that have a row or record to read
    """
    for word, what, ok, live in F.witnesses():
        checked = command(CMD_CHECK, word)
        assert (checked["err"] == ERR_OK) == ok, (hex(word), what, checked)
        if ok:
            assert checked["q"] == 1, (hex(word), what, checked)

        fetched = command(CMD_DEREF, word)
        pointer = ok and live and O.tag(word) in (O.TAG_CONS, O.TAG_SYMBOL)
        assert (fetched["err"] == ERR_OK) == pointer, (hex(word), what, fetched)


def probe(cmd, a=0, b=0, sp=None, q=None):
    """Run one command and sample the strobes it asserts and what it captured."""
    dut = M1(IMG)
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    out = {}

    async def bench(ctx):
        ctx.set(dut.start, 0)
        ctx.set(dut.cmd, cmd)
        ctx.set(dut.a, a)
        ctx.set(dut.b, b)
        if sp is not None:
            ctx.set(dut.sp, sp)
        if q is not None:
            ctx.set(dut.q, q)          # a seed, so "held" and "captured" differ
        await ctx.tick()
        ctx.set(dut.start, 1)
        await ctx.tick()
        ctx.set(dut.start, 0)
        out["stack_r_addr"] = ctx.get(dut.stack.r_addr)
        out["stack_r_en"] = ctx.get(dut.stack.r_en)
        out["heap_r_addr"] = ctx.get(dut.heap.r_addr)
        out["heap_r_en"] = ctx.get(dut.heap.r_en)
        await ctx.tick()
        out["err"] = ctx.get(dut.err)
        await ctx.tick()
        out["q"] = ctx.get(dut.q)
        out["sp"] = ctx.get(dut.sp)

    sim.add_testbench(bench)
    sim.run()
    return out


def test_the_command_table_is_the_machines_behaviour():
    """FIG-16 - the rows of the command table are claims the module keeps
    Claims: each row's region is the region that command strobes, its error list contains every error the contexts produced, READ_STACK reads the row it is given rather than the frame on top, POP reads sp-1, and ATOM answers NIL for a cons and T for other valid objects
    """
    import check_figure_contract as C
    from lisp15.m1 import CMD_ATOM, CMD_POP, CMD_READ_STACK

    sweep = F.command_sweep()
    for code, name in F.commands():
        region, _effect, _capture, listing = C.COMMANDS[code]
        claimed = {part.strip() for part in region.split(",") if part.strip() != "-"}
        measured = sweep[name]["reads"] | sweep[name]["writes"]
        assert claimed == measured, (name, "region", claimed, measured)
        listed = {part.strip() for part in listing.split(",") if part.strip() != "-"}
        # the seven contexts reach every guard this milestone has, so the two sets are
        # equal: a row that lists an error it can never raise is as wrong as one that
        # omits an error it can
        assert sweep[name]["errors"] == listed, (name, "errors", sweep[name]["errors"], listed)

    # the table prints the module's own names: it used to slice four characters off every
    # name as if they all carried a CMD_ prefix, so NOP printed blank and READ_HEAP
    # printed "_HEAP" while the gate still reported the table complete
    import contextlib
    import io
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        C.main()
    printed = buf.getvalue()
    for _code, name in F.commands():
        assert f"  {name} " in printed, ("the table did not print this name", name)

    # a read of the stack reads the row it is handed; the frame on top is POP's business
    read = probe(CMD_READ_STACK, a=5, sp=0)
    assert read["stack_r_en"] == 1 and read["stack_r_addr"] == 5, read
    popped = probe(CMD_POP, a=5, sp=1)
    assert popped["stack_r_en"] == 1 and popped["stack_r_addr"] == 0, popped

    # an empty POP: the wrapped low bits of sp-1, STACK_EMPTY, and q and sp held - all in
    # one transaction, with q seeded so a capture would be visible
    empty = probe(CMD_POP, a=5, sp=0, q=0x12345)
    assert empty["stack_r_en"] == 1 and empty["stack_r_addr"] == 511, empty
    assert empty["err"] == 3, empty                       # STACK_EMPTY
    assert empty["q"] == 0x12345, empty                  # nothing captured
    assert empty["sp"] == 0, empty                       # nothing popped

    # ATOM: NIL for a cons, T for every other valid object
    cons = O.cons(206)                     # a pointer to a live row, not a packed cell
    assert probe(CMD_ATOM, a=cons)["q"] == O.NIL
    assert probe(CMD_ATOM, a=O.NIL)["q"] == O.t()

    # The rows say that, in the words that were wrong. Checking only for the absence of
    # "sp-1" would accept "reads row 0", and checking only for "NIL for a cons" would
    # accept "NIL for a cons, NIL otherwise" - both false, both passing.
    assert C.COMMANDS[CMD_POP][1] == "reads the frame at sp-1", C.COMMANDS[CMD_POP][1]
    assert C.COMMANDS[CMD_POP][2] == "the 90-bit frame, sp-1", C.COMMANDS[CMD_POP][2]
    assert C.COMMANDS[CMD_READ_STACK][1] == "reads row a", C.COMMANDS[CMD_READ_STACK][1]
    assert C.COMMANDS[CMD_READ_STACK][2] == "the 90-bit frame at a", \
        C.COMMANDS[CMD_READ_STACK][2]
    assert C.COMMANDS[CMD_ATOM][2] == "NIL for a cons, T for other valid objects", \
        C.COMMANDS[CMD_ATOM][2]
    # and the table does not present itself as a behavioural check
    text = (C.__doc__ or "") + (C.main.__doc__ or "")
    assert "behaviour" not in text and "inventory" in text


# ------------------------------------------------------- the figures as files

def test_floorplan_prints_derived_numbers():
    """FIG-04 - the plan's numbers are the source's numbers
    Claims: every region's shape except the two buffers, the heap and symbol occupancy footnotes, the block RAM counts the netlist gives, and the hp, frontier and sp labels are the derived values; the buffer shapes are drawn but not asserted here
    """
    text = svg("m1-floorplan.svg")
    regions = F.regions()
    for name, (bits, rows, occ) in regions.items():
        if name in ("rbuf", "pbuf"):
            continue
        assert f"{bits}x{rows}" in text, name          # shape, from the module
    # occupancy is one footnote for the regions that have any, not a header per region:
    # a per-region header was wider than a narrow tower and collided with its neighbour
    assert "207 of 4096 heap rows" in text and "26 of 512" in text
    blocks = blocks_from_this_build()
    if blocks:
        for name, count in blocks.items():
            assert f"{count} DP16KD" in text, name      # from the netlist
    assert "hp = 207" in text
    assert "between 206 and 207" in text                # the frontier is between rows
    assert "sp = 0" in text


def test_wordplane_prints_derived_numbers():
    """FIG-05 - the plane's counts are on the page
    Claims: the four verdict totals, the flipped word and the domain size appear in the figure that claims them
    """
    text = svg("m1-wordplane.svg")
    claims = F.plane_claims()
    for code in (F.LIVE, F.DEAD, F.IMMEDIATE, F.MALFORMED):
        assert str(claims["hp207"][code]) in text, code
    assert "0x100CF" in text
    assert "262144" in text
    # the plane is one pixel per word over 512 x 512, whatever the legend says
    assert text.count("<rect") > 400


def legality_rows():
    """The legality table's rows, each word paired with its own decoding and dots."""
    root = ET.fromstring(svg("m1-legality.svg"))
    words, decodes = {}, {}
    for el in root.iter():
        if not el.tag.endswith("text") or not el.text:
            continue
        y = round(float(el.get("y")))
        if el.text.startswith("0x") and el.get("x") == "40":
            words[int(el.text, 16)] = y
        elif el.get("x") == "150":
            decodes[y] = el.text.strip()
    digits = {}
    for el in root.iter():
        if not el.tag.endswith("text") or not el.text:
            continue
        if el.get("x") in ("490", "600", "730"):
            digits[(int(el.get("x")), round(float(el.get("y"))))] = el.text.strip()
    rows = {}
    for word, y in words.items():
        rows[word] = {"y": y, "decodes": decodes[y]}
    for circle in root.iter("{http://www.w3.org/2000/svg}circle"):
        cx, cy = round(float(circle.get("cx"))), round(float(circle.get("cy")))
        for word, row in rows.items():
            if abs(cy - (row["y"] - 4)) <= 6:
                row[cx] = circle.get("fill")
                row[f"{cx}.digit"] = digits.get((cx, row["y"]))
    return rows


def test_labels_that_used_to_drift():
    """FIG-06 - the labels the review caught are the source's
    Claims: car is low in a cons row, the symbol index is low in a record, a function word has bit 15, and each legality row's decoding belongs to that row's word
    """
    # car is the low half of a cons row, and the field ruler must say so
    fields = F.fields()
    heap = {label: (msb, lsb) for label, msb, lsb, _ in fields["heap"]}
    assert heap["car"] == (17, 0) and heap["cdr"] == (35, 18)
    assert O.make_cell(0x3FFFF, 0) == 0x3FFFF           # car low, checked

    # the symbol record's index is low, the plist in the middle
    syms = {label: (msb, lsb) for label, msb, lsb, _ in fields["syms"]}
    assert syms["idx"][0] < syms["plist"][0] < syms["spare"][0]

    # a function word needs bit 15. The decode is a separate text element from the
    # word, so the check below pairs each row's word with that row's decoding instead
    # of searching the file for the two strings near each other.
    rows = legality_rows()
    assert rows[0x28020]["decodes"].startswith("FUNCTION 32"), rows[0x28020]
    for word, row in rows.items():
        if word in (0x20008, 0x201FF, 0x10000, 0x1F0CF):
            assert "FUNCTION" not in row["decodes"], (hex(word), row["decodes"])


def test_legality_dots_follow_the_verdicts():
    """FIG-L01 - each row's dots are the verdict for the word printed in that row
    Claims: row 207 is 0 in DEREF at hp=207 and 1 at hp=208, symbol 511 is 0 at both tops, a fixnum or a character is 0 at both although it is live, and the CHECK dot is green exactly when objects.check accepts the word; each row is matched to its own printed word rather than to a position
    """
    import render_legality as rl

    # The expected verdicts for all sixteen witness words, written here rather than
    # derived from the renderer: DEREF needs CHECK to pass, a kind with something to read
    # (a cons row, or a symbol that is not a function) and a live pointer at that heap top.
    # word -> (verdict at hp 207, at hp 208, the kind the row must name, the number or
    # character that identifies it). The kind and the number are the row's own facts; how
    # the sentence around them is worded is not pinned, so copy and layout stay free.
    want = {
        0x00000: (0, 0, "FIXNUM", "0"),
        0x0FFFF: (0, 0, "FIXNUM", "-1"),
        0x08000: (0, 0, "FIXNUM", "-32768"),
        0x10000: (1, 1, "CONS", "0"),
        0x100CE: (1, 1, "CONS", "206"),
        0x100CF: (0, 1, "CONS", "207"),
        0x1F0CF: (0, 0, "CONS", "207"),
        0x20000: (1, 1, "SYMBOL", "0"),
        0x20008: (1, 1, "SYMBOL", "8"),
        0x201FF: (0, 0, "SYMBOL", "511"),
        0x20200: (0, 0, "SYMBOL", "512"),
        0x28020: (0, 0, "FUNCTION", "32"),
        0x28040: (0, 0, "FUNCTION", "64"),
        0x30041: (0, 0, "CHARACTER", "A"),
        0x30080: (0, 0, "CHARACTER", "128"),
        0x34000: (0, 0, "SPECIAL", ""),
    }
    GREEN, FALSE_RED = "#15803d", "#b91c1c"

    rows = legality_rows()        # word -> {y, decodes, dot colour and digit by x}

    assert 0x100CF in rows and 0x201FF in rows, "the two reviewed words must be drawn"
    assert set(rows) == set(want), (sorted(rows), sorted(want))
    for word, (at207, at208, kind, ident) in want.items():
        row = rows[word]
        # the decoding printed on the row is that row's own: blanking it, shifting it up a
        # row, or swapping two rows' words all fail here
        assert row["decodes"].startswith(kind), (hex(word), row["decodes"])
        assert ident in row["decodes"], (hex(word), row["decodes"], ident)
        for column, verdict in ((600, at207), (730, at208)):
            # the disc and the digit printed inside it are one claim: reversing the digits
            # while leaving the fills alone has to fail here
            assert (row[column] == GREEN) == bool(verdict), (hex(word), column, row[column])
            assert row[f"{column}.digit"] == ("1" if verdict else "0"), \
                (hex(word), column, row[f"{column}.digit"])
        # the CHECK dot is the predicate's answer, not a filled circle that means nothing
        try:
            O.check(word)
            checked = True
        except O.InvalidObject:
            checked = False
        assert (row[490] == GREEN) == checked, (hex(word), "CHECK dot", row[490])
        assert row["490.digit"] == ("1" if checked else "0"), (hex(word), "CHECK digit")

    # and the labels really are distinct, so a swapped pair cannot pass
    assert len({row["y"] for row in rows.values()}) == len(rows)

    # the two DEREF columns are bound to their headings: swapping the headings while the
    # dots keep their x would tell the reader the boundary verdict backwards
    headings = {float(el.get("x")): (el.text or "").strip()
                for el in ET.fromstring(svg("m1-legality.svg")).iter()
                if el.tag.endswith("text") and el.get("x") in ("560", "690")}
    assert f"hp {rl.HP}" in headings[560.0], headings
    assert f"hp {rl.HP + 1}" in headings[690.0], headings

    # a refusal is drawn in the false colour, not left unfilled: "not green" would accept
    # fill="none", which draws nothing at all
    fills = {el.get("fill") for el in ET.fromstring(svg("m1-legality.svg")).iter()
             if el.tag.endswith("circle")}
    assert fills == {GREEN, FALSE_RED}, fills


def test_the_legality_checks_fail_when_liveness_is_wrong():
    """FIG-17 - the appendix's assertions are not decorative
    Claims: the legality rows pass against the module's own liveness predicate, and fail when that predicate answers a malformed word or ignores the heap top - the two failure modes the old masked assertion could not see
    """
    import render_legality as rl

    rows = [rl.row_of(w, what, ok, live) for w, what, ok, live in F.witnesses()]
    rl.claims(rows)                                   # the module's predicate agrees

    def answers_malformed(word, hp):
        """Correct everywhere except that it answers malformed words instead of raising.

        It has to delegate on valid input: a mutant that simply returns True fails on the
        well formed but dead boundary word first, and would pass this test without ever
        reaching the defect it is named for.
        """
        try:
            return O.is_live(word, hp)
        except O.InvalidObject:
            return True

    with pytest.raises(AssertionError, match="CHECK refuses"):
        rl.claims(rows, live=answers_malformed)

    def ignores_the_heap_top(word, hp):
        return O.is_live(word, 1 << 20)               # 0x100CF reads live at hp 207

    with pytest.raises(AssertionError, match="live at hp"):
        rl.claims(rows, live=ignores_the_heap_top)

    def answers_malformed_above_only(word, hp):
        """Correct on malformed words at the boot top, wrong at the next one."""
        try:
            return O.is_live(word, hp)
        except O.InvalidObject:
            if hp == rl.HP:
                raise                     # correct at the boot top
            return True                   # silently answers above it

    with pytest.raises(AssertionError, match=f"hp {rl.HP + 1}"):
        rl.claims(rows, live=answers_malformed_above_only)


def test_boot_image_claims():
    """FIG-07 - the image is 26 owned blocks laid down by one bump pointer
    Claims: blocks tile 0..206, every cdr that is a cons points at the next row, each block's name characters chain and end in NIL, all 26 travelling links point at a name list, and CAR decodes end to end
    """
    data = F.boot_rows()
    assert data["hp"] == 207
    owners = data["owners"]
    assert len(owners) == 26
    at = 0
    for o in owners:                      # contiguous, in table order, no gaps
        assert o["start"] == at, o
        at += o["length"]
    assert at == data["hp"]
    # every cdr that is a cons points at the next row: one bump pointer, no patch-ups
    for r in data["rows"]:
        if r["cdr_kind"] == "cons":
            assert O.payload(r["cdr"]) == r["row"] + 1
    # the only travelling links are the 26 car pointers to a name-list head
    assert len(data["arcs"]) == 26
    for arc in data["arcs"]:
        owner = next(o for o in owners if o["start"] == arc["dst"])
        assert owner["start"] < arc["src"] < owner["start"] + owner["length"]
    for o in owners:                        # each name list chains and stops at NIL
        end = o["start"] + len(o["name"])
        for r in range(o["start"], end):
            row = data["rows"][r]
            want = O.cons(r + 1) if r + 1 < end else O.NIL
            assert row["cdr"] == want, (o["name"], r, hex(row["cdr"]))
    assert data["car_kinds"] == {"character": 119, "symbol": 45, "cons": 26,
                                 "fixnum": 16, "nil": 1}
    assert sum(data["car_kinds"].values()) == 207

    car = F.cutaway("CAR")
    assert car["chars"] == "CAR"
    assert car["record"] & 0x1FF == car["owner"]["index"] == 8
    assert [r["row"] for r in car["chain"]] == [55, 56, 57, 58]
    assert [F.describe(r["car"]) for r in car["chain"]] == ["PNAME", "row 52",
                                                            "SUBR", "op CAR"]
    assert [F.describe(r["cdr"]) for r in car["chain"]] == ["row 56", "row 57",
                                                            "row 58", "NIL"]


def test_bootimage_prints_derived_numbers():
    """FIG-08 - the panel states the numbers it derives
    Claims: the 207-row total, the five cell counts, the 26 blocks and CAR's rows are on the page
    """
    text = svg("m1-bootimage.svg")
    data = F.boot_rows()
    for kind, n in data["car_kinds"].items():
        assert f"{n} x" in text, kind
    assert "207 rows in all" in text
    assert "row 52" in text and "row 58" in text
    assert "26 blocks" in text
    assert "expanded below" in text


# ------------------------------------------------------- the three-clock panel

def test_command_panel_claims():
    """FIG-09 - one command, three clocks, with the refusal leaving three things alone
    Claims: the strobe writes hp in EXEC, DONE returns 0x100CF and moves hp, the refused lane writes nothing and keeps the object it had, and a read's data lands only in DONE
    """
    import render_command as rc

    # the lane starts from values that cannot be mistaken for a capture, so "held" and
    # "written on this edge" are different pictures
    sent_q, sent_obj = rc.SENTINEL_Q, rc.SENTINEL_OBJ

    ok = rc.run(rc.CMD_CONS, rc.NIL, rc.NIL)
    assert ok[2]["w_en"] == 1 and ok[2]["w_addr"] == 207
    assert ok[2]["w_data"] == O.make_cell(rc.NIL, rc.NIL)
    assert [s["obj"] for s in ok[1:4]] == [sent_obj] * 3, "obj must be held, not written early"
    assert ok[3]["err"] == 0 and ok[3]["done"] == 0        # err settled before done
    assert ok[4]["obj"] == 0x100CF and ok[4]["hp"] == 208 and ok[4]["done"] == 1

    no = rc.run(rc.CMD_CONS, rc.CONS_RESERVED, rc.NIL)
    assert no[2]["w_en"] == 0                              # no write strobe
    assert no[3]["err"] == 4
    assert [s["obj"] for s in no[1:5]] == [sent_obj] * 4, "the refusal keeps the object"
    assert no[4]["hp"] == 207                              # nothing moved

    rd = rc.run(rc.CMD_READ_HEAP, rc.READ_ROW)
    assert rd[2]["r_en"] == 1 and rd[2]["r_addr"] == rc.READ_ROW
    # the row lands on the completion edge and not one edge earlier
    assert [s["q"] for s in rd[1:4]] == [sent_q] * 3, "q must still hold the old value in EXEC"
    assert rd[4]["q"] == IMG.heap[rc.READ_ROW]             # data arrives one edge late
    assert rd[4]["done"] == 1 and rd[3]["done"] == 0

    # the latch is the edge leaving IDLE, which is what the frame subtitle now says
    assert "leaving IDLE" in rc.FRAMES[0][1] and "latch" not in rc.FRAMES[1][1].lower()


def test_command_panel_prints_derived_values():
    """FIG-10 - the panel prints the values it sampled
    Claims: the object, the heap tops, the error, the read address and the refused word appear in the figure, and the refused lane's object is named as unchanged rather than as a value it never held
    """
    text = svg("m1-command.svg")
    for needle in ("0x100CF", "hp 207 \u2192 208", "hp 207 \u2192 207", "err 4",
                   "address 206", "0x1F0CF", "q = 0x80000000F", "obj unchanged"):
        assert needle in text, needle


# ------------------------------------------------------------ command atlas

def test_command_sweep_claims():
    """FIG-11 - the atlas is a measurement, and it comes out as the module says
    Claims: two commands write, nine read, DEREF reads both pointer regions, five decide without memory, and the error sets are the ones the guards imply
    """
    sweep = F.command_sweep()
    assert sorted(n for n, r in sweep.items() if r["writes"]) == ["CONS", "PUSH"]
    assert len([n for n, r in sweep.items() if r["reads"]]) == 9
    assert sweep["DEREF"]["reads"] == {"heap", "syms"}
    assert sweep["POP"]["reads"] == {"stack"}
    for name in ("CHECK", "ATOM", "NULL", "EQ"):
        assert not sweep[name]["reads"] and not sweep[name]["writes"]
        assert sweep[name]["q"] and sweep[name]["errors"] == {"INVALID"}
    assert sweep["NOP"]["errors"] == set()
    assert sweep["CONS"]["errors"] == {"HEAP_FULL", "INVALID"}
    assert sweep["PUSH"]["errors"] == {"STACK_FULL"}
    assert sweep["POP"]["errors"] == {"STACK_EMPTY"}
    assert sweep["CONS"]["obj"] and sweep["CONS"]["moves_hp"]
    assert sweep["PUSH"]["moves_sp"] and sweep["POP"]["moves_sp"]


def test_atlas_prints_the_sweep():
    """FIG-12 - every name is on the page, and the counts are the measured ones
    Claims: all sixteen names appear, the derived read and write band counts appear, the four error names appear, and no M2 command name appears because this is the M1 figure
    """
    text = svg("m1-commands.svg")
    sweep = F.command_sweep()
    for _code, name in F.commands():
        assert name in text, name
    # the atlas is pinned to M1's own list: a fourth row appearing here would be a
    # figure claiming a milestone that is not built
    assert len(F.commands()) == 16
    for m2_only in ("CAR =", "CDR =", ">CAR<", ">CDR<"):
        assert m2_only not in text, m2_only
    n_read = sum(1 for r in sweep.values() if r["reads"])
    n_write = sum(1 for r in sweep.values() if r["writes"])
    assert f"{n_read} read" in text
    assert f"{n_write} write" in text
    for err in ("Heap Full", "Stack Full", "Stack Empty", "Invalid"):
        assert err in text, err
    assert text.count("<rect") >= 16 * 8        # one cell box and seven regions each


def test_trace_markers_sit_on_the_sampled_events():
    """FIG-13 - the trace's markers are on the events the samples show
    Claims: the capture marker labels the edge entering the period where done first reads 1, the strobe label sits over the period where w_en is 1, the error marker on the period where err first reads non-zero, the request is visible as start high, and the refused lane is marked as strobing nothing
    """
    import render_traces as rt

    ok = rt.run(rt.CMD_CONS, rt.NIL, rt.NIL)
    no = rt.run(rt.CMD_CONS, rt.CONS_RESERVED, rt.NIL)
    step = (rt.X1 - rt.X0) / len(rt.PHASES)

    # the period indices come from the machine, the x coordinates from the drawing
    done_i = next(i for i, s in enumerate(ok) if s["done"])
    done_no = next(i for i, s in enumerate(no) if s["done"])
    strobe_i = next(i for i, s in enumerate(ok) if s["w_en"])
    err_i = next(i for i, s in enumerate(no) if s["err"])
    assert strobe_i == 2 and done_i == 4, (strobe_i, done_i)
    assert no[err_i]["done"] == 0 and done_no == done_i, (err_i, done_no)
    assert not any(s["w_en"] for s in no), "the refused lane must not strobe"
    # the request is on the page only if a sample holds start high
    assert ok[2]["start"] == 1, ok[2]
    assert rt.STATES[ok[2]["state"]] == "EXEC"

    root = ET.fromstring(svg("m1-traces.svg"))
    where = {}
    for el in root.iter():
        if el.tag.endswith("text") and el.text:
            where.setdefault(el.text.strip(), []).append(
                (float(el.get("x")), float(el.get("y"))))

    def only(label):
        hits = where.get(label, [])
        assert len(hits) == 1, (label, hits)
        return hits[0]

    # one capture marker per lane, both on the edge entering the period done is high in
    caps = where.get("capture edge", [])
    assert len(caps) == 2, caps
    for x, _ in caps:
        assert abs(x - (rt.X0 + done_i * step + 6)) < 1.0, (x, done_i)
    x, _ = only("err latched here")
    assert abs(x - (rt.X0 + err_i * step - 6)) < 1.0, (x, err_i)
    x, _ = only("strobes")
    assert abs(x - (rt.X0 + strobe_i * step + step / 2)) < 1.0, (x, strobe_i)
    x, _ = only("no strobe")
    assert abs(x - (rt.X0 + strobe_i * step + step / 2)) < 1.0, (x, strobe_i)
    _, y = only("done rises; obj and hp capture")
    _, y_refused = only("done rises; nothing captured")
    assert 130 < y < 470 < y_refused, (y, y_refused)

    # the drawing, not only the words: the shade covers the strobing period in the lane
    # that strobes and is absent in the lane that does not, both marker lines stand on
    # their own edges, and the start row is drawn high in the EXEC period
    svg_root = ET.fromstring(svg("m1-traces.svg"))
    ns = "{http://www.w3.org/2000/svg}"
    accepted, refused = rt.LANE_TOPS

    def bounds(top):
        """The vertical extent the trace's own geometry gives one lane."""
        last_row = top + 72 + 6 * rt.ROW
        return top + 40, last_row + 12

    shades = [(float(el.get("x")), float(el.get("y")), float(el.get("width")),
               float(el.get("height")))
              for el in svg_root.iter(ns + "rect")
              if el.get("fill") == "#fff7ed" and el.get("stroke") == "none"]
    assert len(shades) == 1, shades
    sx, sy, sw, sh = shades[0]
    shade_top, shade_bottom = bounds(accepted)
    assert abs(sx - (rt.X0 + strobe_i * step)) < 1.0 and abs(sw - step) < 1.0, shades
    # the shade belongs to the lane that strobes, and covers that lane's rows exactly:
    # moving it into the refused lane, or shortening it, has to fail here
    assert abs(sy - shade_top) < 1.0 and abs(sh - (shade_bottom - shade_top)) < 1.0, shades
    assert sy > accepted and sy + sh < refused, shades

    dashes = [(float(el.get("x1")), float(el.get("y1")), float(el.get("x2")),
               float(el.get("y2")), el.get("stroke"))
              for el in svg_root.iter(ns + "line") if el.get("stroke-dasharray")]
    for top in (accepted, refused):
        top_edge, bottom_edge = bounds(top)
        hits = [d for d in dashes if abs(d[1] - top_edge) < 0.5]
        assert len(hits) == (2 if top == refused else 1), (top, hits)
        for x1, _y1, x2, y2, _c in hits:                 # vertical, and spanning the lane
            assert abs(x2 - x1) < 0.5 and abs(y2 - bottom_edge) < 0.5, (top, x1, x2, y2)
        assert any(abs(h[0] - (rt.X0 + done_i * step)) < 1.0 for h in hits), (top, hits)
        if top == refused:
            assert any(abs(h[0] - (rt.X0 + err_i * step)) < 1.0 and h[4] == "#b91c1c"
                       for h in hits), hits

    # the waveform itself: the high segment of the start row must span the EXEC period,
    # so flattening the line while leaving the dots cannot pass
    segments = [(float(el.get("x1")), float(el.get("y1")), float(el.get("x2")),
                 float(el.get("y2"))) for el in svg_root.iter(ns + "line")]
    for top in (accepted, refused):
        base = top + 72
        want = (rt.X0 + strobe_i * step + 2, base - 10, rt.X0 + (strobe_i + 1) * step - 2,
                base - 10)
        assert any(abs(a - want[0]) < 1 and abs(b - want[1]) < 1 and abs(c - want[2]) < 1
                   and abs(d - want[3]) < 1 for a, b, c, d in segments), (top, want)

    # Every word on the page belongs to a band: the header ruler above the first lane, one
    # of the two lanes, or the footer below the second. A lane label moved into the other
    # lane, into the header or into the footer then fails wherever it lands; the earlier
    # "within 400 px of a lane" version let a label move 350 px and still pass.
    bands = {"header": (0.0, 110.0),
             "accepted": (float(accepted), accepted + 340.0),
             "refused": (float(refused), refused + 330.0),
             "footer": (815.0, 900.0)}

    def band_of(y):
        return next((name for name, (lo, hi) in bands.items() if lo <= y <= hi), None)

    for el in svg_root.iter(ns + "text"):
        text = (el.text or "").strip()
        if not text:
            continue
        band = band_of(float(el.get("y")))
        assert band is not None, f"{text!r} is drawn between the bands"

    # and every label that makes a claim is in the lane that makes it
    for label, band in (("strobes", "accepted"), ("no strobe", "refused"),
                        ("err latched here", "refused"),
                        ("done rises; obj and hp capture", "accepted"),
                        ("done rises; nothing captured", "refused")):
        assert band_of(where[label][0][1]) == band, (label, where[label])
    # one capture-edge label per lane; which of the two comes first in the file is not a
    # property of the drawing
    assert {band_of(y) for _, y in where["capture edge"]} == {"accepted", "refused"}, \
        where["capture edge"]

    # the strobe row itself: high segments in the accepted lane at exactly the periods
    # w_en read 1, and none at all in the refused lane. Flattening the waveform while
    # leaving the shade and its label in place passes every check above.
    horizontal = [(float(el.get("x1")), float(el.get("y1")), float(el.get("x2")))
                  for el in svg_root.iter(ns + "line")
                  if abs(float(el.get("y1")) - float(el.get("y2"))) < 0.5]
    for top, strobes in ((accepted, {strobe_i}), (refused, set())):
        row_y = top + 72 + rt.ROW - 10          # heap.w_en is the second row, high level
        drawn = {round((x1 - (rt.X0 + 2)) / step)
                 for x1, y, _ in horizontal
                 if abs(y - row_y) < 0.5 and abs((x1 - rt.X0) % step - 2) < 1.0}
        assert drawn == strobes, (top, sorted(drawn), sorted(strobes))

    for label in ("done rises; obj and hp capture", "done rises; nothing captured"):
        x, _ = only(label)
        assert abs(x - (rt.X0 + done_i * step + 6)) < 1.0, (label, x)

    dots = [(round(float(el.get("cx"))), round(float(el.get("cy"))))
            for el in svg_root.iter(ns + "circle")]
    for base in (top + 72 for top in rt.LANE_TOPS):
        high = {x for x, y in dots if abs(y - (base - 10)) <= 1}
        low = {x for x, y in dots if abs(y - (base + 10)) <= 1}
        exec_x = round(rt.X0 + strobe_i * step + 2)
        idle_x = round(rt.X0 + 2)
        assert exec_x in high and exec_x not in low, \
            f"start is not drawn high in the EXEC period at y {base}: {sorted(high)}"
        assert idle_x in low and idle_x not in high, \
            f"start is drawn high while idle at y {base}"


def test_m3_panel_prints_its_claims():
    """FIG-18 - the M3 panel prints the fixture table's values
    Claims: the M3 panel states implemented with board 22/22, the intern fixture's q 0x2001A / hp 210 / S 27 / record 0x201a01a / plist 0x100d0, rows 207..209, insert hp 209, replace one heap write on row 208, and guard errors 7, 4 before 7 and 6 before 1
    """
    import json
    root = ET.fromstring(svg("m3-symbols.svg"))
    ns = "{http://www.w3.org/2000/svg}"
    words = " ".join((el.text or "") for el in root.iter(ns + "text"))
    with open(os.path.join(ROOT, "docs", "m3", "m3-fixtures.json")) as f:
        table = json.load(f)
    by = {fx["id"]: fx for fx in table["fixtures"]}
    q = by["M3SIM-03"]["cases"][0]["q"]
    assert q == "0x2001A"
    for needle in ("M3 — symbols and properties", "status: implemented",
                   "board 22/22 (docs/m3/M3-HARDWARE.md)", "q = " + q, "hp 210, S 27", "0x201a01a",
                   "0x100d0", "rows 207, 208", "hp 209",
                   "one heap write on row 208", "err 7", "err 4 before err 7",
                   "INTERN miss at S=512 -> err 6 before heap err 1",
                   "present NIL -> 0x60000; miss -> 0x20000",
                   "16 DP16KD", "0 TRELLIS_DPR16X4 (names/syms block RAM)",
                   "Board 22/22 checks (docs/m3/M3-HARDWARE.md)"):
        assert needle in words, needle
    # the mutation sweep breaks the hp/S claim and this test must notice
    assert "hp 211" not in words
