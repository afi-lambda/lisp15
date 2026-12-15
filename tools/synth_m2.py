"""Synthesis probe for the M2 design, and the difference it makes to M1.

The point of the number is the width of the claim: M2 is two decode cases and one
field select per command, so it should cost a handful of LUTs and no new block RAM.
If it costs more, either the decode is wrong or the milestone is not what the spec says.

The command port here is five bits, like the machine's. Subclassing M1's probe instead
would have wired a five-bit dut port to a four-bit top port, silently truncating it and
measuring a different design - which is what the first version of this file did, and it
reported 71 fewer LUTs than M1 for a machine that does more.
"""

import json
import subprocess
import sys

from amaranth import ClockDomain, ClockSignal, Elaboratable, Module, Signal
from amaranth.back import verilog

from lisp15.m1 import M2


class Top(Elaboratable):
    def __init__(self):
        self.clk = Signal()
        self.start = Signal()
        self.cmd = Signal(5)
        self.a = Signal(18)
        self.b = Signal(18)
        self.din = Signal(90)
        self.q = Signal(144)
        self.obj = Signal(18)
        self.err = Signal(3)
        self.hp = Signal(13)
        self.sp = Signal(10)
        self.done = Signal()

    def elaborate(self, platform):
        m = Module()
        m.domains += ClockDomain("sync")
        m.d.comb += ClockSignal("sync").eq(self.clk)
        dut = M2()
        m.submodules.dut = dut
        m.d.comb += [
            dut.start.eq(self.start), dut.cmd.eq(self.cmd),
            dut.a.eq(self.a), dut.b.eq(self.b), dut.din.eq(self.din),
            self.q.eq(dut.q), self.obj.eq(dut.obj), self.err.eq(dut.err),
            self.hp.eq(dut.hp), self.sp.eq(dut.sp), self.done.eq(dut.done),
        ]
        return m


def main():
    top = Top()
    ports = [top.clk, top.start, top.cmd, top.a, top.b, top.din,
             top.q, top.obj, top.err, top.hp, top.sp, top.done]
    assert top.cmd.shape().width == 5, "the M2 probe must carry the widened port"
    open("build/m2.v", "w").write(verilog.convert(top, name="top", ports=ports))
    print("wrote build/m2.v")
    r = subprocess.run(
        ["yosys", "-p", "read_verilog build/m2.v; synth_ecp5 -top top; stat"],
        capture_output=True, text=True,
    )
    out = r.stdout + r.stderr
    open("build/m2_synth.log", "w").write(out)
    # content-addressed provenance: a timestamp is invalidated by every checkout, a digest
    # is invalidated only by a change to the RTL that produced these numbers
    import hashlib
    import glob
    sources = sorted(glob.glob("src/lisp15/*.py")) + ["tools/synth_m2.py",
                                                      "tools/synth_m1.py"]
    digests = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in sources}
    # the log the statistics come from is an artifact, so it is hashed too: a manifest
    # that names its sources but not its output cannot bind the two together
    digests["build/m2_synth.log"] = hashlib.sha256(
        open("build/m2_synth.log", "rb").read()).hexdigest()
    open("build/m2_synth.inputs", "w").write(json.dumps(digests, indent=2) + "\n")
    cells, in_stat = {}, False
    for line in out.splitlines():
        if "=== top ===" in line:
            in_stat = True
        elif in_stat and "Number of cells" in line:
            in_stat = "cells"
        elif in_stat == "cells" and line.strip() and ":" not in line and line.startswith("    "):
            parts = line.split()
            if len(parts) == 2:
                cells[parts[0]] = int(parts[1])
    for name in ("DP16KD", "PDPW16KD", "LUT4", "TRELLIS_FF", "CCU2C", "PFUMX", "L6MUX21"):
        if name in cells:
            print(f"{name:12s} {cells[name]}")
    print("total cells", sum(cells.values()))
    if r.returncode != 0:
        print("yosys failed", r.returncode)
        sys.exit(1)


if __name__ == "__main__":
    main()
