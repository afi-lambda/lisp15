#!/bin/sh
# Independent simulation of the emitted Verilog (build/m1.v), not of the mapped netlist.
# iverilog cannot run this file: yosys-style always @* temporaries make
# fsm_state go X at the first clock edge. Verilator and Amaranth agree.
set -e
cd "$(dirname "$0")/.."
PYTHONPATH=src .venv/bin/python tools/synth_m1.py >/dev/null
# the testbench is a source file, not a build artifact: it lives in tools/ so this gate
# runs from a bare clone instead of depending on what a previous session left in build/
cp tools/tb_m1.v build/tb_m1.v
verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
    --Mdir build/vsim -o tb_m1 build/tb_m1.v build/m1.v >/dev/null
./build/vsim/tb_m1
