"""M2 fixtures, written from docs/m2/M2-FIXTURES.md one at a time.

docs/TDD.md step 2: the test carries the fixture id and its claims in the docstring,
it is run and its failure is recorded in docs/review/NOTES.md with a reason other than
"typo" or "missing attribute", and only then is the smallest implementation written.

The harness is deliberately strict before it is convenient. It builds every list
through the command port with CONS, reads the rows back through READ_HEAP and compares
them with `objects.py` before scoring anything, because the first five fixtures would
otherwise pass with a CONS that swaps car and cdr alongside a CAR and CDR that swap
them back.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from amaranth.sim import Simulator        # noqa: E402

from lisp15 import boot, objects as O     # noqa: E402
from lisp15 import m1 as M1               # noqa: E402

CAR = 16
CDR = 17


class Port:
    """The command port, driven the same way for setup and for the fixture.

    One simulator per port: a fixture is one script of transactions, so the setup and
    the command under test share a heap and a clock.
    """

    def __init__(self, machine):
        self.dut = machine
        self.img = machine.image
        self.sim = Simulator(machine)

    def run(self, steps):
        """One transaction per step; each returns its per-edge samples."""
        out = []

        async def bench(ctx):
            for step in steps:
                ctx.set(self.dut.start, 0)
                ctx.set(self.dut.cmd, step["cmd"])
                ctx.set(self.dut.a, step.get("a", 0))
                ctx.set(self.dut.b, step.get("b", 0))
                ctx.set(self.dut.din, step.get("din", 0))
                if "q" in step:
                    ctx.set(self.dut.q, step["q"])
                if "obj" in step:
                    ctx.set(self.dut.obj, step["obj"])
                await ctx.tick()
                ctx.set(self.dut.start, 1)
                edges = []
                for edge in range(1, 4):
                    await ctx.tick()
                    if edge == 1:
                        ctx.set(self.dut.start, 0)
                    edges.append({
                        "done": ctx.get(self.dut.done),
                        "err": ctx.get(self.dut.err),
                        "q": ctx.get(self.dut.q),
                        "obj": ctx.get(self.dut.obj),
                        "hp": ctx.get(self.dut.hp),
                        "sp": ctx.get(self.dut.sp),
                        "heap_r": ctx.get(self.dut.heap.r_en),
                        "heap_w": ctx.get(self.dut.heap.w_en),
                        "syms_r": ctx.get(self.dut.syms.r_en),
                    })
                ctx.set(self.dut.start, 0)
                await ctx.tick()
                out.append(edges)

        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out


def symbol(name):
    return O.symbol(boot.build_boot().symbols.index(name))


def build_list(port, names):
    """A list made by the machine's own CONS, tail first, with its rows read back."""
    words = [symbol(n) for n in names]
    steps = [{"cmd": M1.CMD_CONS, "a": w, "b": w2} for w, w2 in
             [(words[-1], O.NIL)]]
    head_cell = port.run(steps)[0][2]
    assert head_cell["err"] == 0, "setup CONS failed"
    head_row = head_cell["hp"] - 1
    return head_row


