"""The command table, as text, and an inventory check over it.

Earlier this script proved that every command was drawn in a figure. That was
the wrong gate: a command can be documented and tested without being a picture,
and demanding a picture pushed decoration into the figures.

What this script checks is inventory: every command in the module has a row,
every row names a command that exists, every error code has a name, every figure
it lists is present and well formed, and every command is either claimed by a
fixture that exists or carries a written reason for the gap. It does not compare
a row's effects with the RTL - the region column and the error list are compared
with the measured sweep in tests/test_figures.py::FIG-16, and the two rows that
were wrong there were wrong because nothing was comparing them.

Exit status is non-zero when something is missing, so it can be used as a gate.
"""

import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import test_inventory as inv  # noqa: E402
from lisp15 import m1  # noqa: E402

ARCH = os.path.join(HERE, "..", "docs", "arch")

# code: (region, architectural effect, what the command captures, error)
COMMANDS = {
    0: ("-", "nothing", "-", "-"),
    1: ("heap", "writes {a,b} at hp", "obj = 0x10000|hp, hp+1", "HEAP_FULL, INVALID"),
    2: ("heap", "reads row a", "the 36-bit row", "-"),
    3: ("syms", "reads record a", "the 36-bit record", "-"),
    4: ("names", "reads entry a", "the 144-bit entry", "-"),
    5: ("stack", "writes din at sp", "sp+1", "STACK_FULL"),
    6: ("stack", "reads the frame at sp-1", "the 90-bit frame, sp-1", "STACK_EMPTY"),
    7: ("stack", "reads row a", "the 90-bit frame at a", "-"),
    8: ("ucode", "reads word a", "the 36-bit word", "-"),
    9: ("rbuf", "reads char a", "one character", "-"),
    10: ("pbuf", "reads char a", "one character", "-"),
    11: ("-", "decodes a", "1 if well formed", "INVALID"),
    12: ("-", "decodes a", "NIL for a cons, T for other valid objects", "INVALID"),
    13: ("-", "decodes a", "T for NIL, else NIL", "INVALID"),
    14: ("-", "compares a and b", "T if equal, else NIL", "INVALID"),
    15: ("heap, syms", "reads what a points at", "the row or the record", "INVALID"),
}

ERRORS = {0: "OK", 1: "HEAP_FULL", 2: "STACK_FULL", 3: "STACK_EMPTY", 4: "INVALID",
          5: "NO_SUCH_COMMAND"}

# Which fixture is supposed to exercise which command. Declared here so a
# command with no fixture is visible rather than assumed.
COVERED_BY = {
    1: ["HEAP-01", "HEAP-02", "CONS-01", "CONS-02", "CONS-03", "CONS-X", "CONS-Y"],
    2: ["HEAP-02", "HEAP-03"],
    3: ["REGION"],
    4: ["NAME", "REGION"],
    5: ["STK-01", "STK-02"],
    6: ["STK-01"],
    7: ["STK-01"],
    8: ["REGION"],
    11: ["OBJ-01"],
    12: ["OBJ-01"],
    13: ["OBJ-01"],
    14: ["OBJ-05"],
    15: ["CONS-03", "OBJ-01"],
}

# Gaps accepted on purpose, with the reason they are not tested yet.
KNOWN_GAPS = {
    0: "no architectural effect; the direct evidence is the sweep in "
       "figures_model.command_sweep, which observes no strobe for NOP in any context",
    9: "region reserved for M7; only the read path exists, and it returns the "
       "zero-filled initial value",
    10: "region reserved for M7; same as READ_RBUF",
}

FIGURES = ("m1-floorplan.svg", "m1-wordplane.svg", "m1-bootimage.svg",
           "m1-command.svg", "m1-commands.svg", "m1-legality.svg",
           "m1-traces.svg")


def commands():
    """M1's sixteen, from the module's own table.

    On a tree that also carries M2 this must not grow: `m1-commands.svg` is the M1 atlas and
    its test refuses the M2 names, so the contract is asked about M1_COMMANDS explicitly
    rather than about every CMD_* constant in the file.
    """
    return sorted((code, name) for name, code in m1.M1_COMMANDS)


def main():
    problems = []
    fixtures = inv.grouped()

    print(f"{'code':>4}  {'command':<11} {'region':<11} {'effect':<22} "
          f"{'capture':<26} {'error':<18} tested by")
    print("-" * 128)
    for code, const in commands():
        # M1_COMMANDS names have no CMD_ prefix; slicing four characters off turned NOP
        # into an empty string and READ_HEAP into "_HEAP" while the gate still said
        # "complete"
        name = const
        if code not in COMMANDS:
            problems.append(f"command {name} ({code}) has no row in this table")
            continue
        region, effect, capture, err = COMMANDS[code]
        cover = COVERED_BY.get(code, [])
        for f in cover:
            if f not in fixtures:
                problems.append(f"{name}: fixture {f} does not exist")
        covered = [f for f in cover if f in fixtures]
        if covered:
            label = ", ".join(covered)
        elif code in KNOWN_GAPS:
            label = "known gap"
        else:
            label = "NONE"
            problems.append(f"command {name} ({code}) has no test fixture")
        print(f"{code:>4}  {name:<11} {region:<11} {effect:<22} {capture:<26} "
              f"{err:<18} {label}")

    for code in COMMANDS:
        if code not in [c for c, _ in commands()]:
            problems.append(f"table row {code} names no command in the module")
    # a gap without a reason is a missing fixture with a word in front of it
    for code, why in KNOWN_GAPS.items():
        if not why.strip():
            problems.append(f"command {code} is recorded as a gap with no reason given")
        if COVERED_BY.get(code):
            problems.append(f"command {code} is both a gap and covered by a fixture")

    for v, n in vars(m1).items():
        if v.startswith("ERR_") and isinstance(n, int):
            name = ERRORS.get(n)
            if not (name or "").strip():
                problems.append(f"error {v} ({n}) has no name in this table")

    print()
    print("error codes: " + ", ".join(f"{k} {v}" for k, v in ERRORS.items()))

    well_formed = 0
    for name in FIGURES:
        path = os.path.join(ARCH, name)
        if not os.path.exists(path):
            problems.append(f"figure {name} is missing")
            continue
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as exc:
            problems.append(f"figure {name} is not valid XML: {exc}")
            continue
        if root.tag != "{http://www.w3.org/2000/svg}svg":
            problems.append(f"figure {name} parses but is not an SVG document")
            continue
        well_formed += 1
    print(f"figures: {well_formed} of {len(FIGURES)} parse as SVG")

    if KNOWN_GAPS:
        print()
        print("accepted gaps:")
        for code, why in KNOWN_GAPS.items():
            print(f"  - {code}: {why}")
    print()
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        return 1
    print("command table complete: every command has a row, every fixture named exists, "
          "and every gap is written down")
    return 0


if __name__ == "__main__":
    sys.exit(main())
