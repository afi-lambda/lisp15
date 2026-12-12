"""Two CONS commands edge by edge, captured from the running machine.

The figure exists for one question the state graph cannot answer: what does a
refused command leave untouched? So the successful command and the refused one
are drawn on the same three-edge ruler, with the same cells.

Two details it insists on:

- A capture is not the same as a change of value. `q` holds in both lanes, so a
  flat `q` trace would show nothing; the card that actually captured is marked.
- The error is latched on the capture edge, not when the strobes are asserted,
  so `err` appears in the third column only.

Every number comes from the simulator; the script refuses to draw if the
machine stops doing what the figure says.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from amaranth.sim import Simulator  # noqa: E402

import render_diagrams as d  # noqa: E402
from lisp15 import boot  # noqa: E402
from lisp15.m1 import CMD_CONS, M1  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", "arch")

NIL = 0x20000            # SYMBOL 0
CONS_RESERVED = 0x1F0CF  # 01 | row 207 with bits 15:12 set
CONS_207 = 0x100CF       # what the successful command returns
HEAP_0 = 0x000000000     # the row every cons row starts as
HP0 = 207                # the boot image ends here
BLUE, ORANGE, GREY = "#2563eb", "#c2410c", "#94a3b8"


def snap(ctx, dut):
    return {
        "cmd": ctx.get(dut.cmd),
        "a": ctx.get(dut.a),
        "hp": ctx.get(dut.hp),
        "q": ctx.get(dut.q),
        "obj": ctx.get(dut.obj),
        "err": ctx.get(dut.err),
        "done": ctx.get(dut.done),
        "w_en": ctx.get(dut.heap.w_en),
        "w_addr": ctx.get(dut.heap.w_addr),
        "r_en": ctx.get(dut.heap.r_en),
    }


def run(cmd, a, b):
    dut = M1(boot.build_boot())
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    out = {}

    async def bench(ctx):
        await ctx.tick()
        out["idle"] = snap(ctx, dut)

        ctx.set(dut.start, 0)
        ctx.set(dut.cmd, cmd)
        ctx.set(dut.a, a)
        ctx.set(dut.b, b)
        await ctx.tick()

        # the edge that latches the command is the edge that enters EXEC, so
        # the latched registers and the asserted strobes are one instant
        ctx.set(dut.start, 1)
        await ctx.tick()
        ctx.set(dut.start, 0)
        out["exec"] = snap(ctx, dut)        # strobes live, write commits here

        await ctx.tick()
        out["decide"] = snap(ctx, dut)      # err has landed, capture has not

        await ctx.tick()
        out["done"] = snap(ctx, dut)

    sim.add_testbench(bench)
    sim.run()
    return out


def card(b, x, y, w, h, title, rows, accent=None, note=None):
    b.append(d.rect(x, y, w, h, "#ffffff", accent or "#cbd5e1",
                    rx=6, sw=1.8 if accent else 1.2))
    if accent:
        b.append(d.rect(x, y, w, 26, accent, "none", rx=6))
        b.append(d.rect(x, y + 18, w, 8, accent, "none", rx=0))
        b.append(d.text(x + 12, y + 18, title, 11, "#ffffff", weight="bold"))
    else:
        b.append(d.text(x + 12, y + 18, title, 11, d.MUTED, weight="bold"))
    for i, (k, v, colour) in enumerate(rows):
        b.append(d.text(x + 12, y + 48 + i * 18, k, 10, d.MUTED, mono=True))
        b.append(d.text(x + 116, y + 48 + i * 18, v, 10, colour or d.INK,
                        mono=True, weight="bold" if colour else "normal"))
    if note:
        b.append(d.text(x + 12, y + h - 10, note, 10, accent or d.MUTED))


def main():
    ok = run(CMD_CONS, NIL, NIL)
    no = run(CMD_CONS, CONS_RESERVED, NIL)

    # the figure is a claim about the machine
    assert ok["exec"]["hp"] == HP0 and ok["done"]["hp"] == HP0 + 1, ok["done"]
    assert ok["done"]["obj"] == CONS_207, ok["done"]
    assert ok["exec"]["w_en"] == 1 and ok["exec"]["w_addr"] == HP0, ok["exec"]
    assert ok["done"]["err"] == 0 and ok["done"]["q"] == 0
    assert no["done"]["hp"] == HP0 and no["done"]["obj"] == 0, no["done"]
    assert no["exec"]["w_en"] == 0, no["exec"]
    assert no["decide"]["err"] == 4 and no["decide"]["done"] == 0, no["decide"]
    assert no["done"]["err"] == 4, no["done"]
    assert ok["decide"]["err"] == 0 and ok["decide"]["done"] == 0
    assert ok["done"]["q"] == no["done"]["q"] == 0

    W, H = 1220, 700
    b = d.head(W, H, "One command, three edges, twice",
               "the same CONS, once with two atoms and once with an operand "
               "that is not an object")
    cols = [("edge 1 · latch", 250), ("edge 2 · execute", 570),
            ("edge 3 · capture", 890)]
    for title, x in cols:
        b.append(d.text(x + 150, 104, title, 12, d.INK, anchor="middle", weight="bold"))
        b.append(d.line(x, 116, x + 300, 116, GREY, 1, marker=False))

    def lane(y, label, sub, s, ok_lane):
        b.append(d.text(40, y + 18, label, 13, d.INK, weight="bold"))
        b.append(d.text(40, y + 38, sub, 10, d.MUTED, mono=True))

        card(b, 250, y, 300, 150, "latched request", [
            ("cmd", "CONS (1)", None),
            ("a", f"0x{s['exec']['a']:05X}", None),
            ("hp", str(s["exec"]["hp"]), None),
            ("q, obj", "held", d.MUTED),
        ])

        if ok_lane:
            card(b, 570, y, 300, 150, "heap write asserted", [
                ("heap.w_en", "1", ORANGE),
                ("w_addr", str(s["exec"]["w_addr"]), ORANGE),
                ("w_data", "NIL | NIL", ORANGE),
                ("heap.r_en", "0", None),
            ], accent=ORANGE, note="one edge later the row is in memory")
        else:
            card(b, 570, y, 300, 150, "no write", [
                ("heap.w_en", "0", None),
                ("w_addr", "-", d.MUTED),
                ("w_data", "-", d.MUTED),
                ("heap.r_en", "0", None),
            ], note="the operand is not an object, so nothing is stored")

        if ok_lane:
            card(b, 890, y, 300, 150, "captured", [
                ("obj", f"0x{s['done']['obj']:05X}", BLUE),
                ("hp", f"{HP0} → {s['done']['hp']}", BLUE),
                ("q", "held", d.MUTED),
                ("err, done", f"{s['done']['err']}, {s['done']['done']}", None),
            ], accent=BLUE, note="q did not change, yet a capture happened")
        else:
            card(b, 890, y, 300, 150, "captured", [
                ("obj", "held at 0", d.MUTED),
                ("hp", f"{HP0} → {s['done']['hp']}", None),
                ("q", "held", d.MUTED),
                ("err, done", f"{s['decide']['err']}, {s['done']['done']}", ORANGE),
            ], accent=ORANGE, note="err landed one edge earlier than done")

    lane(140, "CONS  NIL, NIL", "0x20000, 0x20000", ok, True)
    lane(320, "CONS  0x1F0CF, NIL", "reserved bits set in a cons word", no, False)

    b.append(d.line(40, 500, 1180, 500, "#cbd5e1", 1, marker=False))
    b.append(d.text(40, 528, "What the comparison says", 12, d.INK, weight="bold"))
    for i, s in enumerate([
            "The refused command changed no pointer and captured no object; it still "
            "reached the capture edge and raised done, with err = 4.",
            "Row 207 is written during execute; hp advances only on the capture edge, "
            "so a failed CONS cannot leave a half-allocated row.",
            "q holds in both lanes: a trace of q alone cannot tell a capture from a "
            "command that captured nothing. The capture is on obj, not on q.",
            "err lands at the end of execute, one edge before done rises: a host that "
            "waits for done always reads a settled error."]):
        b.append(d.text(40, 556 + i * 24, "•  " + s, 11, d.INK))
    b.append(d.text(40, 664, "numbers read from the module with amaranth's simulator; "
                             "the script asserts each of them before drawing",
                    10, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-traces.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