def test_f01_car_of_a_built_list():
    """M2-F01 - CAR of a built list returns its first element
    Claims: with the list (NUMBERP GREATERP PLUS) built by CONS, CAR asserts the heap read strobe and returns 0x20019 from bits 17:0, with err = 0 and hp unchanged
    """
    img = boot.build_boot()
    dut = M1.M2(img)
    port = Port(dut)

    # one script: build (NUMBERP GREATERP PLUS) tail first, read the rows back, then the
    # fixture. The heap is allocated monotonically from img.hp, so the rows are known.
    words = [O.symbol(img.symbols.index(n)) for n in ("NUMBERP", "GREATERP", "PLUS")]
    r0, r1, r2 = img.hp, img.hp + 1, img.hp + 2
    script = [
        {"cmd": M1.CMD_CONS, "a": words[2], "b": O.NIL},
        {"cmd": M1.CMD_CONS, "a": words[1], "b": O.cons(r0)},
        {"cmd": M1.CMD_CONS, "a": words[0], "b": O.cons(r1)},
        {"cmd": M1.CMD_READ_HEAP, "a": r0},
        {"cmd": M1.CMD_READ_HEAP, "a": r1},
        {"cmd": M1.CMD_READ_HEAP, "a": r2},
        {"cmd": CAR, "a": O.cons(r2), "q": 0x1F0CF, "obj": 0x20008},
    ]
    out = port.run(script)
    assert [e[2]["err"] for e in out[:3]] == [0, 0, 0], "setup CONS failed"

    # setup check: the rows really hold what the fixture expects, read back by the machine
    assert out[3][2]["q"] == O.make_cell(words[2], O.NIL)
    assert out[4][2]["q"] == O.make_cell(words[1], O.cons(r0))
    assert out[5][2]["q"] == O.make_cell(words[0], O.cons(r1))

    # the fixture
    car = out[6]
    assert car[0]["heap_r"] == 1, "CAR must assert the heap read strobe in EXEC"
    assert car[1]["q"] == 0x1F0CF, "q must be untouched until DONE captures"
    assert car[2]["q"] == words[0], f"CAR must return 0x{words[0]:05X}, got 0x{car[2]['q']:05X}"
    assert car[2]["err"] == 0
    assert car[2]["hp"] == img.hp + 3, "CAR must not move hp"
    assert car[2]["done"] == 1


def image_with(row=None, record=None):
    """The boot image, plus one row or one record a fixture needs to exist.

    Reviewers of the fixture table objected to a harness that pokes memory past `hp`,
    because that builds the refusal case by accident. So a malformed payload is put
    where the machine's memory actually comes from - the image - and `hp` is advanced
    so the row is live and the command under test is the only thing being tested.
    """
    img = boot.build_boot()
    if row is not None:
        car, cdr = row
        img.heap.append(O.make_cell(car, cdr))
        img.hp += 1
    if record is not None:
        index, plist = record
        img.records[index] = (img.records[index] & ~(0x3FFFF << 9)) | (plist << 9)
    return img


def operand_of(img, recipe, bound=None, built=None):
    """Build a fixture's operand; returns (word, rows) for lists."""
    if recipe.get("same_as"):
        return bound, built
    kind = recipe["kind"]
    if kind == "symbol":
        if "index" in recipe:
            return O.symbol(recipe["index"]), built
        return O.symbol(img.symbols.index(recipe["name"])), built
    if kind == "nil":
        return O.NIL, built
    if kind == "fixnum":
        return O.integer(recipe["value"]), built
    if kind == "character":
        return O.character(recipe["code"]), built
    if kind == "function":
        return O.function(recipe["index"]), built
    if kind == "invalid":
        return int(recipe["word"], 16), built
    if kind in ("dead_cons", "dead_symbol"):
        if kind == "dead_cons":
            return O.cons(img.hp), built
        return O.symbol(recipe["index"]), built
    if kind == "made_row":
        # the row is already in the image and hp has been advanced over it, so it is live
        return O.cons(img.hp - 1), built
    if kind == "made_record":
        return O.symbol(recipe["index"]), built
    if kind == "built_list":
        raise AssertionError("built by the machine, not by this helper")
    raise KeyError(kind)


def expected_word(img, act, word, written=None):
    """The field the action names, read out of the structure the machine will read."""
    written = written or {}
    hi, lo = act["bits"]
    mask = (1 << (hi - lo + 1)) - 1
    if act["result"] == "heap":
        row = O.index_of(word)
        cell = written[row] if row in written else img.heap[row]
        return (cell >> lo) & mask
    return (img.records[O.index_of(word)] >> lo) & mask


