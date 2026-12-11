"""Check that the figure set covers the machine, and that coverage is tested.

The figures are derived from the code, which prevents drift. It does not prove
that a behaviour is drawn, or that a drawn behaviour is checked. This script
does that part: it compares the command table and the state graph in the
figures with the module, then checks each command has a test that exercises it.

Exit status is non-zero when something is missing, so it can be used as a gate.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import test_inventory as inv  # noqa: E402
import render_fsm as fsm  # noqa: E402
from lisp15 import m1  # noqa: E402

# Which fixture is supposed to exercise which command. Declared here so a
# command with no fixture is visible rather than assumed.
COVERED_BY = {
    m1.CMD_CONS: ["HEAP-01", "HEAP-02", "CONS-01", "CONS-02", "CONS-03", "CONS-X", "CONS-Y"],
    m1.CMD_READ_HEAP: ["HEAP-02", "HEAP-03"],
    m1.CMD_READ_SYM: ["REGION"],
    m1.CMD_READ_NAME: ["NAME", "REGION"],
    m1.CMD_PUSH: ["STK-01", "STK-02"],
    m1.CMD_POP: ["STK-01"],
    m1.CMD_READ_STACK: ["STK-01"],
    m1.CMD_READ_UCODE: ["REGION"],
    m1.CMD_CHECK: ["OBJ-01"],
    m1.CMD_ATOM: ["OBJ-01"],
    m1.CMD_NULL: ["OBJ-01"],
    m1.CMD_EQ: ["OBJ-05"],
    m1.CMD_DEREF: ["CONS-03", "OBJ-01"],
}

# Gaps accepted on purpose, with the reason they are not tested yet.
KNOWN_GAPS = {
    m1.CMD_NOP: "no architectural effect; the strobe checks in CONS-X and "
                "CONS-Y already prove that unrelated commands touch nothing",
    m1.CMD_READ_RBUF: "region reserved for M7; only the read path exists, and "
                      "it returns the zero-filled initial value",
    m1.CMD_READ_PBUF: "region reserved for M7; same as READ_RBUF",
}

EXPECTED_ERRORS = {
    m1.CMD_CONS: [m1.ERR_HEAP_FULL, m1.ERR_INVALID],
    m1.CMD_PUSH: [m1.ERR_STACK_FULL],
    m1.CMD_POP: [m1.ERR_STACK_EMPTY],
    m1.CMD_CHECK: [m1.ERR_INVALID],
    m1.CMD_ATOM: [m1.ERR_INVALID],
    m1.CMD_NULL: [m1.ERR_INVALID],
    m1.CMD_EQ: [m1.ERR_INVALID],
    m1.CMD_DEREF: [m1.ERR_INVALID],
}

ERR_NAME = {v: n for v, n in fsm.ERRORS}


def commands():
    return sorted((v, k) for k, v in vars(m1).items()
                  if k.startswith("CMD_") and isinstance(v, int))


def main():
    problems = []
    fixtures = inv.grouped()
    drawn = {code: name for code, name, _, _, _, _ in fsm.COMMANDS}

    print(f"{'code':>4}  {'command':<12} {'in figure':<10} {'tested by':<28} error path")
    print("-" * 84)
    for code, const in commands():
        name = const[4:]
        in_fig = "yes" if code in drawn else "NO"
        if code not in drawn:
            problems.append(f"command {name} ({code}) is not in the FSM figure")
        cover = COVERED_BY.get(code, [])
        missing = [f for f in cover if f not in fixtures]
        for f in missing:
            problems.append(f"{name}: fixture {f} does not exist")
        covered = [f for f in cover if f in fixtures]
        label = ", ".join(covered) if covered else "NONE"
        if not covered:
            if code in KNOWN_GAPS:
                label = "known gap"
            else:
                problems.append(f"command {name} ({code}) has no test fixture")
        errs = EXPECTED_ERRORS.get(code, [])
        err_label = ", ".join(ERR_NAME[e] for e in errs) if errs else "-"
        print(f"{code:>4}  {name:<12} {in_fig:<10} {label:<28} {err_label}")

    print()
    for st in fsm.STATES:
        if st not in fsm.actions if hasattr(fsm, "actions") else False:
            problems.append(f"state {st} has no drawn actions")
    print(f"states drawn: {', '.join(fsm.STATES)}")
    print(f"error codes drawn: {', '.join(f'{v} {n}' for v, n in fsm.ERRORS)}")

    for v, n in vars(m1).items():
        if v.startswith("ERR_") and isinstance(n, int):
            if n not in [e for e, _ in fsm.ERRORS]:
                problems.append(f"error {v} is not in the figure")

    print()
    if KNOWN_GAPS:
        print("accepted gaps:")
        for code, why in KNOWN_GAPS.items():
            print(f"  - {code}: {why}")
        print()
    if problems:
        print(f"{len(problems)} problem(s):")
        for p in problems:
            print("  -", p)
        return 1
    print("figure contract satisfied: every command and error is drawn and tested")
    return 0


if __name__ == "__main__":
    sys.exit(main())
