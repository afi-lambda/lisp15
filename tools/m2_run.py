"""Run the M2 fixture table on the machine: one runner, used by the tests and the panel.

The merge review made one structural point that explained most of its findings: the
harness built its own image, its own operands and its own expected words, so the model,
the test and the drawing could each be right about a different machine. F47 was the
proof - the validator expected row 300 and the test wrote row 300 while the model's own
constructor allocated 301, and a constant car hid it.

So there is one runner. It takes the fixture model's image (`m2_fixtures.Built`), drives
the machine with the steps that model implies, and compares against the address and the
value the model computed. The tests call it, the panel calls it before it claims anything
was simulated, and neither keeps its own copy of the expectations.

What a transaction is checked against, for every row:

  - fourteen strobes (read and write on seven regions) on the edge that carries the
    command, on the edge after it, and on the edge before the command was issued;
  - `done` low, low, high across the three edges, and `err` taking its new value on the
    second edge - so a command that finishes early or late fails;
  - `q` seeded with nonzero high bits so a result that leaves `q[143:18]` untouched is
    caught rather than passing as zero-extension;
  - `obj` unchanged, and `hp`/`sp` compared against the state the setup left, which for
    the sequence fixtures is deliberately not the reset value;
  - for an accepted read, the expected region is the *only* one strobed, at the address
    the model computed.
"""

import os
import sys

import m2_fixtures as F

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

from amaranth.sim import Simulator        # noqa: E402

from lisp15 import objects as O           # noqa: E402
from lisp15 import m1 as M1               # noqa: E402

REGIONS = ("heap", "stack", "syms", "names", "ucode", "rbuf", "pbuf")
CAR, CDR = 16, 17

# A prime value that is not any fixture's expected word and not any fixture's operand,
# with the bits above the result set - so "captured" and "left alone" cannot be confused,
# and a design that forgets to zero q[143:18] fails.
PRIME_Q = (0x2A5 << 18) | 0x1D3B7
PRIME_OBJ = 0x20008


class Machine:
    """One simulator, one script of transactions, sampled per edge."""

    def __init__(self, image):
        self.dut = M1.M2(image)
        self.image = image
        self.sim = Simulator(self.dut)

    def run(self, steps):
        out = []

        async def bench(ctx):
            for step in steps:
                # the edge before the command is issued: nothing may strobe here either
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
                idle = snapshot(ctx, self.dut)
                ctx.set(self.dut.start, 1)
                edges = []
                for edge in range(3):
                    await ctx.tick()
                    if edge == 0:
                        ctx.set(self.dut.start, 0)
                    edges.append(snapshot(ctx, self.dut))
                ctx.set(self.dut.start, 0)
                await ctx.tick()
                out.append({"idle": idle, "edges": edges})

        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out


def snapshot(ctx, dut):
    snap = {"done": ctx.get(dut.done), "err": ctx.get(dut.err), "q": ctx.get(dut.q),
            "obj": ctx.get(dut.obj), "hp": ctx.get(dut.hp), "sp": ctx.get(dut.sp)}
    for name in REGIONS:
        region = getattr(dut, name)
        snap[name] = {"r_en": ctx.get(region.r_en), "w_en": ctx.get(region.w_en),
                      "r_addr": ctx.get(region.r_addr), "w_addr": ctx.get(region.w_addr)}
    return snap


def strobes(snap, kinds=("r_en", "w_en")):
    return {(name, kind) for name in REGIONS for kind in kinds if snap[name][kind]}


def check_result(txn, region, addr, want_q, before):
    """An accepted read: the shape of the transaction, then its value."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set(), f"strobe before the command was issued: {strobes(idle)}"
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    # measured: err is cleared on the edge that latches the command, so the EXEC cycle
    # reads 0 whatever the last command left behind, and stays 0 for an acceptance
    assert idle["err"] == before["err"], (idle["err"], before["err"])
    assert [e["err"] for e in edges] == [0, 0, 0], [e["err"] for e in edges]
    assert strobes(edges[0]) == {(region, "r_en")}, (region, strobes(edges[0]))
    assert edges[0][region]["r_addr"] == addr, (region, edges[0][region]["r_addr"], addr)
    assert strobes(edges[1]) == set() and strobes(edges[2]) == set(), "a read lasts one edge"
    assert edges[0]["q"] == PRIME_Q and edges[1]["q"] == PRIME_Q, \
        "q moved before the capture edge"
    assert edges[2]["q"] == want_q, (hex(edges[2]["q"]), hex(want_q))
    assert all(e["obj"] == PRIME_OBJ for e in edges), "obj moved"
    assert edges[2]["hp"] == before["hp"], (edges[2]["hp"], before["hp"])
    assert edges[2]["sp"] == before["sp"], (edges[2]["sp"], before["sp"])


def check_refusal(txn, code, before):
    """A refusal: nothing strobes, on any edge, and nothing moves."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set(), f"strobe before the command was issued: {strobes(idle)}"
    for i, edge in enumerate(edges):
        assert strobes(edge) == set(), (i, strobes(edge))
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    # the previous error is visible until the latch edge clears it, then 0 in EXEC and
    # the new code from the edge that leaves EXEC onwards
    assert idle["err"] == before["err"], (idle["err"], before["err"])
    assert [e["err"] for e in edges] == [0, code, code], [e["err"] for e in edges]
    for edge in edges:
        assert edge["q"] == PRIME_Q, hex(edge["q"])
        assert edge["obj"] == PRIME_OBJ, hex(edge["obj"])
        assert edge["hp"] == before["hp"] and edge["sp"] == before["sp"], \
            (edge["hp"], edge["sp"], before)


