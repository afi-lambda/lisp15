#!/bin/sh
# Independent Verilog simulation of the echo probe (build/m2_echo from M2Board's UARTs):
# the bench drives uart_rx one bit per 217 cycles and decodes uart_tx from its start edge,
# so neither side of the test reuses the DUT's UART code. No hardware, no board needed.
set -e
cd "$(dirname "$0")/.."
mkdir -p build
PYTHONPATH=src .venv/bin/python - <<'EOF'
from amaranth.back import verilog
from lisp15.board import EchoTop
top = EchoTop()
open("build/m2_echo.v", "w").write(verilog.convert(top, name="top", ports=top.ports))
EOF
rm -rf build/vsim_echo
verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
    --Mdir build/vsim_echo -o tb_echo tools/tb_echo.v build/m2_echo.v >/dev/null
./build/vsim_echo/tb_echo | grep -E '^(ok|FAIL|GATE)'
