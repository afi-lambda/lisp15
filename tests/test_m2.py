"""M2 fixtures, run against the machine with one transaction checker.

docs/TDD.md step 2 put the first test here. The merge review of the two pull requests
then found the checker weaker than its own table claimed: it watched two of the seven
regions, read `q` and `obj` only at completion, and skipped the sequence rows entirely.
This is the checker that review asked for.

Every transaction is sampled on all three edges and every instantiated region is
watched, so "no read and no write" means all fourteen strobes on all three edges rather
than the two the old checker happened to look at. The transaction shape is asserted
rather than assumed: `done` is low on the first two edges and high on the third, `err`
settles one edge before `done`, `q` is untouched until the edge that leaves DONE, and an
accepted read is the *only* region strobed on the edge that carries the address.

The heap is treated as real memory: a fixture's malformed payload is placed in the image
and `hp` is advanced over it, so the row is live and the command under test is the only
variable. Nothing is poked past the heap top.
"""

import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))

from amaranth.sim import Simulator        # noqa: E402

from lisp15 import boot, objects as O     # noqa: E402
from lisp15 import m1 as M1               # noqa: E402

CAR, CDR = 16, 17
REGIONS = ("heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf")
PRIME_Q = 0x1F0CF
PRIME_OBJ = 0x20008


class Port:
    """One simulator per fixture: setup and the command under test share a clock."""

    def __init__(self, machine):
        self.dut = machine
        self.img = machine.image
        self.sim = Simulator(machine)

    def run(self, steps):
        """One transaction per step, three edges each, every region watched."""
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
                for edge in range(3):
                    await ctx.tick()
                    if edge == 0:
                        ctx.set(self.dut.start, 0)
                    snap = {"done": ctx.get(self.dut.done), "err": ctx.get(self.dut.err),
                            "q": ctx.get(self.dut.q), "obj": ctx.get(self.dut.obj),
                            "hp": ctx.get(self.dut.hp), "sp": ctx.get(self.dut.sp)}
                    for name in REGIONS:
                        region = getattr(self.dut, name)
                        snap[name] = {"r_en": ctx.get(region.r_en),
                                      "w_en": ctx.get(region.w_en),
                                      "r_addr": ctx.get(region.r_addr),
                                      "w_addr": ctx.get(region.w_addr)}
                    edges.append(snap)
                ctx.set(self.dut.start, 0)
                await ctx.tick()
                out.append(edges)

        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out


def strobed(edge, kinds=("r_en", "w_en")):
    """Which regions asserted which strobe on one edge."""
    return {(name, kind) for name in REGIONS for kind in kinds if edge[name][kind]}


def check_result(edges, region, addr, want_q, before, prime_q=PRIME_Q):
    """The shape of a successful transaction, then its value."""
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    assert [e["err"] for e in edges] == [0, 0, 0], [e["err"] for e in edges]
    # exactly one region is read, on the edge that carries the address; nothing is written
    assert strobed(edges[0]) == {(region, "r_en")}, (region, strobed(edges[0]))
    assert edges[0][region]["r_addr"] == addr, (region, edges[0][region]["r_addr"], addr)
    assert strobed(edges[1]) == set() and strobed(edges[2]) == set(), "a read lasts one edge"
    # q is untouched until the capture, which happens on the edge that leaves DONE
    assert edges[0]["q"] == prime_q and edges[1]["q"] == prime_q, \
        (hex(edges[0]["q"]), hex(edges[1]["q"]))
    assert edges[2]["q"] == want_q, (hex(edges[2]["q"]), hex(want_q))
    assert edges[2]["hp"] == before["hp"], (edges[2]["hp"], before["hp"])
    assert edges[2]["sp"] == before["sp"], (edges[2]["sp"], before["sp"])


