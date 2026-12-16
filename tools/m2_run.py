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

# What the host drives once the command has been accepted: a different, legal command and a
# different live cons. A path that reads `cmd`, `a`, `b` or `din` from the port instead of
# its latched copy produces this command's result, and every expectation still names the
# one that was accepted - so it fails instead of quietly agreeing.
DECOY = {"cmd": M1.CMD_READ_STACK, "a": O.cons(4), "b": O.cons(2), "din": 0x3FFFF}


class Machine:
    """One simulator, one script of transactions, sampled per edge."""

    def __init__(self, image, cls=None):
        # the class is a parameter so the same harness can drive M1: the differential test
        # compares the two machines through one script, and a second harness would be a
        # second set of assumptions about how a transaction is driven
        self.dut = (cls or M1.M2)(image)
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
                # IDLE with the request already asserted, before the latch: a strobe
                # gated by `start` would appear here and nowhere else, and the previous
                # version sampled only with start low, which made it invisible
                ctx.set(self.dut.start, 1)
                await ctx.delay(1e-9)
                armed = snapshot(ctx, self.dut)
                edges = []
                exec_high = exec_decoy = None
                for edge in range(3):
                    await ctx.tick()
                    if edge == 0:
                        # the EXEC cycle with the request still high: a path that samples
                        # `start` live is visible here
                        exec_high = snapshot(ctx, self.dut)
                        # then the host changes everything it drove while the request is
                        # STILL high: a bus selected by the request level, or by a live
                        # input instead of the latched one, differs here and not after the
                        # drop - comparing only across the drop could not tell the two apart
                        ctx.set(self.dut.cmd, DECOY["cmd"])
                        ctx.set(self.dut.a, DECOY["a"])
                        ctx.set(self.dut.b, DECOY["b"])
                        ctx.set(self.dut.din, DECOY["din"])
                        await ctx.delay(1e-9)
                        exec_decoy = snapshot(ctx, self.dut)
                        ctx.set(self.dut.start, 0)
                    edges.append(snapshot(ctx, self.dut))
                # the first edge after completion, with a new request already possible: a
                # `done` that stays high until the next issue cannot pass this
                ctx.set(self.dut.start, 0)
                await ctx.tick()
                after = snapshot(ctx, self.dut)
                out.append({"idle": idle, "armed": armed, "exec_high": exec_high,
                            "exec_decoy": exec_decoy, "edges": edges, "after": after})

        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out

    def run_earliest(self, steps):
        """Issue every request in the cycle where the previous `done` is still high.

        The completion edge leaves the machine in IDLE with done high, so a request already
        asserted in that cycle latches on the next edge and clears done with it. `run()`
        gives the machine an idle edge before the next request; this mode gives it none,
        and is what tells a machine that accepts the earliest request from one that waits
        for done to fall first. Each entry: done_before (done when the request was
        asserted), latch (the edge that latches: the EXEC cycle, strobes visible), busy
        (the edge after it, DONE entered), complete (done high, value captured).
        """
        out = []
        for step in steps:
            assert "q" not in step and "obj" not in step, \
                "run_earliest drives command inputs only; q and obj primes are not honoured"

        async def bench(ctx):
            for i, step in enumerate(steps):
                ctx.set(self.dut.cmd, step["cmd"])
                ctx.set(self.dut.a, step.get("a", 0))
                ctx.set(self.dut.b, step.get("b", 0))
                ctx.set(self.dut.din, step.get("din", 0))
                if i == 0:
                    ctx.set(self.dut.start, 0)
                    await ctx.tick()
                    ctx.set(self.dut.start, 1)
                    await ctx.delay(1e-9)
                done_before = snapshot(ctx, self.dut)
                await ctx.tick()                 # the edge that latches
                latch = snapshot(ctx, self.dut)
                ctx.set(self.dut.start, 0)
                ctx.set(self.dut.cmd, DECOY["cmd"])
                ctx.set(self.dut.a, DECOY["a"])
                ctx.set(self.dut.b, DECOY["b"])
                ctx.set(self.dut.din, DECOY["din"])
                await ctx.tick()
                busy = snapshot(ctx, self.dut)
                await ctx.tick()
                complete = snapshot(ctx, self.dut)
                out.append({"done_before": done_before, "latch": latch, "busy": busy,
                            "complete": complete})
                if i + 1 < len(steps):
                    # the next request is asserted HERE, in the DONE cycle: this is the
                    # earliest the host can ask
                    nxt = steps[i + 1]
                    ctx.set(self.dut.cmd, nxt["cmd"])
                    ctx.set(self.dut.a, nxt.get("a", 0))
                    ctx.set(self.dut.b, nxt.get("b", 0))
                    ctx.set(self.dut.din, nxt.get("din", 0))
                    ctx.set(self.dut.start, 1)
                    await ctx.delay(1e-9)

        self.sim.add_testbench(bench)
        self.sim.add_clock(1e-6)
        self.sim.run()
        return out


