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


@pytest.mark.xfail(strict=True, reason="M2-F01 red: CAR is not implemented and the port is "
                                       "four bits wide; see docs/review/NOTES.md")
def test_f01_car_of_a_built_list():
    """M2-F01 - CAR of a built list returns its first element
    Claims: with the list (NUMBERP GREATERP PLUS) built by CONS, CAR asserts the heap read strobe and returns 0x20019 from bits 17:0, with err = 0 and hp unchanged
    """
    img = boot.build_boot()
    dut = M1.M1(img)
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
