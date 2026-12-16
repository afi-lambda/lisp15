#!/bin/sh
# Independent Verilog simulation of the echo probe (build/m2_echo.v from EchoTop's
# UARTs): the bench drives uart_rx one bit per 217 cycles and decodes uart_tx from its
# start edge, so neither side of the test reuses the DUT's UART code.
#
# Exit status is the testbench's own: no pipeline masks it. The success marker must be
# the exact line and there must be five "ok:" lines. `--selftest` also builds two
# mutants of the emitted Verilog (a receiver tied idle, an inverted transmit bit) and
# requires this same check to fail on each.
set -e
cd "$(dirname "$0")/.."
mkdir -p build
PYTHONPATH=src .venv/bin/python - <<'EOF'
from amaranth.back import verilog
from lisp15.board import EchoTop
top = EchoTop()
open("build/m2_echo.v", "w").write(verilog.convert(top, name="top", ports=top.ports))
EOF

run_case() {
    # $1 = verilog file, $2 = Mdir name; echoes the output; returns the binary's status
    rm -rf "build/$2"
    verilator --binary --timing -Wno-fatal -Wno-lint --top tb \
        --Mdir "build/$2" -o tb_echo tools/tb_echo.v "$1" >/dev/null 2>&1
    "build/$2/tb_echo" > "build/$2.out" 2>&1
}

check_out() {
    grep -E '^(ok:|FAIL|GATE)' "$1" || true
    grep -qx 'GATE ECHO OK' "$1"
    [ "$(grep -c '^ok: ' "$1")" -eq 5 ]
}

if ! run_case build/m2_echo.v vsim_echo; then
    cat build/vsim_echo.out
    echo "GATE ECHO FAILED"
    exit 1
fi
check_out build/vsim_echo.out

if [ "$1" = "--selftest" ]; then
    # mutant 1: the receiver sees an idle line, so nothing is ever echoed
    sed "s/\.rx(uart_rx)/.rx(1'b1)/" build/m2_echo.v > build/m2_echo_noreply.v
    if run_case build/m2_echo_noreply.v vsim_noreply && check_out build/vsim_noreply.out; then
        echo "SELFTEST FAILED: the no-reply mutant passed"
        exit 1
    fi
    # mutant 2: every transmitted data bit is inverted
    sed 's/tx = shift\[0\];/tx = ~shift[0];/' build/m2_echo.v > build/m2_echo_wrong.v
    if run_case build/m2_echo_wrong.v vsim_wrong && check_out build/vsim_wrong.out; then
        echo "SELFTEST FAILED: the wrong-byte mutant passed"
        exit 1
    fi
    echo "GATE ECHO SELFTEST OK"
fi
