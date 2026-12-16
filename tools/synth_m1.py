"""Synthesis probe for the M1 design: block and LUT counts on LFE5U-25F."""

import hashlib
import json
import os
import subprocess
import sys

from amaranth import ClockDomain, ClockSignal, Elaboratable, Module, Signal
from amaranth.back import verilog

import figures_model as F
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
    os.makedirs("build", exist_ok=True)
    # The old netlist and its manifest go first, before the conversion and before yosys.
    # If this run does not finish, nothing is left that a later run - or a figure - could
    # mistake for its output: a failure with an older netlist still on disk used to leave
    # that file stamped with the new inputs. (Imports and this directory have already run;
    # neither can publish anything.)
    netlist, manifest = "build/m1_netlist.v", "build/m1_synth.inputs"
    partial = netlist + ".partial"
    for stale in (netlist, manifest, partial):
        if os.path.exists(stale):
            os.remove(stale)
    open("build/m1.v", "w").write(verilog.convert(top, name="top", ports=ports))
    print("wrote build/m1.v")
    # One yosys run writes the mapped netlist and the statistics that count it. It writes
    # to a partial file: yosys writes the netlist before the run ends, so a failure after
    # that point would otherwise leave a complete-looking file at the published path.
    script = ("read_verilog build/m1.v; synth_ecp5 -top top; "
              f"write_verilog {partial}; stat")
    v = subprocess.run(["yosys", "-V"], capture_output=True, text=True)
    version = v.stdout.strip()
    if v.returncode != 0 or not version or "\n" in version:
        print("yosys -V gave no single-line version (exit", v.returncode, repr(version),
              ") - no netlist, no manifest")
        sys.exit(1)
    r = subprocess.run(["yosys", "-p", script], capture_output=True, text=True)
    # the log names the tool and the command that produced it; the manifest cannot carry
    # them - its keys are the file set verify_provenance requires exactly - so they are
    # recorded here, where the digest of the manifest's sources still covers this script
    out = f"# cmd: yosys -p {script}\n# yosys: {version}\n" + r.stdout + r.stderr
    open("build/m1_synth.log", "w").write(out)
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
        if os.path.exists(partial):
            os.remove(partial)
        print("yosys failed", r.returncode, "- no netlist, no manifest")
        sys.exit(1)
    if not os.path.exists(partial):
        print("yosys reported success and wrote no netlist")
        sys.exit(1)
    os.replace(partial, netlist)
    # Content-addressed provenance, written only now: a manifest beside a netlist is a
    # claim that this run produced that file, so it may not be written before the run has
    # finished and the file is there. The digests are of the repository files as they read
    # at this moment and of the netlist's bytes; they do not record the toolchain, and a
    # source edited while yosys was running is not detected: the digest would then describe
    # the edited file, not the one the synthesis read.
    digests = {name: hashlib.sha256(open(name, "rb").read()).hexdigest()
               for name in F.inputs()}
    digests[netlist] = hashlib.sha256(open(netlist, "rb").read()).hexdigest()
    open(manifest, "w").write(json.dumps(digests, indent=2) + "\n")


if __name__ == "__main__":
    main()
