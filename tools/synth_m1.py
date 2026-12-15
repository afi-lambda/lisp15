"""Synthesis probe for the M1 design: block and LUT counts on LFE5U-25F."""

import subprocess
import sys

from amaranth import ClockDomain, ClockSignal, Elaboratable, Module, Signal
from amaranth.back import verilog

from lisp15.m1 import M1


class Top(Elaboratable):
    def __init__(self):
        self.clk = Signal()
        self.start = Signal()
        self.cmd = Signal(4)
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
        dut = M1()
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
    open("build/m1.v", "w").write(verilog.convert(top, name="top", ports=ports))
    print("wrote build/m1.v")
    # one yosys run writes the mapped netlist and the statistics that count it, so the
    # file the figures read is the file this run produced
    r = subprocess.run(
        ["yosys", "-p", "read_verilog build/m1.v; synth_ecp5 -top top; "
                       "write_verilog build/m1_netlist.v; stat"],
        capture_output=True, text=True,
    )
    out = r.stdout + r.stderr
    open("build/m1_synth.log", "w").write(out)
    # content-addressed provenance, so a stale netlist is detectable without timestamps
    import glob
    import hashlib
    import json
    sources = sorted(glob.glob("src/lisp15/*.py")) + ["tools/synth_m1.py"]
    digests = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in sources}
    digests["build/m1_netlist.v"] = hashlib.sha256(
        open("build/m1_netlist.v", "rb").read()).hexdigest()
    open("build/m1_synth.inputs", "w").write(json.dumps(digests, indent=2) + "\n")
    cells = {}
    in_stat = False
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
