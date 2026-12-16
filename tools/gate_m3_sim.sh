#!/bin/sh
# Independent simulation of the emitted M3 Verilog under Verilator.
# The bench drives only the harness port and observes RAM strobes on M3Probe.
set -e
cd "$(dirname "$0")/.."
mkdir -p build
PYTHONPATH=src .venv/bin/python - <<'EOF'
from amaranth import ClockDomain, ClockSignal, Elaboratable, Module, Signal
from amaranth.back import verilog
from lisp15.m3 import M3Probe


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
        p = M3Probe()
        self.dut = p
        self.dbg_heap_we = p.dbg_heap_we
        self.dbg_heap_wa = p.dbg_heap_wa
        self.dbg_heap_wd = p.dbg_heap_wd
        self.dbg_heap_re = p.dbg_heap_re
        self.dbg_heap_ra = p.dbg_heap_ra
        self.dbg_names_we = p.dbg_names_we
        self.dbg_names_wa = p.dbg_names_wa
        self.dbg_names_wd = p.dbg_names_wd
        self.dbg_syms_we = p.dbg_syms_we
        self.dbg_syms_wa = p.dbg_syms_wa
        self.dbg_syms_wd = p.dbg_syms_wd
        self.dbg_syms_re = p.dbg_syms_re
        self.dbg_syms_ra = p.dbg_syms_ra

    def elaborate(self, platform):
        m = Module()
        m.domains += ClockDomain("sync")
        m.d.comb += ClockSignal("sync").eq(self.clk)
        dut = self.dut
        m.submodules.dut = dut
        m.d.comb += [
            dut.start.eq(self.start), dut.cmd.eq(self.cmd),
            dut.a.eq(self.a), dut.b.eq(self.b), dut.din.eq(self.din),
            self.q.eq(dut.q), self.obj.eq(dut.obj), self.err.eq(dut.err),
            self.hp.eq(dut.hp), self.sp.eq(dut.sp), self.done.eq(dut.done),
        ]
        return m


top = Top()
ports = [top.clk, top.start, top.cmd, top.a, top.b, top.din, top.q,
         top.obj, top.err, top.hp, top.sp, top.done,
         top.dbg_heap_we, top.dbg_heap_wa, top.dbg_heap_wd,
         top.dbg_heap_re, top.dbg_heap_ra,
         top.dbg_names_we, top.dbg_names_wa, top.dbg_names_wd,
         top.dbg_syms_we, top.dbg_syms_wa, top.dbg_syms_wd,
         top.dbg_syms_re, top.dbg_syms_ra]
open("build/m3_probe.v", "w").write(verilog.convert(top, name="top", ports=ports))
EOF

rm -rf build/vsim_m3
verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
    --Mdir build/vsim_m3 -o tb_m3 tools/tb_m3.v build/m3_probe.v >/dev/null
set +e
./build/vsim_m3/tb_m3 > build/vsim_m3.out 2>&1
status=$?
set -e
cat build/vsim_m3.out
grep -qx 'GATE M3 OK' build/vsim_m3.out
[ "$status" -eq 0 ]
PYTHONPATH=src .venv/bin/python tools/m3_legacy.py
