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


SCRIPT = "read_verilog build/m2.v; synth_ecp5 -top top; stat"


def main():
    import glob
    import hashlib
    import os

    os.makedirs("build", exist_ok=True)
    top = Top()
    ports = [top.clk, top.start, top.cmd, top.a, top.b, top.din,
             top.q, top.obj, top.err, top.hp, top.sp, top.done]
    assert top.cmd.shape().width == 5, "the M2 probe must carry the widened port"
    log, manifest = "build/m2_synth.log", "build/m2_synth.inputs"
    # nothing from an earlier run may survive into this one: a failed build used to leave a
    # manifest stamped with the new inputs beside an older log, which is the pair the
    # validator then accepted
    for stale in (log, manifest, log + ".partial", manifest + ".partial"):
        if os.path.exists(stale):
            os.remove(stale)
    open("build/m2.v", "w").write(verilog.convert(top, name="top", ports=ports))
    print("wrote build/m2.v")
    version = subprocess.run(["yosys", "-V"], capture_output=True, text=True).stdout.strip()
    r = subprocess.run(["yosys", "-p", SCRIPT], capture_output=True, text=True)
    # the log records the tool and the settings that produced it, not just the output: a
    # version and a command are not recoverable from a table of cell counts
    out = f"# cmd: yosys -p {SCRIPT}\n# yosys: {version}\n" + r.stdout + r.stderr
    import re
    # the final `=== top ===` block only, bounded at the next heading: an earlier version
    # kept parsing to the end of the log and would have taken any later section's numbers
    marker = out.rfind("=== top ===")
    section = out[marker:] if marker >= 0 else ""
    nxt = re.search(r"^=== .* ===\s*$", section[len("=== top ==="):], re.M)
    if nxt:
        section = section[:len("=== top ===") + nxt.start()]
    cells = {}
    for line in section.splitlines():
        hit = re.match(r"^\s+(\S+)\s+(\d+)\s*$", line)
        if hit and hit.group(1) != "Number":
            cells[hit.group(1)] = int(hit.group(2))
    total_line = re.search(r"Number of cells:\s*(\d+)", section)
    if total_line:
        # the producer's sum and the log's printed total have to be the same number, or the
        # manifest records a count no block states
        assert int(total_line.group(1)) == sum(cells.values()), \
            ("cell total and table disagree", total_line.group(1), sum(cells.values()))
    for name in ("DP16KD", "PDPW16KD", "LUT4", "TRELLIS_FF", "CCU2C", "PFUMX", "L6MUX21"):
        if name in cells:
            print(f"{name:12s} {cells[name]}")
    print("total cells", sum(cells.values()))
    if r.returncode != 0:
        print("yosys failed", r.returncode, "- no log, no manifest, no statistics")
        sys.exit(1)
    if not cells:
        print("yosys reported success and the log has no statistics")
        sys.exit(1)
    open(log + ".partial", "w").write(out)
    os.replace(log + ".partial", log)
    # content-addressed provenance: a timestamp is invalidated by every checkout, a digest
    # is invalidated only by a change to the RTL that produced these numbers. The manifest
    # is written last and by rename, so it exists only beside the log it describes.
    sources = sorted(glob.glob("src/lisp15/*.py")) + ["tools/synth_m2.py",
                                                      "tools/synth_m1.py"]
    digests = {p: hashlib.sha256(open(p, "rb").read()).hexdigest() for p in sources}
    digests["build/m2.v"] = hashlib.sha256(open("build/m2.v", "rb").read()).hexdigest()
    digests[log] = hashlib.sha256(open(log, "rb").read()).hexdigest()
    record = {"tool": {"yosys": version, "script": SCRIPT},
              "stat": {"cells": sum(cells.values()),
                       "DP16KD": cells.get("DP16KD", 0),
                       "PDPW16KD": cells.get("PDPW16KD", 0)},
              "files": digests}
    open(manifest + ".partial", "w").write(json.dumps(record, indent=2) + "\n")
    os.replace(manifest + ".partial", manifest)


if __name__ == "__main__":
    main()