def snapshot(ctx, dut):
    snap = {"start": ctx.get(dut.start),
            "done": ctx.get(dut.done), "err": ctx.get(dut.err), "q": ctx.get(dut.q),
            "obj": ctx.get(dut.obj), "hp": ctx.get(dut.hp), "sp": ctx.get(dut.sp)}
    for name in REGIONS:
        region = getattr(dut, name)
        snap[name] = {"r_en": ctx.get(region.r_en), "w_en": ctx.get(region.w_en),
                      "r_addr": ctx.get(region.r_addr), "w_addr": ctx.get(region.w_addr),
                      "w_data": ctx.get(region.w_data)}
    return snap


def strobes(snap, kinds=("r_en", "w_en")):
    return {(name, kind) for name in REGIONS for kind in kinds if snap[name][kind]}


def check_addressed_read(txn, region, addr, want_q, before, tag):
    """A read of a named row: the strobe, the address, then the value.

    It is a full transaction, so it gets the same window: nothing moves but q, and q only
    on the capture edge. `before` carries the q it must move away from, so a read that
    happens to equal the previous value is not mistaken for no read at all.
    """
    edges = txn["edges"]
    check_edges(tag, txn)
    assert strobes(edges[0]) == {(region, "r_en")}, (tag, strobes(edges[0]))
    # and no second strobe anywhere after it: a path that repeated the read during DONE
    # would leave the right value in q and escape a check that only looks at the first edge
    assert strobes(edges[1]) == set() and strobes(edges[2]) == set(), \
        (tag, "a strobe after the read", strobes(edges[1]), strobes(edges[2]))
    assert edges[0][region]["r_addr"] == addr, (tag, edges[0][region]["r_addr"], addr)
    check_window(tag, txn, before, moves=("q",))
    # the value the capture must produce has to differ from the one it replaces: a read that
    # never happened and left q alone would otherwise pass against an equal expectation
    assert before["q"] != want_q, (tag, "the readback cannot tell a capture from no capture",
                                   hex(before["q"]), hex(want_q))
    assert edges[2]["q"] == want_q, (tag, hex(edges[2]["q"]), hex(want_q))


def held(samples, field, value):
    """A field that must not move on any sample."""
    return all(s[field] == value for s in samples)


def check_window(tag, txn, before, moves=()):
    """One contract for every transaction the runner scores.

    Every sample in the window - the armed IDLE cycle, the three EXEC/DONE edges and the
    capture - must hold every output at its previous value, except the fields named in
    `moves`, which may change on the capture edge and not before it. The parameter used to
    be split into `moves` and `capture`, but every caller passed the same fields in both, so
    the inner "moved at the end" branch was unreachable; one list says what is true.
    """
    samples = [txn["idle"], txn["armed"], txn["exec_high"], txn["exec_decoy"],
               *txn["edges"], txn["after"]]
    assert txn["idle"]["start"] == 0, (tag, "the idle sample was taken with start high")
    assert txn["armed"]["start"] == 1, (tag, "the armed sample was taken with start low")
    # the cycle after the latch, with the request still high: the one sample a path that
    # reads `start` live cannot survive, and the cycle the strobe has to be on already
    assert txn["exec_high"] is not None and txn["exec_high"]["start"] == 1, \
        (tag, "the EXEC cycle with the request high was not sampled")
    assert txn["exec_high"]["done"] == 0, (tag, "done on the cycle after the latch")
    # three samples of the same EXEC cycle: request high with the original inputs, request
    # high with the decoys, then request low with the decoys. A strobe or an address that
    # differs between them is selected by the request level or by a live input rather than
    # by the latched command - only the pair across the drop would have missed a path that
    # selects on `start`
    for other in (txn["exec_high"], txn["exec_decoy"]):
        assert strobes(other) == strobes(txn["edges"][0]), \
            (tag, "the strobe depends on the request or on a live input",
             strobes(other), strobes(txn["edges"][0]))
        for name in REGIONS:
            for key in ("r_addr", "w_addr", "w_data"):
                assert other[name][key] == txn["edges"][0][name][key], \
                    (tag, name, key, "the bus depends on the request or on a live input",
                     other[name][key], txn["edges"][0][name][key])
    # the first edge after completion: done low again, nothing strobing. A completion that
    # holds done until the next request is issued cannot pass this
    assert txn["after"]["start"] == 0, (tag, "the sample after completion was taken armed")
    assert txn["after"]["done"] == 0, (tag, "done stayed high after completion")
    assert strobes(txn["after"]) == set(), (tag, "a strobe after completion", strobes(txn["after"]))
    for field in ("q", "obj", "hp", "sp"):
        if field in moves:
            # the value may change on the capture edge and nowhere else - not on the
            # armed-EXEC sample, not on the first two edges, and it has to still be there
            # on the edge after completion. A result that appears at DONE and is cleared
            # on the next idle edge fails here
            for sample in [txn["idle"], txn["armed"], txn["exec_high"], txn["exec_decoy"],
                           txn["edges"][0], txn["edges"][1]]:
                assert sample[field] == before[field], (tag, field, "moved early")
            assert txn["after"][field] == txn["edges"][2][field], \
                (tag, field, "did not hold on the edge after completion",
                 hex(txn["after"][field]), hex(txn["edges"][2][field]))
        else:
            assert held(samples, field, before[field]), \
                (tag, field, [hex(x[field]) for x in samples])


