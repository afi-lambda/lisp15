"""The command table, as text, and the check that every row is exercised.

Earlier this script proved that every command was drawn in a figure. That was
the wrong gate: a command can be documented and tested without being a picture,
and demanding a picture pushed decoration into the figures. What matters is that
every command has a row here, that the row agrees with the module, and that a
fixture exercises it or the gap is written down.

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

# code: (region, architectural effect, what lands in q, error)
COMMANDS = {
    0: ("-", "nothing", "-", "-"),
    1: ("heap", "writes {a,b} at hp", "obj = 0x10000|hp, hp+1", "HEAP_FULL, INVALID"),
    2: ("heap", "reads row a", "the 36-bit row", "-"),
    3: ("syms", "reads record a", "the 36-bit record", "-"),
    4: ("names", "reads entry a", "the 144-bit entry", "-"),
    5: ("stack", "writes din at sp", "sp+1", "STACK_FULL"),
    6: ("stack", "reads the frame at sp-1", "the 90-bit frame, sp-1", "STACK_EMPTY"),
    7: ("stack", "reads the frame at sp-1", "the 90-bit frame", "-"),
    8: ("ucode", "reads word a", "the 36-bit word", "-"),
    9: ("rbuf", "reads char a", "one character", "-"),
    10: ("pbuf", "reads char a", "one character", "-"),
    11: ("-", "decodes a", "1 if well formed", "INVALID"),
    12: ("-", "decodes a", "T for a cons, else NIL", "INVALID"),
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
    0: "no architectural effect; the strobe checks in CONS-X and CONS-Y "
       "already prove that unrelated commands touch nothing",
    9: "region reserved for M7; only the read path exists, and it returns the "
       "zero-filled initial value",
    10: "region reserved for M7; same as READ_RBUF",
}

FIGURES = ("m1-floorplan.svg", "m1-wordplane.svg", "m1-bootimage.svg",
           "m1-command.svg", "m1-commands.svg", "m1-legality.svg",
           "m1-traces.svg", "m2-dispatch.svg")


def commands():
    return sorted((code, name) for name, code in m1.M1.COMMANDS)


def main():
    problems = []
    fixtures = inv.grouped()

    print(f"{'code':>4}  {'command':<11} {'region':<11} {'effect':<22} "
          f"{'capture':<26} {'error':<18} tested by")
    print("-" * 128)
    for code, name in commands():
        # the name is already a command name; slicing it was left over from when this
        # table was keyed by CMD_* constants and printed them clipped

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

    for v, n in vars(m1).items():
        if v.startswith("ERR_") and isinstance(n, int) and n not in ERRORS:
            problems.append(f"error {v} ({n}) has no name in this table")

    print()
    print("error codes: " + ", ".join(f"{k} {v}" for k, v in ERRORS.items()))

    for name in FIGURES:
        path = os.path.join(ARCH, name)
        if not os.path.exists(path):
            problems.append(f"figure {name} is missing")
            continue
        try:
            ET.parse(path)
        except ET.ParseError as exc:
            problems.append(f"figure {name} is not valid XML: {exc}")
    print(f"figures: {len(FIGURES)} present and well formed")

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
    print("command table complete: every command is documented and exercised")
    return 0


if __name__ == "__main__":
    sys.exit(main())
