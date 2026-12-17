"""Build the M3 board bitstream with the existing staged board flow.

M3 is a new top (``lisp15.m3_board:M3Board``) using the same pins and LFE5U-25F
flow as M2.  ``synth_board.build`` is reused unchanged so the M2 manifest/source
hashes are not touched; the manifest produced here is ``build/m3_board.inputs.json``.
"""

import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

import synth_board  # noqa: E402

SPEC = "lisp15.m3_board:M3Board"
NAME = "m3_board"


def main():
    lpf = ROOT / "tools" / "colorlight_5a_75b.lpf"
    record = synth_board.build(SPEC, NAME, lpf, "1")
    print("pins: " + ", ".join(f"{k}={v}" for k, v in sorted(record["pins"].items())))
    for key in ("DP16KD", "PDPW16KD", "TRELLIS_COMB", "TRELLIS_FF"):
        entry = record["utilization"].get(key)
        if entry:
            print(f"{key:12s} {entry.get('used')}/{entry.get('available')}")
    for clk, entry in record["fmax"].items():
        print(f"fmax {clk}: {entry['achieved_mhz']} MHz (constraint {entry['constraint_mhz']} MHz)")
    bit = ROOT / "build" / f"{NAME}.bit"
    print(f"bitstream {bit} ({bit.stat().st_size} bytes)")
    print(f"manifest {bit.with_suffix('.inputs.json')}")


if __name__ == "__main__":
    main()