def check_edges(tag, txn):
    """The edge contract: silent, silent, done, with the error clear on the last edge."""
    edges = txn["edges"]
    assert strobes(txn["idle"]) == set(), (tag, "strobe before the request")
    assert strobes(txn["armed"]) == set(), (tag, "strobe in the armed cycle")
    assert [e["done"] for e in edges] == [0, 0, 1], (tag, [e["done"] for e in edges])
    assert [e["err"] for e in edges] == [0, 0, 0], (tag, [e["err"] for e in edges])


def check_result(txn, region, addr, want_q, before):
    """An accepted read: the shape of the transaction, then its value."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set(), f"strobe before the command was issued: {strobes(idle)}"
    # the armed sample is the one with the request asserted and the machine still idle;
    # if it were a copy of the idle sample this assertion would pass for the wrong reason
    assert txn["armed"]["start"] == 1 and txn["idle"]["start"] == 0, \
        ("the armed sample is not armed", txn["armed"]["start"], txn["idle"]["start"])
    assert strobes(txn["armed"]) == set(), \
        f"strobe in IDLE with the request asserted: {strobes(txn['armed'])}"
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    # measured: err is cleared on the edge that latches the command, so the EXEC cycle
    # reads 0 whatever the last command left behind, and stays 0 for an acceptance
    assert idle["err"] == before["err"], (idle["err"], before["err"])
    assert [e["err"] for e in edges] == [0, 0, 0], [e["err"] for e in edges]
    assert strobes(edges[0]) == {(region, "r_en")}, (region, strobes(edges[0]))
    assert edges[0][region]["r_addr"] == addr, (region, edges[0][region]["r_addr"], addr)
    assert strobes(edges[1]) == set() and strobes(edges[2]) == set(), "a read lasts one edge"
    assert edges[0]["q"] == before["q"] and edges[1]["q"] == before["q"], \
        ("q moved before the capture edge", hex(edges[0]["q"]), hex(before["q"]))
    assert edges[2]["q"] == want_q, (hex(edges[2]["q"]), hex(want_q))
    check_window("result", txn, before, moves=("q",))
    assert edges[2]["hp"] == before["hp"], (edges[2]["hp"], before["hp"])
    assert edges[2]["sp"] == before["sp"], (edges[2]["sp"], before["sp"])


def check_refusal(txn, code, before):
    """A refusal: nothing strobes, on any edge, and nothing moves."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set(), f"strobe before the command was issued: {strobes(idle)}"
    # the armed sample is the one with the request asserted and the machine still idle;
    # if it were a copy of the idle sample this assertion would pass for the wrong reason
    assert txn["armed"]["start"] == 1 and txn["idle"]["start"] == 0, \
        ("the armed sample is not armed", txn["armed"]["start"], txn["idle"]["start"])
    assert strobes(txn["armed"]) == set(), \
        f"strobe in IDLE with the request asserted: {strobes(txn['armed'])}"
    for i, edge in enumerate(edges):
        assert strobes(edge) == set(), (i, strobes(edge))
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    # the previous error is visible until the latch edge clears it, then 0 in EXEC and
    # the new code from the edge that leaves EXEC onwards
    assert idle["err"] == before["err"], (idle["err"], before["err"])
    assert [e["err"] for e in edges] == [0, code, code], [e["err"] for e in edges]
    check_window("refusal", txn, before)