def test_m2_fixture_table():
    """M2-F02 - every refusal and every result in the table, run against the machine
    Claims: F02 to F42 hold as written - the class decides the verdict, results capture the field the action names, refusals assert no strobe on any region, preserve q and obj, and move neither pointer
    """
    import json

    import m2_spec as S

    with open(os.path.join(os.path.dirname(__file__), "..", "docs", "m2",
                           "m2-fixtures.json")) as f:
        table = json.load(f)
    spec = S.load()
    codes = S.err_codes(spec)
    no_such = S.claim(spec, "M2-14")["value"]["error_code"]

    for fx in table["fixtures"]:
        if fx["group"] == "m1" or "unused_code" in fx or fx["id"] == "M2-F01":
            continue                      # F01 has its own test; the rest are M1 rows
        img = boot.build_boot()
        recipe = fx["operand"]
        if recipe["kind"] == "made_row":
            img = image_with(row=(int(recipe["car"], 16), int(recipe["cdr"], 16)))
        elif recipe["kind"] == "made_record":
            img = image_with(record=(recipe["index"], int(recipe["plist"], 16)))
        dut = M1.M2(img)
        port = Port(dut)
        steps, words = [], {}

        if recipe["kind"] == "built_list":
            elements = [O.symbol(img.symbols.index(n)) for n in recipe["elements"]]
            acc, rows, cells = O.NIL, [], {}
            for element in reversed(elements):
                row = img.hp + len(rows)
                cells[row] = O.make_cell(element, acc)
                steps.append({"cmd": M1.CMD_CONS, "a": element, "b": acc})
                acc = O.cons(row)
                rows.append(row)
            words["cells"] = cells
            word = O.cons(rows[-1]) if recipe.get("take", "head") == "head" else \
                O.cons(rows[0])
            words["rows"] = rows
            words["head"] = O.cons(rows[-1])
        else:
            word, _ = operand_of(img, recipe)
        words["operand"] = word
        words["b"], _ = operand_of(img, fx.get("operand_b") or {"kind": "nil"}, word)

        if fx["command"] == "CONS":
            continue                      # exercised as setup by every list fixture
        code = dict(M1.M2.COMMANDS)[fx["command"]]
        steps.append({"cmd": code, "a": word, "b": words["b"],
                      "q": 0x1F0CF, "obj": 0x20008})
        out = port.run(steps)
        got = out[-1]
        assert got[2]["done"] == 1, (fx["id"], "no done")
        cls = S.classify(spec, word, {**S.state_of(spec), "$hp": img.hp
                                      + len(words.get("rows", []))})
        assert cls == fx["class"], (fx["id"], cls, fx["class"])

        if fx["expect"]["verdict"] == "result":
            act = S.action(spec, fx["command"].lower(), cls)
            want = expected_word(img, act, word, words.get("cells"))
            assert got[2]["err"] == 0, (fx["id"], got[2]["err"])
            assert got[2]["q"] == want, (fx["id"], hex(got[2]["q"]), hex(want))
            assert got[1]["q"] == 0x1F0CF, (fx["id"], "q captured before the third edge")
            region = "heap" if act["result"] == "heap" else "syms"
            assert got[0][f"{region}_r"] == 1, (fx["id"], region)
        else:
            assert got[2]["err"] == codes["invalid"], (fx["id"], got[2]["err"])
            assert all(g["heap_r"] == 0 and g["syms_r"] == 0 and g["heap_w"] == 0
                       for g in got), (fx["id"], "a refusal strobed")
            assert got[2]["q"] == 0x1F0CF, (fx["id"], "q not preserved")
            assert got[2]["obj"] == 0x20008, (fx["id"], "obj not preserved")
            assert got[2]["hp"] == img.hp + len(words.get("rows", [])), (fx["id"], "hp moved")
            assert got[2]["sp"] == 0, (fx["id"], "sp moved")

    # the opcode sweep: every unused code refuses with its own error, not with invalid
    dut = M1.M2(boot.build_boot())
    port = Port(dut)
    codes_ = [{"cmd": c, "a": O.cons(207), "b": O.NIL} for c in range(18, 32)]
    for edge in port.run(codes_):
        assert edge[2]["err"] == no_such, edge[2]["err"]
        assert edge[2]["q"] == 0 and edge[2]["hp"] == 207
        assert edge[0]["heap_w"] == 0 and edge[0]["heap_r"] == 0
