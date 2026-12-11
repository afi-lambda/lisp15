"""The M1 command FSM as a figure, checked against the generated netlist.

The state graph is parsed out of build/m1.v (the casez block over fsm_state),
so the drawing cannot disagree with the synthesised machine. If the Verilog and
the declared graph differ, generation stops.

Run tools/synth_m1.py first (or tools/gate_sim.sh, which does it).
"""

import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from lisp15 import m1  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "docs", "arch")
VERILOG = os.path.join(HERE, "..", "build", "m1.v")

INK = "#1f2933"
MUTED = "#616e7c"
BLUE = "#2563eb"
OK = "#15803d"
BAD = "#b91c1c"
MONO = "font-family='DejaVu Sans Mono, Menlo, monospace'"
SANS = "font-family='DejaVu Sans, Helvetica, sans-serif'"

# Declared graph, in the order Amaranth numbers the states.
STATES = ["IDLE", "EXEC", "DONE"]
EXPECTED = [
    (0, 1, "start"),
    (1, 2, "always"),
    (2, 0, "always"),
]

COMMANDS = [
    (m1.CMD_NOP, "NOP", "-", "-", "-", "-"),
    (m1.CMD_CONS, "CONS", "-", "heap[hp] = {a,b}", "obj = 0x10000|hp, hp+1", "HEAP_FULL, INVALID"),
    (m1.CMD_READ_HEAP, "READ_HEAP", "heap", "-", "q = row", "-"),
    (m1.CMD_READ_SYM, "READ_SYM", "syms", "-", "q = record", "-"),
    (m1.CMD_READ_NAME, "READ_NAME", "names", "-", "q = entry", "-"),
    (m1.CMD_PUSH, "PUSH", "-", "stack[sp] = din", "sp+1", "STACK_FULL"),
    (m1.CMD_POP, "POP", "stack", "-", "q = frame, sp-1", "STACK_EMPTY"),
    (m1.CMD_READ_STACK, "READ_STACK", "stack", "-", "q = frame", "-"),
    (m1.CMD_READ_UCODE, "READ_UCODE", "ucode", "-", "q = word", "-"),
    (m1.CMD_READ_RBUF, "READ_RBUF", "rbuf", "-", "q = byte", "-"),
    (m1.CMD_READ_PBUF, "READ_PBUF", "pbuf", "-", "q = byte", "-"),
    (m1.CMD_CHECK, "CHECK", "-", "-", "q = 1", "INVALID"),
    (m1.CMD_ATOM, "ATOM", "-", "-", "q = T / NIL", "INVALID"),
    (m1.CMD_NULL, "NULL", "-", "-", "q = T / NIL", "INVALID"),
    (m1.CMD_EQ, "EQ", "-", "-", "q = T / NIL", "INVALID"),
    (m1.CMD_DEREF, "DEREF", "heap/syms", "-", "q = row / record", "INVALID"),
]

