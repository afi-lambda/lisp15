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

import m2_fixtures as F                    # noqa: E402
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
    Claims: every fixture in the table executes through tools/m2_run.py - results capture the field the action names, refusals touch none of the fourteen strobes on any edge, the error is cleared on the latch edge and re-latched one edge later, and the opcode sweep runs after a CONS so the pointers are not at their reset values
    """
    ran = R.run_all()
    expected = len(F.load()["fixtures"])
    assert len(ran) == expected and len(set(ran)) == expected, (len(ran), len(set(ran)))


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
    # sixteen codes, three operand contexts each - a live cons, a malformed word, a live
    # symbol - then a PUSH with a nonzero payload and a READ_STACK, then readbacks of the
    # rows the CONSes wrote and of the stack row the PUSH wrote. All in one script, on the
    # same two machines: the earlier version built two fresh machines for the readbacks and
    # read rows those transactions had never written.
    contexts = [(0x10001, O.NIL), (0x1F0CF, O.NIL), (0x20008, O.NIL)]
    script = [{"cmd": cmd, "a": a, "b": b, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
              for cmd in range(16) for a, b in contexts]
    script.append({"cmd": M1.CMD_PUSH, "din": 0x123456789})
    script.append({"cmd": M1.CMD_READ_STACK, "a": 0})
    script += [{"cmd": M1.CMD_READ_HEAP, "a": r} for r in
               (0, 1, 2, 100, 205, 206, 207, 208, 209, 210)]

    m1 = R.Machine(boot.build_boot(), cls=M1.M1).run(script)
    m2 = R.Machine(boot.build_boot(), cls=M1.M2).run(script)
    assert len(m1) == len(m2) == len(script)
    for i, (left, right) in enumerate(zip(m1, m2)):
        assert left == right, f"transaction {i} (cmd {script[i]['cmd']}) differs"
    # the script really moved the pointers and the payload readback is a written value
    hp_after = m2[-1]["edges"][2]["hp"]
    assert hp_after > boot.build_boot().hp, "the script allocated no heap row"
    assert m2[48]["edges"][2]["sp"] == 1, "the PUSH did not move the stack pointer"
    stack = m2[49]["edges"][2]["q"]
    assert stack == 0x123456789, ("the stack payload was not read back", hex(stack))


# -- the runner against machines that are wrong in the three ways the review named ---------

ROOT = os.path.join(os.path.dirname(__file__), "..")

# One line of RTL each, changed in a copy of the package. These are not committed to the
# RTL: the point is that the runner rejects a machine that reads the port live, strobes only
# while the request is high, or holds done until the next request - the three shapes the old
# harness could not tell from a correct one.
MUTATIONS = {
    # the heap address comes from the port instead of the latched operand: the row that is
    # read is the decoy's, which no expectation names
    "reads_the_operand_port_live": (
        "heap.r_addr.eq(a_r[:12]),",
        "heap.r_addr.eq(self.a[:12]),"),
    "strobes_only_while_the_request_is_high": (
        "heap.r_en.eq(heap_read),",
        "heap.r_en.eq(heap_read & self.start),"),
    "holds_done_until_the_next_request": (
        "m.d.sync += self.done.eq(0)",
        "m.d.sync += self.done.eq(self.done)"),
    # the idle guard waits for done to fall before it will look at start: the machine
    # rejects the earliest legal request, which is the one asserted in the DONE cycle
    "waits_for_done_to_fall": (
        "with m.If(self.start):",
        "with m.If(self.start & ~self.done):"),
}


def _mutant(tmp_path, name):
    """A copy of the package with one line changed, imported under its own name."""
    import importlib
    import re
    import shutil

    src = os.path.join(ROOT, "src", "lisp15")
    dst = tmp_path / name / name
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__"))
    for path in dst.glob("*.py"):
        # the copy is its own top-level package, so its relative imports have to name the
        # real one: only m1.py is changed, and every other module is shared
        path.write_text(re.sub(r"from \.(\w*)",
                               lambda m: "from lisp15" + ("." + m.group(1) if m.group(1) else ""),
                               path.read_text()))
    old, new = MUTATIONS[name]
    target = dst / "m1.py"
    text = target.read_text()
    assert old in text, (name, "the mutation anchor is gone from m1.py", old)
    target.write_text(text.replace(old, new, 1))
    sys.path.insert(0, str(tmp_path / name))
    try:
        return importlib.import_module(f"{name}.m1")
    finally:
        sys.path.remove(str(tmp_path / name))


def _car_case():
    """A CAR of a row the model built, with the operand and the word it must return."""
    built = F.Built()
    word = built.operand({"kind": "made_row", "car": "0x20015", "cdr": "0x20000"})
    img = built.image()
    row = O.index_of(word)
    before = {"hp": img.hp, "sp": 0, "err": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    step = {"cmd": M1.CMD_CAR, "a": word, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    return step, row, 0x20015, before, img


def _read_case():
    img = boot.build_boot()
    before = {"hp": img.hp, "sp": 0, "err": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    step = {"cmd": M1.CMD_READ_HEAP, "a": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    return step, 0, img.heap[0], before


def test_the_runner_rejects_a_machine_that_reads_the_port_live(tmp_path):
    """M2-04 - a path that uses the live operand instead of the latched one is caught

    Claims: the host drives a different operand from the cycle after the latch, so a CAR
    that reads `a` rather than `a_r` reads the decoy's row and the expectation - which
    names the operand that was accepted - fails

    Proved by mutating the package: `a_live` is built from `a` instead of `a_r`. The
    correct machine passes the same transaction; the mutated one does not.
    """
    import pytest

    step, row, want, before, img = _car_case()
    good = R.Machine(img, cls=M1.M2).run([step])[0]
    R.check_result(good, "heap", row, want, before)

    mod = _mutant(tmp_path, "reads_the_operand_port_live")
    bad = R.Machine(img, cls=mod.M2).run([step])[0]
    with pytest.raises(AssertionError):
        R.check_result(bad, "heap", row, want, before)


def test_the_runner_rejects_a_strobe_that_needs_the_request_held(tmp_path):
    """M2-04 - a read strobe gated by `start` is caught on the cycle the host drops it

    Claims: the strobe is the same on the EXEC cycle with the request still high and on the
    cycle after the host drops it; a design that only strobes while `start` is high loses it
    and the window fails

    Proved by mutating the package: `heap.r_en` is ANDed with `start`.
    """
    import pytest

    step, row, want, before = _read_case()
    good = R.Machine(boot.build_boot(), cls=M1.M2).run([step])[0]
    R.check_result(good, "heap", row, want, before)

    mod = _mutant(tmp_path, "strobes_only_while_the_request_is_high")
    bad = R.Machine(boot.build_boot(), cls=mod.M2).run([step])[0]
    with pytest.raises(AssertionError):
        R.check_result(bad, "heap", row, want, before)


def test_the_runner_rejects_completion_held_until_the_next_request(tmp_path):
    """M2-04 - a `done` that stays high after the transaction is caught on the next edge

    Claims: the first edge after completion has done low and nothing strobing; a completion
    cleared only when the next request is latched cannot pass

    Proved by mutating the package: IDLE no longer clears `done`.
    """
    import pytest

    step, row, want, before = _read_case()
    good = R.Machine(boot.build_boot(), cls=M1.M2).run([step])[0]
    assert good["after"]["done"] == 0, "the correct machine holds done after completion"
    R.check_result(good, "heap", row, want, before)

    mod = _mutant(tmp_path, "holds_done_until_the_next_request")
    bad = R.Machine(boot.build_boot(), cls=mod.M2).run([step])[0]
    with pytest.raises(AssertionError):
        R.check_result(bad, "heap", row, want, before)


def test_a_request_asserted_while_done_is_high_latches_on_the_next_edge():
    """M2-04 - the earliest reissue: the request is already high in the cycle done is high
    Claims: the second request, asserted in the DONE cycle with done still high, latches on the very next edge, clears done on that edge, strobes the heap at the new address in EXEC, and captures that row
    """
    img = boot.build_boot()
    steps = [{"cmd": M1.CMD_READ_HEAP, "a": 0}, {"cmd": M1.CMD_READ_HEAP, "a": 1}]
    out = R.Machine(img, cls=M1.M2).run_earliest(steps)
    first, second = out
    assert first["complete"]["done"] == 1 and first["complete"]["q"] == img.heap[0]
    assert second["done_before"]["done"] == 1, \
        "the request was not asserted while the previous done was high"
    assert second["done_before"]["start"] == 1
    assert R.strobes(second["done_before"]) == set(), \
        ("a strobe in the DONE cycle with the request already high",
         R.strobes(second["done_before"]))
    assert second["latch"]["done"] == 0, "done was not cleared on the edge that latched"
    assert R.strobes(second["latch"]) == {("heap", "r_en")}, R.strobes(second["latch"])
    assert second["latch"]["heap"]["r_addr"] == 1
    assert second["complete"]["done"] == 1 and second["complete"]["q"] == img.heap[1]


def test_the_earliest_request_check_rejects_a_machine_that_waits_for_done_to_fall(tmp_path):
    """M2-04 - the earliest-reissue check fails a machine whose idle guard waits for done to fall
    Claims: with the idle guard changed to start & ~done, the request asserted in the DONE cycle is not latched on the next edge, so the latch sample carries no strobe and the earliest-reissue check fails
    """
    import pytest

    img = boot.build_boot()
    steps = [{"cmd": M1.CMD_READ_HEAP, "a": 0}, {"cmd": M1.CMD_READ_HEAP, "a": 1}]
    mod = _mutant(tmp_path, "waits_for_done_to_fall")
    out = R.Machine(img, cls=mod.M2).run_earliest(steps)
    second = out[1]
    assert second["done_before"]["done"] == 1, "the request was not asserted while done was high"
    with pytest.raises(AssertionError, match="strobe"):
        assert R.strobes(second["latch"]) == {("heap", "r_en")}, \
            ("no strobe on the latch edge", R.strobes(second["latch"]))


def test_the_addressed_read_checker_bites():
    """M2-04 - the readback checker itself rejects a late strobe, a no-op capture and a cleared result
    Claims: a second heap read on a later edge, an expectation equal to the value already in q, and a q that changes back on the edge after completion each make check_addressed_read fail
    """
    import copy

    import pytest

    img = boot.build_boot()
    before = {"hp": img.hp, "sp": 0, "err": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}
    good = R.Machine(img, cls=M1.M2).run(
        [{"cmd": M1.CMD_READ_HEAP, "a": 0, "q": R.PRIME_Q, "obj": R.PRIME_OBJ}])[0]
    R.check_addressed_read(good, "heap", 0, img.heap[0], before, "good")

    late = copy.deepcopy(good)
    late["edges"][1]["heap"]["r_en"] = 1
    with pytest.raises(AssertionError, match="a strobe after the read"):
        R.check_addressed_read(late, "heap", 0, img.heap[0], before, "late")

    with pytest.raises(AssertionError, match="cannot tell a capture"):
        R.check_addressed_read(good, "heap", 0, R.PRIME_Q, before, "noop")

    cleared = copy.deepcopy(good)
    cleared["after"]["q"] = before["q"]
    with pytest.raises(AssertionError, match="did not hold"):
        R.check_addressed_read(cleared, "heap", 0, img.heap[0], before, "cleared")