def check_refusal(edges, code, before, prime_q=PRIME_Q, prime_obj=PRIME_OBJ):
    """The shape of a refused transaction: nothing moves, on any edge, in any region."""
    for i, edge in enumerate(edges):
        assert strobed(edge) == set(), (i, strobed(edge))
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    # the error is latched on the edge that leaves EXEC, one edge before done
    assert [e["err"] for e in edges] == [0, code, code], [e["err"] for e in edges]
    for edge in edges:
        assert edge["q"] == prime_q, hex(edge["q"])
        assert edge["obj"] == prime_obj, hex(edge["obj"])
        assert edge["hp"] == before["hp"] and edge["sp"] == before["sp"], \
            (edge["hp"], edge["sp"], before)


def image_with(row=None, record=None, row_at=None):
    """The boot image plus the row or record a fixture needs to exist."""
    img = boot.build_boot()
    if row is not None:
        car, cdr = row
        img.heap.append(O.make_cell(car, cdr))
        img.hp += 1
    if row_at is not None:
        index, car, cdr = row_at
        while len(img.heap) <= index:
            img.heap.append(0)
        img.heap[index] = O.make_cell(car, cdr)
        img.hp = index + 1
    if record is not None:
        index, plist = record
        img.records[index] = (img.records[index] & ~(0x3FFFF << 9)) | (plist << 9)
    return img


def operand_of(img, recipe, bound=None):
    if recipe.get("same_as") or recipe.get("kind") == "same_as":
        return bound
    kind = recipe["kind"]
    if kind == "symbol":
        if "index" in recipe:
            return O.symbol(recipe["index"])
        return O.symbol(img.symbols.index(recipe["name"]))
    if kind == "nil":
        return O.NIL
    if kind == "fixnum":
        return O.integer(recipe["value"])
    if kind == "character":
        return O.character(recipe["code"])
    if kind == "function":
        return O.function(recipe["index"])
    if kind == "invalid":
        return int(recipe["word"], 16)
    if kind == "dead_cons":
        return O.cons(img.hp + recipe.get("offset", 0))
    if kind == "dead_symbol":
        return O.symbol(recipe["index"])
    if kind == "made_row":
        return O.cons(img.hp - 1)
    if kind == "made_row_at":
        return O.cons(recipe["row"])
    if kind == "made_record":
        return O.symbol(recipe["index"])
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


def _err(spec, name):
    """A refusal code, taken from the spec's own claim rather than typed here."""
    import m2_spec

    if name == "no_such_command":
        return m2_spec.claim(spec, "M2-14")["value"]["error_code"]
    return m2_spec.err_codes(spec)[name]


def classify(spec, word, hp):
    import m2_spec

    state = m2_spec.state_of(spec)
    state["$hp"] = hp
    return m2_spec.classify(spec, word, state)


def load_table():
    import m2_spec

    with open(os.path.join(os.path.dirname(__file__), "..", "docs", "m2",
                           "m2-fixtures.json")) as f:
        return m2_spec.load(), json.load(f)


def opcode_of(fx):
    return dict(M1.M2.COMMANDS)[fx["command"]]