def check_predicate(txn, want_q, before, tag):
    """A predicate: nothing strobes, the common window, and a value that is not the old one.

    Used for every predicate row and for the NULL scrub between two readbacks. The scrubs
    used to get their own three assertions and the predicate rows their own set; both now
    go through the window every read and refusal goes through.
    """
    for sample in [txn["idle"], txn["armed"], txn["exec_high"], txn["exec_decoy"],
                   *txn["edges"], txn["after"]]:
        assert strobes(sample) == set(), (tag, "a predicate strobed a region", strobes(sample))
    assert [e["done"] for e in txn["edges"]] == [0, 0, 1], \
        (tag, [e["done"] for e in txn["edges"]])
    assert txn["idle"]["err"] == before["err"], (tag, txn["idle"]["err"], before["err"])
    assert [e["err"] for e in txn["edges"]] == [0, 0, 0], (tag, [e["err"] for e in txn["edges"]])
    check_window(tag, txn, before, moves=("q",))
    assert before["q"] != want_q, (tag, "cannot tell a capture from no capture",
                                   hex(before["q"]), hex(want_q))
    assert txn["edges"][2]["q"] == want_q, (tag, hex(txn["edges"][2]["q"]), hex(want_q))


def check_cons(txn, before, a, b):
    """CONS writes one row at hp and nothing else, and moves nothing else."""
    idle, edges = txn["idle"], txn["edges"]
    assert strobes(idle) == set() and strobes(txn["armed"]) == set(), strobes(idle)
    assert strobes(edges[0]) == {("heap", "w_en")}, strobes(edges[0])
    assert edges[0]["heap"]["w_addr"] == before["hp"], \
        (edges[0]["heap"]["w_addr"], before["hp"])
    # the payload the row is written with: two operands in one cell, and the check that a
    # wrong operand would fail rather than pass on the address alone
    assert edges[0]["heap"]["w_data"] == O.make_cell(a, b), \
        (hex(edges[0]["heap"]["w_data"]), hex(O.make_cell(a, b)))
    assert strobes(edges[1]) == set() and strobes(edges[2]) == set()
    assert [e["done"] for e in edges] == [0, 0, 1], [e["done"] for e in edges]
    assert idle["err"] == before["err"] and [e["err"] for e in edges] == [0, 0, 0], \
        (idle["err"], [e["err"] for e in edges])
    check_window("cons", txn, before, moves=("hp", "obj"))
    assert edges[2]["q"] == before["q"], "CONS moved q"
    assert edges[2]["hp"] == before["hp"] + 1
    assert edges[2]["obj"] == (O.TAG_CONS << O.TAG_SHIFT) | before["hp"]


def state_of(edges):
    """The state one transaction leaves, in the form every checker reads."""
    last = edges[-1]
    return {"hp": last["hp"], "sp": last["sp"], "err": last["err"],
            "q": last["q"], "obj": last["obj"]}


def build(fx, spec):
    """The model's image, the CONS steps that make the lists, and the two operands.

    A list is chained, not sprayed: the cdr of each CONS is the row the previous CONS
    built, so the machine ends up with the list the model predicted. Submitting each
    element with b=NIL (the previous version) built a column of one-element pairs and
    then scored a pointer into the model's imagination.
    """
    built = F.Built()
    steps = []

    def make(recipe, bound=None):
        if recipe.get("kind") == "same_as" or recipe.get("same_as"):
            return bound
        if recipe.get("kind") != "built_list":
            return built.operand(recipe)
        rows = []
        acc = O.NIL
        for name in reversed(recipe["elements"]):
            word = built.symbol(name)
            steps.append({"cmd": M1.CMD_CONS, "a": word, "b": acc})
            acc = built.cons(word, acc, machine=True)
            rows.append(O.index_of(acc))
        return O.cons(rows[-1] if recipe.get("take", "head") == "head" else rows[0])

    word = make(fx["operand"])
    other = make(fx["operand_b"], word) if fx.get("operand_b") else O.NIL
    return built, steps, word, other


