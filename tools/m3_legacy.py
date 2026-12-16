"""Run the accepted M2 fixture table and the unknown-code sweep on the M3 machine.

The unused-code sweep is split: codes 18..22 are M3 commands (tested by M3SIM),
codes 23..31 are still unknown and must return NO_SUCH_COMMAND without writes.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "src"))

import m2_fixtures as F           # noqa: E402
import m2_run as R               # noqa: E402
import m3_run as M3R             # noqa: E402
from lisp15.m3 import M3         # noqa: E402
from lisp15 import boot, objects as O  # noqa: E402

PRIME_Q = (0x2A5 << 18) | 0x1D3B7


class MachineOnM3(R.Machine):
    def __init__(self, image, cls=None):
        super().__init__(image, cls=M3)


def main():
    original = R.Machine
    R.Machine = MachineOnM3
    try:
        spec = F.S.load()
        table = F.load()
        codes = dict(F.S.err_codes(spec))
        codes["no_such"] = F.S.claim(spec, "M2-14")["value"]["error_code"]
        ran = []
        for fx in table["fixtures"]:
            if "unused_code" in fx:
                continue
            ran.append(R.run_fixture(fx, spec, codes))
        assert len(ran) == 50 and len(set(ran)) == 50, (len(ran), len(set(ran)))
    finally:
        R.Machine = original

    got = M3R.Machine(boot.build_boot()).run(
        [{"cmd": 1, "a": 1, "b": O.nil(), "q": PRIME_Q, "obj": 0x20008}]
        + [{"cmd": c, "a": O.cons(207), "b": O.nil(), "q": PRIME_Q,
            "obj": 0x20008} for c in range(23, 32)])
    assert got[0]["err"] == 0 and got[0]["obj"] == 0x100CF, got[0]
    for code, g in zip(range(23, 32), got[1:]):
        assert g["err"] == 5 and g["writes"] == [], (code, g)
        assert g["q"] == PRIME_Q and g["obj"] == 0x20008, (code, g)
        assert g["hp"] == 208, (code, g)
    print("M3 legacy overlap OK: 50 M2 fixture rows on M3; codes 23..31 refused")


if __name__ == "__main__":
    main()