ERRORS = [
    (m1.ERR_OK, "OK"),
    (m1.ERR_HEAP_FULL, "HEAP_FULL"),
    (m1.ERR_STACK_FULL, "STACK_FULL"),
    (m1.ERR_STACK_EMPTY, "STACK_EMPTY"),
    (m1.ERR_INVALID, "INVALID"),
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def rect(x, y, w, h, fill, stroke="none", rx=6, sw=1.2, dash=None):
    d = f" stroke-dasharray='{dash}'" if dash else ""
    return (f"<rect x='{x}' y='{y}' width='{w}' height='{h}' rx='{rx}' fill='{fill}' "
            f"stroke='{stroke}' stroke-width='{sw}'{d}/>")


def text(x, y, s, size=11, fill=INK, anchor="start", weight="normal", mono=False):
    f = MONO if mono else SANS
    return (f"<text x='{x}' y='{y}' font-size='{size}' fill='{fill}' "
            f"text-anchor='{anchor}' font-weight='{weight}' {f}>{esc(str(s))}</text>")


def arrow(x1, y1, x2, y2, color=INK, sw=1.5):
    return (f"<path d='M {x1} {y1} L {x2} {y2}' fill='none' stroke='{color}' "
            "stroke-width='{sw}' marker-end='url(#ar)'/>")


def poly(points, color=INK, sw=1.5):
    d = " ".join(("M" if i == 0 else "L") + f" {x} {y}"
                 for i, (x, y) in enumerate(points))
    return (f"<path d='{d}' fill='none' stroke='{color}' stroke-width='{sw}' "
            "marker-end='url(#ar)'/>")


def parse_verilog():
    """Extract (from, to, condition) triples from the emitted casez block."""
    if not os.path.exists(VERILOG):
        raise SystemExit(
            f"{VERILOG} is missing: run tools/synth_m1.py first")
    src = open(VERILOG).read()
    m = re.search(r"always @\* begin(.*?)endcase\s*end", src, re.S)
    blocks = re.findall(r"always @\* begin(.*?)endcase\s*end", src, re.S)
    found = []
    for block in blocks:
        if "casez (fsm_state)" not in block:
            continue
        parts = re.split(r"2'h(\d):", block)[1:]
        for i in range(0, len(parts), 2):
            state = int(parts[i])
            body = parts[i + 1]
            nxt = re.search(r"=\s*2'h(\d)", body)
            if not nxt:
                continue
            cond = "start" if "if (start)" in body else "always"
            found.append((state, int(nxt.group(1)), cond))
    if not found:
        raise SystemExit("no fsm_state casez block in the netlist")
    return found


def check(netlist):
    if netlist != EXPECTED:
        raise SystemExit(
            "the netlist FSM differs from the declared graph\n"
            f"  netlist:  {netlist}\n  declared: {EXPECTED}")


def render(netlist):
    W = 1280
    H = 940 + 22 * (len(COMMANDS) - 15)
    body = ["<defs><marker id='ar' viewBox='0 0 10 10' refX='9' refY='5' "
            "markerWidth='7' markerHeight='7' orient='auto'>"
            f"<path d='M 0 0 L 10 5 L 0 10 z' fill='{INK}'/></marker></defs>",
            rect(0, 0, W, H, "#ffffff", "none", rx=0),
            text(30, 38, "M1 command FSM", 20, INK, weight="bold"),
            text(30, 60, "three clocks per command; the graph below is parsed from "
                         "build/m1.v and checked against the declared table", 12, MUTED)]

    # states, with their actions inside the boxes
    boxes = {"IDLE": 90, "EXEC": 520, "DONE": 950}
    actions = {
        "IDLE": ["done <- 0",
                 "on start: latch cmd, a, b, din",
                 "err <- OK"],
        "EXEC": ["read enables per command",
                 "CONS: heap write at hp, data {a,b}",
                 "PUSH: stack write at sp, data din",
                 "errors raised here, no write"],
        "DONE": ["done <- 1",
                 "q <- region read data",
                 "CONS: obj, hp <- hp+1",
                 "PUSH/POP: sp moves"],
    }
    top, box_h = 96, 150
    for name, x in boxes.items():
        body.append(rect(x, top, 240, box_h, "#e8f0fe", "#3b82f6"))
        body.append(text(x + 120, top + 30, name, 15, INK, anchor="middle",
                         weight="bold", mono=True))
        body.append(rect(x + 20, top + 42, 200, 1, "#93c5fd", "none", rx=0))
        for j, line in enumerate(actions[name]):
            body.append(text(x + 120, top + 66 + j * 20, line, 9.5, MUTED,
                             anchor="middle"))

    mid = top + box_h / 2
    body.append(arrow(330, mid, 516, mid))
    body.append(text(423, mid - 10, "start", 10, MUTED, anchor="middle", mono=True))
    body.append(arrow(760, mid, 946, mid))
    body.append(text(853, mid - 10, "always, 1 clock", 10, MUTED, anchor="middle", mono=True))
    body.append(poly([(1070, top + box_h), (1070, top + box_h + 26),
                      (210, top + box_h + 26), (210, top + box_h + 4)]))
    body.append(text(640, top + box_h + 44, "always, 1 clock", 10, MUTED,
                     anchor="middle", mono=True))

    body.append(text(30, 336, "command table", 13, INK, weight="bold"))
    cols = [(40, "code", 70), (120, "command", 150), (280, "read strobe", 130),
            (420, "write", 250), (690, "captured in DONE", 300), (1000, "error", 250)]
    ty = 362
    for x, name, _ in cols:
        body.append(text(x, ty, name, 10.5, MUTED, weight="bold"))
    body.append(rect(34, ty + 8, 1212, 1, "#94a3b8", "none", rx=0))

    y = ty + 30
    for i, (code, name, rd, wr, cap, err) in enumerate(COMMANDS):
        if i % 2 == 0:
            body.append(rect(34, y - 14, 1212, 22, "#f8fafc", "none", rx=3))
        body.append(text(40, y, str(code), 10, BLUE, mono=True))
        body.append(text(120, y, name, 10, INK, weight="bold", mono=True))
        body.append(text(280, y, rd, 9.5, MUTED, mono=True))
        body.append(text(420, y, wr, 9.5, MUTED, mono=True))
        body.append(text(690, y, cap, 9.5, MUTED, mono=True))
        body.append(text(1000, y, err if err != "-" else "", 9.5,
                         BAD if err != "-" else MUTED, mono=True))
        y += 22

    y += 16
    body.append(text(40, y, "errors: " + " · ".join(f"{v} {n}" for v, n in ERRORS),
                     10, MUTED, mono=True))
    body.append(text(40, y + 24,
                     "read strobes are asserted only in EXEC and only for the command "
                     "in cmd_r, so no other region is touched", 10, MUTED))
    body.append(text(40, y + 44,
                     "a command that fails leaves hp, sp and the memories unchanged", 10, MUTED))
    ty2 = y + 124
    body.append(text(40, ty2 - 14, "one read command, clock by clock", 13, INK,
                     weight="bold"))
    trace = [(90, "IDLE: latch cmd and a"), (520, "EXEC: r_en = 1, address out"),
             (950, "DONE: q <- r_data")]
    for i, (x, label) in enumerate(trace):
        body.append(rect(x, ty2, 240, 34, "#f1f5f9", "#94a3b8"))
        body.append(text(x + 120, ty2 + 21, label, 9.5, INK, anchor="middle",
                         mono=True))
        if i < 2:
            body.append(arrow(x + 242, ty2 + 17, x + 276, ty2 + 17))
    body.append(text(40, ty2 + 54, "one clock per state; q keeps its previous value "
                                   "until the third edge", 10, MUTED))
    body.append(text(40, y + 64, "graph check: " + " ".join(
        f"{STATES[a]}->{STATES[b]}" for a, b, _ in netlist), 10, OK, mono=True))
    return ("<?xml version='1.0' encoding='UTF-8'?>\n"
            f"<svg xmlns='http://www.w3.org/2000/svg' width='{W}' height='{H}' "
            f"viewBox='0 0 {W} {H}'>" + "".join(body) + "</svg>\n")


def main():
    netlist = parse_verilog()
    check(netlist)
    path = os.path.join(OUT, "m1-fsm.svg")
    with open(path, "w") as f:
        f.write(render(netlist))
    print(path, netlist)


if __name__ == "__main__":
    main()