def run_fixture(fx, spec, codes):
    """One row of the table, executed. Returns the id credited."""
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

    # One plan, and every check indexes it. The previous version rebuilt the order of the
    # transactions in a second list (`list(setup) + list(extra)`) and indexed the output
    # with that, while the readbacks and scrubs were inserted between the two: the two
    # orders agreed only while no fixture needed both a readback and an extra step.
    plan = [{"kind": "setup", "step": s} for s in setup]
    for i, row in enumerate(sorted(built.machine_rows)):
        if i:
            # scrub q between two readbacks, or a second read whose cell equals the first
            # result cannot be told from a read that never happened
            plan.append({"kind": "scrub", "step": {"cmd": M1.CMD_NULL, "a": O.NIL}})
        plan.append({"kind": "readback", "row": row,
                     "step": {"cmd": M1.CMD_READ_HEAP, "a": row}})
    for s in extra:
        plan.append({"kind": "extra", "step": s})
    plan.append({"kind": "scored",
                 "step": {"cmd": dict(M1.M2.COMMANDS)[fx["command"]], "a": word, "b": other}})
    if fx["command"] == "CONS":
        # the payload is only visible by reading the row back, and a CONS that writes the
        # wrong 36 bits at the right address would otherwise pass: follow it with a
        # READ_HEAP on the row it just allocated
        plan.append({"kind": "payload", "row": built.hp,
                     "step": {"cmd": M1.CMD_READ_HEAP, "a": built.hp}})
    # the prime is set before the first transaction and never again, so a refusal is
    # measured against the result the previous command really left in q
    plan[0]["step"].setdefault("q", PRIME_Q)
    plan[0]["step"].setdefault("obj", PRIME_OBJ)
    out = machine.run([entry["step"] for entry in plan])
    assert len(out) == len(plan), (fx["id"], len(out), len(plan))

    scored = next(i for i, e in enumerate(plan) if e["kind"] == "scored")
    boot = {"hp": built.boot_hp, "sp": 0, "err": 0, "q": PRIME_Q, "obj": PRIME_OBJ}
    before = [boot] + [state_of(out[i]["edges"]) for i in range(len(plan) - 1)]

    for i, entry in enumerate(plan):
        kind, step = entry["kind"], entry["step"]
        if kind in ("setup", "extra") and step.get("cmd") == M1.CMD_CONS:
            # every CONS is checked as a CONS, against the state the previous step left
            check_cons(out[i], before[i], step["a"], step["b"])
        elif kind == "scrub":
            # NULL of NIL is T. Checked as the predicate it is, not just for its final q:
            # the readback after it takes this transaction's ending state as its baseline
            check_predicate(out[i], O.t(), before[i], f"{fx['id']} scrub {i}")
        elif kind == "readback":
            row = entry["row"]
            check_addressed_read(out[i], "heap", row, O.make_cell(*built.rows[row]),
                                 before[i], f"{fx['id']} row {row}")
        elif kind == "payload":
            check_addressed_read(out[i], "heap", entry["row"], O.make_cell(word, other),
                                 before[i], f"{fx['id']} payload")

    if fx["id"] == "M2-F18":
        # the CAR that builds the row is a full read of that row, not just a final value
        i = next(j for j, e in enumerate(plan) if e["kind"] == "extra")
        row = built.hp - 1
        check_result(out[i], "heap", row, built.rows[row][0], before[i])
    if fx["id"] == "M2-F19":
        i = next(j for j, e in enumerate(plan)
                 if e["kind"] == "extra" and e["step"]["cmd"] == M1.CMD_PUSH)
        push = out[i]
        assert push["edges"][2]["err"] == 0, "the setup PUSH failed"
        assert push["edges"][2]["sp"] == 1, "the setup PUSH did not move sp"
        assert strobes(push["edges"][0]) == {("stack", "w_en")}
    if fx["id"] == "M2-F38":
        # the setup CDR is a refusal, checked as one, and the next plan entry is the scored
        # CAR: the index comes from the plan, not from a count of steps that forgot the
        # readbacks
        i = next(j for j, e in enumerate(plan) if e["kind"] == "extra")
        assert str(plan[i]["step"].get("cmd")) == str(CDR), plan[i]
        assert plan[i + 1]["kind"] == "scored", plan[i + 1]
        check_refusal(out[i], codes["invalid"], before[i])
        car = out[scored]
        assert car["idle"]["err"] == codes["invalid"], \
            ("F38: the scored CAR does not start from the refusal", car["idle"]["err"])
        assert car["armed"]["err"] == codes["invalid"], \
            ("F38: the armed sample lost the error", car["armed"]["err"])
    if fx["id"] == "M2-F43":
        # distinct pointers, both reading the same packed cell
        rows = [O.index_of(word), O.index_of(other)]
        assert rows[0] != rows[1], "the two lists must be separate pairs"
        got = [out[i]["edges"][2]["q"] for i, e in enumerate(plan)
               if e["kind"] == "readback" and e["row"] in rows]
        assert len(got) == 2 and got[0] == got[1], (fx["id"], [hex(g) for g in got])

    txn = out[scored]
    before = before[scored]

    if fx["command"] == "CONS":
        check_cons(txn, before, word, other)
        return fx["id"]

    if fx["command"] in ("ATOM", "EQ", "NULL", "CHECK"):
        # a predicate has no action table: its answer comes from the classifier's own
        # helpers, and it goes through the same predicate check as the scrubs
        if fx["command"] == "ATOM":
            want = O.t() if not O.is_cons(word) else O.nil()
        elif fx["command"] == "NULL":
            want = O.t() if word == O.NIL else O.nil()
        elif fx["command"] == "EQ":
            want = O.t() if O.eq(word, other) else O.nil()
        else:
            raise AssertionError(f"{fx['id']}: CHECK has no expectation model")
        check_predicate(txn, want, before, fx["id"])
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
        want = fx["expect"].get("err")
        if want is None:
            want = codes["invalid"]
        # the spec's own action for this class may name a different refusal: if it does,
        # the panel would print one code while the machine raised another
        # the effective action, wildcard included: the renderer resolves "*" and the
        # runner has to resolve it the same way or the panel can print another code
        act = F.S.action(spec, fx["command"].lower(), cls)
        if isinstance(act, dict) and act.get("refuse") is not None:
            named = act["refuse"]
            resolved = codes.get(named, named) if isinstance(named, str) else named
            assert resolved == want, (fx["id"], named, resolved, want)
        check_refusal(txn, want, before)
    return fx["id"]


