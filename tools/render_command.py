"""Panel 4: one command, three clocks. CONS accepted, CONS refused, and a read.

The figure is a film strip: three frames, one per state, over a fixed crop of
the machine (the operand latch, heap rows 206 to 208, and the heap top). The
accepted lane and the refused lane are the same crop at the same edges, so the
question "what did the refusal leave untouched" is answered by comparison rather
than by prose. A third lane below is the read: address in EXEC, data only in
DONE, which is what one clock of memory latency looks like.

Every value drawn comes from the Amaranth simulator, and the script asserts the values it
samples: the strobe and its address in EXEC, the absence of a write and of a read strobe
where the captions say so, the captured object and the moved heap top on the capture edge,
the refused lane writing nothing and keeping the object it had, and err landing one edge
before done rises. The captions themselves are written here; the ones that make a
checkable claim are checked in tests/test_figures.py against the SVG.

The register the lane ends in is checked against the value the lane started from
- sentinels no command can produce - so a hold and a capture are different
pictures rather than the same frame twice.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))
sys.path.insert(0, HERE)

from amaranth.sim import Simulator  # noqa: E402

import render_diagrams as d          # noqa: E402
from lisp15 import boot, objects as O  # noqa: E402
from lisp15.m1 import CMD_CONS, CMD_READ_HEAP, M1  # noqa: E402
import figures_model as F            # noqa: E402

OUT = os.environ.get("LISP15_FIGURE_OUT") or os.path.join(HERE, "..", "docs", "arch")
# the panel gate points this at a temporary directory so it can compare a render with
# the committed bytes without writing into the working tree

W, H = 1220, 880
INK = d.INK
NIL = 0x20000
HP0 = 207
CONS_207 = 0x100CF
CONS_RESERVED = 0x1F0CF
READ_ROW = 206                 # the last row of the boot image
IMG = boot.build_boot()

BLUE, ORANGE, GREEN, RED = "#2563eb", "#c2410c", "#15803d", "#b91c1c"
# The lane starts from values no command can produce, so "held" and "written on this
# edge" are different pictures. Without them a read that exposed q one edge early, or
# a refusal that cleared obj instead of leaving it, would draw the same frame as the
# correct machine.
SENTINEL_Q = (1 << 144) - 1
SENTINEL_OBJ = 0x3FFFF
# The latch happens on the edge leaving IDLE: by the time state reads EXEC, the operand
# is already in a_r/b_r. Naming it as an action performed in EXEC was false.
FRAMES = [("1  IDLE", "the request waits; it is latched on the edge leaving IDLE"),
          ("2  EXEC", "guards, and the strobe"),
          ("3  DONE \u2192 IDLE", "the capture lands on the edge leaving DONE")]


def frames_for(done_note):
    """The three clocks, with the completion frame named for the lane that draws it.

    One subtitle over three lanes was a false claim: a refused command completes and
    captures nothing, and a read completes without moving the heap top.
    """
    return [(t, note) for t, note in FRAMES[:-1]] + [(FRAMES[-1][0], done_note)]
FW = 373                       # frame width
FX = [40, 433, 826]


def snap(ctx, dut):
    return {
        "start": ctx.get(dut.start),
        "a": ctx.get(dut.a),
        "b": ctx.get(dut.b),
        "w_en": ctx.get(dut.heap.w_en),
        "w_addr": ctx.get(dut.heap.w_addr),
        "w_data": ctx.get(dut.heap.w_data),
        "r_en": ctx.get(dut.heap.r_en),
        "r_addr": ctx.get(dut.heap.r_addr),
        "err": ctx.get(dut.err),
        "obj": ctx.get(dut.obj),
        "hp": ctx.get(dut.hp),
        "q": ctx.get(dut.q),
        "done": ctx.get(dut.done),
    }


def run(cmd, a, b=0):
    """Six samples, one per clock edge, for one command."""
    dut = M1(IMG)
    sim = Simulator(dut)
    sim.add_clock(1e-6)
    out = []

    async def bench(ctx):
        ctx.set(dut.q, SENTINEL_Q)
        ctx.set(dut.obj, SENTINEL_OBJ)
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
        out.append(snap(ctx, dut))          # latched, EXEC strobes live
        await ctx.tick()
        out.append(snap(ctx, dut))          # err latched, nothing captured
        await ctx.tick()
        out.append(snap(ctx, dut))          # captured, done high
        await ctx.tick()
        out.append(snap(ctx, dut))          # idle again

    sim.add_testbench(bench)
    sim.run()
    return out


def chip(x, y, word, wide=88, tall=30, label=None, fill="#ffffff",
         stroke="#334155"):
    text = F.describe(word)
    b = [d.rect(x, y, wide, tall, fill, stroke, rx=3, sw=1)]
    b.append(d.text(x + 5, y + tall / 2 + 4, text, 9.5 if len(text) <= 12 else 8,
                    INK, mono=True))
    if label:
        b.append(d.text(x + 4, y + tall + 11, label, 7.5, d.MUTED, mono=True))
    return b


def rows(x, y, wide, hp, marked=None, mark_fill="#fed7aa", mark_word=None,
         read=False, rh=30):
    """Heap rows 206, 207, 208 as three bars, with the heap top between them."""
    b = []
    for i, row in enumerate((206, 207, 208)):
        ry = y + i * (rh + 6)
        live = row < hp
        fill = "#fff7ed" if live else "#f8fafc"
        stroke = "#c2410c" if live else "#cbd5e1"
        text = "unallocated" if not live else ""
        if marked == row:
            fill, stroke, text = mark_fill, "#c2410c", ""
        if read and marked == row:
            fill, stroke = "#eff6ff", BLUE
        b.append(d.rect(x, ry, wide, rh, fill, stroke, rx=2, sw=1.1 if marked != row else 1.6))
        b.append(d.text(x - 8, ry + 16, str(row), 8.5, d.MUTED, anchor="end",
                        mono=True))
        if text:
            b.append(d.text(x + wide / 2, ry + 19, text, 8.5, "#94a3b8",
                            anchor="middle"))
        if marked == row and mark_word is not None:
            b.append(d.text(x + 6, ry + 19, F.describe(O.cell_car(mark_word)), 8,
                            INK, mono=True))
            b.append(d.text(x + wide - 6, ry + 19,
                            F.describe(O.cell_cdr(mark_word)), 8, INK,
                            anchor="end", mono=True))
            b.append(d.text(x + 6, ry + 8, "car", 6, "#9a3412", mono=True))
            b.append(d.text(x + wide - 6, ry + 8, "cdr", 6, "#9a3412", anchor="end",
                            mono=True))
    gap = y + (hp - 206) * (rh + 6) - 4
    b.append(d.line(x - 16, gap, x + wide + 8, gap, RED, 1.6, marker=False))
    b.append(d.text(x + wide + 12, gap + 3, f"hp {hp}", 8.5, RED, mono=True))
    return b


def frontier(x, y, before, after):
    """The heap top, before and after: the only thing that moved."""
    b = [d.text(x, y, "the frontier", 8, INK, weight="bold")]
    b.append(d.text(x, y + 16, f"{before}", 13, INK, mono=True))
    b.append(d.text(x + 44, y + 16, "\u2192", 13, RED if before != after else d.MUTED))
    b.append(d.text(x + 74, y + 16, f"{after}", 13, GREEN if before != after else INK,
                    mono=True))
    b.append(d.text(x + 6, y + 32, f"hp {before} \u2192 {after} "
                                   + ("on commit" if before != after
                                      else "not at all"), 7.5, d.MUTED))
    return b


def pulse(x, y, label, levels, colour=GREEN):
    """A two-edge pulse glyph: low then high, or flat when nothing happens."""
    b = [d.text(x, y + 12, label, 8, d.MUTED, mono=True)]
    x0 = x + 42
    hi, lo = y + 2, y + 14
    b.append(d.line(x0, hi if levels[0] else lo, x0 + 34,
                    hi if levels[0] else lo, colour, 1.4, marker=False))
    if levels[0] != levels[1]:
        b.append(d.line(x0 + 34, hi if levels[0] else lo, x0 + 34,
                        hi if levels[1] else lo, colour, 1.4, marker=False))
    b.append(d.line(x0 + 34, hi if levels[1] else lo, x0 + 68,
                    hi if levels[1] else lo, colour, 1.4, marker=False))
    return b


def frame(x, y, title, sub):
    b = [d.rect(x, y, FW, 190, "#ffffff", "#e2e8f0", rx=6, sw=1)]
    b.append(d.text(x + 14, y + 22, title, 11, INK, weight="bold"))
    b.append(d.text(x + 14, y + 37, sub, 8.5, d.MUTED))
    b.append(d.line(x + 14, y + 44, x + FW - 14, y + 44, "#e2e8f0", 0.8,
                    marker=False))
    return b


def ladder(x, y, a, b_word, hp):
    """The guards CONS actually tests, in the order the module tests them."""
    gates = [("hp < 4096", hp < 4096), ("CHECK a", _valid(a)),
             ("CHECK b", _valid(b_word))]
    out = []
    for i, (name, good) in enumerate(gates):
        gy = y + i * 15
        out.append(d.text(x, gy, name, 8.5, d.MUTED, mono=True))
        out.append(d.text(x + 74, gy, "pass" if good else "refuse", 8.5,
                          GREEN if good else RED, mono=True))
    return out


def _valid(word):
    try:
        O.check(word)
        return True
    except O.InvalidObject:
        return False


def command_lane(y, samples, a_word, b_word, accepted, title):
    """Three frames for one command: the request, the guards and strobe, the end."""
    b = [d.text(40, y - 8, title, 10, INK, weight="bold")]
    # frame three is the result of the edge that leaves DONE: the sample is taken after that
    # edge, so the note names the edge rather than an action inside a state
    done_note = ("on the edge leaving DONE: done rises, obj and hp capture" if accepted
                 else "on the edge leaving DONE: done rises, nothing is captured")
    for i, (t, sub) in enumerate(frames_for(done_note)):
        b += frame(FX[i], y, t, sub)

    # frame 1: the request, not yet latched
    x = FX[0]
    b += chip(x + 16, y + 74, a_word, 88, 30, "a")
    b += chip(x + 118, y + 74, b_word, 88, 30, "b")
    b.append(d.text(x + 16, y + 140, "start rises with cmd = CONS", 8, d.MUTED))
    b += rows(x + 240, y + 62, 112, HP0)
    b.append(d.text(x + 16, y + 156, "nothing is latched yet", 8, d.MUTED))

    # frame 2: latched, guards, strobe
    x = FX[1]
    b += ladder(x + 16, y + 62, a_word, b_word, samples[2]["hp"])
    if accepted:
        b.append(d.text(x + 16, y + 112, "so the strobe asserts", 8, GREEN))
        b.append(d.text(x + 16, y + 126,
                        f"w_en 1 at address {samples[2]['w_addr']}", 8.5, INK,
                        mono=True))
    else:
        b.append(d.text(x + 16, y + 112, "so no strobe asserts", 8, RED))
        b.append(d.text(x + 16, y + 126,
                        f"w_en {samples[2]['w_en']}, err {samples[3]['err']}", 8.5,
                        INK, mono=True))
    # the highlighted row and its cell come from the samples, not from the operands: the
    # caption says the strobe wrote here, and "here" has to be what the machine strobed
    b += rows(x + 240, y + 62, 112, samples[2]["hp"],
              marked=samples[2]["w_addr"] if samples[2]["w_en"] else None,
              mark_word=samples[2]["w_data"] if samples[2]["w_en"] else None,
              mark_fill="#fed7aa")

    # frame 3: capture. The rows themselves do not need redrawing here; what
    # changed is the frontier and the two registers.
    x = FX[2]
    b += frontier(x + 16, y + 62, samples[2]["hp"], samples[4]["hp"])
    b += pulse(x + 16, y + 132, "done", [samples[3]["done"], samples[4]["done"]])
    if accepted:
        b += chip(x + 150, y + 78, samples[4]["obj"], 100, 26,
                  f"obj 0x{samples[4]['obj']:05X}")
        b.append(d.text(x + 150, y + 128, "the pair stays in", 8, d.MUTED))
        b.append(d.text(x + 150, y + 140, "the heap; this word", 8, d.MUTED))
        b.append(d.text(x + 150, y + 152, "is only a name for it", 8, d.MUTED))
    else:
        b.append(d.text(x + 150, y + 74, "obj unchanged", 9, INK, mono=True))
        b.append(d.text(x + 150, y + 88, f"holds 0x{SENTINEL_OBJ:05X}", 8, d.MUTED,
                        mono=True))
        b += pulse(x + 150, y + 92, "err", [samples[2]["err"], samples[3]["err"]],
                   colour=RED)
        b.append(d.text(x + 16, y + 166, f"err {samples[3]['err']} is settled here, one "
                                          "edge before done", 8, d.MUTED))
    return b


MUTED_TXT = d.MUTED


def read_lane(y, rd):
    """The same three clocks for a read: address in EXEC, data only in DONE."""
    b = [d.text(40, y - 8, f"READ_HEAP {READ_ROW}, the last row of the boot image: "
                           "why DONE exists", 10, INK, weight="bold")]
    for i, (t, sub) in enumerate(frames_for("on the edge leaving DONE: done rises, "
                                            "q captures")):
        b += frame(FX[i], y, t, sub)

    x = FX[0]
    b.append(d.text(x + 16, y + 70, f"a = {READ_ROW} presented", 9, INK))
    b.append(d.text(x + 16, y + 86, "no read strobe yet", 8.5, d.MUTED))
    b += rows(x + 240, y + 62, 112, rd[1]["hp"])

    x = FX[1]
    b.append(d.text(x + 16, y + 70, f"r_en 1, address {rd[2]['r_addr']}", 9, INK))
    b.append(d.text(x + 16, y + 86, "the row is being read on this edge", 8.5,
                    d.MUTED))
    b.append(d.text(x + 16, y + 102, "q still holds the seeded value", 8.5,
                    d.MUTED))
    b.append(d.text(x + 16, y + 126, "one clock of memory latency", 8.5, ORANGE))
    b += rows(x + 240, y + 62, 112, rd[2]["hp"], marked=READ_ROW, read=True)

    x = FX[2]
    cell = rd[4]["q"]
    b.append(d.text(x + 16, y + 70, "q captures the row, one edge later", 9, INK))
    b += chip(x + 16, y + 84, O.cell_car(cell), 100, 28, "car")
    b += chip(x + 126, y + 84, O.cell_cdr(cell), 100, 28, "cdr")
    b.append(d.text(x + 16, y + 132, f"q = 0x{cell:09X}", 8.5, d.MUTED, mono=True))
    b.append(d.text(x + 16, y + 146, "the same three clocks, no write", 8.5,
                    d.MUTED))
    return b


def main():
    ok = run(CMD_CONS, NIL, NIL)
    no = run(CMD_CONS, CONS_RESERVED, NIL)
    rd = run(CMD_READ_HEAP, READ_ROW)

    # the figure is a claim about the machine: check it before drawing
    assert ok[2]["w_en"] == 1 and ok[2]["w_addr"] == HP0, ok[2]
    assert ok[2]["w_data"] == O.make_cell(NIL, NIL), hex(ok[2]["w_data"])
    assert ok[3]["err"] == 0 and ok[3]["done"] == 0, ok[3]
    assert ok[4]["obj"] == CONS_207 and ok[4]["hp"] == HP0 + 1, ok[4]
    assert ok[4]["done"] == 1, ok[4]
    assert no[2]["w_en"] == 0, no[2]
    assert no[3]["err"] == 4 and no[3]["done"] == 0, no[3]
    assert no[4]["done"] == 1 and no[4]["err"] == 4, no[4]   # still there at completion
    assert no[4]["hp"] == HP0, no[4]
    assert no[4]["obj"] == SENTINEL_OBJ, "the refusal keeps the object it had"
    assert rd[2]["r_en"] == 1 and rd[2]["r_addr"] == READ_ROW, rd[2]
    # "no read strobe yet" and "no write" are claims about the samples before EXEC
    assert [v["r_en"] for v in rd[:2]] == [0, 0], rd[:2]
    assert [v["w_en"] for v in rd] == [0] * len(rd), rd
    assert rd[4]["q"] == IMG.heap[READ_ROW], (hex(rd[4]["q"]), hex(IMG.heap[READ_ROW]))
    assert O.cell_car(rd[4]["q"]) == O.integer(boot.OPCODES["NUMBERP"])
    # "held" and "captured" are distinguishable because the lane starts from sentinels
    assert [s["obj"] for s in ok[1:4]] == [SENTINEL_OBJ] * 3, ok[1:4]
    assert [s["obj"] for s in no[1:5]] == [SENTINEL_OBJ] * 4, no[1:5]
    assert [s["q"] for s in rd[1:4]] == [SENTINEL_Q] * 3, rd[1:4]
    assert rd[3]["done"] == 0 and rd[4]["done"] == 1, (rd[3], rd[4])

    body = d.head(W, H, "One command, three clocks: accepted, refused, and a read",
                  "the same crop at the same edges; every value sampled from the "
                  "Amaranth simulator and asserted before drawing")
    body += command_lane(112, ok, NIL, NIL, True, "CONS NIL, NIL - accepted")
    body += command_lane(330, no, CONS_RESERVED, NIL, False,
                         "CONS 0x1F0CF, NIL - refused, because bits 15:12 of a cons "
                         "word must be zero")
    body += read_lane(548, rd)
    body.append(d.text(40, 762,
                       "Read the two CONS lanes as one picture: the refusal leaves the "
                       "write, the object and the heap top alone - it does not perform "
                       "three reversals - and err is already settled one edge before "
                       "done rises, so a host that waits for done never sees a stale "
                       "error.", 9, d.MUTED))
    body.append(d.text(40, 780,
                       "The read lane is the reason the third state exists: the command "
                       "is latched on the edge leaving IDLE, the strobe asserts in EXEC, "
                       "and only DONE can capture, because the region answers one clock "
                       "later.", 9, d.MUTED))
    body.append(d.text(40, 812,
                       "orange: written on this edge   blue: read on this edge   "
                       "red line: the heap top   green: a guard passing, or done "
                       "rising   red pulse: an error landing", 8.5, d.MUTED))
    body.append(d.text(40, 848,
                       "amaranth simulator output; the script asserts the strobe and its "
                       "address, the captured object, the heap top on both lanes, the "
                       "absent write, the error edge and the read latency", 8.5,
                       d.MUTED))
    os.makedirs(OUT, exist_ok=True)
    path = os.path.join(OUT, "m1-command.svg")
    with open(path, "w") as f:
        f.write(d.svg(W, H, body))
    print(path, os.path.getsize(path))


if __name__ == "__main__":
    main()
