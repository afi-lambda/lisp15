"""Timing of one CONS, successful and refused, drawn as waveforms.

The figure is a simulator dump in the shape an engineer reads: six clock
periods across, one row per signal, levels for the one-bit signals, bus values
for the wide ones, the strobe period shaded and the completion edge marked.

It exists because the refused command is the interesting one: nothing happens,
and "nothing" has to be visible — no write strobe, no address, `hp` and `obj`
flat — next to a successful command where each of those moves.

Every sample comes from Amaranth's simulator, and every marker is placed at an
index those samples produced: the shading on the periods where `w_en` reads 1,
the error marker on the first period where `err` is non-zero, the completion
marker on the period where `done` first reads 1. The words beside the markers
come from the same samples, so a label cannot drift away from the period it sits
on. The script asserts what it samples and where it places each marker, and exits
non-zero rather than drawing a machine that no longer behaves this way. The lane
titles, the shared ruler's wording and the footnotes are written by hand; the ones
that state a fact the samples can be asked about are checked in
tests/test_figures.py against the SVG.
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

OUT = os.environ.get("LISP15_FIGURE_OUT") or os.path.join(HERE, "..", "docs", "arch")
# the panel gate points this at a temporary directory so it can compare a render with
# the committed bytes without writing into the working tree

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
# The events a shared ruler may name are the ones both lanes do. What differs between
# the lanes - the strobe, the error, what the completion captured - is annotated per
# lane from that lane's own samples, because one shared phrase was false in one lane.
PHASES = ("IDLE  quiet", "IDLE  request, start low", "EXEC",
          "DONE  err settled", "IDLE  done rises", "IDLE  quiet")
EXPECT_STATES = ("IDLE", "IDLE", "EXEC", "DONE", "IDLE", "IDLE")
LANE_TOPS = (130, 480)          # accepted lane, then the refused one
X0, X1 = 250, 1160
STEP = (X1 - X0) / len(PHASES)
ROW = 34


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
        out.append(snap(ctx, dut))          # request presented, start still low

        ctx.set(dut.start, 1)
        await ctx.tick()
        out.append(snap(ctx, dut))          # latched, EXEC. The sample is taken
        ctx.set(dut.start, 0)               # before start falls: taken after it,
                                            # the start row would be a flat line
                                            # in a figure that says the request is here

        await ctx.tick()
        out.append(snap(ctx, dut))          # err settled, nothing captured yet

        await ctx.tick()
        out.append(snap(ctx, dut))          # completion: done rises, capture

        await ctx.tick()
        out.append(snap(ctx, dut))          # back to idle

    sim.add_testbench(bench)
    sim.run()
    return out


def done_edge(s):
    """The first period whose sample reads done high: where the completion landed."""
    return next(i for i, v in enumerate(s) if v["done"])


def err_edge(s):
    """The first period whose sample carries an error, or None when there is none."""
    return next((i for i, v in enumerate(s) if v["err"]), None)


def strobe_periods(s):
    """The periods whose sample reads the heap write strobe high."""
    return [i for i, v in enumerate(s) if v["w_en"]]


def strobe_text(s):
    """The strobe label this lane's samples support."""
    return "strobes" if strobe_periods(s) else "no strobe"


def completion(s):
    """What the completion edge captured, in the words the samples support.

    Both lanes here run CONS, which writes obj and hp and never touches q, so the
    label names the outputs that actually moved. The refused lane moves none.
    """
    cap = done_edge(s)
    before, after = s[cap - 1], s[cap]
    moved = [name for name in ("obj", "hp") if after[name] != before[name]]
    if not moved:
        return "done rises; nothing captured"
    if len(moved) == 1:
        return f"done rises; {moved[0]} captures"
    return "done rises; " + " and ".join(moved) + " capture"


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