def run_all(spec=None, table=None):
    """Every row of the table, plus the opcode sweep and the predicates."""
    spec = spec or F.S.load()
    table = table or F.load()
    codes = dict(F.S.err_codes(spec))
    codes["no_such"] = F.S.claim(spec, "M2-14")["value"]["error_code"]
    ran = []
    for fx in table["fixtures"]:
        if "unused_code" in fx:
            continue                     # the sweep below, which needs its own script
        ran.append(run_fixture(fx, spec, codes))

    # the opcode sweep: after a CONS, so the pointers are not at their reset values and a
    # refusal that restored them to reset would be visible
    sweep = [fx for fx in table["fixtures"] if fx.get("id") == "M2-F20"][0]
    codes_list = sweep["unused_code"]
    built, setup_steps, live, _ = build(sweep, spec)
    machine = Machine(built.image())
    steps = [dict(step) for step in setup_steps]
    steps[0]["q"] = PRIME_Q
    steps[0]["obj"] = PRIME_OBJ
    steps += [{"cmd": c, "a": live, "b": O.NIL} for c in codes_list]
    out = machine.run(steps)
    # the operand is live only if the setup CONS succeeded, wrote its row and moved hp
    for i, txn in enumerate(out[:len(setup_steps)]):
        step = setup_steps[i]
        assert step["cmd"] == M1.CMD_CONS, ("the sweep's setup is not a CONS", step)
        check_cons(txn, {"hp": built.boot_hp + i, "sp": 0, "err": 0, "q": PRIME_Q,
                         "obj": PRIME_OBJ}, step["a"], step["b"])
    last = state_of(out[len(setup_steps) - 1]["edges"])
    assert last["hp"] == built.hp, ("the sweep's setup did not reach the modelled row", last)
    after = last
    for txn in out[len(setup_steps):]:
        check_refusal(txn, codes["no_such"], after)
        assert txn["edges"][2]["hp"] == last["hp"], "a refused code moved hp"
        after = state_of(txn["edges"])
    ran.append("M2-F20")

    # F01 is run by run_fixture like every other row now, so nothing is credited
    # without having been executed
    assert len(ran) == len(set(ran)), "a fixture ran twice"
    ids = {fx["id"] for fx in table["fixtures"]}
    assert set(ran) == ids, sorted(ids - set(ran))
    return ran
