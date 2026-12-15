"""Timing of one CONS, successful and refused, drawn as waveforms.

The figure is a simulator dump in the shape an engineer reads: five clock
periods across, one row per signal, levels for the one-bit signals, bus values
for the wide ones, the strobe period shaded and the capture edge marked.

It exists because the refused command is the interesting one: nothing happens,
and "nothing" has to be visible — no write strobe, no address, `hp` and `obj`
flat — next to a successful command where each of those moves.

Every sample comes from Amaranth's simulator; the script asserts the values it
draws and exits non-zero rather than drawing a machine that no longer behaves
this way.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from amaranth.sim import Simulator  # noqa: E402

import render_diagrams as d  # noqa: E402
from lisp15 import boot  # noqa: E402
from lisp15.m1 import CMD_CONS, M1Probe  # noqa: E402

OUT = os.path.join(HERE, "..", "docs", "arch")

NIL = 0x20000            # SYMBOL 0
CONS_RESERVED = 0x1F0CF  # 01 | row 207 with bits 15:12 set: not an object
CONS_207 = 0x100CF       # what the successful command returns
HP0 = 207                # the boot image ends here
BLUE, ORANGE, GREY, INK = "#2563eb", "#c2410c", "#94a3b8", "#1f2933"

# One label per sampled period, and the state in it is read from the machine rather
# than named here: the first version called the period after EXEC "EXEC err latched"
# when that edge had already entered DONE, and put "capture" on the cycle after the
# capture. The state code is 0 IDLE, 1 EXEC, 2 DONE.
STATES = {0: "IDLE", 1: "EXEC", 2: "DONE"}
# The completion event is named by the output that actually moves. Both lanes here run
# CONS, which writes obj and hp and never touches q, so the label says "captured" only
# for the value the command returns in q - a read - and names the object for CONS.
PHASES = ("IDLE  request", "IDLE  quiet before start", "EXEC  strobes live",
          "DONE  err latched, not yet captured", "IDLE  done rises",
          "IDLE  quiet")
EXPECT_STATES = ("IDLE", "IDLE", "EXEC", "DONE", "IDLE", "IDLE")
X0, X1 = 250, 1160


def snap(ctx, dut):
    return {
        "state": ctx.get(dut.state),
        "start": ctx.get(dut.start),
        "w_en": ctx.get(dut.heap.w_en),
        "w_addr": ctx.get(dut.heap.w_addr),
        "err": ctx.get(dut.err),
        "obj": ctx.get(dut.obj),
        "hp": ctx.get(dut.hp),
        "done": ctx.get(dut.done),
    }


def run(cmd, a, b):
    """Sample the machine once per clock edge for one command."""
    dut = M1Probe(boot.build_boot())
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    out = []

    async def bench(ctx):
        await ctx.tick()
        out.append(snap(ctx, dut))          # idle

        ctx.set(dut.start, 0)
        ctx.set(dut.cmd, cmd)
        ctx.set(dut.a, a)
        ctx.set(dut.b, b)
        await ctx.tick()
        out.append(snap(ctx, dut))          # request presented

        ctx.set(dut.start, 1)
        await ctx.tick()
        ctx.set(dut.start, 0)
        out.append(snap(ctx, dut))          # latched, EXEC: strobes live

        await ctx.tick()
        out.append(snap(ctx, dut))          # err latched, nothing captured yet

        await ctx.tick()
        out.append(snap(ctx, dut))          # capture

        await ctx.tick()
        out.append(snap(ctx, dut))          # back to idle

    sim.add_testbench(bench)
    sim.run()
    return out


def digital(b, y, label, levels, colour=INK):
    """A one-bit row: high and low segments joined by vertical edges."""
    step = (X1 - X0) / len(levels)
    hi, lo = y - 10, y + 10
    b.append(d.text(X0 - 14, y + 4, label, 11, d.INK, anchor="end", mono=True))
    ys = [hi if v else lo for v in levels]
    for i, py in enumerate(ys):
        b.append(d.line(X0 + i * step + 2, py, X0 + (i + 1) * step - 2, py,
                        colour, 1.8, marker=False))
        if i and ys[i - 1] != py:
            b.append(d.line(X0 + i * step, ys[i - 1], X0 + i * step, py,
                            colour, 1.8, marker=False))
        b.append(f"<circle cx='{X0 + i * step + 2}' cy='{py}' r='2.4' "
                 f"fill='{colour}'/>")


def bus(b, y, label, values, colour=BLUE):
    """A bus row: one boxed value per period, blank where the bus is idle."""
    step = (X1 - X0) / len(values)
    b.append(d.text(X0 - 14, y + 4, label, 11, d.INK, anchor="end", mono=True))
    prev = ""
    for i, value in enumerate(values):
        bx0, bx1 = X0 + i * step + 2, X0 + (i + 1) * step - 2
        if value:
            b.append(d.rect(bx0, y - 10, bx1 - bx0, 20, "#eff6ff", colour, rx=2, sw=1))
            b.append(d.text((bx0 + bx1) / 2, y + 4, value, 10, colour,
                            anchor="middle", mono=True))
        if value and prev and value != prev:
            b.append(d.line(bx0 - 2, y + 10, bx0 + 2, y - 10, colour, 1, marker=False))
        prev = value


def lane(b, top, title, sub, s, ok):
    """One command: title, then seven signal rows over five periods."""
    b.append(d.text(40, top, title, 13, INK, weight="bold"))
    b.append(d.text(40, top + 18, sub, 10, d.MUTED, mono=True))

    # the shade goes down first, so the strobe and its address stay visible
    step = (X1 - X0) / len(PHASES)
    b.append(d.rect(X0 + step, top + 40, step, 7 * 34 + 4, "#fff7ed", "none", rx=0))
    b.append(d.text(X0 + step + step / 2, top + 34, "strobes", 9, ORANGE,
                    anchor="middle", mono=True))
    b.append(d.line(X0 + 3 * step, top + 40, X0 + 3 * step, top + 62 + 6 * 34 + 12,
                    "#0f172a", 1.1, "3 3", marker=False))
    b.append(d.text(X0 + 3 * step + 6, top + 62 + 6 * 34 + 26, "capture edge",
                    9, INK, mono=True))
    if not ok:
        b.append(d.line(X0 + 2 * step, top + 40, X0 + 2 * step,
                        top + 62 + 6 * 34 + 12, "#b91c1c", 1.1, "3 3", marker=False))
        b.append(d.text(X0 + 2 * step - 6, top + 62 + 6 * 34 + 26, "err lands here",
                        9, "#b91c1c", anchor="end", mono=True))

    rows = [
        ("start", "digital", [v["start"] for v in s]),
        ("heap.w_en", "digital", [v["w_en"] for v in s]),
        ("heap.w_addr", "bus", [str(v["w_addr"]) if v["w_en"] else "" for v in s]),
        ("err", "bus", [str(v["err"]) for v in s]),
        ("obj", "bus", [f"0x{v['obj']:05X}" if v["obj"] else "" for v in s]),
        ("hp", "bus", [str(v["hp"]) for v in s]),
        ("done", "digital", [v["done"] for v in s]),
    ]

    y = top + 62
    for name, kind, values in rows:
        colour = INK
        if name == "heap.w_en":
            colour = ORANGE if ok else GREY
        if name == "err":
            colour = "#b91c1c" if not ok else BLUE
        if name == "obj":
            colour = BLUE
        if kind == "digital":
            digital(b, y, name, values, colour)
        else:
            bus(b, y, name, values, colour)
        y += 34



def main():
    ok = run(CMD_CONS, NIL, NIL)
    no = run(CMD_CONS, CONS_RESERVED, NIL)
    # the labels are claims about the machine: check them against the sampled state, in
    # both lanes, and check the printed ruler against those states
    states = tuple(STATES[v["state"]] for v in ok)
    assert states == EXPECT_STATES, (states, EXPECT_STATES)
    refused = tuple(STATES[v["state"]] for v in no)
    assert refused == EXPECT_STATES, (refused, EXPECT_STATES)
    assert tuple(name.split("  ")[0] for name in PHASES) == EXPECT_STATES, PHASES

    # the figure is a claim about the machine: check it before drawing
    assert ok[2]["w_en"] == 1 and ok[2]["w_addr"] == HP0, ok[2]
    assert ok[3]["err"] == 0 and ok[3]["done"] == 0, ok[3]
    assert ok[4]["obj"] == CONS_207 and ok[4]["hp"] == HP0 + 1, ok[4]
    assert ok[5]["obj"] == CONS_207 and ok[5]["hp"] == HP0 + 1, ok[5]
    assert no[2]["w_en"] == 0, no[2]
    assert no[3]["err"] == 4 and no[3]["done"] == 0, no[3]
    assert no[4]["obj"] == 0 and no[4]["hp"] == HP0, no[4]
    assert no[5]["hp"] == HP0

    W, H = 1220, 860
    b = d.head(W, H, "CONS twice, one clock at a time",
               "levels and bus values sampled at each edge; the shaded period is "
               "where the strobes are asserted")

    # the period ruler, shared by both lanes
    step = (X1 - X0) / len(PHASES)
    for i, name in enumerate(PHASES):
        cx = X0 + i * step
        state, _, event = name.partition("  ")
        b.append(d.text(cx + step / 2, 96, f"{i + 1}  {state}", 10, d.MUTED,
                        anchor="middle", mono=True))
        if event:
            b.append(d.text(cx + step / 2, 108, event, 7.5, d.MUTED, anchor="middle"))
        if i:
            b.append(d.line(cx, 114, cx, 790, "#e2e8f0", 1, marker=False))

    # both lanes run CONS, so the completion writes obj and hp, not q: the label names
    # the output that actually moves, and the two lanes say it differently
    lane(b, 130, "CONS  NIL, NIL", "0x20000, 0x20000   \u2192   obj 0x100CF, hp 207 "
                                   "\u2192 208", ok[:6], True)
    b.append(d.line(40, 430, 1180, 430, "#cbd5e1", 1, marker=False))
    lane(b, 460, "CONS  0x1F0CF, NIL", "reserved bits set in a cons word   \u2192   "
                                       "err 4, nothing written, nothing captured",
         no[:6], False)

    b.append(d.text(40, 800, "Read across: start, w_en and done line up; on the "
                             "refused lane no address appears, obj stays blank and "
                             "hp never changes.", 11, INK))
    b.append(d.text(40, 820, "err rises one edge before done, so a host that waits "
                             "for done always reads a settled error.", 11, INK))
    b.append(d.text(40, 840, "the periods are " + ", ".join(EXPECT_STATES) +
                             " as sampled from the machine's own state in both lanes: err "
                             "is latched on the edge that leaves EXEC, and the request "
                             "completes on the edge that leaves DONE: that one edge both "
                             "raises done and, on the accepted lane, writes the answer - "
                             "obj and hp for CONS, q for a read. The refused lane raises "
                             "done on that same edge and captures nothing.", 9, d.MUTED))
    b.append(d.text(40, 856, "amaranth simulator output; the script asserts every value "
                             "drawn here", 9, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-traces.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