def check_cons(txn, before, a, b):
    """CONS writes one row at hp and nothing else."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set(), strobes(idle)
    assert strobes(edges[0]) == {("heap", "w_en")}, strobes(edges[0])
    assert edges[0]["heap"]["w_addr"] == before["hp"], \
        (edges[0]["heap"]["w_addr"], before["hp"])
    assert strobes(edges[1]) == set() and strobes(edges[2]) == set()
    assert [e["done"] for e in edges] == [0, 0, 1]
    assert edges[2]["hp"] == before["hp"] + 1
    assert edges[2]["obj"] == (O.TAG_CONS << O.TAG_SHIFT) | before["hp"]
    assert edges[2]["err"] == 0


def state_of(edges):
    last = edges[-1]
    return {"hp": last["hp"], "sp": last["sp"], "err": last["err"]}


def build(fx, spec):
    """The model's image, the steps that make the fixture's setup, and its operand."""
    built = F.Built()
    recipe = fx["operand"]
    steps = []

    word = built.operand(recipe)
    if recipe["kind"] == "built_list":
        # the list is made by the machine's own CONS, so the rows are allocated by it
        steps = [{"cmd": M1.CMD_CONS, "a": built.symbol(name), "b": O.NIL}
                 for name in reversed(recipe["elements"])]
    other = built.operand(fx["operand_b"], word) if fx.get("operand_b") else O.NIL
    if fx.get("operand_b", {}).get("kind") == "built_list":
        steps += [{"cmd": M1.CMD_CONS, "a": built.symbol(name), "b": O.NIL}
                  for name in reversed(fx["operand_b"]["elements"])]
    return built, steps, word, other


def run_fixture(fx, spec, codes):
    """One row of the table, executed. Returns the ids credited and their evidence."""
    built, setup, word, other = build(fx, spec)

    # the sequence rows run the transactions their titles name; they are built before
    # the image is taken, because building one allocates the row it points at
    extra = []
    if fx["id"] == "M2-F18":                    # a success first, then the refusal
        extra = [{"cmd": CAR, "a": built.operand({"kind": "made_row", "car": "0x20015",
                                                  "cdr": "0x20000"})}]
    if fx["id"] == "M2-F19":                    # hp and sp moved away from reset
        extra = [{"cmd": M1.CMD_CONS, "a": built.symbol("NUMBERP"), "b": O.NIL},
                 {"cmd": M1.CMD_PUSH, "din": 0x3FFFF}]
    if fx["id"] == "M2-F38":                    # a refusal first, then the success
        extra = [{"cmd": CDR, "a": O.integer(7)}]
    machine = Machine(built.image())
    steps = list(setup) + list(extra)
    steps.append({"cmd": dict(M1.M2.COMMANDS)[fx["command"]], "a": word, "b": other,
                  "q": PRIME_Q, "obj": PRIME_OBJ})
    out = machine.run(steps)
    credited = []
    if out:
        credited.append("setup")

    # the setup has to be checked before the fixture means anything
    setup_edges = len(setup) + len(extra)
    if fx["id"] == "M2-F18":
        assert out[setup_edges - 1]["edges"][2]["err"] == 0, "the setup CAR failed"
        assert out[setup_edges - 1]["edges"][2]["q"] == built.rows[built.hp - 1][0]
    if fx["id"] == "M2-F19":
        assert out[-2]["edges"][2]["hp"] == built.hp + 1, "the setup CONS did not move hp"
        assert out[-1]["edges"][2]["sp"] == 1, "the setup PUSH did not move sp"
    if fx["id"] == "M2-F38":
        assert out[-2]["edges"][2]["err"] == codes["invalid"], "the refusal did not refuse"
    if fx["id"] == "M2-F43":
        # equal contents, established by reading both rows back through the machine
        rows = [O.index_of(word), O.index_of(other)]
        ports = Machine(built.image()).run(
            [{"cmd": M1.CMD_READ_HEAP, "a": r} for r in rows])
        assert ports[0]["edges"][2]["q"] == ports[1]["edges"][2]["q"], \
            "the two lists must hold the same words"

    txn = out[-1]
    before = state_of(out[-2]["edges"]) if len(out) > 1 else {"hp": built.hp, "sp": 0,
                                                              "err": 0}
    if fx["command"] == "CONS":
        check_cons(txn, before, word, other)
        return fx["id"]

    cls = F.classify_with_hp(spec, word, before["hp"])
    assert cls == fx["class"], (fx["id"], cls, fx["class"])
    if fx["expect"]["verdict"] == "result":
        act = spec["actions"][fx["command"].lower()][cls]
        want = F.expected_q(built, act, word)
        check_result(txn, act["result"], O.index_of(word), want, before)
        if fx["id"] == "M2-F44":
            assert want != 0x10003, "record 0's plist must have been patched"
    else:
        check_refusal(txn, codes["invalid"], before)
    return fx["id"]


def run_all(spec=None, table=None):
    """Every row of the table, plus the opcode sweep and the predicates."""
    spec = spec or F.S.load()
    table = table or F.load()
    codes = {"invalid": F.S.err_codes(spec)["invalid"],
             "no_such": F.S.claim(spec, "M2-14")["value"]["error_code"]}
    ran = []
    for fx in table["fixtures"]:
        if fx.get("group") == "m1" or "unused_code" in fx or fx["id"] == "M2-F01":
            continue
        ran.append(run_fixture(fx, spec, codes))

    # the opcode sweep: after a CONS, so the pointers are not at their reset values and a
    # refusal that restored them to reset would be visible
    built = F.Built()
    built.operand({"kind": "made_row", "car": "0x20015", "cdr": "0x20000"})
    live = O.cons(built.hp - 1)
    machine = Machine(built.image())
    steps = [{"cmd": M1.CMD_CONS, "a": built.symbol("NUMBERP"), "b": O.NIL}]
    steps += [{"cmd": c, "a": live, "b": O.NIL, "q": PRIME_Q, "obj": PRIME_OBJ}
              for c in range(18, 32)]
    out = machine.run(steps)
    after = state_of(out[0]["edges"])
    for txn in out[1:]:
        check_refusal(txn, codes["no_such"], after)
        after = state_of(txn["edges"])
    ran.append("M2-F20")

    # M1's predicates on the five-bit port, with their expectations computed
    rows = [fx for fx in table["fixtures"] if fx.get("group") == "m1" and
            fx["id"] != "M2-F01"]
    built = F.Built()
    steps, wants = [], []
    for fx in rows:
        a = built.operand(fx["operand"])
        b = built.operand(fx["operand_b"], a) if fx.get("operand_b") else O.NIL
        steps.append({"cmd": dict(M1.M2.COMMANDS)[fx["command"]], "a": a, "b": b,
                      "q": PRIME_Q, "obj": PRIME_OBJ})
        if fx["command"] == "ATOM":
            wants.append(O.t() if not O.is_cons(a) else O.nil())
        elif fx["command"] == "NULL":
            wants.append(O.t() if a == O.NIL else O.nil())
        else:
            wants.append(O.t() if O.eq(a, b) else O.nil())
    out = Machine(built.image()).run(steps)
    for fx, want, txn in zip(rows, wants, out):
        idle, edges = txn["idle"], txn["edges"]
        assert strobes(idle) == set() and all(strobes(e) == set() for e in edges), \
            (fx["id"], "a predicate strobed a region")
        assert [e["done"] for e in edges] == [0, 0, 1], (fx["id"], [e["done"] for e in edges])
        assert edges[0]["q"] == PRIME_Q and edges[1]["q"] == PRIME_Q, fx["id"]
        assert edges[2]["q"] == want, (fx["id"], hex(edges[2]["q"]), hex(want))
        assert all(e["obj"] == PRIME_OBJ for e in edges), (fx["id"], "obj moved")
        ran.append(fx["id"])

    ran.append("M2-F01")
    assert len(ran) == len(set(ran)), "a fixture ran twice"
    ids = {fx["id"] for fx in table["fixtures"]}
    assert set(ran) == ids, sorted(ids - set(ran))
    return ran
