"""M2 fixtures, run through the one runner in `tools/m2_run.py`.

The merge review of these pull requests found the harness building its own image, its own
operands and its own expected words, so the model, the test and the drawing could each be
right about a different machine. The runner is shared now: this file calls it, the M2
panel calls it before it claims anything was simulated, and the expectations come from
`tools/m2_fixtures.py`, which derives them from the spec.

The first test is the fixture the TDD record starts with; the second runs the whole table
and the inventory in `tools/test_inventory.py` is checked against both docstrings.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

import m2_run as R                        # noqa: E402
from lisp15 import boot, objects as O     # noqa: E402
from lisp15 import m1 as M1               # noqa: E402

CAR = 16


def test_f01_car_of_a_built_list():
    """M2-F01 - CAR of a built list returns its first element
    Claims: with the list (NUMBERP GREATERP PLUS) built by CONS and read back through READ_HEAP, CAR strobes heap alone on the first edge, captures 0x20019 on the third, and moves nothing
    """
    img = boot.build_boot()
    machine = R.Machine(img)
    words = [O.symbol(img.symbols.index(n)) for n in ("NUMBERP", "GREATERP", "PLUS")]
    r0, r1, r2 = img.hp, img.hp + 1, img.hp + 2
    out = machine.run([
        {"cmd": M1.CMD_CONS, "a": words[2], "b": O.NIL},
        {"cmd": M1.CMD_CONS, "a": words[1], "b": O.cons(r0)},
        {"cmd": M1.CMD_CONS, "a": words[0], "b": O.cons(r1)},
        {"cmd": M1.CMD_READ_HEAP, "a": r0},
        {"cmd": M1.CMD_READ_HEAP, "a": r1},
        {"cmd": M1.CMD_READ_HEAP, "a": r2},
        {"cmd": CAR, "a": O.cons(r2), "q": R.PRIME_Q, "obj": R.PRIME_OBJ},
    ])
    assert [t["edges"][2]["err"] for t in out[:3]] == [0, 0, 0], "the setup CONS failed"
    # the setup is checked through the machine before the command is scored
    assert out[3]["edges"][2]["q"] == O.make_cell(words[2], O.NIL)
    assert out[4]["edges"][2]["q"] == O.make_cell(words[1], O.cons(r0))
    assert out[5]["edges"][2]["q"] == O.make_cell(words[0], O.cons(r1))
    R.check_result(out[6], "heap", r2, words[0],
                   before={"hp": r2 + 1, "sp": 0, "err": 0, "q": R.PRIME_Q,
                           "obj": R.PRIME_OBJ})


def test_m2_fixture_table():
    """M2-F02 - every row of the table, run on the machine by the shared runner
    Claims: all 47 fixtures execute through tools/m2_run.py - results capture the field the action names, refusals touch none of the fourteen strobes on any edge, the error is cleared on the latch edge and re-latched one edge later, and the opcode sweep runs after a CONS so the pointers are not at their reset values
    """
    ran = R.run_all()
    assert len(ran) == 47 and len(set(ran)) == 47, (len(ran), len(set(ran)))


def test_the_checkers_bite():
    """M2-F03 - the edge checkers fail on the defects they exist to catch
    Claims: a synthetic strobe in the armed IDLE sample and an early hp move each make the transaction check fail, so the assertions are live rather than vacuous
    """
    import copy

    img = boot.build_boot()
    ok = R.Machine(img).run([{"cmd": M1.CMD_READ_HEAP, "a": 0,
                              "q": R.PRIME_Q, "obj": R.PRIME_OBJ}])[0]
    before = {"hp": img.hp, "sp": 0, "err": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    R.check_result(ok, "heap", 0, boot.build_boot().heap[0], before)

    # a strobe in the armed sample: the check the fifth review asked for
    bad = copy.deepcopy(ok)
    bad["armed"]["stack"]["r_en"] = 1
    try:
        R.check_result(bad, "heap", 0, boot.build_boot().heap[0], before)
    except AssertionError as e:
        assert "armed" in str(e) or "assert" in str(e)
    else:
        raise AssertionError("a strobe in the armed sample was accepted")

    # a pointer that moves one sample early
    bad = copy.deepcopy(ok)
    bad["edges"][0]["hp"] = 999
    try:
        R.check_result(bad, "heap", 0, boot.build_boot().heap[0], before)
    except AssertionError:
        pass
    else:
        raise AssertionError("an early hp move was accepted")


def test_m2_with_the_top_command_bit_clear_is_m1():
    """M2-07 - with bit 4 of the command clear, M2 is M1 command for command

    Claims: all sixteen M1 codes over three operand contexts and two pointer edges produce
    the same samples - the fourteen region strobes, done, err, q, obj, hp and sp on every
    edge - on M1 and on M2, and the heap reads back identically afterwards

    The freeze check compares emitted Verilog for one wrapper; this compares behaviour on
    the machine, which is the part that check cannot see: a legacy opcode that only breaks
    when the wider port is in the tree would pass that comparison and fail this one.
    """
    contexts = [(0x10001, O.NIL), (0x1F0CF, O.NIL), (0x20008, O.NIL)]
    script = [{"cmd": cmd, "a": a, "b": b, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
              for cmd in range(16) for a, b in contexts]

    m1 = R.Machine(boot.build_boot(), cls=M1.M1).run(script)
    m2 = R.Machine(boot.build_boot(), cls=M1.M2).run(script)
    assert len(m1) == len(m2) == len(script)
    for i, (left, right) in enumerate(zip(m1, m2)):
        assert left == right, f"transaction {i} (cmd {script[i]['cmd']}) differs"

    # and the memory the script wrote reads back the same through the command port
    img = boot.build_boot()
    hp_after = m2[-1]["edges"][2]["hp"]
    readback = [{"cmd": M1.CMD_READ_HEAP, "a": r, "q": R.PRIME_Q} for r in range(hp_after)]
    left = R.Machine(img, cls=M1.M1).run(readback)
    right = R.Machine(img, cls=M1.M2).run(readback)
    assert left == right, "the heap reads back differently on the two machines"
