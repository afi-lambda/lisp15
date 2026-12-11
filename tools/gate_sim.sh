#!/bin/sh
# Independent gate-level check of the emitted Verilog (M1).
# iverilog cannot run this file: yosys-style always @* temporaries make
# fsm_state go X at the first clock edge. Verilator and Amaranth agree.
set -e
cd "$(dirname "$0")/.."
PYTHONPATH=src .venv/bin/python tools/synth_m1.py >/dev/null
verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
    --Mdir build/vsim -o tb_m1 build/tb_m1.v build/m1.v >/dev/null
./build/vsim/tb_m1