def lane(b, top, title, sub, s):
    """One command: title, then seven signal rows with the markers on its own events."""
    b.append(d.text(40, top, title, 13, INK, weight="bold"))
    b.append(d.text(40, top + 18, sub, 10, d.MUTED, mono=True))

    shade_top, rows_top = top + 40, top + 72
    last_row = rows_top + 6 * ROW
    marker_bottom, label_y = last_row + 12, last_row + 24
    strobe_at = strobe_periods(s)
    # the shade goes down first, so the strobe and its address stay visible, and it
    # covers exactly the periods whose sample reads w_en high
    for i in strobe_at:
        b.append(d.rect(X0 + i * STEP, shade_top, STEP, marker_bottom - shade_top,
                        "#fff7ed", "none", rx=0))
    ex = EXPECT_STATES.index("EXEC")
    centre = X0 + (strobe_at[0] if strobe_at else ex) * STEP + STEP / 2
    b.append(d.text(centre, top + 34, strobe_text(s), 9,
                    ORANGE if strobe_at else GREY, anchor="middle", mono=True))

    cap = done_edge(s)
    b.append(d.line(X0 + cap * STEP, shade_top, X0 + cap * STEP, marker_bottom,
                    "#0f172a", 1.1, "3 3", marker=False))
    b.append(d.text(X0 + cap * STEP + 6, label_y, "capture edge", 9, INK, mono=True))
    b.append(d.text(X0 + cap * STEP + 6, label_y + 14, completion(s), 9,
                    INK if strobe_at else d.MUTED))

    at = err_edge(s)
    if at is not None:
        b.append(d.line(X0 + at * STEP, shade_top, X0 + at * STEP, marker_bottom,
                        "#b91c1c", 1.1, "3 3", marker=False))
        b.append(d.text(X0 + at * STEP - 6, label_y, "err latched here", 9,
                        "#b91c1c", anchor="end", mono=True))

    rows = [
        ("start", "digital", [v["start"] for v in s]),
        ("heap.w_en", "digital", [v["w_en"] for v in s]),
        ("heap.w_addr", "bus", [str(v["w_addr"]) if v["w_en"] else "" for v in s]),
        ("err", "bus", [str(v["err"]) for v in s]),
        ("obj", "bus", [f"0x{v['obj']:05X}" if v["obj"] else "" for v in s]),
        ("hp", "bus", [str(v["hp"]) for v in s]),
        ("done", "digital", [v["done"] for v in s]),
    ]

    y = rows_top
    for name, kind, values in rows:
        colour = INK
        if name == "heap.w_en":
            colour = ORANGE if strobe_at else GREY
        if name == "err":
            colour = "#b91c1c" if err_edge(s) is not None else BLUE
        if name == "obj":
            colour = BLUE
        if kind == "digital":
            digital(b, y, name, values, colour)
        else:
            bus(b, y, name, values, colour)
        y += ROW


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

    # the request is on the page, and in the period the ruler calls EXEC
    assert ok[2]["start"] == 1 and states[2] == "EXEC", ok[2]
    # the markers are on the events the samples show, in both lanes
    assert done_edge(ok) == done_edge(no) == 4, (done_edge(ok), done_edge(no))
    assert strobe_periods(ok) == [2], strobe_periods(ok)
    assert strobe_periods(no) == [], strobe_periods(no)
    assert err_edge(ok) is None and err_edge(no) == 3, (err_edge(ok), err_edge(no))
    # the error settles one edge before the completion - and is still there when done
    # rises: an error that pulsed in DONE and cleared at completion would pass a check
    # made only at the first non-zero sample
    assert no[done_edge(no)]["err"] == 4, no[done_edge(no)]
    # "obj stays blank and hp never changes" is about the whole refused lane, not one
    # sample: an obj that flashed in EXEC and cleared would pass a completion-only check
    assert [v["obj"] for v in no] == [0] * len(no), no
    assert [v["hp"] for v in no] == [HP0] * len(no), no
    # and the words the markers carry are computed from those same samples
    assert completion(ok) == "done rises; obj and hp capture", completion(ok)
    assert completion(no) == "done rises; nothing captured", completion(no)
    assert strobe_text(ok) == "strobes" and strobe_text(no) == "no strobe"
    # the shared ruler says only what both lanes do; the capture is named per lane
    assert PHASES[4].split("  ")[1] == "done rises"
    assert ok[4]["done"] == 1 and no[4]["done"] == 1

    W, H = 1220, 900
    b = d.head(W, H, "CONS twice, one clock at a time",
               "levels and bus values sampled at each edge; every marker sits on the "
               "period its own samples name")

    # the period ruler, shared by both lanes
    for i, name in enumerate(PHASES):
        cx = X0 + i * STEP
        state, _, event = name.partition("  ")
        b.append(d.text(cx + STEP / 2, 96, f"{i + 1}  {state}", 10, d.MUTED,
                        anchor="middle", mono=True))
        if event:
            b.append(d.text(cx + STEP / 2, 108, event, 7.5, d.MUTED, anchor="middle"))
        if i:
            b.append(d.line(cx, 114, cx, 790, "#e2e8f0", 1, marker=False))

    lane(b, LANE_TOPS[0], "CONS  NIL, NIL", "0x20000, 0x20000   \u2192   obj 0x100CF, "
                                            "hp 207 \u2192 208", ok[:6])
    b.append(d.line(40, 458, 1180, 458, "#cbd5e1", 1, marker=False))
    lane(b, LANE_TOPS[1], "CONS  0x1F0CF, NIL", "reserved bits set in a cons word   "
                                                "\u2192   err 4, nothing written, "
                                                "nothing captured", no[:6])

    b.append(d.text(40, 820, "Read across: start and w_en are sampled high in the same "
                             "period, and done rises two periods later; on the refused "
                             "lane no period is shaded, obj stays blank and hp never "
                             "changes.", 11, INK))
    b.append(d.text(40, 840, "On the refused lane err rises one edge before done, so a "
                             "host that waits for done always reads a settled error.",
                    11, INK))
    b.append(d.text(40, 862, "the periods are " + ", ".join(EXPECT_STATES) +
                             " as sampled from the machine's own state in both lanes: err "
                             "is settled on the edge that leaves EXEC, and the request "
                             "completes on the edge that leaves DONE. The shading, the two "
                             "vertical markers and the words beside them are placed from "
                             "the sample that shows the event; the shared ruler names only "
                             "what both lanes do, so the capture is named per lane.", 9,
                    d.MUTED))
    b.append(d.text(40, 882, "amaranth simulator output; the script asserts every value "
                             "drawn here, and every marker index against the samples",
                    9, d.MUTED))

    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-traces.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, b))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