def run_fixture(fx, spec, ran):
    """One row of the table, executed: setup, the command, and the check its kind needs."""
    invalid = _err(spec, "invalid")
    recipe = fx["operand"]
    img = boot.build_boot()
    if recipe["kind"] == "made_row":
        img = image_with(row=(int(recipe["car"], 16), int(recipe["cdr"], 16)))
    elif recipe["kind"] == "made_row_at":
        img = image_with(row_at=(recipe["row"], int(recipe["car"], 16),
                                 int(recipe["cdr"], 16)))
    elif recipe["kind"] == "made_record":
        img = image_with(record=(recipe["index"], int(recipe["plist"], 16)))
    port = Port(M1.M2(img))
    steps, written = [], {}

    def build(r, bind=None):
        """A list is made by the machine's own CONS, so its rows are allocated by it."""
        if r is None:
            return O.NIL
        if r.get("kind") == "built_list":
            elements = [O.symbol(img.symbols.index(n)) for n in r["elements"]]
            acc, rows = O.NIL, []
            for element in reversed(elements):
                row = img.hp + len(rows)
                written[row] = O.make_cell(element, acc)
                steps.append({"cmd": M1.CMD_CONS, "a": element, "b": acc})
                acc = O.cons(row)
                rows.append(row)
            return O.cons(rows[-1]) if r.get("take", "head") == "head" else O.cons(rows[0])
        return operand_of(img, r, bind)

    word = build(recipe)
    other = build(fx.get("operand_b"), word) if fx.get("operand_b") else O.NIL

    # the sequence rows do what their titles say, or they are not those fixtures
    if fx["id"] == "M2-F18":                     # a success first, then the refusal
        steps.append({"cmd": M1.CMD_CONS, "a": O.symbol(25), "b": O.NIL})
        steps.append({"cmd": CAR, "a": O.cons(img.hp)})
        written[img.hp] = O.make_cell(O.symbol(25), O.NIL)
    if fx["id"] == "M2-F19":                     # hp and sp moved away from their reset
        steps.append({"cmd": M1.CMD_CONS, "a": O.symbol(25), "b": O.NIL})
        steps.append({"cmd": M1.CMD_PUSH, "din": 0x3FFFF})
        written[img.hp] = O.make_cell(O.symbol(25), O.NIL)
    if fx["id"] == "M2-F38":                     # a refusal first, then the success
        steps.append({"cmd": CAR, "a": O.integer(7)})

    steps.append({"cmd": opcode_of(fx), "a": word, "b": other,
                  "q": PRIME_Q, "obj": PRIME_OBJ})
    out = port.run(steps)
    edges = out[-1]
    setup = out[-2] if len(out) > 1 else None
    before = {"hp": setup[2]["hp"] if setup else img.hp,
              "sp": setup[2]["sp"] if setup else 0}
    if fx["id"] == "M2-F38":
        assert setup is not None and setup[2]["err"] == _err(spec, "invalid"), \
            "the refusal before the success must fail"

    if fx["command"] == "CONS":
        assert strobed(edges[0]) == {("heap", "w_en")}, strobed(edges[0])
        assert edges[0]["heap"]["w_addr"] == before["hp"]
        assert edges[2]["hp"] == before["hp"] + 1
        assert edges[2]["obj"] == (O.TAG_CONS << O.TAG_SHIFT) | before["hp"]
        assert edges[2]["err"] == 0 and edges[2]["done"] == 1
        ran.append(fx["id"])
        return

    cls = classify(spec, word, before["hp"])
    assert cls == fx["class"], (fx["id"], cls, fx["class"])

    if fx["expect"]["verdict"] == "result":
        act = spec["actions"][fx["command"].lower()][cls]
        want = expected_word(img, act, word, written)
        check_result(edges, act["result"], O.index_of(word), want, before)
        if fx["id"] == "M2-F44":
            # record 0's plist was patched, so a hardcoded 0x10003 cannot pass here
            assert want != 0x10003, want
    else:
        check_refusal(edges, invalid, before)
        if fx["id"] == "M2-F39":
            assert edges[0]["err"] == 0 and edges[1]["err"] == invalid, \
                "a refusal must not settle on the first edge"
    ran.append(fx["id"])


def test_f01_car_of_a_built_list():
    """M2-F01 - CAR of a built list returns its first element
    Claims: with the list (NUMBERP GREATERP PLUS) built by CONS and read back through READ_HEAP, CAR strobes heap alone on the first edge, captures 0x20019 on the third, and moves nothing
    """
    img = boot.build_boot()
    port = Port(M1.M2(img))
    words = [O.symbol(img.symbols.index(n)) for n in ("NUMBERP", "GREATERP", "PLUS")]
    r0, r1, r2 = img.hp, img.hp + 1, img.hp + 2
    out = port.run([
        {"cmd": M1.CMD_CONS, "a": words[2], "b": O.NIL},
        {"cmd": M1.CMD_CONS, "a": words[1], "b": O.cons(r0)},
        {"cmd": M1.CMD_CONS, "a": words[0], "b": O.cons(r1)},
        {"cmd": M1.CMD_READ_HEAP, "a": r0},
        {"cmd": M1.CMD_READ_HEAP, "a": r1},
        {"cmd": M1.CMD_READ_HEAP, "a": r2},
        {"cmd": CAR, "a": O.cons(r2), "q": PRIME_Q, "obj": PRIME_OBJ},
    ])
    assert [e[2]["err"] for e in out[:3]] == [0, 0, 0], "the setup CONS failed"
    # the setup is checked through the machine before the command is scored
    assert out[3][2]["q"] == O.make_cell(words[2], O.NIL)
    assert out[4][2]["q"] == O.make_cell(words[1], O.cons(r0))
    assert out[5][2]["q"] == O.make_cell(words[0], O.cons(r1))
    check_result(out[6], "heap", r2, words[0], before={"hp": r2 + 1, "sp": 0})


def test_m2_fixture_table():
    """M2-F02 - every row of the table, run against the machine
    Claims: all 47 fixtures execute, results capture the field the action names, refusals touch none of the fourteen strobes on any edge, and the opcode sweep raises its own error
    """
    spec, table = load_table()
    ran = []
    for fx in table["fixtures"]:
        if fx["id"] == "M2-F01" or "unused_code" in fx or fx.get("group") == "m1":
            continue                     # F01 above, the sweep and the predicates below
        run_fixture(fx, spec, ran)

    # the unused codes: every one refused with its own error, nothing touched
    no_such = _err(spec, "no_such_command")
    out = Port(M1.M2(boot.build_boot())).run(
        [{"cmd": c, "a": O.cons(207), "b": O.NIL, "q": PRIME_Q, "obj": PRIME_OBJ}
         for c in range(18, 32)])
    for edges in out:
        check_refusal(edges, no_such, before={"hp": 207, "sp": 0})
    ran.append("M2-F20")

    # M1's predicates at the widened port, with their expectations computed, not typed
    rows = [fx for fx in table["fixtures"] if fx.get("group") == "m1"]
    port = Port(M1.M2(boot.build_boot()))
    steps, wants = [], []
    cursor = {"hp": boot.build_boot().hp, "at": []}

    def predicate_operand(r, bind=None):
        """A predicate's operand: a list is built by CONS, as everywhere else."""
        if r is None:
            return O.NIL
        if r.get("kind") == "built_list":
            img = boot.build_boot()
            acc = O.NIL
            for element in reversed(r["elements"]):
                word = O.symbol(img.symbols.index(element))
                steps.append({"cmd": M1.CMD_CONS, "a": word, "b": acc})
                acc = O.cons(cursor["hp"])
                cursor["hp"] += 1
            cursor["at"].append(len(steps) - 1)
            return acc
        return operand_of(boot.build_boot(), r, bind)

    for fx in rows:
        a = predicate_operand(fx["operand"])
        b = predicate_operand(fx["operand_b"], a) if fx.get("operand_b") else O.NIL
        steps.append({"cmd": opcode_of(fx), "a": a, "b": b, "q": PRIME_Q})
        if fx["command"] == "ATOM":
            wants.append(O.t() if not O.is_cons(a) else O.nil())
        elif fx["command"] == "NULL":
            wants.append(O.t() if a == O.NIL else O.nil())
        else:
            wants.append(O.t() if O.eq(a, b) else O.nil())
    out = port.run(steps)
    at = [i for i, st in enumerate(steps) if st["cmd"] in (M1.CMD_ATOM, M1.CMD_EQ, M1.CMD_NULL)]
    assert len(at) == len(rows)
    for fx, i, want in zip(rows, at, wants):
        edges = out[i]
        assert strobed(edges[0]) == set(), (fx["id"], strobed(edges[0]))
        assert edges[0]["q"] == PRIME_Q, (fx["id"], "q captured before the third edge")
        assert edges[2]["q"] == want, (fx["id"], hex(edges[2]["q"]), hex(want))
        assert [e["err"] for e in edges] == [0, 0, 0], fx["id"]
        ran.append(fx["id"])

    # F01 has its own test above, so it is accounted for rather than run twice
    ran.append("M2-F01")
    assert len(ran) == len(set(ran)), "a fixture ran twice"
    assert set(ran) == {fx["id"] for fx in table["fixtures"]}, \
        sorted({fx["id"] for fx in table["fixtures"]} - set(ran))
